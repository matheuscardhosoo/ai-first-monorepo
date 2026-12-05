"""Render the real-agent A/B report (docs/evals/AB-<date>.md). Stdlib only.

Every metric is shown as min–median–max over the runs of one cell: never a
single number, because run-to-run variance is large.
"""

import statistics
from dataclasses import dataclass, field
from typing import Callable, List, Mapping, Optional, Sequence, Tuple

from agent_evals.stream_parse import RunMetrics


@dataclass(frozen=True)
class RunRecord:
    arm: str
    task_id: str
    run_n: int
    metrics: Optional[RunMetrics]
    grade: float
    contamination: List[str] = field(default_factory=list)
    exit_code: Optional[int] = None

    @property
    def clean(self) -> bool:
        return not self.contamination


# (column header, value getter, format)
Getter = Callable[[RunRecord], Optional[float]]


def _m(fn: Callable[[RunMetrics], Optional[float]]) -> Getter:
    return lambda r: fn(r.metrics) if r.metrics is not None else None


COLUMNS: Sequence[Tuple[str, Getter, str]] = (
    ("Turns", _m(lambda m: m.turns), "{:.0f}"),
    ("Tool calls", _m(lambda m: m.tool_calls), "{:.0f}"),
    ("Reads", _m(lambda m: m.tools.get("Read", 0)), "{:.0f}"),
    ("Greps", _m(lambda m: m.tools.get("Grep", 0) + m.tools.get("Glob", 0)), "{:.0f}"),
    ("MCP calls", _m(lambda m: m.tools.get("MCP", 0)), "{:.0f}"),
    ("Duration s", _m(lambda m: m.duration_ms / 1000.0 if m.duration_ms is not None else None), "{:.1f}"),
    ("Tokens", _m(lambda m: m.total_tokens), "{:.0f}"),
    ("Cost $", _m(lambda m: m.cost_usd), "{:.3f}"),
    ("Grade", lambda r: r.grade, "{:.2f}"),
)


def spread(values: Sequence[Optional[float]], fmt: str = "{:.0f}") -> str:
    nums = sorted(float(v) for v in values if v is not None)
    if not nums:
        return "–"
    lo, mid, hi = nums[0], statistics.median(nums), nums[-1]
    return "–".join(fmt.format(v) for v in (lo, mid, hi))


def _cells(records: Sequence[RunRecord]) -> List[str]:
    return [spread([get(r) for r in records], fmt) for _, get, fmt in COLUMNS]


def _ordered(keys: Sequence[str]) -> List[str]:
    return list(dict.fromkeys(keys))


def render_report(
    records: Sequence[RunRecord],
    *,
    date: str,
    sha: str,
    model: str,
    n: int,
    command: str,
    skipped: Mapping[str, str],
    raw_dir: str = "",
) -> str:
    arms = _ordered([r.arm for r in records])
    tasks = _ordered([r.task_id for r in records])
    metric_headers = [h for h, _, _ in COLUMNS]
    out: List[str] = [
        f"# Real-agent A/B — {date}",
        "",
        f"- Date: {date}",
        f"- Git SHA: `{sha}`",
        f"- Model: `{model}` (pinned mid tier for every arm)",
        f"- N per arm: {n}",
        f"- Command: `{command}`",
    ]
    if raw_dir:
        out.append(f"- Raw runs: `{raw_dir}/<arm>/<task>/<n>.{{jsonl,stderr,exit}}` (git-ignored)")
    out += [
        "",
        "Cells are min–median–max over runs. Never conclude from one run.",
        "Tokens = input + output + cache read + cache creation, summed over unique assistant messages.",
        "Grade = `must_mention` hit rate (questions) or `verify_cmd` passed (edits); 0 if a forbidden path changed.",
        "",
    ]
    if skipped:
        out += ["## Skipped arms", ""]
        out += [f"- {arm}: skipped — {why}" for arm, why in skipped.items()]
        out.append("")

    out += [
        "## Per task",
        "",
        "| Task | Arm | Runs | Contaminated | Incomplete | " + " | ".join(metric_headers) + " |",
        "|---|---|---|---|---|" + "---|" * len(metric_headers),
    ]
    for task in tasks:
        for arm in arms:
            cell = [r for r in records if r.task_id == task and r.arm == arm]
            if not cell:
                continue
            dirty = sum(1 for r in cell if not r.clean)
            incomplete = sum(1 for r in cell if r.metrics is None or not r.metrics.complete)
            out.append(
                f"| {task} | {arm} | {len(cell)} | {dirty} | {incomplete} | "
                + " | ".join(_cells(cell))
                + " |"
            )
    out.append("")

    out += [
        "## Summary",
        "",
        "Clean runs only, across all tasks.",
        "",
        "| Arm | Clean runs | Contaminated | " + " | ".join(metric_headers) + " |",
        "|---|---|---|" + "---|" * len(metric_headers),
    ]
    for arm in arms:
        runs = [r for r in records if r.arm == arm]
        clean = [r for r in runs if r.clean]
        out.append(
            f"| {arm} | {len(clean)} | {len(runs) - len(clean)} | " + " | ".join(_cells(clean)) + " |"
        )
    out.append("")

    out += ["## Contaminated runs", ""]
    dirty_runs = [r for r in records if not r.clean]
    if not dirty_runs:
        out.append("None.")
    for r in dirty_runs:
        out.append(f"- {r.arm} / {r.task_id} / run {r.run_n}: " + "; ".join(r.contamination))
    out.append("")

    failed = [r for r in records if r.metrics is None or not r.metrics.complete]
    if failed:
        out += ["## Incomplete runs", ""]
        for r in failed:
            out.append(
                f"- {r.arm} / {r.task_id} / run {r.run_n}: exit {r.exit_code}, no final `result` event"
                " (see its `.stderr`)"
            )
        out.append("")
    return "\n".join(out)

