#!/usr/bin/env python3
"""
Plan a template update (`make template-update DRY_RUN=1`). Behaviors @B-004-12, @B-004-13,
@B-004-14, @B-004-16, @B-004-17. Decision: ADR 0006.

    make template-update DRY_RUN=1 [TEMPLATE_URL=<url or path>]

Order, stopping at the first failure:
1. refuse a dirty tree;
2. read project.json: the template repository and the recorded release (`template.version`);
3. fetch the template tags `v*` into `refs/template/*` (from TEMPLATE_URL, default
   https://github.com/<template repository>.git); no other ref changes;
4. choose the target: the highest release tag above the recorded one, or "up to date";
5. read files.json, project.json and the trees at both tags, and the product HEAD tree;
6. rewrite base and target text with the base and target identity pairs, then plan each shared
   path with `git merge-file -p -L local -L <base> -L <target>`;
7. print the report. Only DRY_RUN=1 exists: the run writes no file, branch, commit or pull request.

Thin shell around the pure core in template_sync.py. Exit 0 = planned or up to date; 1 = refused or failed.
"""

import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, TextIO, Tuple

current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

import template_sync  # noqa: E402

MAP_FILE = ".ai/template-sync/files.json"
PROJECT_FILE = ".ai/template-sync/project.json"
TAG_REFS = "refs/template/"
SUBMODULE_MODE = 0o160000


class Refused(Exception):
    """The update stops; nothing changed."""


@dataclass
class Update:
    report: template_sync.UpdateReport
    plans: List[template_sync.FilePlan]


