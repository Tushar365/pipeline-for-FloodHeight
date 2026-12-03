"""Earthdata Login handling, loaded from .env.

Credentials are read from `.env` at the repo root (gitignored). Never hard-code them and
never commit `.env`.

Supports either:
  * EARTHDATA_TOKEN -- a bearer token, preferred (no password stored)
  * EARTHDATA_USERNAME / EARTHDATA_PASSWORD -- used to obtain a token, or for basic auth

Usage:
    from flooddepth.credentials import earthdata_credentials, has_credentials
    token = earthdata_credentials()      # returns a bearer token or None
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

EDL_HOST = "urs.earthdata.nasa.gov"
EDL_TOKEN_URL = f"https://{EDL_HOST}/api/users/token"


def load_env(path: Path | None = None) -> dict[str, str]:
    """Parse a .env file. Tolerates missing file, comments and blank values."""
    path = path or (REPO_ROOT / ".env")
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        val = val.strip().strip('"').strip("'")
        values[key.strip()] = val
    return values


PLACEHOLDERS = {
    "",
    "PUT_YOUR_USERNAME_HERE",
    "PUT_YOUR_PASSWORD_HERE",
    "your_username_here",
    "your_password_here",
}


def get(name: str, env: dict[str, str] | None = None) -> str | None:
    """Look up a setting: real environment wins over .env. Placeholders count as unset."""
    if os.environ.get(name):
        val = os.environ[name].strip()
        return None if val in PLACEHOLDERS else val
    env = env if env is not None else load_env()
    val = (env.get(name) or "").strip()
    return None if val in PLACEHOLDERS else val


def has_credentials(env: dict[str, str] | None = None) -> bool:
    if get("EARTHDATA_TOKEN", env):
        return True
    return bool(get("EARTHDATA_USERNAME", env) and get("EARTHDATA_PASSWORD", env))


def earthdata_credentials(env: dict[str, str] | None = None) -> dict[str, str | None]:
    """Return {'token': ...} if a token is available, else username/password."""
    env = env if env is not None else load_env()
    token = get("EARTHDATA_TOKEN", env)
    if token:
        return {"token": token, "username": None, "password": None}
    return {"token": None,
            "username": get("EARTHDATA_USERNAME", env),
            "password": get("EARTHDATA_PASSWORD", env)}


def fetch_token(env: dict[str, str] | None = None, timeout: int = 40) -> str | None:
    """Exchange username/password for a bearer token (POST /api/users/token)."""
    import base64
    import json
    import urllib.error
    import urllib.request

    creds = earthdata_credentials(env)
    if creds["token"]:
        return str(creds["token"])
    if not (creds["username"] and creds["password"]):
        return None

    basic = base64.b64encode(
        f"{creds['username']}:{creds['password']}".encode()).decode()
    req = urllib.request.Request(
        EDL_TOKEN_URL, data=b"", method="POST",
        headers={"Authorization": f"Basic {basic}",
                 "User-Agent": "flooddepth/1.0",
                 "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            payload = json.loads(r.read())
        return payload.get("access_token")
    except urllib.error.HTTPError as exc:
        print(f"EDL token request failed: HTTP {exc.code} {exc.reason}", file=sys.stderr)
        return None
    except Exception as exc:  # noqa: BLE001
        print(f"EDL token request failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return None


def check(verbose: bool = True) -> bool:
    """Validate that working credentials are configured. Returns True if a token is obtained."""
    env = load_env()
    env_path = REPO_ROOT / ".env"
    if not has_credentials(env):
        if verbose:
            print("No Earthdata credentials found.")
            print(f"  Create one free at https://{EDL_HOST}/users/new")
            print(f"  Then edit {env_path} and set:")
            print("      EARTHDATA_USERNAME=<your username>")
            print("      EARTHDATA_PASSWORD=<your password>")
            print("  (values must not be quoted, and no spaces around '=')")
        return False
    token = fetch_token(env)
    if token:
        if verbose:
            print(f"Earthdata Login OK (token obtained, {len(token)} chars)")
        return True
    if verbose:
        print("Credentials present but Earthdata Login rejected them (HTTP 401).")
        print("  Username/password may be stale, or the account is not authorised yet.")
    return False


if __name__ == "__main__":
    raise SystemExit(0 if check() else 1)
