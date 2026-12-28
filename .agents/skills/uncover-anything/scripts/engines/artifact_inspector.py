#!/usr/bin/env python3
"""
artifact_inspector.py — Universal Zero-Dependency Forensic Artifact Inspector.

Inspects real-world investigative files using pure Python 3.10+ stdlib:
  - PDFs (version, %%EOF edit count, /Info + XMP metadata, timestamp mismatches,
    bounded FlateDecode text extraction, black-box redaction-layer overlap check)
  - Office Open XML (.docx/.xlsx/.pptx) & EPUB (core/app metadata, DOCX tracked
    changes w:del/w:ins & comments, XLSX hidden/veryHidden sheets & comments,
    PPTX speaker notes)
  - ZIP / TAR / GZ archives (member inventory, zip-bomb & path-traversal checks)
  - SQLite databases (strictly read-only URI mode=ro, schema, row counts, WAL check)
  - EML emails (headers, From/Reply-To/Return-Path mismatches, Received hop chain,
    SPF/DKIM/DMARC auth headers, attachment SHA-256)
  - HTML & HAR captures (metadata, JSON-LD, hidden HTML comments, external origins)
  - Images & binaries (magic-vs-extension mismatch, JPEG/PNG trailing EOF payload
    detection, PNG tEXt/iTXt/zTXt & JPEG COM metadata, optional PIL EXIF)

Zero mandatory third-party packages. Never executes target content.
"""

from __future__ import annotations

import argparse
import email
import email.policy
import hashlib
import json
import re
import sqlite3
import struct
import sys
import tarfile
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

try:
    from PIL import ExifTags, Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

MAX_DECOMPRESS_BYTES = 2 * 1024 * 1024  # 2 MiB per stream safety cap


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sniff_format(path: Path) -> tuple[str, str]:
    """Return (magic_format, ext_format) from leading bytes + extension."""
    ext = path.suffix.lower()
    with path.open("rb") as fh:
        head = fh.read(32)
    if head.startswith(b"%PDF-"):
        return "pdf", ext
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", ext
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg", ext
    if head.startswith((b"II*\x00", b"MM\x00*")):
        return "tiff", ext
    if head.startswith(b"GIF87a") or head.startswith(b"GIF89a"):
        return "gif", ext
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return "webp", ext
    if head.startswith(b"SQLite format 3\x00"):
        return "sqlite", ext
    if head.startswith(b"PK\x03\x04"):
        if ext in (".docx", ".xlsx", ".pptx", ".epub", ".odt", ".ods", ".odp"):
            return f"zip_{ext[1:]}", ext
        return "zip", ext
    if head.startswith(b"\x1f\x8b"):
        return "gzip", ext
    if ext in (".tar", ".tgz", ".tar.gz", ".tbz2", ".txz") or tarfile.is_tarfile(path):
        return "tar", ext
    if ext == ".eml":
        return "eml", ext
    if ext == ".har":
        return "har", ext
    if ext in (".html", ".htm"):
        return "html", ext
    # Check text sniff for EML / HTML / HAR
    sample = head.decode("utf-8", errors="ignore").lstrip()
    if sample.lower().startswith(("<!doctype html", "<html")):
        return "html", ext
    if ext in (".txt", ".md", ".csv", ".tsv", ".json", ".xml", ".atf", ".lean", ".py"):
        return "text", ext
    try:
        full_head = path.read_bytes()[:1024]
        if b"\x00" not in full_head:
            txt = full_head.decode("utf-8", errors="ignore")
            if re.search(r"^(From|Received|Return-Path|Message-ID):", txt, re.M):
                return "eml", ext
            return "text", ext
    except OSError:
        pass
    return "binary", ext


# ---------------------------------------------------------------------------
# 1. PDF Forensic Inspector (Pure Stdlib)
# ---------------------------------------------------------------------------

