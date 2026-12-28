#!/usr/bin/env python3
"""
uncover.py — Unified CLI, Universal Artifact Inspector, Case Ledger, Setup &
Self-Test Engine for Uncover Anything (v3.1.0).

Pure Python 3.10+ stdlib wrapper over bundled investigation engines plus
cpp_cryptosolver.cpp and a clean 165k-word offline English wordlist.
Zero MCP server, zero mandatory third-party packages.

Works identically on Linux, macOS, and Windows when invoked directly, via
install.sh / install.ps1, or as the `uncover` console script installed from
pyproject.toml.
"""

from __future__ import annotations

import argparse
import csv
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path
from typing import Any

VERSION = "3.1.0"
USER_AGENT = f"UncoverAnything/{VERSION} (archive-accessibility-check)"

SCRIPTS_DIR = Path(__file__).resolve().parent
ENGINES_DIR = SCRIPTS_DIR / "engines"
SKILL_DIR = SCRIPTS_DIR.parent

REQUIRED_ENGINES = [
    "_wordlist.py",
    "_schemas.py",
    "artifact_inspector.py",
    "document_and_tabular_forensics.py",
    "ingest_evidence.py",
    "feasibility_gate.py",
    "lexicon_and_rarity_gate.py",
    "visual_fragment_joiner.py",
    "physical_math_and_calendar.py",
    "cipher_diagnostics_and_solver.py",
    "cpp_cryptosolver.cpp",
    "probabilistic_linkage.py",
    "bitemporal_graph.py",
    "stylometry_audit.py",
    "spatiotemporal_and_benford.py",
    "video_kinematics_audit.py",
    "media_and_material_audit.py",
    "archival_anomaly_auditor.py",
    "math_discovery_and_audit.py",
    "historical_integrity.py",
    "ach_and_holdout.py",
    "data/english_clean.txt.gz",
]

INPUT_PATH_FLAGS = {
    "--input",
    "--manifest",
    "--report",
    "--questioned",
    "--candidates",
    "--impostors",
    "--lexicon",
    "--prior-joins",
    "--db",
    "--left",
    "--right",
}

ALL_STAGES = [
    "INGEST",
    "FEASIBILITY",
    "ANALYSIS",
    "PRIOR_ART",
    "INTEGRITY",
    "ACH",
    "PUBLICATION_GATE",
]

# Dispatch map: (group, subcmd_or_None) -> (engine_file, extra_args_prefix, stage)
ENGINE_ROUTES: dict[tuple[str, str | None], tuple[str, list[str], str]] = {
    ("ingest", None): ("ingest_evidence.py", [], "INGEST"),
    ("inspect", None): ("artifact_inspector.py", [], "ANALYSIS"),
    ("gate", "cipher"): ("feasibility_gate.py", ["cipher"], "FEASIBILITY"),
    ("gate", "script"): ("feasibility_gate.py", ["script"], "FEASIBILITY"),
    ("gate", "cross-modal"): ("feasibility_gate.py", ["cross-modal"], "FEASIBILITY"),
    ("decipher", "ground"): ("lexicon_and_rarity_gate.py", ["ground"], "ANALYSIS"),
    ("decipher", "fragment-join"): ("lexicon_and_rarity_gate.py", ["fragment-join"], "ANALYSIS"),
    ("decipher", "visual-join"): ("visual_fragment_joiner.py", [], "ANALYSIS"),
    ("decipher", "audit-ledger"): ("physical_math_and_calendar.py", ["audit-ledger"], "ANALYSIS"),
    ("decipher", "verify-calendar"): ("physical_math_and_calendar.py", ["verify-calendar"], "ANALYSIS"),
    ("decipher", "algebraic-crib"): ("cipher_diagnostics_and_solver.py", ["algebraic-crib"], "ANALYSIS"),
    ("decipher", "geometry-anomalies"): ("cipher_diagnostics_and_solver.py", ["geometry-anomalies"], "ANALYSIS"),
    ("decipher", "initialism-bayes"): ("cipher_diagnostics_and_solver.py", ["initialism-bayes"], "ANALYSIS"),
    ("decipher", "calibrated-solve"): ("cipher_diagnostics_and_solver.py", ["calibrated-solve"], "ANALYSIS"),
    ("graph", "link"): ("probabilistic_linkage.py", [], "ANALYSIS"),
    ("graph", "ingest"): ("bitemporal_graph.py", ["ingest"], "ANALYSIS"),
    ("graph", "query-as-of"): ("bitemporal_graph.py", ["query-as-of"], "ANALYSIS"),
    ("graph", "temporal-components"): ("bitemporal_graph.py", ["temporal-components"], "ANALYSIS"),
    ("graph", "detect-contradictions"): ("bitemporal_graph.py", ["detect-contradictions"], "ANALYSIS"),
    ("forensics", "collate"): ("document_and_tabular_forensics.py", ["collate"], "ANALYSIS"),
    ("forensics", "csv-profile"): ("document_and_tabular_forensics.py", ["csv-profile"], "ANALYSIS"),
    ("forensics", "stylometry-attribute"): ("stylometry_audit.py", ["attribute"], "ANALYSIS"),
    ("forensics", "stylometry-rolling"): ("stylometry_audit.py", ["rolling"], "ANALYSIS"),
    ("forensics", "benford"): ("spatiotemporal_and_benford.py", ["benford"], "ANALYSIS"),
    ("forensics", "map-cluster"): ("spatiotemporal_and_benford.py", ["map-cluster"], "ANALYSIS"),
    ("forensics", "rossmo-cgt"): ("spatiotemporal_and_benford.py", ["rossmo-cgt"], "ANALYSIS"),
    ("forensics", "graph-centrality"): ("spatiotemporal_and_benford.py", ["graph-centrality"], "ANALYSIS"),
    ("forensics", "video-gravity"): ("video_kinematics_audit.py", ["fit-gravity"], "ANALYSIS"),
    ("forensics", "video-dual-drop"): ("video_kinematics_audit.py", ["dual-drop"], "ANALYSIS"),
    ("forensics", "solar-chronolocate"): ("media_and_material_audit.py", ["solar-chronolocate"], "ANALYSIS"),
    ("forensics", "material-dating"): ("media_and_material_audit.py", ["material-dating"], "ANALYSIS"),
    ("forensics", "image-audit"): ("media_and_material_audit.py", ["image-audit"], "ANALYSIS"),
    ("science", "fade-screen"): ("archival_anomaly_auditor.py", ["fade-screen"], "ANALYSIS"),
    ("science", "control-positions"): ("archival_anomaly_auditor.py", ["control-positions"], "ANALYSIS"),
    ("science", "field-census"): ("archival_anomaly_auditor.py", ["field-census"], "ANALYSIS"),
    ("science", "period-sweep"): ("archival_anomaly_auditor.py", ["period-sweep"], "ANALYSIS"),
    ("science", "dust-energy-balance"): ("archival_anomaly_auditor.py", ["dust-energy-balance"], "ANALYSIS"),
    ("math", "eval"): ("document_and_tabular_forensics.py", ["math-eval"], "ANALYSIS"),
    ("math", "verify-identity"): ("math_discovery_and_audit.py", ["verify-identity"], "ANALYSIS"),
    ("math", "lll-relation"): ("math_discovery_and_audit.py", ["lll-relation"], "ANALYSIS"),
    ("math", "hunt-counterexample"): ("math_discovery_and_audit.py", ["hunt-counterexample"], "ANALYSIS"),
    ("math", "audit-lean"): ("math_discovery_and_audit.py", ["audit-lean"], "ANALYSIS"),
    ("integrity", "source-lineage"): ("historical_integrity.py", ["source-lineage"], "INTEGRITY"),
    ("integrity", "claim-registry"): ("historical_integrity.py", ["claim-registry"], "INTEGRITY"),
    ("integrity", "originality-audit"): ("historical_integrity.py", ["originality-audit"], "INTEGRITY"),
    ("integrity", "adversarial-review"): ("historical_integrity.py", ["adversarial-review"], "INTEGRITY"),
    ("integrity", "full-audit"): ("historical_integrity.py", ["full-audit"], "INTEGRITY"),
    ("adjudicate", "ach"): ("ach_and_holdout.py", ["ach"], "ACH"),
    ("adjudicate", "publication-gate"): ("ach_and_holdout.py", ["publication-gate"], "PUBLICATION_GATE"),
    ("adjudicate", "lang-tier"): ("ach_and_holdout.py", ["lang-tier"], "ACH"),
    ("adjudicate", "blind-holdout"): ("ach_and_holdout.py", ["blind-holdout"], "ACH"),
    ("adjudicate", "mask-critique"): ("ach_and_holdout.py", ["mask-critique"], "ACH"),
    ("adjudicate", "claim-triage"): ("ach_and_holdout.py", ["claim-triage"], "ACH"),
}

GROUP_SUBCMDS: dict[str, list[str]] = {}
for (_g, _s) in ENGINE_ROUTES:
    if _s is not None:
        GROUP_SUBCMDS.setdefault(_g, []).append(_s)
GROUP_SUBCMDS.setdefault("decipher", []).append("build-cpp")

PROHIBITED_CERTAINTY_PATTERNS = [
    (r"\bproves?\s+beyond\s+(?:a\s+)?(?:shadow\s+of\s+)?doubt\b", "Overstated certainty phrase"),
    (r"\b100%\s+(?:certain|proven|confirmed|solved)\b", "Overstated numeric certainty"),
    (r"\bconclusively\s+proves?\b", "Overstated certainty phrase"),
    (r"\bsolves?\s+the\s+mystery\s+once\s+and\s+for\s+all\b", "Sensational finality phrase"),
    (r"\bnever\s+(?:before\s+)?(?:been\s+)?discovered\b", "Unverified priority/novelty claim"),
    (r"\bfirst\s+(?:person|ai|system)\s+in\s+history\b", "Unverified priority/novelty claim"),
    (r"\bworld[- ]first\s+discovery\b", "Unverified priority/novelty claim"),
    (r"\bindisputabl[ey]\b", "Overstated certainty phrase"),
]


# ---------------------------------------------------------------------------
# Cross-Platform UTF-8 & Helpers
# ---------------------------------------------------------------------------

def _configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


_configure_utf8_stdio()


