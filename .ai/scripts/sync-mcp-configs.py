#!/usr/bin/env python3
"""Generate per-agent MCP configs from the single source .ai/mcp/servers.json.

Writes the default server set (entries with "default": true) to .mcp.json
(Claude Code) and .cursor/mcp.json (Cursor), and merges it into the mcpServers
key of .gemini/settings.json (Gemini CLI). These files are committed, so they
only ever hold the default set. Prints a TOML block for Codex, whose config is
user-scoped and is not written.

AI_MCP_EXTRA=name1,name2 enables more servers for one developer. No client has
a git-ignored repo file that defines MCP servers. So extras are never written:
the script prints a `claude mcp add --scope local` command, JSON to merge into
~/.cursor/mcp.json and ~/.gemini/settings.json (user-global: these extras apply
to every project), and adds them to the Codex block. --check ignores extras.

"${REPO_ROOT}" in servers.json marks the repo root. It becomes a relative path
for Claude Code and Gemini (both start project servers at the root),
"${workspaceFolder}" for Cursor, and an absolute path for everything printed.

Usage: sync-mcp-configs.py [--root DIR] [--check]
Stdlib only.
"""

import argparse
import json
import os
import re
import shlex
import sys

KEYS = ("command", "args", "env", "url")
ROOT_VAR = "${REPO_ROOT}"
BARE_KEY = re.compile(r"^[A-Za-z0-9_-]+$")


def render(data):
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def load_json(path, rel):
    try:
        with open(path) as f:
            return json.load(f)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"error: {rel} is not valid JSON ({exc}). Fix or delete it, then re-run.")


def select(source, names):
    servers = source.get("mcpServers", {})
    unknown = set(names) - set(servers)
    if unknown:
        raise SystemExit(f"AI_MCP_EXTRA names unknown servers: {', '.join(sorted(unknown))}")
    return {n: {k: servers[n][k] for k in KEYS if k in servers[n]} for n in servers if n in names}


def split_servers(source, extra):
    servers = source.get("mcpServers", {})
    defaults = {n for n, e in servers.items() if e.get("default") is True}
    wanted = {n.strip() for n in extra.split(",") if n.strip()} - defaults
    return select(source, defaults), select(source, wanted)


def with_root(servers, root):
    """Replace ${REPO_ROOT} in every string; a bare "${REPO_ROOT}/" prefix is dropped when root is ""."""
    def fix(value):
        if isinstance(value, str):
            if not root:
                return value.replace(ROOT_VAR + "/", "").replace(ROOT_VAR, ".")
            return value.replace(ROOT_VAR, root)
        if isinstance(value, list):
            return [fix(v) for v in value]
        if isinstance(value, dict):
            return {k: fix(v) for k, v in value.items()}
        return value
    return fix(servers)


def cursor_form(servers):
    text = json.dumps(with_root(servers, "${workspaceFolder}"))
    return json.loads(re.sub(r"\$\{(?!env:|workspaceFolder\})([^}]*)\}", r"${env:\1}", text))


def toml_key(name):
    return name if BARE_KEY.match(name) else json.dumps(name)


def toml_block(servers, root):
    lines = []
    for name in sorted(servers):
        entry = with_root(servers[name], root)
        key = toml_key(name)
        lines.append(f"[mcp_servers.{key}]")
        if "command" in entry:
            lines.append(f"command = {json.dumps(entry['command'])}")
            lines.append(f"args = {json.dumps(entry.get('args', []))}")
            lines.append(f"cwd = {json.dumps(root)}")
        elif "url" in entry:
            lines.append(f"url = {json.dumps(entry['url'])}")
        else:
            lines[-1] = f"# skipped {name}: no command or url"
        if entry.get("env") and ("command" in entry or "url" in entry):
            lines.append("")
            lines.append(f"[mcp_servers.{key}.env]")
            for var in sorted(entry["env"]):
                lines.append(f"{toml_key(var)} = {json.dumps(entry['env'][var])}")
        lines.append("")
    return "\n".join(lines)


def claude_commands(servers, root):
    lines = []
    for name in sorted(servers):
        entry = with_root(servers[name], root)
        envs = []
        for var in sorted(entry.get("env", {})):
            value = entry["env"][var].replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`")
            envs.append(f'--env {var}="{value}"')
        cmd = ["claude mcp add --scope local", *envs]
        if "command" in entry:
            cmd += [shlex.quote(name), "--", shlex.quote(entry["command"])]
            cmd += [shlex.quote(a) for a in entry.get("args", [])]
        elif "url" in entry:
            cmd += ["--transport http", shlex.quote(name), shlex.quote(entry["url"])]
        else:
            continue
        lines.append(" ".join(cmd))
    return "\n".join(lines)


def build_outputs(root):
    source = load_json(os.path.join(root, ".ai", "mcp", "servers.json"), ".ai/mcp/servers.json")
    defaults, _ = split_servers(source, "")
    project = with_root(defaults, "")
    gemini_path = os.path.join(root, ".gemini", "settings.json")
    gemini = load_json(gemini_path, ".gemini/settings.json") if os.path.exists(gemini_path) else {}
    gemini["mcpServers"] = project
    return {
        ".mcp.json": render({"mcpServers": project}),
        ".cursor/mcp.json": render({"mcpServers": cursor_form(defaults)}),
        ".gemini/settings.json": render(gemini),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    default_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    parser.add_argument("--root", default=default_root)
    parser.add_argument("--check", action="store_true", help="exit 1 if a file would change")
    args = parser.parse_args(argv)
    root = os.path.realpath(args.root)

    outputs = build_outputs(root)
    stale = []
    for rel, text in outputs.items():
        path = os.path.join(root, rel)
        current = None
        if os.path.exists(path):
            with open(path) as f:
                current = f.read()
        if current == text:
            continue
        if args.check:
            stale.append(rel)
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
    if args.check:
        for rel in stale:
            print(f"out of date: {rel} (run: make install-agents)")
        return 1 if stale else 0

    source = load_json(os.path.join(root, ".ai", "mcp", "servers.json"), ".ai/mcp/servers.json")
    defaults, extras = split_servers(source, os.environ.get("AI_MCP_EXTRA", ""))
    if extras:
        print("# AI_MCP_EXTRA: committed files keep the default set. Enable the extras per client:")
        print("# Claude Code (this project only):")
        print(claude_commands(extras, root))
        print("# Cursor: merge into the mcpServers key of ~/.cursor/mcp.json (all projects):")
        print(render(cursor_form(with_root(extras, root))), end="")
        print("# Gemini CLI: merge into the mcpServers key of ~/.gemini/settings.json (all projects):")
        print(render(with_root(extras, root)), end="")
    print("# Codex: paste into ~/.codex/config.toml. Replace ${VAR} values if Codex does not expand them.")
    print(toml_block({**defaults, **extras}, root))
    return 0


if __name__ == "__main__":
    sys.exit(main())
