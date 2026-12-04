"""Offline tests for the real-agent A/B harness (AIF-10).

No test runs a real agent: the runner is injected, and ab_run.sh is driven
with a stub `claude` on PATH.
"""

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

current_dir = os.path.dirname(os.path.abspath(__file__))
pkg_root = os.path.dirname(current_dir)
repo_root = os.path.dirname(os.path.dirname(pkg_root))
if pkg_root not in sys.path:
    sys.path.insert(0, pkg_root)

from agent_evals import ab_eval  # noqa: E402
from agent_evals.ab_report import RunRecord, render_report, spread  # noqa: E402
from agent_evals.stream_parse import (  # noqa: E402
    contamination,
    grade,
    parse_file,
    parse_stream,
    tool_group,
)

FIXTURE = os.path.join(current_dir, "fixtures", "stream-sample.jsonl")
TASKS_FILE = os.path.join(pkg_root, "agent_tasks.json")


def _assistant(msg_id, content, usage=None):
    return json.dumps(
        {
            "type": "assistant",
            "message": {"id": msg_id, "content": content, "usage": usage or {}},
        }
    )


def _bash(tool_id, command):
    return {"type": "tool_use", "id": tool_id, "name": "Bash", "input": {"command": command}}


def _result(text="done", cost=0.01, duration=1000):
    return json.dumps(
        {"type": "result", "duration_ms": duration, "total_cost_usd": cost, "result": text}
    )


class StreamParseTest(unittest.TestCase):
    def setUp(self):
        self.m = parse_file(FIXTURE)

    def test_tokens_sum_unique_message_ids(self):
        # msg_1 appears twice with the same usage: counted once.
        self.assertEqual(self.m.input_tokens, 115)
        self.assertEqual(self.m.output_tokens, 90)
        self.assertEqual(self.m.cache_read_tokens, 3300)
        self.assertEqual(self.m.cache_creation_tokens, 50)
        self.assertEqual(self.m.total_tokens, 3555)

    def test_tokens_not_taken_from_final_result_usage(self):
        # result.usage holds only the last turn (45 tokens + cache); the sum must differ.
        self.assertNotEqual(self.m.output_tokens, 40)

    def test_turns_count_unique_assistant_messages(self):
        self.assertEqual(self.m.turns, 3)

    def test_tool_groups(self):
        self.assertEqual(self.m.tool_calls, 2)
        self.assertEqual(self.m.tools.get("Read"), 1)
        self.assertEqual(self.m.tools.get("MCP"), 1)
        self.assertEqual(self.m.tools.get("Grep", 0), 0)
        self.assertEqual(self.m.tool_names, ["Read", "mcp__context-router__search_context"])

    def test_tool_group_names(self):
        self.assertEqual(tool_group("Edit"), "Edit")
        self.assertEqual(tool_group("Write"), "Edit")
        self.assertEqual(tool_group("MultiEdit"), "Edit")
        self.assertEqual(tool_group("Glob"), "Glob")
        self.assertEqual(tool_group("mcp__codegraph__explore"), "MCP")
        self.assertEqual(tool_group("WebFetch"), "Other")

    def test_result_fields(self):
        self.assertTrue(self.m.complete)
        self.assertEqual(self.m.duration_ms, 12345)
        self.assertAlmostEqual(self.m.cost_usd or 0.0, 0.0421)
        self.assertEqual(self.m.final_text, "search() calls Sync_Index() first.")

    def test_duplicate_tool_use_block_counted_once(self):
        block = _bash("tu_1", "ls")
        m = parse_stream([_assistant("m1", [block]), _assistant("m1", [block]), _result()])
        self.assertEqual(m.tool_calls, 1)

    def test_missing_result_is_incomplete(self):
        m = parse_stream([_assistant("m1", [{"type": "text", "text": "partial"}]), "not json", ""])
        self.assertFalse(m.complete)
        self.assertIsNone(m.duration_ms)
        self.assertIsNone(m.cost_usd)
        self.assertEqual(m.final_text, "partial")
        self.assertEqual(m.bad_lines, 1)


