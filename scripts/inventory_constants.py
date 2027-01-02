"""BLP-024 T-1.1: reproducible inventory of module-level constants in src/arqux.

Scans every ``src/arqux/**/*.py`` with ``ast`` and reports module-level
assignments to ``UPPER_CASE`` names plus ``os.environ`` reads of ``ARQUX_*``
variables. Output is a stable table (sorted by file, then line) that the
executor classifies into adjustable / invariant / detail / deployment /
secret and maps to consuming processes.

Usage::

    .venv/bin/python scripts/inventory_constants.py [--json]
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "arqux"


def _is_upper(name: str) -> bool:
    return name.isupper() and any(c.isalpha() for c in name)


def _value_kind(node: ast.AST) -> str:
    if isinstance(node, ast.Constant):
        return type(node.value).__name__
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return "container"
    if isinstance(node, ast.Dict):
        return "dict"
    if isinstance(node, ast.Call):
        return "call"
    if isinstance(node, ast.Name):
        return "name"
    if isinstance(node, ast.BinOp):
        return "expr"
    if isinstance(node, ast.JoinedStr):
        return "fstring"
    return type(node).__name__


def _value_repr(node: ast.AST, limit: int = 80) -> str:
    try:
        text = ast.unparse(node)
    except Exception:  # noqa: BLE001
        text = "?"
    text = " ".join(text.split())
    return text[:limit] + ("…" if len(text) > limit else "")


def scan_file(path: Path) -> list[dict]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError:
        return []
    rel = path.relative_to(ROOT).as_posix()
    rows: list[dict] = []
    for node in tree.body:  # module level only
        targets: list[ast.expr] = []
        value: ast.AST | None = None
        if isinstance(node, ast.Assign):
            targets = list(node.targets)
            value = node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets = [node.target]
            value = node.value
        if value is None:
            continue
        for target in targets:
            if isinstance(target, ast.Name) and _is_upper(target.id):
                rows.append(
                    {
                        "file": rel,
                        "line": node.lineno,
                        "name": target.id,
                        "kind": _value_kind(value),
                        "value": _value_repr(value),
                    }
                )
    # os.environ reads of ARQUX_* anywhere in the file (de-facto config today)
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in ("get", "__getitem__")
        ):
            pass  # env reads are collected below via Constant scan
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node.value.startswith("ARQUX_"):
                rows.append(
                    {
                        "file": rel,
                        "line": getattr(node, "lineno", 0),
                        "name": f"ENV:{node.value}",
                        "kind": "env",
                        "value": "",
                    }
                )
    # de-duplicate env rows per (file, name)
    seen: set[tuple[str, str]] = set()
    out: list[dict] = []
    for row in rows:
        key = (row["file"], row["name"])
        if row["kind"] == "env" and key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    rows: list[dict] = []
    for path in sorted(SRC.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        rows.extend(scan_file(path))
    rows.sort(key=lambda r: (r["file"], r["line"], r["name"]))
    if args.json:
        json.dump(rows, sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\n")
        return 0
    print(f"{'file':58} {'line':>5}  {'name':42} {'kind':10} value")
    print("-" * 140)
    for r in rows:
        print(
            f"{r['file']:58} {r['line']:>5}  {r['name']:42} {r['kind']:10} {r['value']}"
        )
    print(f"\nTOTAL {len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
