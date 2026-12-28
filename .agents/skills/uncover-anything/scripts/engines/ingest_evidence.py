#!/usr/bin/env python3
"""
ingest_evidence.py — Deterministic Universal Evidence Ingestion, SHA-256 Hashing,
W3C PROV-O Logging, Schema Validation (ATF, EpiDoc/Leiden, CLDF, FtM 4.0, PDF,
Office, Archive, SQLite, Email, JSON, CSV, Text, Binary, Directory),
and Image/Media Physical Metadata Scanner.

Part of the `uncover-anything` universal investigation CLI (v3.1.0).
Zero mandatory external dependencies (Python 3.10+ stdlib; optional PIL/exiftool/c2patool).
"""

from __future__ import annotations

import argparse
import csv
import datetime
import email
import email.policy
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

try:
    from PIL import Image, ExifTags
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


FTM_VALID_SCHEMAS = {
    "Person", "Company", "Organization", "PublicBody", "LegalEntity",
    "Asset", "BankAccount", "RealEstate", "Vehicle", "Vessel",
    "Document", "Email", "Passport", "Identification",
    "Address", "Event", "Payment", "Directorship", "Ownership",
    "Associate", "Family", "Membership", "Employment", "Sanction",
}

LEIDEN_PATTERNS = {
    "supplied_restoration": r"\[[^\]\-][^\]]*\]",
    "lacuna_known_extent": r"\[-\d+-\]|\[\.{2,}\]",
    "lacuna_unknown_extent": r"\[---\]",
    "expanded_abbreviation": r"\([A-Za-z\u0370-\u03FF\u1F00-\u1FFF]+\)",
    "superfluous_editorial": r"\{[^}]+\}",
    "erased_rasura": r"⟦[^⟧]+⟧|\[\[[^\]]+\]\]",
    "underdot_unclear": r"[\u0323]",
}

OFFICE_EXTS = {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".epub"}
ARCHIVE_EXTS = {".zip", ".tar", ".tgz", ".gz", ".bz2", ".xz"}
MEDIA_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".gif", ".bmp"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_directory(root: Path, max_files: int = 5000) -> tuple[str, list[dict], bool]:
    """Compute deterministic manifest SHA-256 over sorted relative file paths + file hashes."""
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        filenames.sort()
        for fn in filenames:
            files.append(Path(dirpath) / fn)
    truncated = len(files) > max_files
    h = hashlib.sha256()
    entries: list[dict] = []
    for p in files[:max_files]:
        rel = p.relative_to(root).as_posix()
        try:
            fhash = sha256_file(p)
            size = p.stat().st_size
        except OSError as exc:
            fhash = f"UNREADABLE:{exc}"
            size = -1
        h.update(f"{rel}\t{fhash}\n".encode("utf-8"))
        entries.append({"relative_path": rel, "sha256": fhash, "size_bytes": size})
    if truncated:
        h.update(f"TRUNCATED_TOTAL_FILES:{len(files)}\n".encode("utf-8"))
    return h.hexdigest(), entries, truncated