class GradeTest(unittest.TestCase):
    def setUp(self):
        self.m = parse_file(FIXTURE)

    def test_question_hit_rate_is_case_insensitive(self):
        task = {"kind": "question", "must_mention": ["sync_index", "search", "build_index"]}
        self.assertAlmostEqual(grade(task, self.m), 2 / 3)

    def test_question_with_forbidden_edit_scores_zero(self):
        task = {"kind": "question", "must_mention": ["sync_index"], "forbidden_edits": ["**"]}
        self.assertEqual(grade(task, self.m, changed_paths=["README.md"]), 0.0)
        self.assertEqual(grade(task, self.m, changed_paths=[]), 1.0)

    def test_edit_grade(self):
        task = {"kind": "edit", "forbidden_edits": ["packages/**", "*.md"]}
        self.assertEqual(grade(task, self.m, verify_exit=0, changed_paths=[".ai/scripts/x.py"]), 1.0)
        self.assertEqual(grade(task, self.m, verify_exit=1, changed_paths=[".ai/scripts/x.py"]), 0.0)
        self.assertEqual(grade(task, self.m, verify_exit=None, changed_paths=[]), 0.0)
        self.assertEqual(
            grade(task, self.m, verify_exit=0, changed_paths=["packages/a/b.py"]), 0.0
        )


class ContaminationTest(unittest.TestCase):
    def _run(self, *blocks):
        return parse_stream([_assistant("m1", list(blocks)), _result()])

    def test_none_arm_bash_reaching_router_is_flagged(self):
        m = self._run(_bash("t1", "make search-context INTENT='locks'"))
        reasons = contamination("none", m)
        self.assertEqual(len(reasons), 1)
        self.assertIn("search-context", reasons[0])

    def test_none_arm_bash_reaching_codegraph_or_router_cli_is_flagged(self):
        m = self._run(
            _bash("t1", "python3 packages/context-router/context_router/cli.py search x"),
            _bash("t2", "codegraph explore engine"),
        )
        self.assertEqual(len(contamination("none", m)), 2)

    def test_none_arm_mcp_call_is_flagged(self):
        m = self._run({"type": "tool_use", "id": "t1", "name": "mcp__context-router__search_context", "input": {}})
        self.assertEqual(len(contamination("none", m)), 1)

    def test_reading_router_or_codegraph_sources_is_not_contamination(self):
        m = self._run(
            _bash("t1", "cat packages/context-router/context_router/engine.py"),
            _bash("t2", "grep -rn sync_index packages/context-router/ docs/code-intelligence.md .codegraph/x"),
        )
        self.assertEqual(contamination("none", m), [])

    def test_codegraph_after_npx_or_pipe_is_flagged(self):
        m = self._run(_bash("t1", "git diff --name-only | codegraph affected --stdin"), _bash("t2", "npx codegraph explore x"))
        self.assertEqual(len(contamination("none", m)), 2)

    def test_clean_runs_are_not_flagged(self):
        m = self._run(_bash("t1", "grep -rn locked_files docs/"))
        self.assertEqual(contamination("none", m), [])
        router = self._run(_bash("t1", "make search-context INTENT='locks'"))
        self.assertEqual(contamination("router", router), [])

    def test_router_arm_reaching_codegraph_is_flagged(self):
        m = self._run(_bash("t1", "codegraph affected --stdin"))
        self.assertEqual(len(contamination("router", m)), 1)
        self.assertEqual(contamination("router+codegraph", m), [])


