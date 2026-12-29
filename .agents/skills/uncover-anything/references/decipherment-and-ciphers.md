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

## 5. v5.0 Historical Cryptanalysis Workbench (`M23`–`M35`)

Built directly from 27 landmark cracked historical codes (Kryptos K1–K3, Enigma I/M3, Lorenz SZ40/42, VENONA, Zodiac Z408/Z340, Mary Queen of Scots, Napoleon 1809, Copiale/Borg, Beale #2, ADFGVX, VIC) and Kryptos K4 exact elimination proofs:

- **First-Move Triage (`M23`–`M24`):** Run `decipher classify` (IC, periodic peak, entropy, double-rate, Playfair/Polybius/ADFGVX/numeric/homophonic signatures) and `decipher kasiski` (Kasiski trigram GCD + Friedman column IC + lag autocorrelation + Lorenz/Tutte first-difference delta IC) before launching any solver.
- **Exact Algebraic Proofs Before Brute Force (`M26`–`M30`):**
  - `decipher quagmire-elim` (`M26`): Disjoint-Set Union over **all $26! \approx 4 \times 10^{26}$ arbitrary substitution alphabets** for Quagmire I, Quagmire II, Vig/Beau/VarBeau & linear-stepped schedules (reproduces K4's exact `P=13` proof natively in `<50 ms`).
  - `decipher autokey-scan` (`M27`): Indicator-invariant (`ALL d = 0..25`) CTAK & PTAK eliminator across 4 tableaux + blind CTAK recovery (closes the non-zero Quagmire indicator blind spot).
  - `decipher modular-tower` (`M28`): Multi-modulus `(C_i + b*i) mod m` & 2-adic tower (`m=2,4,8,16,32`) scanner with English-weighted **frozen-crib blind holdout** (`r4`, `r8`, `r16`) + Phipson–Smyth permutation p-values (reproduces K4 `b=7`, tower `[11,9,8,6,4]`, joint blind holdout `p=0.0040`).
  - `decipher crib-drag` (`M29`): Multi-cipher crib dragger with Enigma no-fixed-point (`C_i != P_i`) filter, Turing–Welchman Bombe closed-loop menu counter & running-key 26×26 bigram scorer.
  - `decipher depth-attack` (`M30`): VENONA/Lorenz/JN-25 multi-message key-reuse ("in-depth") kappa coincidence detector across relative shifts + mod-26 difference stream + crib drag.
- **Classical, Compound & Machine Solvers (`M25`, `M31`–`M35`):**
  - `decipher poly-solve` (`M25`): Multi-language (`en`/`de`/`fr`/`la`) Vigenère/Beaufort/VarBeau/Quagmire III key recovery via chi-square + 26×26 bigram coordinate ascent + `--dict` bundled 165k ENABLE1 keyword sweep (cracks real Kryptos K1 & K2 100%).
  - `decipher transpose-scan` (`M31`): Rail Fence, Period-`k` decimation, Z340 2D Knight's-Move Diagonal (`--score homophonic` bigram-repeat mode!), Kryptos K3 Single/Double Matrix Rotations (cracks K3 100% blind!), and Columnar (`W=2..6` exact + `W=7..10` hill-climb).
  - `decipher homophonic-solve` (`M32`): Tokenized (`char`/`space`/`comma`) multi-language (`en`/`de`/`fr`/`la`) homophonic & nomenclator SA solver (`V > 26`, crib locking, hapax flagging, shuffled null).
  - `decipher book-scan` (`M33`): Beale #2 numeric book cipher decoder (`--one-based 1|0`), running-key corpus scanner, and 5×5 Polybius / 6×6 ADFGVX / VIC checkerboard diagnostics.
  - `decipher enigma-scan` (`M35`): Authentic 3-rotor Wehrmacht Enigma I/M3 (Rotors I–V, UKW-B/C, exact `Q/E/V/J/Z` double-stepping, plugboard) simulator + 17,576-position/triple crib & bigram cracker.
  - `decipher m10-control` (`M34`): Mandatory automated 7-family M10 positive-control certification harness — run before trusting any negative sweep result!

```bash
uncover decipher classify --text "..." --case ./case --summary
uncover decipher kasiski --text "..." --max-period 25 --case ./case --summary
uncover decipher poly-solve --text "..." --alphabet KRYPTOS --dict --case ./case --summary
uncover decipher quagmire-elim --text "..." --cribs "21:EASTNORTHEAST,63:BERLINCLOCK" --max-period 25 --case ./case --summary
uncover decipher autokey-scan --text "..." --cribs "21:EASTNORTHEAST,63:BERLINCLOCK" --alphabet KRYPTOS --max-lag 20 --case ./case --summary
uncover decipher modular-tower --text "..." --cribs "21:EASTNORTHEAST,63:BERLINCLOCK" --draws 1000 --seed 42 --case ./case --summary
uncover decipher crib-drag --text "..." --crib "WEATHERREPORT" --case ./case --summary
uncover decipher depth-attack --c1 "..." --c2 "..." --max-shift 30 --crib "SECRET" --case ./case --summary
uncover decipher transpose-scan --text "..." --families all --score english --case ./case --summary
uncover decipher homophonic-solve --input cipher.txt --token-mode space --lang fr --restarts 12 --seed 42 --case ./case --summary
uncover decipher book-scan --mode book --corpus declaration.txt --text "115, 73, 24" --case ./case --summary
uncover decipher enigma-scan --text "..." --rotors 2-4-1 --reflector B --crib "WEATHERREPORT" --crib-pos 0 --case ./case --summary
uncover decipher m10-control --family all --length 180 --seed 42 --case ./case --summary
```

## 6. v6.0 Hybrid, Masked, Progressive, MITM, Stateful Stream, Fractionated & Mechanical Machine Suite (`M38`–`M43`)

Distilled directly from **Kryptos K4 Waves 7–13** (`>10³²` effective keys including exact semi-arbitrary `26!` Quagmire IV, `918B` Wheatstone Disc pairs, `61M` MITM non-commutative double-poly checks, `2.68M`-letter Howard Carter Vols. 1–3 + Griffith Diaries corpus, and `13/13` M10 positive controls):

- **`decipher null-shift` (`M38`):** Arbitrary inter-crib null-insertion masking (`d2 = 0..max_nulls`) across `AZ`/`KA` Vig/Beau/VarBeau + exact arbitrary-`26!` Q1/Q2 DSU + 26-trigger Interrupted-Key (`3` reset styles × segment-progressive `S = 0..25`).
- **`decipher progressive-scan` (`M39`):** Progressive-Key (`K[(i+off)%P] + S*floor((i+off)/B)`) across `AZ`/`KA` + exact `26!` Q1 DSU + authentic **Phillips 8-Square** 5×5 Polybius transform with automatic `26/26` distinct-letter exclusion gate.
- **`decipher mitm-hybrid` (`M40`):** Meet-in-the-Middle 2-system compound cipher peeler — peels Layer-2 keywords (`--keywords` or `--dict` bundled 165k wordlist) against: (a) non-commutative opposite-alphabet arbitrary `P = 2..14`, (b) exact **Hill 2×2** & **Affine-Hill 2×2** (`C = M*P + b mod 26`), (c) indicator-invariant **CTAK** (`L = 1..14, ALL d = 0..25`), and (d) **Exact Semi-Arbitrary `26!` Quagmire IV** (`fixed keyed Ac × ALL 4×10²⁶ arbitrary Ap`).
- **`decipher stream-scan` (`M41`):** **CBC/CFB Chained Periodic** (`AZ`/`KA` + exact `26!` DSU), **1st-Order Integrated Periodic Wheel-Stepping** (`k_i = k_{i-1} + S[i%P]`), **2-Adic & General Mod-M LCG** (`M ∈ {16, 26, 32}`, arbitrary-`26!` bijection), and **Double Autokey** (`CTAK/PTAK → CTAK`, all `d1, d2 = 0..25`).
- **`decipher fractionate-scan` (`M42`):** **Slidefair** exact pair invariant, **Seriated Playfair** fixed-point impossibility gate, **Authentic Portax** (`26/26` compatible), **Conjugated Matrix Bifid** (`S1 ≠ S2`, encrypt/decrypt/crib-check), and **26-Letter `2×13` Rectangular Bifid**.
- **`decipher machine-scan` (`M43`):** **Wheatstone Cipher Disc** (`27/26` adjacent-step algebraic invariant), **Authentic Hagelin M-209** (`6`-wheel `26/25/23/21/19/17` + `27`-bar lug cage), **US Army M-94 / Jefferson Cylinder** fixed-point impossibility gate, **Non-Reflecting 2-Rotor Stepping Machine** (fixed points allowed!), and **Authentic Byrne Chaocipher (1918)** self-permuting L/R wheels.

```bash
uncover decipher null-shift --text "..." --cribs "21:EASTNORTHEAST,63:BERLINCLOCK" --max-nulls 29 --case ./case --summary
uncover decipher progressive-scan --text "..." --cribs "21:EASTNORTHEAST,63:BERLINCLOCK" --case ./case --summary
uncover decipher mitm-hybrid --text "..." --cribs "21:EASTNORTHEAST,63:BERLINCLOCK" --mode all --dict --case ./case --summary
uncover decipher stream-scan --text "..." --cribs "21:EASTNORTHEAST,63:BERLINCLOCK" --case ./case --summary
uncover decipher fractionate-scan --text "..." --cribs "21:EASTNORTHEAST,63:BERLINCLOCK" --case ./case --summary
uncover decipher machine-scan --text "..." --cribs "21:EASTNORTHEAST,63:BERLINCLOCK" --machine all --case ./case --summary
uncover decipher m10-control --family all --length 180 --seed 42 --case ./case --summary
```

