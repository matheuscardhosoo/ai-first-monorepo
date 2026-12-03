#!/usr/bin/env python3
"""
Base Agentic Validator re-export for .ai/scripts.
"""

import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.dirname(os.path.dirname(current_dir))
common_pkg_dir = os.path.join(repo_root, "packages", "common")

if common_pkg_dir not in sys.path:
    sys.path.insert(0, common_pkg_dir)

from agentic_validator import (
    BaseAgenticValidator,
    Violation,
    ValidationPayload,
)

__all__ = [
    "BaseAgenticValidator",
    "Violation",
    "ValidationPayload",
]
