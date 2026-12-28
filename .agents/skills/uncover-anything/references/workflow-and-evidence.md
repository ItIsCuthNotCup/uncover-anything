# Workflow, Evidence Ledger & Multi-Agent Architecture

This guide covers Stage 1 custody onboarding, physical capture routing, `--case` / `--summary` ledgers, `EVID-NNN` / `UNK-NNN` tracking, and the Read-Only Peer-Verifier swarm pattern (`M15` + `M16`).

## 1. Case Workspace Layout

`uncover init ./case --title "..." --question "..."` creates:

```text
case/
├── case.json                  # Title, research question, domain, schema version
├── evidence_ledger.ndjson     # Append-only W3C PROV-O-compatible run log (EVID-NNN)
├── unknowns.json              # Explicit unresolved gaps (UNK-NNN)
├── report_draft.md            # Skeleton separating Observed / Inferred / Unknown
├── raw/                       # Immutable raw primary files (never edit in place)
├── evidence/                  # Full retained JSON outputs (EVID-NNN_<slug>.json)
├── analysis/                  # Scratch tables, SQLite vaults, compiled C++20 binary
├── audits/                    # publication_manifest.json & ach_case.json
└── exhibits/                  # Verified charts, crops, or figures
```

## 2. Summary-First Execution & Paged Inspection

Pass `--case ./case --summary` on analytical commands so the complete JSON payload is saved to `./case/evidence/EVID-NNN_*.json` with SHA-256 hashes of inputs and output, while stdout returns a compact (~15 line) digest:

```bash
uncover status ./case
uncover evidence list ./case --stage ANALYSIS
uncover evidence inspect ./case --id EVID-003 --section modules.originality_audit --offset 0 --limit 3000
uncover evidence verify ./case
uncover evidence export ./case --out ./case/evidence_bundle.json
```

`uncover evidence verify` recomputes SHA-256 hashes for every retained output and every logged input file that still exists, returning `PASS_CUSTODY_INTACT` (exit 0) or `FAIL_CUSTODY_TAMPERED_OR_MISSING` (exit 1).

## 3. Physical Capture Routing (Before OCR or VLM Transcription)

Never rely on raw general VLMs for primary diplomatic transcription of ancient, damaged, or archival originals:

| Physical Medium | Required Capture / Tooling |
| :--- | :--- |
| 3D clay/stone tablets (cuneiform, Linear B, Maya) | GigaMesh MSII curvature/relief rendering |
| Shallow inscriptions & weathered headstones | Highlight RTI (Reflectance Transformation Imaging) |
| Erased palimpsests / iron-gall underwriting | Multispectral Imaging (MSI) + synchrotron XRF |
| Carbonized rolled papyri | Micro-CT + ink-texture ML trained on opened control fragment |
| Handwritten archival scans / parish registers | Specialist HTR (Kraken / eScriptorium / CuReD) |
| Digital photos / PDFs / spreadsheets | `uncover ingest --schema auto` (hash first; never encode data in cell color) |

## 4. Open Primary Corpora & Data Formats

- **Cuneiform / Epigraphy:** CDLI (`cdli.earth`), ORACC project JSON, LMU eBL Fragmentarium, Hittite `TLH^dig`, EpiDoc XML/Leiden, `papyri.info` (`idp.data`).
- **Historical Ciphers & Paper:** DECODE / HistCorp / DESCRYPT (`de-crypt.org`, `descrypt.org`), Bernstein *Memory of Paper* (`memoryofpaper.eu`).
- **Comparative Wordlists:** `CLDF v1.3` / W3C CSVW (`Languages`, `Parameters`, `Forms`, `Cognates`, `Sources`).
- **Cold Cases & Public Records (Lawful Sources Only):** Chronicling America, MuckRock / DocumentCloud, public NamUs CSV exports, Murder Accountability Project (MAP), ICIJ Offshore Leaks, OpenSanctions (`FollowTheMoney 4.0`).

## 5. Multi-Agent Swarm Discipline (`M15` + `M16`)

1. **Disjoint Ownership (`M15`):** Every parallel author agent receives strictly disjoint directories and output filenames. Audit upstream repositories with full recursive Git trees (`git ls-tree -r`), never capped `/contents/` endpoints.
2. **Read-Only Peer Verifiers (`M16`):** Pair specialist author workers ~3:1 with read-only adversarial verifiers who inspect raw primary sources, check SQLite/JSON parity, rerun deterministic scripts, and attempt to break claims before integration. Never let verifiers edit authors' files.
3. **Quarantine Synthetic/Suspected Fakes:** Never mix synthetic demo samples or suspected forgeries into empirical benchmarks.

---

## Universal Artifact Inspector, Schema Catalog, Error Contract & Case Builders (v3.1)

- **Universal forensic inspection (`uncover inspect`):** Pure-stdlib inspection of PDFs (incremental `%%EOF` edits, `/Info` vs. XMP timestamps, bounded `/FlateDecode` text extraction, black-box redaction-layer overlap), Office/EPUB (DOCX tracked deletions/comments, XLSX hidden/veryHidden sheets, PPTX speaker notes), ZIP/TAR (zip-bomb & path-traversal checks), SQLite (strictly read-only `?mode=ro` + WAL warning), EML (SPF/DKIM/DMARC & header spoofing mismatches), HTML/HAR, images/binaries (magic mismatch, JPEG `FFD9` / PNG `IEND` trailing payloads), and directories.
  ```bash
  uncover inspect --input ./raw/document.pdf --extract-text --case ./case --summary
  ```
- **Universal ingestion (`uncover ingest`):** Auto-detects magic bytes first so PDFs, Office docs, ZIP/TAR, SQLite, EML, generic JSON/CSV, plain text, binaries, and directories (deterministic manifest SHA-256) all ingest cleanly without misrouting to specialist epigraphy validators.
- **Built-in schema catalog (`uncover schema`):** Run `uncover schema <group> [subcmd]` (or `uncover schema --all`) to get the exact JSON/CSV input schema and copy-pasteable minimal example before invoking any engine.
- **Structured error contract & `--max-bytes`:** Non-JSON engine failures automatically emit structured JSON (`error_code`, `retry_class`, `retryable`, `remediation`, `schema_command`). Pass `--max-bytes <N>` to cap stdout while keeping full outputs in `--case`.
- **Incremental case builders & report linter:**
  ```bash
  uncover source add ./case --id SRC-001 --source-type original_document --physical-collection-id COLL_01
  uncover claim add ./case --assertion "..." --epistemic-type observed --source-id SRC-001 --central
  uncover scaffold-audit ./case
  uncover report-check ./case --report ./case/report_draft.md
  ```
- **Cross-platform setup & self-test:** `uncover setup --client <claude-code|codex|cursor|antigravity|gemini-cli|opencode|windsurf|all>` and `uncover selftest --json`.