def build_prov_record(
    artifact_id: str,
    source_path: str,
    sha256_hex: str,
    schema_type: str,
    agent_id: str,
    tool_version: str = "ingest_evidence.py/3.1.0",
    notes: str = "",
    source_type: str = "digitized_reproduction",
    physical_collection_id: str = "",
    derived_from: list[str] | None = None,
    retrieval_status: str = "success",
) -> dict:
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    entity_urn = f"urn:uncover:entity:{artifact_id}:{sha256_hex[:12]}"
    activity_urn = f"urn:uncover:activity:ingest:{sha256_hex[:12]}:{int(datetime.datetime.now(datetime.timezone.utc).timestamp())}"
    rec = {
        "@context": {
            "prov": "http://www.w3.org/ns/prov#",
            "xsd": "http://www.w3.org/2001/XMLSchema#",
            "uncover": "https://uncover.local/ns#",
        },
        "@id": entity_urn,
        "@type": "prov:Entity",
        "uncover:artifactId": artifact_id,
        "uncover:sourcePath": source_path,
        "uncover:sha256": sha256_hex,
        "uncover:schemaType": schema_type,
        "uncover:sourceType": source_type,
        "uncover:retrievalStatus": retrieval_status,
        "uncover:epistemicWarning": "Provenance tracks lineage and immutability, NOT ground truth or novelty. Pair with historical-research-integrity and adjudicate-ach-holdout.",
        "prov:generatedAtTime": {"@value": now_iso, "@type": "xsd:dateTime"},
        "prov:wasGeneratedBy": {
            "@id": activity_urn,
            "@type": "prov:Activity",
            "uncover:toolVersion": tool_version,
            "uncover:notes": notes,
            "prov:wasAssociatedWith": {
                "@id": f"urn:uncover:agent:{re.sub(r'[^A-Za-z0-9_.-]+', '_', agent_id)}",
                "@type": "prov:SoftwareAgent",
                "uncover:agentName": agent_id,
            },
        },
    }
    if physical_collection_id:
        rec["uncover:physicalCollectionId"] = physical_collection_id
    if derived_from:
        rec["prov:wasDerivedFrom"] = derived_from
    return rec


def validate_atf(text: str) -> dict:
    lines = text.splitlines()
    tablet_ids = []
    surfaces = []
    line_entries = []
    editorial_flags = {"correction_!": 0, "uncertain_?": 0, "damaged_#": 0, "unclear_x": 0, "unidentified_X": 0}
    errors = []

    for idx, raw in enumerate(lines, start=1):
        s = raw.strip()
        if not s:
            continue
        if s.startswith("&"):
            m = re.match(r"^&([A-Z]\d+)\b", s)
            if m:
                tablet_ids.append(m.group(1))
            else:
                errors.append(f"Line {idx}: malformed '&' catalog anchor: {s[:40]}")
        elif s.startswith("@"):
            surfaces.append(s)
        elif re.match(r"^\d+['\"]*\.", s):
            line_entries.append(s)
            editorial_flags["correction_!"] += s.count("!")
            editorial_flags["uncertain_?"] += s.count("?")
            editorial_flags["damaged_#"] += s.count("#")
            editorial_flags["unclear_x"] += len(re.findall(r"(?<![A-Za-z])x(?![A-Za-z])", s))
            editorial_flags["unidentified_X"] += len(re.findall(r"(?<![A-Za-z])X(?![A-Za-z])", s))

    if not tablet_ids:
        errors.append("Missing CDLI/ORACC catalog anchor (expected '&P######' or '&Q######').")
    if not line_entries:
        errors.append("No numbered transliteration lines (e.g. '1. ...') detected.")

    return {
        "schema": "cdli_oracc_atf",
        "valid": len(errors) == 0,
        "tablet_ids": tablet_ids,
        "surface_tags": surfaces[:20],
        "transliteration_line_count": len(line_entries),
        "editorial_flags": editorial_flags,
        "errors": errors,
    }


