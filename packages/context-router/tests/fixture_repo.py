"""A small throwaway monorepo, so tests never index (or rewrite) the real one."""

import os
import tempfile

FILES = {
    "AGENTS.md": """# Universal AI Agent Specification

Fixture monorepo for context-router tests.

## Hard rules
1. **Unidirectional Dependency:** apps may import from packages, never the reverse.
2. **Encapsulation:** Packages interact only through public contracts.
3. **No Circular Dependencies:** Circular imports are rejected.

## Workflow

Work from approved issues.
""",
    "apps/api-gateway/AGENTS.md": """---
depends_on: ["packages/auth", "packages/common", "packages/database"]
---
# API Gateway

## 1. Routing Rules

The API Gateway owns HTTP routing rules for incoming requests.
""",
    "packages/auth/AGENTS.md": """# Auth Package

## 1. Auth Middleware

Implement auth middleware here. It validates JWT tokens on every request.

## 2. Public Contract

`verify_token(token)` returns the authenticated user.
""",
    "packages/common/AGENTS.md": """# Common Package

## 1. Public Contract

Shared logging and error primitives.
""",
    "packages/database/AGENTS.md": """# Database Package

## 1. Connections and Transactions

Owns the PostgreSQL connection pool and transactions.
""",
}


def create_fixture_repo() -> "tempfile.TemporaryDirectory[str]":
    """Create the fixture monorepo. The caller must call cleanup() on the result."""
    repo = tempfile.TemporaryDirectory()
    for rel_path, content in FILES.items():
        path = os.path.join(repo.name, rel_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
    return repo
