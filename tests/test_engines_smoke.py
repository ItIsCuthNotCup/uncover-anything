"""End-to-end smoke tests across all 6 domain lanes through uncover.py."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
UNCOVER = REPO_ROOT / ".agents" / "skills" / "uncover-anything" / "scripts" / "uncover.py"
EXAMPLES = REPO_ROOT / "examples"


def run_uncover(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(UNCOVER), *args], capture_output=True, text=True)


class TestDomainEnginesSmoke(unittest.TestCase):
    def test_lane_a_gate_and_decipher_suite(self) -> None:
        # Cipher unicity gate
        p = run_uncover("gate", "cipher", "--text", "AEN8K8M8NAM", "--cipher-model", "homophonic", "--alphabet-size", "26")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("verdict", json.loads(p.stdout))

        # Initialism Bayes Factor (Somerton Man)
        p = run_uncover("decipher", "initialism-bayes", "--text", "WRGOABABDMLIAOIWTBIMPANETPMLIABOAIAQCITTMTSAMSTGAB")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(len(p.stdout) > 20)

        # Algebraic crib elimination (Kryptos K4)
        p = run_uncover(
            "decipher", "algebraic-crib",
            "--ciphertext", "OBKRUOXOGHULBSOLIFBBWFLRVQQPRNGKSSOTWTQSJQSSEKZZWATJKLUDIAWINFBNYPVTTMZFPKWGDKZXTJCDIGKUHUAUEKCAR",
            "--cribs", "21:EASTNORTHEAST,63:BERLINCLOCK",
            "--max-period", "48",
        )
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIsInstance(json.loads(p.stdout), dict)

        # Calendar verification
        p = run_uncover(
            "decipher", "verify-calendar",
            "--long-count", "9.15.10.0.0",
            "--expected-cr", "3 Ajaw 3 Mol",
            "--gmt", "584283",
            "--cycles", "260,365,584",
        )
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIsInstance(json.loads(p.stdout), dict)

        # C++20 compile smoke test (skip cleanly if no compiler)
        if shutil.which("g++") or shutil.which("clang++"):
            with tempfile.TemporaryDirectory() as td:
                out_bin = Path(td) / "cpp_cryptosolver"
                p_cpp = run_uncover("decipher", "build-cpp", "--out", str(out_bin))
                self.assertEqual(p_cpp.returncode, 0, p_cpp.stderr)
                built = Path(json.loads(p_cpp.stdout)["binary"])
                self.assertTrue(built.is_file(), f"Expected compiled binary at {built}")

    def test_lane_a_script_and_ledger_and_fragment_join(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            corpus = d / "corpus.txt"
            corpus.write_text("\n".join([f"a b c d e {i % 3}" for i in range(40)]) + "\n", encoding="utf-8")
            p = run_uncover("gate", "script", "--input", str(corpus), "--gelb-type", "III", "--draws", "50", "--seed", "42")
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("verdict", json.loads(p.stdout))

            grouped = d / "grouped.json"
            grouped.write_text(json.dumps({
                "secA": [["a", "b", "c"], ["a", "b", "d"]],
                "secB": [["x", "y", "z"], ["x", "y", "w"]],
            }), encoding="utf-8")
            p_cm = run_uncover("gate", "cross-modal", "--input", str(grouped), "--draws", "20", "--seed", "42")
            self.assertEqual(p_cm.returncode, 0, p_cm.stderr)

            frags = d / "frags.json"
            frags.write_text(json.dumps([
                {"id": "F1", "text": "alpha beta gamma delta epsilon"},
                {"id": "F2", "text": "gamma delta epsilon zeta eta"},
            ]), encoding="utf-8")
            p_fj = run_uncover("decipher", "fragment-join", "--input", str(frags), "--ngram", "3", "--min-shared", "1")
            self.assertEqual(p_fj.returncode, 0, p_fj.stderr)

            khipu = d / "khipu.json"
            khipu.write_text(json.dumps({
                "cords": [
                    {"cord_id": "C1", "cord_ordinal": 1, "role": "pendant", "value": 10},
                    {"cord_id": "C2", "cord_ordinal": 2, "role": "pendant", "value": 20},
                    {"cord_id": "T1", "cord_ordinal": 3, "role": "top", "value": 30},
                ]
            }), encoding="utf-8")
            p_ld = run_uncover("decipher", "audit-ledger", "--input", str(khipu), "--system", "khipu_physical")
            self.assertEqual(p_ld.returncode, 0, p_ld.stderr)

    def test_lane_b_graph_linkage_and_bitemporal(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            csv_f = d / "people.csv"
            csv_f.write_text(
                "record_id,full_name,dob,city\n"
                "R1,John Smith,1950-01-01,Boston\n"
                "R2,Jon Smyth,1950-01-01,Boston\n"
                "R3,Mary Jones,1975-05-05,Austin\n",
                encoding="utf-8",
            )
            p_lnk = run_uncover("graph", "link", "--input", str(csv_f), "--id-col", "record_id", "--fields", "full_name:name,dob:id_or_date,city:text", "--threshold", "0.70")
            self.assertEqual(p_lnk.returncode, 0, p_lnk.stderr)

            db = d / "vault.sqlite"
            edges = d / "edges.json"
            edges.write_text(json.dumps([
                {
                    "subject": "Acct A", "predicate": "owned_by", "object": "Entity X",
                    "valid_from": "1997-01-01", "valid_to": "1999-12-31",
                    "ingested_at": "2026-01-01", "source_id": "S1",
                    "page_ref": "p.1", "verbatim_span": "Entity X owned Acct A",
                }
            ]), encoding="utf-8")
            self.assertEqual(run_uncover("graph", "ingest", "--db", str(db), "--input", str(edges), "--auto-supersede").returncode, 0)
            self.assertEqual(run_uncover("graph", "query-as-of", "--db", str(db), "--as-of", "1998-06-01", "--subject", "Acct A").returncode, 0)
            self.assertEqual(run_uncover("graph", "temporal-components", "--db", str(db), "--cutoff", "1998-06-01").returncode, 0)
            self.assertEqual(run_uncover("graph", "detect-contradictions", "--db", str(db)).returncode, 0)

    def test_lane_c_forensics_suite(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            inv = d / "inv.csv"
            rows = ["amount"] + [f"{10.0 * (1.12 ** i):.2f}" for i in range(80)]
            inv.write_text("\n".join(rows) + "\n", encoding="utf-8")
            p_b = run_uncover("forensics", "benford", "--input", str(inv), "--column", "amount")
            self.assertEqual(p_b.returncode, 0, p_b.stderr)
            self.assertIsInstance(json.loads(p_b.stdout), dict)

            p_dd = run_uncover("forensics", "video-dual-drop", "--drop-height-m", "1.15", "--time-a-s", "0.48", "--time-b-s", "0.49", "--fps", "29.97")
            self.assertEqual(p_dd.returncode, 0, p_dd.stderr)

            p_sc = run_uncover("forensics", "solar-chronolocate", "--lat", "37.7749", "--lon", "-122.4194", "--date", "2026-06-21", "--observed-shadow-azimuth", "90.0", "--tolerance-deg", "8")
            self.assertEqual(p_sc.returncode, 0, p_sc.stderr)

            net = d / "net.json"
            net.write_text(json.dumps({
                "edges": [
                    {"source": "A", "target": "B"},
                    {"source": "B", "target": "C"},
                    {"source": "C", "target": "Z"},
                ]
            }), encoding="utf-8")
            p_gc = run_uncover("forensics", "graph-centrality", "--input", str(net), "--from-node", "A", "--to-node", "Z")
            self.assertEqual(p_gc.returncode, 0, p_gc.stderr)

    def test_lane_d_science_archive_suite(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            lc = d / "lc.json"
            lc.write_text(json.dumps({
                "observations": [
                    {"mjd": i * 200.0, "mag": 20.0 + 1.5 * math.sin(2 * math.pi * i * 200.0 / 1000.0), "err": 0.1}
                    for i in range(8)
                ],
            }), encoding="utf-8")
            p_ps = run_uncover("science", "period-sweep", "--input", str(lc), "--p-min", "500", "--p-max", "1500", "--n-periods", "40")
            self.assertEqual(p_ps.returncode, 0, p_ps.stderr)

    def test_lane_e_math_and_lean_audit(self) -> None:
        p_ce = run_uncover("math", "hunt-counterexample", "--conjecture", "ramanujan_tau_mod691", "--n-max", "20")
        self.assertEqual(p_ce.returncode, 0, p_ce.stderr)

        p_clean = run_uncover("math", "audit-lean", "--input", str(EXAMPLES / "lean_audit" / "clean_theorem.lean"))
        self.assertEqual(p_clean.returncode, 0, p_clean.stderr)
        clean_out = json.loads(p_clean.stdout)
        self.assertNotIn("TAINT", str(clean_out.get("verdict", "")).upper())
        self.assertNotIn("FAIL", str(clean_out.get("verdict", "")).upper())

        p_taint = run_uncover("math", "audit-lean", "--input", str(EXAMPLES / "lean_audit" / "tainted_sorry_axiom.lean"))
        self.assertEqual(p_taint.returncode, 0, p_taint.stderr)
        taint_txt = p_taint.stdout.lower()
        self.assertIn("sorry", taint_txt)
        self.assertIn("axiom", taint_txt)
        self.assertIn("native_decide", taint_txt)

    def test_adjudicate_utility_subcommands(self) -> None:
        p_lt = run_uncover("adjudicate", "lang-tier", "--mechanism", "homophonic", "--one-symbol-one-value", "--external-anchor", "--holdout-passed")
        self.assertEqual(p_lt.returncode, 0, p_lt.stderr)
        self.assertIsInstance(json.loads(p_lt.stdout), dict)


if __name__ == "__main__":
    unittest.main()
