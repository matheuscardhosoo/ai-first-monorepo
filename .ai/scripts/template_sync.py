"""Pure core of template onboarding and template updates (ADR 0005, ADR 0006).

No I/O: callers read files, run git or gh, and pass plain data in. Python 3.9+, stdlib only.

The file-map slice holds:
- the file map: parse and validate, resolve a path (longest entry wins), report unmapped paths and ties;
- the project identity: parse and validate;
- release readiness: may a release be drafted from the origin/master HEAD commit?

The history-id slice adds:
- the history id set, read from the file names of the history group;
- citations of those ids, of `<PREFIX>-<digits>`, and of the prefix in any other form, per line.

The onboarding slice adds:
- answer validation (name, owner, description, prefix);
- the onboarding plan: files to delete, rewrite and reset;
- the product project.json written by onboarding.

The update slice adds:
- the per-file update plan (`plan_file`, 12 ordered rows; the merge is injected);
- the target release (`choose_target`), the map rule (`update_paths`) and the report.
"""

import re
from dataclasses import dataclass, field
from typing import AbstractSet, Callable, Dict, FrozenSet, Iterable, List, Literal, Mapping, Optional, Sequence, Tuple, TypedDict

Group = Literal["shared", "starter", "example", "history"]
GROUPS: Tuple[str, ...] = ("shared", "starter", "example", "history")

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,99}$")
OWNER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}$")
REPO_NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
PREFIX_RE = re.compile(r"^[A-Z][A-Z0-9]{1,9}$")
VERSION_RE = re.compile(r"^v\d+\.\d+\.\d+$")
DESCRIPTION_MAX = 200


class FileMapError(ValueError):
    """The file map or project identity breaks the ADR 0005 contract. The message lists every problem."""


class FileMap(TypedDict):
    schema: int
    groups: Dict[str, List[str]]
    reset_on_onboard: List[str]


class Identity(TypedDict):
    name: str
    repository: str
    description: str
    issue_prefix: str


class TemplateOrigin(TypedDict):
    repository: str
    version: str


class Project(TypedDict):
    schema: int
    identity: Identity
    version: str
    template: Optional[TemplateOrigin]


# --------------------------------------------------------------------------- file map


def _entry_problem(entry: object) -> Optional[str]:
    if not isinstance(entry, str) or not entry:
        return "must be a non-empty string"
    if entry.startswith("/") or entry.startswith("./"):
        return "must be relative to the repository root, without a leading '/' or './'"
    parts = entry[:-1].split("/") if entry.endswith("/") else entry.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return "must not hold empty, '.' or '..' segments"
    return None


def parse_file_map(data: object) -> FileMap:
    """Validate a decoded files.json and return it typed. Raise FileMapError listing every problem."""
    problems: List[str] = []
    if not isinstance(data, dict):
        raise FileMapError("files.json: the top level must be an object")
    if data.get("schema") != 1:
        problems.append("schema: must be 1")
    groups = data.get("groups")
    clean_groups: Dict[str, List[str]] = {}
    if not isinstance(groups, dict):
        problems.append("groups: must be an object with the keys " + ", ".join(GROUPS))
    else:
        for name in groups:
            if name not in GROUPS:
                problems.append(f"groups.{name}: unknown group; use one of " + ", ".join(GROUPS))
        for name in GROUPS:
            entries = groups.get(name)
            if not isinstance(entries, list):
                problems.append(f"groups.{name}: missing, or not a list")
                continue
            for entry in entries:
                problem = _entry_problem(entry)
                if problem:
                    problems.append(f"groups.{name}: entry {entry!r} {problem}")
            clean_groups[name] = [e for e in entries if isinstance(e, str)]
    reset = data.get("reset_on_onboard")
    if not isinstance(reset, list) or not all(isinstance(r, str) for r in reset):
        problems.append("reset_on_onboard: must be a list of paths")
        reset = []
    starter = set(clean_groups.get("starter", []))
    for path in reset:
        if path not in starter:
            problems.append(f"reset_on_onboard: {path!r} must also be an exact entry of groups.starter")
    if problems:
        raise FileMapError("; ".join(problems))
    return FileMap(schema=1, groups=clean_groups, reset_on_onboard=list(reset))


@dataclass(frozen=True)
class Resolution:
    path: str
    group: Optional[str]  # None when unmapped or tied
    entry: Optional[str]  # the winning (longest) entry
    tied_groups: Tuple[str, ...] = ()


