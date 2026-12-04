---
title: Home
nav_order: 1
nav_exclude: false
permalink: /
---

# AI-First Monorepo

A starter repository where **AI agents write most of the code, and humans stay in charge of the decisions.**
{: .fs-6 .fw-300 }

[Start with how it works](guide/how-it-works.md){: .btn .btn-primary .mr-2 }
[Use it for a new project](guide/new-project.md){: .btn }

---

## What problem does it solve?

Coding agents are fast and cheap. But left alone, they:

- start coding before anyone agreed on what to build,
- forget every decision when the chat session ends,
- read the whole repository to find one rule, and pay for every word,
- try "one more fix" forever when a test keeps failing,
- overwrite each other's work when two of them run at once.

This repository turns each of those problems into a rule, and each rule into a check that a computer runs.

## The whole picture

```mermaid
flowchart TB
    subgraph People["👤 Humans decide"]
        PO["Product Owner<br/>approves the Epic"]
        AR["Architect<br/>approves the Spec"]
        RD["Adds the ready<br/>label to issues"]
        MG["Merges<br/>pull requests"]
    end
    subgraph Agents["🤖 Agents do the work"]
        D["Discovery and shaping"]
        T["Technical design"]
        I["Code and tests"]
        R["Independent review"]
    end
    subgraph Rails["🛡️ The repository checks"]
        V["make verify<br/>(every rule, one command)"]
        L["File locks"]
        B["2-attempt limit"]
    end
    D --> PO --> T --> AR --> RD --> I --> R --> MG
    I -.-> V
    I -.-> L
    I -.-> B
```

## Where to go next

| I want to… | Page |
|---|---|
| understand the ideas behind the design | [How it works](guide/how-it-works.md) |
| follow one change from idea to merge | [Life of a change](guide/lifecycle.md) |
| start a new project from this repository | [Use it for a new project](guide/new-project.md) |
| review the whole repository with a checklist | [Reviewer's checklist](guide/review-checklist.md) |
| look up a command, skill, agent or word | [Reference](guide/reference.md) |
| see what is being built right now | [Project status](guide/status.md) |

## The rules, at the source

This guide explains the rules in plain words. The exact rules that agents follow live in these files:

- [AGENTS.md](https://github.com/matheuscardhosoo/ai-first-monorepo/blob/master/AGENTS.md): the short rule sheet every agent reads first.
- [The SDLC reference](sdlc.md): the full process, phase by phase.
- [Skill conventions](https://github.com/matheuscardhosoo/ai-first-monorepo/blob/master/.ai/skills/CONVENTIONS.md): the rules that every skill follows.
- [GitHub rules](https://github.com/matheuscardhosoo/ai-first-monorepo/blob/master/.ai/skills/GITHUB.md): what agents may and may not do on GitHub.

If this guide and those files disagree, the files win. Please open an issue, because `make check-docs` should have caught it.
