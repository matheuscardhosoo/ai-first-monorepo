#!/usr/bin/env bash
# Run one gate across every domain under apps/ and packages/.
#
# Usage: .ai/scripts/run-domains.sh <lint|type-check|test|build> [DOMAIN]
#
# Result per domain:
#   PASS  every command for the domain exited 0
#   FAIL  a command exited non-zero (prints the last 40 lines of its output)
#   SKIP  no manifest, no command for this gate, no tool config, or tool not installed
# With STRICT=1, "tool not installed" counts as FAIL.
# Exit code: 1 if any domain failed, else 0.
#
# Lint and type-check are opt-in for Python: a domain must configure the tool
# ([tool.ruff] / ruff.toml, [tool.mypy] / mypy.ini) so local runs and CI agree.

set -u

ACTION="${1:-}"
DOMAIN="${2:-}"
STRICT="${STRICT:-0}"
TAIL_LINES=40

case "$ACTION" in
  lint|type-check|test|build) ;;
  *)
    echo "Usage: $0 <lint|type-check|test|build> [DOMAIN]" >&2
    exit 2
    ;;
esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT" || exit 2

if [ -n "$DOMAIN" ]; then
  DOMAIN="${DOMAIN%/}"
  if [ ! -d "$DOMAIN" ]; then
    echo "Error: domain '$DOMAIN' does not exist." >&2
    exit 2
  fi
  DOMAINS="$DOMAIN"
else
  DOMAINS="$(for d in apps/* packages/*; do [ -d "$d" ] && echo "$d"; done)"
fi

passed=0
failed=0
skipped=0
LOG="$(mktemp "${TMPDIR:-/tmp}/run-domains.XXXXXX")"
trap 'rm -f "$LOG"' EXIT

# --- helpers -------------------------------------------------------------

has_tool() { command -v "$1" >/dev/null 2>&1; }

pyproject_has() {  # pyproject_has <domain> <section-header>
  [ -f "$1/pyproject.toml" ] && grep -q "^\[$2\]" "$1/pyproject.toml"
}

has_ruff_config() {
  [ -f "$1/ruff.toml" ] || [ -f "$1/.ruff.toml" ] || pyproject_has "$1" "tool.ruff"
}

has_mypy_config() {
  [ -f "$1/mypy.ini" ] || [ -f "$1/.mypy.ini" ] || pyproject_has "$1" "tool.mypy"
}

is_python() { [ -f "$1/pyproject.toml" ] || [ -f "$1/requirements.txt" ]; }

has_manifest() {
  [ -f "$1/package.json" ] || [ -f "$1/Makefile" ] || is_python "$1" \
    || [ -f "$1/go.mod" ] || [ -f "$1/Cargo.toml" ]
}

# Print the commands for one domain and gate, one per line.
# A line "MISSING <tool>" means the tool is required but not installed.
# A line "NOCONFIG <reason>" means the gate is not configured for that toolchain.
plan_commands() {
  local d="$1"
  if [ -f "$d/Makefile" ]; then
    has_tool make && echo "make -s $ACTION" || echo "MISSING make"
  fi
  if [ -f "$d/package.json" ]; then
    case "$ACTION" in
      lint)       has_tool npm && echo "npm run lint" || echo "MISSING npm" ;;
      type-check) if [ -f "$d/tsconfig.json" ]; then
                    has_tool npx && echo "npx tsc --noEmit" || echo "MISSING npx"
                  else echo "NOCONFIG no tsconfig.json"; fi ;;
      test)       has_tool npm && echo "npm test" || echo "MISSING npm" ;;
      build)      has_tool npm && echo "npm run build" || echo "MISSING npm" ;;
    esac
  fi
  if is_python "$d"; then
    case "$ACTION" in
      lint)       if has_ruff_config "$d"; then
                    has_tool ruff && echo "ruff check ." || echo "MISSING ruff"
                  else echo "NOCONFIG no ruff config"; fi ;;
      type-check) if has_mypy_config "$d"; then
                    has_tool mypy && echo "mypy ." || echo "MISSING mypy"
                  else echo "NOCONFIG no mypy config"; fi ;;
      test)       if ! has_tool python3; then echo "MISSING python3"
                  elif python3 -c "import pytest" >/dev/null 2>&1; then echo "python3 -m pytest -q"
                  else echo "python3 -m unittest discover -s tests -q"; fi ;;
      build)      echo "NOCONFIG no python build step" ;;
    esac
  fi
  if [ -f "$d/go.mod" ]; then
    case "$ACTION" in
      lint)       has_tool golangci-lint && echo "golangci-lint run" || echo "MISSING golangci-lint" ;;
      type-check) has_tool go && echo "go vet ./..." || echo "MISSING go" ;;
      test)       has_tool go && echo "go test ./..." || echo "MISSING go" ;;
      build)      has_tool go && echo "go build ./..." || echo "MISSING go" ;;
    esac
  fi
  if [ -f "$d/Cargo.toml" ]; then
    case "$ACTION" in
      lint)       has_tool cargo && echo "cargo clippy -- -D warnings" || echo "MISSING cargo" ;;
      type-check) has_tool cargo && echo "cargo check" || echo "MISSING cargo" ;;
      test)       has_tool cargo && echo "cargo test" || echo "MISSING cargo" ;;
      build)      has_tool cargo && echo "cargo build" || echo "MISSING cargo" ;;
    esac
  fi
}

# --- main loop -----------------------------------------------------------

for d in $DOMAINS; do
  if ! has_manifest "$d"; then
    echo "SKIP $d (no manifest)"
    skipped=$((skipped + 1))
    continue
  fi

  ran=0
  status="PASS"
  reasons=""
  while IFS= read -r cmd; do
    [ -z "$cmd" ] && continue
    case "$cmd" in
      MISSING\ *)
        tool="${cmd#MISSING }"
        if [ "$STRICT" = "1" ]; then
          echo "FAIL $d ($tool not installed, STRICT=1)"
          status="FAIL"
        else
          reasons="${reasons:+$reasons, }$tool not installed"
        fi
        continue
        ;;
      NOCONFIG\ *)
        reasons="${reasons:+$reasons, }${cmd#NOCONFIG }"
        continue
        ;;
    esac
    ran=1
    if ! (cd "$d" && eval "$cmd") >"$LOG" 2>&1; then
      echo "FAIL $d ($cmd)"
      tail -n "$TAIL_LINES" "$LOG" | sed 's/^/    /'
      status="FAIL"
    fi
  done <<EOF
$(plan_commands "$d")
EOF

  if [ "$status" = "FAIL" ]; then
    failed=$((failed + 1))
  elif [ "$ran" = "1" ]; then
    echo "PASS $d"
    passed=$((passed + 1))
  else
    echo "SKIP $d (${reasons:-no $ACTION command})"
    skipped=$((skipped + 1))
  fi
done

echo "$ACTION: $passed passed, $failed failed, $skipped skipped"
[ "$failed" -eq 0 ]
