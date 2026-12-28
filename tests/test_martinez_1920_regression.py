"""Permanent Martinez 1920 & Ramanujan v3.0 epistemic regression suite."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
UNCOVER = REPO_ROOT / ".agents" / "skills" / "uncover-anything" / "scripts" / "uncover.py"
RAM_DIR = REPO_ROOT / "examples" / "ramanujan_audit"


def run_uncover(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(UNCOVER), *args], capture_output=True, text=True)


class TestMartinez1920AndPublicationGate(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = json.loads((RAM_DIR / "publication_manifest.json").read_text(encoding="utf-8"))
        self.report = (RAM_DIR / "report_excerpt.md").read_text(encoding="utf-8")

    def _gate(self, manifest: dict, report: str) -> dict:
        with tempfile.TemporaryDirectory() as td:
            mp = Path(td) / "manifest.json"
            rp = Path(td) / "report.md"
            mp.write_text(json.dumps(manifest), encoding="utf-8")
            rp.write_text(report, encoding="utf-8")
            p = run_uncover("adjudicate", "publication-gate", "--manifest", str(mp), "--report", str(rp))
            self.assertEqual(p.returncode, 0, p.stderr)
            return json.loads(p.stdout)

    def test_ramanujan_example_passes_all_three_gates(self) -> None:
        p_hi = run_uncover(
            "integrity", "full-audit",
            "--input", str(RAM_DIR / "publication_manifest.json"),
            "--report", str(RAM_DIR / "report_excerpt.md"),
        )
        self.assertEqual(p_hi.returncode, 0, p_hi.stderr)
        hi_out = json.loads(p_hi.stdout)
        self.assertEqual(hi_out["verdict"], "PASS_HISTORICAL_INTEGRITY", hi_out)
        self.assertEqual(hi_out["blocking_violations"], [])

        p_ach = run_uncover("adjudicate", "ach", "--input", str(RAM_DIR / "ach_case.json"))
        self.assertEqual(p_ach.returncode, 0, p_ach.stderr)
        ach_out = json.loads(p_ach.stdout)
        self.assertNotIn("BLOCK", str(ach_out.get("verdict", "")))

        p_pg = run_uncover(
            "adjudicate", "publication-gate",
            "--manifest", str(RAM_DIR / "publication_manifest.json"),
            "--report", str(RAM_DIR / "report_excerpt.md"),
        )
        self.assertEqual(p_pg.returncode, 0, p_pg.stderr)
        pg_out = json.loads(p_pg.stdout)
        self.assertEqual(pg_out["verdict"], "PASS_PUBLICATION_GATE", pg_out)
        self.assertEqual(pg_out["blocking_violations"], [])

    def test_blocks_premature_world_first_and_definitively_proven(self) -> None:
        m = copy.deepcopy(self.manifest)
        bad_report = self.report + "\nThis world-first discovery is definitively proven and unsolved for 106 years.\n"
        out = self._gate(m, bad_report)
        self.assertEqual(out["verdict"], "BLOCK_PUBLICATION_GATE", out)
        self.assertTrue(out["blocking_violations"])

    def test_blocks_hidden_unresolved_adversarial_objection(self) -> None:
        m = copy.deepcopy(self.manifest)
        m["adversarial_review"]["questions"]["already_documented_risk"]["visible_in_report_phrase"] = "ZZZ_NOT_PRESENT_IN_REPORT"
        out = self._gate(m, self.report)
        self.assertEqual(out["verdict"], "BLOCK_PUBLICATION_GATE", out)

    def test_blocks_overriding_novelty_unverified_with_gaps(self) -> None:
        m = copy.deepcopy(self.manifest)
        m["declared_novelty_classification"] = "VERIFIED_FIRST_PUBLICATION"
        m["novelty_classification"] = "VERIFIED_FIRST_PUBLICATION"
        out = self._gate(m, self.report)
        self.assertEqual(out["verdict"], "BLOCK_PUBLICATION_GATE", out)

    def test_blocks_treating_failed_retrieval_as_negative_evidence(self) -> None:
        m = copy.deepcopy(self.manifest)
        m["prior_art_audit"]["retrieval_attempts"] = [
            {
                "target": "Lost Notebook Part V Ch. 18 (2018)",
                "retrieval_status": "paywalled",
                "treated_as_negative_result": True,
            }
        ]
        out = self._gate(m, self.report)
        self.assertEqual(out["verdict"], "BLOCK_PUBLICATION_GATE", out)
        codes = [v.get("code") for v in out.get("blocking_violations", [])]
        self.assertIn("FAILED_RETRIEVAL_TREATED_AS_NEGATIVE_RESULT", codes)

    def test_blocks_compatible_hypothesis_ach_conflation(self) -> None:
        bad_ach = {
            "case_title": "Martinez 1920 bad ACH",
            "proposition_scope": "mixed",
            "hypotheses": [
                {"id": "H1", "label": "Decipherment is technically correct", "role": "primary"},
                {"id": "H2", "label": "Previously solved by another researcher in PR #3164", "role": "alternative"},
                {"id": "H3", "label": "Null chance", "role": "null"},
                {"id": "H4", "label": "Hoax", "role": "deception"},
            ],
            "evidence": [
                {"id": "E1", "description": "Match", "root_source_id": "R1", "credibility": 0.9, "ratings": {"H1": "CC", "H2": "C", "H3": "I", "H4": "I"}}
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            ap = Path(td) / "bad_ach.json"
            ap.write_text(json.dumps(bad_ach), encoding="utf-8")
            p = run_uncover("adjudicate", "ach", "--input", str(ap))
            out = json.loads(p.stdout)
            joined = json.dumps(out).lower()
            self.assertTrue("block" in joined or "compat" in joined or "error" in joined or p.returncode != 0, out)


if __name__ == "__main__":
    unittest.main()
