#!/usr/bin/env python3
"""
historical_integrity.py — Autonomous Historical Research Integrity Engine (Uncover v3.0).

Implements Phases 2–6 of the Uncover Research Integrity Overhaul:
  1. `claim-registry`: Independent claim-level validation (11 mandatory fields),
     evidence-quality ceiling per claim, planned-vs-completed event guard,
     conflicting-date disambiguation, forensic-mechanism leap detection, and
     report-level central-claim confidence ceiling enforcement.
  2. `originality-audit`: Six-dimension originality separation (archival material,
     published historical information, historical interpretation, previously
     undocumented relationships, independent rediscovery, new corroborating
     evidence), explicit `what_is_claimed_new` requirement, 7-class novelty
     taxonomy defaulting strictly to `NOVELTY_UNVERIFIED` when material research
     gaps remain unresolved, unjustified numerical originality-probability block,
     archive-accessibility verification, and failed-retrieval-as-negative-result
     firewall.
  3. `source-lineage`: Directed source-derivation graph across 7 canonical source
     types (`original_document`, `digitized_reproduction`, `institutional_catalogue`,
     `secondary_publication`, `syndicated_article`, `ai_generated_summary`,
     `internal_research_output`), physical-collection deduplication (catching two
     institutional catalogues describing the same collection), true effective
     independent root-source count (`N_eff`), and echo-chamber inflation detection.
  4. `adversarial-review`: Mandatory 9-question adversarial historical review
     recording strongest objections, resolution status, and enforcing visible
     surfacing of unresolved objections in the report itself.
  5. `full-audit`: Runs all 4 modules together and computes executive-summary
     ceiling compliance and machine-enforced publication eligibility where
     warnings and unresolved objections directly govern eligibility.

Zero external dependencies (Python 3.10+ stdlib).
"""

import argparse
import collections
import json
import re
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# Canonical Enums & Constants (Phases 2–6)
# ---------------------------------------------------------------------------

REQUIRED_CLAIM_FIELDS = [
    "claim_id",
    "exact_assertion",
    "original_source",
    "supporting_sources",
    "contradictory_sources",
    "source_independence",
    "evidence_quality",
    "verification_status",
    "confidence_justification",
    "remaining_uncertainty",
    "permitted_publication_wording",
]

EVIDENCE_QUALITY_LEVELS = {
    "primary_archival_verified": 3,
    "corroborated_secondary": 3,
    "single_secondary": 2,
    "circumstantial_inferred": 2,
    "unverified_speculative": 1,
    "contradicted_or_inaccessible": 0,
}

CONFIDENCE_RANK = {
    "none": 0,
    "low": 1,
    "moderate": 2,
    "high": 3,
}
RANK_TO_CONFIDENCE = {v: k for k, v in CONFIDENCE_RANK.items()}

ALLOWED_VERIFICATION_STATUSES = {
    "verified",
    "partially_verified",
    "unverified",
    "disputed",
    "refuted",
}

ALLOWED_EPISTEMIC_TYPES = {"observed", "inferred", "speculative"}
ALLOWED_EVENT_STATUSES = {"completed", "planned", "announced", "disputed", "not_applicable"}

ORIGINALITY_DIMENSIONS = [
    "archival_material",
    "published_historical_information",
    "historical_interpretation",
    "previously_undocumented_relationships",
    "independent_rediscovery",
    "new_corroborating_evidence",
]

