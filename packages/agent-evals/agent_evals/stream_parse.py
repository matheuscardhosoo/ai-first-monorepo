"""Parse one headless Claude Code run (`--output-format stream-json --verbose`).

Stdlib only. Input is the JSONL the CLI prints; output is a RunMetrics.

Counting rules (AIF-10):
- Tokens are summed over **unique** assistant `message.id`s. The CLI prints one
  event per content block, and each repeats the message's usage, so a message
  is counted once (per-field maximum over its events). `result.usage` is not
  used: it holds only the last turn.
- Turns = unique assistant message ids.
- Tool calls = unique `tool_use` block ids, grouped by `tool_group`.
- Duration, cost and the final answer come from the final `result` event. A run
  without one (timeout, crash) is `complete=False`.
"""

import fnmatch
import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

USAGE_FIELDS = (
    ("input_tokens", "input_tokens"),
    ("output_tokens", "output_tokens"),
    ("cache_read_tokens", "cache_read_input_tokens"),
    ("cache_creation_tokens", "cache_creation_input_tokens"),
)

TOOL_GROUPS = {
    "Read": "Read",
    "Grep": "Grep",
    "Glob": "Glob",
    "Bash": "Bash",
    "Edit": "Edit",
    "Write": "Edit",
    "MultiEdit": "Edit",
    "NotebookEdit": "Edit",
}

# Invocations of a retrieval layer from Bash. Reading the layer's source code
# (`cat packages/context-router/...`) is not an invocation and stays clean.
ROUTER_CALLS = (
    r"\b(?:search|sync|index|watch)-context\b",
    r"context_router[/.](?:cli|api|mcp_server)\b",
    r"\.ai/scripts/context-router\.py",
)
CODEGRAPH_CALLS = (r"(?:^|[;&|(`]\s*|\b(?:npx|exec|xargs|env)\s+)codegraph\s",)
ARM_FORBIDDEN: Dict[str, Tuple[str, ...]] = {
    "none": ROUTER_CALLS + CODEGRAPH_CALLS,
    "router": CODEGRAPH_CALLS,
    "router+codegraph": (),
}
ARM_MCP_SERVERS: Dict[str, Tuple[str, ...]] = {
    "none": (),
    "router": ("context-router",),
    "router+codegraph": ("context-router", "codegraph"),
}


@dataclass(frozen=True)
class RunMetrics:
    turns: int
    tool_calls: int
    tools: Dict[str, int]
    tool_names: List[str]
    bash_commands: List[str]
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_creation_tokens: int
    duration_ms: Optional[float]
    cost_usd: Optional[float]
    final_text: str
    complete: bool
    bad_lines: int = 0
    mcp_servers_called: List[str] = field(default_factory=list)

    @property
    def total_tokens(self) -> int:
        return (
            self.input_tokens
            + self.output_tokens
            + self.cache_read_tokens
            + self.cache_creation_tokens
        )


def tool_group(name: str) -> str:
    if name.startswith("mcp__"):
        return "MCP"
    return TOOL_GROUPS.get(name, "Other")


def _mcp_server(name: str) -> str:
    parts = name.split("__")
    return parts[1] if len(parts) >= 3 else ""