def validate_epidoc_or_leiden(text: str) -> dict:
    stripped = text.strip()
    is_xml = stripped.startswith("<")
    errors = []
    xml_info = {}
    leiden_counts = {k: len(re.findall(pat, text)) for k, pat in LEIDEN_PATTERNS.items()}

    if is_xml:
        try:
            root = ET.fromstring(stripped)
            tag_names = {el.tag.split("}")[-1] for el in root.iter()}
            has_tei = root.tag.endswith("TEI") or "TEI" in tag_names
            xml_info = {
                "root_tag": root.tag.split("}")[-1],
                "is_tei_epidoc": has_tei,
                "edition_divs": sum(1 for el in root.iter() if el.tag.endswith("div") and el.attrib.get("type") == "edition"),
                "supplied_tags": sum(1 for el in root.iter() if el.tag.endswith("supplied")),
                "gap_tags": sum(1 for el in root.iter() if el.tag.endswith("gap")),
                "unclear_tags": sum(1 for el in root.iter() if el.tag.endswith("unclear")),
                "orig_tags_warning": sum(1 for el in root.iter() if el.tag.endswith("orig")),
            }
            if not has_tei:
                errors.append("XML parses cleanly but lacks TEI/EpiDoc root or namespace structure.")
        except ET.ParseError as exc:
            errors.append(f"XML parse error: {exc}")
    else:
        if sum(leiden_counts.values()) == 0 and len(stripped) < 5:
            errors.append("Input too short to validate as Leiden epigraphic text.")

    return {
        "schema": "epidoc_xml" if is_xml else "leiden_epigraphic_text",
        "valid": len(errors) == 0,
        "xml_structure": xml_info if is_xml else None,
        "leiden_markup_counts": leiden_counts,
        "diplomatic_conjecture_separated": (
            bool(xml_info.get("supplied_tags", 0) + xml_info.get("gap_tags", 0) > 0)
            if is_xml
            else sum(leiden_counts.values()) > 0
        ),
        "errors": errors,
    }


def validate_cldf_csv(path: Path) -> dict:
    errors = []
    warnings = []
    delim = "\t" if path.suffix.lower() == ".tsv" else ","
    with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f, delimiter=delim)
        headers = reader.fieldnames or []
        rows = list(reader)

    header_set = set(headers)
    cldf_standard_match = {"ID", "Language_ID", "Parameter_ID", "Form"}.issubset(header_set)
    if not headers:
        errors.append("CSV has no header row.")
    if not rows:
        errors.append("CSV has 0 data rows.")
    if not cldf_standard_match:
        warnings.append(
            "Table is valid UTF-8 CSV but does not yet match full CLDF FormTable columns "
            "(ID, Language_ID, Parameter_ID, Form). Add explicit Uncertainty/Provenance columns rather than cell colors."
        )

    formula_cells = 0
    empty_id_rows = 0
    id_col = headers[0] if headers else None
    seen_ids = set()
    dup_ids = 0
    for r in rows:
        if id_col:
            v = (r.get(id_col) or "").strip()
            if not v:
                empty_id_rows += 1
            elif v in seen_ids:
                dup_ids += 1
            else:
                seen_ids.add(v)
        for val in r.values():
            if isinstance(val, str) and val.startswith("="):
                formula_cells += 1

    if dup_ids > 0:
        warnings.append(f"Detected {dup_ids} duplicate values in first column '{id_col}'.")
    if formula_cells > 0:
        warnings.append(f"Detected {formula_cells} raw spreadsheet formulas starting with '=' — export evaluated values for ML/linkage.")

    return {
        "schema": "cldf_csv_table",
        "valid": len(errors) == 0,
        "cldf_formtable_compliant": cldf_standard_match,
        "columns": headers,
        "row_count": len(rows),
        "duplicate_first_col_ids": dup_ids,
        "empty_first_col_ids": empty_id_rows,
        "warnings": warnings,
        "errors": errors,
    }


def validate_generic_csv(path: Path) -> dict:
    errors = []
    warnings = []
    delim = "\t" if path.suffix.lower() == ".tsv" else ","
    try:
        with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
            reader = csv.reader(f, delimiter=delim)
            headers = next(reader, [])
            row_count = 0
            formula_cells = 0
            for row in reader:
                row_count += 1
                for cell in row:
                    if cell.startswith("="):
                        formula_cells += 1
    except Exception as exc:
        return {"schema": "tabular_csv", "valid": False, "errors": [str(exc)]}
    if not headers:
        errors.append("CSV/TSV file has no header row.")
    if formula_cells > 0:
        warnings.append(f"Detected {formula_cells} spreadsheet formula cells starting with '='.")
    return {
        "schema": "tabular_csv",
        "valid": len(errors) == 0,
        "delimiter": delim,
        "columns": headers,
        "column_count": len(headers),
        "row_count": row_count,
        "formula_cells": formula_cells,
        "warnings": warnings,
        "errors": errors,
    }


