#!/usr/bin/env python
"""Parse NWIS RDB files into dicts. Used for the gauge inventory audit."""
import sys


def parse_rdb(path):
    """Return (rows, fmt) where rows are dicts keyed by column header."""
    rows = []
    header = None
    fmt = None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\n").rstrip("\r")
            if line.startswith("#"):
                continue
            if not line.strip():
                continue
            parts = line.split("\t")
            if header is None:
                header = parts
                continue
            if fmt is None and parts and parts[0].startswith("5"):
                fmt = parts
                continue
            if len(parts) < len(header):
                parts += [""] * (len(header) - len(parts))
            rows.append(dict(zip(header, parts)))
    return rows, header


if __name__ == "__main__":
    rows, hdr = parse_rdb(sys.argv[1])
    print(len(rows), "rows")
    print("columns:", hdr)