def _matches(entry: str, path: str) -> bool:
    return path.startswith(entry) if entry.endswith("/") else path == entry


def resolve_path(path: str, file_map: FileMap) -> Resolution:
    """Return the group of 1 path. The longest matching entry wins; equal entries in 2 groups tie."""
    best_len = -1
    best_entry: Optional[str] = None
    best_groups: List[str] = []
    for group in GROUPS:
        for entry in file_map["groups"].get(group, []):
            if not _matches(entry, path):
                continue
            if len(entry) > best_len:
                best_len, best_entry, best_groups = len(entry), entry, [group]
            elif len(entry) == best_len and group not in best_groups:
                best_groups.append(group)
    if best_entry is None:
        return Resolution(path=path, group=None, entry=None)
    if len(best_groups) > 1:
        return Resolution(path=path, group=None, entry=best_entry, tied_groups=tuple(best_groups))
    return Resolution(path=path, group=best_groups[0], entry=best_entry)


@dataclass
class MapReport:
    unmapped: List[str] = field(default_factory=list)
    ties: List[Tuple[str, Tuple[str, ...]]] = field(default_factory=list)
    counts: Dict[str, int] = field(default_factory=lambda: {g: 0 for g in GROUPS})

    @property
    def ok(self) -> bool:
        return not self.unmapped and not self.ties


def check_paths(paths: Sequence[str], file_map: FileMap) -> MapReport:
    """Resolve every path. Report the unmapped ones and the ties, and count paths per group."""
    report = MapReport()
    for path in sorted(set(paths)):
        res = resolve_path(path, file_map)
        if res.tied_groups:
            report.ties.append((path, res.tied_groups))
        elif res.group is None:
            report.unmapped.append(path)
        else:
            report.counts[res.group] += 1
    return report


# --------------------------------------------------------------------------- project identity


def _repository_problem(value: object) -> Optional[str]:
    if not isinstance(value, str) or value.count("/") != 1:
        return "must be '<owner>/<name>'"
    owner, name = value.split("/")
    if not OWNER_RE.match(owner) or not REPO_NAME_RE.match(name):
        return "must be '<owner>/<name>' with a valid owner and repository name"
    return None


def parse_project(data: object) -> Project:
    """Validate a decoded project.json and return it typed. Raise FileMapError listing every problem."""
    if not isinstance(data, dict):
        raise FileMapError("project.json: the top level must be an object")
    problems: List[str] = []
    if data.get("schema") != 1:
        problems.append("schema: must be 1")
    identity = data.get("identity")
    if not isinstance(identity, dict):
        problems.append("identity: must be an object")
        identity = {}
    name = identity.get("name")
    if not isinstance(name, str) or not NAME_RE.match(name):
        problems.append("identity.name: must match " + NAME_RE.pattern)
    problem = _repository_problem(identity.get("repository"))
    if problem:
        problems.append("identity.repository: " + problem)
    description = identity.get("description")
    if (
        not isinstance(description, str)
        or not description.strip()
        or len(description) > DESCRIPTION_MAX
        or "`" in description
        or "\n" in description
    ):
        problems.append(f"identity.description: 1 line, 1-{DESCRIPTION_MAX} chars, no backtick")
    prefix = identity.get("issue_prefix")
    if not isinstance(prefix, str) or not PREFIX_RE.match(prefix):
        problems.append("identity.issue_prefix: must match " + PREFIX_RE.pattern)
    version = data.get("version")
    if not isinstance(version, str) or not VERSION_RE.match(version):
        problems.append("version: must be 'v<major>.<minor>.<patch>'")
    template = data.get("template")
    if template is not None:
        if not isinstance(template, dict):
            problems.append("template: must be null or an object")
        else:
            problem = _repository_problem(template.get("repository"))
            if problem:
                problems.append("template.repository: " + problem)
            tversion = template.get("version")
            if not isinstance(tversion, str) or not VERSION_RE.match(tversion):
                problems.append("template.version: must be 'v<major>.<minor>.<patch>'")
    if problems:
        raise FileMapError("; ".join(problems))
    origin: Optional[TemplateOrigin] = None
    if isinstance(template, dict):
        origin = TemplateOrigin(repository=template["repository"], version=template["version"])
    return Project(
        schema=1,
        identity=Identity(
            name=identity["name"],
            repository=identity["repository"],
            description=identity["description"],
            issue_prefix=identity["issue_prefix"],
        ),
        version=data["version"],
        template=origin,
    )


