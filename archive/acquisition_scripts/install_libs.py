#!/usr/bin/env python
"""Install pure-python + binary wheels into _tools/pylibs without pip.

`pip install` cannot write to the platform temp dir under the sandbox, so we resolve
dependencies from the PyPI JSON API ourselves and unzip the wheels in place.
"""
import json
import os
import sys
import urllib.request
import zipfile

UA = "Mozilla/5.0"
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pylibs")
PY = "cp314"

# Explicit set: rasterio and its pure-python deps (numpy + certifi already present)
WANT = ["rasterio", "affine", "attrs", "click", "pyparsing", "certifi", "numpy"]


def pypi(name):
    with urllib.request.urlopen(
            urllib.request.Request(f"https://pypi.org/pypi/{name}/json",
                                   headers={"User-Agent": UA}), timeout=120) as r:
        return json.loads(r.read())


def pick(name, info):
    v = info["info"]["version"]
    files = info["releases"][v]
    # prefer a cp314 win_amd64 wheel, then a pure-python wheel, then sdist-lite
    for f in files:
        fn = f["filename"]
        if fn.endswith(".whl") and f"{PY}-{PY}-win_amd64" in fn:
            return v, fn, f["url"]
    for f in files:
        fn = f["filename"]
        if fn.endswith(".whl") and "py3-none-any" in fn:
            return v, fn, f["url"]
    return None, None, None


def main():
    os.makedirs(LIB, exist_ok=True)
    for name in WANT:
        try:
            info = pypi(name)
        except Exception as e:
            print(f"{name}: metadata ERROR {e}")
            continue
        v, fn, url = pick(name, info)
        if not url:
            print(f"{name}: no compatible wheel (cp314/win_amd64 or pure-python)")
            continue
        dest = os.path.join(LIB, fn)
        if not os.path.exists(dest):
            with urllib.request.urlopen(
                    urllib.request.Request(url, headers={"User-Agent": UA}),
                    timeout=300) as r:
                data = r.read()
            with open(dest, "wb") as f:
                f.write(data)
            print(f"{name} {v}: downloaded {len(data):,} bytes -> {fn}")
        else:
            print(f"{name} {v}: already have {fn}")
        zipfile.ZipFile(dest).extractall(LIB)
    print("\nextracted into", LIB)


if __name__ == "__main__":
    main()