def _unescape_pdf_str(raw: bytes) -> str:
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", errors="replace")
    if raw.startswith(b"\xff\xfe"):
        return raw[2:].decode("utf-16-le", errors="replace")
    return raw.decode("latin-1", errors="replace")


def inspect_pdf(path: Path, extract_text_path: Path | None = None) -> dict[str, Any]:
    raw = path.read_bytes()
    m_ver = re.match(rb"%PDF-([0-9]+\.[0-9]+)", raw[:32])
    version = m_ver.group(1).decode("ascii") if m_ver else "unknown"
    eof_count = len(re.findall(rb"%%EOF\b", raw))
    page_count_est = len(re.findall(rb"/Type\s*/Page\b(?!s)", raw))

    # Extract /Info metadata fields
    info: dict[str, str] = {}
    for field in (b"Title", b"Author", b"Subject", b"Keywords", b"Creator", b"Producer", b"CreationDate", b"ModDate"):
        m = re.search(rb"/" + field + rb"\s*\(((?:\\.|[^\\)]){0,400})\)", raw)
        if m:
            info[field.decode("ascii")] = _unescape_pdf_str(m.group(1))

    # Extract XMP metadata if present
    xmp_fields: dict[str, str] = {}
    m_xmp = re.search(rb"<x:xmpmeta[^>]*>.*?</x:xmpmeta>", raw, re.S)
    if m_xmp:
        xmp_txt = m_xmp.group(0).decode("utf-8", errors="ignore")
        for tag in ("CreateDate", "ModifyDate", "MetadataDate", "CreatorTool", "Producer"):
            mt = re.search(rf"<[a-zA-Z0-9_]+:{tag}[^>]*>([^<]+)</", xmp_txt)
            if mt:
                xmp_fields[tag] = mt.group(1).strip()

    anomalies: list[str] = []
    if eof_count > 1:
        anomalies.append(f"PDF contains {eof_count} %%EOF markers (incremental updates / post-creation edits present).")
    if info.get("CreationDate") and info.get("ModDate") and info["CreationDate"] != info["ModDate"]:
        anomalies.append(f"CreationDate ({info['CreationDate']}) differs from ModDate ({info['ModDate']}).")
    if xmp_fields.get("CreateDate") and xmp_fields.get("ModifyDate") and xmp_fields["CreateDate"] != xmp_fields["ModifyDate"]:
        anomalies.append(f"XMP CreateDate ({xmp_fields['CreateDate']}) differs from ModifyDate ({xmp_fields['ModifyDate']}).")

    # Scan streams for text & black-box redaction overlap
    extracted_chunks: list[str] = []
    streams_scanned = 0
    streams_decompressed = 0
    redaction_overlap_streams = 0

    for m_st in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.S):
        if streams_scanned >= 50:
            break
        streams_scanned += 1
        stream_bytes = m_st.group(1)
        data = stream_bytes
        # Check preceding dictionary header for FlateDecode
        header_window = raw[max(0, m_st.start() - 300) : m_st.start()]
        if b"/FlateDecode" in header_window:
            try:
                decomp = zlib.decompressobj()
                data = decomp.decompress(stream_bytes, MAX_DECOMPRESS_BYTES)
                streams_decompressed += 1
            except zlib.error:
                continue

        # Detect black fill rectangle + selectable text in same content stream
        has_black_rect = bool(re.search(rb"(?:0\s+0\s+0\s+rg|0\s+g)[^A-Za-z]{0,80}?re\s+f\*?", data, re.S))
        text_matches = re.findall(rb"\(((?:\\.|[^\\)]){1,300})\)\s*Tj", data)
        if not text_matches:
            # Also check TJ arrays
            for arr in re.findall(rb"\[(.*?)\]\s*TJ", data, re.S):
                text_matches.extend(re.findall(rb"\(((?:\\.|[^\\)]){1,200})\)", arr))
        if has_black_rect and text_matches:
            redaction_overlap_streams += 1
        for tm in text_matches[:200]:
            s = re.sub(r"\\([()\\])", r"\1", tm.decode("latin-1", errors="ignore"))
            if s.strip():
                extracted_chunks.append(s)

    if redaction_overlap_streams > 0:
        anomalies.append(
            f"Detected {redaction_overlap_streams} stream(s) containing BOTH black-filled rectangles and selectable text operators — inspect for potentially non-destructive/failed redactions."
        )

    joined_text = " ".join(extracted_chunks)
    if extract_text_path:
        extract_text_path.parent.mkdir(parents=True, exist_ok=True)
        extract_text_path.write_text(joined_text + "\n", encoding="utf-8")

    return {
        "format": "pdf",
        "pdf_version": version,
        "page_count_estimate": page_count_est,
        "eof_marker_count": eof_count,
        "info_metadata": info,
        "xmp_metadata": xmp_fields,
        "streams_scanned": streams_scanned,
        "streams_decompressed": streams_decompressed,
        "potential_overlaid_redaction_streams": redaction_overlap_streams,
        "extracted_text_chars": len(joined_text),
        "extracted_text_preview": joined_text[:800],
        "anomalies": anomalies,
    }