def _record(arm, task, n, *, tokens, grade_value=1.0, contaminated=None):
    m = parse_stream(
        [
            _assistant(
                "m1",
                [{"type": "tool_use", "id": "r1", "name": "Read", "input": {}}],
                {"input_tokens": tokens, "output_tokens": 0},
            ),
            _result(cost=tokens / 1000.0, duration=tokens),
        ]
    )
    return RunRecord(
        arm=arm,
        task_id=task,
        run_n=n,
        metrics=m,
        grade=grade_value,
        contamination=contaminated or [],
        exit_code=0,
    )


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.records = [
            _record("none", "q-rules-1", 1, tokens=100),
            _record("none", "q-rules-1", 2, tokens=300),
            _record("none", "q-rules-1", 3, tokens=1000, contaminated=["Bash: make search-context"]),
            _record("router", "q-rules-1", 1, tokens=50),
            _record("router", "q-rules-1", 2, tokens=70, grade_value=0.5),
        ]
        self.text = render_report(
            self.records,
            date="2026-12-04",
            sha="abc1234",
            model="sonnet",
            n=2,
            command='make eval-agents CONFIRM=1 N=2 ARMS="none router"',
            skipped={"router+codegraph": "codegraph not installed"},
        )

    def test_spread_is_min_median_max(self):
        self.assertEqual(spread([3, 1, 2]), "1–2–3")
        self.assertEqual(spread([]), "–")
        self.assertEqual(spread([0.125, 0.5], fmt="{:.2f}"), "0.12–0.31–0.50")

    def test_header_has_date_sha_model_n_and_command(self):
        for needle in ("2026-12-04", "abc1234", "sonnet", "N per arm: 2", 'ARMS="none router"'):
            self.assertIn(needle, self.text)

    def test_per_task_table_has_ranges_and_contamination_column(self):
        per_task = self.text.split("## Summary")[0]
        self.assertIn("Contaminated", per_task)
        self.assertIn("| q-rules-1 | none | 3 | 1 |", per_task)
        self.assertIn("100–300–1000", per_task)  # tokens over all 3 none runs

    def test_contaminated_runs_listed_and_excluded_from_summary(self):
        summary = self.text.split("## Summary")[1].split("## ")[0]
        none_row = [ln for ln in summary.splitlines() if ln.startswith("| none |")][0]
        self.assertTrue(none_row.startswith("| none | 2 | 1 |"))
        self.assertIn("100–200–300", none_row)  # clean runs only
        self.assertNotIn("1000", summary)
        contaminated = self.text.split("## Contaminated runs")[1]
        self.assertIn("none / q-rules-1 / run 3", contaminated)
        self.assertIn("Bash: make search-context", contaminated)

    def test_skipped_arm_is_reported(self):
        self.assertIn("router+codegraph", self.text)
        self.assertIn("codegraph not installed", self.text)

    def test_incomplete_run_is_listed(self):
        partial = RunRecord(
            arm="router", task_id="q-rules-1", run_n=3,
            metrics=parse_stream([_assistant("m1", [{"type": "text", "text": "x"}])]),
            grade=0.0, exit_code=124,
        )
        text = render_report(
            self.records + [partial], date="d", sha="s", model="m", n=3, command="c",
            skipped={}, raw_dir="packages/agent-evals/out/run-1",
        )
        self.assertIn("| q-rules-1 | router | 3 | 0 | 1 |", text)
        self.assertIn("router / q-rules-1 / run 3: exit 124", text.split("## Incomplete runs")[1])
        self.assertIn("packages/agent-evals/out/run-1/<arm>/<task>/<n>.{jsonl,stderr,exit}", text)

    def test_grade_range_shown(self):
        self.assertIn("0.50–0.75–1.00", self.text)


class SummaryExclusionTest(unittest.TestCase):
    def test_contaminated_run_changes_nothing_in_summary(self):
        clean = [_record("none", "t", 1, tokens=100), _record("none", "t", 2, tokens=300)]
        dirty = clean + [_record("none", "t", 3, tokens=9000, contaminated=["x"])]
        kw = dict(date="d", sha="s", model="m", n=2, command="c", skipped={})
        s_clean = render_report(clean, **kw).split("## Summary")[1].split("## ")[0]
        s_dirty = render_report(dirty, **kw).split("## Summary")[1].split("## ")[0]
        self.assertNotIn("9000", s_dirty)
        self.assertEqual(s_clean.replace("| 2 | 0 |", "| 2 | 1 |"), s_dirty)


