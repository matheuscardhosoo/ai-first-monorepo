#!/usr/bin/env python3
"""Generate per-agent MCP configs from the single source .ai/mcp/servers.json.

Writes .mcp.json (Claude Code), .cursor/mcp.json (Cursor) and merges the
mcpServers key of .gemini/settings.json (Gemini CLI). Prints a TOML block for
Codex (user-scoped config, not written). Stdlib only.

Usage: sync-mcp-configs.py [--root DIR] [--check]
Env:   AI_MCP_EXTRA=name1,name2  enables non-default servers.
"""

import argparse
import json
import os
import re
import sys

KEYS = ("command", "args", "env")


def render(data):
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def enabled_servers(source, extra):
    servers = source.get("mcpServers", {})
    wanted = {n.strip() for n in extra.split(",") if n.strip()}
    unknown = wanted - set(servers)
    if unknown:
        raise SystemExit(f"AI_MCP_EXTRA names unknown servers: {', '.join(sorted(unknown))}")
    out = {}
    for name, entry in servers.items():
        if entry.get("default") is True or name in wanted:
            out[name] = {k: entry[k] for k in KEYS if k in entry}
    return out


def cursor_form(servers):
    text = json.dumps(servers)
    return json.loads(re.sub(r"\$\{(?!env:)([^}]*)\}", r"${env:\1}", text))


def toml_block(servers):
    lines = []
    for name in sorted(servers):
        entry = servers[name]
        lines.append(f"[mcp_servers.{name}]")
        lines.append(f"command = {json.dumps(entry['command'])}")
        lines.append(f"args = {json.dumps(entry.get('args', []))}")
        lines.append("")
    return "\n".join(lines)


def build_outputs(root, extra):
    with open(os.path.join(root, ".ai", "mcp", "servers.json")) as f:
        servers = enabled_servers(json.load(f), extra)
    gemini_path = os.path.join(root, ".gemini", "settings.json")
    gemini = {}
    if os.path.exists(gemini_path):
        with open(gemini_path) as f:
            gemini = json.load(f)
    gemini["mcpServers"] = servers
    outputs = {
        ".mcp.json": render({"mcpServers": servers}),
        ".cursor/mcp.json": render({"mcpServers": cursor_form(servers)}),
        ".gemini/settings.json": render(gemini),
    }
    return outputs, servers


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    default_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    parser.add_argument("--root", default=default_root)
    parser.add_argument("--check", action="store_true", help="exit 1 if a file would change")
    args = parser.parse_args(argv)

    outputs, servers = build_outputs(args.root, os.environ.get("AI_MCP_EXTRA", ""))
    stale = []
    for rel, text in outputs.items():
        path = os.path.join(args.root, rel)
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
    print("# Codex: paste into ~/.codex/config.toml")
    print(toml_block(servers))
    return 0


if __name__ == "__main__":
    sys.exit(main())
