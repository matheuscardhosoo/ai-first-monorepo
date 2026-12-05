#!/usr/bin/env python3
"""
Remote-ref lock registry (SPEC-AIF-12, slices S1 and S2).

A lock is a ref `refs/ai-locks/<encoded-path>` on `origin`. The ref points to a
commit with an empty tree; the commit message is the owner record as JSON.
Creating a ref that already exists is refused by the server, so acquisition is
atomic across branches, worktrees and machines.

Leases (slice S2): a lock ends at `lease_until`. `heartbeat` renews every lock of
a plan; a lock past `lease_until` + GRACE can be stolen by another plan with a
compare-and-swap on the old ref value. Time comes from the registry server's
clock when it reports one (HTTP `Date` header), else the local clock (F8).
Tests inject time with `clock=`.

Edit-time checks (slice S5): `conflicts_for(paths, own_plan)` is the one collision
function for the PreToolUse hook, the pre-commit warning and `make check-locks-diff`.
It reads the registry through a cache in `.ai/cache/lock-registry.json` that is at
most CACHE_TTL_S old.

Stdlib only. Used by lock-acquire.py, lock-release.py, check-locks.py, locks.py,
unlock.py and the hooks. `python3 lock_registry.py heartbeat [--soft] <PLAN-ID>`
renews; `python3 lock_registry.py staged` warns on staged paths (pre-commit).
"""

import email.utils
import hashlib
import importlib.util
import json
import os
import posixpath
import re
import socket
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, Iterable, List, NamedTuple, Optional, Sequence, Set, Union

Clock = Callable[[], datetime]

REF_PREFIX = "refs/ai-locks/"
DONE_PREFIX = "refs/ai-done/"  # one ref per finished plan whose master copy still says in_progress
LEASE = timedelta(hours=4)
GRACE = timedelta(minutes=10)
EXPIRING = timedelta(minutes=30)
NETWORK_TIMEOUT_S = 10
MAX_NAME_LEN = 200
LONG_NAME_HEAD = 80
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
CACHE_TTL_S = 60
CACHE_FILE = os.path.join(".ai", "cache", "lock-registry.json")
PLAN_ID_FILE = os.path.join(".ai", "cache", "plan-id")
# Fixed identity: lock commits never carry a person's name or email.
_GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "ai-locks",
    "GIT_AUTHOR_EMAIL": "ai-locks@invalid",
    "GIT_COMMITTER_NAME": "ai-locks",
    "GIT_COMMITTER_EMAIL": "ai-locks@invalid",
}
_SAFE = re.compile(r"[A-Za-z0-9._-]")
_DRIVE = re.compile(r"^[A-Za-z]:")


class NoLocksHeld(LookupError):
    """The plan holds no lock in the registry."""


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
    renewed_at: str = ""
    previous_owner: str = ""
    directory: str = ""  # "true" for a directory lock (a locked_files path that ends in "/")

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
    stolen: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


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


DOMAIN_ROOTS = ("apps", "packages")
CONTRACT_FILES = ("index.ts", "api.go", "__init__.py")


def is_directory_path(path: str) -> bool:
    """A locked_files path that ends in '/' (or '\\') locks a directory."""
    return path.strip().endswith(("/", "\\"))


def covers(directory_key: str, key: str) -> bool:
    """True when the directory lock covers `key`, compared by whole path segments."""
    return key == directory_key or key.startswith(directory_key + "/")


def domain_of(key: str) -> str:
    """'apps/<name>' or 'packages/<name>' for a path inside a domain, else ''."""
    parts = key.split("/")
    if len(parts) >= 2 and parts[0] in DOMAIN_ROOTS:
        return f"{parts[0]}/{parts[1]}"
    return ""


