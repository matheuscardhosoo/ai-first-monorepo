#!/usr/bin/env python3
"""
Remote-ref lock registry (SPEC-AIF-12, slice S1).

A lock is a ref `refs/ai-locks/<encoded-path>` on `origin`. The ref points to a
commit with an empty tree; the commit message is the owner record as JSON.
Creating a ref that already exists is refused by the server, so acquisition is
atomic across branches, worktrees and machines.

Stdlib only. Used by lock-acquire.py, lock-release.py and check-locks.py.
"""

import hashlib
import importlib.util
import json
import os
import posixpath
import re
import socket
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Sequence

REF_PREFIX = "refs/ai-locks/"
LEASE = timedelta(hours=4)
NETWORK_TIMEOUT_S = 10
MAX_NAME_LEN = 200
LONG_NAME_HEAD = 80
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
# Fixed identity: lock commits never carry a person's name or email.
_GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "ai-locks",
    "GIT_AUTHOR_EMAIL": "ai-locks@invalid",
    "GIT_COMMITTER_NAME": "ai-locks",
    "GIT_COMMITTER_EMAIL": "ai-locks@invalid",
}
_SAFE = re.compile(r"[A-Za-z0-9._-]")
_DRIVE = re.compile(r"^[A-Za-z]:")


class LockPathError(ValueError):
    """A lock path is empty, absolute, outside the repository, or has a .git segment."""


class RegistryError(RuntimeError):
    """Base class: the registry could not be read or changed."""


class RegistryUnavailable(RegistryError):
    """The remote cannot be reached (network down, no access, timeout)."""


class RegistryTimeout(RegistryUnavailable):
    """A git command against the remote ran past NETWORK_TIMEOUT_S. Its effect is unknown."""


class PushRejected(RegistryError):
    """The remote received the push and refused it (server rule, lost compare-and-swap)."""


class LocalGitError(RegistryError):
    """A git command on the local repository failed."""


@dataclass
class LockRecord:
    path: str
    key: str
    plan: str
    agent: str = ""
    host: str = ""
    branch: str = ""
    acquired_at: str = ""
    lease_until: str = ""

    def to_message(self) -> str:
        return json.dumps(asdict(self), sort_keys=True)

    @classmethod
    def from_message(cls, message: str) -> "LockRecord":
        try:
            data = json.loads(message)
        except ValueError:
            data = {}
        if not isinstance(data, dict):
            data = {}
        values = {name: str(data.get(name, "")) for name in cls.__dataclass_fields__}
        return cls(**values)

    def describe(self) -> str:
        if not self.plan:
            return "an unreadable lock record"
        return (
            f"'{self.plan}' (agent {self.agent or '?'}, host {self.host or '?'}, "
            f"branch {self.branch or '?'}, lease until {self.lease_until or '?'})"
        )


@dataclass
class RegistryEntry:
    ref: str
    sha: str
    record: LockRecord

    @property
    def malformed(self) -> bool:
        """True when the commit message is not an owner record with a plan and a path."""
        return not (self.record.plan and self.record.path)


@dataclass
class AcquireResult:
    added: List[str] = field(default_factory=list)
    renewed: List[str] = field(default_factory=list)


class LockConflict(Exception):
    """A path is locked by another plan."""

    def __init__(self, path: str, holder: LockRecord):
        super().__init__(f"{path} is locked by {holder.describe()}")
        self.path = path
        self.holder = holder


# --- paths and ref names ----------------------------------------------------


def normalize_lock_path(path: str) -> str:
    """Return the repository path in one spelling. Case is kept (see lock_key)."""
    raw = path.strip().replace("\\", "/")
    if not raw:
        raise LockPathError("lock path is empty")
    if raw.startswith("/") or _DRIVE.match(raw):
        raise LockPathError(f"lock path is absolute: {path!r}")
    normalized = posixpath.normpath(raw)
    if normalized in (".", ""):
        raise LockPathError("lock path names the repository root")
    if normalized == ".." or normalized.startswith("../"):
        raise LockPathError(f"lock path leaves the repository: {path!r}")
    if any(segment.lower() == ".git" for segment in normalized.split("/")):
        raise LockPathError(f"lock path has a .git segment: {path!r}")
    return normalized


def lock_key(path: str) -> str:
    """Comparison key: normalized and lowercased (clones live on case-insensitive macOS too)."""
    return normalize_lock_path(path).lower()