def _git(root: str, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if result.returncode != 0:
        raise Refused(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def _git_bytes(root: str, *args: str) -> bytes:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True)
    if result.returncode != 0:
        raise Refused(f"git {' '.join(args)} failed: {result.stderr.decode('utf-8', 'replace').strip()}")
    return result.stdout


def merge_file(local: bytes, base: bytes, new: bytes, target_label: str, base_label: str = "base") -> Tuple[bytes, int]:
    """`git merge-file -p -L local -L <base> -L <target>` on 3 temporary files: (content, exit code)."""
    with tempfile.TemporaryDirectory() as tmp:
        names = []
        for name, data in (("local", local), ("base", base), ("new", new)):
            path = os.path.join(tmp, name)
            with open(path, "wb") as handle:
                handle.write(data)
            names.append(path)
        result = subprocess.run(
            ["git", "merge-file", "-p", "-L", "local", "-L", base_label, "-L", target_label, *names],
            capture_output=True,
        )
        return result.stdout, result.returncode


def _tree(root: str, ref: str) -> Dict[str, Tuple[int, str]]:
    """path -> (mode, blob id) of every file in `ref`. Submodules are left out."""
    entries: Dict[str, Tuple[int, str]] = {}
    for record in _git(root, "ls-tree", "-r", "-z", ref).split("\0"):
        if not record:
            continue
        meta, path = record.split("\t", 1)
        mode, _, sha = meta.split(" ")
        if int(mode, 8) != SUBMODULE_MODE:
            entries[path] = (int(mode, 8), sha)
    return entries


def _json_at(root: str, ref: str, path: str) -> object:
    try:
        return json.loads(_git(root, "show", f"{ref}:{path}"))
    except ValueError as exc:
        raise Refused(f"{path} at {ref} is not valid JSON: {exc}") from exc


class _Blobs:
    """Read blobs by id, once, and rewrite text blobs with 1 identity pair."""

    def __init__(self, root: str) -> None:
        self.root = root
        self.cache: Dict[str, bytes] = {}

    def get(
        self, tree: Mapping[str, Tuple[int, str]], path: str, pair: Optional[template_sync.RewritePair]
    ) -> Optional[template_sync.Blob]:
        entry = tree.get(path)
        if entry is None:
            return None
        mode, sha = entry
        if sha not in self.cache:
            self.cache[sha] = _git_bytes(self.root, "cat-file", "blob", sha)
        blob = template_sync.Blob(data=self.cache[sha], mode=mode)
        if pair is None or template_sync.is_binary(blob):
            return blob
        try:
            text = blob.data.decode("utf-8")
        except UnicodeDecodeError:
            return blob
        return template_sync.Blob(data=template_sync.rewrite_identity(text, [pair]).encode("utf-8"), mode=mode)


def _product(root: str) -> template_sync.Project:
    with open(os.path.join(root, PROJECT_FILE), "r", encoding="utf-8") as handle:
        project = template_sync.parse_project(json.load(handle))
    if project["template"] is None:
        raise Refused("template is not set in project.json: this is the template itself, or it is not onboarded yet")
    return project


def template_url(project: template_sync.Project, env: Mapping[str, str]) -> str:
    origin = project["template"]
    assert origin is not None
    return env.get("TEMPLATE_URL") or f"https://github.com/{origin['repository']}.git"


def compute_update(root: str, url: str) -> Optional[Update]:
    """Fetch the template tags and plan the update. None when the product is up to date."""
    project = _product(root)
    origin = project["template"]
    assert origin is not None
    recorded = origin["version"]
    fetch = subprocess.run(
        ["git", "fetch", "--quiet", "--no-tags", "--force", url, f"+refs/tags/v*:{TAG_REFS}v*"],
        cwd=root, capture_output=True, text=True,
    )
    if fetch.returncode != 0:
        raise Refused(f"cannot fetch the template tags from {url}: {fetch.stderr.strip()}")
    tags = [line for line in _git(root, "for-each-ref", "--format=%(refname:lstrip=2)", TAG_REFS).splitlines() if line]
    target = template_sync.choose_target(recorded, tags)
    if target is None:
        return None
    base_ref, target_ref = TAG_REFS + recorded, TAG_REFS + target
    base_map = template_sync.parse_file_map(_json_at(root, base_ref, MAP_FILE))
    target_map = template_sync.parse_file_map(_json_at(root, target_ref, MAP_FILE))
    base_identity = template_sync.parse_project(_json_at(root, base_ref, PROJECT_FILE))["identity"]
    target_identity = template_sync.parse_project(_json_at(root, target_ref, PROJECT_FILE))["identity"]
    base_tree, target_tree, local_tree = _tree(root, base_ref), _tree(root, target_ref), _tree(root, "HEAD")
    planned, manual = template_sync.update_paths(base_map, target_map, base_tree, target_tree)
    base_pair = template_sync.RewritePair(old=base_identity, new=project["identity"])
    target_pair = template_sync.RewritePair(old=target_identity, new=project["identity"])
    blobs = _Blobs(root)

    def merge3(local: bytes, base: bytes, new: bytes) -> Tuple[bytes, int]:
        return merge_file(local, base, new, target_label=target, base_label=recorded)

    plans = [
        template_sync.plan_file(
            path,
            blobs.get(base_tree, path, base_pair),
            blobs.get(target_tree, path, target_pair),
            blobs.get(local_tree, path, None),
            merge3,
        )
        for path in planned
    ]
    return Update(report=template_sync.update_report(recorded, target, plans, manual), plans=plans)


def print_report(report: template_sync.UpdateReport, out: TextIO) -> None:
    out.write(f"Template update {report['from_version']} -> {report['to_version']} (dry run: no file changed)\n")
    sections: List[Tuple[str, List[str]]] = [
        ("Conflicts", [f"{p.path}: {p.reason}" for p in report["conflicts"]]),
        ("Needs manual change", report["needs_manual_change"]),
        ("Kept deleted", report["kept_deleted"]),
        ("Changed", [f"{p.action} {p.path}: {p.reason}" for p in report["changed"]]),
    ]
    for title, lines in sections:
        out.write(f"{title} ({len(lines)}):\n")
        for line in lines:
            out.write(f"  - {line}\n")


def run(root: str, env: Mapping[str, str], out: TextIO = sys.stdout, err: TextIO = sys.stderr) -> int:
    try:
        if _git(root, "status", "--porcelain").strip():
            raise Refused("the tree has uncommitted changes: commit or discard them first, then run the update again")
        if env.get("DRY_RUN") != "1":
            raise Refused("only the dry run exists yet: run make template-update DRY_RUN=1")
        project = _product(root)
        update = compute_update(root, template_url(project, env))
    except (Refused, ValueError, OSError, template_sync.MergeError) as exc:
        err.write(f"template-update: {exc}\n")
        return 1
    if update is None:
        origin = project["template"]
        assert origin is not None
        out.write(f"up to date with {origin['version']}\n")
        return 0
    print_report(update.report, out)
    return 0


def main() -> int:
    result = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    root = result.stdout.strip() if result.returncode == 0 else os.getcwd()
    return run(root, os.environ)


if __name__ == "__main__":
    sys.exit(main())