# ---------------------------------------------------------------------------
# 2. Office Open XML (.docx / .xlsx / .pptx) & EPUB Inspector
# ---------------------------------------------------------------------------

def _parse_xml_safe(data: bytes) -> ET.Element | None:
    try:
        return ET.fromstring(data)
    except ET.ParseError:
        return None


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def inspect_office_ooxml(path: Path, kind: str, extract_text_path: Path | None = None) -> dict[str, Any]:
    anomalies: list[str] = []
    core_meta: dict[str, str] = {}
    app_meta: dict[str, str] = {}
    details: dict[str, Any] = {}
    extracted_text = ""

    with zipfile.ZipFile(path, "r") as zf:
        names = zf.namelist()
        if "docProps/core.xml" in names:
            root = _parse_xml_safe(zf.read("docProps/core.xml"))
            if root is not None:
                for ch in root:
                    if ch.text and ch.text.strip():
                        core_meta[_strip_ns(ch.tag)] = ch.text.strip()
        if "docProps/app.xml" in names:
            root = _parse_xml_safe(zf.read("docProps/app.xml"))
            if root is not None:
                for ch in root:
                    if ch.text and ch.text.strip():
                        app_meta[_strip_ns(ch.tag)] = ch.text.strip()

        if kind == "zip_docx" and "word/document.xml" in names:
            root = _parse_xml_safe(zf.read("word/document.xml"))
            visible_runs: list[str] = []
            tracked_deletions: list[dict[str, str]] = []
            tracked_insertions: list[dict[str, str]] = []
            if root is not None:
                for el in root.iter():
                    local = _strip_ns(el.tag)
                    if local == "t" and el.text:
                        visible_runs.append(el.text)
                    elif local == "del":
                        dtxt = "".join(t.text or "" for t in el.iter() if _strip_ns(t.tag) in ("delText", "t"))
                        attrs = {_strip_ns(k): v for k, v in el.attrib.items()}
                        tracked_deletions.append({"author": attrs.get("author", ""), "date": attrs.get("date", ""), "text": dtxt[:200]})
                    elif local == "ins":
                        itxt = "".join(t.text or "" for t in el.iter() if _strip_ns(t.tag) == "t")
                        attrs = {_strip_ns(k): v for k, v in el.attrib.items()}
                        tracked_insertions.append({"author": attrs.get("author", ""), "date": attrs.get("date", ""), "text": itxt[:200]})
            comments: list[dict[str, str]] = []
            if "word/comments.xml" in names:
                croot = _parse_xml_safe(zf.read("word/comments.xml"))
                if croot is not None:
                    for cel in croot:
                        if _strip_ns(cel.tag) == "comment":
                            attrs = {_strip_ns(k): v for k, v in cel.attrib.items()}
                            ctxt = "".join(t.text or "" for t in cel.iter() if _strip_ns(t.tag) == "t")
                            comments.append({"author": attrs.get("author", ""), "date": attrs.get("date", ""), "text": ctxt[:200]})
            extracted_text = " ".join(visible_runs)
            details = {
                "tracked_deletions_count": len(tracked_deletions),
                "tracked_deletions_sample": tracked_deletions[:10],
                "tracked_insertions_count": len(tracked_insertions),
                "tracked_insertions_sample": tracked_insertions[:10],
                "comments_count": len(comments),
                "comments_sample": comments[:10],
            }
            if tracked_deletions:
                anomalies.append(f"DOCX contains {len(tracked_deletions)} tracked deletion(s) preserving removed text and author metadata.")
            if comments:
                anomalies.append(f"DOCX contains {len(comments)} embedded comment(s).")

        elif kind == "zip_xlsx" and "xl/workbook.xml" in names:
            root = _parse_xml_safe(zf.read("xl/workbook.xml"))
            sheets: list[dict[str, str]] = []
            hidden_sheets: list[str] = []
            if root is not None:
                for el in root.iter():
                    if _strip_ns(el.tag) == "sheet":
                        sname = el.attrib.get("name", "")
                        state = el.attrib.get("state", "visible")
                        sheets.append({"name": sname, "state": state})
                        if state != "visible":
                            hidden_sheets.append(f"{sname} ({state})")
            comment_files = [n for n in names if re.match(r"xl/comments\d*\.xml$", n)]
            shared_strings_count = 0
            if "xl/sharedStrings.xml" in names:
                sroot = _parse_xml_safe(zf.read("xl/sharedStrings.xml"))
                if sroot is not None:
                    strings = ["".join(t.text or "" for t in si.iter() if _strip_ns(t.tag) == "t") for si in sroot if _strip_ns(si.tag) == "si"]
                    shared_strings_count = len(strings)
                    extracted_text = "\n".join(strings[:500])
            details = {
                "sheets": sheets,
                "hidden_sheets": hidden_sheets,
                "comment_files": comment_files,
                "shared_strings_count": shared_strings_count,
            }
            if hidden_sheets:
                anomalies.append(f"XLSX contains hidden/veryHidden sheet(s): {hidden_sheets}.")
            if comment_files:
                anomalies.append(f"XLSX contains {len(comment_files)} comment file(s): {comment_files}.")

        elif kind == "zip_pptx":
            slides = sorted(n for n in names if re.match(r"ppt/slides/slide\d+\.xml$", n))
            notes = sorted(n for n in names if re.match(r"ppt/notesSlides/notesSlide\d+\.xml$", n))
            note_texts: list[str] = []
            for nf in notes[:20]:
                nroot = _parse_xml_safe(zf.read(nf))
                if nroot is not None:
                    nt = " ".join(t.text or "" for t in nroot.iter() if _strip_ns(t.tag) == "t").strip()
                    if nt:
                        note_texts.append(nt[:200])
            extracted_text = "\n".join(note_texts)
            details = {"slide_count": len(slides), "notes_slide_count": len(notes), "notes_preview": note_texts[:5]}
            if note_texts:
                anomalies.append(f"PPTX contains {len(note_texts)} non-empty speaker notes slide(s).")

        elif kind == "zip_epub":
            opf_files = [n for n in names if n.endswith(".opf")]
            opf_meta: dict[str, str] = {}
            if opf_files:
                oroot = _parse_xml_safe(zf.read(opf_files[0]))
                if oroot is not None:
                    for el in oroot.iter():
                        local = _strip_ns(el.tag)
                        if local in ("title", "creator", "date", "language", "identifier", "publisher") and el.text:
                            opf_meta.setdefault(local, el.text.strip())
            details = {"opf_files": opf_files, "epub_metadata": opf_meta, "member_count": len(names)}

        if extract_text_path and extracted_text:
            extract_text_path.parent.mkdir(parents=True, exist_ok=True)
            extract_text_path.write_text(extracted_text + "\n", encoding="utf-8")

        return {
            "format": kind,
            "member_count": len(names),
            "core_metadata": core_meta,
            "app_metadata": app_meta,
            "details": details,
            "extracted_text_preview": extracted_text[:800],
            "anomalies": anomalies,
        }