class AbEvalTest(unittest.TestCase):
    def setUp(self):
        self.tasks = ab_eval.load_tasks(TASKS_FILE)

    def test_tasks_file_shape(self):
        self.assertEqual(len(self.tasks), 6)
        kinds = [t["kind"] for t in self.tasks]
        self.assertEqual(kinds.count("question"), 5)
        self.assertEqual(kinds.count("edit"), 1)
        ids = {t["id"] for t in self.tasks}
        self.assertTrue({"q-rules-1", "q-code-1", "e-edit-1"} <= ids)
        for t in self.tasks:
            self.assertTrue(t["prompt"])
            self.assertIsInstance(t["forbidden_edits"], list)
            if t["kind"] == "question":
                self.assertTrue(t["must_mention"])
            else:
                self.assertTrue(t["verify_cmd"])

    def test_mcp_config_per_arm(self):
        servers = {
            "mcpServers": {
                "context-router": {
                    "default": True,
                    "command": "python3",
                    "args": ["${REPO_ROOT}/x/mcp_server.py"],
                    "description": "d",
                },
                "codegraph": {"default": False, "command": "codegraph", "args": ["serve"]},
                "github": {"default": False, "command": "npx", "args": []},
            }
        }
        self.assertEqual(ab_eval.mcp_config("none", "/wt", servers), {"mcpServers": {}})
        router = ab_eval.mcp_config("router", "/wt", servers)
        self.assertEqual(list(router["mcpServers"]), ["context-router"])
        self.assertEqual(router["mcpServers"]["context-router"]["args"], ["/wt/x/mcp_server.py"])
        self.assertNotIn("default", router["mcpServers"]["context-router"])
        both = ab_eval.mcp_config("router+codegraph", "/wt", servers)
        self.assertEqual(sorted(both["mcpServers"]), ["codegraph", "context-router"])
        with self.assertRaises(ValueError):
            ab_eval.mcp_config("everything", "/wt", servers)

    def test_codegraph_arm_skipped_when_cli_absent(self):
        runs, skipped = ab_eval.plan_runs(
            ["none", "router+codegraph"], self.tasks[:2], 2, which=lambda _name: None
        )
        self.assertEqual(len(runs), 4)
        self.assertTrue(all(r[0] == "none" for r in runs))
        self.assertIn("router+codegraph", skipped)
        runs, skipped = ab_eval.plan_runs(
            ["router+codegraph"], self.tasks[:1], 2, which=lambda _name: "/bin/codegraph"
        )
        self.assertEqual(len(runs), 2)
        self.assertEqual(skipped, {})

    def test_unknown_task_or_arm_is_an_error(self):
        with self.assertRaises(SystemExit):
            ab_eval.select_tasks(self.tasks, ["nope"])
        with self.assertRaises(SystemExit):
            ab_eval.plan_runs(["bogus"], self.tasks[:1], 1, which=lambda _n: None)

    def test_estimate_without_confirm_runs_nothing(self):
        calls = []
        out = io.StringIO()
        with redirect_stdout(out):
            code = ab_eval.main(
                ["run", "--n", "2", "--arms", "none router", "--tasks", "q-rules-1 q-code-1", "--budget", "1"],
                runner=lambda *a: calls.append(a) or 0,
                which=lambda _n: None,
            )
        self.assertEqual(code, 0)
        self.assertEqual(calls, [])
        text = out.getvalue()
        self.assertIn("8 runs", text)
        self.assertIn("$8.00", text)
        self.assertIn("CONFIRM=1", text)

    def test_confirmed_run_uses_runner_and_writes_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = os.path.join(tmp, "out")
            report_dir = os.path.join(tmp, "reports")
            calls = []

            def fake_runner(arm, task_id, run_n, env):
                calls.append((arm, task_id, run_n, env["MODEL"]))
                d = os.path.join(env["OUT_DIR"], arm, task_id)
                os.makedirs(d, exist_ok=True)
                shutil.copy(FIXTURE, os.path.join(d, f"{run_n}.jsonl"))
                return 0

            with redirect_stdout(io.StringIO()):
                code = ab_eval.main(
                    [
                        "run", "--confirm", "--n", "2", "--arms", "none router",
                        "--tasks", "q-code-1", "--model", "sonnet",
                        "--out", out_dir, "--report-dir", report_dir, "--date", "2026-12-04",
                    ],
                    runner=fake_runner,
                    which=lambda _n: None,
                )
            self.assertEqual(code, 0)
            self.assertEqual(len(calls), 4)
            self.assertEqual({c[3] for c in calls}, {"sonnet"})
            report = os.path.join(report_dir, "AB-2026-12-04.md")
            self.assertTrue(os.path.exists(report))
            with open(report) as f:
                text = f.read()
            # The fixture calls an MCP tool, so the none arm is contaminated.
            self.assertIn("none / q-code-1 / run 1", text)
            self.assertIn("| q-code-1 | router | 2 | 0 |", text)

    def test_report_name_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = ab_eval.report_path(tmp, "2026-12-04")
            open(first, "w").close()
            self.assertTrue(ab_eval.report_path(tmp, "2026-12-04").endswith("AB-2026-12-04-2.md"))

    def test_runner_skip_exit_code_records_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            with redirect_stdout(io.StringIO()):
                code = ab_eval.main(
                    [
                        "run", "--confirm", "--n", "1", "--arms", "router",
                        "--tasks", "q-code-1", "--out", os.path.join(tmp, "o"),
                        "--report-dir", tmp, "--date", "d",
                    ],
                    runner=lambda *a: ab_eval.SKIP_EXIT,
                    which=lambda _n: None,
                )
            self.assertEqual(code, 0)
            with open(os.path.join(tmp, "AB-d.md")) as f:
                self.assertIn("router: skipped", f.read())


