#!/usr/bin/env python3
"""
Boundary Invariant Validator for AI-First Monorepo.
Inherits from BaseAgenticValidator to guarantee structured JSON output ONLY and standard exit codes.

Enforces:
1. Unidirectional Dependency: packages/ must NEVER import from apps/.
2. Encapsulation: External domains must import only via public contracts (index, api, or root package exports), not deep internal src paths.
3. Common Zero-Inbound: packages/common must have ZERO internal monorepo dependencies.
4. Directed Acyclic Graph (DAG): Domain dependency graph must be strictly acyclic.
"""

import os
import re
import sys
from typing import List, Dict, Set, Tuple

# Ensure script can locate base validator
current_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.dirname(os.path.dirname(current_dir))
common_dir = os.path.join(repo_root, "packages", "common")
if common_dir not in sys.path:
    sys.path.insert(0, common_dir)
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from agentic_validator import BaseAgenticValidator


class BoundaryValidator(BaseAgenticValidator):
    rule_name: str = "Cross-domain boundary invariant"
    validator_name: str = "check_boundaries"

    # Regex patterns for cross-domain imports
    PYTHON_APPS_IMPORT = re.compile(r"^\s*(?:from\s+apps(?:\.|\s)|import\s+apps\b)")
    JS_APPS_IMPORT = re.compile(r"^\s*(?:import\s+.*?\s+from\s+['\"]|export\s+.*?\s+from\s+['\"]|require\(['\"])(?:apps\/|@apps\/|\.\.\/.*apps\/)")
    
    # packages/common may not import any domain. Match import syntax, not bare path strings.
    PY_COMMON_IMPORT = re.compile(r"^\s*(?:from|import)\s+(?:apps|packages)\b")
    JS_COMMON_IMPORT = re.compile(
        # Statements at line start: from-clause (also closing a multi-line list) and side-effect import
        r"(?:^\s*(?:(?:import|export)\b[^'\"]*?\bfrom|\}\s*from|import)\s*"
        # require() and dynamic import() anywhere on a line that is not a comment
        r"|^(?!\s*(?://|/?\*)).*?\b(?:require|import)\s*\(\s*)"
        r"['\"]@?(?:apps|packages)/"
    )
    # Languages without an import-aware pattern: any quoted monorepo path
    QUOTED_DOMAIN_PATH = re.compile(r"['\"]@?(?:apps|packages)/")

    # Deep internal package import patterns
    JS_DEEP_IMPORT = re.compile(r"(?:import\s+.*?\s+from\s+|require\()\s*['\"](?:@?packages\/)?([^/]+)\/src\/")
    PY_DEEP_IMPORT = re.compile(r"^\s*from\s+packages\.([^.]+)\.src\.")

    CODE_EXTENSIONS = {".ts", ".tsx", ".js", ".jsx", ".py", ".go", ".rs"}
    IGNORE_DIRS = {".git", "node_modules", "target", "dist", "build", ".turbo", "__pycache__", ".cache", ".ai/cache"}

    def execute_validation(self):
        apps_dir = os.path.join(self.repo_root, "apps")
        packages_dir = os.path.join(self.repo_root, "packages")

        # 1. Scan packages/ for illegal imports of apps/
        self._check_unidirectional_imports(packages_dir)

        # 2. Check packages/common for inbound monorepo dependencies
        self._check_common_package_isolation(os.path.join(packages_dir, "common"))

        # 3. Check deep package encapsulation violations
        self._check_package_encapsulation(apps_dir, packages_dir)

        # 4. Check for cyclic dependencies across declared packages
        self._check_cyclic_dependencies()

    def _check_unidirectional_imports(self, packages_dir: str):
        if not os.path.exists(packages_dir):
            return

        for root, dirs, files in os.walk(packages_dir):
            dirs[:] = [d for d in dirs if d not in self.IGNORE_DIRS]
            for file in files:
                _, ext = os.path.splitext(file)
                if ext not in self.CODE_EXTENSIONS:
                    continue

                file_path = os.path.join(root, file)
                self.checked_count += 1

                try:
                    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                        for line_idx, line in enumerate(f, start=1):
                            # Check Python apps import
                            if ext == ".py" and self.PYTHON_APPS_IMPORT.search(line):
                                self.add_violation(
                                    file=file_path,
                                    line=line_idx,
                                    rule="Unidirectional Dependency (apps/ -> packages/ ONLY)",
                                    message="Illegal import of 'apps/' inside 'packages/' domain.",
                                    fix="Remove import of apps/*. Move shared domain logic or contracts into packages/common or dedicated package.",
                                    code_snippet=line.strip(),
                                )

                            # Check JS/TS apps import
                            elif ext in {".ts", ".tsx", ".js", ".jsx"} and self.JS_APPS_IMPORT.search(line):
                                self.add_violation(
                                    file=file_path,
                                    line=line_idx,
                                    rule="Unidirectional Dependency (apps/ -> packages/ ONLY)",
                                    message="Illegal import of 'apps/' inside 'packages/' domain.",
                                    fix="Remove import of apps/*. Move shared domain logic or contracts into packages/common or dedicated package.",
                                    code_snippet=line.strip(),
                                )
                except Exception:
                    pass

    def _check_common_package_isolation(self, common_dir: str):
        if not os.path.exists(common_dir):
            return

        for root, dirs, files in os.walk(common_dir):
            dirs[:] = [d for d in dirs if d not in self.IGNORE_DIRS]
            for file in files:
                _, ext = os.path.splitext(file)
                if ext not in self.CODE_EXTENSIONS:
                    continue

                file_path = os.path.join(root, file)
                if ext == ".py":
                    pattern = self.PY_COMMON_IMPORT
                elif ext in {".ts", ".tsx", ".js", ".jsx"}:
                    pattern = self.JS_COMMON_IMPORT
                else:
                    pattern = self.QUOTED_DOMAIN_PATH

                try:
                    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                        for line_idx, line in enumerate(f, start=1):
                            # common cannot import from other packages or apps
                            if pattern.search(line):
                                self.add_violation(
                                    file=file_path,
                                    line=line_idx,
                                    rule="Common Zero-Inbound Invariant",
                                    message="packages/common must have zero monorepo dependencies.",
                                    fix="Remove monorepo internal import from packages/common. Common primitives must remain pure and independent.",
                                    code_snippet=line.strip(),
                                )
                except Exception:
                    pass

    def _check_package_encapsulation(self, apps_dir: str, packages_dir: str):
        dirs_to_check = [d for d in (apps_dir, packages_dir) if os.path.exists(d)]
        for base in dirs_to_check:
            for root, dirs, files in os.walk(base):
                dirs[:] = [d for d in dirs if d not in self.IGNORE_DIRS]
                for file in files:
                    _, ext = os.path.splitext(file)
                    if ext not in self.CODE_EXTENSIONS:
                        continue

                    file_path = os.path.join(root, file)
                    rel_source = os.path.relpath(file_path, self.repo_root).replace(os.sep, "/")
                    source_pkg = rel_source.split("/")[1] if rel_source.startswith("packages/") else None

                    try:
                        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                            for line_idx, line in enumerate(f, start=1):
                                js_match = self.JS_DEEP_IMPORT.search(line)
                                if js_match:
                                    target_pkg = js_match.group(1)
                                    # Deep internal import is only valid if inside same package
                                    if target_pkg != source_pkg:
                                        self.add_violation(
                                            file=file_path,
                                            line=line_idx,
                                            rule="Package Encapsulation Boundary",
                                            message=f"Deep import into private internal 'packages/{target_pkg}/src/'.",
                                            fix=f"Import only from public package entry point 'packages/{target_pkg}' or public contract.",
                                            code_snippet=line.strip(),
                                        )

                                py_match = self.PY_DEEP_IMPORT.search(line)
                                if py_match:
                                    target_pkg = py_match.group(1)
                                    if target_pkg != source_pkg:
                                        self.add_violation(
                                            file=file_path,
                                            line=line_idx,
                                            rule="Package Encapsulation Boundary",
                                            message=f"Deep import into private internal 'packages.{target_pkg}.src'.",
                                            fix=f"Import from public contract 'packages.{target_pkg}' instead.",
                                            code_snippet=line.strip(),
                                        )
                    except Exception:
                        pass

    def _check_cyclic_dependencies(self):
        # Scan declared dependencies in all AGENTS.md files
        agents_files = []
        for root, dirs, files in os.walk(self.repo_root):
            dirs[:] = [d for d in dirs if d not in self.IGNORE_DIRS]
            if "AGENTS.md" in files:
                agents_files.append(os.path.join(root, "AGENTS.md"))

        adj_list: Dict[str, List[str]] = {}
        for af in agents_files:
            rel = os.path.relpath(af, self.repo_root).replace(os.sep, "/")
            dom = os.path.dirname(rel)
            if dom in ("", "."):
                continue

            with open(af, "r", encoding="utf-8") as f:
                content = f.read()

            # Extract depends_on from frontmatter if present
            deps = []
            fm_match = re.search(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
            if fm_match:
                for line in fm_match.group(1).splitlines():
                    if "depends_on:" in line:
                        parts = line.split(":", 1)[1].strip().strip("[]")
                        if parts:
                            deps = [p.strip().strip("\"'") for p in parts.split(",") if p.strip()]

            adj_list[dom] = deps

        # Check for cycles using DFS
        visited: Dict[str, int] = {}  # 0: unvisited, 1: visiting, 2: visited
        cycle_detected = []

        def dfs(node: str, path: List[str]):
            visited[node] = 1
            path.append(node)
            for neighbor in adj_list.get(node, []):
                if neighbor not in visited or visited[neighbor] == 0:
                    dfs(neighbor, path)
                elif visited[neighbor] == 1:
                    cycle = path[path.index(neighbor):] + [neighbor]
                    cycle_detected.append(cycle)
            path.pop()
            visited[node] = 2

        for node in list(adj_list.keys()):
            if visited.get(node, 0) == 0:
                dfs(node, [])

        if cycle_detected:
            for cycle in cycle_detected:
                cycle_str = " -> ".join(cycle)
                self.add_violation(
                    file="AGENTS.md",
                    rule="Directed Acyclic Graph (No Circular Dependencies)",
                    message=f"Circular dependency cycle detected: {cycle_str}",
                    fix=f"Refactor dependencies to break cycle {cycle_str}. Extract shared interfaces to packages/common.",
                )


if __name__ == "__main__":
    sys.exit(BoundaryValidator.main())
