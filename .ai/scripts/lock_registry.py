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
CACHE_PREFIX = "refs/ai-locks-cache/"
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
    """A lock path is empty, absolute, outside the repository, or inside .git/."""


class RegistryUnavailable(RuntimeError):
    """The remote cannot be read or written (network down, timeout, no access)."""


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
        return (
            f"'{self.plan}' (agent {self.agent or '?'}, host {self.host or '?'}, "
            f"branch {self.branch or '?'}, lease until {self.lease_until or '?'})"
        )


@dataclass
class RegistryEntry:
    ref: str
    sha: str
    record: LockRecord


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
    if normalized.split("/", 1)[0].lower() == ".git":
        raise LockPathError(f"lock path is inside .git/: {path!r}")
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
        raise RegistryUnavailable(f"git {' '.join(args[:2])} timed out after {NETWORK_TIMEOUT_S} s") from exc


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


def read_registry(repo: str, remote: str = "origin") -> Dict[str, RegistryEntry]:
    """Fetch every lock ref of `remote`; return {ref: entry}. Raises RegistryUnavailable."""
    fetch = _git(
        repo,
        ["fetch", "--quiet", "--no-tags", "--prune", "--no-write-fetch-head", remote,
         f"+{REF_PREFIX}*:{CACHE_PREFIX}*"],
        network=True,
    )
    if fetch.returncode != 0:
        raise RegistryUnavailable(f"cannot read lock refs from '{remote}': {fetch.stderr.strip()}")
    listed = _git(repo, ["for-each-ref", "--format=%(objectname) %(refname)", CACHE_PREFIX])
    if listed.returncode != 0:
        raise RegistryUnavailable(f"cannot list cached lock refs: {listed.stderr.strip()}")
    pairs = [line.split(" ", 1) for line in listed.stdout.splitlines() if line.strip()]
    entries: Dict[str, RegistryEntry] = {}
    for sha, cache_ref in pairs:
        shown = _git(repo, ["cat-file", "commit", sha])
        message = shown.stdout.split("\n\n", 1)[1] if "\n\n" in shown.stdout else ""
        ref = REF_PREFIX + cache_ref[len(CACHE_PREFIX):]
        entries[ref] = RegistryEntry(ref=ref, sha=sha, record=LockRecord.from_message(message))
    return entries


def _record_commit(repo: str, record: LockRecord) -> str:
    tree = _git(repo, ["hash-object", "-t", "tree", "-w", "--stdin"], stdin="")
    if tree.returncode != 0:
        raise RegistryUnavailable(f"cannot write the empty tree: {tree.stderr.strip()}")
    commit = _git(repo, ["commit-tree", tree.stdout.strip(), "-m", record.to_message()], identity=True)
    if commit.returncode != 0:
        raise RegistryUnavailable(f"cannot write the lock commit: {commit.stderr.strip()}")
    return commit.stdout.strip()


def _atomic_push(repo: str, remote: str, updates: Sequence[tuple]) -> "subprocess.CompletedProcess[str]":
    """Push (ref, new_sha_or_empty, expected_old_sha_or_empty) updates in one atomic transaction."""
    args = ["push", "--atomic", "--porcelain", "--quiet"]
    args += [f"--force-with-lease={ref}:{expected}" for ref, _, expected in updates]
    args.append(remote)
    args += [f"{new}:{ref}" for ref, new, _ in updates]
    return _git(repo, args, network=True)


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

    pushed = _atomic_push(repo, remote, updates)
    if pushed.returncode == 0:
        return result

    # Rejected: another agent won a race, or the remote failed. Look again.
    after = read_registry(repo, remote)
    for key in sorted(by_key):
        held = after.get(ref_for_key(key))
        if held is not None and held.record.plan != plan:
            raise LockConflict(by_key[key], held.record)
    raise RegistryUnavailable(f"push to '{remote}' failed: {(pushed.stderr or pushed.stdout).strip()}")


def release(repo: str, plan: str, *, remote: str = "origin") -> List[str]:
    """Delete every lock ref of `plan` in one atomic push. Returns the released paths."""
    owned = [entry for entry in read_registry(repo, remote).values() if entry.record.plan == plan]
    if not owned:
        return []
    pushed = _atomic_push(repo, remote, [(entry.ref, "", entry.sha) for entry in owned])
    if pushed.returncode != 0:
        raise RegistryUnavailable(f"push to '{remote}' failed: {(pushed.stderr or pushed.stdout).strip()}")
    return sorted(entry.record.path for entry in owned)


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


_OFFLINE_HINT = (
    "Fail closed: no lock was changed. Retry when 'origin' is reachable. "
    "AI_LOCKS_OFFLINE=1 lets a human skip the registry in check-locks; it does not grant locks."
)


def cli(action: str, argv: Optional[List[str]] = None) -> int:
    """Entry point: `acquire|release <PLAN-ID>`. Exit 0 ok, 1 conflict, 2 usage or plan error, 3 remote down."""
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
    except RegistryUnavailable as exc:
        print(f"{name}: {exc}", file=sys.stderr)
        print(f"{name}: {_OFFLINE_HINT}", file=sys.stderr)
        return 3
    except (OSError, ValueError) as exc:
        print(f"{name}: {exc}", file=sys.stderr)
        return 2

    for path in result.added:
        print(f"added: {path}")
    print(f"{name}: {plan} holds {len(result.added) + len(result.renewed)} lock(s) "
          f"({len(result.added)} added, {len(result.renewed)} renewed)")
    return 0
