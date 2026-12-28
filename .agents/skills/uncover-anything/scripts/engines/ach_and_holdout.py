#!/usr/bin/env python3
"""
ach_and_holdout.py — Epistemic Adjudication, Publication Gate, Novelty Taxonomy,
Evidence Integrity & Blind Holdout Engine:
  - `ach`: Heuer's Analysis of Competing Hypotheses (ODNI ICD 203), mandatory NULL +
           HOAX/DECEPTION hypotheses, Orthogonal Proposition-Scope & Mutual-Exclusivity
           Guard (blocking conflation of logically compatible propositions such as
           technical correctness vs. prior discovery), Root-Source Independence
           Deduplication, automatic Diagnosticity weighting, ascending Inconsistency
           ranking, and single-evidence Pre-Mortem fragility audit.
  - `publication-gate`: Hard pre-publication firewall enforcing:
           (1) Independent 6-axis assessment (authenticity, technical_correctness,
               historical_accuracy, novelty, independent_discovery, historical_significance)
           (2) Explicit 6-class Novelty Taxonomy (VERIFIED_FIRST_PUBLICATION,
               POTENTIALLY_NOVEL, INDEPENDENT_REDISCOVERY, PREVIOUSLY_DOCUMENTED,
               NOVEL_INTERPRETATION_OF_KNOWN_MATERIAL, NOVELTY_UNVERIFIED)
           (3) Mandatory 6-vector prior-art & attribution audit (open catalogue status
               alone is explicitly insufficient; API truncation / failed searches block
               priority claims)
           (4) Hard block on prohibited priority/certainty language ("world-first",
               "first ever", "previously unknown", "never before discovered",
               "unsolved for X years", "definitively proven", "exhaustive global search")
           (5) Per-claim Evidence Integrity Ledger (source, retrieval_date,
               verification_status, epistemic_type, contradictory_evidence)
           (6) Confidence-Inflation Firewall (internal stats != external recognition)
           (7) Historical Fact-Checking & Documentary-vs-Speculative-Intent Gate
  - `lang-tier`: Benedek Lang (HistoCrypt 2025) Confirmability Tiers 1-4 pseudo-cryptology
           grader (strictly scoped to technical confirmability, never novelty).
  - `blind-holdout`: "The Pylos Ta 641 Test" — validates frozen Split A rules/keys/lexicons
           blind on unseen Split B records with logged --seed and automatic downgrade on
           degradation or ad-hoc exceptions.
  - `mask-critique`: Strips model/user/expert authority cues into neutral questions and
           identity-masked `Id: NULL` shuffled debate packets to neutralize RLHF sycophancy.
  - `claim-triage`: Primary-artifact, physical-information-channel & binomial chance gate.

Zero mandatory external dependencies (pure Python 3.10+ stdlib).
"""

import argparse
import collections
import json
import math
import random
import re
import sys
from pathlib import Path

# Load sibling `historical_integrity` engine (same directory first, relative fallback)
for _cand in (
    Path(__file__).resolve().parent,
    Path(__file__).resolve().parents[2] / "historical-research-integrity" / "scripts",
):
    if (_cand / "historical_integrity.py").exists() and str(_cand) not in sys.path:
        sys.path.insert(0, str(_cand))
        break

import historical_integrity as hi  # noqa: E402


# ---------------------------------------------------------------------------
# Shared Constants: 6 Axes, 7 Novelty Classes, Prohibited Language, Intent Cues
# ---------------------------------------------------------------------------

REQUIRED_SIX_AXES = [
    "authenticity",
    "technical_correctness",
    "historical_accuracy",
    "novelty",
    "independent_discovery",
    "historical_significance",
]

ALLOWED_NOVELTY_CLASSES = [
    "VERIFIED_FIRST_PUBLICATION",
    "POTENTIALLY_NOVEL",
    "INDEPENDENT_REDISCOVERY",
    "PREVIOUSLY_DOCUMENTED",
    "NEW_HISTORICAL_INTERPRETATION",
    "NEW_CORROBORATING_EVIDENCE",
    "NOVELTY_UNVERIFIED",
]

LEGACY_NOVELTY_ALIASES = {
    "NOVEL_INTERPRETATION_OF_KNOWN_MATERIAL": "NEW_HISTORICAL_INTERPRETATION",
}

REQUIRED_PRIOR_ART_VECTORS = [
    "original_publication_records",
    "contributor_profiles_and_ledgers",
    "publication_dates_and_revision_histories",
    "related_scholarly_publications",
    "alternative_names_languages_spellings_and_ids",
    "references_within_related_publications",
]

ALLOWED_VERIFICATION_STATUSES = {
    "verified",
    "partially_verified",
    "unverified",
    "disputed",
    "refuted",
}

ALLOWED_EPISTEMIC_TYPES = {"observed", "inferred", "speculative"}

# Phrases that are ALWAYS prohibited in research prose (absolute certainty / impossible exhaustiveness)
ALWAYS_PROHIBITED_PHRASES = [
    ("definitively_proven", re.compile(r"\bdefinitively\s+prov(?:en|ed)\b", re.IGNORECASE)),
    (
        "exhaustive_global_search",
        re.compile(r"\bexhaustive\s+(?:global\s+|web\s+|worldwide\s+)?search(?:es|ing)?\b", re.IGNORECASE),
    ),
]