# ---------------------------------------------------------------------------
# 3. ZIP / TAR Archive Inspector
# ---------------------------------------------------------------------------

def inspect_archive(path: Path, kind: str, max_items: int = 50) -> dict[str, Any]:
    members: list[dict[str, Any]] = []
    anomalies: list[str] = []
    total_uncompressed = 0
    total_compressed = path.stat().st_size

    if kind == "zip":
        with zipfile.ZipFile(path, "r") as zf:
            infos = zf.infolist()
            for info in infos:
                total_uncompressed += info.file_size
                if info.filename.startswith("/") or ".." in Path(info.filename).parts:
                    anomalies.append(f"Path-traversal member detected: {info.filename}")
                if len(members) < max_items:
                    members.append({
                        "name": info.filename,
                        "size_bytes": info.file_size,
                        "compressed_bytes": info.compress_size,
                        "encrypted": bool(info.flag_bits & 0x1),
                    })
            total_count = len(infos)
    else:
        with tarfile.open(path, "r:*") as tf:
            infos = tf.getmembers()
            for info in infos:
                total_uncompressed += info.size
                if info.name.startswith("/") or ".." in Path(info.name).parts:
                    anomalies.append(f"Path-traversal member detected: {info.name}")
                if len(members) < max_items:
                    members.append({"name": info.name, "size_bytes": info.size, "is_dir": info.isdir()})
            total_count = len(infos)

    ratio = round(total_uncompressed / max(1, total_compressed), 2)
    if ratio > 100.0 and total_uncompressed > 50 * 1024 * 1024:
        anomalies.append(f"High compression ratio ({ratio}x, {total_uncompressed:,} bytes uncompressed) — potential zip bomb.")

    return {
        "format": kind,
        "member_count": total_count,
        "shown_members": len(members),
        "total_uncompressed_bytes": total_uncompressed,
        "compression_ratio": ratio,
        "members": members,
        "anomalies": anomalies,
    }


