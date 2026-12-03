#!/usr/bin/env python
"""Generate the final inventory: every downloaded file with exact bytes and SHA-256.

Also folds in the download log to give a reproducible record.
"""
import hashlib
import json
import os

ROOT = "."
EXCLUDE_DIRS = {"_tools", "_logs"}


def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def main():
    rows = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS and not d.startswith(".")]
        for fn in sorted(filenames):
            p = os.path.join(dirpath, fn)
            rel = os.path.relpath(p, ROOT).replace("\\", "/")
            size = os.path.getsize(p)
            rows.append({"path": rel, "bytes": size, "sha256": sha256(p)})

    rows.sort(key=lambda r: r["path"])
    total = sum(r["bytes"] for r in rows)
    print(f"{len(rows)} files, {total:,} bytes ({total/1e9:.3f} GB)\n")
    for r in rows:
        print(f"{r['bytes']:>14,}  {r['sha256'][:16]}...  {r['path']}")

    with open("_logs/file_inventory.json", "w") as f:
        json.dump({"n_files": len(rows), "total_bytes": total, "files": rows}, f, indent=1)
    print(f"\ntotal: {total:,} bytes")
    print("wrote _logs/file_inventory.json")


if __name__ == "__main__":
    main()
