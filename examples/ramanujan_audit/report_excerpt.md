# Ramanujan's Powerful-Numbers Formula (`Second Notebook p. 324` & `Lost Notebook p. 258`)

## Executive Summary

Direct visual inspection of both original handwritten facsimiles — **TIFR 1957 Vol. II, PDF p. 328** (`Second Notebook p. 324`) and **Trinity College, Cambridge, `Add. Ms. a.94¹⁸(8)`** (Narosa `Lost Notebook p. 258`) — alongside exact pure-Python enumeration up to $10^{10}$ indicates that Ramanujan's constants `2.1732542` and `-1.458455` (`sqrt(4.723034 x) - cbrt(3.10227 x)`) target **distinct powerful numbers** $P(x)$ rather than multiplicity-weighted pairs $A(x)$.

Both printed editions (Berndt 1994 p. 73; Andrews & Berndt 2013 p. 411) substitute $A(x)$, print `-3.6009377` (= $-\zeta(4/3)$ truncated) for $\zeta(2/3) = -2.4475807\dots$, and Andrews & Berndt (2013, p. 411) printed the radical bars properly while appearing to attribute Berndt's 1994 Entry 20 rewrite (including $O(x^{1/5})$) back to Second Notebook p. 324.

- **Observed:** `2.1732542` matches Ramanujan's Ch. 7 Ex. 3 value `2.6123752 / zeta(3)` (residual $1.12 \times 10^{-8}$), and `-1.458455` matches `(zeta(4/3) - 6) / zeta(2)` to $3.95 \times 10^{-8}$ (unique hit among 37,200 tested forms within $10^{-5}$).
- **Inferred (unverified):** A plausible — *though unverified* — mechanism is evaluating Ch. 7 Entry 13 with $s - 1 = -1/3$ in the pole term and $+(1/3)$ in the regular sum; no surviving scratch sheets confirm this route.
- **Originality & Open Gaps:** Because paywalled *Lost Notebook Part V* Ch. 18 (2018) and print *Notebooks Part V* (1998) remain unread, originality is strictly capped at `NOVELTY_UNVERIFIED`.
- **Prior Art & Attribution:** The asymptotic theorem for distinct powerful numbers was published by **P. T. Bateman and E. Grosswald** (*Illinois J. Math.* 2, 1958, 88–98), and the name and elementary $O(x^{1/6})$ bound were given by **Solomon W. Golomb** (*Amer. Math. Monthly* 77, 1970, 848–855).
