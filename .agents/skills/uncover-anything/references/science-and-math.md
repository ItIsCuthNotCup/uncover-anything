# Scientific Archive Mining & Experimental Math / Lean 4 Verification

Covers Lane D (multi-epoch scientific archive anomaly auditing) and Lane E (experimental math, historical math notebooks, counterexample hunting, and zero-trust Lean 4 proof audits).

## 1. Scientific Archive Mining — Five Mandatory Falsification Checks (Lane D)

Open archival repositories include MAST (`HST`/`JWST`/`GALEX`/`TESS`), `HSC v3`, `Gaia DR3/DR4`, `Spitzer`/`IRSA`, `ATLAS`, `ZTF/ALeRCE`, `DECam`/`NOIRLab`, `VLASS`, `Chandra CSC 2.1`, `NCBI/GenBank`, `PDB`, `GBIF`, `USGS`, `NOAA`, `Materials Project`, and `Zenodo`.

Before calling any transient, fade, or anomaly real:
1. **Detector & Sentinel Pitfall Screening:** Reject `EARTH-CALIB`, `PHOTFLAM=0`, `CHIP_GAP`, `SUBARRAY_MISS`, `SATURATED`, `BLEED_TRAIL`, and sentinel placeholders (`29.999`, `-99`). Retain signed non-detection fluxes and quote conservative `$3\sigma$` lower bounds.
2. **Matched Control-Position Systematics:** Place $M \ge 30$ matched control apertures along diffraction spikes or similar backgrounds across epochs. Detect roll-locked repeating artifacts ($r \ge 0.35$) and inflate error bars empirically.
3. **Bidirectional Peer Field Census:** Count both `bright → faint` AND `faint → bright` across color/brightness-matched peers; reject proper-motion-shifted foreground stars (`3–4″` radius).
4. **Dense Trial-Period Sweep:** Search `100–8,000 d` windows to falsify sparse sampling of ordinary pulsations.
5. **Physical Conservation / Energy Balance:** Test Planck blackbody mid-IR energy conservation against closed spherical dust shells (and multi-wavelength radio/X-ray bounds) before claiming collapse or novel physics.

```bash
uncover science fade-screen --input epochs.json --case ./case --summary
uncover science control-positions --input spike_controls.json --case ./case --summary
uncover science field-census --input field_sources.json --case ./case --summary
uncover science period-sweep --input lightcurve.json --p-min 100 --p-max 5000 --n-periods 400 --case ./case --summary
uncover science dust-energy-balance --input miri_sed.json --case ./case --summary
```

Always check SIMBAD, NED, TNS, ATel, ADS, arXiv, and survey errata before claiming novelty — default to `NOVELTY_UNVERIFIED` on any unresolved gap.

## 2. Experimental Math & Lean 4 Epistemic Tiers (Lane E)

Never conflate these four tiers:
1. **`REFUTED_BY_EXACT_COUNTEREXAMPLE`:** One verified counterexample permanently disproves a universal conjecture. Always hunt counterexamples **before** attempting a proof.
2. **`CONJECTURE_NUMERICAL_ONLY`:** Matches to 60–80 digits OR passes an LLL integer-relation **blind digit holdout** (fit on Split A `~22` digits → holds blind across `>=15` unseen extra digits on Split B `60+` digits). Strongly suggestive, **never** a proof.
3. **`FAILED_INCOMPLETE_OR_AXIOM_TAINTED`:** Any Lean 4 file containing `sorry`, `admit`, custom unproved `axiom`, `opaque`, `unsafe`, `implemented_by`, or `native_decide` is **not** a valid machine proof.
4. **`MACHINE_VERIFIED_BY_LEAN_KERNEL`:** Passes static integrity audit with 0 red flags, compiles cleanly under `lean` / `lake build`, AND its theorem statement faithfully encodes the intended conjecture (inspect for vacuous hypotheses or degenerate definitions).

```bash
uncover math hunt-counterexample --conjecture ramanujan_tau_mod691 --n-max 60 --case ./case --summary
uncover math verify-identity --input identity.json --case ./case --summary
uncover math lll-relation --input basis_constants.json --case ./case --summary
uncover math audit-lean --input proof_dir_or_file.lean --case ./case --summary
```
(Add `--run-kernel` to `audit-lean` when `lean`/`lake` are installed — check `uncover doctor`.)

## 3. Historical Math Notebooks & Priority Discipline

When auditing Ramanujan notebooks, historical manuscripts, or viral AI proof claims:
- Check primary editions (Berndt *Ramanujan's Notebooks*, Andrews–Berndt *Lost Notebook*), OEIS, MathSciNet/zbMATH, arXiv, and Mathlib/Lean Zulip across alternative notations.
- Mathematical correctness proves **technical validity only** — never historical priority or external recognition. Route every candidate finding through **`uncover integrity full-audit`** and **`uncover adjudicate publication-gate`**.

---

## Arbitrary-Precision Safe Expression Evaluator (v3.1)

- **`math eval`:** Safe AST-based arbitrary-precision `Decimal` evaluator (10–100 digits, zero `eval()`) supporting `pi`, `e`, `phi`, `sqrt`, `cbrt`, `ln`, `log10`, `exp`, `sin`, `cos`, `tan`, `factorial`, `gamma(z)`, and Borwein Chebyshev-accelerated Riemann `zeta(s)` with functional-equation analytic continuation for `s <= 0`:
  ```bash
  uncover math eval --expr "zeta(3/2)/zeta(3)" --digits 50 --case ./case --summary
  uncover math eval --expr "zeta(2)" --compare "pi**2/6" --digits 50
  ```
  Remember: high-precision numerical agreement is strictly `NUMERICALLY_CONSISTENT`, never a formal proof.
