# AGENTS.md — Repository Guidance for `uncover-anything`

This repository ships the **`uncover-anything`** Agent Skill and zero-MCP stdlib Python CLI (`uncover`).

- **Canonical skill path:** `.agents/skills/uncover-anything/SKILL.md`
- **Unified CLI entrypoint:** `.agents/skills/uncover-anything/scripts/uncover.py`
- **Bundled engines:** `.agents/skills/uncover-anything/scripts/engines/` (14 Python 3.10+ stdlib engines + `cpp_cryptosolver.cpp`)
- **Progressive-disclosure references:** `.agents/skills/uncover-anything/references/`

## Working Rules

1. Keep **zero mandatory third-party dependencies** in `pyproject.toml`, `uncover.py`, and all bundled engines.
2. Never introduce hardcoded machine home or user-directory paths. `tests/test_skill_spec.py` enforces this.
3. Preserve every v3.0 epistemic guardrail: `NOVELTY_UNVERIFIED` default on unresolved gaps, `STOP_BELOW_UNICITY` halt, orthogonal ACH compatibility guard, single-archive collapsing, and Zero Vigilante Naming.
4. Before committing changes, run:
   ```bash
   python3 -m unittest discover -s tests -v
   python3 .agents/skills/uncover-anything/scripts/uncover.py doctor --json
   ```