def validate_ftm_json(path: Path) -> dict:
    errors = []
    warnings = []
    raw_text = path.read_text(encoding="utf-8").strip()
    entities = []
    if raw_text.startswith("["):
        entities = json.loads(raw_text)
    elif raw_text.startswith("{"):
        lines = [ln for ln in raw_text.splitlines() if ln.strip()]
        if len(lines) > 1 and all(ln.strip().startswith("{") for ln in lines):
            entities = [json.loads(ln) for ln in lines]
        else:
            obj = json.loads(raw_text)
            entities = obj.get("entities", [obj]) if isinstance(obj, dict) else []
    else:
        errors.append("Input is not JSON or NDJSON.")

    schema_counts = {}
    for idx, ent in enumerate(entities):
        if not isinstance(ent, dict):
            errors.append(f"Record {idx}: expected JSON object.")
            continue
        eid = ent.get("id")
        sch = ent.get("schema")
        props = ent.get("properties")
        if not eid:
            errors.append(f"Record {idx}: missing required 'id'.")
        if not sch:
            errors.append(f"Record {idx}: missing required 'schema'.")
        else:
            schema_counts[sch] = schema_counts.get(sch, 0) + 1
            if sch not in FTM_VALID_SCHEMAS:
                warnings.append(f"Record {idx}: non-standard FtM schema '{sch}'.")
        if not isinstance(props, dict):
            errors.append(f"Record {idx}: 'properties' must be an object mapping field -> list of values.")
        else:
            for k, v in props.items():
                if not isinstance(v, list):
                    errors.append(f"Record {idx}: FtM property '{k}' must be a multi-value list, got {type(v).__name__}.")

    return {
        "schema": "followthemoney_4.0",
        "valid": len(errors) == 0,
        "entity_count": len(entities),
        "schema_counts": schema_counts,
        "warnings": warnings[:10],
        "errors": errors[:20],
    }


def validate_generic_json(path: Path) -> dict:
    raw_text = path.read_text(encoding="utf-8", errors="replace").strip()
    try:
        if path.suffix.lower() == ".ndjson" or (
            raw_text.startswith("{") and len(raw_text.splitlines()) > 1
            and all(ln.strip().startswith("{") for ln in raw_text.splitlines() if ln.strip())
        ):
            rows = [json.loads(ln) for ln in raw_text.splitlines() if ln.strip()]
            return {
                "schema": "generic_ndjson",
                "valid": True,
                "record_count": len(rows),
                "sample_keys": sorted(rows[0].keys())[:25] if rows and isinstance(rows[0], dict) else [],
                "errors": [],
            }
        obj = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        return {"schema": "generic_json", "valid": False, "errors": [f"JSON parse error: {exc}"]}

    if isinstance(obj, dict):
        return {
            "schema": "generic_json",
            "valid": True,
            "root_type": "object",
            "top_level_keys": sorted(obj.keys())[:40],
            "key_count": len(obj),
            "errors": [],
        }
    if isinstance(obj, list):
        return {
            "schema": "generic_json",
            "valid": True,
            "root_type": "array",
            "item_count": len(obj),
            "sample_keys": sorted(obj[0].keys())[:25] if obj and isinstance(obj[0], dict) else [],
            "errors": [],
        }
    return {"schema": "generic_json", "valid": True, "root_type": type(obj).__name__, "errors": []}


def validate_pdf(path: Path) -> dict:
    raw = path.read_bytes()
    header_ok = raw.startswith(b"%PDF-")
    ver_m = re.match(rb"%PDF-(\d+\.\d+)", raw[:16])
    eof_count = raw.count(b"%%EOF")
    pages = len(re.findall(rb"/Type\s*/Page\b", raw))
    encrypted = b"/Encrypt" in raw
    return {
        "schema": "pdf_document",
        "valid": header_ok,
        "size_bytes": len(raw),
        "pdf_version": ver_m.group(1).decode("ascii") if ver_m else None,
        "page_object_count_approx": pages,
        "incremental_eof_markers": eof_count,
        "encrypted_marker_present": encrypted,
        "next_recommended_command": f'uncover inspect --input "{path}"',
        "errors": [] if header_ok else ["Missing %PDF- header."],
    }


