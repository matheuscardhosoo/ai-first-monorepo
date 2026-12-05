#!/usr/bin/env python3
"""
Onboard a new copy of the template (`make onboard`). Behaviors @B-004-4, @B-004-5, @B-004-7,
@B-004-9, @B-004-10.

    make onboard NAME=invoice-hub OWNER=acme DESCRIPTION="..." PREFIX=INV [PREVIEW=1]

Order, stopping at the first failure:
1. refuse a dirty tree;
2. report "already onboarded" when project.json has `template` set, and change nothing;
3. collect the answers (ask for a missing one only on a terminal) and validate them;
4. build the plan from .ai/template-sync/files.json;
5. print the plan; stop here with PREVIEW=1;
6. apply: delete example and history files, rewrite the identity in shared and starter files,
   reset `reset_on_onboard` files;
7. write project.json: the product identity, and `template` with the template release;
8. run `make index-context`, `make eval-accept`, `make verify`;
9. print the human-only host steps (labels, branch protection, merge style).

No network call and no code-host call. Thin shell around the pure core in template_sync.py.
Exit 0 = onboarded, previewed or already onboarded; 1 = refused or failed.
"""

import json
import os
import subprocess
import sys
from typing import Callable, Dict, List, Mapping, Optional, TextIO

current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

import template_sync  # noqa: E402

MAP_FILE = ".ai/template-sync/files.json"
PROJECT_FILE = ".ai/template-sync/project.json"
UNDO = "git restore . && git clean -fd"
ENV_FOR_FIELD = {"name": "NAME", "owner": "OWNER", "description": "DESCRIPTION", "prefix": "PREFIX"}
HINTS = {
    "name": "product name, e.g. invoice-hub",
    "owner": "code-host owner, e.g. acme",
    "description": "1 line, no backtick",
    "prefix": "issue prefix, e.g. INV",
}


FINISH_STEPS = (["make", "index-context"], ["make", "eval-accept"], ["make", "verify"])
HOST_STEPS = """\
Next: the host steps. Only a human does these; agents are told never to.
1. Create the repository {repository} on your code host and push `master`.
2. Create the labels. `ready` is the most important one: a human adds it, then an agent may start.
     gh label create ready --color 0E8A16 --description "Human approved: an agent may start"
     gh label create ai-first --color 5319E7
     gh label create bug --color D73A4A --force
     gh label create size:S --color C2E0C6
     gh label create size:M --color FEF2C0
     gh label create size:L --color F9D0C4
3. Turn on branch protection for `master`: require a pull request and the "Build & Test" check.
4. Choose a merge style (squash or rebase), and write it in docs/ops/repository.md.
5. Optional: publish the guide (Settings -> Pages -> Deploy from a branch -> `master` and `/docs`).
"""


def _run_in(root: str) -> Callable[[List[str]], int]:
    def run_cmd(cmd: List[str]) -> int:
        env = {k: v for k, v in os.environ.items() if k not in ENV_FOR_FIELD.values() and k != "PREVIEW"}
        return subprocess.run(cmd, cwd=root, env=env).returncode

    return run_cmd


def _reset_text(path: str, project: template_sync.Project) -> Optional[str]:
    """The start state of a reset file that onboarding writes. The other reset files are generated:
    the finish steps (`make index-context`, `make eval-accept`) refresh them."""
    if path == "CHANGELOG.md":
        return template_sync.changelog_start(project["identity"]["repository"], project["version"])
    if path == "packages/agent-evals/datasets-product.json":
        return "[]\n"
    return None


class Refused(Exception):
    """Onboarding stops before any file changes."""


