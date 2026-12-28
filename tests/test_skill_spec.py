"""Specification, portability, manifest, and link-integrity tests for uncover-anything."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = REPO_ROOT / ".agents" / "skills" / "uncover-anything"
SKILL_MD = SKILL_DIR / "SKILL.md"


class TestSkillSpec(unittest.TestCase):
    def test_skill_frontmatter_and_length(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertLess(len(lines), 500, f"SKILL.md must stay under 500 lines (got {len(lines)})")
        self.assertTrue(text.startswith("---\n"), "SKILL.md must begin with YAML frontmatter")
        end = text.index("\n---\n", 4)
        fm = text[4:end]
        m_name = re.search(r"^name:\s*(\S+)\s*$", fm, re.MULTILINE)
        self.assertIsNotNone(m_name)
        self.assertEqual(m_name.group(1), "uncover-anything")
        m_desc = re.search(r"^description:\s*(.+)$", fm, re.MULTILINE)
        self.assertIsNotNone(m_desc)
        self.assertLessEqual(len(m_desc.group(1).strip()), 1024)

    def test_relative_markdown_links_resolve(self) -> None:
        md_files = [SKILL_MD, REPO_ROOT / "README.md"] + sorted((SKILL_DIR / "references").glob("*.md"))
        link_re = re.compile(r"\]\((?!https?://|#|mailto:)([^)#]+)(?:#[^)]*)?\)")
        for md in md_files:
            content = md.read_text(encoding="utf-8")
            for target in link_re.findall(content):
                resolved = (md.parent / target).resolve()
                self.assertTrue(resolved.exists(), f"Broken link in {md}: {target} -> {resolved}")

    def test_no_hardcoded_host_paths(self) -> None:
        forbidden = ["/home/" + "antigravity", "/Users" + "/", "/opt/" + "antigravity"]
        checked_exts = {".py", ".md", ".json", ".toml", ".sh", ".yml", ".yaml", ".svg", ".cpp"}
        for path in REPO_ROOT.rglob("*"):
            if not path.is_file():
                continue
            if any(part in {".git", "__pycache__"} for part in path.parts):
                continue
            if path.resolve() == Path(__file__).resolve():
                continue
            if path.suffix not in checked_exts:
                continue
            content = path.read_text(encoding="utf-8", errors="ignore")
            for bad in forbidden:
                self.assertNotIn(bad, content, f"Hardcoded path '{bad}' found in {path.relative_to(REPO_ROOT)}")

    def test_plugin_and_eval_manifests_valid_json(self) -> None:
        json_paths = [
            REPO_ROOT / ".claude-plugin" / "plugin.json",
            REPO_ROOT / ".claude-plugin" / "marketplace.json",
            REPO_ROOT / ".codex-plugin" / "plugin.json",
            REPO_ROOT / ".cursor-plugin" / "plugin.json",
            SKILL_DIR / "evals" / "triggers.json",
        ]
        for jp in json_paths:
            self.assertTrue(jp.is_file(), f"Missing {jp}")
            data = json.loads(jp.read_text(encoding="utf-8"))
            self.assertIsInstance(data, dict)
        trig = json.loads((SKILL_DIR / "evals" / "triggers.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(trig.get("should_trigger", [])), 10)
        self.assertGreaterEqual(len(trig.get("should_not_trigger", [])), 4)


if __name__ == "__main__":
    unittest.main()
