---
title: Project status
nav_order: 7
---

# Project status

This page builds itself from the files in `docs/` every time `master` changes. On GitHub it shows the raw template; open it on the [website](https://matheuscardhosoo.github.io/ai-first-monorepo/guide/status.html) to see the tables.

## Epics (the why and what)

{% assign epics = site.pages | where_exp: "p", "p.path contains 'epics/EPIC-'" | sort: "path" %}
| Epic | Status | Title |
|---|---|---|
{% for p in epics %}| [{{ p.epic_id }}]({{ p.url | relative_url }}) | `{{ p.status }}` | {{ p.title }} |
{% endfor %}

## Specs (the how)

{% assign specs = site.pages | where_exp: "p", "p.path contains 'specs/SPEC-'" | sort: "path" %}
| Spec | For | Status | Title |
|---|---|---|---|
{% for p in specs %}| [{{ p.spec_id }}]({{ p.url | relative_url }}) | {{ p.epic_id }} | `{{ p.status }}` | {{ p.title }} |
{% endfor %}

## Plans holding locks now

A plan in `in_progress` locks its files. If one stays here after its work is merged or abandoned, set its status to `completed` or `failed`.

{% assign plans = site.pages | where_exp: "p", "p.path contains 'plans/PLAN-'" | sort: "path" %}
| Plan | Issue | Locked files |
|---|---|---|
{% for p in plans %}{% if p.status == "in_progress" %}| [{{ p.plan_id }}]({{ p.url | relative_url }}) | {{ p.issue }} | {{ p.locked_files | size }} |
{% endif %}{% endfor %}

## All plans

| Plan | Status | Created |
|---|---|---|
{% for p in plans %}| [{{ p.plan_id }}]({{ p.url | relative_url }}) | `{{ p.status }}` | {{ p.created_at | slice: 0, 10 }} |
{% endfor %}

## Decisions and incidents

{% assign adrs = site.pages | where_exp: "p", "p.path contains 'adr/0'" | sort: "path" %}
{% assign rcas = site.pages | where_exp: "p", "p.path contains 'rca/INC-'" | sort: "path" %}
{% assign evals = site.pages | where_exp: "p", "p.path contains 'evals/EVAL-'" | sort: "path" %}

**Architecture decisions:** {% for p in adrs %}[{{ p.title }}]({{ p.url | relative_url }}){% unless forloop.last %} · {% endunless %}{% endfor %}

**Incident reports:** {% for p in rcas %}[{{ p.title }}]({{ p.url | relative_url }}){% unless forloop.last %} · {% endunless %}{% else %}none yet{% endfor %}

**Health audits:** {% for p in evals %}[{{ p.title }}]({{ p.url | relative_url }}){% unless forloop.last %} · {% endunless %}{% endfor %}
