"""The GitHub check results of one commit (the repository is public, so no login is needed).

    python scripts/ci_status.py <commit>          print each check once
    python scripts/ci_status.py <commit> --wait   wait (up to 20 minutes) until every check has finished
    python scripts/ci_status.py <commit> --wait --expect tests   require the test suite to appear too

Exit 0 when every finished check passed, 1 when one failed, 2 when checks are still running or none exist
yet. A finished failure returns immediately, even while another check is pending. --wait prints changed
states as they arrive. --expect prevents an early preview-comment success from standing in for a required
job that has not started yet. `visual-guardian` fails while a shared-chrome change waits for the owner's baseline approval
(docs/VISUAL_BASELINES.md); it is reported like any other check, never hidden.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "joshualikaist/Babdoduk"


def check_runs(sha):
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/commits/{sha}/check-runs?per_page=100",
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "babdoduk-ci-status"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res).get("check_runs", [])


def summarize(runs):
    latest = {}
    for run in runs:   # the newest run of each check name
        if run["name"] not in latest or run["started_at"] > latest[run["name"]]["started_at"]:
            latest[run["name"]] = run
    return sorted((name, r["status"], r.get("conclusion")) for name, r in latest.items())


def failed(rows):
    return any(status == "completed" and conclusion not in ("success", "skipped", "neutral")
               for _, status, conclusion in rows)


def show(sha, rows, missing=()):
    print(f"commit {sha[:7]}", flush=True)
    for name, status, conclusion in rows:
        print(f"  {name:28s} {conclusion if status == 'completed' else status}", flush=True)
    for name in sorted(missing):
        print(f"  {name:28s} not started", flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("commit", nargs="?", default="HEAD")
    parser.add_argument("--wait", action="store_true")
    parser.add_argument("--expect", action="append", default=[], metavar="CHECK", help="wait for this named check to appear as well as finish (repeatable)")
    parser.add_argument("--timeout", type=float, default=1200, help="maximum wait in seconds (default 1200)")
    args = parser.parse_args(argv)
    sha = subprocess.run(["git", "rev-parse", args.commit], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    if args.timeout < 0:
        parser.error("--timeout must be nonnegative")
    deadline = time.monotonic() + args.timeout
    previous = None
    while True:
        rows = summarize(check_runs(sha))
        pending = [r for r in rows if r[1] != "completed"]
        missing = set(args.expect) - {name for name, _, _ in rows}
        current = (rows, missing)
        if current != previous:
            show(sha, rows, missing)
            previous = current
        # A red check already requires a fix; waiting for unrelated slow jobs wastes a cycle.
        if failed(rows):
            return 1
        if not args.wait or (rows and not pending and not missing) or time.monotonic() >= deadline:
            break
        time.sleep(min(30, max(0, deadline - time.monotonic())))
    if not rows or pending or missing:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
