"""Download ICESat-2 ATL13 and SWOT granules using credentials from .env.

    python scripts/fetch_altimetry.py --check          # verify Earthdata Login only
    python scripts/fetch_altimetry.py --list           # show what is available
    python scripts/fetch_altimetry.py --atl13          # download ATL13 granules
    python scripts/fetch_altimetry.py --swot           # download SWOT RiverSP

Credentials come from .env at the repo root (see .env.example). Never commit .env.
Requires h5py only for *reading*; downloading needs only the standard library.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA = REPO_ROOT.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from flooddepth.credentials import (  # noqa: E402
    earthdata_credentials, fetch_token, get, has_credentials, load_env,
)

CMR = "https://cmr.earthdata.nasa.gov/search/granules.json"
BBOX = "-97.25,46.6,-96.65,48.25"
COLLECTIONS = {
    "atl13": "C3565574351-NSIDC_CPRD",     # ICESat-2 ATL13 inland water
    "swot": "C3233944997-POCLOUD",         # SWOT L2 HR River Single-Pass Reach
}
UA = "flooddepth-altimetry/1.0"


def cmr_search(collection: str, temporal: str, size: int = 40) -> list[dict]:
    q = urllib.parse.urlencode({
        "collection_concept_id": collection, "bounding_box": BBOX,
        "temporal": temporal, "page_size": size})
    req = urllib.request.Request(f"{CMR}?{q}",
                                 headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        payload = json.loads(r.read())
    return payload.get("feed", {}).get("entry", [])


def data_url(granule: dict) -> str | None:
    for link in granule.get("links", []):
        href = link.get("href", "")
        if link.get("rel", "").endswith("/data#") and href.startswith("http"):
            if "search.earthdata" in href or "nsidc.org/data" in href:
                continue
            return href
    return None


class EdlDownloader:
    """Downloads protected granules, authenticating via bearer token or basic auth."""

    def __init__(self) -> None:
        self.token = fetch_token()
        if not self.token:
            creds = earthdata_credentials()
            if not (creds["username"] and creds["password"]):
                raise SystemExit(
                    "No Earthdata credentials. Copy .env.example to .env and fill it in.")

    def open(self, url: str, timeout: int = 300):
        headers = {"User-Agent": UA}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(url, headers=headers)
        return urllib.request.urlopen(req, timeout=timeout)


def download(dl: EdlDownloader, url: str, dest: Path) -> str:
    if dest.exists() and dest.stat().st_size > 0:
        return "skipped"
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    with dl.open(url) as r, part.open("wb") as fh:
        n = 0
        while True:
            block = r.read(1 << 20)
            if not block:
                break
            fh.write(block)
            n += len(block)
    part.replace(dest)
    print(f"    {n/1e6:8.1f} MB -> {dest.name}")
    return "downloaded"


def main() -> int:
    ap = argparse.ArgumentParser(description="Fetch altimetry granules via Earthdata Login")
    ap.add_argument("--check", action="store_true", help="verify credentials only")
    ap.add_argument("--list", action="store_true", help="list available granules")
    ap.add_argument("--atl13", action="store_true", help="download ATL13")
    ap.add_argument("--swot", action="store_true", help="download SWOT RiverSP")
    ap.add_argument("--temporal", default="2023-03-01T00:00:00Z,2023-07-01T00:00:00Z")
    ap.add_argument("--max", type=int, default=4, help="max granules per collection")
    args = ap.parse_args()

    env = load_env()
    if args.check:
        from flooddepth.credentials import check
        return 0 if check() else 1

    # CMR search is public; only downloading needs credentials.
    if not args.list and not has_credentials(env):
        print("No credentials in .env. Copy .env.example to .env and fill it in.")
        print("(Use --list to browse what is available without credentials.)")
        return 1

    groups = []
    if args.atl13 or args.list or not (args.atl13 or args.swot):
        groups.append(("atl13", COLLECTIONS["atl13"]))
    if args.swot:
        groups.append(("swot", COLLECTIONS["swot"]))

    dl = None
    for name, cid in groups:
        hits = cmr_search(cid, args.temporal)
        print(f"\n=== {name}: {len(hits)} granule(s) ===")
        for h in hits[:args.max]:
            print("   ", h.get("time_start", "")[:19], h.get("title", "?")[:64])
        if args.list:
            continue
        if dl is None:
            dl = EdlDownloader()
        outdir = Path(get(f"{name.upper()}_DIR") or (DATA / f"altimetry/{name}"))
        if not outdir.is_absolute():
            outdir = (REPO_ROOT / outdir).resolve()
        print(f"  -> {outdir}")
        for h in hits[:args.max]:
            url = data_url(h)
            if not url:
                print("     no data link")
                continue
            try:
                download(dl, url, outdir / h.get("title", "granule"))
            except urllib.error.HTTPError as exc:
                print(f"     HTTP {exc.code} for {h.get('title', '?')[:40]}")
            except Exception as exc:  # noqa: BLE001
                print(f"     {type(exc).__name__}: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
