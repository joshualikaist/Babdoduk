#!/usr/bin/env python3
"""Wait, within a short limit, until the lab site has deployed a commit (docs/PANEL.md).

    python scripts/panel/deploy_wait.py --sha <commit> --repo-dir <checkout> [--timeout 120]

The panel photographs https://babdoduk-lab.vercel.app, which still serves the previous build for a minute or two
after a push. A review started right after a lab push therefore reviewed the old screens while being named after
the new commit. This asks GitHub for the commit's public deployment status (no token, read only) and prints one
word the runner understands: `deployed`, `timeout`, `failed` or `unknown` (the status could not be read, or the
commit has no deployment: never a reason to block a run). It always exits 0.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

CONTEXT = "babdoduk-lab"


def lab_state(payload: dict) -> str:
    """'success', 'pending', 'failed' or 'none' for the lab deployment in a commit status payload."""
    for status in payload.get("statuses") or []:
        if CONTEXT in str(status.get("context", "")):
            state = status.get("state")
            return "success" if state == "success" else "pending" if state == "pending" else "failed"
    return "none"


def slug(repo_dir: Path) -> str | None:
    """owner/name of the origin remote, for either an https or an ssh remote address."""
    try:
        url = subprocess.run(["git", "-C", str(repo_dir), "remote", "get-url", "origin"], capture_output=True,
                             text=True, timeout=10, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    found = re.search(r"github[^:/]*[:/]([\w.-]+/[\w.-]+?)(?:\.git)?$", url)
    return found.group(1) if found else None


def fetch_status(repo: str, sha: str) -> dict:
    request = urllib.request.Request(f"https://api.github.com/repos/{repo}/commits/{sha}/status",
                                     headers={"Accept": "application/vnd.github+json", "User-Agent": "panel-deploy-wait"})
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


def wait(sha: str, repo: str, *, timeout: float = 120, interval: float = 8, none_grace: float = 40,
         fetch=fetch_status, sleep=time.sleep, clock=time.monotonic) -> str:
    start = clock()
    while True:
        try:
            state = lab_state(fetch(repo, sha))
        except (OSError, ValueError, urllib.error.URLError):
            return "unknown"
        if state == "success":
            return "deployed"
        if state == "failed":
            return "failed"
        waited = clock() - start
        # A fresh push shows no status for a few seconds; a commit that never gets one is not waited for.
        if state == "none" and waited >= none_grace:
            return "unknown"
        if waited >= timeout:
            return "timeout"
        sleep(interval)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--repo-dir", type=Path, default=Path.cwd())
    parser.add_argument("--repo", help="owner/name; default: read from the origin remote")
    parser.add_argument("--timeout", type=float, default=120)
    args = parser.parse_args(argv)
    repo = args.repo or slug(args.repo_dir)
    if not repo or not re.fullmatch(r"[0-9a-f]{7,40}", args.sha):
        print("unknown")
        return 0
    started = time.monotonic()
    result = wait(args.sha, repo, timeout=args.timeout)
    print(f"{result} ({round(time.monotonic() - started)}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
