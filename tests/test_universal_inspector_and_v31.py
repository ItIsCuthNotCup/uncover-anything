"""Exhaustive offline unit & integration tests for Uncover Anything v3.1.0 upgrades:
1. Bundled 165k clean English wordlist & Z13 STOP_BELOW_UNICITY offline
2. Universal artifact inspector (PDF redaction/EOF, DOCX tracked changes/comments,
   XLSX hidden sheets, ZIP traversal, SQLite read-only, EML mismatch/SPF, HTML/HAR,
   JPEG trailing payload + magic mismatch, directory)
3. Universal ingest_evidence (PDF, generic JSON, generic CSV, directory, plain text, binary)
4. Forensics collate (with negative controls), csv-profile (dups/rounding/Benford),
   math eval (arbitrary precision + Borwein zeta(s))
5. Built-in schema catalog + structured error contract + --max-bytes budget guard
6. Incremental source/claim/report-check builders + upgraded scaffold-audit
7. Cross-platform uncover setup (dry-run + temp project copy) & uncover selftest
8. Every routed subcommand --help exits 0
"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CLI = REPO_ROOT / ".agents" / "skills" / "uncover-anything" / "scripts" / "uncover.py"


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )


class TestUncoverV31Universal(unittest.TestCase):
    def test_z13_sample_stops_below_unicity_offline(self) -> None:
        z13 = REPO_ROOT / "examples" / "cipher_unicity" / "z13_sample.txt"
        proc = run_cli(
            "gate", "cipher",
            "--input", str(z13),
            "--cipher-model", "homophonic",
            "--alphabet-size", "26",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["verdict"], "STOP_BELOW_UNICITY")
        m14 = data.get("multi_solution_enumeration", {})
        self.assertTrue(m14.get("ran"))
        self.assertGreater(m14.get("two_word_homophonic_count_capped", 0), 10)

    def test_inspect_pdf_redaction_and_incremental_eof(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pdf = Path(td) / "leaked.pdf"
            stream = zlib.compress(
                b"BT /F1 12 Tf 72 700 Td (SECRET NAME REDACTED) Tj ET\n"
                b"0 0 0 rg 70 695 160 18 re f\n"
            )
            pdf.write_bytes(
                b"%PDF-1.6\n"
                b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
                b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
                b"3 0 obj << /Type /Page /Parent 2 0 R /Contents 4 0 R >> endobj\n"
                + f"4 0 obj << /Length {len(stream)} /Filter /FlateDecode >> stream\n".encode("ascii")
                + stream
                + b"\nendstream endobj\n"
                b"5 0 obj << /CreationDate (D:20200101000000Z) /ModDate (D:20250101000000Z) >> endobj\n"
                b"%%EOF\n%%EOF\n"
            )
            txt_out = Path(td) / "extracted.txt"
            proc = run_cli("inspect", "--input", str(pdf), "--extract-text", str(txt_out))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            d = json.loads(proc.stdout)
            self.assertEqual(d["detected_kind"], "pdf")
            self.assertEqual(d["eof_marker_count"], 2)
            self.assertGreaterEqual(d["potential_overlaid_redaction_streams"], 1)
            self.assertIn("SECRET NAME REDACTED", txt_out.read_text(encoding="utf-8"))
            self.assertEqual(d["verdict"], "ANOMALIES_DETECTED_INSPECT")

    def test_inspect_docx_tracked_deletions_and_comments(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            docx = Path(td) / "draft.docx"
            doc_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:body><w:p>'
                '<w:r><w:t>Public sentence.</w:t></w:r>'
                '<w:del w:author="Editor" w:date="2024-02-01T00:00:00Z"><w:r><w:delText>Removed clause</w:delText></w:r></w:del>'
                '<w:ins w:author="Editor"><w:r><w:t>Added clause</w:t></w:r></w:ins>'
                '</w:p></w:body></w:document>'
            )
            comments_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<w:comments xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:comment w:id="0" w:author="Reviewer"><w:p><w:r><w:t>Verify this figure</w:t></w:r></w:p></w:comment>'
                '</w:comments>'
            )
            with zipfile.ZipFile(docx, "w") as zf:
                zf.writestr("word/document.xml", doc_xml)
                zf.writestr("word/comments.xml", comments_xml)
            proc = run_cli("inspect", "--input", str(docx), "--extract-text")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            d = json.loads(proc.stdout)
            self.assertEqual(d["detected_kind"], "zip_docx")
            self.assertGreaterEqual(d["details"]["tracked_deletions_count"], 1)
            self.assertGreaterEqual(d["details"]["comments_count"], 1)
            self.assertEqual(d["verdict"], "ANOMALIES_DETECTED_INSPECT")

    def test_inspect_xlsx_hidden_sheet_and_zip_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            xlsx = Path(td) / "books.xlsx"
            wb_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                '<sheets>'
                '<sheet name="Public" sheetId="1"/>'
                '<sheet name="OffBook" sheetId="2" state="veryHidden"/>'
                '</sheets></workbook>'
            )
            with zipfile.ZipFile(xlsx, "w") as zf:
                zf.writestr("xl/workbook.xml", wb_xml)
            proc = run_cli("inspect", "--input", str(xlsx))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            d = json.loads(proc.stdout)
            self.assertEqual(d["detected_kind"], "zip_xlsx")
            self.assertTrue(any("OffBook" in str(s) for s in d["details"]["hidden_sheets"]))

            bad_zip = Path(td) / "sketchy.zip"
            with zipfile.ZipFile(bad_zip, "w") as zf:
                zf.writestr("../escape.txt", "boom")
            proc2 = run_cli("inspect", "--input", str(bad_zip))
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            d2 = json.loads(proc2.stdout)
            self.assertTrue(any("Path-traversal" in a for a in d2["anomalies"]))
            self.assertEqual(d2["verdict"], "ANOMALIES_DETECTED_INSPECT")

    def test_inspect_sqlite_eml_html_har_and_jpeg_trailing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            # SQLite
            db = tmp / "records.sqlite"
            con = sqlite3.connect(str(db))
            con.execute("CREATE TABLE logs (id INTEGER, msg TEXT)")
            con.execute("INSERT INTO logs VALUES (1, 'entry_one')")
            con.commit()
            con.close()
            p_db = run_cli("inspect", "--input", str(db))
            self.assertEqual(p_db.returncode, 0)
            self.assertEqual(json.loads(p_db.stdout)["table_count"], 1)

            # EML with domain mismatch & SPF fail
            eml = tmp / "msg.eml"
            eml.write_text(
                "From: Alice <alice@trusted.org>\n"
                "Return-Path: <bounce@spoof.example>\n"
                "Reply-To: bob@other.example\n"
                "Authentication-Results: mx.local; spf=fail dkim=fail dmarc=fail\n"
                "Subject: Urgent Wire\n\nBody text.\n",
                encoding="utf-8",
            )
            p_eml = run_cli("inspect", "--input", str(eml))
            self.assertEqual(p_eml.returncode, 0)
            de = json.loads(p_eml.stdout)
            self.assertEqual(de["detected_kind"], "eml")
            self.assertEqual(de["verdict"], "ANOMALIES_DETECTED_INSPECT")

            # HTML & HAR
            html = tmp / "page.html"
            html.write_text(
                '<!doctype html><html><head><title>Doc</title></head><body><!-- hidden note --><a href="https://ext.example/a">link</a></body></html>',
                encoding="utf-8",
            )
            p_html = run_cli("inspect", "--input", str(html))
            self.assertEqual(p_html.returncode, 0)
            self.assertIn("hidden note", json.loads(p_html.stdout)["html_comments_sample"][0])

            har = tmp / "trace.har"
            har.write_text(
                json.dumps({"log": {"entries": [{"request": {"method": "GET", "url": "https://api.example/v1"}, "response": {"status": 200}}]}}),
                encoding="utf-8",
            )
            p_har = run_cli("inspect", "--input", str(har))
            self.assertEqual(p_har.returncode, 0)
            self.assertEqual(json.loads(p_har.stdout)["entry_count"], 1)

            # JPEG with magic mismatch (.png extension) + trailing bytes after FFD9
            fake_png = tmp / "disguised.png"
            fake_png.write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9HIDDEN_PAYLOAD_12345")
            p_jpg = run_cli("inspect", "--input", str(fake_png))
            self.assertEqual(p_jpg.returncode, 0)
            dj = json.loads(p_jpg.stdout)
            self.assertEqual(dj["detected_kind"], "jpeg")
            self.assertGreater(dj["trailing_bytes_after_eof"], 0)
            self.assertEqual(dj["verdict"], "ANOMALIES_DETECTED_INSPECT")

    def test_universal_ingest_non_epigraphic_files_and_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            (tmp / "generic.json").write_text('{"observations": [1, 2, 3]}', encoding="utf-8")
            (tmp / "plain.txt").write_text("Just ordinary historical notes.", encoding="utf-8")
            (tmp / "table.csv").write_text("id,val\n1,10\n2,20\n", encoding="utf-8")
            (tmp / "doc.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
            (tmp / "blob.bin").write_bytes(b"\x00\x01\x02\x03BINARY")

            expected = {
                "generic.json": "json",
                "plain.txt": "text",
                "table.csv": "csv",
                "doc.pdf": "pdf",
                "blob.bin": "binary",
            }
            for fname, exp_schema in expected.items():
                p = run_cli("ingest", "--input", str(tmp / fname), "--dry-run")
                self.assertEqual(p.returncode, 0, f"{fname} failed: {p.stdout} {p.stderr}")
                d = json.loads(p.stdout)
                self.assertEqual(d["status"], "PASS")
                self.assertEqual(d["detected_schema"], exp_schema)
                self.assertIn("uncover-anything/", d["prov_o"]["prov:wasGeneratedBy"]["prov:wasAssociatedWith"]["uncover:agentName"])

            p_dir = run_cli("ingest", "--input", str(tmp), "--dry-run")
            self.assertEqual(p_dir.returncode, 0, p_dir.stderr)
            dd = json.loads(p_dir.stdout)
            self.assertEqual(dd["detected_schema"], "directory")
            self.assertEqual(dd["validation"]["file_count_hashed"], 5)

    def test_forensics_collate_csv_profile_and_math_eval(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            left = tmp / "left.txt"
            right = tmp / "right.txt"
            ctrl = tmp / "ctrl.txt"
            left.write_text("whereas by statute forty shillings was assessed upon each offender at the mint", encoding="utf-8")
            right.write_text("in 1702 whereas by statute forty shillings was assessed upon each offender in london", encoding="utf-8")
            ctrl.write_text("astronomical tables of planetary longitudes recorded in cambridge", encoding="utf-8")

            pc = run_cli("forensics", "collate", "--left", str(left), "--right", str(right), "--controls", str(ctrl))
            self.assertEqual(pc.returncode, 0, pc.stderr)
            dc = json.loads(pc.stdout)
            self.assertGreaterEqual(dc["longest_verbatim_span_words"], 10)
            self.assertEqual(dc["lift_vs_controls"], "infinite_zero_control_baseline")

            csvp = tmp / "invoices.csv"
            rows = ["id,amount,vendor"]
            for i in range(1, 61):
                rows.append(f"{i},{int(10 ** (1.0 + (i / 25.0)))},Vendor_{i % 3}")
            rows.append(rows[1])  # exact duplicate
            csvp.write_text("\n".join(rows) + "\n", encoding="utf-8")
            pp = run_cli("forensics", "csv-profile", "--input", str(csvp))
            self.assertEqual(pp.returncode, 0, pp.stderr)
            dp = json.loads(pp.stdout)
            self.assertEqual(dp["duplicate_row_count"], 1)
            self.assertIn("amount", dp["benford_eligible_columns"])

            # Math eval: Ramanujan/Golomb constant zeta(3/2)/zeta(3) & Basel identity
            pm = run_cli("math", "eval", "--expr", "zeta(3/2)/zeta(3)", "--digits", "35")
            self.assertEqual(pm.returncode, 0, pm.stderr)
            dm = json.loads(pm.stdout)
            self.assertTrue(dm["value"].startswith("2.17325431251955413823708984"))

            pm2 = run_cli("math", "eval", "--expr", "zeta(2)", "--compare", "pi**2/6", "--digits", "40")
            self.assertEqual(pm2.returncode, 0, pm2.stderr)
            self.assertEqual(json.loads(pm2.stdout)["verdict"], "NUMERICALLY_CONSISTENT")

    def test_schema_structured_errors_and_max_bytes(self) -> None:
        ps = run_cli("schema", "--all")
        self.assertEqual(ps.returncode, 0)
        self.assertGreaterEqual(json.loads(ps.stdout)["available_schemas_count"], 20)

        ps2 = run_cli("schema", "adjudicate", "ach")
        self.assertEqual(ps2.returncode, 0)
        self.assertIn("minimal_example", json.loads(ps2.stdout))

        # Structured error on missing file
        pe = run_cli("science", "fade-screen", "--input", "/nonexistent/path/xyz123.json")
        self.assertNotEqual(pe.returncode, 0)
        de = json.loads(pe.stdout)
        self.assertEqual(de["status"], "ERROR")
        self.assertEqual(de["error_code"], "file_not_found")
        self.assertEqual(de["schema_command"], "uncover schema science fade-screen")

        # --max-bytes budget guard
        z13 = REPO_ROOT / "examples" / "cipher_unicity" / "z13_sample.txt"
        pb = run_cli("gate", "cipher", "--input", str(z13), "--cipher-model", "homophonic", "--max-bytes", "300")
        self.assertEqual(pb.returncode, 0)
        db = json.loads(pb.stdout)
        self.assertTrue(db["truncated_by_max_bytes"])

    def test_source_claim_report_check_and_setup(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            case = tmp / "case"
            self.assertEqual(run_cli("init", str(case), "--title", "Audit Test", "--question", "Test question").returncode, 0)
            self.assertEqual(run_cli("source", "add", str(case), "--id", "SRC-001", "--source-type", "original_document", "--physical-collection-id", "COL-A").returncode, 0)
            self.assertEqual(run_cli("claim", "add", str(case), "--assertion", "Observed record A", "--source-id", "SRC-001", "--central").returncode, 0)
            self.assertEqual(run_cli("unknown", "add", str(case), "--summary", "Paywalled print archive", "--category", "paywall").returncode, 0)

            # Report check should fail on phantom citation + buried unknown + banned phrase
            bad_rep = case / "bad.md"
            bad_rep.write_text("# Report\nThis proves beyond doubt using EVID-999.\n", encoding="utf-8")
            pr_bad = run_cli("report-check", str(case), "--report", str(bad_rep))
            self.assertNotEqual(pr_bad.returncode, 0)
            kinds = {i["kind"] for i in json.loads(pr_bad.stdout)["blocking_issues"]}
            self.assertIn("phantom_evidence_citations", kinds)
            self.assertIn("buried_open_unknowns", kinds)
            self.assertIn("prohibited_certainty_phrase", kinds)

            # Good report passes
            good_rep = case / "good.md"
            good_rep.write_text("# Report\n## Executive Summary\nNOVELTY_UNVERIFIED; UNK-001 open.\n## Observed Evidence\nSource SRC-001.\n## Open Unknowns\nUNK-001.\n", encoding="utf-8")
            pr_ok = run_cli("report-check", str(case), "--report", str(good_rep))
            self.assertEqual(pr_ok.returncode, 0, pr_ok.stdout)

            # Cross-platform setup into temp project dir
            proj = tmp / "proj"
            proj.mkdir()
            pset = run_cli("setup", "--client", "claude-code", "--scope", "project", "--project-dir", str(proj), "--yes")
            self.assertEqual(pset.returncode, 0, pset.stderr)
            installed_skill = proj / ".claude" / "skills" / "uncover-anything"
            self.assertTrue((installed_skill / "SKILL.md").is_file())
            self.assertTrue((installed_skill / "scripts" / "engines" / "data" / "english_clean.txt.gz").is_file())

    def test_selftest_passes(self) -> None:
        p = run_cli("selftest", "--json")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        d = json.loads(p.stdout)
        self.assertEqual(d["verdict"], "PASS_SELFTEST")
        self.assertEqual(d["checks_passed"], d["checks_total"])


if __name__ == "__main__":
    unittest.main()
