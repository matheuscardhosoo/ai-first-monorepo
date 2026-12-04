#!/usr/bin/env bash
# Creates the AIF roadmap issues in GitHub from the files in this folder.
# Usage (from anywhere, on a machine where `gh auth status` is OK):
#   bash docs/backlog/create-issues.sh [owner/repo]
# Re-running is safe: an issue whose exact title already exists is skipped.
set -euo pipefail

REPO="${1:-matheuscardhosoo/ai-first-monorepo}"
DIR="$(cd "$(dirname "$0")" && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

command -v gh >/dev/null || { echo "gh CLI not found: https://cli.github.com"; exit 1; }
gh auth status >/dev/null 2>&1 || { echo "Run: gh auth login"; exit 1; }

echo "== Labels"
while IFS='|' read -r name color desc; do
  gh label create "$name" --repo "$REPO" --color "$color" --description "$desc" --force >/dev/null
  echo "  $name"
done <<'LABELS'
roadmap|5319e7|Index / tracking issue
ai-first|0e8a16|AI-first hardening roadmap
ready|1d76db|Human-approved: an agent may implement this (= Epic+Spec approved)
bug|d73a4a|Something is broken
needs-human|d93f0b|Agent loop stopped; a human must decide
quality-gates|b60205|Verification and CI gates
token-cost|fbca04|Reduces tokens / cost per agent session
agent-dx|c5def5|How agents discover and use the repo
context-router|bfdadc|packages/context-router
code-intelligence|bfd4f2|Code graph / navigation
evals|f9d0c4|Measurement and evaluation
design|d4c5f9|Design/spec only, no code
concurrency|e99695|Parallel agents and locks
knowledge|c2e0c6|Knowledge base and memory loop
size:S|ededed|< 30 min agent time
size:M|ededed|30-90 min agent time
size:L|ededed|> 90 min agent time
LABELS

MAP="$TMP/map.tsv"; : > "$MAP"   # bash 3.2 (macOS) has no associative arrays
existing="$(gh issue list --repo "$REPO" --state all --limit 500 --json number,title --jq '.[] | "\(.number)\t\(.title)"')"

create() { # file title labels -> echoes issue number
  local file="$1" title="$2" labels="$3" n
  n="$(printf '%s\n' "$existing" | awk -F'\t' -v t="$title" '$2==t{print $1; exit}')"
  if [ -n "$n" ]; then echo "$n"; return; fi
  gh issue create --repo "$REPO" --title "$title" --body-file "$file" --label "$labels" | grep -oE '[0-9]+$'
}

echo "== Child issues"
while IFS=$'\t' read -r file title labels; do
  [ "$file" = "00-tracking.md" ] && continue
  id="$(printf '%s' "$title" | grep -oE '^AIF-[0-9]+')"
  n="$(create "$DIR/$file" "$title" "$labels")"
  printf '%s\t%s\n' "$id" "$n" >> "$MAP"
  echo "  #$n  $title"
done < "$DIR/issues.tsv"

echo "== Tracking issue"
cp "$DIR/00-tracking.md" "$TMP/tracking.md"
while IFS=$'\t' read -r id n; do
  perl -pi -e "s/\\b\\Q$id\\E\\b(?! \\(#)/$id (#$n)/g if /^\\|/" "$TMP/tracking.md"
done < "$MAP"
tline="$(awk -F'\t' '$1=="00-tracking.md"' "$DIR/issues.tsv")"
ttitle="$(printf '%s' "$tline" | cut -f2)"; tlabels="$(printf '%s' "$tline" | cut -f3)"
tn="$(create "$TMP/tracking.md" "$ttitle" "$tlabels")"
echo "  #$tn  $ttitle"

echo
echo "Done. Review each issue, then add the 'ready' label to the ones an agent may implement:"
echo "  gh issue edit <N> --repo $REPO --add-label ready"
