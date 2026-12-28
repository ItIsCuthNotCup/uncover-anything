# Showcase 2: Ancient World & Unsolved Ciphers Benchmark (`66,905` Records)

- **Lanes:** A (Scripts, Physical Math & Cryptanalysis) + Stage 2 Feasibility Gate
- **Scope:** `45` writing systems (`6,944,030` tokens), `19` iconic unsolved ciphers, **`0` fabricated translations**, **`0` false cipher cracks**

## Representative Verified Results

| Target | Method | Result | Lesson for `uncover-anything` |
| :--- | :--- | :--- | :--- |
| **Vinča pottery symbols** | `M06` Shuffled-null entropy | **0.58%** drop (#45/45) | Empirical non-linguistic control floor |
| **Proto-Elamite & Inca Khipu** | `M04` Physical-layout sum audit | 36/75 exact clay sums; 24 exact Khipu sums + 20 knot slips | Decode physical math before language |
| **Voynich Manuscript** | `M07` + `M08` | **21×–40×** line-end `-m` spike; $+0.3384$ bits section MI (0/30 nulls) | Never flatten line breaks before analysis |
| **D'Agapeyeff (1939)** | `M12` 2D grid scan (14×14) | 8/8 rarest symbols in Col 14 ($p = 6.425 \times 10^{-11}$) | Check 2D factorizations before brute force |
| **Dorabella (1897)** | `M12` Orientation-Markov | 27/86 (31.4%) exact 180° jumps (0/50,000 shuffles) | Inspect angular/geometric transitions |
| **Somerton Man Code (1948)** | `M13` Initialism Bayes Factor | **337,421×** over English running text; eye-skip strikeout | Test initialisms on short uppercase notes |
| **Zodiac Z13 (1970)** | `M14` Shannon unicity | **120** 2-word (31 strict bijective) English matches | `STOP_BELOW_UNICITY` kills pareidolia |
| **Beale #1 vs. #2** | `M12` Cross-key leak | `abcdefghiijklmmnohpp` ($p = 0.00005$) | Cross-document key reuse exposes hoaxes |
| **Kryptos K4 (1990)** | `M11` Algebraic crib elimination | Eliminated all 2×2/3×3 Hill, 400k Gromark, 253,971 running-key windows | Eliminate impossible families first |
