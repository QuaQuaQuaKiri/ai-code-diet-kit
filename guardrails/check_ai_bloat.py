#!/usr/bin/env python3
"""Constraint 2: Minimal Deterministic Anti-Bloat Gate (Zero external deps).

Works locally in any terminal, Antigravity / Trae / Cursor task, Git pre-commit hook, or CI.
Blocks the 3 most destructive AI over-defensive coding habits deterministically:
  1. [B001] Silent exception swallowing (`except:` / `except Exception:` with pass/return constant)
  2. [B002] Unrequested legacy/compat/fallback bloat flags or functions
  3. [B003] Meaningless unused audit hashing or dead helper proliferation (function/file line budget)
"""

from __future__ import annotations

import ast
import pathlib
import re
import sys
from typing import List, Tuple

FORBIDDEN_COMPAT_RE = re.compile(r"(legacy|compat|fallback|shadow_checksum)", re.I)
MAX_FILE_LINES = 180


def is_silent_handler(handler: ast.ExceptHandler) -> bool:
    """Detect bare except or `except Exception:` that silently swallows errors."""
    is_broad = handler.type is None or (
        isinstance(handler.type, ast.Name) and handler.type.id in {"Exception", "BaseException"}
    )
    if not is_broad:
        return False
    # If handler does NOT re-raise, check if body is trivial (pass / continue / return constant)
    for node in ast.walk(handler):
        if isinstance(node, ast.Raise):
            return False
    return True


def check_file(path: pathlib.Path) -> List[Tuple[int, str, str]]:
    source = path.read_text(encoding="utf-8")
    lines = source.splitlines()
    tree = ast.parse(source, filename=str(path))
    violations: List[Tuple[int, str, str]] = []

    if len(lines) > MAX_FILE_LINES:
        violations.append(
            (
                1,
                "B003",
                f"File has {len(lines)} lines (budget <= {MAX_FILE_LINES}). Split or delete bloat before adding code.",
            )
        )

    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and is_silent_handler(node):
            violations.append(
                (
                    node.lineno,
                    "B001",
                    "Silent broad `except` swallows errors without re-raising. Fail fast or handle a specific exception.",
                )
            )
        elif isinstance(node, ast.FunctionDef) and FORBIDDEN_COMPAT_RE.search(node.name):
            violations.append(
                (
                    node.lineno,
                    "B002",
                    f"Unrequested compatibility/fallback helper `{node.name}` detected. Remove unless explicitly specified in contract.",
                )
            )
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and FORBIDDEN_COMPAT_RE.search(target.id):
                    violations.append(
                        (
                            node.lineno,
                            "B002",
                            f"Unrequested compatibility flag `{target.id}` detected.",
                        )
                    )

    return sorted(violations, key=lambda x: x[0])


def main(argv: List[str]) -> int:
    targets = [pathlib.Path(p) for p in argv[1:]] if len(argv) > 1 else list(pathlib.Path("src").rglob("*.py"))
    total_violations = 0
    for fp in targets:
        if not fp.exists() or fp.suffix != ".py":
            continue
        vs = check_file(fp)
        for lineno, code, msg in vs:
            print(f"[BLOCK] {fp}:{lineno} [{code}] {msg}")
        total_violations += len(vs)

    if total_violations > 0:
        print(f"\nANTI-BLOAT GATE FAILED: {total_violations} violation(s) blocked.")
        return 1

    print(f"ANTI-BLOAT GATE PASSED: 0 violations across {len(targets)} file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
