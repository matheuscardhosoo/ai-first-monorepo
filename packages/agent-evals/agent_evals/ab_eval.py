"""Real-agent A/B harness: plan, spend gate, run loop and report (AIF-10).

`make eval-agents` calls `run`. Without --confirm it prints the run plan and the
maximum spend and exits 0 without running anything. With --confirm it calls
`scripts/ab_run.sh <arm> <task> <n>` once per run (the runner is injectable, so
tests never start a real agent), then parses every stream and writes
docs/evals/AB-<date>.md.

Other subcommands (used by ab_run.sh):
  mcp-config <arm> <root>   print the MCP config JSON for one arm
  task-field <id> <field>   print one field of a task
  report --out DIR ...      rebuild a report from runs already on disk
Stdlib only.
"""

import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

PKG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(os.path.dirname(PKG_ROOT))
if PKG_ROOT not in sys.path:
    sys.path.insert(0, PKG_ROOT)

from agent_evals.ab_report import RunRecord, render_report  # noqa: E402
from agent_evals.stream_parse import contamination, grade, parse_file  # noqa: E402

ARMS = ("none", "router", "router+codegraph")
ARM_SERVERS: Dict[str, Tuple[str, ...]] = {
    "none": (),
    "router": ("context-router",),
    "router+codegraph": ("context-router", "codegraph"),
}
DEFAULT_ARMS = "none router router+codegraph"
TASKS_FILE = os.path.join(PKG_ROOT, "agent_tasks.json")
SERVERS_FILE = os.path.join(REPO_ROOT, ".ai", "mcp", "servers.json")
AB_RUN = os.path.join(PKG_ROOT, "scripts", "ab_run.sh")
SKIP_EXIT = 3  # ab_run.sh: the arm cannot run here (e.g. codegraph missing)
SERVER_KEYS = ("command", "args", "env", "url")
ROOT_VAR = "${REPO_ROOT}"

Task = Dict[str, Any]
Run = Tuple[str, Task, int]
Runner = Callable[[str, str, int, Dict[str, str]], int]
Which = Callable[[str], Optional[str]]


def load_tasks(path: str = TASKS_FILE) -> List[Task]:
    with open(path) as f:
        data = json.load(f)
    tasks = data.get("tasks") if isinstance(data, dict) else None
    if not isinstance(tasks, list):
        raise SystemExit(f"error: {path} has no 'tasks' list")
    return [t for t in tasks if isinstance(t, dict)]


def select_tasks(tasks: Sequence[Task], ids: Sequence[str]) -> List[Task]:
    if not ids:
        return list(tasks)
    known = {t["id"]: t for t in tasks}
    unknown = [i for i in ids if i not in known]
    if unknown:
        raise SystemExit(f"error: unknown task(s) {', '.join(unknown)}; known: {', '.join(known)}")
    return [known[i] for i in ids]


def _subst(value: Any, root: str) -> Any:
    if isinstance(value, str):
        return value.replace(ROOT_VAR, root)
    if isinstance(value, list):
        return [_subst(v, root) for v in value]
    if isinstance(value, dict):
        return {k: _subst(v, root) for k, v in value.items()}
    return value


def mcp_config(arm: str, root: str, servers: Mapping[str, Any]) -> Dict[str, Any]:
    """The --mcp-config JSON for one arm; `${REPO_ROOT}` becomes `root`."""
    if arm not in ARM_SERVERS:
        raise ValueError(f"unknown arm {arm!r}; arms: {', '.join(ARMS)}")
    defined = servers.get("mcpServers", {})
    out: Dict[str, Any] = {}
    for name in ARM_SERVERS[arm]:
        if name not in defined:
            raise ValueError(f"server {name!r} is not in .ai/mcp/servers.json")
        entry = defined[name]
        out[name] = {k: _subst(entry[k], root) for k in SERVER_KEYS if k in entry}
    return {"mcpServers": out}


def plan_runs(
    arms: Sequence[str], tasks: Sequence[Task], n: int, which: Which = shutil.which
) -> Tuple[List[Run], Dict[str, str]]:
    bad = [a for a in arms if a not in ARM_SERVERS]
    if bad:
        raise SystemExit(f"error: unknown arm(s) {', '.join(bad)}; arms: {', '.join(ARMS)}")
    runs: List[Run] = []
    skipped: Dict[str, str] = {}
    for arm in arms:
        if "codegraph" in ARM_SERVERS[arm] and not which("codegraph"):
            skipped[arm] = "codegraph not installed (see docs/code-intelligence.md)"
            continue
        for task in tasks:
            for i in range(1, n + 1):
                runs.append((arm, task, i))
    return runs, skipped


def _read_int(path: str) -> Optional[int]:
    try:
        with open(path) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def _read_lines(path: str) -> List[str]:
    try:
        with open(path) as f:
            return [ln.strip() for ln in f if ln.strip()]
    except OSError:
        return []


def collect(out_dir: str, arm: str, task: Task, run_n: int) -> RunRecord:
    base = os.path.join(out_dir, arm, task["id"], str(run_n))
    exit_code = _read_int(base + ".exit")
    if not os.path.exists(base + ".jsonl"):
        return RunRecord(arm, task["id"], run_n, None, 0.0, [], exit_code)
    metrics = parse_file(base + ".jsonl")
    score = grade(task, metrics, _read_int(base + ".verify"), _read_lines(base + ".changes"))
    return RunRecord(arm, task["id"], run_n, metrics, score, contamination(arm, metrics), exit_code)


def default_runner(arm: str, task_id: str, run_n: int, env: Dict[str, str]) -> int:
    proc = subprocess.run(["bash", AB_RUN, arm, task_id, str(run_n)], env={**os.environ, **env})
    return proc.returncode


