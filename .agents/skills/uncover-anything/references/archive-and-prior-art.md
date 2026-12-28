# Live Archive Checks, Prior-Art Auditing & Retrieval Hygiene

Never assume an archive is offline, never treat a failed fetch as proof of absence, and never call zero web hits proof of worldwide novelty.

## 1. Live Archive Accessibility Checks

Before stating any portal, fondo, or catalogue is `"offline"`, `"undigitized"`, or `"not indexed online"`, check it live and log the ISO `YYYY-MM-DD` date:

```bash
uncover check-archive --url "https://arxiv.org" --archive-name "arXiv" --case ./case --summary
```

Status mapping (no paywall, auth, or CAPTCHA bypass ever):
- `200–399` → `retrieval_status: "success"`, `online_status: "online_accessible"`
- `402` → `retrieval_status: "paywalled"`, `online_status: "restricted_or_paywalled"`
- `401`/`403` → `retrieval_status: "blocked"`, `online_status: "restricted_or_paywalled"`
- timeout / DNS / 5xx → `retrieval_status: "timeout"` or `"http_error"`, `online_status: "inaccessible_or_error"`

Whenever `retrieval_status != "success"`, the output sets `failed_retrieval_is_not_negative_evidence: true` — log the gap with `uncover unknown add ./case --category paywall --impact high --summary "..."`.

## 2. Open Prior-Art APIs (`search-prior-art`)

Query five public, no-key APIs directly from the stdlib CLI:

```bash
uncover search-prior-art \
  --query "Ramanujan powerful numbers" \
  --sources arxiv,crossref,openalex,ia,oeis \
  --limit 5 \
  --case ./case --summary
```

- `arxiv` — Atom XML search (`export.arxiv.org`)
- `crossref` — DOI & journal metadata (`api.crossref.org`)
- `openalex` — Open scholarly graph (`api.openalex.org`)
- `ia` — Internet Archive full-catalog search (`archive.org/advancedsearch.php`)
- `oeis` — Online Encyclopedia of Integer Sequences (`oeis.org/search?fmt=json`)

## 3. Six-Vector Prior-Art Audit Checklist

Before leaving `NOVELTY_UNVERIFIED`, audit all six vectors:
1. **Original publication records** (first editions, manuscript facsimiles, errata pages, Wayback snapshots).
2. **Contributor profiles & solved ledgers** (author homepages, project READMEs, issue trackers).
3. **Full Git trees & paginated PRs/issues** — **NEVER** trust GitHub's 1,000-entry-capped `/contents/` endpoint or page-1-only responses; use `git ls-tree -r` or recursive `git/trees/<sha>?recursive=1` and paginate completely.
4. **Related scholarly publications** (including paywalled/print monographs — log unread volumes as `UNK-NNN`).
5. **Alternative spellings, diacritics, languages & catalogue IDs** (e.g., shelfmark variants, exonyms, transliterations, normalized notation).
6. **References inside sibling publications** (check footnotes and neighboring entries in the same corpus/folder).

## 4. Retrieval Hygiene Rules

- An `"open"` or `"unsolved"` catalogue label is **never** proof of novelty (catalogue updates lag behind solved papers/PRs — see the Martínez 1920 regression case).
- Zero hits from a query only means *"0 hits returned by source X for query Q on YYYY-MM-DD"* — state the exact query boundary explicitly.
- Preserve every failed, truncated, timed-out, or paywalled check inside `prior_art_audit.failed_queries` and `unknowns.json`.

---

## Expanded Open Connectors, Recursive GitHub Audits & Viral-Claim Triage (v3.1)

- **Expanded `search-prior-art` sources:** Now supports 9 zero-key open APIs: `arxiv`, `crossref`, `openalex`, `ia`, `oeis`, `wayback` (Wayback Machine CDX), `wikipedia`, `wikidata`, and `europepmc`.
- **Full recursive GitHub repo audit (`check-github-repo`):** Queries `git/trees/<branch>?recursive=1` (avoiding the 1,000-entry `/contents/` truncation trap) plus optional PR/issue search (`--include-prs`), and explicitly logs `tree_truncated` and `prs_and_issues_incomplete`:
  ```bash
  uncover check-github-repo --repo owner/name --query "keyword" --include-prs --case ./case --summary
  ```
- **One-command viral-claim triage (`triage`):** Combines `claim-triage` red-flag classification with live `check-archive` checks and Wayback Machine CDX snapshot lookup:
  ```bash
  uncover triage --claim "AI cracked an ancient script overnight!" --url "https://example.org/post" --case ./case --summary
  ```