def _num(value: Any) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def parse_stream(lines: Iterable[str]) -> RunMetrics:
    usage_by_id: Dict[str, Dict[str, int]] = {}
    seen_tools: Dict[str, None] = {}
    tool_names: List[str] = []
    bash_commands: List[str] = []
    mcp_servers: List[str] = []
    last_text = ""
    result: Optional[Mapping[str, Any]] = None
    bad = 0
    anon = 0

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            bad += 1
            continue
        if not isinstance(event, dict):
            bad += 1
            continue
        etype = event.get("type")
        if etype == "result":
            result = event
            continue
        if etype != "assistant":
            continue
        message = event.get("message")
        if not isinstance(message, dict):
            continue
        msg_id = message.get("id")
        if not isinstance(msg_id, str) or not msg_id:
            anon += 1
            msg_id = f"__anon_{anon}"
        usage = message.get("usage")
        merged = usage_by_id.setdefault(msg_id, {k: 0 for k, _ in USAGE_FIELDS})
        if isinstance(usage, dict):
            for key, src in USAGE_FIELDS:
                value = usage.get(src)
                if isinstance(value, int) and not isinstance(value, bool):
                    merged[key] = max(merged[key], value)
        content = message.get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text" and isinstance(block.get("text"), str):
                if block["text"].strip():
                    last_text = block["text"]
            elif block.get("type") == "tool_use":
                name = block.get("name")
                if not isinstance(name, str):
                    continue
                tool_id = block.get("id")
                key = tool_id if isinstance(tool_id, str) and tool_id else f"{msg_id}:{len(seen_tools)}"
                if key in seen_tools:
                    continue
                seen_tools[key] = None
                tool_names.append(name)
                if name.startswith("mcp__"):
                    mcp_servers.append(_mcp_server(name))
                if name == "Bash":
                    tool_input = block.get("input")
                    if isinstance(tool_input, dict) and isinstance(tool_input.get("command"), str):
                        bash_commands.append(tool_input["command"])

    tools: Dict[str, int] = {}
    for name in tool_names:
        group = tool_group(name)
        tools[group] = tools.get(group, 0) + 1

    totals = {k: sum(u[k] for u in usage_by_id.values()) for k, _ in USAGE_FIELDS}
    final_text = last_text
    duration = cost = None
    if result is not None:
        if isinstance(result.get("result"), str):
            final_text = result["result"]
        duration = _num(result.get("duration_ms"))
        cost = _num(result.get("total_cost_usd"))

    return RunMetrics(
        turns=len(usage_by_id),
        tool_calls=len(tool_names),
        tools=tools,
        tool_names=tool_names,
        bash_commands=bash_commands,
        input_tokens=totals["input_tokens"],
        output_tokens=totals["output_tokens"],
        cache_read_tokens=totals["cache_read_tokens"],
        cache_creation_tokens=totals["cache_creation_tokens"],
        duration_ms=duration,
        cost_usd=cost,
        final_text=final_text,
        complete=result is not None,
        bad_lines=bad,
        mcp_servers_called=mcp_servers,
    )


def parse_file(path: str) -> RunMetrics:
    with open(path, encoding="utf-8", errors="replace") as f:
        return parse_stream(f)


def _matches(path: str, globs: Sequence[str]) -> bool:
    return any(fnmatch.fnmatch(path, g) for g in globs)


def grade(
    task: Mapping[str, Any],
    metrics: RunMetrics,
    verify_exit: Optional[int] = None,
    changed_paths: Sequence[str] = (),
) -> float:
    """Score one run from 0.0 to 1.0.

    Question: share of `must_mention` strings in the final answer (case-insensitive).
    Edit: 1.0 when `verify_cmd` exited 0, else 0.0.
    Either kind scores 0.0 when it changed a path matching `forbidden_edits`.
    """
    forbidden = task.get("forbidden_edits") or []
    if any(_matches(p, forbidden) for p in changed_paths):
        return 0.0
    if task.get("kind") == "edit":
        return 1.0 if verify_exit == 0 else 0.0
    wanted = [str(w) for w in task.get("must_mention") or []]
    if not wanted:
        return 0.0
    text = metrics.final_text.lower()
    return sum(1 for w in wanted if w.lower() in text) / len(wanted)


def contamination(arm: str, metrics: RunMetrics) -> List[str]:
    """Reasons a run reached a layer its arm does not have (empty = clean)."""
    reasons: List[str] = []
    allowed_servers = ARM_MCP_SERVERS.get(arm, ())
    for server in metrics.mcp_servers_called:
        if server not in allowed_servers:
            reasons.append(f"MCP: {server or 'unknown'} server called")
    for command in metrics.bash_commands:
        hits = [m.group(0).strip() for pat in ARM_FORBIDDEN.get(arm, ()) for m in [re.search(pat, command)] if m]
        if hits:
            short = command if len(command) <= 80 else command[:77] + "..."
            reasons.append(f"Bash: {short} (calls {', '.join(hits)})")
    return reasons
