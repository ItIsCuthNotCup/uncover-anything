# Example: Ramanujan Audit & Hard Publication Gate

Run all three Stage 4/5 verification gates locally with zero network calls:

```bash
uncover integrity full-audit \
  --input examples/ramanujan_audit/publication_manifest.json \
  --report examples/ramanujan_audit/report_excerpt.md

uncover adjudicate ach \
  --input examples/ramanujan_audit/ach_case.json

uncover adjudicate publication-gate \
  --manifest examples/ramanujan_audit/publication_manifest.json \
  --report examples/ramanujan_audit/report_excerpt.md
```

Expected verdict: `PASS_PUBLICATION_GATE` with `blocking_violations: []` and `NOVELTY_UNVERIFIED` preserved visibly in the Executive Summary.