def is_contract(key: str) -> bool:
    """True for a domain's public-contract file.

    That is index.ts, api.go or __init__.py at the domain root, or the __init__.py of
    the domain's Python package, named after the domain with '-' as '_':
    `packages/<d>/<d_pkg>/__init__.py` or `packages/<d>/src/<d_pkg>/__init__.py`.
    TypeScript and Go domains may keep the contract in `src/`: `src/index.ts`, `src/api.go`.
    Other nested __init__.py files (`src/__init__.py`, `tests/__init__.py`) are not contracts.
    """
    parts = key.split("/")
    if len(parts) < 3 or parts[0] not in DOMAIN_ROOTS:
        return False
    if len(parts) == 3:
        return parts[2] in CONTRACT_FILES
    if parts[2:] in (["src", "index.ts"], ["src", "api.go"]):
        return True
    package = parts[1].replace("-", "_")
    if parts[-1] != "__init__.py":
        return False
    return parts[2:-1] == [package] or parts[2:-1] == ["src", package]


def overlap(key_a: str, dir_a: bool, key_b: str, dir_b: bool) -> str:
    """Conflict level between two locks of different plans (SPEC-AIF-12 section 3).

    Returns "conflict" for the same path, a directory lock that covers the other
    path, or a domain public-contract file with any other path in that domain;
    "warning" for different paths in one domain; "" otherwise. Keys are lock keys.
    """
    if key_a == key_b or (dir_a and covers(key_a, key_b)) or (dir_b and covers(key_b, key_a)):
        return "conflict"
    domain = domain_of(key_a)
    if not domain or domain != domain_of(key_b):
        return ""
    if is_contract(key_a) or is_contract(key_b):
        return "conflict"
    return "warning"


def domain_warning(domain: str, plan_a: str, plan_b: str) -> str:
    return (
        f"same domain: {plan_a} and {plan_b} both change files in {domain}; "
        "record this warning in your plan's run journal"
    )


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
    extra_env: Optional[Dict[str, str]] = None,
) -> "subprocess.CompletedProcess[str]":
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    if extra_env:
        env.update(extra_env)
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


def utcnow() -> datetime:
    """The local clock in UTC, to the second."""
    return datetime.now(timezone.utc).replace(microsecond=0)