# ---------------------------------------------------------------------------
# 4. SQLite Read-Only Inspector
# ---------------------------------------------------------------------------

def inspect_sqlite(path: Path, max_tables: int = 20) -> dict[str, Any]:
    uri = f"file:{urllib.parse.quote(str(path.resolve()))}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        cur = conn.cursor()
        tables_raw = cur.execute("SELECT name, type, sql FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
        tables = []
        for name, ttype, ddl in tables_raw[:max_tables]:
            qname = '"' + name.replace('"', '""') + '"'
            try:
                cnt = cur.execute(f"SELECT COUNT(*) FROM {qname}").fetchone()[0]
                cols = [d[0] for d in cur.execute(f"SELECT * FROM {qname} LIMIT 0").description or []]
                sample = [dict(zip(cols, row)) for row in cur.execute(f"SELECT * FROM {qname} LIMIT 3").fetchall()]
            except sqlite3.Error as exc:
                cnt, cols, sample = None, [], [{"error": str(exc)}]
            tables.append({"name": name, "type": ttype, "row_count": cnt, "columns": cols, "sample_rows": sample})
    finally:
        conn.close()

    companions = {
        "wal_present": Path(str(path) + "-wal").exists(),
        "shm_present": Path(str(path) + "-shm").exists(),
        "journal_present": Path(str(path) + "-journal").exists(),
    }
    anomalies = []
    if companions["wal_present"]:
        anomalies.append("Companion -wal file detected; copy both main DB and -wal/-shm together to preserve recent commits.")

    return {
        "format": "sqlite",
        "table_count": len(tables_raw),
        "shown_tables": len(tables),
        "companions": companions,
        "tables": tables,
        "anomalies": anomalies,
    }


# ---------------------------------------------------------------------------
# 5. EML Email Forensics Inspector
# ---------------------------------------------------------------------------

def inspect_eml(path: Path) -> dict[str, Any]:
    msg = email.message_from_bytes(path.read_bytes(), policy=email.policy.default)
    headers = {k: str(msg.get(k, "")) for k in ("From", "To", "Cc", "Date", "Subject", "Message-ID", "Return-Path", "Reply-To", "Authentication-Results") if msg.get(k)}
    received = [str(v) for v in msg.get_all("Received", [])]

    def _extract_domain(addr: str) -> str:
        m = re.search(r"@([A-Za-z0-9.-]+)", addr)
        return m.group(1).lower() if m else ""

    anomalies: list[str] = []
    from_dom = _extract_domain(headers.get("From", ""))
    rp_dom = _extract_domain(headers.get("Return-Path", ""))
    rt_dom = _extract_domain(headers.get("Reply-To", ""))
    if from_dom and rp_dom and from_dom != rp_dom:
        anomalies.append(f"From domain ({from_dom}) differs from Return-Path domain ({rp_dom}).")
    if from_dom and rt_dom and from_dom != rt_dom:
        anomalies.append(f"From domain ({from_dom}) differs from Reply-To domain ({rt_dom}).")
    auth_res = headers.get("Authentication-Results", "").lower()
    for mech in ("spf=fail", "dkim=fail", "dmarc=fail"):
        if mech in auth_res:
            anomalies.append(f"Authentication header reports {mech.upper()}.")

    attachments: list[dict[str, Any]] = []
    body_preview = ""
    for part in msg.walk():
        disp = part.get_content_disposition()
        ctype = part.get_content_type()
        if disp == "attachment" or part.get_filename():
            payload = part.get_payload(decode=True) or b""
            attachments.append({
                "filename": part.get_filename(),
                "content_type": ctype,
                "size_bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            })
        elif ctype == "text/plain" and not body_preview:
            payload = part.get_payload(decode=True)
            if payload:
                body_preview = payload.decode(part.get_content_charset() or "utf-8", errors="replace")[:600]

    return {
        "format": "email_eml",
        "headers": headers,
        "received_hop_count": len(received),
        "received_hops": received[:15],
        "attachments": attachments,
        "body_preview": body_preview,
        "anomalies": anomalies,
    }


# ---------------------------------------------------------------------------
# 6. HTML / HAR Web Capture Inspector
# ---------------------------------------------------------------------------

def inspect_html_or_har(path: Path, kind: str) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    if kind == "har":
        doc = json.loads(text)
        entries = doc.get("log", {}).get("entries", [])
        origins: dict[str, int] = {}
        methods: dict[str, int] = {}
        statuses: dict[str, int] = {}
        for e in entries:
            req = e.get("request", {})
            resp = e.get("response", {})
            u = urllib.parse.urlparse(req.get("url", ""))
            if u.netloc:
                orig = f"{u.scheme}://{u.netloc}"
                origins[orig] = origins.get(orig, 0) + 1
            m = req.get("method", "UNKNOWN")
            methods[m] = methods.get(m, 0) + 1
            st = str(resp.get("status", "0"))
            statuses[st] = statuses.get(st, 0) + 1
        return {
            "format": "har",
            "entry_count": len(entries),
            "distinct_origins": origins,
            "methods": methods,
            "status_codes": statuses,
            "anomalies": [],
        }

    title_m = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
    comments = [c.strip()[:200] for c in re.findall(r"<!--(.*?)-->", text, re.S) if c.strip()]
    jsonld = re.findall(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', text, re.I | re.S)
    urls = sorted({m.group(0) for m in re.finditer(r"https?://[^\s\"'<>]+", text)})
    origins = sorted({f"{urllib.parse.urlparse(u).scheme}://{urllib.parse.urlparse(u).netloc}" for u in urls if urllib.parse.urlparse(u).netloc})
    return {
        "format": "html",
        "title": " ".join(title_m.group(1).split()) if title_m else None,
        "html_comments_count": len(comments),
        "html_comments_sample": comments[:10],
        "json_ld_blocks": len(jsonld),
        "external_origins_count": len(origins),
        "external_origins_sample": origins[:25],
        "anomalies": [],
    }


# ---------------------------------------------------------------------------
# 7. Image & Binary Inspector (Trailing EOF Payload + Magic Mismatch + Chunks)
# ---------------------------------------------------------------------------

def inspect_image_or_binary(path: Path, magic: str, ext: str) -> dict[str, Any]:
    raw = path.read_bytes()
    anomalies: list[str] = []
    ext_map = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".gif": "gif", ".tif": "tiff", ".tiff": "tiff", ".webp": "webp"}
    if ext in ext_map and magic != ext_map[ext]:
        anomalies.append(f"Extension '{ext}' disagrees with magic bytes '{magic}'.")

    trailing_bytes = 0
    embedded_text: dict[str, str] = {}

    if magic == "jpeg":
        eoi = raw.rfind(b"\xff\xd9")
        if eoi != -1 and eoi + 2 < len(raw):
            trailing_bytes = len(raw) - (eoi + 2)
            anomalies.append(f"JPEG contains {trailing_bytes} trailing byte(s) after FFD9 EOI marker (potential appended payload/polyglot).")
        # Extract COM markers (0xFF 0xFE)
        pos = 2
        while pos + 4 < len(raw):
            if raw[pos] != 0xFF:
                break
            marker = raw[pos + 1]
            if marker in (0xD9, 0xDA):
                break
            seg_len = struct.unpack(">H", raw[pos + 2 : pos + 4])[0]
            if marker == 0xFE and seg_len >= 2:
                embedded_text["jpeg_comment"] = raw[pos + 4 : pos + 2 + seg_len].decode("utf-8", errors="replace")[:300]
            pos += 2 + seg_len
    elif magic == "png":
        pos = 8
        iend_end = None
        while pos + 12 <= len(raw):
            length = struct.unpack(">I", raw[pos : pos + 4])[0]
            ctype = raw[pos + 4 : pos + 8]
            cdata = raw[pos + 8 : pos + 8 + length]
            pos += 12 + length
            if ctype == b"tEXt" and b"\x00" in cdata:
                k, v = cdata.split(b"\x00", 1)
                embedded_text[k.decode("latin-1", errors="ignore")] = v.decode("latin-1", errors="ignore")[:300]
            elif ctype == b"zTXt" and b"\x00" in cdata:
                k, rest = cdata.split(b"\x00", 1)
                if len(rest) > 1:
                    try:
                        embedded_text[k.decode("latin-1", errors="ignore")] = zlib.decompress(rest[1:]).decode("latin-1", errors="ignore")[:300]
                    except zlib.error:
                        pass
            elif ctype == b"IEND":
                iend_end = pos
                break
        if iend_end is not None and iend_end < len(raw):
            trailing_bytes = len(raw) - iend_end
            anomalies.append(f"PNG contains {trailing_bytes} trailing byte(s) after IEND chunk (potential appended payload/polyglot).")

    pil_info: dict[str, Any] = {}
    if HAS_PIL and magic in ("png", "jpeg", "tiff", "gif", "webp"):
        try:
            with Image.open(path) as img:
                pil_info["dimensions"] = {"width": img.width, "height": img.height}
                pil_info["mode"] = img.mode
                exif = img.getexif()
                if exif:
                    pil_info["exif"] = {ExifTags.TAGS.get(k, str(k)): str(v)[:160] for k, v in exif.items()}
        except Exception as exc:
            pil_info["pil_error"] = str(exc)

    ascii_strings = [m.group(0).decode("ascii") for m in re.finditer(rb"[\x20-\x7e]{6,120}", raw[:65536])][:25]

    return {
        "format": magic,
        "extension": ext,
        "trailing_bytes_after_eof": trailing_bytes,
        "c2pa_jumbf_detected": (b"jumb" in raw and (b"c2pa" in raw or b"urn:uuid:d8fec3d6" in raw)),
        "embedded_text_chunks": embedded_text,
        "pil_summary": pil_info,
        "ascii_strings_preview": ascii_strings if magic == "binary" else ascii_strings[:8],
        "anomalies": anomalies,
    }


def inspect_path(path: Path, *, max_items: int = 50, extract_text_path: Path | None = None) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Artifact not found: {path}")
    if path.is_dir():
        files = sorted(p for p in path.rglob("*") if p.is_file())
        ext_counts: dict[str, int] = {}
        for f in files:
            k = f.suffix.lower() or "(no_ext)"
            ext_counts[k] = ext_counts.get(k, 0) + 1
        return {
            "artifact_path": str(path.resolve()),
            "kind": "directory",
            "detected_kind": "directory",
            "file_count": len(files),
            "extension_counts": ext_counts,
            "files_sample": [str(f.relative_to(path)) for f in files[:max_items]],
            "anomalies": [],
            "verdict": "INSPECTED_CLEAN",
        }

    magic, ext = sniff_format(path)
    base: dict[str, Any] = {
        "artifact_path": str(path.resolve()),
        "size_bytes": path.stat().st_size,
        "sha256": sha256_file(path),
        "detected_magic": magic,
        "detected_kind": magic,
        "extension": ext,
    }

    if magic == "pdf":
        detail = inspect_pdf(path, extract_text_path=extract_text_path)
    elif magic in ("zip_docx", "zip_xlsx", "zip_pptx", "zip_epub"):
        detail = inspect_office_ooxml(path, magic, extract_text_path=extract_text_path)
    elif magic in ("zip", "tar"):
        detail = inspect_archive(path, magic, max_items=max_items)
    elif magic == "sqlite":
        detail = inspect_sqlite(path, max_tables=min(max_items, 30))
    elif magic == "eml":
        detail = inspect_eml(path)
    elif magic in ("html", "har"):
        detail = inspect_html_or_har(path, magic)
    elif magic == "text":
        txt = path.read_text(encoding="utf-8", errors="replace")
        lines = txt.splitlines()
        detail = {
            "format": "text",
            "line_count": len(lines),
            "word_count": len(txt.split()),
            "char_count": len(txt),
            "preview": txt[:600],
            "anomalies": [],
        }
    else:
        detail = inspect_image_or_binary(path, magic, ext)

    base.update(detail)
    base["verdict"] = "ANOMALIES_DETECTED_INSPECT" if base.get("anomalies") else "INSPECTED_CLEAN"
    return base


def main() -> None:
    ap = argparse.ArgumentParser(description="Universal zero-dependency forensic inspector for PDF, Office, ZIP/TAR, SQLite, EML, HTML/HAR, images & binaries.")
    ap.add_argument("--input", required=True, help="Path to file or directory to inspect.")
    ap.add_argument("--max-items", type=int, default=50, help="Max archive members or directory entries to display.")
    ap.add_argument(
        "--extract-text",
        nargs="?",
        const="__INLINE__",
        default=None,
        help="Extract PDF/Office text inline (no path) or save full text to the specified output file path.",
    )
    args = ap.parse_args()

    extract_path = Path(args.extract_text) if (args.extract_text and args.extract_text != "__INLINE__") else None
    out = inspect_path(
        Path(args.input).expanduser(),
        max_items=args.max_items,
        extract_text_path=extract_path,
    )
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
