"""Built-in machine-readable input schema catalog for `uncover schema`.

Helps AI agents and human analysts generate exact valid JSON/CSV inputs on the
first try without trial-and-error KeyErrors or schema mismatches.
"""

from __future__ import annotations

from typing import Any

SCHEMA_CATALOG: dict[str, dict[str, Any]] = {
    "inspect": {
        "command": "uncover inspect --input <file_or_dir> [--extract-text] [--max-preview 2000]",
        "description": "Zero-dependency deep forensic inspection for PDF, DOCX/XLSX/PPTX/EPUB, ZIP/TAR, SQLite (read-only), EML, HTML/HAR, images, binaries, and directories.",
        "required_flags": ["--input"],
        "input_file_schema": "Any local file or directory.",
        "minimal_example": "uncover inspect --input ./evidence.pdf --extract-text --case ./case --summary",
        "common_mistakes": [
            "Always run `uncover ingest` before or alongside `uncover inspect` to preserve SHA-256 chain-of-custody.",
        ],
    },
    "gate cipher": {
        "command": "uncover gate cipher --input <file> | --text <str> --cipher-model <monoalphabetic|homophonic|transposition|polyalphabetic|vigenere|otp> [--alphabet-size 26] [--wordlist <path>]",
        "description": "Pre-decipherment Shannon unicity, Friedman IC, OTP chi-square, and M14 clean-dictionary multi-solution gate.",
        "required_flags": ["--input or --text"],
        "input_file_schema": "Plain text ciphertext file (auto-uses bundled 165k clean English wordlist if --wordlist omitted).",
        "minimal_example": "AEN⊕8K8M8⊥NAM",
        "common_mistakes": [
            "Do not bypass STOP_BELOW_UNICITY by inventing cribs on <25-character ciphers.",
        ],
    },
    "gate cross-modal": {
        "command": "uncover gate cross-modal --input <pairs.json>",
        "description": "Compute cross-modal Mutual Information (M08) with permutation null.",
        "required_flags": ["--input"],
        "input_file_schema": '{"pairs": [{"x": "<modality_A_token>", "y": "<modality_B_token>"}, ...]}',
        "minimal_example": {
            "pairs": [
                {"x": "botanical", "y": "prefix_qo"},
                {"x": "botanical", "y": "prefix_qo"},
                {"x": "astral", "y": "prefix_ot"},
            ]
        },
        "common_mistakes": ["Provide at least 20 paired observations; use 'x' and 'y' keys."],
    },
    "decipher fragment-join": {
        "command": "uncover decipher fragment-join --input <fragments.json>",
        "description": "eBL 3-gram textual fragment join scorer.",
        "required_flags": ["--input"],
        "input_file_schema": '{"fragments": [{"id": "F1", "text": "..."}, ...]}',
        "minimal_example": {
            "fragments": [
                {"id": "F1", "text": "lugal ki-en-gi ki-uri"},
                {"id": "F2", "text": "ki-en-gi ki-uri mu-un-du3"},
            ]
        },
        "common_mistakes": ["Keep each fragment's diplomatic text separated from editorial conjectures."],
    },
    "decipher visual-join": {
        "command": "uncover decipher visual-join --input <manifest.json>",
        "description": "Physical/visual tear-edge ink-row & line-pitch fragment join scorer (requires Pillow for pixel scans).",
        "required_flags": ["--input"],
        "input_file_schema": '{"fragments": [{"id": "F1", "image_path": "f1.png", "edge": "right"}, ...]}',
        "minimal_example": {
            "fragments": [
                {"id": "F1", "image_path": "./raw/frag1.png", "edge": "right"},
                {"id": "F2", "image_path": "./raw/frag2.png", "edge": "left"},
            ]
        },
        "common_mistakes": ["Verify both images are scaled to identical DPI before comparing line pitch."],
    },
    "decipher audit-ledger": {
        "command": "uncover decipher audit-ledger --input <ledger.json> --system <khipu_physical|decimal_table|sexagesimal>",
        "description": "Exact integer bookkeeping & Inca Khipu top-cord/pendant arithmetic auditor (M04).",
        "required_flags": ["--input", "--system"],
        "input_file_schema": '{"cords": [{"cord_id": "C1", "cord_ordinal": 1, "role": "pendant|top", "value": 12}]} OR {"entries": [...], "declared_total": 100}',
        "minimal_example": {
            "cords": [
                {"cord_id": "T1", "cord_ordinal": 0, "role": "top", "value": 35},
                {"cord_id": "P1", "cord_ordinal": 1, "role": "pendant", "value": 15},
                {"cord_id": "P2", "cord_ordinal": 2, "role": "pendant", "value": 20},
            ]
        },
        "common_mistakes": [
            "For Inca Khipus, always sort by `cord_ordinal` (never alphabetical `cord_id`).",
        ],
    },
    "graph ingest": {
        "command": "uncover graph ingest --db <vault.sqlite> --input <events.json> [--auto-supersede]",
        "description": "Ingest bi-temporal entities/edges with valid_from/valid_to and provenance into SQLite.",
        "required_flags": ["--db", "--input"],
        "input_file_schema": '{"edges": [{"source": "A", "target": "B", "relation": "...", "valid_from": "2020-01-01", "valid_to": null, "event_status": "completed|planned", "source_id": "EVID-001"}]}',
        "minimal_example": {
            "edges": [
                {
                    "source": "Entity_A",
                    "target": "Entity_B",
                    "relation": "contracted_with",
                    "valid_from": "2022-03-01",
                    "valid_to": None,
                    "event_status": "completed",
                    "source_id": "EVID-001",
                }
            ]
        },
        "common_mistakes": [
            "Mark announcements/proposals as `event_status: 'planned'` until corroborated by completion evidence.",
        ],
    },
    "forensics collate": {
        "command": "uncover forensics collate --left <fileA> --right <fileB> [--controls c1,c2] [--ngram 3] [--min-span 4]",
        "description": "Deterministic word n-gram overlap, longest verbatim spans, and negative-control lift ratio.",
        "required_flags": ["--left", "--right"],
        "input_file_schema": "Plain text files for left, right, and optional negative controls.",
        "minimal_example": "uncover forensics collate --left draft.txt --right published.txt --controls ctrl1.txt,ctrl2.txt",
        "common_mistakes": [
            "Textual overlap never proves direction (A->B vs B->A vs common source C) without chronological provenance.",
        ],
    },
    "forensics csv-profile": {
        "command": "uncover forensics csv-profile --input <data.csv> [--delimiter auto]",
        "description": "Forensic profiler for CSV/TSV datasets: column types, nulls, exact duplicates, IQR outliers, rounding share, and Benford eligibility.",
        "required_flags": ["--input"],
        "input_file_schema": "UTF-8 CSV or TSV file with header row.",
        "minimal_example": "uncover forensics csv-profile --input ledger.csv --case ./case --summary",
        "common_mistakes": ["Check `benford_eligible_columns` before running `uncover forensics benford`."],
    },
    "forensics stylometry-attribute": {
        "command": "uncover forensics stylometry-attribute --questioned <file.txt> --candidates <candidates.json> --impostors <impostors.json> [--mfw 150 --draws 100 --seed 42]",
        "description": "Open-set Burrows/Cosine Delta & General Impostors Method authorship attribution.",
        "required_flags": ["--questioned", "--candidates", "--impostors"],
        "input_file_schema": 'candidates.json / impostors.json: {"AuthorName": ["text_or_path_1", ...]}',
        "minimal_example": {"Author_A": ["sample text with at least 2000 words..."]},
        "common_mistakes": [
            "Texts under 2,000 words trigger a reliability floor warning; never run closed-set attribution without impostors.",
        ],
    },
    "forensics rossmo-cgt": {
        "command": "uncover forensics rossmo-cgt --input <incidents.json>",
        "description": "Rossmo Criminal Geographic Targeting (CGT) search-priority surface.",
        "required_flags": ["--input"],
        "input_file_schema": '{"incidents": [{"id": "I1", "lat": 37.77, "lon": -122.41}, ...]}',
        "minimal_example": {
            "incidents": [
                {"id": "I1", "lat": 37.7749, "lon": -122.4194},
                {"id": "I2", "lat": 37.7810, "lon": -122.4110},
                {"id": "I3", "lat": 37.7690, "lon": -122.4250},
            ]
        },
        "common_mistakes": ["CGT produces a search-prioritization grid, NOT suspect identification (Berkeley Protocol)."],
    },
    "forensics graph-centrality": {
        "command": "uncover forensics graph-centrality --input <network.json>",
        "description": "Brandes betweenness centrality & shortest paths on investigative networks.",
        "required_flags": ["--input"],
        "input_file_schema": '{"edges": [{"source": "A", "target": "B", "weight": 1.0}, ...]}',
        "minimal_example": {
            "edges": [
                {"source": "A", "target": "B"},
                {"source": "B", "target": "C"},
            ]
        },
        "common_mistakes": ["Use `source` and `target` keys (not `from`/`to`)."],
    },
    "forensics video-gravity": {
        "command": "uncover forensics video-gravity --input <trajectory.json>",
        "description": "Frame-by-frame ballistic gravity & uncertainty photogrammetry.",
        "required_flags": ["--input"],
        "input_file_schema": '{"fps": 30.0, "meters_per_pixel": 0.01, "points": [{"frame": 0, "y_px": 100.0}, ...]}',
        "minimal_example": {
            "fps": 30.0,
            "meters_per_pixel": 0.01,
            "points": [
                {"frame": 0, "y_px": 100.0},
                {"frame": 3, "y_px": 104.9},
                {"frame": 6, "y_px": 119.6},
            ],
        },
        "common_mistakes": ["Propagate both pixel-fit and scale-calibration uncertainties."],
    },
    "forensics material-dating": {
        "command": "uncover forensics material-dating --input <materials.json>",
        "description": "Watermark, pigment, ink, and radiocarbon anachronism checker.",
        "required_flags": ["--input"],
        "input_file_schema": '{"claimed_year": 1680, "materials": [{"name": "prussian_blue", "earliest_known_year": 1706}]}',
        "minimal_example": {
            "claimed_year": 1680,
            "materials": [{"name": "prussian_blue", "earliest_known_year": 1706}],
        },
        "common_mistakes": ["Distinguish later restoration/conservation additions from original substrate."],
    },
    "science fade-screen": {
        "command": "uncover science fade-screen --input <observations.json>",
        "description": "Native-frame multi-epoch fade/transient screen with sentinel/EARTH-CALIB/chip-gap rejection.",
        "required_flags": ["--input"],
        "input_file_schema": '{"target": "SRC_1", "observations": [{"epoch": "2010-01-01", "flux": 100.0, "flux_err": 3.0, "flag": "OK"}, ...]}',
        "minimal_example": {
            "target": "CAND_01",
            "observations": [
                {"epoch": "2010-01-01", "flux": 100.0, "flux_err": 3.0, "flag": "OK"},
                {"epoch": "2020-01-01", "flux": 10.0, "flux_err": 2.0, "flag": "OK"},
            ],
        },
        "common_mistakes": ["Use top-level key `observations` (not `epochs`) and supply numeric `flux` + `flux_err`."],
    },
    "science control-positions": {
        "command": "uncover science control-positions --input <controls.json>",
        "description": "Matched control-position systematics & roll-angle correlation auditor.",
        "required_flags": ["--input"],
        "input_file_schema": '{"target_delta": -2.5, "controls": [{"id": "C1", "delta": -0.1, "roll_deg": 45.0}, ...]}',
        "minimal_example": {
            "target_delta": -2.5,
            "controls": [{"id": f"C{i}", "delta": 0.05 * ((i % 3) - 1), "roll_deg": 10.0 * i} for i in range(30)],
        },
        "common_mistakes": ["Provide at least 30 matched control positions on the same detector/roll geometry."],
    },
    "science field-census": {
        "command": "uncover science field-census --input <census.json>",
        "description": "Bidirectional peer-population field census with proper-motion filtering.",
        "required_flags": ["--input"],
        "input_file_schema": '{"sources": [{"id": "S1", "delta_mag": 2.1, "pm_mas_yr": 0.5}, ...]}',
        "minimal_example": {
            "sources": [
                {"id": "S1", "delta_mag": 2.1, "pm_mas_yr": 0.5},
                {"id": "S2", "delta_mag": -0.05, "pm_mas_yr": 0.4},
            ]
        },
        "common_mistakes": ["Always inspect both fading AND brightening tails (bidirectional census)."],
    },
    "science period-sweep": {
        "command": "uncover science period-sweep --input <lightcurve.json>",
        "description": "Dense trial-period variability falsification sweep.",
        "required_flags": ["--input"],
        "input_file_schema": '{"times": [0.0, 10.0, ...], "values": [1.0, 0.5, ...], "errors": [0.05, 0.05, ...]}',
        "minimal_example": {"times": [0.0, 5.0, 10.0, 15.0, 20.0], "values": [1.0, 0.2, 1.0, 0.2, 1.0]},
        "common_mistakes": ["Ensure Nyquist/sampling aliases are checked before rejecting periodicity."],
    },
    "science dust-energy-balance": {
        "command": "uncover science dust-energy-balance --input <sed.json>",
        "description": "Planck blackbody dust-shell energy conservation test.",
        "required_flags": ["--input"],
        "input_file_schema": '{"optical_luminosity_lost_lsun": 1e5, "mid_ir_upper_limit_lsun": 5e3, "dust_temp_k": 300}',
        "minimal_example": {"optical_luminosity_lost_lsun": 100000.0, "mid_ir_upper_limit_lsun": 5000.0, "dust_temp_k": 300.0},
        "common_mistakes": ["Check cold-dust (<100 K) wavelength coverage before ruling out obscuration."],
    },
    "math eval": {
        "command": "uncover math eval --expr \"<expression>\" [--compare \"<rhs>\"] [--digits 50]",
        "description": "Safe arbitrary-precision Decimal expression evaluator with Borwein zeta(s), gamma(s), pi, e, phi.",
        "required_flags": ["--expr"],
        "input_file_schema": "Mathematical expression string (no file required).",
        "minimal_example": "uncover math eval --expr \"zeta(3/2)/zeta(3)\" --digits 50",
        "common_mistakes": ["High-precision agreement is NOT a formal proof; pair with symbolic derivation or Lean 4."],
    },
    "math verify-identity": {
        "command": "uncover math verify-identity --input <identity.json>",
        "description": "80-digit arbitrary-precision identity verifier & missing-factor detector.",
        "required_flags": ["--input"],
        "input_file_schema": '{"name": "...", "lhs": "1.644934...", "rhs": "1.644934..."}',
        "minimal_example": {"name": "Basel", "lhs": "1.64493406684822643647", "rhs": "1.64493406684822643647"},
        "common_mistakes": ["Supply stringified high-precision decimal values to avoid IEEE-754 float truncation."],
    },
    "math lll-relation": {
        "command": "uncover math lll-relation --input <constants.json>",
        "description": "Pure-Python LLL integer-relation mining with mandatory blind digit holdout.",
        "required_flags": ["--input"],
        "input_file_schema": '{"constants": ["1.64493406684822643647...", "9.86960440108935861883..."], "fit_digits": 15, "holdout_digits": 15}',
        "minimal_example": {
            "constants": ["1.644934066848226436472415166646", "9.869604401089358618834490999876"],
            "fit_digits": 12,
            "holdout_digits": 12,
        },
        "common_mistakes": ["Always hold out at least 10+ unseen trailing digits to reject spurious integer fits."],
    },
    "integrity full-audit": {
        "command": "uncover integrity full-audit --input <publication_manifest.json> [--report <draft.md>]",
        "description": "Full 5-part historical research integrity audit (source lineage, claim registry, originality, archive checks, 9-question adversarial review).",
        "required_flags": ["--input"],
        "input_file_schema": "Manifest generated by `uncover scaffold-audit <case_dir>`.",
        "minimal_example": "Run `uncover scaffold-audit ./case` to generate a fully structured template.",
        "common_mistakes": [
            "Keep `declared_novelty_classification: 'NOVELTY_UNVERIFIED'` whenever any prior-art vector or archive check is incomplete.",
        ],
    },
    "adjudicate ach": {
        "command": "uncover adjudicate ach --input <ach_case.json>",
        "description": "Orthogonal ODNI ICD 203 Heuer ACH matrix with mandatory NULL and HOAX/DECEPTION hypotheses.",
        "required_flags": ["--input"],
        "input_file_schema": '{"case_title": "...", "proposition_scope": "...", "hypotheses": [{"id": "...", "label": "...", "role": "primary|alternative|null|deception", "axis": "..."}], "evidence": [{"id": "E1", "description": "...", "root_source_id": "SRC1", "credibility": 0.9, "ratings": {"H1": "C", "H_NULL": "I", "H_HOAX": "N"}}]}',
        "minimal_example": {
            "case_title": "Sample Case",
            "proposition_scope": "technical_correctness",
            "hypotheses": [
                {"id": "H1", "label": "Primary hypothesis", "role": "primary", "axis": "technical_correctness"},
                {"id": "H_NULL", "label": "Null/chance explanation", "role": "null", "axis": "technical_correctness"},
                {"id": "H_HOAX", "label": "Fabrication/error explanation", "role": "deception", "axis": "technical_correctness"},
            ],
            "evidence": [
                {
                    "id": "E1",
                    "description": "Primary artifact measurement",
                    "root_source_id": "SRC_1",
                    "credibility": 0.9,
                    "ratings": {"H1": "C", "H_NULL": "I", "H_HOAX": "N"},
                }
            ],
        },
        "common_mistakes": [
            "Must include BOTH a `role: 'null'` AND `role: 'deception'` hypothesis.",
            "Do not mix compatible axes (e.g., authenticity vs novelty) inside the same competing matrix.",
        ],
    },
    "adjudicate publication-gate": {
        "command": "uncover adjudicate publication-gate --manifest <publication_manifest.json> --report <draft.md>",
        "description": "Hard final epistemic publication gate enforcing integrity, ACH, novelty ceiling, and prohibited certainty/superlative phrases.",
        "required_flags": ["--manifest", "--report"],
        "input_file_schema": "Scaffolded publication_manifest.json + Markdown report draft.",
        "minimal_example": "uncover adjudicate publication-gate --manifest ./case/audits/publication_manifest.json --report ./case/report_draft.md",
        "common_mistakes": [
            "Run `uncover report-check <case_dir> --report <draft.md>` before publication-gate to catch missing citations or prohibited phrases early.",
        ],
    },
    "adjudicate blind-holdout": {
        "command": "uncover adjudicate blind-holdout --input <holdout.json>",
        "description": "Pylos Ta 641 Blind Holdout Test scorer.",
        "required_flags": ["--input"],
        "input_file_schema": '{"items": [{"id": "T1", "predicted": "tripod", "actual": "tripod"}, ...]}',
        "minimal_example": {"items": [{"id": "T1", "predicted": "ti-ri-po", "actual": "ti-ri-po"}]},
        "common_mistakes": ["Lock predictions BEFORE revealing holdout ground truth."],
    },
    "adjudicate mask-critique": {
        "command": "uncover adjudicate mask-critique --input <claim.json>",
        "description": "Id:NULL anti-sycophancy masking for peer-verifier review.",
        "required_flags": ["--input"],
        "input_file_schema": '{"author": "...", "claim_text": "...", "evidence_summary": "..."}',
        "minimal_example": {"author": "Researcher X", "claim_text": "Proposed reading...", "evidence_summary": "..."},
        "common_mistakes": ["Strip prestige cues and author identities before requesting adversarial critique."],
    },
    "adjudicate claim-triage": {
        "command": "uncover adjudicate claim-triage --text \"<viral claim>\"",
        "description": "Rapid viral-claim & sensational-headline red-flag triage.",
        "required_flags": ["--text or --input"],
        "input_file_schema": "Claim text string or text file.",
        "minimal_example": "uncover adjudicate claim-triage --text \"AI cracked an undeciphered 15th-century manuscript overnight!\"",
        "common_mistakes": ["Use `uncover triage --claim ... --url ...` to bundle claim-triage with live archive & Wayback checks."],
    },
}