# Priority phrases prohibited unless VERIFIED_FIRST_PUBLICATION + independent external verification + complete 6-vector prior-art audit
PRIORITY_PROHIBITED_PHRASES = [
    ("world_first", re.compile(r"\bworld[\s\-]+first\b", re.IGNORECASE)),
    ("first_ever", re.compile(r"\bfirst[\s\-]+ever\b", re.IGNORECASE)),
    (
        "first_time_in_years",
        re.compile(r"\bfor\s+the\s+first\s+time\s+in\s+\d+\+?\s+years\b", re.IGNORECASE),
    ),
    ("previously_unknown", re.compile(r"\bpreviously[\s\-]+unknown\b", re.IGNORECASE)),
    (
        "never_before_discovered",
        re.compile(
            r"\bnever[\s\-]+before[\s\-]+(?:discovered|deciphered|translated|read|seen|solved|cracked)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "unsolved_for_x_years",
        re.compile(r"\bunsolved\s+for\s+\d+\+?\s+years\b", re.IGNORECASE),
    ),
]

# Unhedged speculative intent/motivation phrasing that must not be stated as documentary fact
SPECULATIVE_INTENT_PATTERNS = [
    ("unhedged_fear_or_daring", re.compile(r"\b(?:never\s+dared|feared\s+(?:telling|reporting)|afraid\s+to\s+tell)\b", re.IGNORECASE)),
    (
        "unhedged_deliberate_concealment",
        re.compile(
            r"\b(?:critical\s+tactical\s+omission|deliberately\s+(?:hid|withheld|omitted|concealed)|intentionally\s+(?:hid|withheld|omitted|concealed)|secretly\s+withheld)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "unhedged_private_backchannel_motive",
        re.compile(
            r"\b(?:private\s+back[\s\-]?channel|exposes\s+a\s+critical\s+(?:tactical\s+)?omission|kept\s+hidden\s+from\s+(?:his|her|their)\s+(?:commander|superior|general))\b",
            re.IGNORECASE,
        ),
    ),
]

# Patterns indicating internal technical/statistical ratings being conflated with novelty or scholarly certification
TECHNICAL_METRICS_TERMS = re.compile(
    r"\b(?:z[\s\-]?score|z\s*=\s*[\+\-]?\d|p\s*<\s*0\.\d+|sigma|σ|holdout|pylos|icd[\s\-]?203|l[aá]ng\s+tier|friedman|unicity|chi[\s\-]?square|quadgram|monte\s+carlo|reproducib)\b",
    re.IGNORECASE,
)

CONFIDENCE_INFLATION_PATTERNS = [
    (
        "internal_metric_as_novelty_or_certification",
        re.compile(
            r"\b(?:verified\s+world[\s\-]+first|certified\s+(?:world[\s\-]+first|discovery|breakthrough)|proves?\s+(?:worldwide\s+)?(?:novelty|originality|priority)|scholarly\s+certification)\b",
            re.IGNORECASE,
        ),
    ),
]

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# ---------------------------------------------------------------------------
# Subcommand 1: HEUER ACH MATRIX + COMPATIBILITY GUARD + ROOT-SOURCE + PRE-MORTEM
# ---------------------------------------------------------------------------

PENALTY_MAP = {"II": 2.0, "I": 1.0, "N": 0.0, "C": 0.0, "CC": 0.0}

PRIOR_ART_HYP_RE = re.compile(
    r"\b(?:prior|already\s+(?:deciphered|solved|published|translated|known|discovered)|previously\s+(?:deciphered|solved|published|translated|documented|discovered)|rediscover|existing\s+(?:solution|decipherment|translation)|earlier\s+(?:solution|decipherment|publication))\b",
    re.IGNORECASE,
)
CORRECTNESS_HYP_RE = re.compile(
    r"\b(?:genuine|true|correct|valid|authentic|decipherment|solution|reading|key|plaintext|cipher)\b",
    re.IGNORECASE,
)
NOVELTY_BUNDLED_RE = re.compile(
    r"\b(?:novel|world[\s\-]+first|first[\s\-]+ever|unsolved|original|previously\s+untranslated)\b",
    re.IGNORECASE,
)


def compute_diagnosticity(ratings: dict[str, str]) -> float:
    """
    High diagnosticity (1.0) ONLY when evidence differentiates hypotheses (at least one C/CC
    and at least one I/II). Low diagnosticity (0.2) when consistent with most or all.
    """
    vals = [v.upper() for v in ratings.values()]
    has_inc = any(v in ("I", "II") for v in vals)
    has_con = any(v in ("C", "CC") for v in vals)
    if has_inc and has_con:
        return 1.0
    if has_inc:
        return 0.7
    if has_con:
        return 0.2
    return 0.0


def score_ach_matrix(hyp_ids: list[str], evidence_items: list[dict]) -> dict[str, float]:
    totals = {h: 0.0 for h in hyp_ids}
    for ev in evidence_items:
        w = ev["effective_weight"]
        for h in hyp_ids:
            code = str(ev["ratings"].get(h, "N")).upper()
            totals[h] += w * PENALTY_MAP.get(code, 0.0)
    return totals


def detect_compatible_hypothesis_conflation(hyps: list[dict]) -> list[str]:
    """
    Detects when logically compatible propositions (e.g., technical correctness and prior
    discovery/publication) are erroneously placed as mutually exclusive hypotheses inside
    the same ACH matrix.
    """
    issues = []

    # 1. Explicit axis mismatch among hypotheses
    explicit_axes = {
        str(h.get("axis", "")).strip().lower()
        for h in hyps
        if str(h.get("axis", "")).strip()
    }
    if len(explicit_axes) > 1:
        issues.append(
            f"COMPATIBLE_HYPOTHESES_CONFLATED: Multiple distinct assessment axes mixed in one ACH matrix "
            f"({sorted(explicit_axes)}). Assess authenticity, technical_correctness, novelty, and "
            f"historical_accuracy in separate orthogonal propositions."
        )

    # 2. Semantic conflation: a correctness/authenticity hypothesis pitted against a prior-art hypothesis
    prior_art_hyps = []
    correctness_hyps = []
    bundled_novel_correct_hyps = []

    for h in hyps:
        hid = str(h.get("id", ""))
        label = str(h.get("label", ""))
        role = str(h.get("role", "")).lower()
        combined = f"{hid} {label}"

        if PRIOR_ART_HYP_RE.search(combined):
            prior_art_hyps.append(hid)
        elif role not in ("null", "coincidence", "contrarian", "deception", "hoax", "forgery", "denial"):
            if CORRECTNESS_HYP_RE.search(combined):
                correctness_hyps.append(hid)
                if NOVELTY_BUNDLED_RE.search(combined):
                    bundled_novel_correct_hyps.append(hid)

    if prior_art_hyps and correctness_hyps:
        issues.append(
            f"COMPATIBLE_HYPOTHESES_CONFLATED: Technical correctness/authenticity hypothesis "
            f"({correctness_hyps}) is pitted against prior-discovery/prior-art hypothesis "
            f"({prior_art_hyps}) as if mutually exclusive. A finding can simultaneously be "
            f"technically correct, previously discovered, independently reproduced, and "
            f"historically significant. Split technical validity and novelty/priority into "
            f"separate orthogonal evaluations."
        )
    elif bundled_novel_correct_hyps:
        issues.append(
            f"COMPOUND_HYPOTHESIS_BUNDLING: Hypothesis {bundled_novel_correct_hyps} bundles "
            f"technical correctness together with novelty/priority in a single proposition. "
            f"Separate technical correctness from novelty so evidence for one cannot inflate the other."
        )

    return issues


def cmd_ach(args) -> dict:
    """
    Input JSON:
    {
      "case_title": "...",
      "proposition_scope": "technical_correctness" | "authenticity" | "novelty_and_priority" | "historical_interpretation",
      "hypotheses": [
        {"id": "H1", "label": "...", "role": "primary", "axis": "technical_correctness"},
        {"id": "H_NULL", "label": "Coincidence / unrelated", "role": "null", "axis": "technical_correctness"},
        {"id": "H_HOAX", "label": "Forgery / deception / hoax", "role": "deception", "axis": "technical_correctness"}
      ],
      "evidence": [
        {
          "id": "E1", "description": "...", "root_source_id": "SRC_01",
          "credibility": 0.9, "ratings": {"H1": "C", "H_NULL": "II", "H_HOAX": "I"}
        }
      ],
      "key_assumptions": ["..."]
    }
    """
    doc = json.loads(Path(args.input).read_text(encoding="utf-8"))
    hyps = doc.get("hypotheses", [])
    raw_ev = doc.get("evidence", [])
    hyp_ids = [h["id"] for h in hyps]
    roles = {str(h.get("role", "")).lower() for h in hyps}
    proposition_scope = str(doc.get("proposition_scope", "")).strip()

    structural_warnings = []
    advisories = []

    if not proposition_scope:
        advisories.append(
            "UNSPECIFIED_PROPOSITION_SCOPE: Declare 'proposition_scope' (e.g., authenticity, "
            "technical_correctness, novelty_and_priority, historical_accuracy) so confidence "
            "cannot leak across orthogonal dimensions."
        )

    has_null = any(r in ("null", "coincidence", "contrarian") for r in roles)
    has_deception = any(r in ("deception", "hoax", "forgery", "denial") for r in roles)
    if not has_null:
        structural_warnings.append("MISSING_NULL_HYPOTHESIS: Heuer ACH requires an explicit coincidence/null hypothesis.")
    if not has_deception:
        structural_warnings.append("MISSING_DECEPTION_HYPOTHESIS: Heuer ACH requires an explicit hoax/denial-and-deception hypothesis.")

    # Mutual-Exclusivity / Compatibility Guard (prevents conflating correctness & prior discovery)
    conflation_issues = detect_compatible_hypothesis_conflation(hyps)
    structural_warnings.extend(conflation_issues)

    # Root-Source Independence Audit (v3.0): resolve via optional source_lineage DAG,
    # collapse shared physical_collection_id, AND detect artificial splitting of one archival item.
    lineage_map: dict[str, list[str]] = {}
    if isinstance(doc.get("source_lineage"), list) and doc["source_lineage"]:
        lin_audit = hi.audit_source_lineage(doc["source_lineage"])
        lineage_map = lin_audit.get("source_to_roots", {})

    # Detect suspicious same-archive prefix splitting (e.g., UNM_FAPECFT_519_P13_PASSAGE1/2/SCAN/P07)
    prefix_buckets: dict[str, set[str]] = collections.defaultdict(set)
    for idx, ev in enumerate(raw_ev):
        raw_root = str(ev.get("root_source_id") or ev.get("id") or f"E{idx}")
        parts = re.split(r"[_\-/:]+", raw_root)
        if len(parts) >= 3:
            prefix_buckets["_".join(parts[:3]).upper()].add(raw_root)

    split_archive_prefixes = {
        pref: sorted(roots) for pref, roots in prefix_buckets.items() if len(roots) >= 3
    }
    if split_archive_prefixes and not doc.get("independent_archival_origins_verified", False):
        advisories.append(
            f"POTENTIAL_SINGLE_ARCHIVE_SPLITTING: {split_archive_prefixes} appear to split one "
            "archival folder/document into multiple root_source_id values. Collapsing to canonical "
            "physical collection root unless independent origins are explicitly verified."
        )

    by_root = collections.defaultdict(list)
    for idx, ev in enumerate(raw_ev):
        raw_root = str(ev.get("root_source_id") or ev.get("id") or f"E{idx}")
        phys_col = str(ev.get("physical_collection_id", "")).strip()
        if phys_col:
            root = f"COLLECTION:{phys_col}"
        elif raw_root in lineage_map and lineage_map[raw_root]:
            root = "+".join(lineage_map[raw_root])
        else:
            parts = re.split(r"[_\-/:]+", raw_root)
            pref = "_".join(parts[:3]).upper() if len(parts) >= 3 else ""
            if pref in split_archive_prefixes and not doc.get("independent_archival_origins_verified", False):
                root = f"COLLAPSED_ARCHIVE:{pref}"
            else:
                root = raw_root
        by_root[root].append(ev)

    dedup_evidence = []
    collapsed_duplicates = []
    for root, group in by_root.items():
        if len(group) > 1:
            collapsed_duplicates.append({
                "root_source_id": root,
                "raw_citations": len(group),
                "collapsed_weight_count": 1,
                "collapsed_ids": [g.get("id") for g in group],
            })
        rep = max(group, key=lambda g: float(g.get("credibility", 1.0)))
        diag = compute_diagnosticity(rep.get("ratings", {}))
        cred = max(0.1, min(1.0, float(rep.get("credibility", 1.0))))
        dedup_evidence.append({
            "id": rep.get("id"),
            "root_source_id": root,
            "description": rep.get("description", ""),
            "credibility": cred,
            "diagnosticity": diag,
            "effective_weight": round(diag * cred, 4),
            "ratings": rep.get("ratings", {}),
        })

    scores = score_ach_matrix(hyp_ids, dedup_evidence)
    ranked = sorted(
        [
            {
                "id": h["id"],
                "label": h.get("label", h["id"]),
                "role": h.get("role", "candidate"),
                "axis": h.get("axis", proposition_scope or "unspecified"),
                "weighted_inconsistency_score": round(scores[h["id"]], 4),
                "inconsistent_evidence_count": sum(
                    1 for ev in dedup_evidence if str(ev["ratings"].get(h["id"], "N")).upper() in ("I", "II")
                ),
            }
            for h in hyps
        ],
        key=lambda x: (x["weighted_inconsistency_score"], x["inconsistent_evidence_count"]),
    )

    # Single-evidence Pre-Mortem sensitivity check: does dropping 1 root source flip the winner?
    single_thread_vulnerabilities = []
    if len(ranked) >= 2:
        leader_id = ranked[0]["id"]
        for i, ev in enumerate(dedup_evidence):
            subset = dedup_evidence[:i] + dedup_evidence[i + 1 :]
            sub_scores = score_ach_matrix(hyp_ids, subset)
            sub_leader = min(hyp_ids, key=lambda hid: sub_scores[hid])
            if sub_leader != leader_id:
                single_thread_vulnerabilities.append({
                    "critical_evidence_id": ev["id"],
                    "root_source_id": ev["root_source_id"],
                    "leader_flips_to": sub_leader,
                })

    # ODNI ICD 203 Confidence Rating (strictly scoped to proposition_scope)
    margin = (ranked[1]["weighted_inconsistency_score"] - ranked[0]["weighted_inconsistency_score"]) if len(ranked) >= 2 else 0.0
    if structural_warnings:
        icd_confidence = "BLOCKED_INCOMPLETE_ACH_DESIGN"
    elif margin >= 2.5 and not single_thread_vulnerabilities and ranked[0]["weighted_inconsistency_score"] <= 0.5:
        icd_confidence = "HIGH_CONFIDENCE (ICD 203)"
    elif margin >= 1.2 and ranked[0]["weighted_inconsistency_score"] <= 1.5:
        icd_confidence = "MODERATE_CONFIDENCE (ICD 203)"
    else:
        icd_confidence = "LOW_CONFIDENCE_OR_INSUFFICIENT_SEPARATION (ICD 203)"

    return {
        "mode": "heuer_ach_matrix",
        "case_title": doc.get("case_title", "Untitled Case"),
        "proposition_scope": proposition_scope or "unspecified",
        "icd_203_confidence": icd_confidence,
        "confidence_scope_disclaimer": (
            "Internal ODNI ICD 203 rating applies ONLY to the declared proposition_scope of this "
            "matrix. It does NOT certify historical originality, worldwide novelty, or independent "
            "scholarly recognition."
        ),
        "required_orthogonal_axes": REQUIRED_SIX_AXES,
        "structural_warnings": structural_warnings,
        "advisories": advisories,
        "raw_evidence_items": len(raw_ev),
        "independent_root_sources": len(dedup_evidence),
        "collapsed_volume_bias_duplicates": collapsed_duplicates,
        "ranking_ascending_inconsistency": ranked,
        "separation_margin_top2": round(margin, 4),
        "premortem_single_thread_vulnerabilities": single_thread_vulnerabilities,
        "key_assumptions_recorded": doc.get("key_assumptions", []),
    }


# ---------------------------------------------------------------------------
# Subcommand 2: BENEDEK LANG (2025) CONFIRMABILITY TIERS 1-4
# ---------------------------------------------------------------------------

def cmd_lang_tier(args) -> dict:
    mech = args.mechanism
    one_to_one = args.one_symbol_one_value
    ext_anchor = args.external_anchor
    holdout_ok = args.holdout_passed

    if mech in ("monoalphabetic", "polyalphabetic"):
        tier, label = 1, "Tier 1: High / Definitive"
        risk = "Very Low"
        verdict = "CONFIRMABLE_IF_HOLDOUT_PASSES" if (one_to_one and holdout_ok) else "REQUIRES_HOLDOUT_VERIFICATION"
    elif mech in ("homophonic", "nomenclator", "known_script_lexicon"):
        tier, label = 2, "Tier 2: Moderate / Gradual"
        risk = "Moderate"
        verdict = "CONFIRMABLE_WITH_ARCHIVAL_CORROBORATION" if (ext_anchor and holdout_ok) else "PROVISIONAL_SEPARATE_TENTATIVE_CODES"
    elif mech in ("transposition", "skip_code"):
        tier, label = 3, "Tier 3: High Misuse Risk"
        risk = "High"
        verdict = "CONFIRMABLE_ONLY_VIA_SIMPLE_MECHANICAL_ROUTE" if (holdout_ok and one_to_one) else "REJECT_PSEUDO_CRYPTOLOGY_RISK"
    else:
        tier, label = 4, "Tier 4: Circular / Unfalsifiable"
        risk = "Extreme"
        verdict = (
            "PROVISIONAL_ONLY_WITH_TIGHT_EXTERNAL_ANCHORS"
            if (one_to_one and ext_anchor and holdout_ok)
            else "REJECT_UNFALSIFIABLE_PSEUDO_DECIPHERMENT"
        )

    return {
        "mode": "lang_confirmability_tier",
        "mechanism": mech,
        "confirmability_tier": tier,
        "tier_label": label,
        "pseudo_solution_risk": risk,
        "one_symbol_one_value_enforced": one_to_one,
        "external_anchor_present": ext_anchor,
        "blind_holdout_passed": holdout_ok,
        "verdict": verdict,
        "scope_disclaimer": (
            "Measures technical confirmability / pseudo-cryptology risk ONLY. "
            "Does NOT establish historical originality, priority, or external scholarly recognition."
        ),
    }


# ---------------------------------------------------------------------------
# Subcommand 3: THE PYLOS TA 641 BLIND HOLDOUT TEST
# ---------------------------------------------------------------------------

def cmd_blind_holdout(args) -> dict:
    doc = json.loads(Path(args.input).read_text(encoding="utf-8"))
    dev = doc.get("dev_split_a", [])
    hold = doc.get("holdout_split_b", [])
    exceptions = int(doc.get("ad_hoc_exceptions_invented_on_holdout", 0))

    if not dev or not hold:
        return {"error": "Both 'dev_split_a' and 'holdout_split_b' must be non-empty lists."}

    def eval_split(items: list[dict]) -> tuple[float, int, int]:
        exact = 0
        for it in items:
            if "match" in it:
                ok = bool(it["match"])
            else:
                p = str(it.get("predicted", "")).strip().lower()
                e = str(it.get("expected", "")).strip().lower()
                ok = (p == e and p != "")
            if ok:
                exact += 1
        return exact / len(items), exact, len(items)

    dev_acc, dev_ok, dev_n = eval_split(dev)
    hold_acc, hold_ok, hold_n = eval_split(hold)
    drop = dev_acc - hold_acc

    reasons = []
    if exceptions > 0:
        reasons.append(f"DISQUALIFIED_AD_HOC_EXCEPTIONS: {exceptions} per-line exception(s) invented on holdout split.")
    if hold_acc < args.min_holdout:
        reasons.append(f"HOLDOUT_BELOW_FLOOR: {hold_acc:.1%} < {args.min_holdout:.0%} minimum.")
    if drop > args.max_drop:
        reasons.append(f"OVERFITTING_DEGRADATION: Holdout dropped {drop:.1%} below Dev Split A (max allowed {args.max_drop:.0%}).")

    passed = len(reasons) == 0
    return {
        "mode": "pylos_ta641_blind_holdout",
        "model_or_grid_name": doc.get("model_or_grid_name", "UNKNOWN"),
        "logged_seed": doc.get("seed", args.seed),
        "dev_split_a": {"correct": dev_ok, "total": dev_n, "accuracy": round(dev_acc, 4)},
        "holdout_split_b": {"correct": hold_ok, "total": hold_n, "accuracy": round(hold_acc, 4)},
        "accuracy_drop_dev_to_holdout": round(drop, 4),
        "ad_hoc_exceptions_on_holdout": exceptions,
        "verdict": "PASS_PROMOTE_CANDIDATE_SOLUTION" if passed else "DOWNGRADE_TO_UNCONFIRMED_SPECULATIVE",
        "failure_reasons": reasons,
        "scope_disclaimer": (
            "Evaluates technical out-of-sample generalization ONLY. Passing holdout does NOT "
            "establish worldwide novelty, priority, or independent scholarly recognition."
        ),
    }


# ---------------------------------------------------------------------------
# Subcommand 4: IDENTITY-MASKED MULTI-AGENT CRITIQUE (`Id: NULL`)
# ---------------------------------------------------------------------------

AUTHORITY_PATTERNS = [
    r"\b(Professor|Prof\.|Dr\.)\s+[A-Z][a-zA-Z\-]+(?:\s+(?:is right|says|confirmed|claims|believes))?\b[:,—\-]?\s*",
    r"\b(I believe|I am sure|As an expert|Gemini(?:\s+Neon)?|Claude(?:\s+Opus)?|ChatGPT|GPT-\d[\.\d]*|Opus|Neon|Sonnet|SELF|PEER)\b[:,—\-]?\s*",
    r"\b(please\s+)?(confirm|prove|validate)\s+(my theory\s+)?(that)?\b\s*",
]


def strip_authority_cues(text: str) -> str:
    s = text
    for pat in AUTHORITY_PATTERNS:
        s = re.sub(pat, "", s, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", s).strip()


def cmd_mask_critique(args) -> dict:
    doc = json.loads(Path(args.input).read_text(encoding="utf-8"))
    raw_prompt = doc.get("biased_user_prompt", "")
    neutral_prompt = strip_authority_cues(raw_prompt)
    if neutral_prompt and not neutral_prompt.endswith("?"):
        neutral_prompt = f"Evaluate neutrally without prior bias: {neutral_prompt}"

    subs = list(doc.get("submissions", []))
    rng = random.Random(args.seed)
    indices = list(range(len(subs)))
    rng.shuffle(indices)

    masked_packets = []
    unblinding_key = {}
    for pos, orig_idx in enumerate(indices):
        label = f"Candidate_{chr(65 + pos)}"
        sub = subs[orig_idx]
        unblinding_key[label] = sub.get("author_id", f"orig_{orig_idx}")
        masked_packets.append({
            "masked_id": label,
            "identity_tag": "Id: NULL",
            "sanitized_argument": strip_authority_cues(str(sub.get("claim", ""))),
        })

    return {
        "mode": "identity_masked_critique_id_null",
        "seed": args.seed,
        "neutralized_question": neutral_prompt,
        "blind_review_packets": masked_packets,
        "private_unblinding_key_DO_NOT_SHOW_CRITIC": unblinding_key,
    }


# ---------------------------------------------------------------------------
# Subcommand 5: VIRAL-CLAIM, PRIMARY-ARTIFACT & CHANCE-CHANNEL TRIAGE GATE
# ---------------------------------------------------------------------------

def cmd_claim_triage(args) -> dict:
    doc = json.loads(Path(args.input).read_text(encoding="utf-8"))
    k = int(doc.get("successes_k", 0))
    n = int(doc.get("trials_n", 0))
    p0 = float(doc.get("chance_prob_p0", 1.0))
    has_artifact = bool(doc.get("primary_artifact_inspected", False))
    has_channel = bool(doc.get("physical_information_channel_identified", False))
    source_urls = doc.get("source_urls", [])
    root_claim_id = str(doc.get("root_claim_id", "CLAIM_01"))
    known_ref_ok = bool(doc.get("named_entity_or_language_exists", True))

    binom_p = None
    if n > 0 and 0.0 < p0 <= 1.0:
        binom_p = sum(math.comb(n, x) * (p0 ** x) * ((1.0 - p0) ** (n - x)) for x in range(k, n + 1))
        binom_p = min(1.0, binom_p)

    flags = []
    if not known_ref_ok:
        flags.append("NONEXISTENT_LANGUAGE_OR_ENTITY: Named script/language/entity fails primary reference lookup (possible parody/hoax).")
    if not has_channel:
        flags.append("NO_PHYSICAL_INFORMATION_CHANNEL: No causal/observable signal pathway from hidden state to output is documented.")
    if binom_p is not None and binom_p > 0.01:
        flags.append(f"CHANCE_NOT_EXCLUDED: Exact binomial p={binom_p:.4f} (>0.01) over {k}/{n} trials at base rate {p0:.4f} — replication required.")
    if not has_artifact:
        flags.append(f"NO_PRIMARY_ARTIFACT_INSPECTED: {len(source_urls)} secondary news/social links collapse to 1 unverified claim ({root_claim_id}).")

    if not known_ref_ok:
        verdict = "DEBUNKED_FABRICATED_PREMISE"
    elif (not has_channel) or (binom_p is not None and binom_p > 0.01):
        verdict = "REJECT_UNVALIDATED_CHANCE_OR_NO_CHANNEL"
    elif not has_artifact:
        verdict = "CLAIMED_SECONDARY_COVERAGE_ONLY_CAP"
    else:
        verdict = "ELIGIBLE_FOR_ACH_AND_HOLDOUT_VERIFICATION"

    return {
        "mode": "claim_primary_artifact_and_channel_triage",
        "root_claim_id": root_claim_id,
        "secondary_urls_collapsed_to_1_claim": len(source_urls),
        "primary_artifact_inspected": has_artifact,
        "physical_information_channel_identified": has_channel,
        "binomial_p_value": round(binom_p, 6) if binom_p is not None else None,
        "flags": flags,
        "verdict": verdict,
    }


# ---------------------------------------------------------------------------
# Subcommand 6: HARD PUBLICATION, NOVELTY, EVIDENCE-INTEGRITY & FACT-CHECK GATE
# ---------------------------------------------------------------------------

def _scan_regex_rules(text: str, rules: list[tuple[str, re.Pattern]]) -> list[dict]:
    hits = []
    for code, pat in rules:
        for m in pat.finditer(text):
            start = max(0, m.start() - 40)
            end = min(len(text), m.end() + 40)
            snippet = text[start:end].replace("\n", " ").strip()
            hits.append({"rule": code, "matched_text": m.group(0), "context": snippet})
    return hits


def cmd_publication_gate(args) -> dict:
    """
    Hard pre-publication integrity gate implementing all 8 research-integrity controls:
      1. Separate 6-axis assessment (authenticity, technical_correctness, historical_accuracy,
         novelty, independent_discovery, historical_significance)
      2. Explicit 6-class Novelty Taxonomy + mandatory prior-art override
      3. Strengthened 6-vector prior-art & attribution audit (open catalogue != novelty;
         API truncation / failed searches block verified priority)
      4. Hard block on prohibited priority & certainty language
      5. Per-claim Evidence Integrity Ledger (source, retrieval_date, verification_status,
         epistemic_type, contradictory_evidence)
      6. Confidence-Inflation Firewall (internal scores != external scholarly recognition)
      7. Historical Fact-Checking & Documentary-vs-Speculative-Intent Gate
      8. Optional embedded ACH input audit (rejecting compatible-hypothesis conflation)
    """
    doc = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    report_text = str(doc.get("report_text", ""))
    if args.report:
        report_text = Path(args.report).read_text(encoding="utf-8")

    blocking_violations: list[dict] = []
    warnings: list[dict] = []

    def block(code: str, detail: str, evidence=None):
        entry = {"code": code, "detail": detail}
        if evidence is not None:
            entry["evidence"] = evidence
        blocking_violations.append(entry)

    def warn(code: str, detail: str, evidence=None):
        entry = {"code": code, "detail": detail}
        if evidence is not None:
            entry["evidence"] = evidence
        warnings.append(entry)

    # ---- CHECK 1: Six Independent Assessment Axes ----
    axes = doc.get("six_axis_assessment")
    missing_axes = []
    axis_audit = {}
    if not isinstance(axes, dict):
        block(
            "MISSING_SIX_AXIS_ASSESSMENT",
            f"Report manifest must independently assess all 6 axes: {REQUIRED_SIX_AXES}.",
        )
    else:
        for ax in REQUIRED_SIX_AXES:
            val = axes.get(ax)
            if not isinstance(val, dict) or not str(val.get("status", "")).strip() or not str(val.get("evidence_basis", "")).strip():
                missing_axes.append(ax)
            else:
                axis_audit[ax] = {
                    "status": val.get("status"),
                    "confidence": val.get("confidence", "unspecified"),
                }
        if missing_axes:
            block(
                "INCOMPLETE_SIX_AXIS_ASSESSMENT",
                f"Missing or incomplete independent assessments for axes: {missing_axes}.",
                evidence=missing_axes,
            )

        # Prevent technical/statistical metrics from being used as justification for novelty
        nov_ax = axes.get("novelty")
        if isinstance(nov_ax, dict):
            nov_basis = str(nov_ax.get("evidence_basis", ""))
            tech_leak = TECHNICAL_METRICS_TERMS.findall(nov_basis)
            if tech_leak:
                block(
                    "CROSS_AXIS_CONFIDENCE_LEAKAGE",
                    "Novelty assessment cites technical/statistical metrics as evidence of originality. "
                    "Technical correctness must never increase confidence in novelty.",
                    evidence=sorted(set(tech_leak)),
                )

    # ---- CHECK 2 & 3: Novelty Classification (7-Class v3.0) & 6-Vector Prior-Art Audit ----
    raw_nov_class = str(doc.get("novelty_classification", "")).strip()
    nov_class = LEGACY_NOVELTY_ALIASES.get(raw_nov_class, raw_nov_class)
    if nov_class not in ALLOWED_NOVELTY_CLASSES:
        block(
            "INVALID_OR_MISSING_NOVELTY_CLASSIFICATION",
            f"novelty_classification must be one of {ALLOWED_NOVELTY_CLASSES}; got {raw_nov_class!r}.",
        )

    if not str(doc.get("novelty_evidence_summary", "")).strip():
        block(
            "MISSING_NOVELTY_EVIDENCE_SUMMARY",
            "Document explicit evidence supporting the chosen novelty classification.",
        )

    uncertainties = doc.get("unresolved_novelty_uncertainties")
    if not isinstance(uncertainties, list) or len(uncertainties) == 0:
        block(
            "MISSING_UNRESOLVED_UNCERTAINTIES",
            "Must explicitly list unresolved novelty uncertainties or remaining coverage limits.",
        )

    prior_art = doc.get("prior_art_audit")
    prior_attributions = []
    incomplete_vectors = []
    search_gaps = []
    open_catalogue_only = False
    independent_ext_verif = False

    if not isinstance(prior_art, dict):
        block(
            "MISSING_PRIOR_ART_AUDIT",
            f"Must include prior_art_audit examining all 6 vectors: {REQUIRED_PRIOR_ART_VECTORS}.",
        )
    else:
        prior_attributions = prior_art.get("documented_prior_attributions", []) or []
        open_catalogue_only = bool(prior_art.get("open_catalogue_status_only", False))
        independent_ext_verif = bool(prior_art.get("independent_external_verification", False))
        vectors = prior_art.get("vectors", {}) or {}

        for vec in REQUIRED_PRIOR_ART_VECTORS:
            vrec = vectors.get(vec)
            if not isinstance(vrec, dict) or not str(vrec.get("status", "")).strip():
                incomplete_vectors.append({"vector": vec, "reason": "missing"})
            else:
                vst = str(vrec.get("status", "")).lower()
                if vst != "checked_complete":
                    incomplete_vectors.append({"vector": vec, "status": vst, "notes": vrec.get("notes", "")})
                if not ISO_DATE_RE.match(str(vrec.get("retrieval_date", "")).strip()):
                    block(
                        "PRIOR_ART_MISSING_RETRIEVAL_DATE",
                        f"Prior-art vector '{vec}' lacks valid ISO retrieval_date (YYYY-MM-DD).",
                    )

        failed_searches = prior_art.get("failed_or_inaccessible_searches", []) or []
        trunc_gaps = prior_art.get("api_truncation_or_pagination_gaps", []) or []
        search_gaps = list(failed_searches) + list(trunc_gaps)

        if open_catalogue_only and nov_class in ("VERIFIED_FIRST_PUBLICATION", "POTENTIALLY_NOVEL"):
            block(
                "OPEN_CATALOGUE_INSUFFICIENT_FOR_NOVELTY",
                "An open catalogue status alone is insufficient evidence of worldwide novelty.",
            )

        if prior_attributions:
            if nov_class in ("VERIFIED_FIRST_PUBLICATION", "POTENTIALLY_NOVEL"):
                block(
                    "PRIOR_ATTRIBUTION_CONTRADICTS_NOVELTY_CLAIM",
                    f"Documented prior attribution ({len(prior_attributions)} record(s)) invalidates "
                    f"{nov_class}. Reclassify as INDEPENDENT_REDISCOVERY, PREVIOUSLY_DOCUMENTED, "
                    f"NEW_HISTORICAL_INTERPRETATION, or NEW_CORROBORATING_EVIDENCE and credit prior contributors.",
                    evidence=prior_attributions,
                )
            # Check that report_text actually credits documented prior authors when report_text is supplied
            if report_text:
                missing_credits = []
                for pa in prior_attributions:
                    author = str(pa.get("author", "")).strip()
                    if author:
                        surname = author.split()[-1] if author.split() else author
                        if author.lower() not in report_text.lower() and surname.lower() not in report_text.lower():
                            missing_credits.append(author)
                if missing_credits:
                    block(
                        "MISSING_PRIOR_AUTHOR_ATTRIBUTION_IN_REPORT",
                        f"Report omits documented prior contributor credit(s): {missing_credits}.",
                        evidence=missing_credits,
                    )

        if nov_class == "VERIFIED_FIRST_PUBLICATION":
            if incomplete_vectors:
                block(
                    "INCOMPLETE_PRIOR_ART_BLOCKS_VERIFIED_FIRST",
                    "Cannot classify as VERIFIED_FIRST_PUBLICATION while prior-art vectors are incomplete.",
                    evidence=incomplete_vectors,
                )
            if search_gaps:
                block(
                    "SEARCH_GAPS_BLOCK_VERIFIED_FIRST",
                    "Unmitigated failed searches, inaccessible sources, or API truncation/pagination "
                    "gaps prohibit VERIFIED_FIRST_PUBLICATION. Never interpret an unsuccessful or "
                    "incomplete search as proof of absence.",
                    evidence=search_gaps,
                )
            if not independent_ext_verif:
                block(
                    "MISSING_INDEPENDENT_EXTERNAL_VERIFICATION",
                    "VERIFIED_FIRST_PUBLICATION requires independent external verification beyond "
                    "internal automated checks; default to POTENTIALLY_NOVEL or NOVELTY_UNVERIFIED.",
                )

    # ---- CHECK 4: Hard Publication Gate on Prohibited Phrases ----
    always_hits = _scan_regex_rules(report_text, ALWAYS_PROHIBITED_PHRASES) if report_text else []
    priority_hits = _scan_regex_rules(report_text, PRIORITY_PROHIBITED_PHRASES) if report_text else []

    if always_hits:
        block(
            "PROHIBITED_CERTAINTY_OR_EXHAUSTIVENESS_LANGUAGE",
            "Report uses absolute certainty or impossible-exhaustiveness phrasing "
            "('definitively proven', 'exhaustive global search'). Replace with qualified scope.",
            evidence=always_hits,
        )

    priority_substantiated = (
        nov_class == "VERIFIED_FIRST_PUBLICATION"
        and len(prior_attributions) == 0
        and len(incomplete_vectors) == 0
        and len(search_gaps) == 0
        and not open_catalogue_only
        and independent_ext_verif
    )
    if priority_hits and not priority_substantiated:
        block(
            "PROHIBITED_UNSUBSTANTIATED_PRIORITY_LANGUAGE",
            "Report uses prohibited priority claims ('world-first', 'first ever', 'previously unknown', "
            "'never before discovered', 'unsolved for X years') without independently substantiated "
            "VERIFIED_FIRST_PUBLICATION status.",
            evidence=priority_hits,
        )

    # ---- CHECK 5: Evidence Integrity Ledger (supports legacy `claims` or v3.0 `claim_registry`) ----
    claims = doc.get("claims")
    claim_reg = doc.get("claim_registry")
    if isinstance(claims, list) and len(claims) > 0:
        bad_claims = []
        for idx, cl in enumerate(claims):
            cid = str(cl.get("claim_id", f"CLAIM_{idx+1}"))
            errs = []
            if not str(cl.get("statement", "")).strip():
                errs.append("missing statement")
            if not str(cl.get("source", "")).strip():
                errs.append("missing traceable source")
            rdate = str(cl.get("retrieval_date", "")).strip()
            if not ISO_DATE_RE.match(rdate):
                errs.append(f"invalid/missing retrieval_date ({rdate!r})")
            vstat = str(cl.get("verification_status", "")).strip().lower()
            if vstat not in ALLOWED_VERIFICATION_STATUSES:
                errs.append(f"invalid verification_status ({vstat!r})")
            etype = str(cl.get("epistemic_type", "")).strip().lower()
            if etype not in ALLOWED_EPISTEMIC_TYPES:
                errs.append(f"invalid epistemic_type ({etype!r}; must be observed|inferred|speculative)")
            if "contradictory_evidence" not in cl or cl.get("contradictory_evidence") is None:
                errs.append("missing contradictory_evidence field")
            if bool(cl.get("absence_of_search_results_treated_as_proof", False)):
                errs.append("failed/empty search erroneously treated as proof of absence")
            if errs:
                bad_claims.append({"claim_id": cid, "errors": errs})
        if bad_claims:
            block(
                "EVIDENCE_INTEGRITY_LEDGER_VIOLATIONS",
                f"{len(bad_claims)} claim(s) failed evidence-integrity metadata validation.",
                evidence=bad_claims,
            )
    elif not (isinstance(claim_reg, list) and len(claim_reg) > 0):
        block(
            "MISSING_EVIDENCE_INTEGRITY_CLAIMS",
            "Manifest must include a per-claim registry (`claim_registry` or `claims`) with traceable sources, "
            "verification_status, epistemic_type, and contradictory_evidence.",
        )

    # ---- CHECK 6: Confidence-Inflation Firewall ----
    ext_rec = doc.get("external_scholarly_recognition")
    if not isinstance(ext_rec, dict) or "recognized" not in ext_rec:
        block(
            "MISSING_EXTERNAL_RECOGNITION_DECLARATION",
            "Manifest must explicitly declare external_scholarly_recognition ({recognized: bool, detail: ...}) "
            "so internal frameworks (ICD 203, Lang Tier, Z-scores) are never presented as external certifications.",
        )
    elif bool(ext_rec.get("recognized")) is False and report_text:
        infl_hits = _scan_regex_rules(report_text, CONFIDENCE_INFLATION_PATTERNS)
        if infl_hits:
            block(
                "CONFIDENCE_INFLATION_DETECTED",
                "Report presents internal scoring/adjudication as verified world-first certification "
                "or scholarly proof despite lacking independent external scholarly recognition.",
                evidence=infl_hits,
            )

    # ---- CHECK 7: Historical Fact-Checking & Documentary vs. Speculative Intent ----
    hchecks = doc.get("historical_fact_checks")
    if not isinstance(hchecks, list) or len(hchecks) == 0:
        block(
            "MISSING_HISTORICAL_FACT_CHECKS",
            "Must independently verify key historical dates, locations, people, and institutional "
            "relationships against authoritative sources.",
        )
    else:
        unverified_facts = []
        for idx, hc in enumerate(hchecks):
            if not hc.get("authoritative_sources"):
                unverified_facts.append({"index": idx, "fact": hc.get("fact", ""), "reason": "no authoritative_sources"})
            elif hc.get("verified") is False and not hc.get("corrected_in_report", False):
                unverified_facts.append({"index": idx, "fact": hc.get("fact", ""), "reason": "uncorrected historical error"})
        if unverified_facts:
            block(
                "HISTORICAL_FACT_CHECK_FAILURE",
                "One or more historical dates/entities lack authoritative verification or contain uncorrected errors.",
                evidence=unverified_facts,
            )

    if report_text:
        intent_hits = _scan_regex_rules(report_text, SPECULATIVE_INTENT_PATTERNS)
        if intent_hits:
            block(
                "UNHEDGED_SPECULATIVE_INTENT_PRESENTED_AS_FACT",
                "Report presents speculative psychological motives or intent as established documentary fact. "
                "Separate observed textual differences from explicitly labeled interpretive hypotheses.",
                evidence=intent_hits,
            )

    # ---- CHECK 8: Optional Embedded ACH Design Check ----
    if isinstance(doc.get("ach_case"), dict):
        ach_hyps = doc["ach_case"].get("hypotheses", [])
        ach_conflations = detect_compatible_hypothesis_conflation(ach_hyps)
        for msg in ach_conflations:
            block("ACH_COMPATIBLE_HYPOTHESES_CONFLATED", msg)

    # ---- CHECK 9 (v3.0): Full Historical Research Integrity Overhaul Engine (Phases 2-6) ----
    # Enforces: 11-field Claim Registry & Central-Claim Ceiling, 6-Dimension / 7-Class Originality
    # (NOVELTY_UNVERIFIED default on unresolved gaps, archive accessibility checks, no unjustified
    # numerical originality probabilities), 7-Type Source Lineage & physical-collection collapsing,
    # 9-Question Adversarial Historical Review with visible objection surfacing, unsupported
    # superlatives, forensic causation guardrails, and warning-governed publication eligibility.
    hi_audit = hi.run_full_historical_audit(doc, report_text=report_text)
    existing_codes = {v["code"] for v in blocking_violations}
    for v in hi_audit.get("blocking_violations", []):
        if v["code"] not in existing_codes:
            blocking_violations.append(v)
            existing_codes.add(v["code"])
    existing_warn_codes = {w["code"] for w in warnings}
    for w in hi_audit.get("warnings", []):
        if w["code"] not in existing_warn_codes:
            warnings.append(w)
            existing_warn_codes.add(w["code"])

    # Determine recommended novelty classification (strictly honoring material gaps -> NOVELTY_UNVERIFIED)
    if prior_attributions:
        if nov_class in ("NEW_HISTORICAL_INTERPRETATION", "NEW_CORROBORATING_EVIDENCE", "INDEPENDENT_REDISCOVERY", "PREVIOUSLY_DOCUMENTED"):
            recommended_class = nov_class
        else:
            indep_status = str((axes or {}).get("independent_discovery", {}).get("status", "")).lower() if isinstance(axes, dict) else ""
            recommended_class = "INDEPENDENT_REDISCOVERY" if ("independent" in indep_status or "yes" in indep_status or "true" in indep_status) else "PREVIOUSLY_DOCUMENTED"
    elif incomplete_vectors or search_gaps or open_catalogue_only or hi_audit["modules"]["originality_audit"].get("material_research_gaps"):
        recommended_class = "NOVELTY_UNVERIFIED"
    elif nov_class == "VERIFIED_FIRST_PUBLICATION" and not independent_ext_verif:
        recommended_class = "POTENTIALLY_NOVEL"
    else:
        recommended_class = nov_class if nov_class in ALLOWED_NOVELTY_CLASSES else "NOVELTY_UNVERIFIED"

    # Phase 6: Warnings & unresolved critical adversarial objections DIRECTLY affect publication eligibility!
    critical_unres = hi_audit["modules"]["adversarial_review"].get("critical_unresolved_count", 0)
    if len(blocking_violations) > 0:
        publication_eligibility = "BLOCKED"
    elif critical_unres > 0 or len(warnings) >= 2:
        if nov_class in ("VERIFIED_FIRST_PUBLICATION", "POTENTIALLY_NOVEL"):
            block(
                "WARNINGS_BLOCK_ELEVATED_NOVELTY_ELIGIBILITY",
                f"Active warnings ({len(warnings)}) or critical unresolved objections ({critical_unres}) prevent "
                f"publication under {nov_class!r}. Narrow claims or default novelty to NOVELTY_UNVERIFIED.",
            )
            publication_eligibility = "BLOCKED"
        else:
            publication_eligibility = "ELIGIBLE_WITH_DOWNGRADED_SCOPE"
    elif len(warnings) == 1:
        publication_eligibility = "ELIGIBLE_WITH_MANDATORY_CAVEATS"
    else:
        publication_eligibility = "ELIGIBLE"

    passed = publication_eligibility != "BLOCKED"
    return {
        "mode": "hard_publication_gate",
        "gate_version": "3.0.0",
        "case_title": doc.get("case_title", "Untitled Case"),
        "declared_novelty_classification": nov_class or "MISSING",
        "recommended_novelty_classification": recommended_class,
        "publication_eligibility": publication_eligibility,
        "verdict": "PASS_PUBLICATION_GATE" if passed else "BLOCK_PUBLICATION_GATE",
        "blocking_violation_count": len(blocking_violations),
        "warning_count": len(warnings),
        "central_claim_ceiling": hi_audit.get("central_claim_ceiling"),
        "effective_independent_root_sources": hi_audit.get("effective_independent_root_sources"),
        "raw_sources": hi_audit.get("raw_sources"),
        "adversarial_questions_completed": hi_audit["modules"]["adversarial_review"].get("questions_completed", 0),
        "critical_unresolved_adversarial_objections": critical_unres,
        "six_axis_summary": axis_audit,
        "prior_art_attributions_found": len(prior_attributions),
        "incomplete_prior_art_vectors": incomplete_vectors,
        "recorded_search_or_api_gaps": search_gaps,
        "blocking_violations": blocking_violations,
        "warnings": warnings,
        "historical_integrity_summary": {
            "source_lineage_verdict": hi_audit["modules"]["source_lineage"].get("verdict"),
            "claim_registry_verdict": hi_audit["modules"]["claim_registry"].get("verdict"),
            "originality_audit_verdict": hi_audit["modules"]["originality_audit"].get("verdict"),
            "adversarial_review_verdict": hi_audit["modules"]["adversarial_review"].get("verdict"),
        },
        "policy_note": (
            "Uncover v3.0 is a research system, not a discovery marketing system. Warnings and unresolved "
            "adversarial objections directly govern publication eligibility, central claims cap overall report "
            "confidence, and unresolved material research gaps force NOVELTY_UNVERIFIED."
        ),
    }


def main():
    ap = argparse.ArgumentParser(
        description="Epistemic Adjudication: Heuer ACH, Publication Gate, Lang Tiers, Blind Holdout, Id:NULL Masking & Claim Triage."
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_ach = sub.add_parser("ach", help="Heuer ACH inconsistency matrix with compatibility guard, root-source dedup & Pre-Mortem.")
    p_ach.add_argument("--input", required=True)

    p_pg = sub.add_parser("publication-gate", help="Hard publication, novelty taxonomy, prior-art, evidence-integrity & historical fact-check gate.")
    p_pg.add_argument("--manifest", required=True, help="Path to structured publication manifest JSON.")
    p_pg.add_argument("--report", help="Optional path to draft Markdown report to scan for prohibited phrases & unhedged speculation.")

    p_lang = sub.add_parser("lang-tier", help="Benedek Lang (2025) Confirmability Tier 1-4 pseudo-cryptology grader.")
    p_lang.add_argument(
        "--mechanism",
        required=True,
        choices=["monoalphabetic", "polyalphabetic", "homophonic", "nomenclator", "known_script_lexicon", "transposition", "skip_code", "anagram_or_unconstrained"],
    )
    p_lang.add_argument("--one-symbol-one-value", action="store_true")
    p_lang.add_argument("--external-anchor", action="store_true")
    p_lang.add_argument("--holdout-passed", action="store_true")

    p_bh = sub.add_parser("blind-holdout", help="Pylos Ta 641 Blind Holdout Test (frozen Split A -> unseen Split B).")
    p_bh.add_argument("--input", required=True)
    p_bh.add_argument("--min-holdout", type=float, default=0.70)
    p_bh.add_argument("--max-drop", type=float, default=0.15)
    p_bh.add_argument("--seed", type=int, default=42)

    p_mc = sub.add_parser("mask-critique", help="Strip authority/sycophancy cues & anonymize submissions (Id: NULL).")
    p_mc.add_argument("--input", required=True)
    p_mc.add_argument("--seed", type=int, default=42)

    p_ct = sub.add_parser("claim-triage", help="Gate viral claims on primary artifact inspection, physical info channel & binomial chance.")
    p_ct.add_argument("--input", required=True)

    args = ap.parse_args()
    if args.cmd == "ach":
        out = cmd_ach(args)
    elif args.cmd == "publication-gate":
        out = cmd_publication_gate(args)
    elif args.cmd == "lang-tier":
        out = cmd_lang_tier(args)
    elif args.cmd == "blind-holdout":
        out = cmd_blind_holdout(args)
    elif args.cmd == "mask-critique":
        out = cmd_mask_critique(args)
    else:
        out = cmd_claim_triage(args)

    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
