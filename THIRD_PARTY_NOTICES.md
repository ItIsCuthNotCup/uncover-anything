# Third-Party Notices

`uncover-anything` is licensed under the MIT License (see `LICENSE`) and ships
zero mandatory third-party Python package dependencies. It bundles one public-domain
wordlist asset for offline Stage 2 cipher feasibility gating (M14):

## ENABLE1 English Wordlist (`scripts/engines/data/english_clean.txt.gz`)

- **Origin:** ENABLE (Enhanced North American Benchmark LExicon), Release 1 (ENABLE1),
  compiled by M. Cooper and Alan Beale.
- **License / Status:** Public Domain.
- **Filtering applied:** Lowercase ASCII alphabetic words (`^[a-z]{2,14}$`,
  165,359 entries), gzip-compressed for offline unicity & multi-solution
  enumeration across Linux, macOS, and Windows without relying on `/usr/share/dict/words`.