def parse_time(text: str) -> Optional[datetime]:
    """Parse a record time (YYYY-MM-DDTHH:MM:SSZ). None when empty or unreadable."""
    try:
        return datetime.strptime(text, TIME_FORMAT).replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def format_time(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime(TIME_FORMAT)


@dataclass
class RegistryClock:
    """The registry's time. `source` is 'server' (HTTP Date header) or 'local'."""

    now: datetime
    source: str
    skew: timedelta = timedelta(0)

    def skew_warning(self) -> bool:
        """True when the local clock differs from the server's by more than GRACE (F8)."""
        return abs(self.skew) > GRACE


_DATE_HEADER = re.compile(r"Recv header:\s*date:\s*(.+?)\s*$", re.IGNORECASE | re.MULTILINE)


def parse_server_date(trace: str) -> Optional[datetime]:
    """Return the last HTTP `Date` response header found in a GIT_TRACE_CURL trace."""
    found = _DATE_HEADER.findall(trace)
    if not found:
        return None
    try:
        moment = email.utils.parsedate_to_datetime(found[-1])
    except (TypeError, ValueError):
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def registry_now(repo: str, remote: str = "origin", *, local: Clock = utcnow) -> RegistryClock:
    """Read the registry server's time (F8). Never raises: falls back to the local clock.

    Git reports no push time, so this reads the `Date` header of an HTTP(S) remote
    from a GIT_TRACE_CURL trace of one `ls-remote`. SSH and file remotes have no
    such header: the local clock is used, which is exact on one host (option (a)).
    The trace is parsed here and never printed.
    """
    local_now = local()
    try:
        probe = _git(
            repo,
            ["ls-remote", remote, f"{REF_PREFIX}*"],
            network=True,
            extra_env={"GIT_TRACE_CURL": "1", "GIT_TRACE_CURL_NO_DATA": "1"},
        )
    except (RegistryError, OSError):
        return RegistryClock(now=local_now, source="local")
    server = parse_server_date(probe.stderr or "")
    if server is None:
        return RegistryClock(now=local_now, source="local")
    return RegistryClock(now=server, source="server", skew=server - local_now)


def _resolve_now(repo: str, remote: str, now: Optional[str], clock: Optional[Clock]) -> datetime:
    """Time for one operation: explicit `now`, else the injected clock, else the registry's time."""
    if now is not None:
        parsed = parse_time(now)
        if parsed is None:
            raise ValueError(f"bad time {now!r}: expected YYYY-MM-DDTHH:MM:SSZ")
        return parsed
    if clock is not None:
        return clock().astimezone(timezone.utc).replace(microsecond=0)
    return registry_now(repo, remote).now


CLOCK_CACHE_FILE = os.path.join(".ai", "cache", "registry-clock.json")


def lease_now(
    repo: str,
    remote: str = "origin",
    *,
    ttl: float = CACHE_TTL_S,
    clock: Callable[[], float] = time.time,
) -> datetime:
    """The registry's time for a lease check: the one clock source every check shares.

    `lock-acquire` compares leases with `registry_now` (the server's HTTP Date, or
    the local clock for SSH and file remotes). Read-only checks (the edit hook,
    check-locks, check-locks-diff) use this helper so that they agree with it.
    The measured skew is cached next to the registry cache for `ttl` seconds.
    """
    path = os.path.join(repo, CLOCK_CACHE_FILE)
    now_s = clock()
    if ttl > 0:
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
            if data.get("remote") == remote and 0 <= now_s - float(data["read_at"]) < ttl:
                return utcnow() + timedelta(seconds=float(data["skew_s"]))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
    measured = registry_now(repo, remote)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        temporary = f"{path}.{os.getpid()}.tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump({"remote": remote, "read_at": now_s, "skew_s": measured.skew.total_seconds()}, handle)
        os.replace(temporary, path)
    except OSError:
        pass
    return measured.now


def stealable(record: LockRecord, now: datetime) -> bool:
    """True when the lease ended more than GRACE ago. An unreadable lease is never stealable."""
    lease_until = parse_time(record.lease_until)
    return bool(record.plan) and lease_until is not None and now > lease_until + GRACE


def lock_state(record: LockRecord, now: datetime, *, plan_known: bool) -> str:
    """State for `make locks`: orphan | expired | expiring | live."""
    if not plan_known:
        return "orphan"
    lease_until = parse_time(record.lease_until)
    if lease_until is None or now > lease_until:
        return "expired"
    if lease_until - now <= EXPIRING:
        return "expiring"
    return "live"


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


def _read_cache(path: str, remote: str, now_s: float, ttl: float) -> Optional[Dict[str, RegistryEntry]]:
    """The cached registry when it is younger than `ttl` seconds, else None."""
    if ttl <= 0:
        return None
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        if data.get("remote") != remote or not 0 <= now_s - float(data["read_at"]) < ttl:
            return None
        return {
            item["ref"]: RegistryEntry(ref=item["ref"], sha=item["sha"],
                                       record=LockRecord.from_message(json.dumps(item["record"])))
            for item in data["entries"]
        }
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _write_cache(path: str, remote: str, now_s: float, entries: Dict[str, RegistryEntry]) -> None:
    """Best effort: a cache that cannot be written only costs one more ls-remote."""
    data = {
        "remote": remote,
        "read_at": now_s,
        "entries": [{"ref": e.ref, "sha": e.sha, "record": asdict(e.record)} for e in entries.values()],
    }
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        temporary = f"{path}.{os.getpid()}.tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(data, handle, sort_keys=True)
        os.replace(temporary, path)
    except OSError:
        pass


def cached_registry(
    repo: str,
    remote: str = "origin",
    *,
    ttl: float = CACHE_TTL_S,
    clock: Callable[[], float] = time.time,
) -> Dict[str, RegistryEntry]:
    """read_registry, cached in the worktree's `.ai/cache/` for at most `ttl` seconds."""
    path = os.path.join(repo, CACHE_FILE)
    now_s = clock()
    cached = _read_cache(path, remote, now_s, ttl)
    if cached is not None:
        return cached
    entries = read_registry(repo, remote)
    _write_cache(path, remote, now_s, entries)
    return entries


class Conflict(NamedTuple):
    path: str  # the path as given
    record: LockRecord  # the other plan's lock that covers it


def conflicts_for(
    paths: Iterable[str],
    own_plan: Union[str, Iterable[str]],
    *,
    repo: str = ".",
    remote: str = "origin",
    ttl: float = CACHE_TTL_S,
    clock: Callable[[], float] = time.time,
    now: Optional[datetime] = None,
) -> List[Conflict]:
    """Other plans' live locks that cover `paths` (SPEC-AIF-12 F6, F10).

    A lock covers a path when `overlap` calls the pair a conflict: the same key,
    a directory lock above it, or a public-contract file of the same domain.
    Locks of `own_plan` (one id or several) and locks past their lease plus GRACE
    are ignored. Same-domain warnings are not conflicts. The registry comes from
    `cached_registry`; RegistryUnavailable and LocalGitError propagate.
    """
    own = {own_plan} if isinstance(own_plan, str) else set(own_plan)
    own.discard("")
    keys: Dict[str, str] = {}
    for path in paths:
        try:
            keys.setdefault(lock_key(path), path)
        except LockPathError:
            continue
    if not keys:
        return []
    registry = cached_registry(repo, remote, ttl=ttl, clock=clock)
    moment = now or lease_now(repo, remote, ttl=ttl, clock=clock)
    found: List[Conflict] = []
    for key, path in sorted(keys.items()):
        for entry in sorted(registry.values(), key=lambda e: e.ref):
            held = entry.record
            if entry.malformed or held.plan in own or stealable(held, moment):
                continue
            try:
                held_key = held.key or lock_key(held.path)
            except LockPathError:
                continue
            if overlap(key, False, held_key, held.directory == "true") == "conflict":
                found.append(Conflict(path, held))
                break
    return found


def owns(paths: Iterable[str], plan: str, *, repo: str = ".", remote: str = "origin",
         ttl: float = CACHE_TTL_S, clock: Callable[[], float] = time.time) -> List[str]:
    """The paths that `plan` itself locks (same key or a directory lock above), from the cache."""
    registry = cached_registry(repo, remote, ttl=ttl, clock=clock)
    mine = [(e.record.key or lock_key(e.record.path), e.record.directory == "true")
            for e in registry.values() if not e.malformed and e.record.plan == plan]
    held: List[str] = []
    for path in paths:
        try:
            key = lock_key(path)
        except LockPathError:
            continue
        if any(key == other or (is_dir and covers(other, key)) for other, is_dir in mine):
            held.append(path)
    return held


def current_plan(root: str) -> str:
    """The worktree's plan id: its `.ai/cache/plan-id`, else $AI_PLAN_ID, else ''.

    The worktree's own file wins: a session may have exported AI_PLAN_ID for one plan and
    then edit a file in another plan's worktree (PR 55 re-review R4).
    """
    try:
        with open(os.path.join(root, PLAN_ID_FILE), encoding="utf-8") as handle:
            plan = handle.read().strip()
    except OSError:
        plan = ""
    if not plan:
        plan = os.environ.get("AI_PLAN_ID", "").strip()
    return os.path.splitext(os.path.basename(plan))[0] if plan else ""


def _record_commit(repo: str, record: LockRecord) -> str:
    return _record_commit_message(repo, record.to_message())


def _record_commit_message(repo: str, message: str) -> str:
    tree = _git(repo, ["hash-object", "-t", "tree", "-w", "--stdin"], stdin="")
    if tree.returncode != 0:
        raise LocalGitError(f"cannot write the empty tree: {tree.stderr.strip()}")
    commit = _git(repo, ["commit-tree", tree.stdout.strip(), "-m", message], identity=True)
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
    clock: Optional[Clock] = None,
    remote: str = "origin",
) -> AcquireResult:
    """Lock every path for `plan`, or none of them.

    New refs are created, this plan's existing refs are renewed, and refs of
    other plans whose lease ended more than GRACE ago are stolen, all in one
    atomic compare-and-swap push in sorted key order. A stolen record names its
    previous owner. Any live path of another plan raises LockConflict and
    nothing changes. The lease ends 4 hours after the registry's time.
    """
    by_key: Dict[str, str] = {}
    directories: Dict[str, bool] = {}
    for path in paths:
        key = lock_key(path)
        by_key.setdefault(key, normalize_lock_path(path))
        directories[key] = directories.get(key, False) or is_directory_path(path)
    if not by_key:
        return AcquireResult()

    start = _resolve_now(repo, remote, now, clock)
    acquired_at = format_time(start)
    lease_until = format_time(start + LEASE)
    registry = read_registry(repo, remote)

    result = AcquireResult()
    result.warnings = _check_overlaps(registry, plan, by_key, directories, start)
    updates = []
    for key in sorted(by_key):
        ref = ref_for_key(key)
        held = registry.get(ref)
        stolen = held is not None and held.record.plan != plan
        if stolen and held is not None and not stealable(held.record, start):
            raise LockConflict(by_key[key], held.record)
        record = LockRecord(
            path=by_key[key], key=key, plan=plan, agent=agent, host=_short_host(),
            branch=branch, acquired_at=acquired_at, lease_until=lease_until,
            previous_owner=held.record.describe() if stolen and held is not None else "",
            directory="true" if directories[key] else "",
        )
        updates.append((ref, _record_commit(repo, record), held.sha if held else ""))
        if stolen:
            result.stolen.append(by_key[key])
        else:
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


