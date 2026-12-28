"""Unit & integration tests for the unified uncover.py CLI, ledgers, router, and archive check."""

from __future__ import annotations

import functools
import http.server
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
UNCOVER = REPO_ROOT / ".agents" / "skills" / "uncover-anything" / "scripts" / "uncover.py"


def run_uncover(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(UNCOVER), *args], capture_output=True, text=True)


class _ArchiveMockHandler(http.server.BaseHTTPRequestHandler):
    def do_HEAD(self) -> None:
        self._respond(send_body=False)

    def do_GET(self) -> None:
        self._respond(send_body=True)

    def _respond(self, *, send_body: bool) -> None:
        if self.path == "/ok":
            code, body = 200, b"ok"
        elif self.path == "/paywall":
            code, body = 402, b"payment required"
        elif self.path == "/blocked":
            code, body = 403, b"forbidden"
        else:
            code, body = 404, b"missing"
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if send_body:
            self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


class TestUncoverCLI(unittest.TestCase):
    def test_doctor_reports_all_required_assets(self) -> None:
        p = run_uncover("doctor", "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertEqual(data["status"], "OK")
        self.assertGreaterEqual(data["engines_required_count"], 22)
        self.assertEqual(data["engines_available_count"], data["engines_required_count"])
        self.assertTrue(data["optional_tools"]["bundled_english_wordlist"]["available"])

    def test_route_across_8_target_classes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            lean_f = d / "proof.lean"
            lean_f.write_text("theorem t : True := trivial\n", encoding="utf-8")
            csv_f = d / "invoices.csv"
            csv_f.write_text("record_id,amount,full_name\n1,123.45,Alice\n", encoding="utf-8")
            sci_f = d / "epochs.json"
            sci_f.write_text(json.dumps({"epochs": []}), encoding="utf-8")
            ach_f = d / "ach.json"
            ach_f.write_text(json.dumps({"hypotheses": [], "evidence": []}), encoding="utf-8")
            prose_f = d / "essay.txt"
            prose_f.write_text("word " * 600, encoding="utf-8")
            png_f = d / "img.png"
            png_f.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)

            cases = [
                ("https://arxiv.org", "Archive"),
                ("AEN8K8M8NAM", "Short Cryptogram"),
                (str(lean_f), "Lean 4"),
                (str(csv_f), "Tabular"),
                (str(sci_f), "Scientific Archive"),
                (str(ach_f), "ACH"),
                (str(prose_f), "Stylometry"),
                (str(png_f), "Image"),
            ]
            for target, expected_substr in cases:
                p = run_uncover("route", target, "--json")
                self.assertEqual(p.returncode, 0, f"route failed for {target}: {p.stderr}")
                out = json.loads(p.stdout)
                self.assertIn(expected_substr, out["domain_lane"], f"Mismatch for {target}: {out}")

    def test_case_ledger_unknowns_verify_tamper_export_scaffold(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            case_dir = Path(td) / "case"
            raw_file = Path(td) / "sample.txt"
            raw_file.write_text("AEN8K8M8NAM\n", encoding="utf-8")

            p = run_uncover("init", str(case_dir), "--title", "Unit Test Case", "--question", "Is sample solvable?")
            self.assertEqual(p.returncode, 0, p.stderr)

            # Ingest with --case and --summary
            p_ing = run_uncover(
                "ingest",
                "--input", str(raw_file),
                "--schema", "auto",
                "--artifact-id", "ART_01",
                "--source-type", "original_document",
                "--physical-collection-id", "COLL_TEST",
                "--retrieval-status", "success",
                "--case", str(case_dir),
                "--summary",
            )
            self.assertEqual(p_ing.returncode, 0, p_ing.stderr)
            s_ing = json.loads(p_ing.stdout)
            self.assertEqual(s_ing["evidence_id"], "EVID-001")

            # Gate cipher with --case and --summary
            p_gate = run_uncover(
                "gate", "cipher",
                "--input", str(raw_file),
                "--cipher-model", "homophonic",
                "--alphabet-size", "26",
                "--case", str(case_dir),
                "--summary",
            )
            self.assertEqual(p_gate.returncode, 0, p_gate.stderr)
            s_gate = json.loads(p_gate.stdout)
            self.assertEqual(s_gate["evidence_id"], "EVID-002")

            # Unknown add/list/resolve
            p_ua = run_uncover("unknown", "add", str(case_dir), "--summary", "Paywalled print book", "--category", "paywall", "--impact", "high")
            self.assertEqual(p_ua.returncode, 0, p_ua.stderr)
            unk = json.loads(p_ua.stdout)
            self.assertEqual(unk["id"], "UNK-001")

            p_ul = run_uncover("unknown", "list", str(case_dir), "--open-only")
            self.assertEqual(json.loads(p_ul.stdout)["count"], 1)

            # Status + evidence list/inspect
            p_st = run_uncover("status", str(case_dir))
            st = json.loads(p_st.stdout)
            self.assertEqual(st["evidence_count"], 2)
            self.assertEqual(st["unknowns_open"], 1)

            p_insp = run_uncover("evidence", "inspect", str(case_dir), "--id", "EVID-002", "--offset", "0", "--limit", "200")
            self.assertEqual(p_insp.returncode, 0, p_insp.stderr)
            self.assertEqual(json.loads(p_insp.stdout)["evidence_id"], "EVID-002")

            # Scaffold audit and confirm valid JSON structure + NOVELTY_UNVERIFIED default
            p_scaf = run_uncover("scaffold-audit", str(case_dir))
            self.assertEqual(p_scaf.returncode, 0, p_scaf.stderr)
            scaf = json.loads(p_scaf.stdout)
            manifest = json.loads(Path(scaf["publication_manifest"]).read_text(encoding="utf-8"))
            self.assertEqual(manifest["declared_novelty_classification"], "NOVELTY_UNVERIFIED")
            self.assertEqual(len(manifest["adversarial_review"]["questions"]), 9)

            # Verify scaffolded manifest and ach_case run cleanly through all 3 engines
            report_draft = case_dir / "report_draft.md"
            p_hi = run_uncover("integrity", "full-audit", "--input", scaf["publication_manifest"], "--report", str(report_draft))
            self.assertEqual(p_hi.returncode, 0, p_hi.stderr)
            self.assertIn("verdict", json.loads(p_hi.stdout))

            p_ach = run_uncover("adjudicate", "ach", "--input", scaf["ach_case"])
            self.assertEqual(p_ach.returncode, 0, p_ach.stderr)
            ach_out = json.loads(p_ach.stdout)
            self.assertIn("icd_203_confidence", ach_out)

            p_pg = run_uncover("adjudicate", "publication-gate", "--manifest", scaf["publication_manifest"], "--report", str(report_draft))
            self.assertEqual(p_pg.returncode, 0, p_pg.stderr)
            self.assertIn("verdict", json.loads(p_pg.stdout))

            # Export portable bundle
            bundle_path = Path(td) / "bundle.json"
            p_exp = run_uncover("evidence", "export", str(case_dir), "--out", str(bundle_path))
            self.assertEqual(p_exp.returncode, 0, p_exp.stderr)
            self.assertTrue(bundle_path.is_file())
            self.assertEqual(json.loads(bundle_path.read_text(encoding="utf-8"))["records"]["EVID-001"] is not None, True)

            # Verify intact custody
            p_ver_ok = run_uncover("evidence", "verify", str(case_dir))
            self.assertEqual(p_ver_ok.returncode, 0, p_ver_ok.stderr)
            self.assertEqual(json.loads(p_ver_ok.stdout)["verdict"], "PASS_CUSTODY_INTACT")

            # Tamper with retained evidence file and confirm non-zero failure
            ev1_path = case_dir / json.loads((case_dir / "evidence_ledger.ndjson").read_text(encoding="utf-8").splitlines()[0])["output_path"]
            ev1_path.write_text('{"tampered": true}\n', encoding="utf-8")
            p_ver_bad = run_uncover("evidence", "verify", str(case_dir))
            self.assertNotEqual(p_ver_bad.returncode, 0)
            self.assertEqual(json.loads(p_ver_bad.stdout)["verdict"], "FAIL_CUSTODY_TAMPERED_OR_MISSING")

            # Resolve unknown
            p_ur = run_uncover("unknown", "resolve", str(case_dir), "--id", "UNK-001", "--resolution", "Checked in library")
            self.assertEqual(json.loads(p_ur.stdout)["status"], "resolved")

    def test_check_archive_local_http_statuses(self) -> None:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _ArchiveMockHandler)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            for path, exp_status, exp_neg in [
                ("/ok", "success", False),
                ("/paywall", "paywalled", True),
                ("/blocked", "blocked", True),
                ("/missing", "http_error", True),
            ]:
                p = run_uncover("check-archive", "--url", f"http://127.0.0.1:{port}{path}", "--method", "get")
                self.assertEqual(p.returncode, 0, p.stderr)
                out = json.loads(p.stdout)
                self.assertEqual(out["retrieval_status"], exp_status)
                self.assertEqual(out["failed_retrieval_is_not_negative_evidence"], exp_neg)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
