"""
Unified Base Agentic Validator for AI-First Monorepo.
Provides a standardized, deterministic foundation for all verification and QA scripts.
Guarantees:
  - Deterministic JSON output ONLY (no raw, unstructured terminal logs).
  - Explicit violation objects with actionable programmatic fixes.
  - Standard exit codes (0 = PASS, 1 = FAIL).
  - Automated CLI argument parsing and execution timing.
"""

import sys
import os
import json
import time
import argparse
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field


@dataclass
class Violation:
    file: str
    fix: str
    rule: Optional[str] = None
    line: Optional[int] = None
    column: Optional[int] = None
    message: Optional[str] = None
    code_snippet: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {
            "file": self.file,
            "fix": self.fix,
        }
        if self.rule:
            result["rule"] = self.rule
        if self.line is not None:
            result["line"] = self.line
        if self.column is not None:
            result["column"] = self.column
        if self.message:
            result["message"] = self.message
        if self.code_snippet:
            result["code_snippet"] = self.code_snippet
        return result


@dataclass
class ValidationPayload:
    status: str  # "PASS" | "FAIL"
    rule: str
    violations: List[Dict[str, Any]] = field(default_factory=list)
    checked_items: int = 0
    duration_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "rule": self.rule,
            "violations": self.violations,
            "checked_items": self.checked_items,
            "duration_ms": self.duration_ms,
            "metadata": self.metadata,
        }


class BaseAgenticValidator:
    """
    Standardized base validator class for AI-friendly verification scripts.
    Subclasses must set `rule_name` and implement `execute_validation()`.
    """
    rule_name: str = "Universal Invariant Rule"
    validator_name: str = "base_agentic_validator"

    def __init__(self, repo_root: Optional[str] = None, args: Optional[argparse.Namespace] = None):
        self.repo_root = os.path.abspath(repo_root or self.discover_repo_root())
        self.args = args or argparse.Namespace()
        self.violations: List[Violation] = []
        self.checked_count: int = 0
        self.metadata: Dict[str, Any] = {}

    @classmethod
    def discover_repo_root(cls) -> str:
        """Traverse upwards to find monorepo root marked by AGENTS.md or Makefile."""
        curr = os.path.abspath(os.getcwd())
        while True:
            if os.path.exists(os.path.join(curr, "AGENTS.md")) and os.path.exists(os.path.join(curr, "Makefile")):
                return curr
            parent = os.path.dirname(curr)
            if parent == curr:
                return os.path.abspath(os.getcwd())
            curr = parent

    def add_violation(
        self,
        file: str,
        fix: str,
        rule: Optional[str] = None,
        line: Optional[int] = None,
        column: Optional[int] = None,
        message: Optional[str] = None,
        code_snippet: Optional[str] = None,
    ):
        """Record a violation with structured remediation guidance."""
        rel_file = file
        if os.path.isabs(file):
            try:
                rel_file = os.path.relpath(file, self.repo_root).replace(os.sep, "/")
            except ValueError:
                rel_file = file

        self.violations.append(
            Violation(
                file=rel_file,
                fix=fix,
                rule=rule or self.rule_name,
                line=line,
                column=column,
                message=message,
                code_snippet=code_snippet,
            )
        )

    def execute_validation(self):
        """Subclasses implement specific invariant validation here."""
        raise NotImplementedError("Subclasses must implement execute_validation()")

    def run(self) -> int:
        """
        Execute validation, format deterministic JSON payload, write strictly to stdout,
        and return standard exit code: 0 = PASS, 1 = FAIL.
        """
        start = time.time()
        try:
            self.execute_validation()
            duration_ms = round((time.time() - start) * 1000.0, 2)

            is_pass = len(self.violations) == 0
            payload = ValidationPayload(
                status="PASS" if is_pass else "FAIL",
                rule=self.rule_name,
                violations=[v.to_dict() for v in self.violations],
                checked_items=self.checked_count,
                duration_ms=duration_ms,
                metadata=self.metadata,
            )

            # Output ONLY structured JSON
            print(json.dumps(payload.to_dict(), indent=2))
            return 0 if is_pass else 1

        except Exception as e:
            duration_ms = round((time.time() - start) * 1000.0, 2)
            error_payload = {
                "status": "FAIL",
                "rule": self.rule_name,
                "error": {
                    "type": type(e).__name__,
                    "message": str(e),
                },
                "violations": [
                    {
                        "file": "SYSTEM",
                        "fix": "Resolve unexpected script execution exception",
                        "message": str(e),
                    }
                ],
                "checked_items": self.checked_count,
                "duration_ms": duration_ms,
            }
            print(json.dumps(error_payload, indent=2))
            return 1

    @classmethod
    def create_parser(cls) -> argparse.ArgumentParser:
        """Construct standard CLI arguments for agentic validators."""
        parser = argparse.ArgumentParser(
            prog=cls.validator_name,
            description=f"Agentic Validator for {cls.rule_name}",
        )
        parser.add_argument("--root", type=str, default=None, help="Repository root path")
        parser.add_argument("--strict", action="store_true", help="Enforce zero-tolerance validation")
        return parser

    @classmethod
    def main(cls, args: Optional[List[str]] = None) -> int:
        """Standard CLI entry point."""
        parser = cls.create_parser()
        parsed = parser.parse_args(args)
        validator = cls(repo_root=parsed.root, args=parsed)
        code = validator.run()
        return code
