# Showcase 1: Ramanujan's Powerful-Numbers Formula (`Second Notebook p. 324` & `Lost Notebook p. 258`)

- **Lane:** E (Experimental Math) + Stage 1/4/5 (Primary Manuscript Scan & Publication Gate)
- **Technical Verdict:** High confidence (both original handwritten scans inspected + 110-digit checks + exact counts to $10^{10}$)
- **Originality Verdict:** **`NOVELTY_UNVERIFIED`** (paywalled *Lost Notebook Part V* Ch. 18 [2018] and print *Notebooks Part V* [1998] remain unread)

## What Was Uncovered

Modern editions (Berndt 1994 p. 73; Andrews & Berndt 2013 p. 411) dismissed Ramanujan's constants $\sqrt{4.723034\,x} - \sqrt[3]{3.10227\,x}$ as "difficult to interpret" or "incorrect" by comparing them against the **with-multiplicity** count $A(x) = \sum_{m^2 n^3 \le x} 1$, which double-counts numbers like $64 = 8^2 \cdot 1^3 = 1^2 \cdot 4^3$ (+19.55% too high at $x = 10^{10}$).

Running the Uncover workflow revealed:
1. **Distinct powerful numbers $P(x)$:** Ramanujan's constants match the Bateman–Grosswald (1958) distinct asymptotic $\frac{\zeta(3/2)}{\zeta(3)} x^{1/2} + \frac{\zeta(2/3)}{\zeta(2)} x^{1/3}$. His leading constant `2.1732542` matches dividing his own Ch. 7 Ex. 3 value `2.6123752` by $\zeta(3)$ (residual $1.12 \times 10^{-8}$).
2. **Unique numerical match on the second constant:** `-1.458455` deviates from true $\zeta(2/3)/\zeta(2) = -1.48795066\dots$ by 1.98%, and matches $(\zeta(4/3) - 6)/\zeta(2) = -1.458454960531\dots$ to $3.95 \times 10^{-8}$ — the **sole hit in 37,200 tested forms** within $10^{-5}$. (The mental sign-flip mechanism in Ch. 7 Entry 13 is kept strictly labeled as an **unverified inference**.)
3. **19-year editorial typo & confirmed misattribution:** Both 1994 p. 73 and 2013 p. 411 print `-3.6009377` for $\zeta(2/3)$ — actually $-\zeta(4/3) = -3.60093775\dots$ truncated (47.12% off from true $\zeta(2/3) = -2.44758074\dots$). Visual inspection of the TIFR 1957 facsimile of *Second Notebook* p. 324 confirmed **no $O(x^{1/5})$ error term** appears in Ramanujan's manuscript.
4. **Honest `NOVELTY_UNVERIFIED` cap:** Try the runnable audit manifest in [`examples/ramanujan_audit/`](../../examples/ramanujan_audit/README.md) with `uncover adjudicate publication-gate`.
