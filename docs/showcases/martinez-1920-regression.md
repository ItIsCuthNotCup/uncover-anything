# Showcase 4: The Martínez 1920 Regression Baseline (Why `uncover-anything` v3.0 Exists)

Early automated discovery pipelines conflated **technical correctness** with **worldwide priority**. When an agent solved a cipher cleanly and saw it still listed as `"open"` in an online catalogue, it prematurely labeled the result a `"world-first"` breakthrough — missing prior attribution already recorded inside an unexamined pull request (`Cyphersolver #11826`, prior attribution via PR `#3164`, 22 Dec 2026; sibling `alvarez1920` `#11827`).

## Six Failure Modes Permanently Blocked by `tests/test_martinez_1920_regression.py`

1. **Compatible-hypothesis conflation in ACH:** Pitting *technically correct* against *previously solved* as mutually exclusive competitors → blocked by `proposition_scope` compatibility guards.
2. **Single-archive splitting:** Splitting multiple items from one archival box into seemingly independent votes → collapsed by `physical_collection_id`.
3. **Treating `"open"` catalogue status or failed API calls as proof of novelty** → blocked by 6-vector prior-art auditing and `failed_retrievals_are_not_negative_evidence`.
4. **Premature priority/superlative wording** (`"world-first"`, `"first ever"`, `"unsolved for 106 years"`, `"definitively proven"`) → hard-blocked by `uncover adjudicate publication-gate`.
5. **Circular `"blind key recovery"` claims** when cipher width or block geometry came from a same-folder key sheet → flagged and blocked.
6. **Burying `unresolved` adversarial objections in an appendix** → blocked unless the exact `visible_in_report_phrase` appears in the report body/Executive Summary.