# --------------------------------------------------------------------------- release readiness


@dataclass
class ReleaseDecision:
    ok: bool
    reasons: List[str]


def release_readiness(
    head_sha: str, runs: Sequence[Mapping[str, object]], check_template_passed: bool
) -> ReleaseDecision:
    """May a release be drafted? Only when every workflow run of the HEAD commit is completed with
    conclusion success, at least 1 such run exists, and check-template passed. Runs of other commits
    are ignored, so an old green run never counts."""
    reasons: List[str] = []
    if not head_sha:
        reasons.append("the origin/master HEAD commit is unknown")
    head_runs = [r for r in runs if head_sha and r.get("headSha") == head_sha]
    if head_sha and not head_runs:
        reasons.append(f"no workflow run found for the origin/master HEAD commit {head_sha[:12]}")
    for run in head_runs:
        name = str(run.get("name") or "<unnamed>")
        status = str(run.get("status") or "")
        conclusion = str(run.get("conclusion") or "")
        if status != "completed":
            reasons.append(f"workflow run '{name}' is {status or 'not completed'}")
        elif conclusion != "success":
            reasons.append(f"workflow run '{name}' ended with conclusion {conclusion or 'none'}")
    if not check_template_passed:
        reasons.append("make check-template failed")
    return ReleaseDecision(ok=not reasons, reasons=reasons)


# --------------------------------------------------------------------------- history ids

# The upper-case head of a history file name: EPIC-<NNN>, SPEC-<PREFIX>-NN, PLAN-<PREFIX>-NN-01, INC-<date>.
HISTORY_ID_RE = re.compile(r"^[A-Z]+(?:-(?:[A-Z][A-Z0-9]*|\d+))+")
CitationKind = Literal["history_id", "prefix_form"]


def history_ids(paths: Iterable[str]) -> FrozenSet[str]:
    """The ids of history files: the upper-case head of each file name, when it holds a digit.

    README.md and ADR numbers (0005-...) give no id."""
    ids = set()
    for path in paths:
        match = HISTORY_ID_RE.match(path.rsplit("/", 1)[-1])
        if match and any(ch.isdigit() for ch in match.group(0)):
            ids.add(match.group(0))
    return frozenset(ids)


@dataclass(frozen=True)
class Citation:
    line: int
    text: str
    kind: CitationKind


def find_citations(text: str, ids: AbstractSet[str], prefix: str) -> List[Citation]:
    """Every history id, every `<prefix>-<digits>`, and every other form of the prefix, per line.

    The only allowed form of the prefix is the placeholder `<prefix>-NN` (also inside `PLAN-<prefix>-NN-01`).
    Matches are whole tokens: not preceded or followed by a letter or digit. Case-sensitive."""
    edge, tail = r"(?<![A-Za-z0-9])", r"(?![A-Za-z0-9])"
    alternatives = [re.escape(i) for i in sorted(ids, key=len, reverse=True)] + [re.escape(prefix) + r"-\d+"]
    id_re = re.compile(edge + "(?:" + "|".join(alternatives) + ")" + tail)
    prefix_re = re.compile(edge + re.escape(prefix) + tail)
    placeholder_re = re.compile(r"-NN" + tail)
    form_re = re.compile(re.escape(prefix) + r"[^\s\"'`),;:]*")
    found: List[Citation] = []
    for number, line in enumerate(text.splitlines(), 1):
        spans = []
        for match in id_re.finditer(line):
            spans.append(match.span())
            found.append(Citation(line=number, text=match.group(0), kind="history_id"))
        for match in prefix_re.finditer(line):
            if any(start <= match.start() < end for start, end in spans):
                continue
            if placeholder_re.match(line, match.end()):
                continue
            form = form_re.match(line, match.start())
            assert form is not None
            found.append(Citation(line=number, text=form.group(0), kind="prefix_form"))
    return found


# --------------------------------------------------------------------------- onboarding

ANSWER_FIELDS: Tuple[str, ...] = ("name", "owner", "description", "prefix")


class OnboardingError(ValueError):
    """The onboarding answers are missing or invalid. The message lists every problem."""


class Answers(TypedDict):
    name: str
    owner: str
    description: str
    prefix: str


def _description_ok(value: str) -> bool:
    return len(value) <= DESCRIPTION_MAX and "`" not in value and "\n" not in value and "\r" not in value


