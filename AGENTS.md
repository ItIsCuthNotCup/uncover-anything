# AGENTS.md — Repository Guidance for `uncover-anything`

This repository ships the **`uncover-anything`** Agent Skill and a **100% pure Blood (`v6.0.0`)** zero-MCP native CLI (`uncover`).

- **Canonical skill path:** `.agents/skills/uncover-anything/SKILL.md`
- **Blood package manifest:** `package.blood` (`entry: "uncover.main"`)
- **Pure Blood source modules:** `src/*.blood` (23 modules + `src/tests.blood`, 43 methods `M01`–`M43`, built using only Blood's built-in `std` — zero external packages, zero Python runtime)
- **Bundled offline wordlist:** `data/english_clean.txt.gz` (and `.agents/skills/uncover-anything/data/english_clean.txt.gz`)
- **Progressive-disclosure references:** `.agents/skills/uncover-anything/references/`

## Working Rules

1. Keep **zero external Blood packages** and **zero Python runtime dependencies** — use Blood's built-in `std` only (with system `curl` via `std.sys.Process` for audited TLS on live network commands).
2. Never introduce hardcoded machine home or user-directory paths. `src/tests.blood` enforces this.
3. Preserve every epistemic guardrail: `NOVELTY_UNVERIFIED` default on unresolved gaps, `STOP_BELOW_UNICITY` halt, orthogonal ACH compatibility guard, single-archive collapsing, and Zero Vigilante Naming.
4. Before committing changes, run:
   ```bash
   blood check
   blood test
   blood build -o /tmp/uncover_bin
   /tmp/uncover_bin doctor --json
   /tmp/uncover_bin selftest --json
   rm -f /tmp/uncover_bin
   ```