ALLOWED_NOVELTY_CLASSES_V3 = [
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

CANONICAL_SOURCE_TYPES = {
    "original_document",
    "digitized_reproduction",
    "institutional_catalogue",
    "secondary_publication",
    "syndicated_article",
    "ai_generated_summary",
    "internal_research_output",
}

FAILED_RETRIEVAL_STATUSES = {
    "http_error",
    "timeout",
    "paywalled",
    "blocked",
    "login_required",
    "truncated",
    "failed",
    "not_retrieved",
}

REQUIRED_ADVERSARIAL_QUESTIONS = [
    "invalidation_evidence",
    "already_documented_risk",
    "indexing_vs_novelty",
    "inaccessible_material_assumptions",
    "planned_vs_completed_event",
    "source_independence_challenge",
    "less_sensational_explanation",
    "skeptical_historian_first_challenge",
    "single_source_withdrawal_impact",
]

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Phase 6 Automated Text Scanners
UNSUPPORTED_SUPERLATIVE_PATTERNS = [
    (
        "unsupported_superlative",
        re.compile(
            r"\b(?:flagship|monumental|groundbreaking|unprecedented|bombshell|earth[\s\-]?shattering|game[\s\-]?changing|stunning\s+breakthrough|historic\s+breakthrough|shocking\s+discovery|extraordinary\s+breakthrough|most\s+important\s+discovery)\b",
            re.IGNORECASE,
        ),
    ),
]

NUMERICAL_ORIGINALITY_PROB_RE = re.compile(
    r"(?:\b\d+(?:\.\d+)?%\s*(?:chance|probability|likelihood|certainty|likely|confident|sure)\s+(?:of\s+)?(?:being\s+)?(?:novel|original|first|unpublished|unique|unsolved)"
    r"|\bP\s*\(\s*(?:novel|original|first|unpublished|unique)\s*\)\s*[=<>~]\s*0?\.\d+"
    r"|\b(?:novelty|originality)\s+(?:probability|score|certainty|confidence)\s*(?:of|:|=)\s*\d+(?:\.\d+)?%?"
    r"|\b\d+(?:\.\d+)?%\s+(?:novel|original)\b)",
    re.IGNORECASE,
)

OFFLINE_ARCHIVE_CLAIM_RE = re.compile(
    r"\b(?:offline\s+(?:only\s+)?(?:archive|archives|holdings?|collection|catalogue|catalog|repository|mexican\s+archives?)"
    r"|non[\s\-]?digitized\s+(?:archive|archives|holdings?|collection|mexican\s+archival)"
    r"|not\s+(?:available|indexed|publicly\s+indexed|accessible)\s+online"
    r"|physical[\s\-]?only\s+(?:archive|holdings?|collection))\b",
    re.IGNORECASE,
)

FORENSIC_CAUSATION_LEAP_RE = re.compile(
    r"\b(?:(?:visually\s+)?(?:verified|confirmed|proven)\s+(?:at\s+\d+\s*dpi[^.\n]{0,50}?)?(?:as\s+)?(?:authentic\s+)?(?:\d{4}\s+)?(?:mechanical\s+)?typewriter\s+(?:slips?|errors?|typos?)"
    r"|proves?\s+(?:a\s+)?(?:mechanical\s+)?typewriter\s+(?:slip|error)"
    r"|definitively\s+identifies?\s+the\s+typewriter\s+slip)\b",
    re.IGNORECASE,
)

CIRCULAR_BLIND_RECOVERY_RE = re.compile(
    r"(?:\bzero\s+use\s+of\s+[`'\"]?(?:p\.?\s*7|the\s+key\s*sheet)[`'\"]?"
    r"|\bcompletely\s+blind\s+key\s+recovery\b"
    r"|\bwithout\s+(?:any\s+)?(?:use|using|consulting|knowledge)\s+(?:of\s+)?[`'\"]?(?:p\.?\s*7|the\s+key\s*sheet)[`'\"]?)",
    re.IGNORECASE,
)

SAME_FOLDER_KEY_PROSE_RE = re.compile(
    r"\b(?:key\s+sheet\s+(?:resides?|archived|located|present)\s+in\s+the\s+(?:\*{0,2})same\b|same[\s\-]folder\s+key\s+sheet)\b",
    re.IGNORECASE,
)

PLANNED_COMPLETED_CONFUSION_RE = re.compile(
    r"\b(?:actually\s+(?:sailed|visited|arrived|docked|completed|called\s+at|delivered|disbursed|authorized)|completed\s+(?:the\s+)?(?:visit|voyage|port\s+call|delivery|payment))\b",
    re.IGNORECASE,
)

EXEC_SUMMARY_OVERCONFIDENT_RE = re.compile(
    r"\b(?:confirmed\s+(?:new\s+)?discovery|high\s+confidence\s+(?:novel|original|discovery)|establishes\s+(?:novelty|originality|priority)|verified\s+breakthrough|definitely\s+(?:novel|original|unpublished|proves)|proves\s+beyond\s+doubt)\b",
    re.IGNORECASE,
)

WEAK_OBJECTION_RE = re.compile(r"^(?:none|n/?a|no\s+objections?|nil|nothing|pass|\-+|\s*)$", re.IGNORECASE)


def _scan_regex(text: str, pattern: re.Pattern, code: str) -> list[dict]:
    hits = []
    for m in pattern.finditer(text or ""):
        s = max(0, m.start() - 45)
        e = min(len(text), m.end() + 45)
        hits.append({
            "rule": code,
            "matched_text": m.group(0),
            "context": text[s:e].replace("\n", " ").strip(),
        })
    return hits


def _extract_executive_summary(report_text: str) -> str:
    """Extract title, top callout, and Section 1 / Executive Summary (before Section 2)."""
    if not report_text:
        return ""
    m = re.search(r"\n##\s+2[\.\s]", report_text)
    if m:
        return report_text[: m.start()]
    return report_text[:2000]


def _norm_conf(val: str) -> str:
    s = str(val or "").strip().lower()
    if "high" in s and "low" not in s and "moderate" not in s:
        return "high"
    if "moderate" in s or "medium" in s:
        return "moderate"
    if "low" in s or "provisional" in s or "unverified" in s:
        return "low"
    if "none" in s or "zero" in s or "refuted" in s:
        return "none"
    return "low"


# ---------------------------------------------------------------------------
# MODULE 1: SOURCE INDEPENDENCE & LINEAGE GRAPH (PHASE 4)
# ---------------------------------------------------------------------------

def audit_source_lineage(sources: list[dict], claimed_independent_groups: list[dict] | None = None) -> dict:
    """
    Build a directed source-lineage graph across the 7 canonical source types,
    collapse derivative chains (e.g., 10 syndicated websites -> 1 original source)
    AND shared physical collections (e.g., 2 institutional catalogues describing
    the same archive -> 1 collection root), and flag artificial independence inflation.
    """
    violations: list[dict] = []
    warnings: list[dict] = []

    if not isinstance(sources, list) or len(sources) == 0:
        return {
            "mode": "source_lineage_audit",
            "verdict": "BLOCK_MISSING_SOURCE_LINEAGE",
            "raw_source_count": 0,
            "effective_independent_root_count": 0,
            "blocking_violations": [{
                "code": "MISSING_SOURCE_LINEAGE_REGISTRY",
                "detail": "Must provide structured source lineage records distinguishing original documents, reproductions, catalogues, secondary publications, syndicated copies, AI summaries, and internal outputs.",
            }],
            "warnings": [],
        }

    by_id: dict[str, dict] = {}
    bad_sources = []
    failed_sources = []
    non_independent_types = []

    for idx, src in enumerate(sources):
        sid = str(src.get("source_id", "")).strip()
        stype = str(src.get("source_type", "")).strip().lower()
        rstat = str(src.get("retrieval_status", "success")).strip().lower()
        rdate = str(src.get("retrieval_date", "")).strip()
        errs = []
        if not sid:
            errs.append("missing source_id")
        elif sid in by_id:
            errs.append(f"duplicate source_id {sid!r}")
        if stype not in CANONICAL_SOURCE_TYPES:
            errs.append(f"invalid source_type {stype!r}; must be one of {sorted(CANONICAL_SOURCE_TYPES)}")
        if rdate and not ISO_DATE_RE.match(rdate):
            errs.append(f"invalid retrieval_date {rdate!r}")
        if errs:
            bad_sources.append({"index": idx, "source_id": sid or f"SRC_{idx}", "errors": errs})
        if sid:
            by_id[sid] = src
        if rstat in FAILED_RETRIEVAL_STATUSES:
            failed_sources.append({
                "source_id": sid,
                "retrieval_status": rstat,
                "treated_as_negative_result": bool(src.get("treated_as_negative_result", False)),
            })
            if bool(src.get("treated_as_negative_result", False)):
                violations.append({
                    "code": "FAILED_RETRIEVAL_TREATED_AS_NEGATIVE_RESULT",
                    "detail": f"Source {sid!r} had unsuccessful retrieval ({rstat}) but was treated as a negative result / proof of absence.",
                    "evidence": {"source_id": sid, "retrieval_status": rstat},
                })
        if stype in ("ai_generated_summary", "internal_research_output") and bool(src.get("counted_as_independent_corroboration", False)):
            non_independent_types.append({"source_id": sid, "source_type": stype})

    if bad_sources:
        violations.append({
            "code": "INVALID_SOURCE_LINEAGE_SCHEMA",
            "detail": f"{len(bad_sources)} source(s) failed schema validation.",
            "evidence": bad_sources,
        })
    if non_independent_types:
        violations.append({
            "code": "INTERNAL_OR_AI_OUTPUT_AS_INDEPENDENT_SOURCE",
            "detail": "AI-generated summaries or internal research outputs cannot be counted as independent historical corroboration.",
            "evidence": non_independent_types,
        })

    # Resolve each source to its root underlying source(s) + physical collection grouping
    memo: dict[str, set[str]] = {}

    def resolve_roots(sid: str, visiting: set[str]) -> set[str]:
        if sid in memo:
            return memo[sid]
        if sid in visiting:
            return {f"CYCLE:{sid}"}
        node = by_id.get(sid)
        if not node:
            return {f"EXTERNAL_ROOT:{sid}"}
        parents = node.get("derived_from") or []
        if isinstance(parents, str):
            parents = [parents]
        parents = [str(p).strip() for p in parents if str(p).strip()]

        phys_id = str(node.get("physical_collection_id", "")).strip()
        if not parents:
            root_key = f"COLLECTION:{phys_id}" if phys_id else sid
            memo[sid] = {root_key}
            return memo[sid]

        roots: set[str] = set()
        for p in parents:
            roots |= resolve_roots(p, visiting | {sid})
        # Also anchor to physical_collection_id if declared on a reproduction/catalogue
        if phys_id and node.get("source_type") in ("digitized_reproduction", "institutional_catalogue", "original_document"):
            roots = {f"COLLECTION:{phys_id}"}
        memo[sid] = roots
        return roots

    source_to_roots: dict[str, list[str]] = {}
    root_to_members: dict[str, list[str]] = collections.defaultdict(list)
    collection_catalogues: dict[str, list[str]] = collections.defaultdict(list)

    for sid, node in by_id.items():
        rts = sorted(resolve_roots(sid, set()))
        source_to_roots[sid] = rts
        for r in rts:
            root_to_members[r].append(sid)
        phys_id = str(node.get("physical_collection_id", "")).strip()
        if phys_id and node.get("source_type") in ("institutional_catalogue", "digitized_reproduction"):
            collection_catalogues[phys_id].append(sid)

    # Detect multiple catalogues describing the same physical collection
    shared_collection_catalogues = {
        cid: members for cid, members in collection_catalogues.items() if len(members) > 1
    }

    # Count only non-internal, successfully retrieved roots as effective independent roots
    effective_roots: set[str] = set()
    for sid, node in by_id.items():
        if node.get("source_type") in ("ai_generated_summary", "internal_research_output"):
            continue
        if str(node.get("retrieval_status", "success")).lower() in FAILED_RETRIEVAL_STATUSES:
            continue
        effective_roots.update(source_to_roots[sid])

    collapsed_clusters = [
        {"root_id": r, "raw_sources_collapsed": len(mems), "member_source_ids": mems}
        for r, mems in root_to_members.items()
        if len(mems) > 1
    ]

    # Check explicitly claimed independent groups (e.g., if a claim says "3 independent sources" that all share 1 root)
    group_violations = []
    for grp in (claimed_independent_groups or []):
        gid = grp.get("group_id", "GROUP")
        sids = [str(x).strip() for x in (grp.get("source_ids") or []) if str(x).strip()]
        claimed_n = int(grp.get("claimed_independent_count", len(sids)))
        actual_roots: set[str] = set()
        for s in sids:
            node = by_id.get(s)
            if node and node.get("source_type") in ("ai_generated_summary", "internal_research_output"):
                continue
            if node and str(node.get("retrieval_status", "success")).lower() in FAILED_RETRIEVAL_STATUSES:
                continue
            actual_roots.update(source_to_roots.get(s, [s]))
        if claimed_n > len(actual_roots):
            group_violations.append({
                "group_id": gid,
                "claimed_independent_count": claimed_n,
                "actual_effective_roots": len(actual_roots),
                "resolved_roots": sorted(actual_roots),
                "source_ids": sids,
            })

    if group_violations:
        violations.append({
            "code": "INFLATED_SOURCE_INDEPENDENCE",
            "detail": (
                f"{len(group_violations)} source group(s) overstate independent corroboration "
                "(repeated attribution, syndicated copies, or multiple catalogues of one physical collection collapsed to fewer underlying roots)."
            ),
            "evidence": group_violations,
        })

    if shared_collection_catalogues:
        warnings.append({
            "code": "DUPLICATE_CATALOGUES_SAME_COLLECTION_DETECTED",
            "detail": "Multiple institutional catalogues/reproductions describe the same physical collection and have been collapsed to 1 underlying archival root.",
            "evidence": shared_collection_catalogues,
        })

    raw_n = len(by_id)
    eff_n = len(effective_roots)
    return {
        "mode": "source_lineage_audit",
        "verdict": "PASS_SOURCE_LINEAGE" if not violations else "BLOCK_SOURCE_LINEAGE",
        "raw_source_count": raw_n,
        "effective_independent_root_count": eff_n,
        "inflation_ratio": round(raw_n / max(1, eff_n), 2),
        "source_to_roots": source_to_roots,
        "collapsed_derivative_clusters": collapsed_clusters,
        "shared_physical_collection_catalogues": shared_collection_catalogues,
        "failed_or_unretrieved_sources": failed_sources,
        "blocking_violations": violations,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# MODULE 2: CLAIM-LEVEL VALIDATION & CONFIDENCE CEILING (PHASE 2)
# ---------------------------------------------------------------------------

def validate_claim_registry(
    claims: list[dict],
    lineage_result: dict | None = None,
    sources_by_id: dict[str, dict] | None = None,
    declared_report_confidence: str | None = None,
    report_text: str = "",
) -> dict:
    """
    Independently validate every material historical claim across all 11 mandatory
    registry fields, enforce evidence-quality confidence ceilings, guard against
    planned-vs-completed confusion, conflicting dates, inaccessible supporting
    evidence, and forensic causation leaps, and cap report-level confidence at the
    weakest central claim.
    """
    violations: list[dict] = []
    warnings: list[dict] = []

    if not isinstance(claims, list) or len(claims) == 0:
        return {
            "mode": "claim_registry_validation",
            "verdict": "BLOCK_MISSING_CLAIM_REGISTRY",
            "claim_count": 0,
            "central_claim_ceiling": "none",
            "blocking_violations": [{
                "code": "MISSING_CLAIM_REGISTRY",
                "detail": f"Must supply a structured claim registry containing all 11 fields: {REQUIRED_CLAIM_FIELDS}.",
            }],
            "warnings": [],
        }

    sources_by_id = sources_by_id or {}
    source_to_roots = (lineage_result or {}).get("source_to_roots", {})
    seen_ids: set[str] = set()
    evaluated_claims = []
    central_max_ranks: list[int] = []

    for idx, cl in enumerate(claims):
        cid = str(cl.get("claim_id", "")).strip() or f"CLAIM_{idx+1}"
        missing = []
        for f in REQUIRED_CLAIM_FIELDS:
            if f not in cl or cl.get(f) is None:
                missing.append(f)
            elif isinstance(cl.get(f), str) and not cl.get(f).strip():
                missing.append(f)

        if cid in seen_ids:
            violations.append({
                "code": "DUPLICATE_CLAIM_ID",
                "detail": f"Duplicate claim_id {cid!r} in claim registry.",
            })
        seen_ids.add(cid)

        if missing:
            violations.append({
                "code": "INCOMPLETE_CLAIM_REGISTRY_RECORD",
                "detail": f"Claim {cid!r} is missing required registry fields: {missing}.",
                "evidence": {"claim_id": cid, "missing_fields": missing},
            })
            evaluated_claims.append({"claim_id": cid, "status": "invalid", "max_permitted_confidence": "none"})
            central_max_ranks.append(0)
            continue

        eq = str(cl.get("evidence_quality", "")).strip().lower()
        vstat = str(cl.get("verification_status", "")).strip().lower()
        etype = str(cl.get("epistemic_type", "observed")).strip().lower()
        ev_stat = str(cl.get("event_status", "not_applicable")).strip().lower()
        declared_conf = _norm_conf(cl.get("confidence_level") or cl.get("confidence_justification", "low"))
        is_central = bool(cl.get("is_central_claim", True))

        if eq not in EVIDENCE_QUALITY_LEVELS:
            violations.append({
                "code": "INVALID_EVIDENCE_QUALITY",
                "detail": f"Claim {cid!r} has invalid evidence_quality {eq!r}; expected one of {sorted(EVIDENCE_QUALITY_LEVELS)}.",
            })
            eq_rank = 0
        else:
            eq_rank = EVIDENCE_QUALITY_LEVELS[eq]

        if vstat not in ALLOWED_VERIFICATION_STATUSES:
            violations.append({
                "code": "INVALID_VERIFICATION_STATUS",
                "detail": f"Claim {cid!r} has invalid verification_status {vstat!r}.",
            })

        if etype not in ALLOWED_EPISTEMIC_TYPES:
            violations.append({
                "code": "INVALID_EPISTEMIC_TYPE",
                "detail": f"Claim {cid!r} has invalid epistemic_type {etype!r}.",
            })

        # Compute actual independent supporting roots via source_lineage if linked
        supp = cl.get("supporting_sources") or []
        if isinstance(supp, str):
            supp = [supp]
        contra = cl.get("contradictory_sources") or []
        if isinstance(contra, str):
            contra = [contra] if contra.strip() and "none" not in contra.lower() else []

        inaccessible_supp = []
        resolved_roots: set[str] = set()
        for sref in supp:
            sref_str = str(sref).strip()
            snode = sources_by_id.get(sref_str)
            if snode:
                rstat = str(snode.get("retrieval_status", "success")).lower()
                if rstat in FAILED_RETRIEVAL_STATUSES:
                    inaccessible_supp.append({"source_id": sref_str, "retrieval_status": rstat})
                    continue
                if snode.get("source_type") in ("ai_generated_summary", "internal_research_output"):
                    continue
                resolved_roots.update(source_to_roots.get(sref_str, [sref_str]))
            else:
                resolved_roots.add(sref_str)

        if inaccessible_supp:
            violations.append({
                "code": "INACCESSIBLE_SUPPORTING_EVIDENCE",
                "detail": f"Claim {cid!r} relies on inaccessible/unretrieved supporting source(s).",
                "evidence": {"claim_id": cid, "inaccessible_sources": inaccessible_supp},
            })

        # Check claimed source independence vs graph-resolved independent roots
        si = cl.get("source_independence")
        claimed_indep = None
        if isinstance(si, dict) and "independent_root_count" in si:
            claimed_indep = int(si["independent_root_count"])
        if claimed_indep is not None and sources_by_id and claimed_indep > len(resolved_roots):
            violations.append({
                "code": "CLAIM_SOURCE_INDEPENDENCE_INFLATED",
                "detail": (
                    f"Claim {cid!r} claims {claimed_indep} independent source(s), but source lineage "
                    f"resolves to only {len(resolved_roots)} independent root(s): {sorted(resolved_roots)}."
                ),
                "evidence": {"claim_id": cid, "claimed": claimed_indep, "resolved": len(resolved_roots), "roots": sorted(resolved_roots)},
            })

        # Determine strict maximum permitted confidence rank for this claim
        max_rank = eq_rank
        if vstat in ("refuted",):
            max_rank = 0
        elif vstat in ("unverified",) or etype == "speculative" or inaccessible_supp:
            max_rank = min(max_rank, 1)  # low max
        elif vstat in ("partially_verified", "disputed") or etype == "inferred":
            max_rank = min(max_rank, 2)  # moderate max

        # Contradictory evidence rule
        has_reconciled_dates = bool(cl.get("distinct_event_reconciliation", False))
        if contra:
            if vstat == "verified" and not has_reconciled_dates:
                violations.append({
                    "code": "UNRESOLVED_HISTORICAL_CONTRADICTION",
                    "detail": (
                        f"Claim {cid!r} lists contradictory source(s) ({len(contra)}) yet is marked "
                        "'verified' without distinct-event reconciliation or 'disputed' status."
                    ),
                    "evidence": {"claim_id": cid, "contradictory_sources": contra},
                })
                max_rank = min(max_rank, 1)
            elif not has_reconciled_dates:
                max_rank = min(max_rank, 2)

        # Conflicting dates guard (Phase 7 synthetic case 4)
        if bool(cl.get("has_conflicting_dates", False)) and not has_reconciled_dates:
            violations.append({
                "code": "CONFLICTING_DATES_UNRECONCILED",
                "detail": (
                    f"Claim {cid!r} has conflicting historical dates across sources without explicit "
                    "reconciliation verifying whether they represent different events."
                ),
                "evidence": {"claim_id": cid, "assertion": cl.get("exact_assertion", "")},
            })
            max_rank = min(max_rank, 1)

        # Planned vs. Completed Event guard (Phase 5 & Phase 6)
        if ev_stat in ("planned", "announced"):
            combined_txt = f"{cl.get('exact_assertion', '')} {cl.get('permitted_publication_wording', '')}"
            if PLANNED_COMPLETED_CONFUSION_RE.search(combined_txt) and not bool(cl.get("completion_corroborated", False)):
                violations.append({
                    "code": "PLANNED_EVENT_STATED_AS_COMPLETED",
                    "detail": f"Claim {cid!r} has event_status={ev_stat!r} but wording states it occurred/completed without completion evidence.",
                    "evidence": {"claim_id": cid, "text": combined_txt[:200]},
                })
                max_rank = min(max_rank, 1)

        # Forensic causal mechanism leap guard (e.g., claiming mechanical typewriter slip from visual ink scan alone)
        if bool(cl.get("forensic_mechanism_claimed", False)) and not bool(cl.get("physical_mechanism_evidence_verified", False)):
            if etype == "observed" or CONFIDENCE_RANK.get(declared_conf, 1) > 1:
                violations.append({
                    "code": "UNSUPPORTED_FORENSIC_CAUSATION_CLAIM",
                    "detail": (
                        f"Claim {cid!r} asserts a physical/forensic causal mechanism without direct physical-mechanism "
                        "verification (e.g., visual glyph inspection proves what is on the page, not how the error occurred)."
                    ),
                    "evidence": {"claim_id": cid, "assertion": cl.get("exact_assertion", "")},
                })
                max_rank = min(max_rank, 1)

        # Enforce per-claim confidence ceiling
        declared_rank = CONFIDENCE_RANK.get(declared_conf, 1)
        if declared_rank > max_rank:
            violations.append({
                "code": "CLAIM_CONFIDENCE_EXCEEDS_EVIDENCE",
                "detail": (
                    f"Claim {cid!r} declares confidence '{declared_conf}' which exceeds the evidence ceiling "
                    f"'{RANK_TO_CONFIDENCE[max_rank]}' (quality={eq}, verification={vstat}, epistemic={etype})."
                ),
                "evidence": {
                    "claim_id": cid,
                    "declared_confidence": declared_conf,
                    "max_permitted_confidence": RANK_TO_CONFIDENCE[max_rank],
                },
            })

        if is_central:
            central_max_ranks.append(max_rank)

        evaluated_claims.append({
            "claim_id": cid,
            "is_central_claim": is_central,
            "evidence_quality": eq,
            "verification_status": vstat,
            "epistemic_type": etype,
            "declared_confidence": declared_conf,
            "max_permitted_confidence": RANK_TO_CONFIDENCE[max_rank],
            "resolved_independent_roots": len(resolved_roots),
            "exceeds_evidence": declared_rank > max_rank,
        })

    ceiling_rank = min(central_max_ranks) if central_max_ranks else 0
    central_ceiling = RANK_TO_CONFIDENCE[ceiling_rank]

    # Enforce report-level ceiling: a report cannot be more confident than its central claims
    if declared_report_confidence:
        rep_conf = _norm_conf(declared_report_confidence)
        if CONFIDENCE_RANK.get(rep_conf, 0) > ceiling_rank:
            violations.append({
                "code": "REPORT_CONFIDENCE_EXCEEDS_CENTRAL_CLAIMS",
                "detail": (
                    f"Declared report confidence '{rep_conf}' exceeds the ceiling '{central_ceiling}' "
                    "imposed by the weakest central claim in the claim registry."
                ),
                "evidence": {
                    "declared_report_confidence": rep_conf,
                    "central_claim_ceiling": central_ceiling,
                },
            })

    # Check Executive Summary against central claim ceiling
    exec_sum = _extract_executive_summary(report_text)
    if exec_sum and ceiling_rank <= 1:
        overconf_hits = _scan_regex(exec_sum, EXEC_SUMMARY_OVERCONFIDENT_RE, "exec_summary_overconfidence")
        if overconf_hits:
            violations.append({
                "code": "EXECUTIVE_SUMMARY_EXCEEDS_EVIDENCE_CEILING",
                "detail": (
                    f"Executive Summary uses high-confidence discovery language while central-claim evidence "
                    f"ceiling is '{central_ceiling}'."
                ),
                "evidence": overconf_hits,
            })

    return {
        "mode": "claim_registry_validation",
        "verdict": "PASS_CLAIM_REGISTRY" if not violations else "BLOCK_CLAIM_REGISTRY",
        "claim_count": len(claims),
        "central_claim_count": len(central_max_ranks),
        "central_claim_ceiling": central_ceiling,
        "evaluated_claims": evaluated_claims,
        "blocking_violations": violations,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# MODULE 3: MULTI-DIMENSIONAL HISTORICAL ORIGINALITY AUDIT (PHASE 3)
# ---------------------------------------------------------------------------

def audit_historical_originality(doc: dict, report_text: str = "") -> dict:
    """
    Evaluate originality separately across all 6 historical originality dimensions,
    require an explicit `what_is_claimed_new` statement, enforce the 7-class taxonomy
    (defaulting strictly to `NOVELTY_UNVERIFIED` whenever material research gaps remain
    unresolved), prohibit unjustified numerical probabilities on originality, verify
    archive-accessibility claims, and block failed retrievals treated as negative results.
    """
    violations: list[dict] = []
    warnings: list[dict] = []

    raw_class = str(doc.get("novelty_classification", "")).strip()
    nov_class = LEGACY_NOVELTY_ALIASES.get(raw_class, raw_class)
    if raw_class in LEGACY_NOVELTY_ALIASES:
        warnings.append({
            "code": "LEGACY_NOVELTY_CLASS_ALIAS",
            "detail": f"Legacy class {raw_class!r} normalized to canonical v3 class {nov_class!r}.",
        })

    if nov_class not in ALLOWED_NOVELTY_CLASSES_V3:
        violations.append({
            "code": "INVALID_OR_MISSING_NOVELTY_CLASSIFICATION",
            "detail": f"novelty_classification must be one of {ALLOWED_NOVELTY_CLASSES_V3}; got {raw_class!r}.",
        })

    # 1. Explicit `what_is_claimed_new` statement
    what_new = str(doc.get("what_is_claimed_new", "")).strip()
    if len(what_new) < 15:
        violations.append({
            "code": "MISSING_EXPLICIT_WHAT_IS_CLAIMED_NEW",
            "detail": "Must provide a specific, explicit statement (`what_is_claimed_new`) identifying exactly what is claimed to be new (or stating clearly that nothing new is claimed).",
        })

    # 2. Separate originality across all 6 required dimensions
    orig_dims = doc.get("originality_dimensions")
    missing_dims = []
    dim_summary = {}
    if not isinstance(orig_dims, dict):
        violations.append({
            "code": "MISSING_SIX_ORIGINALITY_DIMENSIONS",
            "detail": f"Must evaluate originality separately across all 6 dimensions: {ORIGINALITY_DIMENSIONS}.",
        })
    else:
        for dim in ORIGINALITY_DIMENSIONS:
            rec = orig_dims.get(dim)
            if not isinstance(rec, dict) or not str(rec.get("status", "")).strip() or not str(rec.get("evidence_basis", "")).strip():
                missing_dims.append(dim)
            else:
                dim_summary[dim] = {
                    "status": rec.get("status"),
                    "is_claimed_new": bool(rec.get("is_claimed_new", False)),
                }
        if missing_dims:
            violations.append({
                "code": "INCOMPLETE_ORIGINALITY_DIMENSIONS",
                "detail": f"Missing separate originality evaluation for dimension(s): {missing_dims}.",
                "evidence": missing_dims,
            })

    # 3. Ban unjustified numerical probabilities assigned to originality
    prob_hits = _scan_regex(report_text, NUMERICAL_ORIGINALITY_PROB_RE, "numerical_originality_probability")
    manifest_prose = f"{what_new} {doc.get('novelty_evidence_summary', '')}"
    prob_hits.extend(_scan_regex(manifest_prose, NUMERICAL_ORIGINALITY_PROB_RE, "numerical_originality_probability"))
    if doc.get("numerical_originality_probability") is not None or prob_hits:
        basis = doc.get("originality_probability_statistical_basis")
        if not isinstance(basis, dict) or not basis.get("sampling_frame") or not basis.get("denominator_verified"):
            violations.append({
                "code": "UNJUSTIFIED_NUMERICAL_ORIGINALITY_PROBABILITY",
                "detail": "Never assign a numerical probability to historical originality without a defensible statistical sampling frame and verified denominator.",
                "evidence": prob_hits or doc.get("numerical_originality_probability"),
            })

    # 4. Archive accessibility verification (catch misclassifying online archives like CEHM-Carso as offline!)
    archive_checks = doc.get("archive_accessibility_checks") or []
    verified_offline_names = set()
    online_archives_unchecked = []
    for ac in archive_checks:
        aname = str(ac.get("archive_name", "")).strip()
        claimed_st = str(ac.get("claimed_status", "")).strip().lower()
        actual_st = str(ac.get("actual_status", claimed_st)).strip().lower()
        checked_url = str(ac.get("checked_url", "")).strip()
        rdate = str(ac.get("retrieval_date", "")).strip()
        queried = bool(ac.get("actually_queried", False))

        if claimed_st == "verified_offline" and actual_st in ("online_searchable", "partially_online"):
            violations.append({
                "code": "ARCHIVE_INCORRECTLY_CLASSIFIED_AS_OFFLINE",
                "detail": f"Archive {aname!r} was classified as offline/non-digitized, but live check shows it is '{actual_st}' ({checked_url}).",
                "evidence": ac,
            })
        elif claimed_st == "verified_offline":
            if not checked_url or not ISO_DATE_RE.match(rdate):
                violations.append({
                    "code": "UNVERIFIED_OFFLINE_ARCHIVE_ASSUMPTION",
                    "detail": f"Archive {aname!r} is claimed offline without a verified institutional URL check and ISO retrieval_date.",
                    "evidence": ac,
                })
            else:
                verified_offline_names.add(aname.lower())
        elif actual_st in ("online_searchable", "partially_online") and not queried:
            online_archives_unchecked.append(aname)

    # Scan report & manifest text for unverified "offline archive" claims
    offline_prose_hits = _scan_regex(
        f"{report_text}\n{doc.get('novelty_evidence_summary', '')}\n"
        + "\n".join(str(x) for x in (doc.get("unresolved_novelty_uncertainties") or [])),
        OFFLINE_ARCHIVE_CLAIM_RE,
        "unverified_offline_archive_claim",
    )
    if offline_prose_hits and not verified_offline_names:
        violations.append({
            "code": "UNVERIFIED_OFFLINE_ARCHIVE_ASSUMPTION",
            "detail": (
                "Report/manifest describes archival holdings as offline/non-digitized/not indexed online "
                "without documented institutional URL verification in `archive_accessibility_checks`."
            ),
            "evidence": offline_prose_hits[:5],
        })

    # 5. Material research gaps -> MUST default to NOVELTY_UNVERIFIED!
    prior_art = doc.get("prior_art_audit") or {}
    prior_attributions = prior_art.get("documented_prior_attributions") or []
    vectors = prior_art.get("vectors") or {}
    incomplete_vectors = [
        v for v, rec in vectors.items()
        if not isinstance(rec, dict) or str(rec.get("status", "")).lower() != "checked_complete"
    ]
    failed_searches = prior_art.get("failed_or_inaccessible_searches") or []
    trunc_gaps = prior_art.get("api_truncation_or_pagination_gaps") or []
    open_cat_only = bool(prior_art.get("open_catalogue_status_only", False))
    indep_ext = bool(prior_art.get("independent_external_verification", False))
    same_folder_key = bool(prior_art.get("same_folder_key_or_solution_present", False))

    # Check individual retrieval attempts inside prior_art_audit
    for ret in (prior_art.get("retrieval_attempts") or []):
        rstat = str(ret.get("retrieval_status", "success")).lower()
        if rstat in FAILED_RETRIEVAL_STATUSES and bool(ret.get("treated_as_negative_result", False)):
            violations.append({
                "code": "FAILED_RETRIEVAL_TREATED_AS_NEGATIVE_RESULT",
                "detail": f"Prior-art retrieval '{ret.get('target', 'unknown')}' failed ({rstat}) and was erroneously treated as a negative result.",
                "evidence": ret,
            })

    material_gaps = []
    if incomplete_vectors:
        material_gaps.append(f"incomplete_prior_art_vectors: {incomplete_vectors}")
    if failed_searches:
        material_gaps.append(f"failed_or_inaccessible_searches: {len(failed_searches)}")
    if trunc_gaps:
        material_gaps.append(f"api_truncation_or_pagination_gaps: {len(trunc_gaps)}")
    if online_archives_unchecked:
        material_gaps.append(f"searchable_online_archives_not_queried: {online_archives_unchecked}")
    if open_cat_only:
        material_gaps.append("open_catalogue_status_only")

    # Enforce strict NOVELTY_UNVERIFIED default whenever material gaps remain unresolved
    if material_gaps and nov_class in ("VERIFIED_FIRST_PUBLICATION", "POTENTIALLY_NOVEL"):
        violations.append({
            "code": "MATERIAL_GAPS_REQUIRE_NOVELTY_UNVERIFIED",
            "detail": (
                f"Material research gaps remain unresolved ({material_gaps}); novelty MUST default to "
                f"'NOVELTY_UNVERIFIED' rather than {nov_class!r}."
            ),
            "evidence": material_gaps,
        })

    # Prior attribution rules (including distinguishing NEW_HISTORICAL_INTERPRETATION and NEW_CORROBORATING_EVIDENCE)
    if prior_attributions:
        if nov_class in ("VERIFIED_FIRST_PUBLICATION", "POTENTIALLY_NOVEL"):
            violations.append({
                "code": "PRIOR_ATTRIBUTION_CONTRADICTS_NOVELTY_CLAIM",
                "detail": (
                    f"Documented prior attribution ({len(prior_attributions)} record(s)) invalidates {nov_class!r}. "
                    "Use INDEPENDENT_REDISCOVERY, PREVIOUSLY_DOCUMENTED, NEW_HISTORICAL_INTERPRETATION, or NEW_CORROBORATING_EVIDENCE."
                ),
                "evidence": prior_attributions,
            })
        elif nov_class == "NEW_HISTORICAL_INTERPRETATION":
            # Verify archival/published material is NOT claimed new while interpretation IS
            if isinstance(orig_dims, dict):
                mat_new = bool((orig_dims.get("archival_material") or {}).get("is_claimed_new", False))
                pub_new = bool((orig_dims.get("published_historical_information") or {}).get("is_claimed_new", False))
                int_new = bool((orig_dims.get("historical_interpretation") or {}).get("is_claimed_new", False))
                if mat_new or pub_new or not int_new:
                    violations.append({
                        "code": "MISALIGNED_INTERPRETATION_ORIGINALITY_DIMENSIONS",
                        "detail": (
                            "NEW_HISTORICAL_INTERPRETATION requires archival_material and published_historical_information "
                            "to have is_claimed_new=false and historical_interpretation to have is_claimed_new=true."
                        ),
                    })
    else:
        if nov_class == "VERIFIED_FIRST_PUBLICATION" and not indep_ext:
            violations.append({
                "code": "MISSING_INDEPENDENT_EXTERNAL_VERIFICATION",
                "detail": "VERIFIED_FIRST_PUBLICATION requires independent external verification.",
            })

    # Circular blind-recovery check when key sheet is in the exact same archival folder
    same_folder_detected = same_folder_key or bool(SAME_FOLDER_KEY_PROSE_RE.search(report_text or ""))
    if same_folder_detected and report_text:
        circ_hits = _scan_regex(report_text, CIRCULAR_BLIND_RECOVERY_RE, "circular_blind_recovery")
        if circ_hits and not bool(prior_art.get("blind_parameter_isolation_verified", False)):
            violations.append({
                "code": "CIRCULAR_BLIND_RECOVERY_CLAIM",
                "detail": (
                    "Report claims blind key recovery ('zero use of key sheet') despite a contemporaneous key sheet "
                    "existing in the same archival folder and cipher geometry/block boundaries leaking from it."
                ),
                "evidence": circ_hits,
            })

    # Compute recommended classification
    if prior_attributions:
        if nov_class in ("NEW_HISTORICAL_INTERPRETATION", "NEW_CORROBORATING_EVIDENCE", "INDEPENDENT_REDISCOVERY", "PREVIOUSLY_DOCUMENTED"):
            rec_class = nov_class
        else:
            rec_class = "INDEPENDENT_REDISCOVERY"
    elif material_gaps:
        rec_class = "NOVELTY_UNVERIFIED"
    elif nov_class == "VERIFIED_FIRST_PUBLICATION" and not indep_ext:
        rec_class = "POTENTIALLY_NOVEL"
    else:
        rec_class = nov_class if nov_class in ALLOWED_NOVELTY_CLASSES_V3 else "NOVELTY_UNVERIFIED"

    return {
        "mode": "historical_originality_audit",
        "verdict": "PASS_ORIGINALITY_AUDIT" if not violations else "BLOCK_ORIGINALITY_AUDIT",
        "declared_novelty_classification": nov_class or "MISSING",
        "recommended_novelty_classification": rec_class,
        "what_is_claimed_new": what_new,
        "originality_dimensions_summary": dim_summary,
        "material_research_gaps": material_gaps,
        "same_folder_key_or_solution_present": same_folder_key,
        "blocking_violations": violations,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# MODULE 4: ADVERSARIAL HISTORICAL REVIEW (PHASE 5)
# ---------------------------------------------------------------------------

def audit_adversarial_review(review_doc: dict | None, report_text: str = "") -> dict:
    """
    Validate completion of the dedicated 9-question adversarial historical review,
    track unresolved objections, verify that unresolved/narrowed objections remain
    visibly surfaced in the final report, and flag critical unresolved objections.
    """
    violations: list[dict] = []
    warnings: list[dict] = []

    if not isinstance(review_doc, dict):
        return {
            "mode": "adversarial_historical_review",
            "verdict": "BLOCK_MISSING_ADVERSARIAL_REVIEW",
            "questions_completed": 0,
            "unresolved_objections": [],
            "blocking_violations": [{
                "code": "MISSING_ADVERSARIAL_HISTORICAL_REVIEW",
                "detail": f"Must complete a dedicated 9-question adversarial review before publication: {REQUIRED_ADVERSARIAL_QUESTIONS}.",
            }],
            "warnings": [],
        }

    questions = review_doc.get("questions") or {}
    missing_q = []
    weak_q = []
    unresolved = []
    hidden_unresolved = []
    critical_unresolved = []

    for qid in REQUIRED_ADVERSARIAL_QUESTIONS:
        qrec = questions.get(qid)
        if not isinstance(qrec, dict):
            missing_q.append(qid)
            continue
        obj = str(qrec.get("strongest_objection", "")).strip()
        rstat = str(qrec.get("resolution_status", "")).strip().lower()
        sev = str(qrec.get("severity", "major")).strip().lower()
        ev = str(qrec.get("resolution_evidence", "")).strip()

        if len(obj) < 12 or WEAK_OBJECTION_RE.match(obj):
            weak_q.append({"question_id": qid, "strongest_objection": obj})
        if rstat not in ("resolved", "narrowed", "unresolved"):
            missing_q.append(f"{qid} (invalid resolution_status={rstat!r})")
            continue
        if not ev:
            weak_q.append({"question_id": qid, "reason": "missing resolution_evidence"})

        if rstat in ("unresolved", "narrowed"):
            entry = {
                "question_id": qid,
                "severity": sev,
                "resolution_status": rstat,
                "strongest_objection": obj,
                "resolution_evidence": ev,
            }
            unresolved.append(entry)
            if rstat == "unresolved" and sev == "critical":
                critical_unresolved.append(entry)

            # Unresolved objections MUST remain visible in the final report!
            anchor = str(qrec.get("visible_in_report_phrase", "")).strip()
            if report_text:
                if not anchor or anchor.lower() not in report_text.lower():
                    hidden_unresolved.append({
                        "question_id": qid,
                        "resolution_status": rstat,
                        "expected_report_phrase": anchor or "(missing visible_in_report_phrase)",
                    })

    if missing_q:
        violations.append({
            "code": "INCOMPLETE_ADVERSARIAL_REVIEW",
            "detail": f"Adversarial review is missing required skeptical question(s): {missing_q}.",
            "evidence": missing_q,
        })
    if weak_q:
        violations.append({
            "code": "SHALLOW_OR_PRO_FORMA_ADVERSARIAL_REVIEW",
            "detail": "One or more adversarial review questions lack a substantive skeptical objection or resolution rationale.",
            "evidence": weak_q,
        })
    if hidden_unresolved:
        violations.append({
            "code": "UNRESOLVED_OBJECTION_HIDDEN_FROM_REPORT",
            "detail": "Unresolved or narrowed adversarial objections MUST remain visibly stated in the final report.",
            "evidence": hidden_unresolved,
        })
    if critical_unresolved:
        warnings.append({
            "code": "CRITICAL_UNRESOLVED_ADVERSARIAL_OBJECTIONS",
            "detail": f"{len(critical_unresolved)} critical adversarial objection(s) remain unresolved and restrict publication eligibility.",
            "evidence": critical_unresolved,
        })

    return {
        "mode": "adversarial_historical_review",
        "verdict": "PASS_ADVERSARIAL_REVIEW" if not violations else "BLOCK_ADVERSARIAL_REVIEW",
        "questions_completed": len(REQUIRED_ADVERSARIAL_QUESTIONS) - len(missing_q),
        "unresolved_or_narrowed_count": len(unresolved),
        "critical_unresolved_count": len(critical_unresolved),
        "unresolved_objections": unresolved,
        "blocking_violations": violations,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# MODULE 5: COMBINED HISTORICAL INTEGRITY + TEXT PROSE AUDIT (PHASES 2–6)
# ---------------------------------------------------------------------------

def run_full_historical_audit(doc: dict, report_text: str = "") -> dict:
    """
    Execute all 4 v3.0 historical-integrity modules plus Phase 6 automated prose checks
    (unsupported superlatives, forensic causation leaps, executive summary vs caveats).
    Returns unified violations, warnings, and publication_eligibility impact.
    """
    sources = doc.get("source_lineage") or []
    sources_by_id = {str(s.get("source_id", "")).strip(): s for s in sources if isinstance(s, dict) and s.get("source_id")}
    claimed_groups = doc.get("claimed_independent_source_groups") or []

    lineage_res = audit_source_lineage(sources, claimed_groups)
    claims_res = validate_claim_registry(
        claims=doc.get("claim_registry") or [],
        lineage_result=lineage_res,
        sources_by_id=sources_by_id,
        declared_report_confidence=doc.get("overall_report_confidence") or doc.get("executive_summary_confidence"),
        report_text=report_text,
    )
    orig_res = audit_historical_originality(doc, report_text=report_text)
    adv_res = audit_adversarial_review(doc.get("adversarial_review"), report_text=report_text)

    prose_violations: list[dict] = []
    prose_warnings: list[dict] = []

    if report_text:
        # 1. Unsupported superlatives
        allowed_sup = {str(x).lower() for x in (doc.get("verified_superlatives") or [])}
        sup_hits = []
        for code, pat in UNSUPPORTED_SUPERLATIVE_PATTERNS:
            for h in _scan_regex(report_text, pat, code):
                if h["matched_text"].lower() not in allowed_sup:
                    sup_hits.append(h)
        if sup_hits:
            prose_violations.append({
                "code": "UNSUPPORTED_SUPERLATIVE_DETECTED",
                "detail": "Report contains dramatic or unverified superlatives ('flagship', 'monumental', 'groundbreaking', 'unprecedented', etc.) without primary-source justification.",
                "evidence": sup_hits,
            })

        # 2. Unsupported forensic causation leaps in prose
        for_hits = _scan_regex(report_text, FORENSIC_CAUSATION_LEAP_RE, "forensic_causation_leap")
        if for_hits:
            prose_violations.append({
                "code": "UNSUPPORTED_FORENSIC_CAUSATION_CLAIM",
                "detail": "Report presents visual glyph inspection as proof of mechanical typewriter causation without physical mechanism evidence.",
                "evidence": for_hits,
            })

        # 3. Warnings/critical objections cannot be hidden in an appendix while Executive Summary omits them
        exec_sum = _extract_executive_summary(report_text).lower()
        if orig_res.get("material_research_gaps") or adv_res.get("critical_unresolved_count", 0) > 0:
            has_top_caveat = any(
                kw in exec_sum
                for kw in ("novelty_unverified", "unverified", "unchecked", "unresolved", "limitation", "caveat", "not verified", "incomplete")
            )
            if not has_top_caveat:
                prose_violations.append({
                    "code": "WARNINGS_BURIED_OUTSIDE_EXECUTIVE_SUMMARY",
                    "detail": "Material research gaps or critical unresolved objections exist but are omitted from the Executive Summary / top notice.",
                })

    all_violations = (
        lineage_res.get("blocking_violations", [])
        + claims_res.get("blocking_violations", [])
        + orig_res.get("blocking_violations", [])
        + adv_res.get("blocking_violations", [])
        + prose_violations
    )
    all_warnings = (
        lineage_res.get("warnings", [])
        + claims_res.get("warnings", [])
        + orig_res.get("warnings", [])
        + adv_res.get("warnings", [])
        + prose_warnings
    )

    # Phase 6 rule: Warnings MUST affect publication eligibility!
    critical_unres = adv_res.get("critical_unresolved_count", 0)
    if all_violations:
        eligibility = "BLOCKED"
    elif critical_unres > 0 or len(all_warnings) >= 2:
        # Allowed ONLY if novelty is already conservatively downgraded (not claiming verified priority) AND caveats are upfront
        if orig_res.get("declared_novelty_classification") in ("VERIFIED_FIRST_PUBLICATION", "POTENTIALLY_NOVEL"):
            eligibility = "BLOCKED"
            all_violations.append({
                "code": "WARNINGS_BLOCK_ELEVATED_NOVELTY_ELIGIBILITY",
                "detail": (
                    "Active warnings or critical unresolved adversarial objections prevent publishing under "
                    f"{orig_res.get('declared_novelty_classification')!r}. Downgrade scope/novelty and resolve objections."
                ),
            })
        else:
            eligibility = "ELIGIBLE_WITH_DOWNGRADED_SCOPE"
    elif len(all_warnings) == 1:
        eligibility = "ELIGIBLE_WITH_MANDATORY_CAVEATS"
    else:
        eligibility = "ELIGIBLE"

    return {
        "mode": "full_historical_research_integrity_audit",
        "publication_eligibility": eligibility,
        "verdict": "PASS_HISTORICAL_INTEGRITY" if eligibility != "BLOCKED" else "BLOCK_HISTORICAL_INTEGRITY",
        "blocking_violation_count": len(all_violations),
        "warning_count": len(all_warnings),
        "central_claim_ceiling": claims_res.get("central_claim_ceiling"),
        "declared_novelty_classification": orig_res.get("declared_novelty_classification"),
        "recommended_novelty_classification": orig_res.get("recommended_novelty_classification"),
        "effective_independent_root_sources": lineage_res.get("effective_independent_root_count"),
        "raw_sources": lineage_res.get("raw_source_count"),
        "modules": {
            "source_lineage": lineage_res,
            "claim_registry": claims_res,
            "originality_audit": orig_res,
            "adversarial_review": adv_res,
        },
        "blocking_violations": all_violations,
        "warnings": all_warnings,
    }


def main():
    ap = argparse.ArgumentParser(
        description="Uncover v3.0 Historical Research Integrity Engine (Claim Registry, 6-Dim/7-Class Originality, Source Lineage Graph & 9-Question Adversarial Review)."
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    for name, help_txt in [
        ("claim-registry", "Validate structured 11-field claim registry and central-claim confidence ceiling."),
        ("originality-audit", "Audit 6 originality dimensions, 7-class taxonomy, archive accessibility & retrieval hygiene."),
        ("source-lineage", "Audit directed source derivation graph, physical collection collapsing & N_eff."),
        ("adversarial-review", "Audit mandatory 9-question adversarial historical review and visible objection surfacing."),
        ("full-audit", "Run all 4 historical integrity modules + Phase 6 prose checks and compute publication eligibility."),
    ]:
        p = sub.add_parser(name, help=help_txt)
        p.add_argument("--input", required=True, help="Path to structured JSON input manifest.")
        p.add_argument("--report", help="Optional path to draft Markdown report for prose/visibility checks.")

    args = ap.parse_args()
    doc = json.loads(Path(args.input).read_text(encoding="utf-8"))
    report_text = Path(args.report).read_text(encoding="utf-8") if args.report else str(doc.get("report_text", ""))

    if args.cmd == "source-lineage":
        out = audit_source_lineage(
            doc.get("source_lineage", []),
            doc.get("claimed_independent_source_groups", []),
        )
    elif args.cmd == "claim-registry":
        sources = doc.get("source_lineage") or []
        sby = {str(s.get("source_id", "")).strip(): s for s in sources if isinstance(s, dict) and s.get("source_id")}
        lin = audit_source_lineage(sources) if sources else None
        out = validate_claim_registry(
            doc.get("claim_registry", []),
            lineage_result=lin,
            sources_by_id=sby,
            declared_report_confidence=doc.get("overall_report_confidence") or doc.get("executive_summary_confidence"),
            report_text=report_text,
        )
    elif args.cmd == "originality-audit":
        out = audit_historical_originality(doc, report_text=report_text)
    elif args.cmd == "adversarial-review":
        out = audit_adversarial_review(doc.get("adversarial_review"), report_text=report_text)
    else:
        out = run_full_historical_audit(doc, report_text=report_text)

    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