def validate_answers(raw: Mapping[str, Optional[str]]) -> Answers:
    """Validate the onboarding answers with the identity regexes. A missing or blank value gives
    "<field> is required". Raise OnboardingError listing every problem."""
    problems: List[str] = []
    values: Dict[str, str] = {}
    for name in ANSWER_FIELDS:
        value = raw.get(name)
        if value is None or not value.strip():
            problems.append(f"{name} is required")
            continue
        values[name] = value.strip()
    checks = (
        ("name", lambda v: bool(NAME_RE.match(v)) and bool(REPO_NAME_RE.match(v)), "must match " + NAME_RE.pattern),
        ("owner", lambda v: bool(OWNER_RE.match(v)), "must match " + OWNER_RE.pattern),
        ("description", _description_ok, f"must be 1 line, 1-{DESCRIPTION_MAX} chars, no backtick"),
        ("prefix", lambda v: bool(PREFIX_RE.match(v)), "must match " + PREFIX_RE.pattern),
    )
    for name, ok, rule in checks:
        if name in values and not ok(values[name]):
            problems.append(f"{name}: {rule}")
    if problems:
        raise OnboardingError("; ".join(problems))
    return Answers(
        name=values["name"], owner=values["owner"], description=values["description"], prefix=values["prefix"]
    )


PROJECT_PATH = ".ai/template-sync/project.json"


@dataclass
class OnboardingPlan:
    delete: List[str] = field(default_factory=list)
    rewrite: List[str] = field(default_factory=list)  # shared and starter files whose identity changes
    reset: List[str] = field(default_factory=list)
    rewritten: Dict[str, str] = field(default_factory=dict)  # path -> new text, for each path in `rewrite`


def plan_onboarding(
    file_map: FileMap,
    paths: Sequence[str],
    answers: Answers,
    texts: Optional[Mapping[str, str]] = None,
    template: Optional[Identity] = None,
) -> OnboardingPlan:
    """Plan onboarding from the map: delete `example` files and `history` files except the
    README.md at the root of a history folder; reset the present `reset_on_onboard` files;
    rewrite the identity in `shared` and `starter` text files (`texts`: path -> text, read by the
    caller; binary files are left out) from `template` to the answers. Name and description change
    in starter files only. project.json is written whole, so it is not rewritten. Unmapped and tied
    paths are kept."""
    plan = OnboardingPlan()
    present = set(paths)
    reset = set(file_map["reset_on_onboard"])
    pairs = [RewritePair(old=template, new=identity_of(answers))] if template is not None else []
    for path in sorted(present):
        res = resolve_path(path, file_map)
        if res.group == "example":
            plan.delete.append(path)
        elif res.group == "history" and path != f"{res.entry}README.md":
            plan.delete.append(path)
        elif res.group in ("shared", "starter") and path not in reset and path != PROJECT_PATH:
            text = (texts or {}).get(path)
            if text is None or not pairs:
                continue
            new_text = rewrite_identity(text, pairs, starter=res.group == "starter")
            if new_text != text:
                plan.rewrite.append(path)
                plan.rewritten[path] = new_text
    plan.reset = sorted(p for p in reset if p in present)
    return plan


def changelog_start(template_repository: str, template_version: str) -> str:
    """The start state of CHANGELOG.md after onboarding: an empty `## [Unreleased]` section and the
    template release the product started from."""
    return (
        "# Changelog\n\n"
        "All notable changes to this repo are listed here. "
        "Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). "
        "Every PR adds one line under `## [Unreleased]`.\n\n"
        f"Started from template {template_repository} {template_version}.\n\n"
        "## [Unreleased]\n"
    )


def onboarded_project(project: Project, answers: Answers) -> Project:
    """The product project.json: the new identity, and `template` set from the template identity
    and `version`. A project.json with `template` set marks the repository as onboarded."""
    return Project(
        schema=1,
        identity=identity_of(answers),
        version=project["version"],
        template=TemplateOrigin(repository=project["identity"]["repository"], version=project["version"]),
    )


# --------------------------------------------------------------------------- identity rewrite

# A URL token: the characters that continue a path after the repository name.
_URL_CHAR = r"[A-Za-z0-9._~%/+-]"
_REPO_TAILS = r"(?=\.git(?![A-Za-z0-9])|/issues|/pulls|/actions|/blob/master|/tree/master|/?(?!" + _URL_CHAR + "))"


