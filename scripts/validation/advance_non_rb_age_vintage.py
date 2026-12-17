#!/usr/bin/env python3
"""Advance the reviewed NON-RB FV date and regenerate its public price consumers.

Run from a clean review branch, inspect the resulting diff, and commit the
files together. This tool never writes Git, invokes landing/deploy workflows,
changes market/vote prices, updates the reviewed ID list, or captures trades.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
PATHS = (
    "index.html",
    "free-agent-board.html",
    "scripts/artifacts/generated/value_uncertainty.json",
    "scripts/artifacts/reports/value_uncertainty_report.md",
)
MARKER = re.compile(r"(const LOG_NON_RB_FV_AS_OF = ')(\d{4}-\d{2}-\d{2})(';)")
BUILDER = "scripts/validation/build_value_uncertainty.py"
BOARD = "scripts/sync/sync_free_agent_valuation.py"

def call(*args):
    subprocess.run(args, cwd=ROOT, check=True)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--as-of", required=True, type=date.fromisoformat)
    p.add_argument("--write", required=True, action="store_true")
    args = p.parse_args()
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=normal"], cwd=ROOT, text=True
    ).strip()
    if dirty:
        p.error("review checkout is not clean; leave unrelated changes outside this operation")
    old = {name: (ROOT/name).read_bytes() for name in PATHS}
    text = old["index.html"].decode("utf-8")
    hits = list(MARKER.finditer(text))
    if len(hits) != 1:
        p.error("missing or ambiguous LOG_NON_RB_FV_AS_OF marker")
    prior = date.fromisoformat(hits[0].group(2))
    if not prior < args.as_of <= datetime.now(timezone.utc).date():
        p.error("new vintage must be later than current and no later than today's UTC date")
    revised = MARKER.sub(lambda m: m[1] + args.as_of.isoformat() + m[3], text)
    try:
        (ROOT/"index.html").write_bytes(revised.encode("utf-8"))
        call(sys.executable, BOARD, "--write")
        call(sys.executable, BUILDER, "--write")
        call(sys.executable, BOARD, "--check")
        call(sys.executable, "-c",
             "import sys;sys.path.insert(0,'scripts/validation');"
             "from capture_prospective_trade_evidence import load_fv;load_fv()")
    except BaseException:
        for name, data in old.items():
            (ROOT/name).write_bytes(data)
        raise
    print("Review and commit the following four changes together; nothing was committed:")
    for name in PATHS:
        print("  " + name)

if __name__ == "__main__":
    main()