def _check_overlaps(
    registry: Dict[str, RegistryEntry],
    plan: str,
    by_key: Dict[str, str],
    directories: Dict[str, bool],
    now: datetime,
) -> List[str]:
    """Raise LockConflict on a directory or public-contract overlap with another live plan.

    Same-path overlaps are left to the per-ref check (it also steals expired locks).
    Returns one warning per other plan and domain where the plans only share a domain.
    """
    warnings: List[str] = []
    seen = set()
    for entry in sorted(registry.values(), key=lambda e: e.ref):
        held = entry.record
        if entry.malformed or held.plan == plan or stealable(held, now):
            continue
        held_key = held.key or lock_key(held.path)
        for key in sorted(by_key):
            if ref_for_key(key) == entry.ref:
                continue
            level = overlap(key, directories[key], held_key, held.directory == "true")
            if level == "conflict":
                raise LockConflict(by_key[key], held)
            if level == "warning" and (held.plan, domain_of(key)) not in seen:
                seen.add((held.plan, domain_of(key)))
                warnings.append(domain_warning(domain_of(key), held.plan, plan))
    return warnings


def owned_entries(registry: Dict[str, RegistryEntry], plan: str) -> List[RegistryEntry]:
    """The plan's registry entries, sorted by path."""
    return sorted((e for e in registry.values() if e.record.plan == plan), key=lambda e: e.record.path)


