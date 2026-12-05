#!/usr/bin/env python3
"""
Update shared files to the latest template release (`make template-update`). Behaviors @B-004-11
to @B-004-20. Decision: ADR 0006.

    make template-update [DRY_RUN=1] [TEMPLATE_URL=<url or path>]

Order, stopping at the first failure:
1. refuse a dirty tree;
2. read project.json: the template repository and the recorded release (`template.version`);
3. fetch the template tags `v*` into `refs/template/*` (from TEMPLATE_URL, default
   https://github.com/<template repository>.git);
4. choose the target: the highest release tag above the recorded one, or "up to date";
5. read files.json, project.json, CHANGELOG.md and the trees at both tags, and the local tree
   (HEAD for the dry run; the origin default branch for the proposal);
6. rewrite base and target text with the base and target identity pairs, then plan each shared
   path with `git merge-file -p -L local -L <base> -L <target>`;
7. DRY_RUN=1: print the report and stop. Otherwise:
8. stop when the remote branch `template/update` holds a commit without the `Template-Update`
   trailer (a human fix): "merge or close the open proposal first";
9. build 1 commit on the origin default branch with a temporary index (the checkout is not
   touched): the plan with file modes, `template.version`, 1 CHANGELOG line, trailer
   `Template-Update: <to>`; point the local `template/update` at it;
10. `git push --force-with-lease` of `template/update` only;
11. edit the open pull request of `template/update`, or create it. Never merge, never auto-merge.

Release notes are data: their "Needs manual change" lines are listed, never executed.
Thin shell around the pure core in template_sync.py. Exit 0 = proposed, planned or up to date;
1 = refused or failed.
"""

import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from typing import Callable, Dict, List, Mapping, Optional, TextIO, Tuple

current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

import template_sync  # noqa: E402

MAP_FILE = ".ai/template-sync/files.json"
PROJECT_FILE = ".ai/template-sync/project.json"
TAG_REFS = "refs/template/"
SUBMODULE_MODE = 0o160000
CHANGELOG = "CHANGELOG.md"
BRANCH = template_sync.PROPOSAL_BRANCH
GhRunner = Callable[[List[str]], Tuple[int, str]]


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


def compute_update(root: str, url: str, local_ref: str = "HEAD") -> Optional[Update]:
    """Fetch the template tags and plan the update against `local_ref`. None when up to date."""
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
    base_tree, target_tree, local_tree = _tree(root, base_ref), _tree(root, target_ref), _tree(root, local_ref)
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
    try:
        changelog = _git(root, "show", f"{target_ref}:{CHANGELOG}")
    except Refused:
        changelog = ""
    notes = template_sync.release_notes(changelog, recorded, target)
    manual = manual + template_sync.manual_changes(notes)
    return Update(report=template_sync.update_report(recorded, target, plans, manual, notes), plans=plans)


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
    versions = ", ".join(version for version, _ in report["release_notes"]) or "none"
    out.write(f"Release notes: {versions}\n")


def _default_branch(root: str) -> str:
    out = _git(root, "ls-remote", "--symref", "origin", "HEAD")
    for line in out.splitlines():
        if line.startswith("ref: refs/heads/") and line.endswith("\tHEAD"):
            return line[len("ref: refs/heads/"):-len("\tHEAD")]
    raise Refused("cannot find the default branch of origin")


def _guard_proposal(root: str, default: str) -> str:
    """The remote `template/update` head ("" when absent). Refuse when it holds a commit without the trailer."""
    out = _git(root, "ls-remote", "origin", f"refs/heads/{BRANCH}")
    if not out.strip():
        return ""
    head = out.split()[0]
    _git(root, "fetch", "--quiet", "origin", f"+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}")
    for commit in _git(root, "rev-list", f"refs/remotes/origin/{default}..refs/remotes/origin/{BRANCH}").split():
        trailer = _git(root, "log", "-1", f"--format=%(trailers:key={template_sync.TRAILER},valueonly)", commit)
        if not trailer.strip():
            raise Refused(
                f"the open proposal on {BRANCH} has a commit without the {template_sync.TRAILER} trailer "
                f"({commit[:12]}): merge or close the open proposal first"
            )
    return head


def _build_commit(root: str, parent: str, update: Update) -> str:
    """1 commit on `parent` with the plan applied, through a temporary index. The checkout is not touched."""
    report = update.report
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tmp, "index"))

        def git(*args: str, data: Optional[bytes] = None) -> str:
            result = subprocess.run(["git", *args], cwd=root, env=env, input=data, capture_output=True)
            if result.returncode != 0:
                raise Refused(f"git {' '.join(args)} failed: {result.stderr.decode('utf-8', 'replace').strip()}")
            return result.stdout.decode("utf-8").strip()

        def put(path: str, data: bytes, mode: int) -> None:
            sha = git("hash-object", "-w", "--stdin", data=data)
            git("update-index", "--add", "--cacheinfo", f"{mode:o},{sha},{path}")

        git("read-tree", parent)
        for plan in update.plans:
            if plan.action == "delete":
                git("update-index", "--force-remove", "--", plan.path)
            elif plan.content is not None and plan.mode is not None:
                put(plan.path, plan.content, plan.mode)
        project = json.loads(_git(root, "show", f"{parent}:{PROJECT_FILE}"))
        project["template"]["version"] = report["to_version"]
        put(PROJECT_FILE, (json.dumps(project, indent=2) + "\n").encode("utf-8"), 0o100644)
        try:
            changelog = template_sync.add_changelog_line(
                _git(root, "show", f"{parent}:{CHANGELOG}") + "\n",
                f"- Template update: {report['from_version']} -> {report['to_version']}.",
            )
        except (Refused, ValueError) as exc:
            raise Refused(f"{CHANGELOG}: {exc}") from exc
        changelog_mode = _tree(root, parent).get(CHANGELOG, (0o100644, ""))[0]
        put(CHANGELOG, changelog.rstrip("\n").encode("utf-8") + b"\n", changelog_mode)
        tree = git("write-tree")
        message = f"{template_sync.proposal_title(report)}\n\n{template_sync.TRAILER}: {report['to_version']}\n"
        return git("commit-tree", tree, "-p", parent, "-m", message)


