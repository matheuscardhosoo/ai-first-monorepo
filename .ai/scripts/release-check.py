#!/usr/bin/env python3
"""
Release precondition (`make release-check`, not part of `make verify`). SPEC-004 @B-004-2.

Passes only when every workflow run for the current origin/master HEAD commit is completed with
conclusion `success` (at least 1 run must exist) and `make check-template` passes. Runs of older
commits never count. The decision is the pure `template_sync.release_readiness`; this script only
gathers its inputs (git, gh, make). JSON output only; exit 0 = PASS, 1 = FAIL.
"""

import json
import os
import subprocess
import sys
from typing import Dict, List, Tuple

current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

import template_sync  # noqa: E402

RUN_FIELDS = "name,status,conclusion,headSha,databaseId,workflowName"
RUN_LIMIT = "100"


def _run(cmd: List[str], cwd: str) -> Tuple[int, str, str]:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def _repo_root() -> str:
    return os.path.dirname(os.path.dirname(current_dir))


def main() -> int:
    root = _repo_root()
    errors: List[str] = []

    code, _, err = _run(["git", "fetch", "--quiet", "origin", "master"], root)
    if code != 0:
        errors.append("git fetch origin master failed: " + err.strip()[-300:])
    code, out, err = _run(["git", "rev-parse", "origin/master"], root)
    head = out.strip() if code == 0 else ""

    runs: List[Dict[str, object]] = []
    if head:
        code, out, err = _run(
            ["gh", "run", "list", "--commit", head, "--limit", RUN_LIMIT, "--json", RUN_FIELDS], root
        )
        if code != 0:
            errors.append("gh run list failed (run `gh auth status`): " + err.strip()[-300:])
        else:
            try:
                decoded = json.loads(out or "[]")
                runs = [r for r in decoded if isinstance(r, dict)]
            except json.JSONDecodeError as exc:
                errors.append(f"gh run list returned invalid JSON: {exc}")

    code, _, _ = _run(["make", "--no-print-directory", "check-template"], root)
    check_template_passed = code == 0

    decision = template_sync.release_readiness(head, runs, check_template_passed)
    reasons = errors + decision.reasons
    payload = {
        "status": "PASS" if not reasons else "FAIL",
        "rule": "A release is drafted only from a green origin/master HEAD with a passing check-template",
        "head": head,
        "runs": [
            {k: r.get(k) for k in ("name", "status", "conclusion", "headSha")} for r in runs
        ],
        "check_template": "PASS" if check_template_passed else "FAIL",
        "reasons": reasons,
    }
    print(json.dumps(payload, indent=2))
    return 0 if not reasons else 1


if __name__ == "__main__":
    sys.exit(main())
