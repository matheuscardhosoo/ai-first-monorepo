#!/usr/bin/env python3
"""
Review-loop calibration report (SPEC-003 section 2.6, slice S6).

Usage:
    review-calibration.py [--since YYYY-MM-DD] [--out-dir docs/evals] [--maintainer <login>]

Reads merged PRs through `gh api` (REST only) and writes docs/evals/EVAL-<date>-review-loop.md with:
- the effective false-positive ("not useful") rate per finding category and per evidence level,
- escaped findings: maintainer comments without the agent header, posted after the PR was ready,
- rounds per PR, counted from the `🤖 Agent review · round <n>/<max>` review headers,
- the number of unmarked findings, and the categories whose not-useful rate is above 20%.

Counting rules:
- A finding comment is an inline comment inside an agent review. Its leading token is the finding id.
- Category and evidence come from docs/plans/PLAN-<ID>-01.reviews.json at the PR head, never from PR text.
  A finding id missing from that file counts as category/evidence "unknown".
- Only the maintainer's 👍 (+1) / 👎 (-1) reactions mark a finding. 👎 wins when both are present.
  Findings with no maintainer reaction are unmarked and excluded from every rate.

Exit codes: 0 = report written, 2 = GitHub could not be read. Stdlib only.
The pure core (collect, render) takes an injected reader, so tests need no network.
"""

import argparse
import base64
import datetime as dt
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol, Sequence

FLAG_RATE = 0.20  # SPEC-003 2.6: a category above 20% not-useful is flagged for an ADR
AGENT_HEADER = re.compile(r"^\s*🤖 Agent review · round (\d+)/(\d+)")
REVIEWS_FILE = re.compile(r"^docs/plans/PLAN-.+-01\.reviews\.json$")
UNKNOWN = "unknown"

JSON = Dict[str, Any]


class Reader(Protocol):
    """GitHub reads used by collect(). The real one calls `gh api`; tests pass a fake."""

    def merged_prs(self, since: Optional[str]) -> List[JSON]: ...  # number, created_at, merged_at
    def reviews(self, number: int) -> List[JSON]: ...
    def review_comments(self, number: int) -> List[JSON]: ...
    def issue_comments(self, number: int) -> List[JSON]: ...
    def reactions(self, comment_id: int) -> List[JSON]: ...
    def ready_at(self, number: int) -> Optional[str]: ...  # last ready_for_review event, None if never draft
    def findings(self, number: int) -> Dict[str, Dict[str, str]]: ...  # id -> {category, evidence}


@dataclass
class Rate:
    useful: int = 0
    not_useful: int = 0

    @property
    def marked(self) -> int:
        return self.useful + self.not_useful

    @property
    def rate(self) -> float:
        return self.not_useful / self.marked if self.marked else 0.0


@dataclass
class Escaped:
    pr: int
    created_at: str
    excerpt: str
    loop: bool  # True when the PR had at least one agent review round


@dataclass
class Report:
    prs: int = 0
    by_category: Dict[str, Rate] = field(default_factory=dict)
    by_evidence: Dict[str, Rate] = field(default_factory=dict)
    unmarked: int = 0
    escaped: List[Escaped] = field(default_factory=list)
    rounds: Dict[int, int] = field(default_factory=dict)

    @property
    def flagged(self) -> List[str]:
        return sorted(c for c, r in self.by_category.items() if r.marked and r.rate > FLAG_RATE)


def leading_token(body: str) -> str:
    """First whitespace-separated token of a comment, without markdown wrappers or a trailing colon."""
    parts = body.strip().split(None, 1)
    if not parts:
        return ""
    return parts[0].strip("`*_").rstrip(":").strip("`*_")


def _login(item: JSON) -> str:
    user = item.get("user") or {}
    return str(user.get("login", "")) if isinstance(user, dict) else ""


def _mark(reactions: List[JSON], maintainer: str) -> Optional[bool]:
    """True = useful, False = not useful, None = unmarked. Only the maintainer's reactions count."""
    contents = {r.get("content") for r in reactions if _login(r) == maintainer}
    if "-1" in contents:
        return False
    if "+1" in contents:
        return True
    return None


def _when(item: JSON) -> str:
    return str(item.get("submitted_at") or item.get("created_at") or "")