def _subprocess_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def iso_today() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_slug(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", text).strip("_")[:48] or "cmd"


def extract_wrapper_flags(argv: list[str]) -> tuple[str | None, bool, str | None, int | None, list[str]]:
    """Strip wrapper flags (--case, --summary, --output, --max-bytes) while leaving leaf flags untouched."""
    case_dir: str | None = None
    summary = False
    output_path: str | None = None
    max_bytes: int | None = None
    cleaned: list[str] = []
    i = 0
    while i < len(argv):
        tok = argv[i]
        if tok == "--summary":
            summary = True
            i += 1
        elif tok == "--case" and i + 1 < len(argv):
            case_dir = argv[i + 1]
            i += 2
        elif tok.startswith("--case="):
            case_dir = tok.split("=", 1)[1]
            i += 1
        elif tok == "--output" and i + 1 < len(argv):
            output_path = argv[i + 1]
            i += 2
        elif tok.startswith("--output="):
            output_path = tok.split("=", 1)[1]
            i += 1
        elif tok == "--max-bytes" and i + 1 < len(argv):
            try:
                max_bytes = max(256, int(argv[i + 1]))
            except ValueError:
                max_bytes = None
            i += 2
        elif tok.startswith("--max-bytes="):
            try:
                max_bytes = max(256, int(tok.split("=", 1)[1]))
            except ValueError:
                max_bytes = None
            i += 1
        else:
            cleaned.append(tok)
            i += 1
    return case_dir, summary, output_path, max_bytes, cleaned


def read_ledger(case_dir: Path) -> list[dict[str, Any]]:
    lp = case_dir / "evidence_ledger.ndjson"
    if not lp.exists():
        return []
    entries: list[dict[str, Any]] = []
    for line in lp.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            entries.append(json.loads(line))
    return entries


def next_evidence_id(case_dir: Path) -> str:
    entries = read_ledger(case_dir)
    max_num = 0
    for e in entries:
        m = re.match(r"^EVID-(\d+)$", str(e.get("evidence_id", "")))
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"EVID-{max_num + 1:03d}"


def collect_input_hashes(forwarded_args: list[str]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    i = 0
    while i < len(forwarded_args):
        tok = forwarded_args[i]
        val: str | None = None
        if tok in INPUT_PATH_FLAGS and i + 1 < len(forwarded_args):
            val = forwarded_args[i + 1]
            i += 2
        elif "=" in tok and tok.split("=", 1)[0] in INPUT_PATH_FLAGS:
            val = tok.split("=", 1)[1]
            i += 1
        else:
            i += 1
            continue
        if val and not val.startswith("-"):
            p = Path(val)
            if p.is_file():
                try:
                    hashes[str(p.resolve())] = sha256_file(p)
                except OSError:
                    pass
    return hashes


def summarize_payload(
    payload: Any,
    *,
    evidence_id: str | None = None,
    retained_path: str | None = None,
) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if evidence_id:
        out["evidence_id"] = evidence_id
    if isinstance(payload, dict):
        for key in (
            "verdict", "publication_eligibility", "status", "online_status",
            "retrieval_status", "detected_magic", "detected_kind", "detected_schema",
            "recommended_novelty_classification", "declared_novelty_classification",
            "central_claim_ceiling", "error_code",
        ):
            if key in payload and payload[key] is not None:
                out[key] = payload[key]
        metrics: dict[str, Any] = {}
        for k, v in payload.items():
            if k in out:
                continue
            if isinstance(v, (int, float, bool)) and len(metrics) < 8:
                metrics[k] = v
        if metrics:
            out["summary_metrics"] = metrics
        warnings = payload.get("warnings") or payload.get("anomalies") or payload.get("risk_flags")
        violations = payload.get("blocking_violations")
        if isinstance(warnings, list):
            out["warnings_count"] = len(warnings)
        if isinstance(violations, list):
            out["blocking_violations_count"] = len(violations)
    if retained_path:
        out["retained_path"] = retained_path
    return out


def classify_engine_error(command: str, exit_code: int, stderr_text: str) -> dict[str, Any]:
    """Turn raw Python tracebacks or argparse errors into a structured agent-friendly error contract."""
    low = stderr_text.lower()
    last_lines = [ln.strip() for ln in stderr_text.strip().splitlines() if ln.strip()]
    tail = last_lines[-1] if last_lines else f"Command '{command}' exited with code {exit_code}."

    schema_cmd = f"uncover schema {command}"
    if "filenotfounderror" in low or "no such file or directory" in low or "not found" in low:
        code = "file_not_found"
        retry_class = "user_input"
        retryable = True
        remediation = "Verify the file or directory path exists and is readable, then re-run."
    elif "jsondecodeerror" in low or "expecting value:" in low or "invalid json" in low:
        code = "invalid_json"
        retry_class = "user_input"
        retryable = True
        remediation = f"Fix malformed JSON syntax in the input file. Run `{schema_cmd}` for a valid template."
    elif "keyerror" in low or "attributeerror" in low or "typeerror" in low:
        code = "schema_mismatch"
        retry_class = "schema_fix"
        retryable = True
        remediation = f"Input JSON shape does not match what `{command}` expects. Run `{schema_cmd}` to see the exact schema and minimal example."
    elif "modulenotfounderror" in low or "importerror" in low or "pillow" in low or "no module named" in low:
        code = "missing_optional_tool"
        retry_class = "install_optional"
        retryable = False
        remediation = "Install the optional dependency (e.g., `pip install Pillow` for media/visual engines) or use `uncover doctor --json` to inspect host tools."
    elif "usage:" in low or exit_code == 2:
        code = "invalid_arguments"
        retry_class = "user_input"
        retryable = True
        remediation = f"Check required flags with `uncover {command} --help` or `{schema_cmd}`."
    else:
        code = "engine_failure"
        retry_class = "fatal"
        retryable = False
        remediation = f"Inspect error detail and verify inputs with `uncover {command} --help` or `{schema_cmd}`."

    return {
        "status": "ERROR",
        "error_code": code,
        "retry_class": retry_class,
        "retryable": retryable,
        "command": command,
        "exit_code": exit_code,
        "message": tail[:500],
        "remediation": remediation,
        "schema_command": schema_cmd,
    }


def record_to_case(
    case_dir: Path,
    *,
    stage: str,
    command: str,
    argv: list[str],
    inputs_sha256: dict[str, str],
    raw_output_text: str,
    exit_code: int,
    slug_hint: str,
) -> tuple[str, str, dict[str, Any]]:
    case_dir.mkdir(parents=True, exist_ok=True)
    ev_dir = case_dir / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)

    eid = next_evidence_id(case_dir)
    rel_path = f"evidence/{eid}_{safe_slug(slug_hint)}.json"
    out_file = case_dir / rel_path

    parsed: Any = None
    try:
        parsed = json.loads(raw_output_text)
        out_bytes = (json.dumps(parsed, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    except (json.JSONDecodeError, TypeError):
        out_bytes = (json.dumps({"raw_text": raw_output_text}, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        parsed = {"raw_text": raw_output_text[:400]}

    out_file.write_bytes(out_bytes)
    out_sha = sha256_bytes(out_bytes)
    summary = summarize_payload(parsed, evidence_id=eid, retained_path=rel_path)

    ledger_entry = {
        "evidence_id": eid,
        "timestamp_utc": utc_now_iso(),
        "stage": stage,
        "command": command,
        "argv": argv,
        "inputs_sha256": inputs_sha256,
        "output_path": rel_path,
        "output_sha256": out_sha,
        "exit_code": exit_code,
        "verdict": summary.get("verdict"),
        "publication_eligibility": summary.get("publication_eligibility"),
        "warnings_count": summary.get("warnings_count", 0),
        "blocking_violations_count": summary.get("blocking_violations_count", 0),
        "summary_metrics": summary.get("summary_metrics", {}),
    }
    lp = case_dir / "evidence_ledger.ndjson"
    with lp.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(ledger_entry, ensure_ascii=False) + "\n")
    return eid, rel_path, summary


def emit_result(
    raw_text: str,
    *,
    case_dir: str | None,
    summary_mode: bool,
    output_path: str | None,
    max_bytes: int | None,
    stage: str,
    command: str,
    argv: list[str],
    inputs_sha256: dict[str, str],
    exit_code: int,
    slug_hint: str,
) -> int:
    if output_path:
        op = Path(output_path)
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(raw_text if raw_text.endswith("\n") else raw_text + "\n", encoding="utf-8")

    eid: str | None = None
    rel_path: str | None = None
    summary_obj: dict[str, Any] | None = None

    if case_dir:
        eid, rel_path, summary_obj = record_to_case(
            Path(case_dir),
            stage=stage,
            command=command,
            argv=argv,
            inputs_sha256=inputs_sha256,
            raw_output_text=raw_text,
            exit_code=exit_code,
            slug_hint=slug_hint,
        )

    if summary_mode:
        if summary_obj is None:
            try:
                parsed = json.loads(raw_text)
            except (json.JSONDecodeError, TypeError):
                parsed = {"raw_preview": raw_text[:400]}
            summary_obj = summarize_payload(parsed, evidence_id=eid, retained_path=rel_path)
        print(json.dumps(summary_obj, ensure_ascii=False, indent=2))
    elif max_bytes is not None and len(raw_text.encode("utf-8")) > max_bytes:
        if summary_obj is None:
            try:
                parsed = json.loads(raw_text)
            except (json.JSONDecodeError, TypeError):
                parsed = {"raw_preview": raw_text[:400]}
            summary_obj = summarize_payload(parsed, evidence_id=eid, retained_path=rel_path)
        budget_out = {
            "truncated_by_max_bytes": True,
            "max_bytes": max_bytes,
            "original_bytes": len(raw_text.encode("utf-8")),
            "summary": summary_obj,
            "preview": raw_text[: max(200, max_bytes // 2)],
            "next_hint": (
                f"Full output retained in {rel_path}; inspect with `uncover evidence inspect {case_dir} --id {eid}`."
                if (case_dir and eid)
                else "Re-run with `--case <dir>` to retain full JSON or `--summary` for compact metrics."
            ),
        }
        print(json.dumps(budget_out, ensure_ascii=False, indent=2))
    else:
        sys.stdout.write(raw_text if (not raw_text or raw_text.endswith("\n")) else raw_text + "\n")
    return exit_code


def _json_print(obj: Any, output_path: str | None = None) -> None:
    text = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    if output_path:
        op = Path(output_path)
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(text, encoding="utf-8")
    sys.stdout.write(text)


# ---------------------------------------------------------------------------
# Built-in Subcommands: doctor, schema, setup, selftest
# ---------------------------------------------------------------------------

def cmd_doctor(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="uncover doctor", description="Check runtime, bundled engines, wordlist, skill assets, and optional tools.")
    ap.add_argument("--json", action="store_true", help="Emit JSON output (default).")
    ap.parse_args(argv)

    py_ok = sys.version_info >= (3, 10)
    engines_status: dict[str, Any] = {}
    all_engines_ok = True
    for name in REQUIRED_ENGINES:
        p = ENGINES_DIR / name
        ok = p.is_file()
        all_engines_ok = all_engines_ok and ok
        engines_status[name] = {"available": ok, "size_bytes": p.stat().st_size if ok else 0}

    pil_ok = False
    try:
        import PIL  # noqa: F401
        pil_ok = True
    except ImportError:
        pass

    def _has_bin(name: str) -> str | None:
        return shutil.which(name)

    bundled_wl = ENGINES_DIR / "data" / "english_clean.txt.gz"
    os_dict = Path("/usr/share/dict/american-english")
    skill_md_ok = (SKILL_DIR / "SKILL.md").is_file()
    ref_count = len(list((SKILL_DIR / "references").glob("*.md"))) if (SKILL_DIR / "references").is_dir() else 0

    optional = {
        "bundled_english_wordlist": {
            "available": bundled_wl.is_file(),
            "path": str(bundled_wl) if bundled_wl.is_file() else None,
            "size_bytes": bundled_wl.stat().st_size if bundled_wl.is_file() else 0,
            "note": "Offline clean ENABLE1 English wordlist bundled for M14 cipher enumeration (zero OS dict dependency)",
        },
        "pillow_PIL": {"available": pil_ok, "note": "Optional for EXIF/image-audit & visual-join"},
        "g++": {"available": bool(_has_bin("g++")), "path": _has_bin("g++"), "note": "Optional for build-cpp (C++20 cryptosolver)"},
        "clang++": {"available": bool(_has_bin("clang++")), "path": _has_bin("clang++"), "note": "Alternative C++20 compiler"},
        "exiftool": {"available": bool(_has_bin("exiftool")), "path": _has_bin("exiftool"), "note": "Optional rich media metadata"},
        "c2patool": {"available": bool(_has_bin("c2patool")), "path": _has_bin("c2patool"), "note": "Optional C2PA Content Credentials"},
        "lean": {"available": bool(_has_bin("lean")), "path": _has_bin("lean"), "note": "Optional kernel verification in audit-lean"},
        "lake": {"available": bool(_has_bin("lake")), "path": _has_bin("lake"), "note": "Optional Lean project build verification"},
        "pdftoppm": {"available": bool(_has_bin("pdftoppm")), "path": _has_bin("pdftoppm"), "note": "Optional PDF page rendering"},
        "tesseract": {"available": bool(_has_bin("tesseract")), "path": _has_bin("tesseract"), "note": "Optional OCR helper"},
        "ffprobe": {"available": bool(_has_bin("ffprobe")), "path": _has_bin("ffprobe"), "note": "Optional video frame-rate inspection"},
        "os_american_english_dict": {"available": os_dict.is_file(), "path": str(os_dict) if os_dict.is_file() else None, "note": "Optional OS dictionary fallback"},
    }

    report = {
        "version": VERSION,
        "status": "OK" if (py_ok and all_engines_ok) else "MISSING_REQUIRED_COMPONENTS",
        "python": {
            "version": sys.version.split()[0],
            "executable": sys.executable,
            "ok": py_ok,
        },
        "skill_dir": str(SKILL_DIR),
        "skill_assets": {
            "skill_md_available": skill_md_ok,
            "reference_guides_count": ref_count,
        },
        "engines_dir": str(ENGINES_DIR),
        "engines_required_count": len(REQUIRED_ENGINES),
        "engines_available_count": sum(1 for v in engines_status.values() if v["available"]),
        "engines": engines_status,
        "optional_tools": optional,
    }
    _json_print(report)
    return 0 if (py_ok and all_engines_ok) else 1


def _load_schema_catalog() -> dict[str, dict[str, Any]]:
    if str(ENGINES_DIR) not in sys.path:
        sys.path.insert(0, str(ENGINES_DIR))
    import _schemas  # type: ignore
    return _schemas.SCHEMA_CATALOG


def cmd_schema(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="uncover schema", description="Show exact JSON/CSV input schemas and minimal examples for Uncover commands.")
    ap.add_argument("target", nargs="*", help="Command name, e.g. 'adjudicate ach' or 'science fade-screen'.")
    ap.add_argument("--all", action="store_true", help="List all documented schemas.")
    args = ap.parse_args(argv)

    catalog = _load_schema_catalog()
    if args.all or not args.target:
        summary = {
            "available_schemas_count": len(catalog),
            "usage": "uncover schema <command> [subcommand]",
            "commands": {k: {"command": v["command"], "required_flags": v["required_flags"]} for k, v in sorted(catalog.items())},
        }
        _json_print(summary)
        return 0

    key = " ".join(args.target).strip().lower()
    if key in catalog:
        _json_print({"command_key": key, **catalog[key]})
        return 0

    # Partial prefix match
    matches = {k: v for k, v in catalog.items() if k.startswith(key) or key in k}
    if len(matches) == 1:
        k, v = next(iter(matches.items()))
        _json_print({"command_key": k, **v})
        return 0
    if matches:
        _json_print({"query": key, "matching_schemas": sorted(matches.keys()), "hint": "Specify one exact command key above."})
        return 0

    _json_print({
        "status": "ERROR",
        "error_code": "schema_not_found",
        "query": key,
        "available_keys": sorted(catalog.keys()),
    })
    return 1


CLIENT_TARGETS: dict[str, tuple[str, str]] = {
    # client -> (user_relative_to_home, project_relative_to_project_dir)
    "claude-code": (".claude/skills/uncover-anything", ".claude/skills/uncover-anything"),
    "codex": (".codex/skills/uncover-anything", ".codex/skills/uncover-anything"),
    "cursor": (".cursor/skills/uncover-anything", ".cursor/skills/uncover-anything"),
    "antigravity": (".gemini/antigravity/skills/uncover-anything", ".agents/skills/uncover-anything"),
    "gemini-cli": (".gemini/skills/uncover-anything", ".gemini/skills/uncover-anything"),
    "opencode": (".config/opencode/skills/uncover-anything", ".opencode/skills/uncover-anything"),
    "windsurf": (".codeium/windsurf/skills/uncover-anything", ".windsurf/skills/uncover-anything"),
}


def cmd_setup(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        prog="uncover setup",
        description="Install/register the uncover-anything Agent Skill into Claude Code, Codex, Cursor, Antigravity, Gemini CLI, OpenCode, or Windsurf (Windows/macOS/Linux native, no symlinks).",
    )
    ap.add_argument(
        "--client",
        required=True,
        choices=[*sorted(CLIENT_TARGETS.keys()), "all"],
        help="Target AI coding client (or 'all').",
    )
    ap.add_argument("--scope", choices=["user", "project"], default="user", help="Install at user home scope or inside --project-dir (default: user).")
    ap.add_argument("--project-dir", default=".", help="Project root directory when --scope project.")
    ap.add_argument("--dry-run", action="store_true", help="Show planned install paths without copying files.")
    ap.add_argument("--yes", action="store_true", help="Non-interactive confirmation (always enabled in CLI).")
    args = ap.parse_args(argv)

    if not (SKILL_DIR / "SKILL.md").is_file():
        _json_print({
            "status": "ERROR",
            "error_code": "missing_skill_assets",
            "skill_dir": str(SKILL_DIR),
            "remediation": "Reinstall uncover-anything from a complete wheel or git checkout containing SKILL.md and references/.",
        })
        return 1

    clients = sorted(CLIENT_TARGETS.keys()) if args.client == "all" else [args.client]
    base = Path.home() if args.scope == "user" else Path(args.project_dir).expanduser().resolve()
    stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    results: list[dict[str, Any]] = []

    def _ignore(_src: str, names: list[str]) -> set[str]:
        return {n for n in names if n == "__pycache__" or n.endswith(".pyc")}

    for cli_name in clients:
        rel_user, rel_proj = CLIENT_TARGETS[cli_name]
        dest = (base / (rel_user if args.scope == "user" else rel_proj)).resolve()
        if dest == SKILL_DIR.resolve():
            results.append({"client": cli_name, "destination": str(dest), "action": "already_in_place"})
            continue
        backup_path: str | None = None
        if args.dry_run:
            results.append({
                "client": cli_name,
                "source": str(SKILL_DIR),
                "destination": str(dest),
                "would_backup_existing": dest.exists(),
                "action": "dry_run",
            })
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            bk = dest.parent / f"{dest.name}.bak.{stamp}"
            shutil.move(str(dest), str(bk))
            backup_path = str(bk)
        dest.mkdir(parents=True, exist_ok=True)
        for item in ("SKILL.md", "references", "evals", "scripts"):
            src_item = SKILL_DIR / item
            dst_item = dest / item
            if src_item.is_dir():
                shutil.copytree(src_item, dst_item, ignore=_ignore)
            elif src_item.is_file():
                shutil.copy2(src_item, dst_item)
        results.append({
            "client": cli_name,
            "destination": str(dest),
            "backup_created": backup_path,
            "action": "installed",
        })

    _json_print({
        "status": "DRY_RUN" if args.dry_run else "INSTALLED",
        "version": VERSION,
        "scope": args.scope,
        "source_skill_dir": str(SKILL_DIR),
        "targets": results,
    })
    return 0


def _make_synthetic_pdf(path: Path) -> None:
    stream = zlib.compress(b"BT /F1 12 Tf 72 700 Td (CONFIDENTIAL MEMO 1962) Tj ET\n0 0 0 rg 70 695 160 18 re f\n")
    parts = [
        b"%PDF-1.4\n",
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /Contents 4 0 R >> endobj\n",
        f"4 0 obj << /Length {len(stream)} /Filter /FlateDecode >> stream\n".encode("ascii") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Author (Test Analyst) /Creator (Synthetic) /CreationDate (D:20200101000000Z) /ModDate (D:20240101000000Z) >> endobj\n",
        b"%%EOF\n",
    ]
    path.write_bytes(b"".join(parts))


def cmd_selftest(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="uncover selftest", description="Run fast (<4s) zero-network end-to-end verification of Uncover Anything.")
    ap.add_argument("--json", action="store_true", help="Emit JSON output (default).")
    ap.parse_args(argv)

    checks: list[dict[str, Any]] = []

    def _run_self(sub_argv: list[str]) -> tuple[int, str, str]:
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "uncover.py"), *sub_argv],
            capture_output=True,
            text=True,
            env=_subprocess_env(),
        )
        return proc.returncode, proc.stdout, proc.stderr

    def _record(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check": name, "passed": bool(ok), "detail": detail})

    with tempfile.TemporaryDirectory(prefix="uncover_selftest_") as td:
        tmp = Path(td)

        # 1. Doctor
        rc, out, _ = _run_self(["doctor", "--json"])
        doc = json.loads(out) if out.strip().startswith("{") else {}
        _record("doctor_all_assets", rc == 0 and doc.get("status") == "OK", f"engines={doc.get('engines_available_count')}/{doc.get('engines_required_count')}")

        # 2. Z13 offline unicity gate with bundled wordlist
        z13 = tmp / "z13.txt"
        z13.write_text("AEN⊕8K8M8⊥NAM\n", encoding="utf-8")
        rc, out, _ = _run_self(["gate", "cipher", "--input", str(z13), "--cipher-model", "homophonic", "--alphabet-size", "26"])
        zdata = json.loads(out) if out.strip().startswith("{") else {}
        _record("z13_offline_stop_below_unicity", rc == 0 and zdata.get("verdict") == "STOP_BELOW_UNICITY", f"verdict={zdata.get('verdict')}")

        # 3. Universal inspect (PDF + ZIP + SQLite + EML)
        pdf_p = tmp / "memo.pdf"
        _make_synthetic_pdf(pdf_p)
        rc, out, _ = _run_self(["inspect", "--input", str(pdf_p), "--extract-text"])
        pdata = json.loads(out) if out.strip().startswith("{") else {}
        _record("inspect_pdf_redaction_and_text", rc == 0 and pdata.get("detected_kind") == "pdf" and "CONFIDENTIAL MEMO" in (pdata.get("extracted_text_preview") or ""), f"anomalies={len(pdata.get('anomalies', []))}")

        zp = tmp / "bundle.zip"
        with zipfile.ZipFile(zp, "w") as zf:
            zf.writestr("notes.txt", "hello")
        rc, out, _ = _run_self(["inspect", "--input", str(zp)])
        zinfo = json.loads(out) if out.strip().startswith("{") else {}
        _record("inspect_zip", rc == 0 and zinfo.get("detected_kind") == "zip", f"members={zinfo.get('member_count')}")

        dbp = tmp / "sample.sqlite"
        con = sqlite3.connect(str(dbp))
        con.execute("CREATE TABLE items (id INT, label TEXT)")
        con.execute("INSERT INTO items VALUES (1, 'alpha')")
        con.commit()
        con.close()
        rc, out, _ = _run_self(["inspect", "--input", str(dbp)])
        sinfo = json.loads(out) if out.strip().startswith("{") else {}
        _record("inspect_sqlite_readonly", rc == 0 and sinfo.get("detected_kind") == "sqlite", f"tables={sinfo.get('table_count')}")

        # 4. Universal ingest on PDF, generic JSON, and directory
        gj = tmp / "generic.json"
        gj.write_text('{"observations": [1, 2, 3]}\n', encoding="utf-8")
        rc_pdf, _, _ = _run_self(["ingest", "--input", str(pdf_p), "--dry-run"])
        rc_json, _, _ = _run_self(["ingest", "--input", str(gj), "--dry-run"])
        rc_dir, _, _ = _run_self(["ingest", "--input", str(tmp), "--dry-run"])
        _record("ingest_pdf_json_dir", rc_pdf == 0 and rc_json == 0 and rc_dir == 0, f"rcs=({rc_pdf},{rc_json},{rc_dir})")

        # 5. Forensics collate + csv-profile + math eval
        f1 = tmp / "left.txt"
        f2 = tmp / "right.txt"
        f1.write_text("the quick brown fox jumped over the sleeping hound in winter", encoding="utf-8")
        f2.write_text("in 1712 the quick brown fox jumped over the sleeping hound silently", encoding="utf-8")
        rc_col, out_col, _ = _run_self(["forensics", "collate", "--left", str(f1), "--right", str(f2)])
        col_d = json.loads(out_col) if out_col.strip().startswith("{") else {}

        csvp = tmp / "ledger.csv"
        csvp.write_text("id,amount\n1,100\n2,250\n3,100\n3,100\n", encoding="utf-8")
        rc_csv, out_csv, _ = _run_self(["forensics", "csv-profile", "--input", str(csvp)])
        csv_d = json.loads(out_csv) if out_csv.strip().startswith("{") else {}

        rc_math, out_math, _ = _run_self(["math", "eval", "--expr", "zeta(2)", "--compare", "pi**2/6", "--digits", "30"])
        math_d = json.loads(out_math) if out_math.strip().startswith("{") else {}
        _record(
            "forensics_and_math_eval",
            rc_col == 0 and col_d.get("longest_verbatim_span_words", 0) >= 7
            and rc_csv == 0 and csv_d.get("duplicate_row_count") == 1
            and rc_math == 0 and math_d.get("verdict") == "NUMERICALLY_CONSISTENT",
            f"span={col_d.get('longest_verbatim_span_words')}, dups={csv_d.get('duplicate_row_count')}, math={math_d.get('verdict')}",
        )

        # 6. Built-in schema + structured error contract
        rc_sch, out_sch, _ = _run_self(["schema", "adjudicate", "ach"])
        rc_err, out_err, _ = _run_self(["science", "fade-screen", "--input", str(tmp / "does_not_exist.json")])
        err_d = json.loads(out_err) if out_err.strip().startswith("{") else {}
        _record(
            "schema_and_structured_errors",
            rc_sch == 0 and "minimal_example" in out_sch and rc_err != 0 and err_d.get("error_code") == "file_not_found",
            f"error_code={err_d.get('error_code')}",
        )

        # 7. Full mini case lifecycle + custody tamper detection
        case_dir = tmp / "mini_case"
        rc1, _, _ = _run_self(["init", str(case_dir), "--title", "SelfTest Case", "--question", "Verify pipeline"])
        rc2, _, _ = _run_self(["ingest", "--input", str(pdf_p), "--artifact-id", "MEMO_01", "--physical-collection-id", "COLL_TEST", "--case", str(case_dir), "--summary"])
        rc3, _, _ = _run_self(["source", "add", str(case_dir), "--id", "SRC-001", "--source-type", "original_document", "--physical-collection-id", "COLL_TEST"])
        rc4, _, _ = _run_self(["claim", "add", str(case_dir), "--assertion", "Synthetic PDF contains memo text", "--epistemic-type", "observed", "--source-id", "SRC-001", "--central"])
        rc5, _, _ = _run_self(["unknown", "add", str(case_dir), "--summary", "Original physical archive not visited", "--category", "offline_archive"])
        rc6, _, _ = _run_self(["scaffold-audit", str(case_dir)])
        draft_p = case_dir / "report_draft.md"
        draft_p.write_text(
            "# SelfTest Case\n\n## Executive Summary\nStatus: NOVELTY_UNVERIFIED. Open gap UNK-001.\n\n"
            "## Observed Evidence\n- Cited EVID-001.\n\n## Open Unknowns & Limitations\n- UNK-001 remains open.\n",
            encoding="utf-8",
        )
        rc7, out_rc, _ = _run_self(["report-check", str(case_dir), "--report", str(draft_p)])
        rc8, _, _ = _run_self(["integrity", "full-audit", "--input", str(case_dir / "audits" / "publication_manifest.json"), "--report", str(draft_p), "--case", str(case_dir), "--summary"])
        rc9, _, _ = _run_self(["adjudicate", "ach", "--input", str(case_dir / "audits" / "ach_case.json"), "--case", str(case_dir), "--summary"])
        rc10, out_ver, _ = _run_self(["evidence", "verify", str(case_dir), "--json"])
        ver_d = json.loads(out_ver) if out_ver.strip().startswith("{") else {}

        # Tamper test: modify EVID-001 file and verify custody fails
        ev_files = sorted((case_dir / "evidence").glob("EVID-001_*.json"))
        tamper_caught = False
        if ev_files:
            ev_files[0].write_text('{"tampered": true}\n', encoding="utf-8")
            rc_t, out_t, _ = _run_self(["evidence", "verify", str(case_dir), "--json"])
            t_d = json.loads(out_t) if out_t.strip().startswith("{") else {}
            tamper_caught = rc_t != 0 and t_d.get("verdict") == "FAIL_CUSTODY_TAMPERED_OR_MISSING"

        _record(
            "case_lifecycle_and_tamper_detection",
            all(x == 0 for x in (rc1, rc2, rc3, rc4, rc5, rc6, rc7, rc8, rc9, rc10))
            and ver_d.get("verdict") == "PASS_CUSTODY_INTACT"
            and tamper_caught,
            f"verify={ver_d.get('verdict')}, tamper_caught={tamper_caught}",
        )

    passed = sum(1 for c in checks if c["passed"])
    all_ok = passed == len(checks)
    _json_print({
        "verdict": "PASS_SELFTEST" if all_ok else "FAIL_SELFTEST",
        "version": VERSION,
        "checks_passed": passed,
        "checks_total": len(checks),
        "checks": checks,
    })
    return 0 if all_ok else 1


# ---------------------------------------------------------------------------
# Case Workspace & Incremental Builders (init, route, status, source, claim, unknown, report-check, evidence, scaffold-audit)
# ---------------------------------------------------------------------------

def cmd_init(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="uncover init", description="Initialize an investigation case workspace.")
    ap.add_argument("case_dir", help="Target directory for the case workspace.")
    ap.add_argument("--title", required=True, help="Short case title.")
    ap.add_argument("--question", required=True, help="Central research question.")
    ap.add_argument(
        "--domain",
        default="auto",
        choices=["auto", "cipher", "script", "historical", "forensics", "science", "math", "cold-case"],
        help="Primary investigation domain.",
    )
    args = ap.parse_args(argv)

    case_dir = Path(args.case_dir).resolve()
    for sub in ("raw", "evidence", "analysis", "audits", "exhibits"):
        (case_dir / sub).mkdir(parents=True, exist_ok=True)

    case_meta = {
        "schema": "uncover-anything/case-v3.1",
        "case_id": safe_slug(args.title).upper(),
        "title": args.title,
        "question": args.question,
        "domain": args.domain,
        "created_utc": utc_now_iso(),
        "novelty_default": "NOVELTY_UNVERIFIED",
    }
    case_json = case_dir / "case.json"
    if not case_json.exists():
        case_json.write_text(json.dumps(case_meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    for fname, default_content in (
        ("evidence_ledger.ndjson", ""),
        ("unknowns.json", json.dumps({"unknowns": []}, indent=2) + "\n"),
        ("sources.json", json.dumps({"sources": []}, indent=2) + "\n"),
        ("claims.json", json.dumps({"claims": []}, indent=2) + "\n"),
    ):
        fp = case_dir / fname
        if not fp.exists():
            fp.write_text(default_content, encoding="utf-8")

    draft = case_dir / "report_draft.md"
    if not draft.exists():
        draft.write_text(
            f"# {args.title}\n\n"
            "## Executive Summary\n\n"
            f"**Research question:** {args.question}\n\n"
            "**Status:** Work in progress (`NOVELTY_UNVERIFIED`). All unresolved uncertainties remain visible here.\n\n"
            "## Observed Evidence\n\n"
            "- Cite exact `EVID-NNN` records and SHA-256 digests.\n\n"
            "## Inferred Hypotheses & Alternative Explanations\n\n"
            "- Separate observation from causal mechanism and include null/hoax alternatives.\n\n"
            "## Open Unknowns & Limitations\n\n"
            "- List every unresolved `UNK-NNN` item, paywalled source, or unverified archive.\n",
            encoding="utf-8",
        )

    _json_print({"status": "INITIALIZED", "case_dir": str(case_dir), "case": case_meta})
    return 0


def _sniff_magic(path: Path) -> str:
    try:
        with path.open("rb") as fh:
            head = fh.read(32)
    except OSError:
        return "unreadable"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head.startswith((b"II*\x00", b"MM\x00*")):
        return "tiff"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return "webp"
    if head.startswith(b"%PDF-"):
        return "pdf"
    if len(head) >= 8 and head[4:8] == b"ftyp":
        return "mp4_or_mov"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "mkv"
    if head.startswith(b"RIFF") and head[8:12] == b"AVI ":
        return "avi"
    if head.startswith(b"SQLite format 3\x00"):
        return "sqlite"
    if head.startswith(b"PK\x03\x04"):
        return "zip"
    if head.startswith((b"\x1f\x8b", b"BZh", b"\xfd7zXZ\x00")):
        return "archive"
    if b"\x00" in head:
        return "binary"
    return "text_or_other"


def cmd_route(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="uncover route", description="Inspect a target and return the recommended Uncover lane and first moves.")
    ap.add_argument("target", help="Local file, directory, URL, or raw literal string.")
    ap.add_argument("--question", default="", help="Optional investigation question.")
    ap.add_argument("--json", action="store_true", help="Emit JSON output (default).")
    args = ap.parse_args(argv)

    raw_target = args.target
    q = args.question.lower()
    p = Path(raw_target)

    target_kind = "literal_text"
    domain_lane = "General Investigation"
    feasibility_required = False
    first_moves: list[str] = []
    reference_guide = "references/workflow-and-evidence.md"
    pitfalls: list[str] = []

    if raw_target.startswith(("http://", "https://")):
        target_kind = "url"
        domain_lane = "Archive Accessibility, Prior-Art & Viral-Claim Check"
        first_moves = [
            f'uncover check-archive --url "{raw_target}" --case ./case --summary',
            f'uncover search-prior-art --query "{args.question or "<keywords>"}" --sources arxiv,crossref,openalex,ia,wayback,wikidata --case ./case --summary',
        ]
        if "github.com/" in raw_target.lower():
            m_gh = re.search(r"github\.com/([^/]+/[^/?#]+)", raw_target)
            if m_gh:
                first_moves.insert(0, f'uncover check-github-repo --repo "{m_gh.group(1)}" --query "{args.question or "<keywords>"}" --include-prs --case ./case --summary')
        reference_guide = "references/archive-and-prior-art.md"
        pitfalls = [
            "Never treat HTTP 401/402/403/timeout/paywall as proof of absence.",
            "Do not bypass paywalls, CAPTCHAs, or authentication gates.",
        ]
    elif p.is_dir():
        target_kind = "directory"
        lean_files = list(p.glob("*.lean"))
        has_lake = (p / "lakefile.lean").exists() or (p / "lakefile.toml").exists()
        if lean_files or has_lake:
            domain_lane = "Lane E: Formal Math & Lean 4 Proof Audit"
            first_moves = [
                f'uncover math audit-lean --input "{p}" --case ./case --summary',
            ]
            reference_guide = "references/science-and-math.md"
            pitfalls = [
                "Check for sorry, admit, custom axiom, unsafe, implemented_by, and native_decide.",
                "Verify theorem statement matches the intended conjecture (watch for vacuous definitions).",
            ]
        else:
            domain_lane = "Multi-Artifact Investigation Folder"
            first_moves = [
                f'uncover inspect --input "{p}" --case ./case --summary',
                f'uncover ingest --input "{p}" --schema auto --artifact-id DIR_01 --source-type digitized_reproduction --physical-collection-id COLL_01 --retrieval-status success --case ./case --summary',
            ]
            reference_guide = "references/workflow-and-evidence.md"
            pitfalls = [
                "Hash all raw sources before analysis; keep duplicate mirrors under one physical_collection_id.",
            ]
    elif p.is_file():
        magic = _sniff_magic(p)
        ext = p.suffix.lower()
        target_kind = f"file:{ext or magic}"
        if ext == ".lean":
            domain_lane = "Lane E: Formal Math & Lean 4 Proof Audit"
            first_moves = [f'uncover math audit-lean --input "{p}" --case ./case --summary']
            reference_guide = "references/science-and-math.md"
            pitfalls = ["News headlines or passing grep never substitute for audit-lean + kernel check."]
        elif magic == "pdf" or ext == ".pdf":
            domain_lane = "Stage 1/3: Primary PDF Custody & Forensic Inspection"
            first_moves = [
                f'uncover ingest --input "{p}" --schema auto --artifact-id PDF_01 --source-type digitized_reproduction --physical-collection-id COLL_01 --retrieval-status success --case ./case --summary',
                f'uncover inspect --input "{p}" --extract-text --case ./case --summary',
            ]
            reference_guide = "references/workflow-and-evidence.md"
            pitfalls = [
                "Check incremental %%EOF edit count, XMP/Info timestamp mismatches, and black-box redaction text overlap.",
                "Always inspect rendered page images (pdftoppm) for scanned tables and OCR traps.",
            ]
        elif ext in (".docx", ".xlsx", ".pptx", ".epub"):
            domain_lane = "Stage 1/3: Office / EPUB Document Forensics"
            first_moves = [
                f'uncover ingest --input "{p}" --schema auto --artifact-id DOC_01 --source-type original_document --physical-collection-id COLL_01 --retrieval-status success --case ./case --summary',
                f'uncover inspect --input "{p}" --extract-text --case ./case --summary',
            ]
            reference_guide = "references/workflow-and-evidence.md"
            pitfalls = ["Inspect tracked deletions, comments, hidden sheets, and speaker notes before trusting visual exports."]
        elif magic == "sqlite" or ext in (".sqlite", ".sqlite3", ".db"):
            domain_lane = "Stage 1/3: Read-Only SQLite Database Forensics"
            first_moves = [
                f'uncover ingest --input "{p}" --schema auto --artifact-id DB_01 --source-type original_document --physical-collection-id COLL_01 --retrieval-status success --case ./case --summary',
                f'uncover inspect --input "{p}" --case ./case --summary',
            ]
            reference_guide = "references/forensics-and-entities.md"
            pitfalls = ["Always inspect SQLite files in strict read-only URI mode (?mode=ro) and check for companion -wal/-shm files."]
        elif ext == ".eml":
            domain_lane = "Stage 1/3: Email Header & Provenance Forensics"
            first_moves = [
                f'uncover ingest --input "{p}" --schema auto --artifact-id EML_01 --source-type original_document --physical-collection-id COLL_01 --retrieval-status success --case ./case --summary',
                f'uncover inspect --input "{p}" --extract-text --case ./case --summary',
            ]
            reference_guide = "references/forensics-and-entities.md"
            pitfalls = ["Verify Return-Path, Reply-To, Received hop chain, and SPF/DKIM/DMARC flags; From headers alone are trivially spoofed."]
        elif ext in (".html", ".htm", ".har"):
            domain_lane = "Stage 1/3: Web Page / HAR Capture Forensics"
            first_moves = [
                f'uncover ingest --input "{p}" --schema auto --artifact-id WEB_01 --source-type digitized_reproduction --physical-collection-id COLL_01 --retrieval-status success --case ./case --summary',
                f'uncover inspect --input "{p}" --case ./case --summary',
            ]
            reference_guide = "references/workflow-and-evidence.md"
            pitfalls = ["Check HTML comments, JSON-LD metadata, and third-party request origins."]
        elif magic in ("zip", "archive") or ext in (".zip", ".tar", ".tgz", ".gz", ".bz2", ".xz"):
            domain_lane = "Stage 1/3: Archive Container Triage"
            first_moves = [
                f'uncover ingest --input "{p}" --schema auto --artifact-id ARC_01 --source-type digitized_reproduction --physical-collection-id COLL_01 --retrieval-status success --case ./case --summary',
                f'uncover inspect --input "{p}" --case ./case --summary',
            ]
            reference_guide = "references/workflow-and-evidence.md"
            pitfalls = ["Inspect member list, compression ratios, and path-traversal markers before extracting."]
        elif magic in ("png", "jpeg", "tiff", "webp", "gif") or ext in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".gif"):
            domain_lane = "Lane C/A: Image Forensics or Visual Fragment Join"
            first_moves = [
                f'uncover ingest --input "{p}" --schema auto --artifact-id IMG_01 --source-type digitized_reproduction --physical-collection-id COLL_01 --retrieval-status success --case ./case --summary',
                f'uncover inspect --input "{p}" --case ./case --summary',
                f'uncover forensics image-audit --input "{p}" --case ./case --summary',
            ]
            reference_guide = "references/forensics-and-entities.md"
            pitfalls = [
                "Do not trust raw general VLMs for primary diplomatic transcription of ancient/handwritten sources.",
                "Check for trailing bytes after JPEG FFD9 / PNG IEND and extension-vs-magic mismatches.",
            ]
        elif magic in ("mp4_or_mov", "mkv", "avi") or ext in (".mp4", ".mov", ".mkv", ".avi"):
            domain_lane = "Lane C: Video Kinematics & Photogrammetry"
            first_moves = [
                f'uncover ingest --input "{p}" --schema auto --artifact-id VID_01 --source-type digitized_reproduction --physical-collection-id COLL_01 --retrieval-status success --case ./case --summary',
                'uncover forensics video-gravity --input ./trajectory.json --case ./case --summary',
            ]
            reference_guide = "references/forensics-and-entities.md"
            pitfalls = [
                "Propagate both trajectory-fit and scale uncertainties.",
                "Treat silent-video lip-reading as high-homophene ambiguity.",
            ]
        elif ext in (".csv", ".tsv"):
            header: list[str] = []
            delim = "\t" if ext == ".tsv" else ","
            try:
                with p.open("r", encoding="utf-8", errors="replace") as fh:
                    header = [c.strip().lower() for c in next(csv.reader(fh, delimiter=delim), [])]
            except Exception:
                pass
            domain_lane = "Lane B/C: Tabular Profiling, Linkage, Benford & Spatiotemporal Audit"
            moves = [
                f'uncover ingest --input "{p}" --schema auto --artifact-id TBL_01 --source-type digitized_reproduction --physical-collection-id COLL_01 --retrieval-status success --case ./case --summary',
                f'uncover forensics csv-profile --input "{p}" --case ./case --summary',
            ]
            if any(k in h for h in header for k in ("name", "person", "dob", "alias")):
                moves.append(f'uncover graph link --input "{p}" --id-col record_id --fields "full_name:name,dob:id_or_date,city:text" --threshold 0.80 --case ./case --summary')
            if any(k in h for h in header for k in ("amount", "value", "total", "price", "invoice")):
                moves.append(f'uncover forensics benford --input "{p}" --column amount --case ./case --summary')
            if any(k in h for h in header for k in ("lat", "lon", "date", "case", "unsolved")):
                moves.append(f'uncover forensics map-cluster --input "{p}" --min-unsolved 3 --case ./case --summary')
            first_moves = moves
            reference_guide = "references/forensics-and-entities.md"
            pitfalls = [
                "Benford firewall rejects N < 50, span < 1.5 orders of magnitude, or assigned IDs.",
                "MAP clusters and Benford flags are triage pointers, never standalone proof.",
            ]
        elif ext == ".json":
            try:
                obj = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                obj = {}
            keys = set(obj.keys()) if isinstance(obj, dict) else set()
            if keys & {"claim_registry", "source_lineage", "adversarial_review"}:
                domain_lane = "Stage 4/5: Integrity & Publication Gate Audit"
                first_moves = [
                    f'uncover integrity full-audit --input "{p}" --report ./case/report_draft.md --case ./case --summary',
                    f'uncover adjudicate publication-gate --manifest "{p}" --report ./case/report_draft.md --case ./case --summary',
                ]
                reference_guide = "references/integrity-and-publication-gate.md"
            elif {"hypotheses", "evidence"} <= keys:
                domain_lane = "Stage 5: Orthogonal Heuer ACH Adjudication"
                first_moves = [f'uncover adjudicate ach --input "{p}" --case ./case --summary']
                reference_guide = "references/integrity-and-publication-gate.md"
            elif keys & {"observations", "epochs", "flux", "lightcurve", "miri", "spike_controls", "field_sources"}:
                domain_lane = "Lane D: Scientific Archive Anomaly Mining"
                first_moves = [f'uncover science fade-screen --input "{p}" --case ./case --summary']
                reference_guide = "references/science-and-math.md"
                pitfalls = ["Reject sentinels/EARTH-CALIB/chip gaps and run >=30 matched controls before claiming anomalies."]
            elif keys & {"lhs", "rhs", "basis", "constants"}:
                domain_lane = "Lane E: Experimental Math Verification"
                first_moves = [f'uncover math verify-identity --input "{p}" --case ./case --summary']
                reference_guide = "references/science-and-math.md"
                pitfalls = ["Numerical match != proof; require blind digit holdout for LLL relations."]
            elif keys & {"cords", "khipu", "entries", "ledger"}:
                domain_lane = "Lane A: Archaic Bookkeeping & Khipu Sum Audit"
                first_moves = [f'uncover decipher audit-ledger --input "{p}" --system khipu_physical --case ./case --summary']
                reference_guide = "references/decipherment-and-ciphers.md"
            elif keys & {"edges", "nodes"}:
                domain_lane = "Lane B: Bi-Temporal Knowledge Graph"
                first_moves = [f'uncover graph ingest --db ./case/analysis/vault.sqlite --input "{p}" --auto-supersede --case ./case --summary']
                reference_guide = "references/forensics-and-entities.md"
            else:
                domain_lane = "Stage 1: Structured JSON Artifact"
                first_moves = [
                    f'uncover ingest --input "{p}" --schema auto --artifact-id JSON_01 --source-type secondary_publication --physical-collection-id COLL_01 --retrieval-status success --case ./case --summary',
                ]
        elif ext in (".atf", ".xml"):
            domain_lane = "Lane A: Ancient Script / EpiDoc Decipherment"
            feasibility_required = True
            first_moves = [
                f'uncover ingest --input "{p}" --schema auto --artifact-id TXT_01 --source-type digitized_reproduction --physical-collection-id COLL_01 --retrieval-status success --case ./case --summary',
                f'uncover gate script --input "{p}" --gelb-type III --draws 1000 --seed 42 --case ./case --summary',
            ]
            reference_guide = "references/decipherment-and-ciphers.md"
            pitfalls = ["Strip XML/POS editorial noise before grounding; preserve unknown signs verbatim as [UNDECIPHERED:...]."]
        elif magic == "binary":
            domain_lane = "Stage 1/3: Binary Artifact Inspection"
            first_moves = [
                f'uncover ingest --input "{p}" --schema auto --artifact-id BIN_01 --source-type original_document --physical-collection-id COLL_01 --retrieval-status success --case ./case --summary',
                f'uncover inspect --input "{p}" --case ./case --summary',
            ]
            reference_guide = "references/workflow-and-evidence.md"
            pitfalls = ["For software reverse engineering (ELF/PE/Mach-O/APK), pair with a dedicated binary RE tool."]
        else:
            try:
                content = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                content = ""
            stripped = content.strip()
            words = stripped.split()
            lines = [ln for ln in stripped.splitlines() if ln.strip()]
            if ext == ".cipher" or (0 < len(stripped) < 80 and "cipher" in q) or (0 < len(stripped) < 80 and re.fullmatch(r"[A-Za-z0-9⊕⊥+\-*/\s]+", stripped) and len(words) <= 4):
                domain_lane = "Lane A: Short Cryptogram / Cipher (Gate Mandatory)"
                feasibility_required = True
                first_moves = [
                    f'uncover gate cipher --input "{p}" --cipher-model homophonic --alphabet-size 26 --case ./case --summary',
                    f'uncover decipher initialism-bayes --text "{stripped[:60]}" --case ./case --summary',
                ]
                reference_guide = "references/decipherment-and-ciphers.md"
                pitfalls = ["STOP immediately if STOP_BELOW_UNICITY triggers; do not chase pareidolia on <50-char strings."]
            elif len(words) >= 500:
                domain_lane = "Lane C: Stylometry, Collation & Authorship Audit"
                first_moves = [
                    f'uncover forensics stylometry-attribute --questioned "{p}" --candidates ./candidates.json --impostors ./impostors.json --mfw 150 --draws 100 --seed 42 --case ./case --summary',
                    f'uncover forensics collate --left "{p}" --right ./comparison.txt --case ./case --summary',
                ]
                reference_guide = "references/forensics-and-entities.md"
                pitfalls = ["Texts under 2,000 words trigger reliability warning; use open-set General Impostors only."]
            elif len(lines) >= 2 and all(len(ln.split()) >= 2 for ln in lines[:5]):
                domain_lane = "Lane A: Unknown Script / Inscription Corpus (Gate Mandatory)"
                feasibility_required = True
                first_moves = [f'uncover gate script --input "{p}" --gelb-type III --draws 1000 --seed 42 --case ./case --summary']
                reference_guide = "references/decipherment-and-ciphers.md"
                pitfalls = ["Deduplicate identical inscriptions and preserve line breaks before computing entropy/M07."]
            else:
                domain_lane = "Lane A: Text / Cipher Triage"
                feasibility_required = True
                first_moves = [f'uncover gate cipher --input "{p}" --cipher-model monoalphabetic --alphabet-size 26 --case ./case --summary']
                reference_guide = "references/decipherment-and-ciphers.md"
    else:
        stripped = raw_target.strip()
        if len(stripped) < 120:
            domain_lane = "Lane A: Short Cryptogram / Literal String (Gate Mandatory)"
            feasibility_required = True
            first_moves = [
                f'uncover gate cipher --text "{stripped}" --cipher-model homophonic --alphabet-size 26 --case ./case --summary',
                f'uncover decipher initialism-bayes --text "{stripped}" --case ./case --summary',
            ]
            reference_guide = "references/decipherment-and-ciphers.md"
            pitfalls = [
                "Check Shannon unicity (U = H(K)/D) before running any solver.",
                "Test word-initialism Bayes Factor before assuming a transposition cipher on <80-char uppercase strings.",
            ]
        else:
            first_moves = [
                "Save the target text to ./case/raw/target.txt, hash with uncover ingest, then re-run uncover route.",
            ]

    _json_print({
        "target": raw_target,
        "target_kind": target_kind,
        "domain_lane": domain_lane,
        "feasibility_gate_required": feasibility_required,
        "first_moves": first_moves,
        "reference_guide": reference_guide,
        "pitfalls": pitfalls,
    })
    return 0


def cmd_status(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="uncover status", description="Summarize case progress, ledger verdicts, sources, claims, open unknowns, and next step.")
    ap.add_argument("case_dir", help="Case workspace directory.")
    ap.add_argument("--json", action="store_true", help="Emit JSON output (default).")
    args = ap.parse_args(argv)

    case_dir = Path(args.case_dir).resolve()
    case_meta = json.loads((case_dir / "case.json").read_text(encoding="utf-8")) if (case_dir / "case.json").exists() else {}
    entries = read_ledger(case_dir)
    unk_data = json.loads((case_dir / "unknowns.json").read_text(encoding="utf-8")) if (case_dir / "unknowns.json").exists() else {"unknowns": []}
    src_data = json.loads((case_dir / "sources.json").read_text(encoding="utf-8")) if (case_dir / "sources.json").exists() else {"sources": []}
    clm_data = json.loads((case_dir / "claims.json").read_text(encoding="utf-8")) if (case_dir / "claims.json").exists() else {"claims": []}
    unknowns = unk_data.get("unknowns", [])

    stages_done = [s for s in ALL_STAGES if any(e.get("stage") == s for e in entries)]
    open_unks = [u for u in unknowns if u.get("status") == "open"]
    blocking_flags = [
        {"evidence_id": e.get("evidence_id"), "command": e.get("command"), "verdict": e.get("verdict")}
        for e in entries
        if str(e.get("verdict", "")).startswith(("STOP_", "BLOCK_", "FAIL_"))
        or e.get("publication_eligibility") == "BLOCKED"
    ]

    if "INGEST" not in stages_done:
        next_step = "Run Stage 1: uncover ingest (and uncover inspect) on primary artifacts with --case."
    elif "ANALYSIS" not in stages_done and "FEASIBILITY" not in stages_done:
        next_step = "Run uncover route <target>, then Stage 2 gate (if script/cipher) or Stage 3 lane analysis."
    elif "PRIOR_ART" not in stages_done:
        next_step = "Run Stage 4 prior-art checks: uncover search-prior-art and uncover check-archive."
    elif "INTEGRITY" not in stages_done:
        next_step = "Run uncover scaffold-audit, complete the JSON fields, then uncover integrity full-audit."
    elif "ACH" not in stages_done:
        next_step = "Run uncover adjudicate ach on your orthogonal ACH matrix."
    elif "PUBLICATION_GATE" not in stages_done:
        next_step = "Run uncover report-check, then uncover adjudicate publication-gate --manifest ... --report ...."
    elif blocking_flags:
        next_step = "Resolve blocking violations/stops before promoting any claim."
    else:
        next_step = "Run uncover evidence verify to confirm custody, then deliver final evidence-cited report."

    _json_print({
        "case": case_meta,
        "stages_completed": stages_done,
        "stages_remaining": [s for s in ALL_STAGES if s not in stages_done],
        "evidence_count": len(entries),
        "sources_registered": len(src_data.get("sources", [])),
        "claims_registered": len(clm_data.get("claims", [])),
        "recent_evidence": [
            {
                "evidence_id": e.get("evidence_id"),
                "stage": e.get("stage"),
                "command": e.get("command"),
                "verdict": e.get("verdict"),
                "publication_eligibility": e.get("publication_eligibility"),
            }
            for e in entries[-10:]
        ],
        "unknowns_open": len(open_unks),
        "unknowns_resolved": len(unknowns) - len(open_unks),
        "blocking_flags": blocking_flags,
        "next_required_step": next_step,
    })
    return 0


def cmd_source(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="uncover source", description="Register or list lineage-tracked sources in <case_dir>/sources.json.")
    sub = ap.add_subparsers(dest="subcmd", required=True)

    p_add = sub.add_parser("add", help="Add a lineage-tracked source record.")
    p_add.add_argument("case_dir")
    p_add.add_argument("--id", dest="source_id", default=None, help="Source ID (defaults to SRC-NNN).")
    p_add.add_argument(
        "--source-type",
        default="digitized_reproduction",
        choices=[
            "original_document", "digitized_reproduction", "institutional_catalogue",
            "secondary_publication", "syndicated_article", "ai_generated_summary",
            "internal_research_output",
        ],
    )
    p_add.add_argument("--physical-collection-id", required=True, help="Canonical ID linking mirrors of the same physical collection.")
    p_add.add_argument("--url", default="")
    p_add.add_argument("--derived-from", default="", help="Comma-separated parent source IDs.")
    p_add.add_argument(
        "--retrieval-status",
        default="success",
        choices=["success", "http_error", "timeout", "paywalled", "blocked", "login_required", "truncated", "failed"],
    )
    p_add.add_argument("--notes", default="")

    p_ls = sub.add_parser("list", help="List registered sources.")
    p_ls.add_argument("case_dir")
    p_ls.add_argument("--json", action="store_true")

    args = ap.parse_args(argv)
    case_dir = Path(args.case_dir).resolve()
    spath = case_dir / "sources.json"
    data = json.loads(spath.read_text(encoding="utf-8")) if spath.exists() else {"sources": []}
    items: list[dict[str, Any]] = data.setdefault("sources", [])

    if args.subcmd == "add":
        sid = args.source_id
        if not sid:
            max_n = 0
            for s in items:
                m = re.match(r"^SRC-(\d+)$", str(s.get("source_id", "")))
                if m:
                    max_n = max(max_n, int(m.group(1)))
            sid = f"SRC-{max_n + 1:03d}"
        derived = [x.strip() for x in args.derived_from.split(",") if x.strip()]
        entry = {
            "source_id": sid,
            "source_type": args.source_type,
            "physical_collection_id": args.physical_collection_id,
            "url": args.url,
            "derived_from": derived,
            "counted_as_independent_corroboration": len(derived) == 0 and args.source_type in ("original_document", "digitized_reproduction"),
            "retrieval_date": iso_today(),
            "retrieval_status": args.retrieval_status,
            "notes": args.notes,
        }
        items = [x for x in items if x.get("source_id") != sid]
        items.append(entry)
        data["sources"] = items
        case_dir.mkdir(parents=True, exist_ok=True)
        spath.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        _json_print(entry)
        return 0

    unique_collections = sorted({str(s.get("physical_collection_id", "")) for s in items if s.get("physical_collection_id")})
    _json_print({
        "count": len(items),
        "unique_physical_collections_count": len(unique_collections),
        "unique_physical_collections": unique_collections,
        "sources": items,
    })
    return 0


def cmd_claim(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="uncover claim", description="Register or list 11-field claims in <case_dir>/claims.json.")
    sub = ap.add_subparsers(dest="subcmd", required=True)

    p_add = sub.add_parser("add", help="Add a validated 11-field claim record.")
    p_add.add_argument("case_dir")
    p_add.add_argument("--id", dest="claim_id", default=None)
    p_add.add_argument("--assertion", required=True)
    p_add.add_argument("--epistemic-type", default="observed", choices=["observed", "inferred", "hypothesis", "speculative"])
    p_add.add_argument("--source-id", required=True, help="Primary original source ID.")
    p_add.add_argument("--supporting-sources", default="", help="Comma-separated supporting source IDs.")
    p_add.add_argument("--contradictory-sources", default="", help="Comma-separated contradictory source IDs.")
    p_add.add_argument("--central", action="store_true", help="Mark as central report claim.")
    p_add.add_argument("--evidence-quality", default="corroborated_primary", choices=["verified_primary", "corroborated_primary", "corroborated_secondary", "single_secondary", "unverified"])
    p_add.add_argument("--verification-status", default="partially_verified", choices=["verified", "partially_verified", "unverified", "refuted"])
    p_add.add_argument("--remaining-uncertainty", default="Pending independent peer review.")
    p_add.add_argument("--permitted-wording", default="")

    p_ls = sub.add_parser("list", help="List registered claims.")
    p_ls.add_argument("case_dir")
    p_ls.add_argument("--json", action="store_true")

    args = ap.parse_args(argv)
    case_dir = Path(args.case_dir).resolve()
    cpath = case_dir / "claims.json"
    data = json.loads(cpath.read_text(encoding="utf-8")) if cpath.exists() else {"claims": []}
    items: list[dict[str, Any]] = data.setdefault("claims", [])

    if args.subcmd == "add":
        cid = args.claim_id
        if not cid:
            max_n = 0
            for c in items:
                m = re.match(r"^CLM-(\d+)$", str(c.get("claim_id", "")))
                if m:
                    max_n = max(max_n, int(m.group(1)))
            cid = f"CLM-{max_n + 1:02d}"
        supp = [x.strip() for x in args.supporting_sources.split(",") if x.strip()]
        if args.source_id not in supp:
            supp.insert(0, args.source_id)
        contra = [x.strip() for x in args.contradictory_sources.split(",") if x.strip()]
        entry = {
            "claim_id": cid,
            "is_central_claim": bool(args.central),
            "epistemic_type": args.epistemic_type,
            "exact_assertion": args.assertion,
            "original_source": args.source_id,
            "supporting_sources": supp,
            "contradictory_sources": contra,
            "source_independence": "multiple_independent_roots" if len(supp) >= 2 else "single_root_pending_corroboration",
            "evidence_quality": args.evidence_quality,
            "verification_status": args.verification_status,
            "confidence_justification": f"Registered via uncover claim add ({args.epistemic_type}, {args.evidence_quality}).",
            "remaining_uncertainty": args.remaining_uncertainty,
            "permitted_publication_wording": args.permitted_wording or args.assertion,
        }
        items = [x for x in items if x.get("claim_id") != cid]
        items.append(entry)
        data["claims"] = items
        case_dir.mkdir(parents=True, exist_ok=True)
        cpath.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        _json_print(entry)
        return 0

    _json_print({"count": len(items), "claims": items})
    return 0


def cmd_unknown(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="uncover unknown", description="Manage explicit unresolved unknowns (UNK-NNN) in a case.")
    sub = ap.add_subparsers(dest="subcmd", required=True)

    p_add = sub.add_parser("add", help="Record a new open unknown.")
    p_add.add_argument("case_dir")
    p_add.add_argument("--summary", required=True)
    p_add.add_argument("--category", default="scope", choices=["paywall", "offline_archive", "missing_control", "ambiguous_source", "methodology", "scope"])
    p_add.add_argument("--impact", default="medium", choices=["high", "medium", "low"])
    p_add.add_argument("--evidence-id", default=None)

    p_res = sub.add_parser("resolve", help="Resolve an open unknown.")
    p_res.add_argument("case_dir")
    p_res.add_argument("--id", required=True)
    p_res.add_argument("--resolution", required=True)
    p_res.add_argument("--evidence-id", default=None)

    p_lst = sub.add_parser("list", help="List unknowns.")
    p_lst.add_argument("case_dir")
    p_lst.add_argument("--open-only", action="store_true")
    p_lst.add_argument("--json", action="store_true")

    args = ap.parse_args(argv)
    case_dir = Path(args.case_dir).resolve()
    upath = case_dir / "unknowns.json"
    data = json.loads(upath.read_text(encoding="utf-8")) if upath.exists() else {"unknowns": []}
    items: list[dict[str, Any]] = data.setdefault("unknowns", [])

    if args.subcmd == "add":
        max_n = 0
        for u in items:
            m = re.match(r"^UNK-(\d+)$", str(u.get("id", "")))
            if m:
                max_n = max(max_n, int(m.group(1)))
        uid = f"UNK-{max_n + 1:03d}"
        entry = {
            "id": uid,
            "status": "open",
            "summary": args.summary,
            "category": args.category,
            "impact": args.impact,
            "evidence_id": args.evidence_id,
            "created_utc": utc_now_iso(),
            "resolution": None,
            "resolved_utc": None,
        }
        items.append(entry)
        case_dir.mkdir(parents=True, exist_ok=True)
        upath.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        _json_print(entry)
        return 0
    if args.subcmd == "resolve":
        for u in items:
            if u.get("id") == args.id:
                u["status"] = "resolved"
                u["resolution"] = args.resolution
                u["resolved_evidence_id"] = args.evidence_id
                u["resolved_utc"] = utc_now_iso()
                upath.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                _json_print(u)
                return 0
        _json_print({"error": f"Unknown ID not found: {args.id}"})
        return 1
    out_items = [u for u in items if u.get("status") == "open"] if args.open_only else items
    _json_print({"count": len(out_items), "unknowns": out_items})
    return 0


def cmd_report_check(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="uncover report-check", description="Pre-flight deterministic linter for an investigation report against case ledger and unknowns.")
    ap.add_argument("case_dir", help="Case workspace directory.")
    ap.add_argument("--report", required=True, help="Path to Markdown report draft.")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    case_dir = Path(args.case_dir).resolve()
    rep_path = Path(args.report).expanduser().resolve()
    if not rep_path.is_file():
        _json_print({"status": "ERROR", "error_code": "file_not_found", "message": f"Report not found: {rep_path}"})
        return 2

    text = rep_path.read_text(encoding="utf-8", errors="replace")
    entries = read_ledger(case_dir)
    known_evids = {str(e.get("evidence_id")) for e in entries}
    unk_data = json.loads((case_dir / "unknowns.json").read_text(encoding="utf-8")) if (case_dir / "unknowns.json").exists() else {"unknowns": []}
    open_unks = [u for u in unk_data.get("unknowns", []) if u.get("status") == "open"]

    blocking_issues: list[dict[str, Any]] = []
    warnings: list[str] = []

    # 1. Check all cited EVID-NNN actually exist in ledger
    cited_evids = sorted(set(re.findall(r"\bEVID-\d{3,}\b", text)))
    ghost_evids = [e for e in cited_evids if e not in known_evids]
    if ghost_evids:
        blocking_issues.append({
            "kind": "phantom_evidence_citations",
            "message": f"Report cites evidence IDs not present in evidence_ledger.ndjson: {ghost_evids}",
        })
    if entries and not cited_evids:
        warnings.append("Case ledger has recorded evidence, but report cites zero EVID-NNN identifiers.")

    # 2. Check open UNK-NNN are visible in report
    missing_unks = [u["id"] for u in open_unks if u["id"] not in text]
    if missing_unks:
        blocking_issues.append({
            "kind": "buried_open_unknowns",
            "message": f"Open unknowns omitted from report: {missing_unks}. Every open UNK-NNN must remain visible.",
        })

    # 3. Prohibited certainty/superlative phrases
    for pat, label in PROHIBITED_CERTAINTY_PATTERNS:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            blocking_issues.append({
                "kind": "prohibited_certainty_phrase",
                "message": f"{label}: matched '{m.group(0)}'.",
            })

    # 4. Required structural sections
    low = text.lower()
    if "executive summary" not in low:
        warnings.append("Missing 'Executive Summary' section heading.")
    if "observed" not in low:
        warnings.append("Missing explicit 'Observed' evidence section separating observation from inference.")
    if "unknown" not in low and "limitation" not in low:
        warnings.append("Missing 'Open Unknowns' or 'Limitations' section.")
    if open_unks and "novelty_unverified" not in low:
        warnings.append("Open unknowns exist; consider keeping explicit `NOVELTY_UNVERIFIED` status visible.")

    ok = not blocking_issues
    _json_print({
        "verdict": "PASS_REPORT_PREFLIGHT" if ok else "FAIL_REPORT_PREFLIGHT",
        "report": str(rep_path),
        "cited_evidence_ids": cited_evids,
        "ledger_evidence_count": len(entries),
        "open_unknowns_count": len(open_unks),
        "blocking_issues": blocking_issues,
        "warnings": warnings,
    })
    return 0 if ok else 1


def cmd_evidence(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="uncover evidence", description="List, inspect, verify, or export retained case evidence.")
    sub = ap.add_subparsers(dest="subcmd", required=True)

    p_ls = sub.add_parser("list", help="List ledger entries.")
    p_ls.add_argument("case_dir")
    p_ls.add_argument("--stage", default=None)
    p_ls.add_argument("--command", dest="cmd_filter", default=None)
    p_ls.add_argument("--json", action="store_true")

    p_in = sub.add_parser("inspect", help="Inspect a retained evidence JSON record (paged/sectioned).")
    p_in.add_argument("case_dir")
    p_in.add_argument("--id", required=True)
    p_in.add_argument("--section", default=None, help="Dot-separated path inside JSON record.")
    p_in.add_argument("--offset", type=int, default=0)
    p_in.add_argument("--limit", type=int, default=4000, help="Character limit for serialized preview.")

    p_ver = sub.add_parser("verify", help="Verify SHA-256 chain-of-custody for all ledger records and inputs.")
    p_ver.add_argument("case_dir")
    p_ver.add_argument("--json", action="store_true")

    p_exp = sub.add_parser("export", help="Export a portable self-contained JSON bundle.")
    p_exp.add_argument("case_dir")
    p_exp.add_argument("--out", required=True)

    args = ap.parse_args(argv)
    case_dir = Path(args.case_dir).resolve()
    entries = read_ledger(case_dir)

    if args.subcmd == "list":
        rows = entries
        if args.stage:
            rows = [r for r in rows if r.get("stage") == args.stage]
        if args.cmd_filter:
            rows = [r for r in rows if args.cmd_filter in str(r.get("command", ""))]
        _json_print({"count": len(rows), "entries": rows})
        return 0

    if args.subcmd == "inspect":
        match = next((e for e in entries if e.get("evidence_id") == args.id), None)
        if not match:
            _json_print({"error": f"Evidence ID not found: {args.id}"})
            return 1
        data = json.loads((case_dir / match["output_path"]).read_text(encoding="utf-8"))
        selected: Any = data
        if args.section:
            for part in args.section.split("."):
                if isinstance(selected, dict) and part in selected:
                    selected = selected[part]
                elif isinstance(selected, list) and part.isdigit() and int(part) < len(selected):
                    selected = selected[int(part)]
                else:
                    _json_print({"error": f"Section path not found: {args.section}"})
                    return 1
        text = json.dumps(selected, ensure_ascii=False, indent=2)
        chunk = text[args.offset : args.offset + args.limit]
        next_off = args.offset + args.limit if args.offset + args.limit < len(text) else None
        _json_print({
            "evidence_id": args.id,
            "section": args.section,
            "total_chars": len(text),
            "offset": args.offset,
            "next_offset": next_off,
            "text": chunk,
        })
        return 0

    if args.subcmd == "verify":
        mismatches: list[dict[str, Any]] = []
        checked_outputs = 0
        checked_inputs = 0
        for e in entries:
            out_path = case_dir / e["output_path"]
            if not out_path.is_file():
                mismatches.append({"evidence_id": e["evidence_id"], "kind": "missing_output", "path": e["output_path"]})
            else:
                checked_outputs += 1
                actual = sha256_file(out_path)
                if actual != e.get("output_sha256"):
                    mismatches.append({
                        "evidence_id": e["evidence_id"],
                        "kind": "output_sha256_mismatch",
                        "path": e["output_path"],
                        "expected": e.get("output_sha256"),
                        "actual": actual,
                    })
            for inp_path_str, exp_hash in (e.get("inputs_sha256") or {}).items():
                ip = Path(inp_path_str)
                if ip.is_file():
                    checked_inputs += 1
                    actual = sha256_file(ip)
                    if actual != exp_hash:
                        mismatches.append({
                            "evidence_id": e["evidence_id"],
                            "kind": "input_sha256_mismatch",
                            "path": inp_path_str,
                            "expected": exp_hash,
                            "actual": actual,
                        })
        ok = not mismatches
        _json_print({
            "verdict": "PASS_CUSTODY_INTACT" if ok else "FAIL_CUSTODY_TAMPERED_OR_MISSING",
            "records_count": len(entries),
            "checked_outputs": checked_outputs,
            "checked_inputs": checked_inputs,
            "mismatches": mismatches,
        })
        return 0 if ok else 1

    # export
    case_meta = json.loads((case_dir / "case.json").read_text(encoding="utf-8")) if (case_dir / "case.json").exists() else {}
    unk_data = json.loads((case_dir / "unknowns.json").read_text(encoding="utf-8")) if (case_dir / "unknowns.json").exists() else {"unknowns": []}
    src_data = json.loads((case_dir / "sources.json").read_text(encoding="utf-8")) if (case_dir / "sources.json").exists() else {"sources": []}
    clm_data = json.loads((case_dir / "claims.json").read_text(encoding="utf-8")) if (case_dir / "claims.json").exists() else {"claims": []}
    records: dict[str, Any] = {}
    for e in entries:
        op = case_dir / e["output_path"]
        if op.is_file():
            records[e["evidence_id"]] = json.loads(op.read_text(encoding="utf-8"))
    bundle: dict[str, Any] = {
        "schema": "uncover-anything/evidence-bundle-v3.1",
        "exported_utc": utc_now_iso(),
        "case": case_meta,
        "ledger": entries,
        "sources": src_data.get("sources", []),
        "claims": clm_data.get("claims", []),
        "unknowns": unk_data.get("unknowns", []),
        "records": records,
    }
    digest = sha256_bytes(json.dumps(bundle, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    bundle["bundle_sha256"] = digest
    out_p = Path(args.out).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _json_print({"status": "EXPORTED", "out": str(out_p), "records_count": len(records), "bundle_sha256": digest})
    return 0


def cmd_scaffold_audit(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="uncover scaffold-audit", description="Generate pre-populated publication_manifest.json and ach_case.json from case state (sources, claims, unknowns, ledger).")
    ap.add_argument("case_dir")
    ap.add_argument("--out-dir", default=None, help="Output directory (defaults to <case_dir>/audits).")
    args = ap.parse_args(argv)

    case_dir = Path(args.case_dir).resolve()
    out_dir = Path(args.out_dir).resolve() if args.out_dir else (case_dir / "audits")
    out_dir.mkdir(parents=True, exist_ok=True)

    case_meta = json.loads((case_dir / "case.json").read_text(encoding="utf-8")) if (case_dir / "case.json").exists() else {}
    entries = read_ledger(case_dir)
    unk_data = json.loads((case_dir / "unknowns.json").read_text(encoding="utf-8")) if (case_dir / "unknowns.json").exists() else {"unknowns": []}
    src_data = json.loads((case_dir / "sources.json").read_text(encoding="utf-8")) if (case_dir / "sources.json").exists() else {"sources": []}
    clm_data = json.loads((case_dir / "claims.json").read_text(encoding="utf-8")) if (case_dir / "claims.json").exists() else {"claims": []}
    open_unks = [u for u in unk_data.get("unknowns", []) if u.get("status") == "open"]

    title = case_meta.get("title", case_dir.name)
    case_id = case_meta.get("case_id", safe_slug(title).upper())
    today = iso_today()

    source_lineage: list[dict[str, Any]] = list(src_data.get("sources", []))
    seen_sids = {str(s.get("source_id")) for s in source_lineage}
    archive_checks: list[dict[str, Any]] = []
    api_trunc_gaps: list[str] = []

    for e in entries:
        ep = case_dir / e["output_path"]
        rec = json.loads(ep.read_text(encoding="utf-8")) if ep.is_file() else {}
        if e.get("stage") == "INGEST" and e["evidence_id"] not in seen_sids:
            source_lineage.append({
                "source_id": e["evidence_id"],
                "source_type": rec.get("source_type", "digitized_reproduction"),
                "physical_collection_id": rec.get("physical_collection_id", "COLLECTION_TODO"),
                "derived_from": [],
                "counted_as_independent_corroboration": True,
                "retrieval_date": today,
                "retrieval_status": rec.get("retrieval_status", "success"),
            })
            seen_sids.add(e["evidence_id"])
        elif e.get("command") == "check-archive":
            archive_checks.append({
                "archive_name": rec.get("archive_name", rec.get("url", "Unknown")),
                "checked_url": rec.get("url", ""),
                "retrieval_status": rec.get("retrieval_status", "http_error"),
                "retrieval_date": rec.get("retrieval_date", today),
                "treated_as_negative_result": False,
            })
        elif e.get("command") == "check-github-repo" and rec.get("tree_truncated"):
            api_trunc_gaps.append(f"GitHub recursive tree truncated for {rec.get('repo')}")

    if not source_lineage:
        source_lineage.append({
            "source_id": "SRC_PRIMARY_01",
            "source_type": "digitized_reproduction",
            "physical_collection_id": "COLLECTION_TODO",
            "derived_from": [],
            "counted_as_independent_corroboration": True,
            "retrieval_date": today,
            "retrieval_status": "success",
        })

    claims_list = list(clm_data.get("claims", []))
    unresolved_list = [f"{u['id']}: {u['summary']}" for u in open_unks]
    if not claims_list:
        claims_list = [
            {
                "claim_id": "CLM-01",
                "is_central_claim": True,
                "epistemic_type": "observed",
                "exact_assertion": case_meta.get("question", "TODO: Enter exact falsifiable assertion"),
                "original_source": source_lineage[0]["source_id"],
                "supporting_sources": [source_lineage[0]["source_id"]],
                "contradictory_sources": [],
                "source_independence": "single_root_pending_corroboration",
                "evidence_quality": "corroborated_secondary",
                "verification_status": "partially_verified",
                "confidence_justification": "Scaffold placeholder pending full primary-source review.",
                "remaining_uncertainty": "; ".join(unresolved_list) if unresolved_list else "Pending external review.",
                "permitted_publication_wording": "Tentative candidate finding subject to independent verification.",
            }
        ]

    ach_case = {
        "case_title": title,
        "proposition_scope": "technical_correctness",
        "hypotheses": [
            {"id": "H1_PRIMARY", "label": "Primary candidate explanation supported by evidence", "role": "primary", "axis": "technical_correctness"},
            {"id": "H_NULL", "label": "Observed pattern arises from chance, artifact, or standard baseline", "role": "null", "axis": "technical_correctness"},
            {"id": "H_HOAX", "label": "Observed material reflects fabrication, misattribution, or error", "role": "deception", "axis": "technical_correctness"},
        ],
        "evidence": [
            {
                "id": "E1",
                "description": f"Placeholder observation from {source_lineage[0]['source_id']} — replace with verified primary evidence",
                "root_source_id": source_lineage[0]["source_id"],
                "credibility": 0.85,
                "ratings": {"H1_PRIMARY": "C", "H_NULL": "N", "H_HOAX": "N"},
            }
        ],
        "key_assumptions": [
            "Replace placeholder evidence with independent primary artifacts before final adjudication.",
        ],
    }

    manifest = {
        "case_id": case_id,
        "case_title": title,
        "analysis_date": today,
        "declared_novelty_classification": "NOVELTY_UNVERIFIED",
        "novelty_classification": "NOVELTY_UNVERIFIED",
        "executive_summary_confidence": "moderate",
        "overall_report_confidence": "moderate",
        "numerical_originality_probability": None,
        "originality_probability_statistical_basis": "none_declared_strict_qualitative_novelty_unverified",
        "what_is_claimed_new": "TODO: State precisely what narrow claim is tested; do not overstate novelty.",
        "novelty_evidence_summary": "Defaulted to NOVELTY_UNVERIFIED until all 6 prior-art vectors and open unknowns are resolved.",
        "unresolved_novelty_uncertainties": unresolved_list or ["Prior-art search pending across print and paywalled venues."],
        "independent_external_verification": False,
        "external_scholarly_recognition": {"recognized": False, "detail": "Pending independent external peer review."},
        "claim_registry": claims_list,
        "source_lineage": source_lineage,
        "claimed_independent_source_groups": [
            {
                "group_id": f"G_{i + 1:02d}",
                "source_ids": [s["source_id"]],
                "claimed_independent_count": 1,
            }
            for i, s in enumerate(source_lineage)
        ],
        "originality_dimensions": {
            "archival_material": {"status": "unverified", "is_claimed_new": False, "evidence_basis": "Pending full prior-art verification."},
            "published_historical_information": {"status": "unverified", "is_claimed_new": False, "evidence_basis": "Pending full prior-art verification."},
            "historical_interpretation": {"status": "unverified", "is_claimed_new": False, "evidence_basis": "Pending full prior-art verification."},
            "previously_undocumented_relationships": {"status": "unverified", "is_claimed_new": False, "evidence_basis": "Pending full prior-art verification."},
            "independent_rediscovery": {"status": "unverified", "is_claimed_new": False, "evidence_basis": "Pending full prior-art verification."},
            "new_corroborating_evidence": {"status": "unverified", "is_claimed_new": False, "evidence_basis": "Pending full prior-art verification."},
        },
        "six_axis_assessment": {
            "authenticity": {"status": "unverified", "evidence_basis": "Pending verification.", "confidence": "low"},
            "technical_correctness": {"status": "unverified", "evidence_basis": "Pending verification.", "confidence": "low"},
            "historical_accuracy": {"status": "unverified", "evidence_basis": "Pending verification.", "confidence": "low"},
            "novelty": {"status": "unverified", "evidence_basis": "Defaulted to NOVELTY_UNVERIFIED.", "confidence": "low"},
            "independent_discovery": {"status": "unverified", "evidence_basis": "Pending verification.", "confidence": "low"},
            "historical_significance": {"status": "unverified", "evidence_basis": "Pending verification.", "confidence": "low"},
        },
        "prior_art_audit": {
            "vectors": {
                "original_publication_records": {"actually_queried": False, "status": "incomplete", "notes": "Pending.", "retrieval_date": today},
                "contributor_profiles_and_ledgers": {"actually_queried": False, "status": "incomplete", "notes": "Pending.", "retrieval_date": today},
                "publication_dates_and_revision_histories": {"actually_queried": False, "status": "incomplete", "notes": "Pending.", "retrieval_date": today},
                "related_scholarly_publications": {"actually_queried": False, "status": "incomplete", "notes": "Pending.", "retrieval_date": today},
                "alternative_names_languages_spellings_and_ids": {"actually_queried": False, "status": "incomplete", "notes": "Pending.", "retrieval_date": today},
                "references_within_related_publications": {"actually_queried": False, "status": "incomplete", "notes": "Pending.", "retrieval_date": today},
            },
            "documented_prior_attributions": [],
            "material_research_gaps": unresolved_list or ["Prior-art search pending."],
            "failed_or_inaccessible_searches": [],
            "api_truncation_or_pagination_gaps": api_trunc_gaps,
            "absence_of_search_results_treated_as_proof": False,
            "open_catalogue_status_only": False,
        },
        "archive_accessibility_checks": archive_checks,
        "adversarial_review": {
            "questions": {
                "invalidation_evidence": {"status": "addressed", "strongest_objection": "TODO: State what evidence would invalidate the central claim.", "resolution_status": "unresolved", "resolution_evidence": "Scaffold placeholder pending investigation.", "visible_in_report_phrase": "NOVELTY_UNVERIFIED"},
                "already_documented_risk": {"status": "addressed", "strongest_objection": "TODO: Could this already be documented in an unread venue?", "resolution_status": "unresolved", "resolution_evidence": "Prior-art audit incomplete.", "visible_in_report_phrase": "NOVELTY_UNVERIFIED"},
                "indexing_vs_novelty": {"status": "addressed", "strongest_objection": "TODO: Could zero hits reflect incomplete indexing rather than novelty?", "resolution_status": "unresolved", "resolution_evidence": "Prior-art audit incomplete.", "visible_in_report_phrase": "NOVELTY_UNVERIFIED"},
                "inaccessible_material_assumptions": {"status": "addressed", "strongest_objection": "TODO: Are any offline/paywalled archives assumed absent?", "resolution_status": "unresolved", "resolution_evidence": "Check live archive accessibility before finalizing.", "visible_in_report_phrase": "NOVELTY_UNVERIFIED"},
                "planned_vs_completed_event": {"status": "addressed", "strongest_objection": "TODO: Are any planned/announced events stated as completed?", "resolution_status": "resolved", "resolution_evidence": "Scaffold placeholder — verify event status against completion sources.", "visible_in_report_phrase": "NOVELTY_UNVERIFIED"},
                "source_independence_challenge": {"status": "addressed", "strongest_objection": "TODO: Are derivative copies or duplicate catalogues double-counted?", "resolution_status": "resolved", "resolution_evidence": "Verify lineage collapses to distinct physical_collection_id roots.", "visible_in_report_phrase": "NOVELTY_UNVERIFIED"},
                "less_sensational_explanation": {"status": "addressed", "strongest_objection": "TODO: What mundane alternative explains the observations?", "resolution_status": "narrowed", "resolution_evidence": "Include null and mundane hypotheses in ACH matrix.", "visible_in_report_phrase": "NOVELTY_UNVERIFIED"},
                "skeptical_historian_first_challenge": {"status": "addressed", "strongest_objection": "TODO: What would a skeptical domain expert challenge first?", "resolution_status": "unresolved", "resolution_evidence": "Scaffold placeholder pending adversarial critique.", "visible_in_report_phrase": "NOVELTY_UNVERIFIED"},
                "single_source_withdrawal_impact": {"status": "addressed", "strongest_objection": "TODO: What survives if the single strongest source is withdrawn?", "resolution_status": "unresolved", "resolution_evidence": "Scaffold placeholder pending corroboration.", "visible_in_report_phrase": "NOVELTY_UNVERIFIED"},
            }
        },
        "historical_fact_checks": [],
        "ach_case": ach_case,
    }

    manifest_path = out_dir / "publication_manifest.json"
    ach_path = out_dir / "ach_case.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ach_path.write_text(json.dumps(ach_case, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    _json_print({
        "status": "SCAFFOLDED",
        "publication_manifest": str(manifest_path),
        "ach_case": str(ach_path),
        "open_unknowns_included": len(open_unks),
        "source_lineage_count": len(source_lineage),
        "claims_included": len(claims_list),
        "archive_checks_included": len(archive_checks),
    })
    return 0


# ---------------------------------------------------------------------------
# Live Network Connectors: check-archive, search-prior-art, check-github-repo, triage
# ---------------------------------------------------------------------------

def _http_fetch(
    url: str,
    *,
    method: str = "GET",
    timeout: float = 12.0,
    extra_headers: dict[str, str] | None = None,
    max_read: int = 524288,
) -> tuple[int | None, str, bytes, str | None]:
    headers = {"User-Agent": USER_AGENT}
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(max_read) if method == "GET" else b""
            return resp.getcode(), resp.geturl(), body, None
    except urllib.error.HTTPError as exc:
        return exc.code, exc.geturl() or url, b"", str(exc)
    except urllib.error.URLError as exc:
        reason = str(exc.reason)
        if "timed out" in reason.lower():
            return None, url, b"", f"timeout: {reason}"
        return None, url, b"", reason
    except TimeoutError as exc:
        return None, url, b"", f"timeout: {exc}"


def _check_archive_once(url: str, *, archive_name: str | None = None, timeout: float = 12.0, method: str = "head") -> dict[str, Any]:
    code, final_url, _, err = _http_fetch(url, method=method.upper(), timeout=timeout)
    if method == "head" and code in (405, 501):
        code, final_url, _, err = _http_fetch(url, method="GET", timeout=timeout)

    if code is not None and 200 <= code < 400:
        retrieval_status = "success"
        online_status = "online_accessible"
        notes = f"HTTP {code} reachable via {method.upper()}."
    elif code == 402:
        retrieval_status = "paywalled"
        online_status = "restricted_or_paywalled"
        notes = "HTTP 402 Payment Required; do not treat as proof of absence."
    elif code in (401, 403):
        retrieval_status = "blocked"
        online_status = "restricted_or_paywalled"
        notes = f"HTTP {code} access restricted/bot-gated; do not bypass or treat as negative evidence."
    elif err and err.startswith("timeout:"):
        retrieval_status = "timeout"
        online_status = "inaccessible_or_error"
        notes = f"Request timed out ({err}); do not treat as offline or proof of absence."
    else:
        retrieval_status = "http_error"
        online_status = "inaccessible_or_error"
        notes = f"Request failed (status={code}, err={err}); do not treat as proof of absence."

    return {
        "archive_name": archive_name or urllib.parse.urlparse(url).netloc or url,
        "url": url,
        "final_url": final_url,
        "http_status": code,
        "retrieval_date": iso_today(),
        "retrieval_status": retrieval_status,
        "online_status": online_status,
        "notes": notes,
        "failed_retrieval_is_not_negative_evidence": retrieval_status != "success",
    }


def cmd_check_archive(argv: list[str]) -> int:
    case_dir, summary_mode, output_path, max_bytes, cleaned = extract_wrapper_flags(argv)
    ap = argparse.ArgumentParser(prog="uncover check-archive", description="Live HTTP accessibility check for an archive or portal URL (no paywall/CAPTCHA bypass).")
    ap.add_argument("--url", required=True)
    ap.add_argument("--archive-name", default=None)
    ap.add_argument("--timeout", type=float, default=12.0)
    ap.add_argument("--method", choices=["head", "get"], default="head")
    args = ap.parse_args(cleaned)

    result = _check_archive_once(args.url, archive_name=args.archive_name, timeout=args.timeout, method=args.method)
    raw = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    return emit_result(
        raw,
        case_dir=case_dir,
        summary_mode=summary_mode,
        output_path=output_path,
        max_bytes=max_bytes,
        stage="PRIOR_ART",
        command="check-archive",
        argv=argv,
        inputs_sha256={},
        exit_code=0,
        slug_hint="check_archive",
    )


def _search_arxiv(q: str, limit: int, timeout: float) -> dict[str, Any]:
    tokens = q.split()
    expr = "+AND+".join(f"all:{urllib.parse.quote(tok)}" for tok in tokens) if tokens else f"all:{urllib.parse.quote(q)}"
    url = f"https://export.arxiv.org/api/query?search_query={expr}&max_results={limit}"
    code, _, body, err = _http_fetch(url, method="GET", timeout=timeout)
    if code != 200:
        return {"source": "arxiv", "url": url, "retrieval_status": "timeout" if (err or "").startswith("timeout:") else "http_error", "http_status": code, "hit_count": None, "results": [], "error": err}
    ns = {"a": "http://www.w3.org/2005/Atom", "os": "http://a9.com/-/spec/opensearch/1.1/"}
    root = ET.fromstring(body)
    total_el = root.find("os:totalResults", ns)
    total = int(total_el.text) if (total_el is not None and (total_el.text or "").isdigit()) else 0
    hits = []
    for entry in root.findall("a:entry", ns)[:limit]:
        hits.append({
            "title": " ".join((entry.findtext("a:title", "", ns)).split()),
            "url": entry.findtext("a:id", "", ns),
            "published": (entry.findtext("a:published", "", ns))[:10],
        })
    return {"source": "arxiv", "url": url, "retrieval_status": "success", "http_status": 200, "hit_count": total, "results": hits}


def _search_crossref(q: str, limit: int, timeout: float) -> dict[str, Any]:
    url = f"https://api.crossref.org/works?query={urllib.parse.quote(q)}&rows={limit}"
    code, _, body, err = _http_fetch(url, method="GET", timeout=timeout)
    if code != 200:
        return {"source": "crossref", "url": url, "retrieval_status": "timeout" if (err or "").startswith("timeout:") else "http_error", "http_status": code, "hit_count": None, "results": [], "error": err}
    msg = json.loads(body).get("message", {})
    hits = []
    for item in msg.get("items", [])[:limit]:
        titles = item.get("title") or []
        hits.append({"title": titles[0] if titles else "", "doi": item.get("DOI"), "url": item.get("URL")})
    return {"source": "crossref", "url": url, "retrieval_status": "success", "http_status": 200, "hit_count": msg.get("total-results", len(hits)), "results": hits}


def _search_openalex(q: str, limit: int, timeout: float) -> dict[str, Any]:
    url = f"https://api.openalex.org/works?search={urllib.parse.quote(q)}&per-page={limit}"
    code, _, body, err = _http_fetch(url, method="GET", timeout=timeout)
    if code != 200:
        return {"source": "openalex", "url": url, "retrieval_status": "timeout" if (err or "").startswith("timeout:") else "http_error", "http_status": code, "hit_count": None, "results": [], "error": err}
    data = json.loads(body)
    hits = [{"title": w.get("title"), "year": w.get("publication_year"), "url": w.get("id"), "doi": w.get("doi")} for w in data.get("results", [])[:limit]]
    return {"source": "openalex", "url": url, "retrieval_status": "success", "http_status": 200, "hit_count": data.get("meta", {}).get("count", len(hits)), "results": hits}


def _search_ia(q: str, limit: int, timeout: float) -> dict[str, Any]:
    url = f"https://archive.org/advancedsearch.php?q={urllib.parse.quote(q)}&rows={limit}&output=json"
    code, _, body, err = _http_fetch(url, method="GET", timeout=timeout)
    if code != 200:
        return {"source": "ia", "url": url, "retrieval_status": "timeout" if (err or "").startswith("timeout:") else "http_error", "http_status": code, "hit_count": None, "results": [], "error": err}
    resp = json.loads(body).get("response", {})
    hits = [{"title": d.get("title"), "identifier": d.get("identifier"), "year": d.get("year"), "url": f"https://archive.org/details/{d.get('identifier')}"} for d in resp.get("docs", [])[:limit]]
    return {"source": "ia", "url": url, "retrieval_status": "success", "http_status": 200, "hit_count": resp.get("numFound", len(hits)), "results": hits}


def _search_oeis(q: str, limit: int, timeout: float) -> dict[str, Any]:
    url = f"https://oeis.org/search?q={urllib.parse.quote(q)}&fmt=json"
    code, _, body, err = _http_fetch(url, method="GET", timeout=timeout)
    if code != 200:
        return {"source": "oeis", "url": url, "retrieval_status": "timeout" if (err or "").startswith("timeout:") else "http_error", "http_status": code, "hit_count": None, "results": [], "error": err}
    data = json.loads(body)
    items = data if isinstance(data, list) else (data.get("results") or []) if isinstance(data, dict) else []
    hits = [{"id": f"A{int(r['number']):06d}", "title": r.get("name", ""), "url": f"https://oeis.org/A{int(r['number']):06d}"} for r in items[:limit] if "number" in r]
    count = data.get("count", len(items)) if isinstance(data, dict) else len(items)
    return {"source": "oeis", "url": url, "retrieval_status": "success", "http_status": 200, "hit_count": count, "results": hits}


def _search_wayback(q: str, limit: int, timeout: float) -> dict[str, Any]:
    target = q.strip()
    url = f"https://web.archive.org/cdx/search/cdx?url={urllib.parse.quote(target)}&output=json&limit={limit}&fl=timestamp,original,statuscode,mimetype"
    code, _, body, err = _http_fetch(url, method="GET", timeout=timeout)
    if code != 200:
        return {"source": "wayback", "url": url, "retrieval_status": "timeout" if (err or "").startswith("timeout:") else "http_error", "http_status": code, "hit_count": None, "results": [], "error": err}
    rows = json.loads(body)
    data_rows = rows[1:] if isinstance(rows, list) and len(rows) > 1 else []
    hits = [
        {
            "timestamp": r[0],
            "original": r[1],
            "statuscode": r[2] if len(r) > 2 else None,
            "archive_url": f"https://web.archive.org/web/{r[0]}/{r[1]}",
        }
        for r in data_rows[:limit]
    ]
    return {"source": "wayback", "url": url, "retrieval_status": "success", "http_status": 200, "hit_count": len(data_rows), "results": hits}


def _search_wikipedia(q: str, limit: int, timeout: float) -> dict[str, Any]:
    url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(q)}&srlimit={limit}&format=json"
    code, _, body, err = _http_fetch(url, method="GET", timeout=timeout)
    if code != 200:
        return {"source": "wikipedia", "url": url, "retrieval_status": "timeout" if (err or "").startswith("timeout:") else "http_error", "http_status": code, "hit_count": None, "results": [], "error": err}
    qobj = json.loads(body).get("query", {})
    total = qobj.get("searchinfo", {}).get("totalhits", 0)
    hits = [
        {
            "title": item.get("title"),
            "pageid": item.get("pageid"),
            "url": f"https://en.wikipedia.org/wiki/{urllib.parse.quote(str(item.get('title', '')).replace(' ', '_'))}",
        }
        for item in qobj.get("search", [])[:limit]
    ]
    return {"source": "wikipedia", "url": url, "retrieval_status": "success", "http_status": 200, "hit_count": total, "results": hits}


def _search_wikidata(q: str, limit: int, timeout: float) -> dict[str, Any]:
    url = f"https://www.wikidata.org/w/api.php?action=wbsearchentities&search={urllib.parse.quote(q)}&language=en&limit={limit}&format=json"
    code, _, body, err = _http_fetch(url, method="GET", timeout=timeout)
    if code != 200:
        return {"source": "wikidata", "url": url, "retrieval_status": "timeout" if (err or "").startswith("timeout:") else "http_error", "http_status": code, "hit_count": None, "results": [], "error": err}
    data = json.loads(body)
    items = data.get("search", [])
    hits = [
        {"id": it.get("id"), "label": it.get("label"), "description": it.get("description"), "url": it.get("concepturi")}
        for it in items[:limit]
    ]
    return {"source": "wikidata", "url": url, "retrieval_status": "success", "http_status": 200, "hit_count": len(items), "results": hits}


def _search_europepmc(q: str, limit: int, timeout: float) -> dict[str, Any]:
    url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={urllib.parse.quote(q)}&format=json&pageSize={limit}"
    code, _, body, err = _http_fetch(url, method="GET", timeout=timeout)
    if code != 200:
        return {"source": "europepmc", "url": url, "retrieval_status": "timeout" if (err or "").startswith("timeout:") else "http_error", "http_status": code, "hit_count": None, "results": [], "error": err}
    data = json.loads(body)
    items = data.get("resultList", {}).get("result", [])
    hits = [
        {"title": it.get("title"), "year": it.get("pubYear"), "doi": it.get("doi"), "pmid": it.get("pmid"), "pmcid": it.get("pmcid")}
        for it in items[:limit]
    ]
    return {"source": "europepmc", "url": url, "retrieval_status": "success", "http_status": 200, "hit_count": data.get("hitCount", len(items)), "results": hits}


PRIOR_ART_HANDLERS = {
    "arxiv": _search_arxiv,
    "crossref": _search_crossref,
    "openalex": _search_openalex,
    "ia": _search_ia,
    "oeis": _search_oeis,
    "wayback": _search_wayback,
    "wikipedia": _search_wikipedia,
    "wikidata": _search_wikidata,
    "europepmc": _search_europepmc,
}


def cmd_search_prior_art(argv: list[str]) -> int:
    case_dir, summary_mode, output_path, max_bytes, cleaned = extract_wrapper_flags(argv)
    ap = argparse.ArgumentParser(prog="uncover search-prior-art", description="Query open scholarly & archive APIs for prior-art auditing.")
    ap.add_argument("--query", required=True)
    ap.add_argument(
        "--sources",
        default="arxiv,crossref,openalex,ia,oeis",
        help="Comma-separated list: arxiv,crossref,openalex,ia,oeis,wayback,wikipedia,wikidata,europepmc",
    )
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--timeout", type=float, default=12.0)
    args = ap.parse_args(cleaned)

    selected = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
    results = []
    any_failed = False
    for src in selected:
        fn = PRIOR_ART_HANDLERS.get(src)
        if not fn:
            results.append({"source": src, "retrieval_status": "unknown_source", "hit_count": None, "results": []})
            any_failed = True
            continue
        try:
            r = fn(args.query, args.limit, args.timeout)
        except Exception as exc:
            r = {"source": src, "retrieval_status": "http_error", "hit_count": None, "results": [], "error": str(exc)}
        if r.get("retrieval_status") != "success":
            any_failed = True
        results.append(r)

    payload = {
        "query": args.query,
        "retrieval_date": iso_today(),
        "sources_queried": selected,
        "sources_succeeded": sum(1 for r in results if r.get("retrieval_status") == "success"),
        "sources_failed": sum(1 for r in results if r.get("retrieval_status") != "success"),
        "failed_retrievals_are_not_negative_evidence": any_failed,
        "note": "Zero hits in open APIs do not prove worldwide novelty; paywalled/print venues remain unverified.",
        "results_by_source": results,
    }
    raw = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    return emit_result(
        raw,
        case_dir=case_dir,
        summary_mode=summary_mode,
        output_path=output_path,
        max_bytes=max_bytes,
        stage="PRIOR_ART",
        command="search-prior-art",
        argv=argv,
        inputs_sha256={},
        exit_code=0,
        slug_hint="prior_art",
    )


def cmd_check_github_repo(argv: list[str]) -> int:
    case_dir, summary_mode, output_path, max_bytes, cleaned = extract_wrapper_flags(argv)
    ap = argparse.ArgumentParser(
        prog="uncover check-github-repo",
        description="Search a public GitHub repo via git/trees?recursive=1 (bypassing the 1,000-file /contents/ cap) + optional PR/issue search, logging any API truncation faithfully.",
    )
    ap.add_argument("--repo", required=True, help="Repository in 'owner/name' format.")
    ap.add_argument("--query", required=True, help="Substring/keyword to search in tree paths and PRs/issues.")
    ap.add_argument("--branch", default=None, help="Optional branch/SHA (defaults to repo default_branch).")
    ap.add_argument("--include-prs", action="store_true", help="Also query GitHub Search API for PRs and issues mentioning --query.")
    ap.add_argument("--limit", type=int, default=25)
    ap.add_argument("--timeout", type=float, default=12.0)
    args = ap.parse_args(cleaned)

    headers = {"Accept": "application/vnd.github+json"}
    gh_tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if gh_tok:
        headers["Authorization"] = f"Bearer {gh_tok}"

    repo = args.repo.strip().strip("/")
    branch = args.branch
    retrieval_status = "success"
    errors: list[str] = []

    if not branch:
        c, _, b, e = _http_fetch(f"https://api.github.com/repos/{repo}", timeout=args.timeout, extra_headers=headers)
        if c == 200:
            branch = json.loads(b).get("default_branch", "main")
        else:
            branch = "main"
            errors.append(f"repo metadata lookup failed (http={c}, err={e})")

    tree_url = f"https://api.github.com/repos/{repo}/git/trees/{urllib.parse.quote(branch)}?recursive=1"
    code, _, body, err = _http_fetch(tree_url, timeout=args.timeout, extra_headers=headers, max_read=10_000_000)
    tree_truncated = False
    total_tree_entries = 0
    matching_paths: list[str] = []

    if code == 200:
        tdata = json.loads(body)
        tree_truncated = bool(tdata.get("truncated", False))
        tree_items = tdata.get("tree", [])
        total_tree_entries = len(tree_items)
        q_low = args.query.lower()
        matching_paths = [
            it.get("path", "")
            for it in tree_items
            if q_low in str(it.get("path", "")).lower()
        ][: args.limit]
    else:
        retrieval_status = "http_error"
        errors.append(f"recursive tree fetch failed (http={code}, err={err})")

    pr_results: list[dict[str, Any]] = []
    pr_total: int | None = None
    pr_incomplete = False
    if args.include_prs:
        q_enc = urllib.parse.quote(f"repo:{repo} {args.query}")
        pr_url = f"https://api.github.com/search/issues?q={q_enc}&per_page={min(args.limit, 30)}"
        pc, _, pb, pe = _http_fetch(pr_url, timeout=args.timeout, extra_headers=headers)
        if pc == 200:
            pdata = json.loads(pb)
            pr_total = pdata.get("total_count", 0)
            pr_incomplete = bool(pdata.get("incomplete_results", False))
            for it in pdata.get("items", [])[: args.limit]:
                pr_results.append({
                    "number": it.get("number"),
                    "title": it.get("title"),
                    "state": it.get("state"),
                    "is_pr": "pull_request" in it,
                    "url": it.get("html_url"),
                })
        else:
            errors.append(f"PR/issue search failed (http={pc}, err={pe})")

    payload = {
        "repo": repo,
        "branch": branch,
        "query": args.query,
        "retrieval_date": iso_today(),
        "retrieval_status": retrieval_status if not tree_truncated else "truncated",
        "total_tree_entries": total_tree_entries,
        "tree_truncated": tree_truncated,
        "matching_paths_count": len(matching_paths),
        "matching_paths": matching_paths,
        "prs_and_issues_total": pr_total,
        "prs_and_issues_incomplete": pr_incomplete,
        "prs_and_issues": pr_results,
        "errors": errors,
        "truncation_warning": (
            "GitHub truncated the recursive tree or returned incomplete results; zero matches MUST NOT be treated as proof of absence."
            if (tree_truncated or pr_incomplete or errors)
            else "Recursive tree was not truncated, but commit history/forks/external repositories remain outside this single-branch check."
        ),
    }
    raw = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    return emit_result(
        raw,
        case_dir=case_dir,
        summary_mode=summary_mode,
        output_path=output_path,
        max_bytes=max_bytes,
        stage="PRIOR_ART",
        command="check-github-repo",
        argv=argv,
        inputs_sha256={},
        exit_code=0,
        slug_hint="check_github_repo",
    )


def cmd_triage(argv: list[str]) -> int:
    case_dir, summary_mode, output_path, max_bytes, cleaned = extract_wrapper_flags(argv)
    ap = argparse.ArgumentParser(
        prog="uncover triage",
        description="One-command viral claim / sensational headline triage: red-flag classifier + live archive accessibility + Wayback snapshot lookup.",
    )
    ap.add_argument("--claim", required=True, help="Viral claim, headline, or post text.")
    ap.add_argument("--url", default=None, help="Optional source URL to check live accessibility and Wayback Machine snapshots.")
    ap.add_argument("--artifact-url", default=None, help="Optional secondary/primary artifact URL to check.")
    ap.add_argument("--timeout", type=float, default=12.0)
    args = ap.parse_args(cleaned)

    proc = subprocess.run(
        [sys.executable, str(ENGINES_DIR / "ach_and_holdout.py"), "claim-triage", "--text", args.claim],
        capture_output=True,
        text=True,
        env=_subprocess_env(),
    )
    triage_res = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {"raw": proc.stdout, "stderr": proc.stderr}

    url_checks: list[dict[str, Any]] = []
    wayback_res: dict[str, Any] | None = None
    if args.url:
        url_checks.append(_check_archive_once(args.url, timeout=args.timeout))
        try:
            wayback_res = _search_wayback(args.url, limit=5, timeout=args.timeout)
        except Exception as exc:
            wayback_res = {"source": "wayback", "retrieval_status": "http_error", "error": str(exc)}
    if args.artifact_url:
        url_checks.append(_check_archive_once(args.artifact_url, timeout=args.timeout))

    payload = {
        "verdict": triage_res.get("verdict", "TRIAGED"),
        "claim": args.claim,
        "retrieval_date": iso_today(),
        "claim_triage": triage_res,
        "archive_accessibility_checks": url_checks,
        "wayback_snapshots": wayback_res,
        "next_recommended_steps": [
            "Locate and hash the underlying primary artifact with `uncover ingest` and `uncover inspect`.",
            "Run `uncover search-prior-art` across scholarly and archive APIs before accepting any 'first' or 'solved' claim.",
        ],
    }
    raw = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    return emit_result(
        raw,
        case_dir=case_dir,
        summary_mode=summary_mode,
        output_path=output_path,
        max_bytes=max_bytes,
        stage="PRIOR_ART",
        command="triage",
        argv=argv,
        inputs_sha256={},
        exit_code=0,
        slug_hint="triage",
    )


def cmd_build_cpp(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="uncover decipher build-cpp", description="Compile bundled C++20 cryptosolver.")
    ap.add_argument("--out", default=str(Path.cwd() / "cpp_cryptosolver"), help="Output binary path.")
    args = ap.parse_args(argv)

    compiler = shutil.which("g++") or shutil.which("clang++")
    if not compiler:
        _json_print({"status": "ERROR", "error_code": "missing_optional_tool", "message": "Neither g++ nor clang++ found on PATH."})
        return 1
    src = ENGINES_DIR / "cpp_cryptosolver.cpp"
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run([compiler, "-O3", "-std=c++20", str(src), "-o", str(out)], capture_output=True, text=True)
    ver = subprocess.run([compiler, "--version"], capture_output=True, text=True).stdout.splitlines()
    if proc.returncode != 0:
        _json_print({"status": "COMPILE_FAILED", "compiler": compiler, "stderr": proc.stderr})
        return proc.returncode
    actual_out = out
    if not actual_out.is_file() and os.name == "nt":
        exe_candidate = Path(str(out) + ".exe")
        if exe_candidate.is_file():
            actual_out = exe_candidate
    _json_print({
        "status": "COMPILED",
        "compiler": compiler,
        "compiler_version": ver[0] if ver else "unknown",
        "source": str(src),
        "binary": str(actual_out),
        "size_bytes": actual_out.stat().st_size if actual_out.is_file() else 0,
    })
    return 0


def dispatch_engine(group: str, subcmd: str | None, rest: list[str]) -> int:
    case_dir, summary_mode, output_path, max_bytes, cleaned = extract_wrapper_flags(rest)
    engine_file, prefix, stage = ENGINE_ROUTES[(group, subcmd)]
    script_path = ENGINES_DIR / engine_file
    if not script_path.is_file():
        _json_print({
            "status": "ERROR",
            "error_code": "missing_bundled_engine",
            "message": f"Missing bundled engine: {script_path}",
            "remediation": "Run `uncover doctor --json` and reinstall uncover-anything.",
        })
        return 1

    # bitemporal_graph.py expects global --db before the subcommand name
    cmd_args = [*prefix, *cleaned]
    if engine_file == "bitemporal_graph.py" and "--db" in cleaned:
        rebuilt: list[str] = []
        hoisted: list[str] = []
        idx = 0
        while idx < len(cleaned):
            tok = cleaned[idx]
            if tok == "--db" and idx + 1 < len(cleaned):
                hoisted.extend([tok, cleaned[idx + 1]])
                idx += 2
            elif tok.startswith("--db="):
                hoisted.append(tok)
                idx += 1
            else:
                rebuilt.append(tok)
                idx += 1
        cmd_args = [*hoisted, *prefix, *rebuilt]

    # Forward --help directly without capturing/wrapping
    if "-h" in cleaned or "--help" in cleaned:
        proc = subprocess.run([sys.executable, str(script_path), *cmd_args], env=_subprocess_env())
        return proc.returncode

    inputs_sha = collect_input_hashes(cleaned)
    full_argv = [group] + ([subcmd] if subcmd else []) + cleaned
    cmd_label = f"{group} {subcmd}" if subcmd else group

    proc = subprocess.run(
        [sys.executable, str(script_path), *cmd_args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=_subprocess_env(),
    )

    out_text = proc.stdout or ""
    err_text = proc.stderr or ""

    # If engine crashed / failed without valid JSON stdout, emit structured error contract
    if proc.returncode != 0:
        has_valid_json_stdout = False
        if out_text.strip().startswith(("{", "[")):
            try:
                json.loads(out_text)
                has_valid_json_stdout = True
            except json.JSONDecodeError:
                has_valid_json_stdout = False
        if not has_valid_json_stdout:
            err_payload = classify_engine_error(cmd_label, proc.returncode, err_text or out_text)
            raw_err = json.dumps(err_payload, ensure_ascii=False, indent=2) + "\n"
            return emit_result(
                raw_err,
                case_dir=case_dir,
                summary_mode=summary_mode,
                output_path=output_path,
                max_bytes=max_bytes,
                stage=stage,
                command=cmd_label,
                argv=full_argv,
                inputs_sha256=inputs_sha,
                exit_code=proc.returncode,
                slug_hint=cmd_label,
            )

    if err_text and not (proc.returncode == 0):
        sys.stderr.write(err_text)

    return emit_result(
        out_text,
        case_dir=case_dir,
        summary_mode=summary_mode,
        output_path=output_path,
        max_bytes=max_bytes,
        stage=stage,
        command=cmd_label,
        argv=full_argv,
        inputs_sha256=inputs_sha,
        exit_code=proc.returncode,
        slug_hint=cmd_label,
    )


def print_help() -> None:
    lines = [
        f"uncover {VERSION} — Universal evidence-first investigation, artifact inspection, decipherment, forensics, archive mining & math verification CLI",
        "",
        "Usage:",
        "  uncover <command> [subcommand] [options]",
        "",
        "Wrapper options (usable on analytical, inspect, check-archive, search-prior-art, check-github-repo & triage commands):",
        "  --case <dir>       Retain full JSON output & SHA-256 lineage in <dir>/evidence_ledger.ndjson (EVID-NNN)",
        "  --summary          Print compact high-signal JSON summary instead of full payload",
        "  --max-bytes <N>    Cap stdout payload size to N bytes (full output still retained with --case/--output)",
        "  --output <path>    Write full stdout payload to <path>",
        "",
        "Core workflow & setup commands:",
        "  doctor             Check Python, all bundled engines, offline wordlist, skill assets & host tools",
        "  selftest           Run <4s zero-network end-to-end verification of every core subsystem",
        "  setup              Register Agent Skill in claude-code | codex | cursor | antigravity | gemini-cli | opencode | windsurf | all",
        "  schema [cmd]       Print exact JSON/CSV input schema & copy-pasteable minimal example for any command",
        "  init <case_dir>    Create investigation workspace (raw, evidence, analysis, audits, exhibits)",
        "  route <target>     Inspect file/dir/URL/string and return lane, first moves, guide & pitfalls",
        "  status <case_dir>  Show completed stages, sources, claims, verdicts, open unknowns & next step",
        "  source             add | list lineage-tracked sources in <case_dir>/sources.json",
        "  claim              add | list validated 11-field claims in <case_dir>/claims.json",
        "  unknown            add | resolve | list explicit UNK-NNN records",
        "  report-check       Lint report draft against ledger EVID-NNN, open UNK-NNN & prohibited certainty phrases",
        "  evidence           list | inspect | verify | export retained EVID-NNN records",
        "  scaffold-audit     Pre-populate publication_manifest.json & ach_case.json from full case state",
        "  check-archive      Live HTTP accessibility check (never bypasses paywalls/CAPTCHAs)",
        "  search-prior-art   Query open APIs: arxiv, crossref, openalex, ia, oeis, wayback, wikipedia, wikidata, europepmc",
        "  check-github-repo  Search public GitHub repo via git/trees?recursive=1 (no 1k cap) + optional PR/issue search",
        "  triage             Bundle viral-claim red-flag triage + live archive check + Wayback Machine lookup",
        "",
        "Domain engine groups (pass --help after any subcommand for full flags):",
        "  ingest             Stage 1 universal SHA-256 custody & W3C PROV-O onboarding (files & directories)",
        "  inspect            Zero-dep forensic inspector for PDF, DOCX/XLSX/PPTX/EPUB, ZIP/TAR, SQLite, EML, HTML/HAR, images & binaries",
        "  gate               cipher | script | cross-modal",
        "  decipher           ground | fragment-join | visual-join | audit-ledger | verify-calendar |",
        "                     algebraic-crib | geometry-anomalies | initialism-bayes | calibrated-solve | build-cpp",
        "  graph              link | ingest | query-as-of | temporal-components | detect-contradictions",
        "  forensics          collate | csv-profile | stylometry-attribute | stylometry-rolling | benford | map-cluster |",
        "                     rossmo-cgt | graph-centrality | video-gravity | video-dual-drop | solar-chronolocate |",
        "                     material-dating | image-audit",
        "  science            fade-screen | control-positions | field-census | period-sweep | dust-energy-balance",
        "  math               eval | verify-identity | lll-relation | hunt-counterexample | audit-lean",
        "  integrity          source-lineage | claim-registry | originality-audit | adversarial-review | full-audit",
        "  adjudicate         ach | publication-gate | lang-tier | blind-holdout | mask-critique | claim-triage",
    ]
    print("\n".join(lines))


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print_help()
        return 0
    if args[0] in ("-V", "--version"):
        print(f"uncover {VERSION}")
        return 0

    head = args[0]
    rest = args[1:]

    builtins = {
        "doctor": cmd_doctor,
        "selftest": cmd_selftest,
        "setup": cmd_setup,
        "schema": cmd_schema,
        "init": cmd_init,
        "route": cmd_route,
        "status": cmd_status,
        "source": cmd_source,
        "claim": cmd_claim,
        "unknown": cmd_unknown,
        "report-check": cmd_report_check,
        "evidence": cmd_evidence,
        "scaffold-audit": cmd_scaffold_audit,
        "check-archive": cmd_check_archive,
        "search-prior-art": cmd_search_prior_art,
        "check-github-repo": cmd_check_github_repo,
        "triage": cmd_triage,
    }
    if head in builtins:
        return builtins[head](rest)

    if head in ("ingest", "inspect"):
        return dispatch_engine(head, None, rest)

    if head in GROUP_SUBCMDS:
        if not rest or rest[0] in ("-h", "--help"):
            print(f"Usage: uncover {head} <subcommand> [options]\nSubcommands: {', '.join(GROUP_SUBCMDS[head])}")
            return 0
        subcmd = rest[0]
        sub_rest = rest[1:]
        if head == "decipher" and subcmd == "build-cpp":
            return cmd_build_cpp(sub_rest)
        if (head, subcmd) not in ENGINE_ROUTES:
            _json_print({
                "status": "ERROR",
                "error_code": "unknown_subcommand",
                "command": head,
                "subcommand": subcmd,
                "available": GROUP_SUBCMDS[head],
            })
            return 2
        return dispatch_engine(head, subcmd, sub_rest)

    _json_print({
        "status": "ERROR",
        "error_code": "unknown_command",
        "command": head,
        "remediation": "Run `uncover --help` to see all available commands.",
    })
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