@dataclass(frozen=True)
class RewritePair:
    """Rewrite the identity `old` (a template identity) to `new` (the product identity)."""

    old: Identity
    new: Identity


def identity_of(answers: Answers) -> Identity:
    """The product identity that the onboarding answers describe."""
    return Identity(
        name=answers["name"],
        repository=f"{answers['owner']}/{answers['name']}",
        description=answers["description"],
        issue_prefix=answers["prefix"],
    )


def _rewrite_pair(text: str, old: Identity, new: Identity, starter: bool) -> str:
    repo, name = re.escape(old["repository"]), re.escape(old["name"])
    owner = re.escape(old["repository"].split("/")[0])
    new_owner = new["repository"].split("/")[0]
    # Links pinned to a template release stay as they are (spec Q-T1 (a)).
    pinned = re.compile(r"github\.com/" + repo + r"/(?:blob|tree)/v\d+\.\d+\.\d+" + _URL_CHAR + "*")
    needles: List[Tuple[str, str]] = []
    if starter:
        needles += [
            ("pages", owner + r"\.github\.io/" + name + r"(?![A-Za-z0-9_-])"),
            ("baseurl", r'baseurl:(?P<baseurl_gap>[ \t]*)"/' + name + '"'),
        ]
    needles += [
        ("url", r"github\.com/" + repo + _REPO_TAILS),
        ("config", r"^(?P<config_head>[ \t]*repository:[ \t]*[\"']?)" + repo + r"(?=[\"']?[ \t]*$)"),
    ]
    if starter:
        needles.append(("repo", r"(?<![A-Za-z0-9._-])" + repo + r"(?![A-Za-z0-9_-])"))
    needles.append(("prefix", r"(?<![A-Za-z0-9])" + re.escape(old["issue_prefix"]) + r"-(?=NN|\d)"))
    if starter:
        needles.append(("name", r"(?<![A-Za-z0-9_-])" + name + r"(?![A-Za-z0-9_-])"))
        if old["description"]:
            needles.append(("description", re.escape(old["description"])))
    combined = re.compile("|".join(f"(?P<{key}>{pattern})" for key, pattern in needles), re.MULTILINE)

    def replace(match: "re.Match[str]") -> str:
        key = match.lastgroup
        if key == "pages":
            return f"{new_owner}.github.io/{new['name']}"
        if key == "baseurl":
            return f'baseurl:{match.group("baseurl_gap")}"/{new["name"]}"'
        if key == "url":
            return f"github.com/{new['repository']}"
        if key == "config":
            return match.group("config_head") + new["repository"]
        if key == "repo":
            return new["repository"]
        if key == "prefix":
            return new["issue_prefix"] + "-"
        if key == "name":
            return new["name"]
        return new["description"]

    out: List[str] = []
    start = 0
    for keep in pinned.finditer(text):
        out.append(combined.sub(replace, text[start:keep.start()]))
        out.append(keep.group(0))
        start = keep.end()
    out.append(combined.sub(replace, text[start:]))
    return "".join(out)


def rewrite_identity(text: str, pairs: Sequence[RewritePair], starter: bool = False) -> str:
    """Rewrite each template identity of `pairs` to its product identity, in order (spec 2.3).

    Every file: `github.com/<owner>/<name>` followed by `.git`, `/issues`, `/pulls`, `/actions`,
    `/blob/master`, `/tree/master` or the end of the URL; the `repository:` value of a site config;
    `<PREFIX>-` followed by `NN` or a digit, not after a letter or digit.
    Starter files (`starter=True`, onboarding only) also: `<owner>.github.io/<name>`, `baseurl: "/<name>"`,
    the bare `<owner>/<name>`, the name as a whole token, and the description.
    Links pinned to a template release (`/blob/v<semver>/`, `/tree/v<semver>/`) are never rewritten.
    Each pair rewrites in 1 pass, so a new value that holds the old value is not rewritten again."""
    for pair in pairs:
        text = _rewrite_pair(text, pair.old, pair.new, starter)
    return text


# --------------------------------------------------------------------------- shared eval questions

SHARED_QUESTIONS_MIN = 2
_QUESTION_KEYS = ("item_id", "intent", "expected_domain", "acceptable_domains", "category", "description")


class Question(TypedDict):
    item_id: str
    intent: str
    expected_domain: Optional[str]
    acceptable_domains: List[str]
    category: str
    description: str