def collect(reader: Reader, maintainer: str, since: Optional[str]) -> Report:
    report = Report()
    for pr in sorted(reader.merged_prs(since), key=lambda p: int(p["number"])):
        number = int(pr["number"])
        report.prs += 1
        reviews = reader.reviews(number)
        agent_ids = set()
        rounds = 0
        for review in reviews:
            match = AGENT_HEADER.match(str(review.get("body") or ""))
            if match:
                agent_ids.add(review.get("id"))
                rounds = max(rounds, int(match.group(1)))
        report.rounds[number] = rounds

        comments = reader.review_comments(number)
        finding_comments = [c for c in comments if c.get("pull_request_review_id") in agent_ids]
        known = reader.findings(number) if finding_comments else {}
        for comment in finding_comments:
            meta = known.get(leading_token(str(comment.get("body") or "")), {})
            mark = _mark(reader.reactions(int(comment["id"])), maintainer)
            if mark is None:
                report.unmarked += 1
                continue
            for key, table in (("category", report.by_category), ("evidence", report.by_evidence)):
                rate = table.setdefault(meta.get(key, UNKNOWN), Rate())
                if mark:
                    rate.useful += 1
                else:
                    rate.not_useful += 1

        ready = reader.ready_at(number) or str(pr.get("created_at") or "")
        candidates: List[JSON] = []
        candidates += [r for r in reviews if r.get("id") not in agent_ids and str(r.get("body") or "").strip()]
        candidates += [c for c in comments
                       if c.get("pull_request_review_id") not in agent_ids and not c.get("in_reply_to_id")]
        candidates += reader.issue_comments(number)
        for item in candidates:
            body = str(item.get("body") or "")
            if _login(item) != maintainer or AGENT_HEADER.match(body) or _when(item) <= ready:
                continue
            excerpt = " ".join(body.split())[:80].replace("|", "\\|")
            report.escaped.append(Escaped(number, _when(item), excerpt, loop=rounds > 0))
    return report


def _pct(rate: Rate) -> str:
    return f"{round(rate.rate * 100)}%"


def _rate_table(title: str, label: str, table: Dict[str, Rate], flag: bool) -> List[str]:
    lines = [f"## {title}", ""]
    if not table:
        return lines + ["No marked findings.", ""]
    head = f"| {label} | Marked | 👍 useful | 👎 not useful | Not-useful rate |"
    sep = "|---|---|---|---|---|"
    if flag:
        head += " Flagged (> 20%) |"
        sep += "---|"
    lines += [head, sep]
    for key in sorted(table):
        r = table[key]
        row = f"| {key} | {r.marked} | {r.useful} | {r.not_useful} | {_pct(r)} |"
        if flag:
            row += f" {'yes' if r.rate > FLAG_RATE else 'no'} |"
        lines.append(row)
    return lines + [""]


def render(report: Report, date: str, since: Optional[str]) -> str:
    marked = sum(r.marked for r in report.by_category.values())
    not_useful = sum(r.not_useful for r in report.by_category.values())
    overall = f"{round(not_useful / marked * 100)}%" if marked else "n/a"
    reviewed = sum(1 for n in report.rounds.values() if n)
    loop_escaped = sum(1 for e in report.escaped if e.loop)
    window = f"merged since {since}" if since else "all merged PRs"
    lines = [
        f"# EVAL {date} — review loop calibration",
        "",
        f"Generated by `make review-calibration` ({window}). Rules: SPEC-003 section 2.6, ADR 0003 rule 8.",
        "",
        "## Summary",
        "",
        f"- {report.prs} merged PRs read; {reviewed} had at least one agent review round.",
        f"- {marked} marked findings, {not_useful} not useful: effective false-positive rate {overall}.",
        f"- {report.unmarked} unmarked findings (no maintainer 👍/👎; excluded from every rate).",
        f"- {len(report.escaped)} escaped findings ({loop_escaped} on PRs with an agent review loop, "
        f"{len(report.escaped) - loop_escaped} on PRs without one): maintainer comments without the agent header, "
        "posted after the PR was ready. On PRs without a loop they can include agent posts made with the "
        "maintainer login before the header existed.",
        f"- Flagged categories (> 20% not useful): {', '.join(report.flagged) or 'none'}.",
        "",
    ]
    lines += _rate_table("Per category", "Category", report.by_category, flag=True)
    lines += _rate_table("Per evidence level", "Evidence", report.by_evidence, flag=False)
    lines += ["## Escaped findings", ""]
    if report.escaped:
        lines += ["| PR | Loop PR | Posted | Comment |", "|---|---|---|---|"]
        lines += [f"| #{e.pr} | {'yes' if e.loop else 'no'} | {e.created_at} | {e.excerpt} |"
                  for e in sorted(report.escaped, key=lambda e: (e.pr, e.created_at))]
    else:
        lines.append("None.")
    lines += ["", "## Rounds per PR", ""]
    if report.rounds:
        lines += ["| PR | Agent review rounds |", "|---|---|"]
        lines += [f"| #{n} | {r} |" for n, r in sorted(report.rounds.items())]
    else:
        lines.append("No merged PRs.")
    lines += ["", "## Unmarked", "", f"{report.unmarked} unmarked findings.", "", "## Flagged categories", ""]
    if report.flagged:
        lines += [f"- {c}: {_pct(report.by_category[c])} not useful. If this holds for 2 weeks, an ADR changes "
                  "its weights or the reviewer rules." for c in report.flagged]
    else:
        lines.append("None.")
    return "\n".join(lines) + "\n"


