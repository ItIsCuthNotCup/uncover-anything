# Integrity, Orthogonal ACH & Hard Publication Gate (v3.0)

> **Core Principle:** Uncover is a research system, not a discovery marketing system. Warnings and unresolved adversarial objections directly govern `publication_eligibility` (`ELIGIBLE` | `ELIGIBLE_WITH_MANDATORY_CAVEATS` | `ELIGIBLE_WITH_DOWNGRADED_SCOPE` | `BLOCKED`).

## 1. Six Independent Assessment Axes (Never Conflate)

Evaluate separately: (1) **Authenticity**, (2) **Technical correctness**, (3) **Historical accuracy**, (4) **Novelty**, (5) **Independent discovery**, and (6) **Historical significance**. Internal statistics ($Z$-scores, $p$-values, holdouts, Láng Tiers, ICD 203 ratings) evaluate technical/internal rigor only — never external recognition or priority.

## 2. Mandatory 11-Field Claim Registry (`claim_registry`)

Every material claim requires: `claim_id`, `exact_assertion`, `original_source`, `supporting_sources`, `contradictory_sources`, `source_independence`, `evidence_quality` (`primary_archival_verified` | `corroborated_secondary` | `single_secondary` | `circumstantial_inferred` | `unverified_speculative` | `contradicted_or_inaccessible`), `verification_status` (`verified` | `partially_verified` | `unverified` | `disputed` | `refuted`), `confidence_justification`, `remaining_uncertainty`, and `permitted_publication_wording`.

**Central-Claim Ceiling Rule:** The Executive Summary and overall report confidence may never exceed the weakest central claim's evidence ceiling.

## 3. Six-Dimension / Seven-Class Originality Audit

Assess separately across `archival_material`, `published_historical_information`, `historical_interpretation`, `previously_undocumented_relationships`, `independent_rediscovery`, and `new_corroborating_evidence`, plus explicit `what_is_claimed_new`.

Assign exactly one class:
- `VERIFIED_FIRST_PUBLICATION` (requires complete prior-art vectors, zero gaps, verified archive access, AND external peer review)
- `POTENTIALLY_NOVEL` (all vectors complete & zero gaps; only external peer review remains)
- `INDEPENDENT_REDISCOVERY` (credit prior contributors prominently)
- `PREVIOUSLY_DOCUMENTED`
- `NEW_HISTORICAL_INTERPRETATION`
- `NEW_CORROBORATING_EVIDENCE`
- **`NOVELTY_UNVERIFIED`** (**mandatory default** whenever material gaps, unread print/paywalled sources, or unverified archive claims remain)

**Ban on Numerical Originality Probabilities:** Never output `"99% novel"` without a defensible statistical sampling frame.

## 4. Source Lineage Graph (7 Types) & Anti-Double-Counting

Every source in `source_lineage` declares: `original_document` | `digitized_reproduction` | `institutional_catalogue` | `secondary_publication` | `syndicated_article` | `ai_generated_summary` | `internal_research_output`, plus `derived_from` and `physical_collection_id`. Ten syndicated copies of one article equal `N_eff = 1`. Two catalogues pointing to one physical box equal `N_eff = 1`. AI summaries and internal outputs add `0` independent corroboration.

## 5. Mandatory 9-Question Adversarial Historical Review

Record a genuine skeptical objection and status (`resolved` | `narrowed` | `unresolved`) for all nine:
1. `invalidation_evidence` — What would invalidate the claim?
2. `already_documented_risk` — Could this already be documented in an unread venue?
3. `indexing_vs_novelty` — Are we confusing incomplete indexing with novelty?
4. `inaccessible_material_assumptions` — Any unverified offline/paywalled assumptions?
5. `planned_vs_completed_event` — Any planned/announced event stated as completed?
6. `source_independence_challenge` — Are sources genuinely independent?
7. `less_sensational_explanation` — Does a mundane alternative fit?
8. `skeptical_historian_first_challenge` — What would a specialist challenge first?
9. `single_source_withdrawal_impact` — What survives if the strongest source disappears?

Every `unresolved` or `narrowed` objection must include a `visible_in_report_phrase` that actually appears in the report (not hidden in an appendix).

## 6. Orthogonal Heuer ACH & Adjudication Tools

- Declare `proposition_scope` (`technical_correctness`, `authenticity`, `novelty`, or `historical_interpretation`). **Never pit compatible propositions against each other.**
- Include mandatory `null` and `hoax`/`deception` hypotheses.
- Collapse repeated `root_source_id` and `physical_collection_id` entries so one archival box cannot artificially overwhelm the matrix.
- **Láng Confirmability Tiers 1–4** measure technical confirmability only.
- **Pylos Ta 641 Blind Holdout** freezes Split A rules/keys and tests blind on unseen Split B with zero ad-hoc exceptions.
- **`Id: NULL` Masking** strips authority/model cues to neutralize sycophancy.

```bash
uncover scaffold-audit ./case
uncover integrity full-audit --input ./case/audits/publication_manifest.json --report ./case/report_draft.md --case ./case --summary
uncover adjudicate ach --input ./case/audits/ach_case.json --case ./case --summary
uncover adjudicate lang-tier --mechanism homophonic --one-symbol-one-value --external-anchor --holdout-passed --case ./case --summary
uncover adjudicate blind-holdout --input split_a_vs_b.json --min-holdout 0.70 --max-drop 0.15 --seed 42 --case ./case --summary
uncover adjudicate mask-critique --input debate_submissions.json --seed 42 --case ./case --summary
uncover adjudicate claim-triage --input claim_record.json --case ./case --summary
uncover adjudicate publication-gate --manifest ./case/audits/publication_manifest.json --report ./case/report_draft.md --case ./case --summary
```

## 7. Prohibited Language Blocked by `publication-gate`

- Always blocked: `definitively proven`, `exhaustive global search`, unsupported superlatives (`flagship`, `monumental`, `groundbreaking`, `unprecedented`, `bombshell`, etc.).
- Blocked without verified `VERIFIED_FIRST_PUBLICATION`: `world-first`, `first ever`, `previously unknown`, `never before discovered`, `unsolved for X years`.
- Also blocked: unreconciled conflicting dates, planned-as-completed events, unsupported causal leaps (e.g., visual glyph scan claimed as mechanical typewriter slip), and circular "blind key recovery" claims when geometry leaked from a same-folder key sheet.
