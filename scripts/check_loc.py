#!/usr/bin/env python3
"""检查仓库内 .py 文件逻辑行数 ≤60（空行、纯注释行不计）。

用法: python3 scripts/check_loc.py [路径]  # 默认仓库根，路径可为目录或单文件
超限打印文件与行数并 exit 1，全过 exit 0，路径不存在 exit 2。
"""
import sys
from pathlib import Path

LIMIT = 60
SKIP_DIRS = {"__pycache__", ".git", ".venv", "venv", "node_modules"}


def logical_lines(path):
    count = 0
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    for line in text.splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            count += 1
    return count


def iter_py_files(root):
    root = Path(root)
    if root.is_file():
        yield root
        return
    for p in sorted(root.rglob("*.py")):
        if not SKIP_DIRS.intersection(p.relative_to(root).parts):
            yield p


def find_violations(root):
    return [(p, n) for p in iter_py_files(root) if (n := logical_lines(p)) > LIMIT]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    root = Path(argv[0]) if argv else Path(__file__).resolve().parents[1]
    if not root.exists():
        print(f"路径不存在: {root}")
        return 2
    violations = find_violations(root)
    for p, n in violations:
        print(f"{p}: {n} 逻辑行 (> {LIMIT})")
    if violations:
        print(f"FAIL: {len(violations)} 个文件超限")
        return 1
    print(f"OK: {root} 内 .py 文件逻辑行数均 ≤ {LIMIT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
