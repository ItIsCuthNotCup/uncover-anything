<div align="center">

<img src="./assets/hero_diagram.svg" alt="Uncover Anything — 5-stage evidence-first investigation architecture" width="100%" />

# Uncover Anything

**One Agent Skill and single-binary, zero-MCP [Blood](https://blood-lang.org/) CLI to investigate anything — and refuse to fool yourself.**

Inspect real-world PDFs, Office docs, emails, SQLite databases, archives, and media; hash primary artifacts; gate undecodable ciphers offline; decipher ancient scripts; collate drafts and profile tabular ledgers; link messy records; audit forensics; falsify scientific archive anomalies; evaluate math (`zeta(s)`, `gamma(s)`) and audit Lean 4 proofs; check prior art live (including Wayback, Wikidata & full GitHub trees); run orthogonal ACH; and pass a hard publication gate.

[![License: MIT](https://img.shields.io/badge/license-MIT-34d399?style=flat-square)](LICENSE)
[![Language: Blood](https://img.shields.io/badge/language-Blood_0.0.25-ef4444?style=flat-square)](https://blood-lang.org/)
[![Zero MCP](https://img.shields.io/badge/MCP_tools-0-818cf8?style=flat-square)](#why-pure-blood--zero-mcp)
[![Dependencies](https://img.shields.io/badge/dependencies-Blood_std_only-f59e0b?style=flat-square)](#why-pure-blood--zero-mcp)
[![OS](https://img.shields.io/badge/OS-Linux%20%7C%20macOS%20%7C%20Windows-10b981?style=flat-square)](#install)

</div>

---

## Why Pure Blood & Zero MCP?

Inspired by [REA (Reverse Engineer Anything)](https://github.com/morluto/rea) and [leanrea](https://github.com/aicodeking/leanrea), **Uncover Anything v6.0** is written **100% in [Blood](https://blood-lang.org/)** — compiling directly via LLVM into a single ~2.5 MB native binary with zero Python runtime, zero external packages, and zero MCP servers.

|  | Heavy MCP Stack | **`uncover-anything` v6.0 (Pure Blood)** |
| :--- | :--- | :--- |
| Server / runtime setup | Background MCP server + Python/Node deps | **Single native binary** (`blood build`, Blood `std` only — Linux/macOS/Windows) |
| Tools injected at startup | Dozens–hundreds of schemas | **0** (uses shell + built-in `uncover schema`) |
| Bundled engines & data | External binaries / OS dicts | **23 Blood modules (`M01`–`M43`) + native LLVM hybrid/MITM/stateful/machine cryptanalysis & Enigma/Z340/redaction/shredded-strip engines + 165k gzipped offline wordlist** |
| Deterministic effect testing | Flaky tempdirs & system clocks | **Typed algebraic effects** (`std.sys.MemFs` + `std.sys.Clock.Fixed` + `std.Tape`) |
| Real-world file support | Narrow specialist formats | **PDF (FlateDecode/redactions), DOCX/XLSX/PPTX/EPUB, ZIP, SQLite, EML, HTML/HAR, CSV, JSON, shredded strips, media** |
| Evidence & unknowns tracking | Ephemeral chat memory | **Append-only SHA-256 `evidence_ledger.ndjson` + `sources/claims/unknowns`** |
| Publication discipline | Free-form LLM prose | **Machine-enforced `report-check`, `publication-gate`, 13-family `m10-control` & `NOVELTY_UNVERIFIED` default** |

> **Core principle:** *Uncover is a research system, not a discovery marketing system.* Be exceptionally ambitious in investigation and exceptionally conservative in conclusions.

---

## What's New in v6.0 (6 New Pure-Blood Cryptanalysis Engines: `M38`–`M43` · 43 Methods Total)

Distilled directly from **Kryptos K4 Waves 7–13** (`>10³²` effective keys incl. exact semi-arbitrary `26!` Quagmire IV, `918B` Wheatstone Disc pairs, `61M` MITM non-commutative double-poly layers, `2.68M`-letter Howard Carter Vols. 1–3 + Griffith Diaries corpus, and **13/13 automated M10 positive controls**):

- **Null-Insertion Masking & Interrupted-Key Eliminator (`M38`, `decipher null-shift`):** Sweeps arbitrary inter-crib null shifts (`d2 = 0..29`, `AZ`/`KA` + exact `26!` Q1/Q2 DSU) and all 26 ciphertext trigger letters × 3 reset styles × segment-progressive shifts `S = 0..25`.
- **Progressive-Key & Authentic Phillips 8-Square (`M39`, `decipher progressive-scan`):** Tests `K[(i+off)%P] + S*floor((i+off)/B)` (`AZ`/`KA` + exact `26!` DSU) plus authentic 8-square progressive Phillips encrypt/decrypt and a `26/26` distinct-letter exclusion gate.
- **Meet-in-the-Middle 2-System Peeler & Exact Semi-Arbitrary `26!` Quagmire IV (`M40`, `decipher mitm-hybrid`):** Peels Layer-2 dictionary/domain keywords against non-commutative opposite-alphabet arbitrary `P = 2..14`, exact Hill/Affine-Hill `2×2`, indicator-invariant CTAK, and proves exact semi-arbitrary `26!` Quagmire IV (`fixed keyed Ac × ALL 4×10²⁶ arbitrary Ap`).
- **Stateful Streams, CBC/CFB, Integrated Wheels, 2-Adic LCGs & Double Autokey (`M41`, `decipher stream-scan`):** Eliminates/detects CBC/CFB chained periodic (`AZ`/`KA` + exact `26!` DSU), 1st-order integrated periodic wheel-stepping (`k_i = k_{i-1} + S[i%P]`), mod-`16/26/32` LCGs, and 2-layer autokey (`CTAK/PTAK → CTAK`).
- **Digraphic & Fractionated Suite (`M42`, `decipher fractionate-scan`):** Exact Slidefair pair invariant, Seriated Playfair fixed-point gate, authentic 26-letter Portax, Conjugated Matrix Bifid (`S1 ≠ S2`), and 26-letter `2×13` rectangular Bifid.
- **Mechanical & Dynamic-Alphabet Machine Suite (`M43`, `decipher machine-scan`):** Wheatstone Cipher Disc (`27/26` adjacent-step invariant), authentic WWII Hagelin M-209 (`6`-wheel `26/25/23/21/19/17` + `27`-bar lug cage), US Army M-94 cylinder fixed-point gate, non-reflecting 2-rotor stepping machine (fixed points allowed!), and Byrne's 1918 Chaocipher.
- **13-Family Automated M10 Positive-Control Harness (`M34`, `decipher m10-control`):** Expanded from 7 to **13/13 blind positive controls PASS** in `<2 s`.

### Highlights from v5.0 (`M23`–`M37`)

- **Cracks Real CIA Kryptos K1, K2 & K3 100% natively in Blood:** `decipher poly-solve --alphabet KRYPTOS --dict` recovers K1 (`PALIMPSEST`), blind `poly-solve` recovers K2 (`ABSCISSA`), and blind `transpose-scan --families matrix` cracks K3 (`SLOWLYDESPARATLYSLOWLY...`).
- **Reproduces Kryptos K4's 2-Adic Tower & Exact `26!` Proofs in `<50 ms`:** `decipher modular-tower` reproduces `(C_i + 7i) mod 2^k` (`[11, 9, 8, 6, 4]`, sum `34`) + frozen-crib blind holdout (`r4 = 0.945`, `r8 = 0.786`, joint `p = 0.0040`); `decipher quagmire-elim` proves arbitrary-`26!` Quagmire I/II exclusions via DSU; `decipher autokey-scan` sweeps all 26 indicator alignments `d=0..25`.
- **Cracks Authentic 3-Rotor Enigma I in `<30 ms`:** `decipher enigma-scan` implements historical Rotors I–V, UKW-B/C, exact `Q/E/V/J/Z` double-stepping, plugboard, and sweeps 17,576 positions/triple natively.
- **Exposes Z340 Diagonals, VENONA Depth Reuse, Redaction Boxes & Shredded Strips:** `transpose-scan --score homophonic`, `depth-attack`, `homophonic-solve`, `book-scan`, `forensics redaction-fit` (`M36`), and `forensics strip-reassemble` (`M37`).

---

## Install

### 1. Install the Blood toolchain (Clang 16+ required)

```bash
# macOS / Linux
curl -fsSL https://blood-lang.org/install.sh | sh
```

```powershell
# Windows PowerShell
Invoke-WebRequest -Uri https://blood-lang.org/install.ps1 -OutFile "$env:TEMP\install-blood.ps1"
& "$env:TEMP\install-blood.ps1"
```

### 2. Build & install `uncover` + the Agent Skill

```bash
git clone https://github.com/ItIsCuthNotCup/uncover-anything.git
cd uncover-anything

# macOS / Linux: builds ~/.local/bin/uncover + copies bundled wordlist & Agent Skill
./install.sh

# Register the Agent Skill across Claude Code, Codex, Cursor, Antigravity, Gemini CLI, OpenCode, or Windsurf:
uncover setup --client claude-code
# or register across every supported client at once:
uncover setup --client all
```

```powershell
# Windows PowerShell (no symlinks required)
.\install.ps1 -Client claude-code
```

Or add the Agent Skill directly via `skills.sh`:

```bash
npx skills add ItIsCuthNotCup/uncover-anything
```

Verify your native binary in <1 second (100% offline):

```bash
uncover doctor --json
uncover selftest --json
uncover decipher m10-control --family all --length 180 --seed 42
```

---

## 30-Second Quick Start

```bash
# 1. Start a case workspace with persistent SHA-256 evidence, sources, claims & unknowns
uncover init ./my-case --title "Short Cipher Check" --question "Is Z13 uniquely solvable?"

# 2. Route any file, directory, URL, or raw cipher string to the right lane
uncover route --target examples/cipher_unicity/z13_sample.txt

# 3. Run Stage 2 feasibility gate offline (decompresses bundled 165k gzipped wordlist via std.compress.gzip -> STOP_BELOW_UNICITY)
uncover gate cipher --input examples/cipher_unicity/z13_sample.txt \
  --cipher-model homophonic --alphabet-size 26 --case ./my-case --summary

# 4. Classify any cipher & run exact arbitrary-26!, 2-adic tower, MITM & machine checks (Kryptos K4 example)
uncover decipher classify --text "OBKRUOXOGHULBSOLIFBBWFLRVQQPRNGKSSOTWTQSJQSSEKZZWATJKLUDIAWINFBNYPVTTMZFPKWGDKZXTJCDIGKUHUAUEKCAR"
uncover decipher modular-tower \
  --text "OBKRUOXOGHULBSOLIFBBWFLRVQQPRNGKSSOTWTQSJQSSEKZZWATJKLUDIAWINFBNYPVTTMZFPKWGDKZXTJCDIGKUHUAUEKCAR" \
  --cribs "21:EASTNORTHEAST,63:BERLINCLOCK" --draws 1000 --seed 42
uncover decipher mitm-hybrid \
  --text "OBKRUOXOGHULBSOLIFBBWFLRVQQPRNGKSSOTWTQSJQSSEKZZWATJKLUDIAWINFBNYPVTTMZFPKWGDKZXTJCDIGKUHUAUEKCAR" \
  --cribs "21:EASTNORTHEAST,63:BERLINCLOCK" --mode all

# 5. Audit a redacted PDF box width against 165,359 words offline (Zero Vigilante Naming firewall)
uncover forensics redaction-fit --chars 8 --font-size 12 --tolerance-px 3

# 6. Forensically inspect ANY real-world artifact (PDF redactions/edits, DOCX tracked changes, XLSX hidden sheets, SQLite, EML, ZIP)
uncover inspect --input ./evidence.pdf --extract-text --case ./my-case --summary

# 7. Evaluate math (including Borwein Riemann zeta(s)) or audit a Lean 4 proof
uncover math eval --expr "zeta(3/2)/zeta(3)"
uncover math audit-lean --input examples/lean_audit/tainted_sorry_axiom.lean

# 8. Run the hard publication gate on the worked Ramanujan audit example
uncover adjudicate publication-gate \
  --manifest examples/ramanujan_audit/publication_manifest.json \
  --report examples/ramanujan_audit/report_excerpt.md
```

Need the exact JSON shape for any analytical command? Run `uncover schema <command>` (for example, `uncover schema decipher mitm-hybrid` or `uncover schema --all`).

---

## What It Covers (5 Stages · Universal Inspector · 6 Lanes · 43 Methods)

1. **Stage 1 — Custody, Quarantine & Universal Artifact Inspection (`M15`):**
   - `uncover ingest` hashes any file or directory with `std.crypto.sha256`, logs W3C PROV-O lineage across 7 canonical source types, and collapses duplicate mirrors under one `physical_collection_id`.
   - `uncover inspect` performs zero-dependency native Blood forensic inspection of **PDFs** (incremental `%%EOF` edits, `/CreationDate` vs. `/ModDate` mismatches, `std.compress.deflate.inflate_zlib` FlateDecode text extraction, black-box redaction-layer overlap), **Office/EPUB** (pure-Blood ZIP walker using `inflate_raw`: DOCX tracked `<w:del>`/`<w:ins>` & comments, XLSX `hidden`/`veryHidden` sheets, PPTX speaker notes), **ZIP** (zip-bomb & path-traversal checks), **SQLite** (header & `-wal`/`-shm` checks), **EML** (SPF/DKIM/DMARC & `From`/`Return-Path` spoofing checks), **HTML/HAR**, and **images/binaries** (magic mismatch & JPEG `FFD9`/PNG `IEND` trailing EOF payloads).
2. **Stage 2 — Offline Feasibility Gate & Cipher Fingerprinting (`M06`–`M09`, `M14`, `M23`–`M24`):** Mandatory hard stop for short ciphers and unknown scripts (`STOP_BELOW_UNICITY`, `STOP_NON_LINGUISTIC_SIGNAL`, Gelb Types `0–III`, Vinča `0.58%` non-linguistic control anchor), decompressing the bundled 165,359-word public-domain ENABLE1 dictionary natively in Blood, paired with automated cipher-family classification (`decipher classify`) and Kasiski/Friedman/Lorenz delta period finding (`decipher kasiski`).
3. **Stage 3 — Six Domain Analysis Lanes:**
   - **Lane A · Decipherment & Historical Cryptanalysis (`M01`–`M05`, `M10`–`M13`, `M17`, `M23`–`M35`, `M38`–`M43`):** Lexicon grounding (`>=50%`), `[UNDECIPHERED]` hybrid parsing, textual & visual fragment joins, Inca Khipu / Proto-Elamite sum auditing, exact integer Maya/astronomical calendars, cipher fingerprinting (`classify`), Kasiski/Friedman/Lorenz delta period finding (`kasiski`), multi-language polyalphabetic key recovery + 165k `--dict` sweep (`poly-solve`), exact arbitrary-`26!` union-find crib eliminator (`quagmire-elim`), indicator-invariant `d=0..25` CTAK/PTAK scanner (`autokey-scan`), 2-adic modular tower + frozen-crib blind holdout (`modular-tower`), universal crib-dragger & Bombe loop finder (`crib-drag`), VENONA multi-message in-depth key-reuse attack (`depth-attack`), Rail Fence/Columnar/K3 Matrix/Z340 homophonic diagonal scanner (`transpose-scan`), tokenized multi-language (`en/de/fr/la`) homophonic/nomenclator SA (`homophonic-solve`), Beale #2 book/running-key/Polybius/ADFGVX/VIC (`book-scan`), authentic 3-rotor Enigma I/M3 (`enigma-scan`), **null-shift & 26-trigger interrupted keys (`null-shift`)**, **progressive keys & Phillips 8-square (`progressive-scan`)**, **MITM 2-system peeler + exact semi-arbitrary `26!` Q4 (`mitm-hybrid`)**, **CBC/LCG/integrated wheels/double autokey (`stream-scan`)**, **Slidefair/Seriated Playfair/Portax/Conjugated & `2×13` Bifid (`fractionate-scan`)**, **Wheatstone/M-209/M-94/Non-Reflecting Rotors/Chaocipher (`machine-scan`)**, 2D grid / orientation-Markov anomalies, word-initialism Bayes factors, and automated **13-family M10 positive-control certification (`m10-control`)**.
   - **Lane B · Entity Linkage & Bi-Temporal Graphs (`M22`):** Phonetic Soundex + Levenshtein linkage, bi-temporal knowledge graphs (`valid_from`/`valid_to` + `ingested_at`), chronological `temporal-components`, and span-grounded contradiction detection.
   - **Lane C · Forensics, Redactions, Shredded Strips, Collation & Media Physics (`M18`, `M36`–`M37`):** Redaction box proportional/monospace width auditing with hard multiplicity firewall (`forensics redaction-fit`), shredded vertical-strip reassembly (`forensics strip-reassemble`), document collation with negative controls (`forensics collate`), tabular CSV/TSV forensic profiler (`forensics csv-profile`), open-set stylometry (`<2,000`-word floor warning), Benford's Law firewall (`N>=50`, span `>=1.5` dex), MAP clusters, Rossmo CGT, Brandes centrality, video gravity/dual-drop kinematics, NOAA solar-shadow chronolocation, manuscript material dating, image audit.
   - **Lane D · Scientific Archive Mining (`M20`):** Sentinel/`EARTH-CALIB`/chip-gap rejection, `>=30` matched control positions, bidirectional peer census + proper-motion filter, dense period sweep, Planck blackbody energy balance.
   - **Lane E · Experimental Math & Lean 4 Audits (`M21`):** Safe recursive-descent math evaluator (`math eval` with Borwein accelerated `zeta(s)` & Lanczos `gamma(s)`), identity checks, LLL integer-relation search with blind holdouts, exact counterexample hunting, zero-trust Lean 4 static audit (`sorry`, `admit`, custom `axiom`, `unsafe`, `implemented_by`, `native_decide`).
4. **Stage 4 — Live Archives, Prior Art & Historical Integrity (`M19`):** `uncover triage`, `uncover check-archive`, `uncover search-prior-art` (`arxiv`, `crossref`, `openalex`, `ia`, `oeis`, `wayback`, `wikipedia`, `wikidata`, `europepmc`), `uncover check-github-repo` (`git/trees?recursive=1` — no 1,000-file `/contents/` cap + PR search), using system `curl` via `std.sys.Process` so live HTTPS uses the host's audited TLS library; incremental `source`/`claim`/`unknown` builders, `uncover scaffold-audit`, 11-field claim registry, 6-dim/7-class originality audit (`NOVELTY_UNVERIFIED` default), and 9-question adversarial review.
5. **Stage 5 — Orthogonal ACH, Report Linter & Hard Publication Gate (`M16`):** Compatibility-guarded ICD 203 Heuer ACH (mandatory `null` + `deception` hypotheses, single-archive collapsing), Benedek Láng Tiers 1–4, Pylos Ta 641 blind holdout, `Id: NULL` anti-sycophancy masking, `uncover report-check`, and machine-enforced `publication-gate`.

---

## Worked Showcases & Empirical Scorecard

- **[Empirical Methods Scorecard (`M01`–`M37`)](docs/methods-scorecard.md)** — `66,905` audited records, `45` writing systems (`6,944,030` tokens), `27` historical cracked codes, Kryptos K1–K4, Enigma I, Z340, `0` fabricated translations, `0` false cracks.
- **[Ramanujan's Powerful-Numbers Formula](docs/showcases/ramanujan-powerful-numbers.md)** — Uncovers the distinct vs. multiplicity mismatch and 19-year `-3.6009377` typo while honestly keeping `NOVELTY_UNVERIFIED`.
- **[Ancient World & Unsolved Ciphers Benchmark](docs/showcases/ancient-world-benchmark.md)** — D'Agapeyeff Col 14 ($p = 6.425 \times 10^{-11}$), Dorabella 180° opposition, Somerton Man ($337{,}421\times$ Bayes Factor), Khipu sums, Voynich MI, Zodiac Z13 below-unicity.
- **[Isaac Newton's "Unidentified" Mint Sheet (`BL Lansdowne MS 801`)](docs/showcases/newton-haynes-manuscript.md)** — Mid-sentence join across split TNA volumes, shared 20× statutory slip (`40s.` vs `£40`), double chronological refutation.
- **[Martínez 1920 Regression Post-Mortem](docs/showcases/martinez-1920-regression.md)** — Why Uncover separates technical correctness from worldwide priority.

---

## Complete CLI Command Map

| Command Group | Subcommands |
| :--- | :--- |
| **Setup & Schema** | `doctor` · `selftest` · `setup (--client ...)` · `schema [cmd]` |
| **Case & Ledgers** | `init` · `route` · `status` · `source (add\|list)` · `claim (add\|list)` · `unknown (add\|resolve\|list)` · `report-check` · `evidence (list\|inspect\|verify\|export)` · `scaffold-audit` |
| **Live Prior Art** | `check-archive` · `search-prior-art` · `check-github-repo` · `triage` |
| **Stage 1 / 2** | `ingest` · `inspect` · `gate (cipher\|script\|cross-modal)` |
| **Lane A (`decipher`)** | `classify` · `kasiski` · `poly-solve` · `quagmire-elim` · `autokey-scan` · `modular-tower` · `crib-drag` · `depth-attack` · `transpose-scan` · `homophonic-solve` · `book-scan` · `enigma-scan` · `m10-control` · `ground` · `fragment-join` · `visual-join` · `audit-ledger` · `verify-calendar` · `algebraic-crib` · `geometry-anomalies` · `initialism-bayes` · `calibrated-solve` |
| **Lane B (`graph`)** | `link` · `ingest` · `query-as-of` · `temporal-components` · `detect-contradictions` |
| **Lane C (`forensics`)** | `redaction-fit` · `strip-reassemble` · `collate` · `csv-profile` · `stylometry-attribute` · `stylometry-rolling` · `benford` · `map-cluster` · `rossmo-cgt` · `graph-centrality` · `video-gravity` · `video-dual-drop` · `solar-chronolocate` · `material-dating` · `image-audit` |
| **Lane D (`science`)** | `fade-screen` · `control-positions` · `field-census` · `period-sweep` · `dust-energy-balance` |
| **Lane E (`math`)** | `eval` · `verify-identity` · `lll-relation` · `hunt-counterexample` · `audit-lean` |
| **Stage 4 (`integrity`)** | `source-lineage` · `claim-registry` · `originality-audit` · `adversarial-review` · `full-audit` |
| **Stage 5 (`adjudicate`)** | `ach` · `publication-gate` · `lang-tier` · `blind-holdout` · `mask-critique` · `claim-triage` |

---

## Repository Structure

```text
uncover-anything/
├── package.blood                    # Pure Blood package manifest (v5.0.0, zero external deps)
├── src/
│   ├── main.blood                   # Unified CLI, wrapper flags, doctor, setup & MemFs selftest
│   ├── util.blood                   # SHA-256, JSON formatting, RFC-4180 CSV, PRNG, arg parser
│   ├── schemas.blood                # Machine-readable `uncover schema` registry
│   ├── route.blood                  # Magic-byte sniffing & target-first router
│   ├── ledger.blood                 # Typed-effect case ledger, custody verification & report-check
│   ├── ingest.blood                 # PROV-O ingestion & deterministic directory manifest hashing
│   ├── inspect.blood                # Zero-dep PDF/Office/ZIP/SQLite/EML/HTML/HAR/image inspector
│   ├── gate.blood                   # Offline gzipped ENABLE1 unicity gate & M06/M08 script gates
│   ├── decipher.blood               # M01-M05, M10-M13 + v5.0 cryptanalysis dispatcher
│   ├── crypto_lang.blood            # Empirical 26x26 EN/DE/FR/LA n-gram tables, alphabets, crib/token utils
│   ├── crypto_diag.blood            # M23 classify, M24 kasiski/Lorenz, M28 modular-tower, M29 crib-drag
│   ├── crypto_algebra.blood         # M25 poly-solve, M26 arbitrary-26! quagmire-elim, M27 autokey, M30 depth
│   ├── crypto_transp_hom.blood      # M31 transpose-scan (K3/Z340), M32 homophonic SA, M33 book-scan, M34 m10-control
│   ├── crypto_enigma_forensics.blood# M35 Enigma I/M3, M36 redaction-fit firewall, M37 strip-reassemble
│   ├── graph.blood                  # Soundex/Levenshtein linkage & bi-temporal graphs
│   ├── forensics.blood              # Collation, CSV profiling, Benford, stylometry, redactions & strips
│   ├── science.blood                # Multi-epoch fade screening, controls, period & blackbody tests
│   ├── math_audit.blood             # Recursive-descent math eval (Borwein zeta), LLL & Lean 4 audit
│   ├── integrity.blood              # Source lineage, 11-field claims, originality & 9-Q review
│   ├── adjudicate.blood             # Orthogonal ICD 203 ACH, publication-gate, Láng tiers & holdout
│   ├── network.blood                # Audited-TLS host curl wrapper for live archive & prior-art APIs
│   └── tests.blood                  # 9 Blood unit, MemFs/Clock.Fixed, std.Tape, Kryptos, Enigma & M10 tests
├── data/english_clean.txt.gz        # Bundled 165,359-word public-domain ENABLE1 dictionary
├── .agents/skills/uncover-anything/ # Progressive-disclosure Agent Skill, 6 guides & eval triggers
├── .claude-plugin/ · .codex-plugin/ · .cursor-plugin/
├── docs/                            # M01–M37 scorecard & 4 worked showcases
├── examples/                        # Runnable Ramanujan, cipher & Lean 4 demos
├── install.sh / install.ps1         # Safe backup-aware POSIX & Windows Blood installers
└── THIRD_PARTY_NOTICES.md           # Public-domain ENABLE1 wordlist notice
```

---

## Responsible Use & License

See [DISCLAIMER.md](DISCLAIMER.md) for responsible-use guidance (lawful public sources only, no paywall/CAPTCHA bypass, Berkeley Protocol, Zero Vigilante Naming) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for bundled public-domain wordlist attribution. Licensed under [MIT](LICENSE).
