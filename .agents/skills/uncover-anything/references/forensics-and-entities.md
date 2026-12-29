# Entity Linkage, Bi-Temporal Graphs & Quantitative Forensics

Covers Lane B (`link`, bi-temporal SQLite vaults) and Lane C (stylometry, Benford, spatiotemporal clustering, video kinematics, solar chronolocation, material dating, and image metadata).

## 1. Probabilistic Entity Linkage & Bi-Temporal Graphs (Lane B)

- **Probabilistic Over Exact Matching:** Uses unsupervised Fellegi–Sunter EM with Soundex/Metaphone blocking and Damerau–Levenshtein transposition distance (Splink-compatible for scaling to 1M+ rows on DuckDB).
- **Bi-Temporal, Never Overwrite:** Record both **valid time** (`valid_from`, `valid_to`) and **ingestion time** (`ingested_at`). Supersede old assertions non-destructively.
- **Prevent Future Leakage:** Always query `temporal-components --cutoff YYYY-MM-DD` rather than static connected components.
- **Planned vs. Completed & Conflicting Dates:** Tag every timeline event as `completed`, `planned`, `announced`, or `disputed`. Never promote a planned/announced action to completed without completion evidence.
- **Span-Grounded Provenance:** Every edge carries `source_id`, `physical_collection_id`, `page_ref`, ISO `retrieval_date`, `epistemic_type` (`observed` | `inferred` | `speculative`), `contradictory_evidence`, and `verbatim_span`.
- **Privacy Boundary:** Keep sensitive records in encrypted local vaults; never publish unverified identifications of living private individuals (**Zero Vigilante Naming**).

```bash
uncover graph link --input records.csv --id-col record_id \
  --fields "full_name:name,dob:id_or_date,city:text" --threshold 0.80 --ftm-schema Person --case ./case --summary
uncover graph ingest --db ./case/analysis/vault.sqlite --input edges.json --auto-supersede --case ./case --summary
uncover graph query-as-of --db ./case/analysis/vault.sqlite --as-of 1998-10-04 --subject "Account X" --case ./case --summary
uncover graph temporal-components --db ./case/analysis/vault.sqlite --cutoff 1998-01-01 --case ./case --summary
uncover graph detect-contradictions --db ./case/analysis/vault.sqlite --case ./case --summary
```

## 2. Open-Set Stylometry (Lane C)

- **Never use closed-set rankings or raw softmax as authorship proof.** Supply external genre-matched `--impostors` for General Impostors (GI) testing.
- **2,000-Word Floor:** Shorter texts trigger reliability warnings and are exploratory triage only.
- **Rolling Delta:** Use sliding windows to surface collaborative sections, pasted inserts, or stylistic shifts.

```bash
uncover forensics stylometry-attribute --questioned disputed.txt --candidates candidates.json --impostors impostors.json --mfw 150 --draws 100 --seed 42 --case ./case --summary
uncover forensics stylometry-rolling --questioned disputed.txt --candidates candidates.json --window 150 --step 50 --case ./case --summary
```

## 3. Benford's Law, MAP Clusters, Rossmo CGT & Network Centrality

- **Benford Applicability Firewall:** Automatically rejects datasets with `N < 50`, span `< 1.5` orders of magnitude, or assigned IDs / bounded fields.
- **Triage Signals ≠ Legal Proof:** Benford (`MAD > 0.015`), MAP unsolved-case cluster ratios, and Rossmo CGT surfaces are strictly **prioritization pointers** for domain review — never standalone proof of fraud or guilt. Run Rossmo only after independent evidence links sites to a single actor.

```bash
uncover forensics benford --input invoices.csv --column amount --case ./case --summary
uncover forensics map-cluster --input public_cases.csv --min-unsolved 3 --case ./case --summary
uncover forensics rossmo-cgt --input linked_sites.json --buffer 1.5 --case ./case --summary
uncover forensics graph-centrality --input network.json --from-node A --to-node Z --case ./case --summary
```

## 4. Video Kinematics, Solar Chronolocation, Material Dating & Media Metadata

- **Propagate Uncertainties:** Combine trajectory-fit and scale uncertainties (`sigma_g_total`). Treat silent-video lip-reading as high-homophene ambiguity (prone to confirmation bias).
- **C2PA & EXIF Hygiene:** Screenshots and social re-uploads strip C2PA manifests; **absence of C2PA is never proof of forgery**.
- **Material Anchoring First:** Test paper watermarks (Bernstein/Piccard `±5 yr`), radiocarbon (`C-14`) intervals, pigments, and NOAA solar-shadow azimuths before entertaining exotic textual or provenance claims.

```bash
uncover forensics video-gravity --input jump_trajectory.json --case ./case --summary
uncover forensics video-dual-drop --drop-height-m 1.15 --time-a-s 1.16 --time-b-s 1.13 --fps 29.97 --case ./case --summary
uncover forensics solar-chronolocate --lat 37.7749 --lon -122.4194 --date 2026-06-21 --observed-shadow-azimuth 90.0 --tolerance-deg 8 --case ./case --summary
uncover forensics material-dating --input manuscript_anchors.json --case ./case --summary
uncover forensics image-audit --input photo.jpg --case ./case --summary
```

---

## Document Collation & Tabular CSV Forensics (v3.1)

- **Draft-to-final & cross-witness collation (`forensics collate`):** Computes deterministic word n-gram overlap, longest contiguous verbatim matching passages, and lift ratio against negative-control texts (never conflating overlap with copying direction):
  ```bash
  uncover forensics collate --left draft.txt --right published.txt --controls ctrl1.txt,ctrl2.txt --ngram 3 --case ./case --summary
  ```
- **Tabular CSV/TSV forensic profiler (`forensics csv-profile`):** Profiles column types, null rates, exact duplicate rows, suspicious round-number shares (`%100`), IQR outliers, and automatic Benford eligibility (`N>=50`, span `>=1.5` dex) before running `forensics benford`:
  ```bash
  uncover forensics csv-profile --input ledger.csv --case ./case --summary
  ```

## Redaction-Box Width Audits & Shredded Strip Reassembly (v5.0 · `M36`–`M37`)

- **Redaction Box Width & Multiplicity Firewall (`forensics redaction-fit`, `M36`):** Measures proportional (Helvetica/Arial) or monospace (`--font mono`) pixel/character widths against either a closed `--candidates` entity roster or the bundled 165k ENABLE1 dictionary (with optional `--prefix` / `--suffix` constraints). Enforces a **Hard Multiplicity Firewall** (`STOP_AMBIGUOUS_REDACTION_WIDTH_TOO_MANY_FITS` whenever `>5` candidates fit) and **Zero Vigilante Naming** so agents never fabricate a single name inside an ambiguous PDF/email redaction box:
  ```bash
  uncover forensics redaction-fit --chars 8 --font-size 12 --tolerance-px 3 --case ./case --summary
  uncover forensics redaction-fit --width-px 72 --candidates roster.txt --font proportional --tolerance-px 2.5 --case ./case --summary
  ```
- **Shredded Document Vertical-Strip Reassembler (`forensics strip-reassemble`, `M37`):** Scores every directed strip junction `(i → j)` across all horizontal lines using empirical 26×26 English bigrams + trigrams + left/right margin cleanliness, then solves the exact global optimum for `K <= 7` strips or multi-start greedy + cut-and-splice + 2-opt for `K > 7`. Pair with `uncover decipher visual-join` (`M17`) when physical scan tear edges/line pitch are available:
  ```bash
  uncover forensics strip-reassemble --input strips.json --case ./case --summary
  ```