def git_sha() -> str:
    try:
        out = subprocess.run(
            ["git", "-C", REPO_ROOT, "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, check=True,
        )
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def report_path(report_dir: str, date: str) -> str:
    path = os.path.join(report_dir, f"AB-{date}.md")
    i = 2
    while os.path.exists(path):
        path = os.path.join(report_dir, f"AB-{date}-{i}.md")
        i += 1
    return path


def _command(args: argparse.Namespace) -> str:
    return (
        f'make eval-agents CONFIRM=1 N={args.n} ARMS="{" ".join(args.arms)}" '
        f'TASKS="{" ".join(args.tasks)}" MODEL={args.model} BUDGET={args.budget:g}'
    )


def _write_report(args: argparse.Namespace, records: List[RunRecord], skipped: Dict[str, str]) -> str:
    text = render_report(
        records, date=args.date, sha=git_sha(), model=args.model, n=args.n,
        command=_command(args), skipped=skipped,
    )
    os.makedirs(args.report_dir, exist_ok=True)
    path = report_path(args.report_dir, args.date)
    with open(path, "w") as f:
        f.write(text)
    return path


def cmd_run(args: argparse.Namespace, runner: Runner, which: Which) -> int:
    tasks = select_tasks(load_tasks(args.tasks_file), args.tasks)
    runs, skipped = plan_runs(args.arms, tasks, args.n, which)
    spend = len(runs) * args.budget
    print(
        f"eval-agents: {len(runs)} runs ({len(args.arms) - len(skipped)} arm(s) x {len(tasks)} task(s) "
        f"x N={args.n}), model {args.model}; max spend ${spend:.2f} at BUDGET=${args.budget:.2f} per run."
    )
    for arm, why in skipped.items():
        print(f"  skip {arm}: {why}")
    if not args.confirm:
        print("Nothing ran. This costs real money: re-run with CONFIRM=1 to start.")
        return 0
    if not runs:
        print("Nothing to run.")
        return 0
    env = {"MODEL": args.model, "BUDGET": f"{args.budget:g}", "OUT_DIR": args.out}
    records: List[RunRecord] = []
    for i, (arm, task, run_n) in enumerate(runs, 1):
        code = runner(arm, task["id"], run_n, dict(env))
        print(f"[{i}/{len(runs)}] {arm} {task['id']} run {run_n}: exit {code}")
        if code == SKIP_EXIT:
            skipped.setdefault(arm, f"ab_run.sh exited {SKIP_EXIT} (arm cannot run here; see its output)")
            continue
        records.append(collect(args.out, arm, task, run_n))
    path = _write_report(args, records, skipped)
    print(f"Report: {os.path.relpath(path, REPO_ROOT) if path.startswith(REPO_ROOT) else path}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    tasks = select_tasks(load_tasks(args.tasks_file), args.tasks)
    records = [
        collect(args.out, arm, task, i)
        for arm in args.arms
        for task in tasks
        for i in range(1, args.n + 1)
        if os.path.exists(os.path.join(args.out, arm, task["id"], f"{i}.jsonl"))
    ]
    print(_write_report(args, records, {}))
    return 0


def _words(value: Optional[str], default: str = "") -> List[str]:
    return (value or default).split()


def _parser() -> argparse.ArgumentParser:
    today = datetime.date.today().isoformat()
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    p = argparse.ArgumentParser(description="Real-agent A/B harness (AIF-10).")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("run", "report"):
        s = sub.add_parser(name)
        s.add_argument("--n", type=int, default=2)
        s.add_argument("--arms", default=DEFAULT_ARMS)
        s.add_argument("--tasks", default="")
        s.add_argument("--model", default="sonnet")
        s.add_argument("--budget", type=float, default=1.0)
        s.add_argument("--out", default=os.path.join(PKG_ROOT, "out", stamp))
        s.add_argument("--report-dir", default=os.path.join(REPO_ROOT, "docs", "evals"))
        s.add_argument("--date", default=today)
        s.add_argument("--tasks-file", default=TASKS_FILE)
        if name == "run":
            s.add_argument("--confirm", action="store_true")
    m = sub.add_parser("mcp-config")
    m.add_argument("arm")
    m.add_argument("root")
    m.add_argument("--servers", default=SERVERS_FILE)
    t = sub.add_parser("task-field")
    t.add_argument("task_id")
    t.add_argument("field")
    t.add_argument("--tasks-file", default=TASKS_FILE)
    return p


def main(
    argv: Optional[Sequence[str]] = None,
    runner: Optional[Runner] = None,
    which: Which = shutil.which,
) -> int:
    args = _parser().parse_args(argv)
    if args.cmd == "mcp-config":
        with open(args.servers) as f:
            servers = json.load(f)
        try:
            print(json.dumps(mcp_config(args.arm, args.root, servers), indent=2))
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        return 0
    if args.cmd == "task-field":
        tasks = {t["id"]: t for t in load_tasks(args.tasks_file)}
        if args.task_id not in tasks:
            print(f"error: unknown task {args.task_id}", file=sys.stderr)
            return 2
        value = tasks[args.task_id].get(args.field, "")
        print("\n".join(value) if isinstance(value, list) else value)
        return 0
    args.arms = _words(args.arms, DEFAULT_ARMS)
    args.tasks = _words(args.tasks)
    if args.n < 1 or args.budget <= 0:
        print("error: N must be >= 1 and BUDGET > 0", file=sys.stderr)
        return 2
    if args.cmd == "report":
        return cmd_report(args)
    return cmd_run(args, runner or default_runner, which)


if __name__ == "__main__":
    sys.exit(main())
