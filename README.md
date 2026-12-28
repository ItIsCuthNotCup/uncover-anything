<div align="center">

<img src="./assets/hero_diagram.svg" alt="Uncover Anything — 5-stage evidence-first investigation architecture" width="100%" />

# Uncover Anything

**One Agent Skill and zero-MCP Python CLI to investigate anything — and refuse to fool yourself.**

Hash primary artifacts, gate undecodable ciphers, decipher ancient scripts, link messy records, audit forensics, falsify scientific archive anomalies, verify experimental math and Lean 4 proofs, check prior art live, run orthogonal ACH, and pass a hard publication gate.

[![License: MIT](https://img.shields.io/badge/license-MIT-34d399?style=flat-square)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-38bdf8?style=flat-square)](#install)
[![Zero MCP](https://img.shields.io/badge/MCP_tools-0-818cf8?style=flat-square)](#why-zero-mcp)
[![Dependencies](https://img.shields.io/badge/dependencies-stdlib_only-f59e0b?style=flat-square)](#why-zero-mcp)

</div>

---

## Why Zero MCP?

Inspired by [REA (Reverse Engineer Anything)](https://github.com/morluto/rea) and [leanrea](https://github.com/aicodeking/leanrea), **Uncover Anything** skips the bloated MCP server layer entirely. Your agent keeps full bash visibility and calls one fast, deterministic stdlib CLI directly.

|  | Heavy MCP Stack | **`uncover-anything` v3.0** |
| :--- | :--- | :--- |
| Server / runtime setup | Background MCP server + deps | **None** (`python3` 3.10+ stdlib only) |
| Tools injected at startup | Dozens–hundreds of schemas | **0** (uses shell) |
| Bundled engines | External binaries required | **14 Python engines + `cpp_cryptosolver.cpp`** |
| Evidence & unknowns tracking | Ephemeral chat memory | **Append-only SHA-256 `evidence_ledger.ndjson` + `unknowns.json`** |
| Publication discipline | Free-form LLM prose | **Machine-enforced `publication-gate` & `NOVELTY_UNVERIFIED` default** |

> **Core principle:** *Uncover is a research system, not a discovery marketing system.* Be exceptionally ambitious in investigation and exceptionally conservative in conclusions.

---

## Install

### Option 1: Agent Skills CLI (`skills.sh`)

```bash
npx skills add ItIsCuthNotCup/uncover-anything
```

### Option 2: Local script installer (Skill + `uncover` symlink)

```bash
git clone https://github.com/ItIsCuthNotCup/uncover-anything.git
cd uncover-anything
./install.sh
```

### Option 3: Python package (`uv` or `pip`)

```bash
uv tool install git+https://github.com/ItIsCuthNotCup/uncover-anything.git
# or
pip install git+https://github.com/ItIsCuthNotCup/uncover-anything.git
```

Verify your installation:

```bash
uncover doctor --json
```

---

## 30-Second Quick Start

```bash
# 1. Start a case workspace with persistent SHA-256 evidence + unknowns ledgers
uncover init ./my-case --title "Short Cipher Check" --question "Is Z13 uniquely solvable?"

# 2. Route any file, directory, URL, or raw cipher string to the right lane
uncover route examples/cipher_unicity/z13_sample.txt

# 3. Run Stage 2 feasibility gate (summary-first, full JSON retained as EVID-001)
uncover gate cipher --input examples/cipher_unicity/z13_sample.txt \
  --cipher-model homophonic --alphabet-size 26 --case ./my-case --summary

# 4. Run the hard v3.0 publication gate on the worked Ramanujan audit example
uncover adjudicate publication-gate \
  --manifest examples/ramanujan_audit/publication_manifest.json \
  --report examples/ramanujan_audit/report_excerpt.md

# 5. Audit a claimed Lean 4 proof (try both clean_theorem.lean and tainted_sorry_axiom.lean)
uncover math audit-lean --input examples/lean_audit/tainted_sorry_axiom.lean
```

---

## What It Covers (5 Stages · 6 Lanes)

1. **Stage 1 — Custody & Quarantine (`M15`):** `uncover ingest` hashes raw sources with SHA-256, logs W3C PROV-O lineage across 7 canonical source types, and collapses duplicate catalogues under one `physical_collection_id`.
2. **Stage 2 — Feasibility Gate (`M06`–`M09`, `M14`):** Mandatory hard stop for short ciphers and unknown scripts (`STOP_BELOW_UNICITY`, `STOP_NON_LINGUISTIC_SIGNAL`, Gelb Types `0–III`, Vinča `0.58%` non-linguistic control anchor).
3. **Stage 3 — Six Domain Analysis Lanes:**
   - **Lane A · Decipherment & Cryptanalysis:** SQLite lexicon grounding (`>=50%`), `[UNDECIPHERED]` hybrid parsing, textual & visual fragment joins, Inca Khipu / Proto-Elamite sum auditing, integer Maya/astronomical calendars, algebraic crib elimination, 2D grid / orientation-Markov anomalies, word-initialism Bayes factors, calibrated solver + `cpp_cryptosolver.cpp`.
   - **Lane B · Entity Linkage & Bi-Temporal Graphs:** Unsupervised Fellegi–Sunter EM linkage, Soundex/Metaphone blocking, FollowTheMoney clustering, SQLite bi-temporal graph (`valid_from`/`valid_to` + `ingested_at`), chronological `temporal-components`, span-grounded contradiction detection.
   - **Lane C · Forensics & Media Physics:** Open-set General Impostors stylometry, Benford's Law firewall (`N>=50`, span `>=1.5` dex), MAP clusters, Rossmo CGT, Brandes centrality, video gravity/dual-drop kinematics, NOAA solar-shadow chronolocation, manuscript material dating, EXIF/C2PA inspection.
   - **Lane D · Scientific Archive Mining:** Sentinel/`EARTH-CALIB`/chip-gap rejection, `>=30` matched control positions, bidirectional peer census + proper-motion filter, dense period sweep, Planck blackbody energy balance.
   - **Lane E · Experimental Math & Lean 4 Audits:** 80-digit identity checks, LLL integer-relation search with blind digit holdouts, exact counterexample hunting, zero-trust Lean 4 static audit (`sorry`, `admit`, custom `axiom`, `unsafe`, `implemented_by`, `native_decide`).
4. **Stage 4 — Live Archives, Prior Art & Historical Integrity:** `uncover check-archive`, `uncover search-prior-art` (`arxiv`, `crossref`, `openalex`, `ia`, `oeis`), `uncover scaffold-audit`, 11-field claim registry, 6-dim/7-class originality audit (`NOVELTY_UNVERIFIED` default), 9-question adversarial review.
5. **Stage 5 — Orthogonal ACH & Hard Publication Gate (`M16`):** Compatibility-guarded ICD 203 Heuer ACH (mandatory `null` + `hoax` hypotheses, single-archive collapsing), Benedek Láng Tiers 1–4, Pylos Ta 641 blind holdout, `Id: NULL` anti-sycophancy masking, and machine-enforced `publication-gate`.

---

## Worked Showcases & Empirical Scorecard

- **[Empirical Methods Scorecard (`M01`–`M16`)](docs/methods-scorecard.md)** — `66,905` audited records, `45` writing systems (`6,944,030` tokens), `19` unsolved ciphers, `0` fabricated translations, `0` false cracks.
- **[Ramanujan's Powerful-Numbers Formula](docs/showcases/ramanujan-powerful-numbers.md)** — Uncovers the distinct vs. multiplicity mismatch and 19-year `-3.6009377` typo while honestly keeping `NOVELTY_UNVERIFIED`.
- **[Ancient World & Unsolved Ciphers Benchmark](docs/showcases/ancient-world-benchmark.md)** — D'Agapeyeff Col 14 ($p = 6.425 \times 10^{-11}$), Dorabella 180° opposition, Somerton Man ($337{,}421\times$ Bayes Factor), Khipu sums, Voynich MI, Zodiac Z13 below-unicity.
- **[Isaac Newton's "Unidentified" Mint Sheet (`BL Lansdowne MS 801`)](docs/showcases/newton-haynes-manuscript.md)** — Mid-sentence join across split TNA volumes, shared 20× statutory slip (`40s.` vs `£40`), double chronological refutation.
- **[Martínez 1920 Regression Post-Mortem](docs/showcases/martinez-1920-regression.md)** — Why Uncover v3.0 separates technical correctness from worldwide priority.

---

## Complete CLI Command Map

| Command Group | Subcommands |
| :--- | :--- |
| **Workflow** | `doctor` · `init` · `route` · `status` · `unknown (add\|resolve\|list)` · `evidence (list\|inspect\|verify\|export)` · `scaffold-audit` · `check-archive` · `search-prior-art` |
| **Stage 1 / 2** | `ingest` · `gate (cipher\|script\|cross-modal)` |
| **Lane A (`decipher`)** | `ground` · `fragment-join` · `visual-join` · `audit-ledger` · `verify-calendar` · `algebraic-crib` · `geometry-anomalies` · `initialism-bayes` · `calibrated-solve` · `build-cpp` |
| **Lane B (`graph`)** | `link` · `ingest` · `query-as-of` · `temporal-components` · `detect-contradictions` |
| **Lane C (`forensics`)** | `stylometry-attribute` · `stylometry-rolling` · `benford` · `map-cluster` · `rossmo-cgt` · `graph-centrality` · `video-gravity` · `video-dual-drop` · `solar-chronolocate` · `material-dating` · `image-audit` |
| **Lane D (`science`)** | `fade-screen` · `control-positions` · `field-census` · `period-sweep` · `dust-energy-balance` |
| **Lane E (`math`)** | `verify-identity` · `lll-relation` · `hunt-counterexample` · `audit-lean` |
| **Stage 4 (`integrity`)** | `source-lineage` · `claim-registry` · `originality-audit` · `adversarial-review` · `full-audit` |
| **Stage 5 (`adjudicate`)** | `ach` · `publication-gate` · `lang-tier` · `blind-holdout` · `mask-critique` · `claim-triage` |

---

## Repository Structure

```text
uncover-anything/
├── .agents/skills/uncover-anything/
│   ├── SKILL.md                     # Progressive-disclosure Agent Skill instructions
│   ├── scripts/
│   │   ├── uncover.py               # Unified stdlib CLI, router & ledger engine
│   │   └── engines/                 # 14 Python engines + cpp_cryptosolver.cpp
│   ├── references/                  # 6 focused domain & integrity guides
│   └── evals/triggers.json          # Positive/negative skill activation prompts
├── .claude-plugin/                  # Claude Code plugin & marketplace manifests
├── .codex-plugin/                   # Codex plugin manifest
├── .cursor-plugin/                  # Cursor plugin manifest
├── assets/hero_diagram.svg          # Architecture overview
├── docs/                            # M01–M16 scorecard & 4 worked showcases
├── examples/                        # Runnable Ramanujan, cipher & Lean 4 demos
├── tests/                           # Stdlib unittest suite (spec, CLI, smoke, regression)
├── install.sh                       # Safe backup-aware installer
└── pyproject.toml                   # Zero-dependency PEP 621 package
```

---

## Responsible Use & License

See [DISCLAIMER.md](DISCLAIMER.md) for responsible-use guidance (lawful public sources only, no paywall/CAPTCHA bypass, Berkeley Protocol, Zero Vigilante Naming). Licensed under [MIT](LICENSE).