def _encode_char(text: str, index: int) -> str:
    char = text[index]
    if char == "/":
        return "__"
    if char == "_":
        neighbours = text[index - 1 : index] + text[index + 1 : index + 2]
        return "%5F" if ("_" in neighbours or "/" in neighbours) else "_"
    if _SAFE.fullmatch(char):
        return char
    return "".join(f"%{byte:02X}" for byte in char.encode("utf-8"))


def ref_for_key(key: str) -> str:
    """Encode a lock key as one flat, readable ref name under refs/ai-locks/."""
    name = "".join(_encode_char(key, i) for i in range(len(key)))
    while ".." in name:
        name = name.replace("..", ".%2E")
    if name.startswith("."):
        name = "%2E" + name[1:]
    if name.endswith(".lock"):
        name = name[: -len(".lock")] + "%2Elock"
    if name.endswith("."):
        name = name[:-1] + "%2E"
    if len(name) > MAX_NAME_LEN:
        name = name[:LONG_NAME_HEAD] + "--" + hashlib.sha1(key.encode("utf-8")).hexdigest()
    return REF_PREFIX + name


# --- git plumbing -------------------------------------------------------------


def _git(
    repo: str,
    args: Sequence[str],
    *,
    stdin: Optional[str] = None,
    network: bool = False,
    identity: bool = False,
) -> "subprocess.CompletedProcess[str]":
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    if identity:
        env.update(_GIT_IDENTITY)
    try:
        return subprocess.run(
            ["git", *args],
            cwd=repo,
            input=stdin,
            capture_output=True,
            text=True,
            env=env,
            timeout=NETWORK_TIMEOUT_S if network else None,
        )
    except subprocess.TimeoutExpired as exc:
        raise RegistryTimeout(f"git {args[0]} timed out after {NETWORK_TIMEOUT_S} s") from exc


def has_remote(repo: str, remote: str = "origin") -> bool:
    """True when `repo` is a git repository with the named remote."""
    try:
        return _git(repo, ["remote", "get-url", remote]).returncode == 0
    except OSError:
        return False


def _now(now: Optional[str]) -> datetime:
    if now is None:
        return datetime.now(timezone.utc).replace(microsecond=0)
    return datetime.strptime(now, TIME_FORMAT).replace(tzinfo=timezone.utc)


def _short_host() -> str:
    return socket.gethostname().split(".", 1)[0]


def _missing_objects(repo: str, shas: Sequence[str]) -> List[str]:
    checked = _git(repo, ["cat-file", "--batch-check"], stdin="".join(f"{sha}\n" for sha in shas))
    if checked.returncode != 0:
        raise LocalGitError(f"git cat-file --batch-check failed: {checked.stderr.strip()}")
    return [line.split(" ", 1)[0] for line in checked.stdout.splitlines() if line.endswith(" missing")]