def _git(root: str, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if result.returncode != 0:
        raise Refused(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def _read_json(root: str, rel: str) -> object:
    with open(os.path.join(root, rel), "r", encoding="utf-8") as handle:
        return json.load(handle)


def _collect(env: Mapping[str, str], interactive: bool, ask: Callable[[str], str]) -> Dict[str, Optional[str]]:
    raw: Dict[str, Optional[str]] = {}
    for name, var in ENV_FOR_FIELD.items():
        value: Optional[str] = env.get(var)
        if (value is None or not value.strip()) and interactive:
            value = ask(f"{name} ({HINTS[name]}): ")
        raw[name] = value
    return raw


def _read_texts(root: str, file_map: template_sync.FileMap, paths: List[str]) -> Dict[str, str]:
    """The text of each shared and starter file. Links and binary files are left out."""
    texts: Dict[str, str] = {}
    for path in paths:
        if template_sync.resolve_path(path, file_map).group not in ("shared", "starter"):
            continue
        full = os.path.join(root, path)
        if os.path.islink(full) or not os.path.isfile(full):
            continue
        try:
            with open(full, "r", encoding="utf-8", newline="") as handle:
                texts[path] = handle.read()
        except UnicodeDecodeError:
            continue
    return texts


def _print_plan(plan: template_sync.OnboardingPlan, answers: template_sync.Answers, out: TextIO) -> None:
    out.write(f"Onboarding plan for {answers['owner']}/{answers['name']} (prefix {answers['prefix']}):\n")
    sections = (("Delete", plan.delete), ("Rewrite", plan.rewrite), ("Reset", plan.reset))
    for title, paths in sections:
        out.write(f"{title} ({len(paths)} files):\n")
        for path in paths:
            out.write(f"  - {path}\n")


def _prune_empty_dirs(root: str, deleted: List[str]) -> None:
    folders = sorted({os.path.dirname(p) for p in deleted if os.path.dirname(p)}, key=len, reverse=True)
    for folder in folders:
        current = folder
        while current:
            full = os.path.join(root, current)
            if not os.path.isdir(full) or os.listdir(full):
                break
            os.rmdir(full)
            current = os.path.dirname(current)


def _apply(
    root: str,
    plan: template_sync.OnboardingPlan,
    project: template_sync.Project,
    answers: template_sync.Answers,
    remove: Callable[[str], None],
) -> None:
    for path in plan.delete:
        remove(os.path.join(root, path))
    _prune_empty_dirs(root, plan.delete)
    for path in plan.rewrite:
        with open(os.path.join(root, path), "w", encoding="utf-8", newline="") as handle:
            handle.write(plan.rewritten[path])
    for path in plan.reset:
        text = _reset_text(path, project)
        if text is not None:
            with open(os.path.join(root, path), "w", encoding="utf-8") as handle:
                handle.write(text)
    product = template_sync.onboarded_project(project, answers)
    with open(os.path.join(root, PROJECT_FILE), "w", encoding="utf-8") as handle:
        json.dump(product, handle, indent=2)
        handle.write("\n")


def run(
    root: str,
    env: Mapping[str, str],
    interactive: bool,
    out: TextIO = sys.stdout,
    err: TextIO = sys.stderr,
    remove: Callable[[str], None] = os.remove,
    ask: Callable[[str], str] = input,
    run_cmd: Optional[Callable[[List[str]], int]] = None,
) -> int:
    try:
        if _git(root, "status", "--porcelain").strip():
            raise Refused("the tree has uncommitted changes: commit or discard them first, then run onboarding again")
        project = template_sync.parse_project(_read_json(root, PROJECT_FILE))
        origin = project["template"]
        if origin is not None:
            out.write(
                f"already onboarded from {origin['repository']} {origin['version']}: nothing changed\n"
            )
            return 0
        answers = template_sync.validate_answers(_collect(env, interactive, ask))
        file_map = template_sync.parse_file_map(_read_json(root, MAP_FILE))
        paths = [p for p in _git(root, "ls-files", "-z").split("\0") if p]
        texts = _read_texts(root, file_map, paths)
        plan = template_sync.plan_onboarding(file_map, paths, answers, texts=texts, template=project["identity"])
    except (Refused, ValueError, OSError, EOFError) as exc:
        err.write(f"onboard: {exc}\n")
        return 1

    _print_plan(plan, answers, out)
    if env.get("PREVIEW") == "1":
        out.write("Preview only (PREVIEW=1): no file changed.\n")
        return 0

    try:
        _apply(root, plan, project, answers, remove)
    except Exception as exc:  # noqa: BLE001 - any failure here leaves a half-onboarded tree
        err.write(f"onboard: failed after changes started: {exc}\n")
        err.write(f"The tree was clean before onboarding. To undo every change, run: {UNDO}\n")
        return 1
    repository = f"{answers['owner']}/{answers['name']}"
    out.write(f"Onboarded as {repository}. Now: {', '.join(' '.join(c) for c in FINISH_STEPS)}.\n")
    out.flush()
    runner = run_cmd or _run_in(root)
    for cmd in FINISH_STEPS:
        code = runner(cmd)
        if code != 0:
            command = " ".join(cmd)
            err.write(f"onboard: {command} failed (exit {code}). The onboarded files are in place and nothing "
                      f"is committed. Fix the problem, then run the remaining steps from: {command}\n")
            return 1
    out.write(f"Onboarding done: make verify passed. Nothing is committed.\n\n{HOST_STEPS.format(repository=repository)}")
    return 0


def main() -> int:
    root = _git_root()
    return run(root, os.environ, interactive=sys.stdin.isatty())


def _git_root() -> str:
    result = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else os.getcwd()


if __name__ == "__main__":
    sys.exit(main())