def heartbeat(
    repo: str, plan: str, *, now: Optional[str] = None, clock: Optional[Clock] = None, remote: str = "origin"
) -> List[str]:
    """Renew every lock of `plan` to the registry's time + LEASE. Returns the renewed paths.

    One atomic push with a compare-and-swap on each ref's current value: if any
    lock changed since the read (stolen or released), nothing is renewed and
    PushRejected is raised. Raises NoLocksHeld when the plan holds no lock.
    """
    start = _resolve_now(repo, remote, now, clock)
    owned = owned_entries(read_registry(repo, remote), plan)
    if not owned:
        raise NoLocksHeld(f"{plan} holds no lock in the registry")
    updates = []
    for entry in owned:
        record = LockRecord(**asdict(entry.record))
        record.renewed_at = format_time(start)
        record.lease_until = format_time(start + LEASE)
        updates.append((entry.ref, _record_commit(repo, record), entry.sha))
    renewed = [entry.record.path for entry in owned]
    try:
        pushed = _atomic_push(repo, remote, updates)
    except RegistryTimeout:
        if _after_timeout(repo, remote, updates, "heartbeat"):
            return renewed
        raise RegistryUnavailable(f"the heartbeat push to '{remote}' timed out and was not applied") from None
    if pushed.returncode != 0:
        raise _push_error(remote, pushed)
    return renewed


