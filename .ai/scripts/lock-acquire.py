#!/usr/bin/env python3
"""make lock-acquire PLAN=<PLAN-ID>: acquire the plan's locks in the remote-ref registry (SPEC-AIF-12)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lock_registry import cli  # noqa: E402

if __name__ == "__main__":
    sys.exit(cli("acquire"))
