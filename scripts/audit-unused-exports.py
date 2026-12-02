#!/usr/bin/env python3
"""未用导出类型清点（item 3 立项依据）。

分类（与 knip 的两种口径对齐）：
- A 全仓 0 引用（除定义行）→ 可删；
- B 仅本文件引用 → 去掉 `export` 关键字（保留类型）；
- C 其他文件引用 → 保留。

用法：python3 scripts/audit-unused-exports.py [--json]
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
SCAN_DIRS = [FRONTEND / "src", FRONTEND / "e2e"]
EXTS = {".ts", ".vue"}

DECL_RE = re.compile(r"^\s*export\s+(?:type|interface)\s+([A-Za-z_$][\w$]*)", re.M)
REEXPORT_RE = re.compile(r"^\s*export\s+type\s*\{([^}]*)\}", re.M)


def iter_files() -> list[pathlib.Path]:
    out = []
    for d in SCAN_DIRS:
        if not d.exists():
            continue
        for p in d.rglob("*"):
            if p.suffix in EXTS and p.is_file():
                out.append(p)
    return sorted(out)


def names_in(export_clause: str) -> list[str]:
    names = []
    for part in export_clause.split(","):
        part = part.strip()
        if not part:
            continue
        # `Foo as Bar` → 导出名是 Bar
        name = part.split(" as ")[-1].strip()
        names.append(name)
    return names


def main() -> int:
    files = iter_files()
    texts = {f: f.read_text(encoding="utf-8", errors="ignore") for f in files}

    decls: dict[str, list[pathlib.Path]] = {}
    for f, t in texts.items():
        for m in DECL_RE.finditer(t):
            decls.setdefault(m.group(1), []).append(f)
        for m in REEXPORT_RE.finditer(t):
            for n in names_in(m.group(1)):
                decls.setdefault(n, []).append(f)

    report = {"deletable": [], "drop_export": [], "kept": []}
    for name, defined_in in sorted(decls.items()):
        ref_re = re.compile(r"\b" + re.escape(name) + r"\b")
        total = 0
        in_own = 0
        for f, t in texts.items():
            count = len(ref_re.findall(t))
            if f in defined_in:
                # 减去定义行自身（`export type X` / `export type { X }` 各算一次引用）
                count -= len(re.findall(r"^\s*export\s+(?:type|interface)\s+" + re.escape(name) + r"\b", t, re.M))
                count -= len(re.findall(r"^\s*export\s+type\s*\{[^}]*\b" + re.escape(name) + r"\b", t, re.M))
                in_own += max(count, 0)
            else:
                total += count
        entry = {"name": name, "files": [str(p.relative_to(FRONTEND)) for p in defined_in]}
        if total > 0:
            report["kept"].append(entry)
        elif in_own > 0:
            report["drop_export"].append(entry)
        else:
            report["deletable"].append(entry)

    if "--json" in sys.argv:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"A 可删（全仓 0 引用）: {len(report['deletable'])}")
        for e in report["deletable"]:
            print(f"  - {e['name']}  ({', '.join(e['files'])})")
        print(f"\nB 去 export（仅本文件用）: {len(report['drop_export'])}")
        for e in report["drop_export"]:
            print(f"  - {e['name']}  ({', '.join(e['files'])})")
        print(f"\nC 保留: {len(report['kept'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