def parse_questions(data: object) -> List[Question]:
    """Validate a decoded eval question file (a list of question objects). Raise ValueError listing every problem."""
    if not isinstance(data, list):
        raise ValueError("the question file must hold a JSON list of question objects")
    problems: List[str] = []
    questions: List[Question] = []
    for index, item in enumerate(data):
        where = f"question {index}"
        if not isinstance(item, dict) or set(item) != set(_QUESTION_KEYS):
            problems.append(f"{where}: must be an object with exactly the keys " + ", ".join(_QUESTION_KEYS))
            continue
        domain = item["expected_domain"]
        acceptable = item["acceptable_domains"]
        if not all(isinstance(item[k], str) and item[k] for k in ("item_id", "intent", "category", "description")):
            problems.append(f"{where}: item_id, intent, category and description must be non-empty strings")
        elif domain is not None and not isinstance(domain, str):
            problems.append(f"{where}: expected_domain must be a string or null")
        elif not isinstance(acceptable, list) or not all(isinstance(d, str) for d in acceptable):
            problems.append(f"{where}: acceptable_domains must be a list of strings")
        else:
            questions.append(Question(
                item_id=item["item_id"], intent=item["intent"], expected_domain=domain,
                acceptable_domains=list(acceptable), category=item["category"], description=item["description"],
            ))
    if problems:
        raise ValueError("; ".join(problems))
    return questions


def shared_packages(file_map: FileMap, paths: Iterable[str]) -> List[str]:
    """The packages whose rules file `packages/<name>/AGENTS.md` is in the shared group."""
    found = set()
    for path in paths:
        parts = path.split("/")
        if len(parts) == 3 and parts[0] == "packages" and parts[2] == "AGENTS.md":
            if resolve_path(path, file_map).group == "shared":
                found.add(f"packages/{parts[1]}")
    return sorted(found)


def shared_question_gaps(
    questions: Sequence[Mapping[str, object]], packages: Sequence[str], minimum: int = SHARED_QUESTIONS_MIN
) -> List[Tuple[str, int]]:
    """Each shared package with fewer than `minimum` questions whose expected domain it is, with its count."""
    counts = {package: 0 for package in packages}
    for question in questions:
        domain = question.get("expected_domain")
        if isinstance(domain, str) and domain in counts:
            counts[domain] += 1
    return [(package, count) for package, count in sorted(counts.items()) if count < minimum]


# --------------------------------------------------------------------------- template update plan

Action = Literal["skip", "add", "replace", "merge", "delete", "conflict", "kept_deleted"]
SYMLINK_MODE = 0o120000
BINARY_PROBE = 8192
TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


class MergeError(RuntimeError):
    """The merge tool failed (exit above 127). The run stops before any change."""


class TargetError(ValueError):
    """The recorded template release is not among the template tags."""


@dataclass(frozen=True)
class Blob:
    data: bytes
    mode: int  # 0o100644, 0o100755 or 0o120000 (symlink)


@dataclass(frozen=True)
class FilePlan:
    path: str
    action: Action
    content: Optional[bytes]  # bytes to write for add/replace/merge/conflict-with-markers; None otherwise
    mode: Optional[int]  # target mode, applied on add/replace/merge (and a conflict with markers)
    reason: str  # 1 line for the proposal


Merge3 = Callable[[bytes, bytes, bytes], Tuple[bytes, int]]


def is_binary(blob: Blob) -> bool:
    """A symlink, or a blob whose first 8 KiB hold a NUL byte."""
    return blob.mode == SYMLINK_MODE or b"\0" in blob.data[:BINARY_PROBE]