def read_registry(repo: str, remote: str = "origin") -> Dict[str, RegistryEntry]:
    """Return {ref: entry} for every lock ref of `remote`.

    Reads with `git ls-remote` and fetches only missing lock commits by object
    id. It writes no local ref, so worktrees of one clone can read in parallel.
    Raises RegistryUnavailable when the remote cannot be reached.
    """
    for attempt in (1, 2):
        listed = _git(repo, ["ls-remote", remote, f"{REF_PREFIX}*"], network=True)
        if listed.returncode != 0:
            raise RegistryUnavailable(f"cannot reach '{remote}': {listed.stderr.strip()}")
        pairs = [line.split("\t", 1) for line in listed.stdout.splitlines() if "\t" in line]
        missing = _missing_objects(repo, [sha for sha, _ in pairs]) if pairs else []
        if missing:
            fetched = _git(
                repo,
                ["fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "--no-auto-gc", remote, *missing],
                network=True,
            )
            if fetched.returncode != 0:
                if attempt == 1:
                    continue  # A lock moved between ls-remote and fetch: list again.
                raise RegistryUnavailable(f"cannot fetch lock records from '{remote}': {fetched.stderr.strip()}")
        entries: Dict[str, RegistryEntry] = {}
        for sha, ref in pairs:
            shown = _git(repo, ["cat-file", "commit", sha])
            if shown.returncode != 0:
                raise LocalGitError(f"cannot read lock commit {sha} of {ref}: {shown.stderr.strip()}")
            message = shown.stdout.split("\n\n", 1)[1] if "\n\n" in shown.stdout else ""
            entries[ref] = RegistryEntry(ref=ref, sha=sha, record=LockRecord.from_message(message))
        return entries
    raise AssertionError("unreachable")


def _record_commit(repo: str, record: LockRecord) -> str:
    tree = _git(repo, ["hash-object", "-t", "tree", "-w", "--stdin"], stdin="")
    if tree.returncode != 0:
        raise LocalGitError(f"cannot write the empty tree: {tree.stderr.strip()}")
    commit = _git(repo, ["commit-tree", tree.stdout.strip(), "-m", record.to_message()], identity=True)
    if commit.returncode != 0:
        raise LocalGitError(f"cannot write the lock commit: {commit.stderr.strip()}")
    return commit.stdout.strip()


def _atomic_push(repo: str, remote: str, updates: Sequence[tuple]) -> "subprocess.CompletedProcess[str]":
    """Push (ref, new_sha_or_empty, expected_old_sha_or_empty) updates in one atomic transaction."""
    args = ["push", "--atomic", "--porcelain"]
    args += [f"--force-with-lease={ref}:{expected}" for ref, _, expected in updates]
    args.append(remote)
    args += [f"{new}:{ref}" for ref, new, _ in updates]
    return _git(repo, args, network=True)


def _push_error(remote: str, pushed: "subprocess.CompletedProcess[str]") -> RegistryError:
    """Classify a failed push: a ref status line starting with '!' means the remote refused it."""
    reasons = sorted({
        line.split("\t")[2].strip()
        for line in pushed.stdout.splitlines()
        if line.startswith("!") and line.count("\t") >= 2
    })
    if reasons:
        return PushRejected(f"'{remote}' rejected the push: {'; '.join(reasons)}. {pushed.stderr.strip()}".strip())
    return RegistryUnavailable(f"cannot reach '{remote}': {pushed.stderr.strip()}")


def _after_timeout(repo: str, remote: str, updates: Sequence[tuple], verb: str) -> bool:
    """After a push timed out, read the remote again. True = applied, False = not applied."""
    try:
        after = read_registry(repo, remote)
    except RegistryError as exc:
        raise RegistryTimeout(
            f"the {verb} push timed out and '{remote}' could not be read again ({exc}). "
            "The locks may or may not have changed: run make check-locks when origin is reachable."
        ) from exc
    shas = {ref: (after[ref].sha if ref in after else "") for ref, _, _ in updates}
    if all(shas[ref] == new for ref, new, _ in updates):
        return True
    if all(shas[ref] == old for ref, _, old in updates):
        return False
    raise RegistryTimeout(f"the {verb} push timed out and only some refs changed; run make check-locks")


# --- public operations -----------------------------------------------------


def acquire(
    repo: str,
    plan: str,
    paths: Sequence[str],
    *,
    agent: str = "",
    branch: str = "",
    now: Optional[str] = None,
    remote: str = "origin",
) -> AcquireResult:
    """Lock every path for `plan`, or none of them.

    New refs are created and this plan's existing refs are renewed in one atomic
    push, in sorted key order. Any path held by another plan raises LockConflict
    and nothing changes. The lease ends 4 hours after `now`.
    """
    by_key: Dict[str, str] = {}
    for path in paths:
        by_key.setdefault(lock_key(path), normalize_lock_path(path))
    if not by_key:
        return AcquireResult()

    start = _now(now)
    acquired_at = start.strftime(TIME_FORMAT)
    lease_until = (start + LEASE).strftime(TIME_FORMAT)
    registry = read_registry(repo, remote)

    result = AcquireResult()
    updates = []
    for key in sorted(by_key):
        ref = ref_for_key(key)
        held = registry.get(ref)
        if held is not None and held.record.plan != plan:
            raise LockConflict(by_key[key], held.record)
        record = LockRecord(
            path=by_key[key], key=key, plan=plan, agent=agent, host=_short_host(),
            branch=branch, acquired_at=acquired_at, lease_until=lease_until,
        )
        updates.append((ref, _record_commit(repo, record), held.sha if held else ""))
        (result.renewed if held else result.added).append(by_key[key])

    try:
        pushed = _atomic_push(repo, remote, updates)
    except RegistryTimeout:
        if _after_timeout(repo, remote, updates, "lock"):
            return result
        raise RegistryUnavailable(f"the lock push to '{remote}' timed out and was not applied") from None
    if pushed.returncode == 0:
        return result

    # Refused or failed: another agent may have won a race. Look again.
    error = _push_error(remote, pushed)
    if isinstance(error, PushRejected):
        after = read_registry(repo, remote)
        for key in sorted(by_key):
            held = after.get(ref_for_key(key))
            if held is not None and held.record.plan != plan:
                raise LockConflict(by_key[key], held.record)
    raise error


def release(repo: str, plan: str, *, remote: str = "origin") -> List[str]:
    """Delete every lock ref of `plan` in one atomic push. Returns the released paths."""
    owned = [entry for entry in read_registry(repo, remote).values() if entry.record.plan == plan]
    if not owned:
        return []
    updates = [(entry.ref, "", entry.sha) for entry in owned]
    released = sorted(entry.record.path for entry in owned)
    try:
        pushed = _atomic_push(repo, remote, updates)
    except RegistryTimeout:
        if _after_timeout(repo, remote, updates, "release"):
            return released
        raise RegistryUnavailable(f"the release push to '{remote}' timed out and was not applied") from None
    if pushed.returncode != 0:
        raise _push_error(remote, pushed)
    return released


# --- command line (lock-acquire.py / lock-release.py) -------------------------


def _load_parse_frontmatter():
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check-locks.py")
    spec = importlib.util.spec_from_file_location("check_locks_cli", script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {script}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.parse_frontmatter


def _plan_file(root: str, plan: str) -> str:
    if plan.endswith(".md") or "/" in plan:
        return os.path.join(root, plan)
    return os.path.join(root, "docs", "plans", f"{plan}.md")


def _read_plan(path: str):
    parse = _load_parse_frontmatter()
    with open(path, "r", encoding="utf-8") as f:
        data = parse(f.read())
    items = data.get("locked_files", [])
    if not isinstance(items, list):
        raise ValueError("'locked_files' must be a list")
    paths = [item.get("path", "") if isinstance(item, dict) else item for item in items]
    agent = data.get("agent_id", "")
    return paths, agent if isinstance(agent, str) else ""


_UNREACHABLE_HINT = "'origin' is unreachable. Fail closed: no lock was changed. Retry when it is reachable."
_REJECTED_HINT = "'origin' received the push and rejected it. Ask a human to check the rules for refs/ai-locks/*."


def cli(action: str, argv: Optional[List[str]] = None) -> int:
    """Entry point: `acquire|release <PLAN-ID>`.

    Exit 0 ok, 1 conflict, 2 usage, plan or local git error, 3 remote unreachable or
    timed out, 4 remote rejected the push.
    """
    args = sys.argv[1:] if argv is None else argv
    name = f"lock-{action}"
    if len(args) != 1 or not args[0].strip():
        print(f"usage: make {name} PLAN=<PLAN-ID>", file=sys.stderr)
        return 2
    plan = os.path.splitext(os.path.basename(args[0].strip()))[0]
    top = _git(os.getcwd(), ["rev-parse", "--show-toplevel"])
    if top.returncode != 0:
        print(f"{name}: not inside a git repository", file=sys.stderr)
        return 2
    root = top.stdout.strip()

    try:
        if action == "release":
            for path in release(root, plan):
                print(f"released: {path}")
            print(f"{name}: {plan} holds no lock now")
            return 0

        plan_path = _plan_file(root, args[0].strip())
        paths, agent = _read_plan(plan_path)
        branch = _git(root, ["symbolic-ref", "--short", "-q", "HEAD"]).stdout.strip()
        result = acquire(root, plan, paths, agent=os.environ.get("AI_AGENT_ID", agent), branch=branch)
    except LockConflict as conflict:
        print(f"{name}: {conflict}", file=sys.stderr)
        print(f"{name}: stop and report the holder; do not edit this path.", file=sys.stderr)
        return 1
    except RegistryTimeout as exc:
        print(f"{name}: {exc}", file=sys.stderr)
        return 3
    except RegistryUnavailable as exc:
        print(f"{name}: {exc}", file=sys.stderr)
        print(f"{name}: {_UNREACHABLE_HINT}", file=sys.stderr)
        return 3
    except PushRejected as exc:
        print(f"{name}: {exc}", file=sys.stderr)
        print(f"{name}: {_REJECTED_HINT}", file=sys.stderr)
        return 4
    except LocalGitError as exc:
        print(f"{name}: {exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        print(f"{name}: {exc}", file=sys.stderr)
        return 2

    for path in result.added:
        print(f"added: {path}")
    print(f"{name}: {plan} holds {len(result.added) + len(result.renewed)} lock(s) "
          f"({len(result.added)} added, {len(result.renewed)} renewed)")
    return 0