def validate_office(path: Path) -> dict:
    errors = []
    members: list[str] = []
    try:
        with zipfile.ZipFile(path, "r") as zf:
            members = zf.namelist()
    except zipfile.BadZipFile as exc:
        errors.append(f"Invalid OOXML/EPUB zip container: {exc}")
    return {
        "schema": "office_or_epub_container",
        "valid": len(errors) == 0,
        "extension": path.suffix.lower(),
        "size_bytes": path.stat().st_size,
        "member_count": len(members),
        "sample_members": members[:15],
        "next_recommended_command": f'uncover inspect --input "{path}"',
        "errors": errors,
    }


def validate_archive(path: Path) -> dict:
    errors = []
    members: list[str] = []
    kind = "archive"
    if zipfile.is_zipfile(path):
        kind = "zip"
        try:
            with zipfile.ZipFile(path, "r") as zf:
                members = zf.namelist()
        except Exception as exc:
            errors.append(str(exc))
    else:
        try:
            with tarfile.open(path, "r:*") as tf:
                kind = "tar"
                members = [m.name for m in tf.getmembers()]
        except Exception as exc:
            errors.append(f"Unrecognized or corrupt archive container: {exc}")
    return {
        "schema": f"{kind}_archive",
        "valid": len(errors) == 0,
        "size_bytes": path.stat().st_size,
        "member_count": len(members),
        "sample_members": members[:15],
        "next_recommended_command": f'uncover inspect --input "{path}"',
        "errors": errors,
    }


def validate_sqlite(path: Path) -> dict:
    errors = []
    tables: list[str] = []
    try:
        uri = path.resolve().as_uri() + "?mode=ro"
        con = sqlite3.connect(uri, uri=True)
        try:
            cur = con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
            tables = [r[0] for r in cur.fetchall()]
        finally:
            con.close()
    except Exception as exc:
        errors.append(f"SQLite read-only open failed: {exc}")
    return {
        "schema": "sqlite_database",
        "valid": len(errors) == 0,
        "size_bytes": path.stat().st_size,
        "table_count": len(tables),
        "tables": tables[:40],
        "read_only_verified": True,
        "next_recommended_command": f'uncover inspect --input "{path}"',
        "errors": errors,
    }


def validate_email(path: Path) -> dict:
    try:
        msg = email.message_from_bytes(path.read_bytes(), policy=email.policy.default)
        return {
            "schema": "rfc5322_email",
            "valid": True,
            "from": str(msg.get("From", "")),
            "to": str(msg.get("To", "")),
            "subject": str(msg.get("Subject", "")),
            "date": str(msg.get("Date", "")),
            "message_id": str(msg.get("Message-ID", "")),
            "received_hop_count": len(msg.get_all("Received", [])),
            "next_recommended_command": f'uncover inspect --input "{path}"',
            "errors": [],
        }
    except Exception as exc:
        return {"schema": "rfc5322_email", "valid": False, "errors": [str(exc)]}