def plan_file(path: str, base: Optional[Blob], new: Optional[Blob], local: Optional[Blob], merge3: Merge3) -> FilePlan:
    """The update action for 1 shared path: the 12 ordered rows of the spec table, first match wins.

    `base` is the template file at the recorded release, `new` at the target release, `local` the
    product file at HEAD; base and new are already identity-rewritten. A blob equals another when its
    bytes and mode are equal. `merge3(local, base, new)` returns (content, git merge-file exit code)."""

    def plan(action: Action, reason: str, content: Optional[bytes] = None, mode: Optional[int] = None) -> FilePlan:
        return FilePlan(path=path, action=action, content=content, mode=mode, reason=reason)

    if base is None and new is None:  # row 1
        raise ValueError(f"{path}: plan_file needs the path in the base or the target release")
    if base == new:  # row 2
        return plan("skip", "the template did not change it")
    if base is None:
        assert new is not None
        if local is None:  # row 3
            return plan("add", "new in the template", new.data, new.mode)
        if local == new:  # row 4
            return plan("skip", "already equal to the template")
        return plan("conflict", "new in the template, but a different local file exists; local kept")  # row 5
    if new is None:
        if local is None:  # row 6
            return plan("skip", "deleted in the template and locally")
        if local == base:  # row 7
            return plan("delete", "deleted in the template")
        return plan("conflict", "deleted in the template, but changed locally; local kept")  # row 8
    if local is None:  # row 9
        return plan("kept_deleted", "deleted locally; it stays deleted")
    if local == base:  # row 10
        return plan("replace", "changed in the template only", new.data, new.mode)
    if is_binary(base) or is_binary(new) or is_binary(local):  # row 12
        return plan("conflict", "binary or symlink changed in the template and locally; local kept")
    content, code = merge3(local.data, base.data, new.data)  # row 11
    if code == 0:
        return plan("merge", "changed in the template and locally; merged", content, new.mode)
    if code <= 127:
        return plan("conflict", "changed on the same lines in the template and locally; markers written",
                    content, new.mode)
    raise MergeError(f"{path}: git merge-file failed with exit {code}")


def _semver(tag: str) -> Optional[Tuple[int, int, int]]:
    match = TAG_RE.match(tag)
    return (int(match.group(1)), int(match.group(2)), int(match.group(3))) if match else None


def choose_target(recorded: str, tags: Iterable[str]) -> Optional[str]:
    """The highest `v<major>.<minor>.<patch>` tag above the recorded release, or None when up to date.
    Other tag names are ignored. Raise TargetError when the recorded release is not a tag."""
    versions = {tag: v for tag in tags for v in [_semver(tag)] if v is not None}
    if recorded not in versions:
        raise TargetError(f"release {recorded} is not published yet: the template has no tag {recorded}")
    newer = [tag for tag, v in versions.items() if v > versions[recorded]]
    return max(newer, key=lambda tag: versions[tag]) if newer else None


def update_paths(
    base_map: FileMap, target_map: FileMap, base_paths: Iterable[str], target_paths: Iterable[str]
) -> Tuple[List[str], List[str]]:
    """Which paths the update plans, and the "Needs manual change" lines from the map.

    The target map decides. A path in the target release is planned when it is shared there. A path
    only in the base release (deleted in the template) is planned when it was shared at base, so a
    deletion reaches the product. A path that was shared at base and is starter at the target, and a
    new starter path, need a manual change. Every other path is never touched."""
    base_set, target_set = set(base_paths), set(target_paths)
    planned: List[str] = []
    manual: List[str] = []
    for path in sorted(base_set | target_set):
        base_group = resolve_path(path, base_map).group if path in base_set else None
        if path in target_set:
            group = resolve_path(path, target_map).group
            if group == "shared":
                planned.append(path)
            elif group == "starter" and base_group == "shared":
                manual.append(f"{path}: shared in the template before, starter now; compare it with the template by hand")
            elif group == "starter" and path not in base_set:
                manual.append(f"{path}: a new starter file in the template; add it by hand if you want it")
        elif base_group == "shared":
            planned.append(path)
    return planned, manual


class UpdateReport(TypedDict):
    from_version: str
    to_version: str
    conflicts: List[FilePlan]
    needs_manual_change: List[str]
    kept_deleted: List[str]
    changed: List[FilePlan]  # add / replace / merge / delete
    release_notes: List[Tuple[str, str]]  # (version, CHANGELOG section) for each version in (from, to]


def update_report(
    from_version: str,
    to_version: str,
    plans: Sequence[FilePlan],
    manual: Sequence[str],
    release_notes: Sequence[Tuple[str, str]] = (),
) -> UpdateReport:
    """Group the file plans for the proposal. Skipped paths are left out."""
    return UpdateReport(
        from_version=from_version,
        to_version=to_version,
        conflicts=[p for p in plans if p.action == "conflict"],
        needs_manual_change=list(manual),
        kept_deleted=[p.path for p in plans if p.action == "kept_deleted"],
        changed=[p for p in plans if p.action in ("add", "replace", "merge", "delete")],
        release_notes=list(release_notes),
    )


# --------------------------------------------------------------------------- template update proposal

PROPOSAL_BRANCH = "template/update"
TRAILER = "Template-Update"
_RELEASE_HEADING_RE = re.compile(r"^## \[v?(\d+\.\d+\.\d+)\]")
_UNRELEASED_RE = re.compile(r"^## \[Unreleased\]\s*$")


