#!/usr/bin/env python3
"""Apply the bundled Dyad Unlimited Engine/Pro patch to a Dyad checkout.

Usage: apply-patches.py [dyad-src-root] [platform]
"""
import pathlib
import subprocess
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
patch = pathlib.Path(__file__).resolve().parents[1] / "patches" / "dyad-unlimited.patch"

if not patch.is_file():
    raise SystemExit(f"Patch file not found: {patch}")
if not root.is_dir():
    raise SystemExit(f"Dyad source directory not found: {root}")

result = subprocess.run(
    [
        "git",
        "-C",
        str(root),
        "apply",
        "--ignore-whitespace",
        "--whitespace=nowarn",
        str(patch),
    ],
    capture_output=True,
    text=True,
)
if result.returncode != 0:
    sys.stderr.write(result.stderr or result.stdout)
    raise SystemExit(result.returncode)
print("Applied dyad-unlimited patch.")