def validate_plain_text(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    words = text.split()
    return {
        "schema": "plain_text",
        "valid": True,
        "size_bytes": path.stat().st_size,
        "line_count": len(lines),
        "word_count": len(words),
        "char_count": len(text),
        "errors": [],
    }


def validate_binary(path: Path) -> dict:
    with path.open("rb") as fh:
        head = fh.read(32)
    return {
        "schema": "generic_binary",
        "valid": True,
        "size_bytes": path.stat().st_size,
        "magic_hex_prefix": head[:16].hex(),
        "next_recommended_command": f'uncover inspect --input "{path}"',
        "errors": [],
    }


def validate_directory(path: Path, entries: list[dict], truncated: bool) -> dict:
    ext_counts: dict[str, int] = {}
    total_bytes = 0
    for e in entries:
        ext = Path(e["relative_path"]).suffix.lower() or "(no_ext)"
        ext_counts[ext] = ext_counts.get(ext, 0) + 1
        if e["size_bytes"] >= 0:
            total_bytes += e["size_bytes"]
    return {
        "schema": "directory_manifest",
        "valid": True,
        "file_count_hashed": len(entries),
        "truncated_at_limit": truncated,
        "total_size_bytes": total_bytes,
        "extension_breakdown": dict(sorted(ext_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:25]),
        "files_preview": entries[:30],
        "errors": [],
    }


def inspect_media_file(path: Path) -> dict:
    raw = path.read_bytes()
    has_jumb = b"jumb" in raw
    has_c2pa_marker = (b"c2pa" in raw.lower()) or (b"c2ma" in raw.lower())
    exif_summary = {}
    dimensions = None
    fmt = None

    if HAS_PIL:
        try:
            with Image.open(path) as img:
                dimensions = {"width": img.width, "height": img.height}
                fmt = img.format
                exif = img.getexif()
                if exif:
                    for tag_id, val in exif.items():
                        name = ExifTags.TAGS.get(tag_id, str(tag_id))
                        exif_summary[name] = str(val)[:200]
        except Exception as exc:
            exif_summary["pil_error"] = str(exc)

    ext_tools = {}
    if shutil.which("exiftool"):
        try:
            res = subprocess.run(["exiftool", "-j", str(path)], capture_output=True, text=True, timeout=10)
            if res.returncode == 0:
                ext_tools["exiftool"] = json.loads(res.stdout)[0]
        except Exception as exc:
            ext_tools["exiftool_error"] = str(exc)
    if shutil.which("c2patool"):
        try:
            res = subprocess.run(["c2patool", str(path)], capture_output=True, text=True, timeout=10)
            ext_tools["c2patool_returncode"] = res.returncode
            ext_tools["c2patool_stdout"] = res.stdout[:1000]
        except Exception as exc:
            ext_tools["c2patool_error"] = str(exc)

    capture_guidance = (
        "Do NOT feed raw tablet/manuscript scans to a general VLM for primary transcription. "
        "Use GigaMesh MSII (3D clay/stone), Highlight RTI (shallow relief), MSI/XRF (palimpsests), "
        "or specialist HTR (Kraken/eScriptorium/CuReD) first."
    )

    return {
        "schema": "media_artifact",
        "valid": True,
        "format": fmt,
        "dimensions": dimensions,
        "size_bytes": len(raw),
        "c2pa_jumbf_bytes_detected": has_jumb and has_c2pa_marker,
        "c2pa_absence_note": "Social uploads and screenshots routinely strip C2PA manifests; absence is NOT proof of forgery.",
        "exif_tags": exif_summary,
        "external_tool_outputs": ext_tools,
        "capture_guidance": capture_guidance,
    }


def _looks_like_ftm(raw_text: str) -> bool:
    try:
        stripped = raw_text.strip()
        if not stripped:
            return False
        if stripped.startswith("["):
            data = json.loads(stripped)
            sample = data[0] if isinstance(data, list) and data else None
        elif stripped.startswith("{"):
            first_line = next((ln for ln in stripped.splitlines() if ln.strip()), "")
            try:
                obj = json.loads(stripped)
            except json.JSONDecodeError:
                obj = json.loads(first_line)
            if isinstance(obj, dict) and isinstance(obj.get("entities"), list) and obj["entities"]:
                sample = obj["entities"][0]
            else:
                sample = obj
        else:
            return False
        return (
            isinstance(sample, dict)
            and isinstance(sample.get("schema"), str)
            and isinstance(sample.get("properties"), dict)
            and "id" in sample
        )
    except Exception:
        return False


def detect_schema(path: Path) -> str:
    if path.is_dir():
        return "directory"

    ext = path.suffix.lower()
    try:
        with path.open("rb") as fh:
            head_bytes = fh.read(4096)
    except OSError:
        head_bytes = b""

    # 1. Magic-byte detection first (prevents .pdf or binaries from being misclassified as EpiDoc)
    if head_bytes.startswith(b"%PDF-"):
        return "pdf"
    if head_bytes.startswith(b"SQLite format 3\x00"):
        return "sqlite"
    if (
        head_bytes.startswith(b"\x89PNG\r\n\x1a\n")
        or head_bytes.startswith(b"\xff\xd8\xff")
        or head_bytes.startswith((b"II*\x00", b"MM\x00*", b"GIF87a", b"GIF89a"))
        or (head_bytes.startswith(b"RIFF") and head_bytes[8:12] == b"WEBP")
    ):
        return "media"
    if head_bytes.startswith(b"PK\x03\x04"):
        return "office" if ext in OFFICE_EXTS else "archive"
    if head_bytes.startswith((b"\x1f\x8b", b"BZh", b"\xfd7zXZ\x00")) or ext in ARCHIVE_EXTS:
        return "archive"

    # 2. Extension-guided structured formats
    if ext == ".atf":
        return "atf"
    if ext in {".epidoc"}:
        return "epidoc"
    if ext in {".eml"}:
        return "email"
    if ext in MEDIA_EXTS:
        return "media"
    if ext in {".csv", ".tsv"}:
        delim = "\t" if ext == ".tsv" else ","
        first_line = head_bytes.decode("utf-8", errors="replace").splitlines()[:1]
        if first_line:
            cols = {c.strip() for c in next(csv.reader(first_line, delimiter=delim), [])}
            if {"ID", "Language_ID", "Parameter_ID", "Form"}.issubset(cols):
                return "cldf"
        return "csv"
    if ext in {".json", ".ndjson", ".ftm"}:
        if ext == ".ftm":
            return "ftm"
        try:
            full_text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            full_text = ""
        return "ftm" if _looks_like_ftm(full_text) else "json"

    # 3. Binary vs text sniff
    if b"\x00" in head_bytes:
        return "binary"

    head = head_bytes.decode("utf-8", errors="ignore")[:1000].strip()
    if head.startswith(("&P", "&Q")) or "@tablet" in head:
        return "atf"
    if ext == ".xml" or head.startswith("<"):
        if "<TEI" in head or "tei-c.org" in head or "<epidoc" in head.lower():
            return "epidoc"
        return "text"
    if re.search(r"(?m)^From:\s+.+\n(?:.*\n){0,8}(?:Subject|Date|To):\s+", head):
        return "email"
    if head.startswith(("{", "[")):
        try:
            full_text = path.read_text(encoding="utf-8", errors="replace")
            json.loads(full_text)
            return "ftm" if _looks_like_ftm(full_text) else "json"
        except Exception:
            pass
    return "text"


def main():
    ap = argparse.ArgumentParser(
        description="Deterministic universal evidence ingestion: SHA-256 hashing, W3C PROV-O logging, and schema validation."
    )
    ap.add_argument("--input", required=True, help="Path to artifact file or directory to ingest and validate.")
    ap.add_argument(
        "--schema",
        default="auto",
        choices=[
            "auto", "atf", "epidoc", "cldf", "ftm", "media",
            "pdf", "office", "archive", "sqlite", "email",
            "json", "csv", "text", "binary", "directory",
        ],
        help="Target data standard to validate against (default: auto).",
    )
    ap.add_argument("--artifact-id", default=None, help="Stable identifier for the artifact (defaults to filename stem).")
    ap.add_argument("--agent", default="uncover-anything/3.1.0", help="Agent/model identifier for W3C PROV-O log.")
    ap.add_argument("--prov-log", default=None, help="Optional path to append JSON-LD W3C PROV-O entry (NDJSON).")
    ap.add_argument("--notes", default="", help="Optional ingestion notes recorded in W3C PROV-O activity.")
    ap.add_argument(
        "--source-type",
        default="digitized_reproduction",
        choices=[
            "original_document",
            "digitized_reproduction",
            "institutional_catalogue",
            "secondary_publication",
            "syndicated_article",
            "ai_generated_summary",
            "internal_research_output",
        ],
        help="Canonical v3.0 source lineage category (default: digitized_reproduction).",
    )
    ap.add_argument("--physical-collection-id", default="", help="Canonical ID linking mirrors/catalogues of the same physical archive.")
    ap.add_argument("--derived-from", default="", help="Comma-separated parent source IDs for lineage tracking.")
    ap.add_argument(
        "--retrieval-status",
        default="success",
        choices=["success", "http_error", "timeout", "paywalled", "blocked", "login_required", "truncated", "failed"],
        help="Retrieval outcome status (never treat non-success as negative evidence).",
    )
    ap.add_argument("--dry-run", action="store_true", help="Do not write to --prov-log even if specified.")
    args = ap.parse_args()

    path = Path(args.input).expanduser().resolve()
    if not path.exists():
        print(json.dumps({"error": f"Input path not found: {path}"}), file=sys.stderr)
        sys.exit(2)

    schema = detect_schema(path) if args.schema == "auto" else args.schema
    artifact_id = args.artifact_id or (path.name if path.is_dir() else path.stem)

    if path.is_dir():
        schema = "directory"
        digest, dir_entries, truncated = sha256_directory(path)
        validation = validate_directory(path, dir_entries, truncated)
    else:
        digest = sha256_file(path)
        if schema == "atf":
            validation = validate_atf(path.read_text(encoding="utf-8", errors="replace"))
        elif schema == "epidoc":
            validation = validate_epidoc_or_leiden(path.read_text(encoding="utf-8", errors="replace"))
        elif schema == "cldf":
            validation = validate_cldf_csv(path)
        elif schema == "ftm":
            validation = validate_ftm_json(path)
        elif schema == "media":
            validation = inspect_media_file(path)
        elif schema == "pdf":
            validation = validate_pdf(path)
        elif schema == "office":
            validation = validate_office(path)
        elif schema == "archive":
            validation = validate_archive(path)
        elif schema == "sqlite":
            validation = validate_sqlite(path)
        elif schema == "email":
            validation = validate_email(path)
        elif schema == "json":
            validation = validate_generic_json(path)
        elif schema == "csv":
            validation = validate_generic_csv(path)
        elif schema == "text":
            validation = validate_plain_text(path)
        elif schema == "binary":
            validation = validate_binary(path)
        else:
            print(json.dumps({"error": f"Unsupported schema: {schema}"}), file=sys.stderr)
            sys.exit(2)

    derived_list = [x.strip() for x in args.derived_from.split(",") if x.strip()]
    prov = build_prov_record(
        artifact_id=artifact_id,
        source_path=str(path),
        sha256_hex=digest,
        schema_type=validation["schema"],
        agent_id=args.agent,
        notes=args.notes,
        source_type=args.source_type,
        physical_collection_id=args.physical_collection_id,
        derived_from=derived_list or None,
        retrieval_status=args.retrieval_status,
    )

    logged = False
    if args.prov_log and not args.dry_run:
        log_path = Path(args.prov_log).expanduser().resolve()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as lf:
            lf.write(json.dumps(prov, ensure_ascii=False) + "\n")
        logged = True

    result = {
        "status": "PASS" if validation.get("valid", False) else "FAIL_VALIDATION",
        "artifact_id": artifact_id,
        "sha256": digest,
        "detected_schema": schema,
        "source_type": args.source_type,
        "physical_collection_id": args.physical_collection_id or "COLLECTION_TODO",
        "retrieval_status": args.retrieval_status,
        "validation": validation,
        "prov_o": prov,
        "prov_log_written": logged,
        "dry_run": args.dry_run,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if validation.get("valid", False) else 1)


if __name__ == "__main__":
    main()
