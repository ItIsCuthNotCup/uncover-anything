#!/usr/bin/env python3
"""
bitemporal_graph.py — Local-First SQLite Bi-Temporal Knowledge Graph (Graphiti-
inspired), Chronological Temporal Connected Components (Time-Forest), and
Span-Grounded Contradiction Detector.

Every edge records two timelines:
  - Valid Time: valid_from, valid_to (when the fact held in the real world)
  - Transaction Time: ingested_at, superseded_at (when the system recorded it)
Plus mandatory verbatim source citations (source_id, source_hash, verbatim_span, page_ref).

Zero mandatory external dependencies (pure Python 3.10+ stdlib + sqlite3).
"""

import argparse
import collections
import datetime
import json
import sqlite3
import sys
from pathlib import Path


EXCLUSIVE_PREDICATES = {
    "located_at", "alibi_location", "residence", "sole_director_of",
    "sole_owner_of", "marital_status", "employment_primary", "status",
}


def init_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS edges (
            edge_id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT NOT NULL,
            predicate TEXT NOT NULL,
            object TEXT NOT NULL,
            polarity TEXT NOT NULL DEFAULT 'positive',
            valid_from TEXT NOT NULL,
            valid_to TEXT,
            ingested_at TEXT NOT NULL,
            superseded_at TEXT,
            source_id TEXT NOT NULL,
            source_hash TEXT DEFAULT '',
            page_ref TEXT DEFAULT '',
            verbatim_span TEXT NOT NULL,
            confidence REAL DEFAULT 1.0
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_subj_pred ON edges(subject, predicate)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_valid ON edges(valid_from, valid_to)")
    conn.commit()
    return conn


def intervals_overlap(s1: str, e1: str | None, s2: str, e2: str | None) -> bool:
    """Half-open [valid_from, valid_to) ISO-8601 interval overlap (adjacent boundary e1 == s2 does NOT overlap)."""
    end1 = e1 if e1 else "9999-12-31T23:59:59Z"
    end2 = e2 if e2 else "9999-12-31T23:59:59Z"
    if s1 == end1 and s2 == end2:
        return s1 == s2
    if s1 == end1:
        return s2 <= s1 < end2
    if s2 == end2:
        return s1 <= s2 < end1
    return s1 < end2 and s2 < end1


def cmd_ingest(args) -> dict:
    conn = init_db(Path(args.db))
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    facts = payload["edges"] if isinstance(payload, dict) and "edges" in payload else payload
    now_iso = args.ingested_at or datetime.datetime.now(datetime.timezone.utc).isoformat()

    inserted = 0
    superseded_edges = []

    for f in facts:
        subj = str(f["subject"]).strip()
        pred = str(f["predicate"]).strip().lower()
        obj = str(f["object"]).strip()
        pol = str(f.get("polarity", "positive")).strip().lower()
        v_from = str(f["valid_from"]).strip()
        v_to = str(f["valid_to"]).strip() if f.get("valid_to") else None
        src_id = str(f["source_id"]).strip()
        src_hash = str(f.get("source_hash", "")).strip()
        page_ref = str(f.get("page_ref", "")).strip()
        span = str(f["verbatim_span"]).strip()
        conf = float(f.get("confidence", 1.0))

        # Non-destructive supersession: if auto-supersede is enabled and a later state
        # starts strictly after an open-ended earlier exclusive edge, close the old edge's valid_to!
        if args.auto_supersede and pred in EXCLUSIVE_PREDICATES and pol == "positive":
            open_rows = conn.execute(
                "SELECT edge_id, object, valid_from FROM edges "
                "WHERE subject=? AND predicate=? AND polarity='positive' AND valid_to IS NULL AND valid_from < ?",
                (subj, pred, v_from),
            ).fetchall()
            for r in open_rows:
                if r["object"] != obj:
                    if not args.dry_run:
                        conn.execute(
                            "UPDATE edges SET valid_to=?, superseded_at=? WHERE edge_id=?",
                            (v_from, now_iso, r["edge_id"]),
                        )
                    superseded_edges.append({
                        "closed_edge_id": r["edge_id"],
                        "subject": subj,
                        "predicate": pred,
                        "old_object": r["object"],
                        "new_object": obj,
                        "closed_valid_to": v_from,
                    })

        if not args.dry_run:
            conn.execute(
                """INSERT INTO edges
                   (subject, predicate, object, polarity, valid_from, valid_to, ingested_at, source_id, source_hash, page_ref, verbatim_span, confidence)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (subj, pred, obj, pol, v_from, v_to, now_iso, src_id, src_hash, page_ref, span, conf),
            )
        inserted += 1

    if not args.dry_run:
        conn.commit()
    conn.close()
    return {
        "mode": "bitemporal_ingest",
        "db": str(Path(args.db).resolve()),
        "dry_run": args.dry_run,
        "edges_ingested": inserted,
        "non_destructive_supersessions": len(superseded_edges),
        "superseded_details": superseded_edges,
    }


def cmd_query_as_of(args) -> dict:
    conn = init_db(Path(args.db))
    as_of = args.as_of
    known_as_of = args.known_as_of

    sql = "SELECT * FROM edges WHERE valid_from <= ? AND (valid_to IS NULL OR valid_to > ?)"
    params = [as_of, as_of]
    if known_as_of:
        sql += " AND ingested_at <= ?"
        params.append(known_as_of)
    if args.subject:
        sql += " AND LOWER(subject) = LOWER(?)"
        params.append(args.subject)
    if args.predicate:
        sql += " AND LOWER(predicate) = LOWER(?)"
        params.append(args.predicate)
    sql += " ORDER BY valid_from ASC, edge_id ASC"

    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    conn.close()
    return {
        "mode": "query_as_of",
        "as_of_valid_time": as_of,
        "known_as_of_transaction_time": known_as_of,
        "matching_edges": len(rows),
        "edges": rows,
    }


def cmd_temporal_components(args) -> dict:
    """
    Chronological Temporal Connected Components up to `--cutoff` date.
    Never leaks edges whose valid_from > cutoff backward into earlier network snapshots!
    """
    conn = init_db(Path(args.db))
    rows = conn.execute(
        "SELECT subject, predicate, object, valid_from, valid_to, source_id FROM edges "
        "WHERE polarity='positive' AND valid_from <= ? ORDER BY valid_from ASC",
        (args.cutoff,),
    ).fetchall()
    conn.close()

    adj = collections.defaultdict(set)
    nodes = set()
    active_edges = 0
    for r in rows:
        if args.active_only and r["valid_to"] is not None and r["valid_to"] <= args.cutoff:
            continue
        u, v = r["subject"], r["object"]
        adj[u].add(v)
        adj[v].add(u)
        nodes.add(u)
        nodes.add(v)
        active_edges += 1

    visited = set()
    components = []
    for n in sorted(nodes):
        if n in visited:
            continue
        comp = []
        q = collections.deque([n])
        visited.add(n)
        while q:
            cur = q.popleft()
            comp.append(cur)
            for nb in sorted(adj[cur]):
                if nb not in visited:
                    visited.add(nb)
                    q.append(nb)
        components.append(sorted(comp))

    components.sort(key=lambda c: (-len(c), c[0]))
    return {
        "mode": "temporal_connected_components",
        "cutoff_valid_time": args.cutoff,
        "active_only": args.active_only,
        "edges_included": active_edges,
        "node_count": len(nodes),
        "component_count": len(components),
        "components": components,
    }


def cmd_detect_contradictions(args) -> dict:
    """
    Span-grounded contradiction detector across all ingested facts:
      1. Exclusive-predicate clash (same subject + exclusive predicate + DIFFERENT objects
         during overlapping valid-time windows, e.g., witness alibi vs digital location log).
      2. Explicit polarity clash (same subject + predicate + object with positive vs negative
         assertions during overlapping valid-time windows).
    Every contradiction links both exact verbatim source spans and page references!
    """
    conn = init_db(Path(args.db))
    rows = [dict(r) for r in conn.execute("SELECT * FROM edges ORDER BY subject, predicate, valid_from").fetchall()]
    conn.close()

    by_sp = collections.defaultdict(list)
    for r in rows:
        by_sp[(r["subject"].lower(), r["predicate"].lower())].append(r)

    contradictions = []
    for (subj_l, pred_l), grp in by_sp.items():
        for i in range(len(grp)):
            a = grp[i]
            for j in range(i + 1, len(grp)):
                b = grp[j]
                if not intervals_overlap(a["valid_from"], a["valid_to"], b["valid_from"], b["valid_to"]):
                    continue
                # Type 1: Direct positive/negative negation on same triple
                if a["object"].lower() == b["object"].lower() and a["polarity"] != b["polarity"]:
                    contradictions.append({
                        "contradiction_type": "DIRECT_POLARITY_CONFLICT",
                        "subject": a["subject"],
                        "predicate": a["predicate"],
                        "object": a["object"],
                        "claim_a": {
                            "edge_id": a["edge_id"], "polarity": a["polarity"],
                            "valid_window": [a["valid_from"], a["valid_to"]],
                            "source_id": a["source_id"], "page_ref": a["page_ref"],
                            "verbatim_span": a["verbatim_span"],
                        },
                        "claim_b": {
                            "edge_id": b["edge_id"], "polarity": b["polarity"],
                            "valid_window": [b["valid_from"], b["valid_to"]],
                            "source_id": b["source_id"], "page_ref": b["page_ref"],
                            "verbatim_span": b["verbatim_span"],
                        },
                    })
                # Type 2: Exclusive predicate claiming two incompatible values simultaneously
                elif (
                    pred_l in EXCLUSIVE_PREDICATES
                    and a["polarity"] == "positive"
                    and b["polarity"] == "positive"
                    and a["object"].lower() != b["object"].lower()
                ):
                    contradictions.append({
                        "contradiction_type": "EXCLUSIVE_VALUE_OVERLAP_CONFLICT",
                        "subject": a["subject"],
                        "predicate": a["predicate"],
                        "conflicting_objects": [a["object"], b["object"]],
                        "claim_a": {
                            "edge_id": a["edge_id"], "object": a["object"],
                            "valid_window": [a["valid_from"], a["valid_to"]],
                            "source_id": a["source_id"], "page_ref": a["page_ref"],
                            "verbatim_span": a["verbatim_span"],
                        },
                        "claim_b": {
                            "edge_id": b["edge_id"], "object": b["object"],
                            "valid_window": [b["valid_from"], b["valid_to"]],
                            "source_id": b["source_id"], "page_ref": b["page_ref"],
                            "verbatim_span": b["verbatim_span"],
                        },
                    })

    return {
        "mode": "detect_contradictions",
        "edges_scanned": len(rows),
        "contradictions_found": len(contradictions),
        "contradictions": contradictions,
    }


def main():
    ap = argparse.ArgumentParser(description="Local-first SQLite Bi-Temporal Knowledge Graph & Contradiction Detector.")
    ap.add_argument("--db", required=True, help="Path to local SQLite bi-temporal graph database.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_in = sub.add_parser("ingest", help="Ingest bi-temporal edges from JSON with non-destructive supersession.")
    p_in.add_argument("--input", required=True, help="JSON file of bi-temporal edge objects.")
    p_in.add_argument("--ingested-at", default=None, help="Optional explicit ISO-8601 transaction timestamp.")
    p_in.add_argument("--auto-supersede", action="store_true", help="Auto-close open earlier exclusive edges when newer state starts strictly later.")
    p_in.add_argument("--dry-run", action="store_true")

    p_q = sub.add_parser("query-as-of", help="Exact point-in-time query over valid time (and optional transaction time).")
    p_q.add_argument("--as-of", required=True, help="ISO-8601 valid-time timestamp (e.g. 1998-10-04).")
    p_q.add_argument("--known-as-of", default=None, help="Optional ISO-8601 transaction-time cutoff.")
    p_q.add_argument("--subject", default=None)
    p_q.add_argument("--predicate", default=None)

    p_tc = sub.add_parser("temporal-components", help="Chronological Temporal Connected Components up to cutoff date.")
    p_tc.add_argument("--cutoff", required=True, help="ISO-8601 cutoff date (never leaks future edges backward).")
    p_tc.add_argument("--active-only", action="store_true", help="Include only edges still active at cutoff.")

    sub.add_parser("detect-contradictions", help="Find overlapping temporal & polarity contradictions linked to verbatim spans.")

    args = ap.parse_args()
    if args.cmd == "ingest":
        out = cmd_ingest(args)
    elif args.cmd == "query-as-of":
        out = cmd_query_as_of(args)
    elif args.cmd == "temporal-components":
        out = cmd_temporal_components(args)
    else:
        out = cmd_detect_contradictions(args)

    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