def delete_entries(repo: str, entries: Sequence[RegistryEntry], *, remote: str = "origin", verb: str = "release") -> List[str]:
    """Delete exactly these refs, each with a compare-and-swap on the value read. Returns the paths."""
    if not entries:
        return []
    updates = [(entry.ref, "", entry.sha) for entry in entries]
    released = sorted(entry.record.path for entry in entries)
    try:
        pushed = _atomic_push(repo, remote, updates)
    except RegistryTimeout:
        if _after_timeout(repo, remote, updates, verb):
            return released
        raise RegistryUnavailable(f"the {verb} push to '{remote}' timed out and was not applied") from None
    if pushed.returncode != 0:
        raise _push_error(remote, pushed)
    return released


_PLAN_ID = re.compile(r"^[A-Za-z0-9._-]+$")


def mark_done(repo: str, plan: str, *, remote: str = "origin") -> None:
    """Record on `remote` that `plan` is finished: `refs/ai-done/<plan>`.

    agent-finish writes it when a squash merge left the plan in_progress on master.
    check-locks and lock-adopt then treat that plan as finished. Idempotent.
    """
    if not _PLAN_ID.match(plan):
        raise LockPathError(f"not a plan id: {plan!r}")
    commit = _record_commit_message(repo, f"done {plan}\n")
    pushed = _git(repo, ["push", "--porcelain", "--force", remote, f"{commit}:{DONE_PREFIX}{plan}"], network=True)
    if pushed.returncode != 0:
        raise _push_error(remote, pushed)


def read_done(repo: str, remote: str = "origin") -> Set[str]:
    """Plan ids that `remote` records as finished (refs/ai-done/*). Raises RegistryUnavailable."""
    listed = _git(repo, ["ls-remote", remote, f"{DONE_PREFIX}*"], network=True)
    if listed.returncode != 0:
        raise RegistryUnavailable(f"cannot reach '{remote}': {listed.stderr.strip()}")
    return {ref[len(DONE_PREFIX):] for _, ref in
            (line.split("\t", 1) for line in listed.stdout.splitlines() if "\t" in line)
            if ref.startswith(DONE_PREFIX)}


def release(repo: str, plan: str, *, remote: str = "origin") -> List[str]:
    """Delete every lock ref of `plan` in one atomic push. Returns the released paths."""
    return delete_entries(repo, owned_entries(read_registry(repo, remote), plan), remote=remote)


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
        if conflict.holder.plan:
            print(f"{name}: only a human may clear it: make unlock PLAN={conflict.holder.plan}", file=sys.stderr)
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

    for warning in result.warnings:
        print(f"{name}: warning: {warning}", file=sys.stderr)
    for path in result.added:
        print(f"added: {path}")
    for path in result.stolen:
        print(f"stolen: {path} (lease expired; write the previous owner into your plan's run journal)")
    total = len(result.added) + len(result.renewed) + len(result.stolen)
    print(f"{name}: {plan} holds {total} lock(s) "
          f"({len(result.added)} added, {len(result.renewed)} renewed, {len(result.stolen)} stolen)")
    return 0


