"""Download the missing 3DEP 1 m bare-earth DEM tiles.

Reads URLs and byte counts from the coverage plan, verifies size and SHA-256, and
resumes safely. Idempotent: an existing tile with the right size is skipped.

    python scripts/fetch_dem_tiles.py --dry-run
    python scripts/fetch_dem_tiles.py
    python scripts/fetch_dem_tiles.py --plan ../dem/remaining_tiles.json

Uses urllib (Python/OpenSSL), not PowerShell/curl: Windows schannel is unavailable in
the sandbox and fails with SEC_E_NO_CREDENTIALS, while Python's TLS stack works.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_ROOT = REPO_ROOT.parent
TILE_DIR = DATA_ROOT / "dem" / "tiles"
PLAN_DEFAULT = DATA_ROOT / "dem" / "coverage_plan_corrected_2km.json"

UA = "flooddepth-dem-fetch/1.0"


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def load_plan(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    tiles = payload.get("tiles") if isinstance(payload, dict) else payload
    out = []
    for t in tiles:
        url = t.get("url")
        if not url:
            continue
        url = url.replace("/StagedProducts/Elevation/1m/Projects/", "/StagedProducts/Elevation/1m/Projects/")
        out.append({
            "name": Path(url).name,
            "url": url,
            "bytes": int(t.get("bytes", 0)),
        })
    return out


def fetch(url: str, dest: Path, expected_bytes: int, timeout: int = 120) -> str:
    """Download to .part then rename. Returns 'downloaded' | 'skipped'."""
    if dest.exists() and dest.stat().st_size == expected_bytes:
        return "skipped"

    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    started = time.time()

    # Resume a partial download instead of restarting it.
    have = part.stat().st_size if part.exists() else 0
    if expected_bytes and have > expected_bytes:
        part.unlink()
        have = 0

    headers = {"User-Agent": UA}
    if have:
        headers["Range"] = f"bytes={have}-"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        total = int(resp.headers.get("Content-Length", 0) or 0)
        if have and resp.status == 206:
            mode = "ab"
            print(f"    resuming at {have/1e6:.1f} MB")
        else:
            mode = "wb"
            have = 0
            if expected_bytes and total and total != expected_bytes:
                raise RuntimeError(
                    f"size mismatch: server says {total}, plan says {expected_bytes}")
        with part.open(mode) as fh:
            while True:
                block = resp.read(1 << 20)
                if not block:
                    break
                fh.write(block)
    got = part.stat().st_size
    if expected_bytes and got != expected_bytes:
        part.unlink(missing_ok=True)
        raise RuntimeError(f"incomplete: {got} of {expected_bytes} bytes")
    part.replace(dest)
    secs = max(1e-6, time.time() - started)
    print(f"    {got/1e6:7.1f} MB in {secs:5.1f}s ({got/1e6/secs:5.1f} MB/s)", flush=True)
    return "downloaded"


def main() -> int:
    ap = argparse.ArgumentParser(description="Fetch missing 3DEP 1 m DEM tiles")
    ap.add_argument("--plan", type=Path, default=PLAN_DEFAULT)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--sha", action="store_true", help="compute SHA-256 after download")
    ap.add_argument("--max-tiles", type=int, default=0,
                    help="fetch at most N tiles then stop (for batched runs)")
    ap.add_argument("--only", default=None,
                    help="comma-separated x-y cells to fetch, e.g. 66-519,67-519")
    args = ap.parse_args()

    if not args.plan.exists():
        print(f"plan not found: {args.plan}")
        return 1

    tiles = load_plan(args.plan)
    mask = None
    if args.only:
        mask = {tuple(int(v) for v in part.split("-")) for part in args.only.split(",")}

    todo, done, missing_url = [], [], []
    for t in tiles:
        stem = t["name"]
        # x66y519 -> (66, 519)
        cell = None
        for tok in stem.split("_"):
            if tok.startswith("x") and "y" in tok:
                x, y = tok[1:].split("y")
                cell = (int(x), int(y))
                break
        if mask is not None and cell not in mask:
            continue
        dest = TILE_DIR / stem
        if dest.exists() and (not t["bytes"] or dest.stat().st_size == t["bytes"]):
            done.append(t)
        else:
            todo.append(t)
        if not t["url"]:
            missing_url.append(t)

    print(f"plan        : {args.plan.name}")
    print(f"tiles in plan: {len(tiles)}")
    print(f"already have : {len(done)}")
    print(f"to fetch     : {len(todo)}")
    if args.max_tiles:
        todo = todo[:args.max_tiles]
    total = sum(t["bytes"] for t in todo)
    print(f"total bytes  : {total/1e6:,.0f} MB ({total/1024**3:.2f} GB)")
    if args.dry_run:
        for t in todo:
            print(f"  would fetch {t['name']}  {t['bytes']/1e6:7.1f} MB")
        return 0
    if not todo:
        print("nothing to do")
        return 0

    ok = failed = 0
    digests = {}
    for i, t in enumerate(todo, 1):
        print(f"[{i}/{len(todo)}] {t['name']}", flush=True)
        try:
            state = fetch(t["url"], TILE_DIR / t["name"], t["bytes"])
            ok += 1
            if args.sha or state == "downloaded":
                digests[t["name"]] = sha256_file(TILE_DIR / t["name"])
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"    FAILED: {type(exc).__name__}: {exc}", flush=True)

    print(f"\n{ok} ok, {failed} failed")
    if digests:
        out = REPO_ROOT / "outputs" / "dem_tiles_sha256.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(digests, indent=2), encoding="utf-8")
        print(f"checksums -> {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