STUB_CLAUDE = """#!/usr/bin/env bash
# Stub for tests: records its args and cwd, touches a file, prints the fixture.
printf '%s\\n' "$@" > "$STUB_LOG"
pwd >> "$STUB_LOG"
for a in "$@"; do case "$prev" in --mcp-config) cat "$a" >> "$STUB_LOG";; esac; prev="$a"; done
echo scratch > agent-scratch.txt
cat "$STUB_FIXTURE"
"""


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"), "needs git and bash")
class RunScriptTest(unittest.TestCase):
    """Drive ab_run.sh against a throwaway repo with a stub claude."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.repo = os.path.join(self.tmp, "repo")
        # Copy the working tree (tracked + untracked, not ignored): about 1.6 MB.
        listed = subprocess.run(
            ["git", "-C", repo_root, "ls-files", "-co", "--exclude-standard", "-z"],
            capture_output=True, text=True, check=True,
        ).stdout.split("\0")
        for rel in filter(None, listed):
            src = os.path.join(repo_root, rel)
            if not os.path.isfile(src):
                continue
            dst = os.path.join(self.repo, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
        with open(os.path.join(self.repo, ".gitignore"), "a") as f:
            f.write("\nout/\n__pycache__/\n")
        git = ["git", "-C", self.repo]
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(
            git + ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"], check=True
        )
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        stub = os.path.join(self.bin, "claude")
        with open(stub, "w") as f:
            f.write(STUB_CLAUDE)
        os.chmod(stub, 0o755)
        self.log = os.path.join(self.tmp, "stub.log")
        path_dirs = [self.bin] + sorted(
            {os.path.dirname(shutil.which(t) or "/usr/bin/x") for t in ("git", "python3", "bash")}
        ) + ["/usr/bin", "/bin"]
        self.env = dict(
            os.environ,
            PATH=os.pathsep.join(path_dirs),
            STUB_LOG=self.log,
            STUB_FIXTURE=FIXTURE,
            OUT_DIR=os.path.join(self.repo, "out"),
            MODEL="sonnet",
            BUDGET="0.5",
        )
        self.env.pop("AI_PLAN_ID", None)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, *args):
        script = os.path.join(self.repo, "packages/agent-evals/scripts/ab_run.sh")
        return subprocess.run(
            ["bash", script, *args], env=self.env, capture_output=True, text=True, timeout=120
        )

    def _status(self):
        out = subprocess.run(
            ["git", "-C", self.repo, "status", "--porcelain"], capture_output=True, text=True
        )
        return out.stdout.strip()

    def test_stub_run_leaves_checkout_clean(self):
        res = self._run("none", "q-rules-1", "1")
        self.assertEqual(res.returncode, 0, res.stderr)
        out = os.path.join(self.repo, "out", "none", "q-rules-1", "1.jsonl")
        self.assertTrue(os.path.exists(out))
        self.assertEqual(parse_file(out).total_tokens, 3555)
        with open(self.log) as f:
            log = f.read()
        for flag in ("-p", "--output-format", "stream-json", "--verbose", "--strict-mcp-config",
                     "--permission-mode", "acceptEdits", "--max-budget-usd", "0.5", "sonnet",
                     "--disallowed-tools", "Bash(git push:*)"):
            self.assertIn(flag, log.splitlines())
        self.assertIn('"mcpServers": {}', log)
        # claude ran in a detached worktree, not in the checkout
        self.assertNotIn(os.path.realpath(self.repo) + "\n", log)
        self.assertFalse(os.path.exists(os.path.join(self.repo, "agent-scratch.txt")))
        self.assertEqual(self._status(), "")
        wts = subprocess.run(
            ["git", "-C", self.repo, "worktree", "list"], capture_output=True, text=True
        ).stdout.strip().splitlines()
        self.assertEqual(len(wts), 1)
        with open(out.replace(".jsonl", ".changes")) as f:
            # Only the agent's edit: the index setup was committed in the worktree first.
            self.assertEqual(f.read().split(), ["agent-scratch.txt"])

    def test_edit_task_writes_verify_exit_code(self):
        res = self._run("router", "e-edit-1", "1")
        self.assertEqual(res.returncode, 0, res.stderr)
        verify = os.path.join(self.repo, "out", "router", "e-edit-1", "1.verify")
        with open(verify) as f:
            self.assertNotEqual(f.read().strip(), "0")  # the stub made no real edit
        with open(self.log) as f:
            self.assertIn("context-router", f.read())
        self.assertEqual(self._status(), "")

    def test_codegraph_arm_skips_without_cli(self):
        res = self._run("router+codegraph", "q-code-1", "1")
        self.assertEqual(res.returncode, ab_eval.SKIP_EXIT)
        self.assertIn("SKIP", res.stdout + res.stderr)
        self.assertFalse(os.path.exists(self.log))

    def test_codegraph_arm_skips_when_index_build_fails(self):
        fake = os.path.join(self.bin, "codegraph")
        with open(fake, "w") as f:
            f.write("#!/usr/bin/env bash\nexit 1\n")
        os.chmod(fake, 0o755)
        res = self._run("router+codegraph", "q-code-1", "1")
        self.assertEqual(res.returncode, ab_eval.SKIP_EXIT)
        self.assertIn("could not build", res.stdout)
        self.assertFalse(os.path.exists(self.log))
        self.assertEqual(self._status(), "")

    def test_bad_arguments(self):
        self.assertEqual(self._run("bogus", "q-code-1", "1").returncode, 2)
        self.assertEqual(self._run("none", "no-such-task", "1").returncode, 2)
        self.assertEqual(self._run("none").returncode, 2)


if __name__ == "__main__":
    unittest.main()