def _gh_runner(root: str) -> GhRunner:
    def run_gh(args: List[str]) -> Tuple[int, str]:
        try:
            result = subprocess.run(["gh", *args], cwd=root, capture_output=True, text=True)
        except FileNotFoundError:
            return 127, "gh is not installed"
        return result.returncode, result.stdout if result.returncode == 0 else result.stderr

    return run_gh


def _open_or_refresh_pr(update: Update, default: str, gh: GhRunner) -> str:
    """Edit the open pull request of the proposal branch, or create it. Return its URL."""
    title = template_sync.proposal_title(update.report)
    code, listed = gh(["pr", "list", "--head", BRANCH, "--state", "open", "--json", "number,url"])
    if code != 0:
        raise Refused(f"gh pr list failed: {listed.strip()}")
    try:
        pulls = json.loads(listed or "[]")
    except ValueError as exc:
        raise Refused(f"gh pr list returned no JSON: {exc}") from exc
    with tempfile.TemporaryDirectory() as tmp:
        body_file = os.path.join(tmp, "body.md")
        with open(body_file, "w", encoding="utf-8") as handle:
            handle.write(template_sync.render_body(update.report))
        if pulls:
            number = str(pulls[0]["number"])
            code, text = gh(["pr", "edit", number, "--title", title, "--body-file", body_file])
            verb = "edit"
        else:
            code, text = gh(["pr", "create", "--base", default, "--head", BRANCH, "--title", title,
                             "--body-file", body_file])
            verb = "create"
    if code != 0:
        raise Refused(f"gh pr {verb} failed: {text.strip()}. The branch is pushed; run make template-update again")
    return text.strip().splitlines()[-1] if text.strip() else ""


def propose(root: str, url: str, out: TextIO, gh: GhRunner) -> int:
    if _git(root, "branch", "--show-current").strip() == BRANCH:
        raise Refused(f"switch away from {BRANCH} first: the update rewrites that branch")
    default = _default_branch(root)
    _git(root, "fetch", "--quiet", "origin", f"+refs/heads/{default}:refs/remotes/origin/{default}")
    parent = _git(root, "rev-parse", f"refs/remotes/origin/{default}").strip()
    update = compute_update(root, url, local_ref=parent)
    if update is None:
        return -1
    remote_head = _guard_proposal(root, default)
    commit = _build_commit(root, parent, update)
    _git(root, "update-ref", f"refs/heads/{BRANCH}", commit)
    push = subprocess.run(
        ["git", "push", "--quiet", f"--force-with-lease=refs/heads/{BRANCH}:{remote_head}", "origin",
         f"refs/heads/{BRANCH}:refs/heads/{BRANCH}"],
        cwd=root, capture_output=True, text=True,
    )
    if push.returncode != 0:
        raise Refused(f"git push of {BRANCH} failed (the local branch is kept): {push.stderr.strip()}")
    pr_url = _open_or_refresh_pr(update, default, gh)
    report = update.report
    out.write(f"Template update {report['from_version']} -> {report['to_version']} proposed on {BRANCH}: "
              f"{pr_url} ({len(report['conflicts'])} conflict(s))\n")
    return 0


def run(
    root: str,
    env: Mapping[str, str],
    out: TextIO = sys.stdout,
    err: TextIO = sys.stderr,
    gh: Optional[GhRunner] = None,
) -> int:
    try:
        if _git(root, "status", "--porcelain").strip():
            raise Refused("the tree has uncommitted changes: commit or discard them first, then run the update again")
        project = _product(root)
        url = template_url(project, env)
        if env.get("DRY_RUN") == "1":
            update = compute_update(root, url)
            if update is not None:
                print_report(update.report, out)
                return 0
        elif propose(root, url, out, gh or _gh_runner(root)) == 0:
            return 0
    except (Refused, ValueError, OSError, template_sync.MergeError) as exc:
        err.write(f"template-update: {exc}\n")
        return 1
    origin = project["template"]
    assert origin is not None
    out.write(f"up to date with {origin['version']}\n")
    return 0


def main() -> int:
    result = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    root = result.stdout.strip() if result.returncode == 0 else os.getcwd()
    return run(root, os.environ)


if __name__ == "__main__":
    sys.exit(main())