def heartbeat_cli(argv: Optional[List[str]] = None) -> int:
    """`heartbeat [--soft] <PLAN-ID>`: renew every lock of the plan.

    Exit codes as `cli`, plus 1 when the plan holds no lock. With --soft (used
    by lint, test and verify when AI_PLAN_ID is set) every failure is a warning
    and the exit code is 0: a heartbeat never fails a gate.
    """
    args = list(sys.argv[1:] if argv is None else argv)
    soft = "--soft" in args
    args = [arg for arg in args if arg != "--soft"]
    name = "agent-heartbeat"
    if len(args) != 1 or not args[0].strip():
        print(f"usage: make {name} PLAN=<PLAN-ID>", file=sys.stderr)
        return 2
    plan = os.path.splitext(os.path.basename(args[0].strip()))[0]
    top = _git(os.getcwd(), ["rev-parse", "--show-toplevel"])
    code, message = 0, ""
    if top.returncode != 0:
        code, message = 2, "not inside a git repository"
    else:
        try:
            for path in heartbeat(top.stdout.strip(), plan):
                print(f"renewed: {path}")
            print(f"{name}: {plan} lease renewed for {int(LEASE.total_seconds() // 3600)} h")
        except NoLocksHeld as exc:
            code, message = 1, f"{exc}; run make lock-acquire PLAN={plan}"
        except RegistryTimeout as exc:
            code, message = 3, str(exc)
        except RegistryUnavailable as exc:
            code, message = 3, f"{exc}. No lease was renewed."
        except PushRejected as exc:
            code, message = 4, f"{exc}. A lock may have been stolen or released: run make locks."
        except LocalGitError as exc:
            code, message = 2, str(exc)
    if code == 0:
        return 0
    if soft:
        print(f"{name}: warning: {message}", file=sys.stderr)
        return 0
    print(f"{name}: {message}", file=sys.stderr)
    return code


def staged_cli() -> int:
    """`staged`: warn on staged paths locked by another plan (pre-commit, F6). Always exit 0.

    Locks recorded for the current branch count as the committer's own.

    A human may commit anyway; CI (`make check-locks-diff`) blocks the PR.
    """
    name = "pre-commit"
    top = _git(os.getcwd(), ["rev-parse", "--show-toplevel"])
    if top.returncode != 0:
        return 0
    root = top.stdout.strip()
    staged = _git(root, ["diff", "--cached", "--name-only", "-z"])
    paths = [p for p in staged.stdout.split("\0") if p] if staged.returncode == 0 else []
    if not paths or not has_remote(root):
        return 0
    branch = _git(root, ["symbolic-ref", "--short", "-q", "HEAD"]).stdout.strip()
    try:
        # Own plans: the worktree's plan id and every plan whose locks name this branch.
        own = {current_plan(root)}
        if branch:
            own.update(e.record.plan for e in cached_registry(root).values() if e.record.branch == branch)
        found = conflicts_for(paths, own, repo=root)
    except RegistryError as exc:
        print(f"{name}: warning: the lock registry was not checked: {exc}", file=sys.stderr)
        return 0
    for conflict in found:
        print(f"{name}: warning: {conflict.path} is locked by {conflict.record.describe()}. "
              f"CI will block this change; wait, or ask a human to run make unlock PLAN={conflict.record.plan}.",
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "staged":
        sys.exit(staged_cli())
    if len(sys.argv) < 2 or sys.argv[1] != "heartbeat":
        print("usage: lock_registry.py heartbeat [--soft] <PLAN-ID> | staged", file=sys.stderr)
        sys.exit(2)
    sys.exit(heartbeat_cli(sys.argv[2:]))
