#!/usr/bin/env python
"""Download helper for the Red River of the North data-acquisition task.

Every fetch appends a JSON line to _logs/download_log.jsonl recording:
  utc timestamp, url, destination, http status, byte size, sha256, content-type,
  first bytes sniffed (to catch HTML-error-page-in-disguise), elapsed seconds.

Usage:
  python fetch.py URL DEST [--header "K: V"] ... [--expect-json] [--head-only]

Exit codes: 0 ok, 2 http/network error, 3 verification failure.
"""
import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request

LOG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "_logs", "download_log.jsonl")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def sniff(b):
    if b.startswith(b"\x89PNG"):
        return "png"
    if b.startswith(b"PK\x03\x04"):
        return "zip"
    if b.startswith(b"\x1f\x8b"):
        return "gzip"
    if b.startswith(b"II*\x00") or b.startswith(b"MM\x00*"):
        return "tiff"
    if b.startswith(b"%PDF"):
        return "pdf"
    s = b[:400].lstrip()
    if s[:1] == b"<":
        low = s.lower()
        if b"<html" in low or b"<!doctype" in low:
            return "html!"
        return "xml"
    if s[:1] in (b"{", b"["):
        return "json"
    if s[:1] == b"#":
        return "rdb/comment"
    try:
        b[:400].decode("ascii")
        return "text"
    except Exception:
        return "binary"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("dest", nargs="?", default=None)
    ap.add_argument("--header", action="append", default=[])
    ap.add_argument("--head-only", action="store_true")
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--note", default="")
    ap.add_argument("--allow-html", action="store_true")
    args = ap.parse_args()

    hdrs = {"User-Agent": UA}
    for h in args.header:
        k, _, v = h.partition(":")
        hdrs[k.strip()] = v.strip()

    rec = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "url": args.url, "dest": args.dest, "note": args.note}
    t0 = time.time()
    req = urllib.request.Request(args.url, headers=hdrs, method="HEAD" if args.head_only else "GET")
    try:
        with urllib.request.urlopen(req, timeout=args.timeout) as r:
            status = r.status
            ctype = r.headers.get("Content-Type", "")
            clen = r.headers.get("Content-Length", "")
            if args.head_only:
                data = b""
            else:
                data = r.read()
    except urllib.error.HTTPError as e:
        rec.update(http=e.code, error=str(e), elapsed=round(time.time() - t0, 2))
        _log(rec)
        print(f"HTTP {e.code} for {args.url}", file=sys.stderr)
        return 2
    except Exception as e:
        rec.update(http=0, error=f"{type(e).__name__}: {e}", elapsed=round(time.time() - t0, 2))
        _log(rec)
        print(f"ERR {type(e).__name__}: {e} for {args.url}", file=sys.stderr)
        return 2

    rec.update(http=status, content_type=ctype, content_length_hdr=clen,
               elapsed=round(time.time() - t0, 2))
    if args.head_only:
        rec["bytes"] = 0
        rec["kind"] = "head"
        _log(rec)
        print(json.dumps({k: rec[k] for k in ("http", "content_type", "content_length_hdr")}))
        return 0

    rec["bytes"] = len(data)
    rec["sha256"] = hashlib.sha256(data).hexdigest()
    rec["kind"] = sniff(data) if data else "empty"
    rc = 0
    if not data:
        rec["verdict"] = "FAIL: zero bytes"
        rc = 3
    elif rec["kind"] == "html!" and not args.allow_html:
        rec["verdict"] = "FAIL: HTML instead of data"
        rc = 3

    if args.dest:
        os.makedirs(os.path.dirname(os.path.abspath(args.dest)), exist_ok=True)
        with open(args.dest, "wb") as f:
            f.write(data)
        on_disk = os.path.getsize(args.dest)
        rec["dest_bytes"] = on_disk
        if on_disk != len(data):
            rec["verdict"] = "FAIL: disk size mismatch"
            rc = 3
    if rc == 0:
        rec.setdefault("verdict", "ok")
    _log(rec)
    print(json.dumps({k: rec.get(k) for k in ("http", "bytes", "kind", "sha256", "verdict")}))
    return rc


def _log(rec):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    sys.exit(main())