def write_report(text: str, out_dir: str, date: str) -> str:
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"EVAL-{date}-review-loop.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


# --- Real reads (gh api, REST only) ----------------------------------------------------------

def _gh(path: str) -> Any:
    out = subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def _gh_list(path: str) -> List[JSON]:
    out = subprocess.run(["gh", "api", "--paginate", "--slurp", path], check=True, capture_output=True,
                         text=True).stdout
    return [item for page in json.loads(out) for item in page]


class GhReader:
    def __init__(self) -> None:
        self._heads: Dict[int, str] = {}

    def merged_prs(self, since: Optional[str]) -> List[JSON]:
        prs = [p for p in _gh_list("repos/{owner}/{repo}/pulls?state=closed&per_page=100") if p.get("merged_at")]
        if since:
            prs = [p for p in prs if str(p["merged_at"])[:10] >= since]
        for p in prs:
            self._heads[int(p["number"])] = str((p.get("head") or {}).get("sha", ""))
        return prs

    def reviews(self, number: int) -> List[JSON]:
        return _gh_list(f"repos/{{owner}}/{{repo}}/pulls/{number}/reviews?per_page=100")

    def review_comments(self, number: int) -> List[JSON]:
        return _gh_list(f"repos/{{owner}}/{{repo}}/pulls/{number}/comments?per_page=100")

    def issue_comments(self, number: int) -> List[JSON]:
        return _gh_list(f"repos/{{owner}}/{{repo}}/issues/{number}/comments?per_page=100")

    def reactions(self, comment_id: int) -> List[JSON]:
        return _gh_list(f"repos/{{owner}}/{{repo}}/pulls/comments/{comment_id}/reactions?per_page=100")

    def ready_at(self, number: int) -> Optional[str]:
        events = _gh_list(f"repos/{{owner}}/{{repo}}/issues/{number}/timeline?per_page=100")
        times = [str(e.get("created_at")) for e in events if e.get("event") == "ready_for_review"]
        return max(times) if times else None

    def findings(self, number: int) -> Dict[str, Dict[str, str]]:
        files = _gh_list(f"repos/{{owner}}/{{repo}}/pulls/{number}/files?per_page=100")
        paths = [f["filename"] for f in files if REVIEWS_FILE.match(str(f.get("filename", "")))]
        sha = self._heads.get(number, "")
        result: Dict[str, Dict[str, str]] = {}
        for path in paths:
            try:
                blob = _gh(f"repos/{{owner}}/{{repo}}/contents/{path}?ref={sha}")
                data = json.loads(base64.b64decode(blob["content"]).decode("utf-8"))
            except (subprocess.CalledProcessError, KeyError, ValueError):
                continue
            for item in data.get("findings", []) if isinstance(data, dict) else []:
                if isinstance(item, dict) and "id" in item:
                    result[str(item["id"])] = {"category": str(item.get("category", UNKNOWN)),
                                               "evidence": str(item.get("evidence", UNKNOWN))}
        return result


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--since", help="only PRs merged on or after this date (YYYY-MM-DD)")
    parser.add_argument("--out-dir", default=os.path.join("docs", "evals"))
    parser.add_argument("--maintainer", help="login whose reactions and comments count (default: repo owner)")
    args = parser.parse_args(argv)
    if args.since:
        try:
            dt.date.fromisoformat(args.since)
        except ValueError:
            print(json.dumps({"error": f"--since: expected YYYY-MM-DD, got {args.since!r}"}), file=sys.stderr)
            return 2
    try:
        maintainer = args.maintainer or str(_gh("repos/{owner}/{repo}")["owner"]["login"])
        report = collect(GhReader(), maintainer=maintainer, since=args.since)
    except (subprocess.CalledProcessError, FileNotFoundError, json.JSONDecodeError, KeyError) as exc:
        print(json.dumps({"error": f"cannot read GitHub: {exc}"}), file=sys.stderr)
        return 2
    date = dt.datetime.now(dt.timezone.utc).date().isoformat()
    path = write_report(render(report, date, args.since), args.out_dir, date)
    print(json.dumps({"report": path, "prs": report.prs, "unmarked": report.unmarked,
                      "escaped": len(report.escaped), "flagged": report.flagged}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
