# Decipherment, Ancient Scripts & Historical Cryptanalysis

Covers Stage 2 feasibility gating (`M06`–`M09`, `M14`) and Lane A execution (`M01`–`M05`, `M10`–`M13`).

## 1. Gelb & Whiting (1975) Typology

Classify every unknown writing artifact **before** picking a method:

- **Type 0 (Script Known, Language Known):** e.g., Sumerian, Akkadian, Egyptian, Greek, Linear B, Classic Maya → deterministic SQLite lookup (`>=50%` coverage) + lemma-rarity gating (`M01`).
- **Type I (Script Unknown, Language Known):** e.g., historical ciphers, Proto-Sinaitic → Shannon unicity check first (`M14`), then algebraic crib elimination (`M11`) + geometry (`M12`) + calibrated solvers (`M10`).
- **Type II (Script Known/Partial, Language Unknown):** e.g., Linear A, Etruscan (partial), Meroitic (partial), Iberian → hybrid `[UNDECIPHERED]` parsing (`M02`) + accounting/calendar/structural tests only.
- **Type III (Script Unknown, Language Unknown):** e.g., Indus Valley, Phaistos Disc, Cypro-Minoan, Rongorongo, Voynich → strictly **zero fabricated phonetic readings**; structural, accounting, and cross-modal analysis only.

## 2. Empirical Feasibility Thresholds (`M06`–`M09`, `M14`)

Always normalize conditional bigram entropy $H(X_t \mid X_{t-1})$ against a sequence-length-preserving shuffled null ($H_{\text{null}}$):

- **Non-Linguistic Control Floor:** Vinča Danube pottery symbols = **`0.58%` drop** (Rank #45/45 in the 45-script, 6,944,030-token benchmark).
- **Genuine Linguistic & Accounting Range:** **`5.5%` – `67.3%` drop** (Sumerian `33.8%`, Egyptian `27.7%`, Proto-Elamite `27.2%`, Classic Maya `25.3%`, Tangut `24.7%`, Inca Khipu `18.8%`).
- **Hard Stops:**
  - `STOP_BELOW_UNICITY`: ciphertext length $N < U = H(K)/D$ OR clean OS dictionary enumeration yields ≥5 competing valid solutions (e.g., Zodiac Z13's 120 two-word English hits; Shugborough's $10^{25.8}$ acrostics). **Halt immediately.**
  - `STOP_NON_LINGUISTIC_SIGNAL`: entropy drop vs. shuffled null `< 2.0%` AND Cramér's V `< 0.15`.
- **Never Flatten Physical Layout (`M07`):** Keep line breaks, margins, columns, and inscription boundaries intact (Voynich `40×` line-end `-m` spike; Phaistos Sign `02` `19/19` initial, $p = 4.13 \times 10^{-13}$).
- **Raw vs. Deduplicated JSD (`M09`):** Always compute both raw-token and type-deduplicated JSD (Cretan Seal-vs-Clay drops `0.227 → 0.128` after removing repeated boilerplate formulas).

```bash
uncover gate cipher --text "AEN⊕8K8M8NAM" --cipher-model homophonic --alphabet-size 26 --case ./case --summary
uncover gate script --input corpus.txt --gelb-type III --draws 1000 --seed 42 --case ./case --summary
uncover gate cross-modal --input grouped_tokens.json --draws 200 --seed 42 --case ./case --summary
```

## 3. Epigraphic & Accounting Protocols (`M01`–`M05`)

- **Deterministic Lookup Before LLM (`M01` + `M02`):** Run `uncover decipher ground` first (`>=50%` coverage). Corpus rarity predicts catastrophic LLM translation failure at $r = -0.97$, and short passages (`<50` tokens) show a hallucination peak. Strip XML/POS tags (`<orig>`, `cvve`/`cvne`) without breaking ATF numerals like `1(u)`. Preserve unread signs as `[UNDECIPHERED:...]`.
- **Join Fragments First:** Run `uncover decipher fragment-join` (3-gram textual overlap) and/or `uncover decipher visual-join` (tear-edge ink-row & line-pitch alignment) before blind lacuna filling.
- **Physical Math First (`M04`, `M05`):** On unread accounting scripts or knotted cords, model physical order (`CORD_ORDINAL`) and audit exact sums first. Use pure integer modulo/LCM arithmetic for Maya/astronomical cycles — state calendar correlation constants explicitly (e.g., GMT `584283` vs `584285`).

```bash
uncover decipher ground --lexicon lex.sqlite --input tablet.atf --min-coverage 0.50 --rare-threshold 5 --case ./case --summary
uncover decipher fragment-join --input fragments.json --ngram 3 --min-shared 2 --case ./case --summary
uncover decipher visual-join --input strips.json --prior-joins catalog.json --max-shift 12 --case ./case --summary
uncover decipher audit-ledger --input khipu_cords.json --system khipu_physical --near-miss 5 --case ./case --summary
uncover decipher verify-calendar --long-count 9.15.10.0.0 --expected-cr "3 Ajaw 3 Mol" --gmt 584283 --cycles 260,365,584 --case ./case --summary
```

## 4. Historical Cryptanalysis & Native Blood Solver (`M10`–`M13`)

1. **Algebraic Elimination First (`M11`):** Rule out periodic Vigenère/Beaufort/Hill/autokey families using exact cribs before spending compute.
2. **2D Geometry & Cross-Key Scans (`M12`):** Inspect grid factorizations (e.g., `14×14`), compass angle opposition, and cross-document key leakage against hypergeometric / Monte Carlo nulls.
3. **Word-Initialism Bayes Factor (`M13`):** On short (`<80` char) uppercase strings, test multi-language word-initialism models + human copying/eye-skip strikeouts before assuming transposition/substitution. Sanity-check cross-entropy against $\log_2 |V|$.
4. **Mandatory Positive Control + Shuffled Null (`M10`):** Never interpret a solver score without first cracking a length-matched synthetic positive control blind and logging `--seed`. Never claim "blind key recovery" if block geometry/width came from a same-folder key sheet. The hill-climbing solver runs directly inside the native LLVM-compiled Blood binary (`uncover decipher calibrated-solve`).

```bash
uncover decipher algebraic-crib --ciphertext "..." --cribs "21:EASTNORTHEAST,63:BERLINCLOCK" --max-period 48 --case ./case --summary
uncover decipher geometry-anomalies --input grid.txt --token-mode space --cols 14 --rare-max 2 --case ./case --summary
uncover decipher initialism-bayes --text "WRGOABABDMLIAOIWTBIMPANETPMLIABOAIAQCITTMTSAMSTGAB" --case ./case --summary
uncover decipher calibrated-solve --input cipher.txt --restarts 16 --steps 2500 --seed 42 --case ./case --summary
```