def release_notes(changelog: str, from_version: str, to_version: str) -> List[Tuple[str, str]]:
    """The CHANGELOG section of each release in (from, to], oldest first, as (version, text).

    A release heading is `## [<version>]` or `## [v<version>]`, optionally followed by a date."""
    low, high = _semver(from_version), _semver(to_version)
    sections: List[Tuple[str, str]] = []
    version: Optional[str] = None
    lines: List[str] = []

    def close() -> None:
        if version is not None:
            v = _semver(version)
            if v is not None and low is not None and high is not None and low < v <= high:
                sections.append((version, "\n".join(lines).strip()))

    for line in changelog.splitlines():
        if line.startswith("## "):
            close()
            match = _RELEASE_HEADING_RE.match(line)
            version, lines = (f"v{match.group(1)}" if match else None), []
        elif version is not None:
            lines.append(line)
    close()
    return sorted(sections, key=lambda item: _semver(item[0]) or (0, 0, 0))


def manual_changes(notes: Sequence[Tuple[str, str]]) -> List[str]:
    """The list items under `### Needs manual change` in each release section, in release order.
    They are data for the proposal: nothing in them is executed."""
    found: List[str] = []
    for _, text in notes:
        inside = False
        for line in text.splitlines():
            if line.startswith("### "):
                inside = line.strip() == "### Needs manual change"
            elif inside and line.lstrip().startswith("- "):
                found.append(line.lstrip()[2:].strip())
    return found


def add_changelog_line(changelog: str, line: str) -> str:
    """Insert 1 line as the first item under `## [Unreleased]` (after 1 blank line, if there is one)."""
    lines = changelog.splitlines(keepends=True)
    for index, current in enumerate(lines):
        if _UNRELEASED_RE.match(current):
            at = index + 1
            if at < len(lines) and not lines[at].strip():
                at += 1
            return "".join(lines[:at] + [line.rstrip("\n") + "\n"] + lines[at:])
    raise ValueError("CHANGELOG.md has no `## [Unreleased]` section")


def proposal_title(report: UpdateReport) -> str:
    return f"chore(template): update to {report['to_version']}"


def _bullets(items: Sequence[str]) -> List[str]:
    return [f"- {item}" for item in items] or ["- None."]


def render_body(report: UpdateReport) -> str:
    """The proposal pull request body: first line `Template release: <to>`, then the sections of the
    PR template. "What changed" lists conflicts, manual changes and kept-deleted files first. The
    release notes are quoted: they are data from the template, not instructions."""
    to = report["to_version"]
    out: List[str] = [
        f"Template release: {to}",
        "",
        "## What changed",
        f"Shared template files from {report['from_version']} to {to}, by a three-way merge per file. "
        "Resolve each conflict on this branch, then merge by hand.",
        "",
        f"### Conflicts ({len(report['conflicts'])})",
        *_bullets([f"`{p.path}`: {p.reason}" for p in report["conflicts"]]),
        "",
        f"### Needs manual change ({len(report['needs_manual_change'])})",
        *_bullets(report["needs_manual_change"]),
        "",
        f"### Kept deleted ({len(report['kept_deleted'])})",
        *_bullets([f"`{path}`" for path in report["kept_deleted"]]),
        "",
        f"### Changed ({len(report['changed'])})",
        *_bullets([f"{p.action} `{p.path}`: {p.reason}" for p in report["changed"]]),
        "",
        "### Release notes",
    ]
    for version, text in report["release_notes"]:
        out += [f"#### {version}", *[f"> {line}".rstrip() for line in (text or "(no notes)").splitlines()], ""]
    if not report["release_notes"]:
        out += ["- None.", ""]
    out += [
        "## Acceptance criteria",
        "- [ ] No conflict marker is left: `git grep -n '^<<<<<<< local'` → no output.",
        "- [ ] Every line under \"Needs manual change\" is done or rejected.",
        "- [ ] `make verify` → exit 0",
        "",
        "## Behaviors covered",
        "N/A — template release",
        "",
        "## Review loop",
        "N/A — no review loop",
        "",
        "## Follow-ups (out of scope)",
        "N/A — template release",
        "",
        "---",
        "🤖 Generated with [Claude Code](https://claude.com/claude-code)",
    ]
    return "\n".join(out) + "\n"
