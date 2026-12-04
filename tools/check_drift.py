#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""库 vs 专家包快照的零漂移检查（sha256 逐文件比对）。

## 为什么不用 `diff -rq`
本机 git bash 里的 `diff` 是 winuxcmd 的包装版：它对**每一对**被比的文件
都往 stdout 打一行头部，两个文件完全相同也照样非空。于是
`d=$(diff -rq A B); [ -n "$d" ] && echo DRIFT` 这种判据**必然假报**——
交接文档 §8.4 与 §13 V6 各写了一遍，实测 6 个包全报 DRIFT，而真值是
102 个文件全同、零漂移。

改用 sha256：只有内容真不同才算漂移，并且报得出**是哪个文件**不同。

## 纪律（`docs/交接-指令库-2026-11-12.md` §8.4）
`skills/` 是权威源，专家包里的技能是**快照**。顺序永远是
先改库 → 跑测试 → 复制进包 → 跑本脚本确认 drift=0。
反过来在包内改，下次同步会把包内的工作冲掉。

退出码三态（与本库其他脚本一致）：
    0 零漂移 / 1 查出漂移 / 2 没查成（技能目录不存在）
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _console import force_utf8_stdout  # noqa: E402
from build_manju_expert import _ignored, load_recipe  # noqa: E402

force_utf8_stdout()

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "skills"
PKG = ROOT / "专家团/manju-storyboard-studio/skills"

REF_DIR = LIB / "self-iteration" / "references"
PKG_ROOT = ROOT / "专家团/manju-storyboard-studio"
RECIPE_PATH = PKG_ROOT / "package-sources.json"

# 构建器和两道快照闸共用包内 recipe；保留公开常量供原有调用方使用。
# 无法读取名单时不能退回旧硬编码，更不能把空名单当作零漂移。
RECIPE_ERRORS = []
try:
    _recipe = load_recipe(RECIPE_PATH)
    SKILLS = list(_recipe["skills"])
    ROOT_DOCS = list(_recipe["root_docs"])
except (OSError, ValueError, TypeError) as exc:
    SKILLS, ROOT_DOCS = [], []
    RECIPE_ERRORS = [f"包源清单没查成：{exc}"]


def snapshot(root: Path) -> dict[str, str]:
    """相对路径 → sha256。缓存/编译产物与构建器采用同一排除口径。"""
    out: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file() or _ignored(p.relative_to(root)):
            continue
        out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def compare(name: str) -> tuple[list[str], list[str], int]:
    """→ (漂移明细, 没查成的原因, 库侧文件数)。"""
    if RECIPE_ERRORS:
        return [], list(RECIPE_ERRORS), 0
    lib, pkg = LIB / name, PKG / name
    if not lib.is_dir():
        return [], [f"库技能目录不存在：{lib}"], 0
    if not pkg.is_dir():
        return [], [f"包内技能目录不存在：{pkg}"], 0
    a, b = snapshot(lib), snapshot(pkg)
    drift = [f"  库里有、包里没有：{p}" for p in sorted(set(a) - set(b))]
    drift += [f"  包里有、库里没有：{p}" for p in sorted(set(b) - set(a))]
    drift += [f"  内容不同：{p}" for p in sorted(set(a) & set(b)) if a[p] != b[p]]
    return drift, [], len(a)


def compare_root_docs(lib_ref: Path, pkg_root: Path) -> tuple[list[str], list[str], int]:
    """包根评分/治理文档副本 vs 库内 references。→ (漂移明细, 没查成原因, 比对份数)

    目录由调用方传入，名单取共享 recipe；可用临时目录做正反回归。
    """
    if RECIPE_ERRORS:
        return [], list(RECIPE_ERRORS), 0
    if not lib_ref.is_dir() or not pkg_root.is_dir():
        return [], [f"目录不存在：{lib_ref} 或 {pkg_root}"], 0
    drift: list[str] = []
    for name in ROOT_DOCS:
        a, b = lib_ref / name, pkg_root / name
        if not a.is_file():
            return [], [f"库内权威源缺失：{a}"], 0
        if not b.is_file():
            drift.append(f"  库里有、包里没有：{name}（包根）")
            continue
        if a.read_bytes() != b.read_bytes():
            drift.append(f"  内容不同：{name}（包根副本落后于库）")
    return drift, [], len(ROOT_DOCS)


def main() -> int:
    if RECIPE_ERRORS:
        print("\n".join(f"没查成：{reason}" for reason in RECIPE_ERRORS))
        return 2
    if not PKG.is_dir():
        print(f"没查成：包内 skills 目录不存在 {PKG}")
        return 2

    extra = sorted(p.name for p in PKG.iterdir() if p.is_dir() and p.name not in SKILLS
                   and p.name != "__pycache__")
    drift, missing, total = [], [], 0
    for name in SKILLS:
        d, m, n = compare(name)
        if m:
            missing += m
            print(f"没查成 {name}：{m[0]}")
            continue
        total += n
        if d:
            drift += [f"DRIFT {name}"] + d
        else:
            print(f"OK {name}（{n} 文件）")
    for name in extra:
        drift.append(f"DRIFT {name}：包内多出名单外的技能目录——有人在包内加东西了，"
                     f"先在库里建还是明确不入库，别留在包内（反模式 #7）")

    doc_drift, doc_missing, doc_total = compare_root_docs(REF_DIR, PKG_ROOT)
    if doc_missing:
        missing += doc_missing
        for reason in doc_missing:
            print(f"没查成 包根：{reason}")
    if doc_drift:
        drift += ["DRIFT 包根评分文档"] + doc_drift
    elif not doc_missing:
        print(f"OK 包根（{doc_total} 份评分/治理文档与库一致）")

    if missing:
        print(f"\n{len(missing)} 项没查成，结论不算数")
        return 2
    if drift:
        print("\n".join(drift))
        print(f"\ndrift≠0——先改库，再复制进包（§8.4），不要在包内改")
        return 1
    print(f"\ndrift=0（{len(SKILLS)} 个技能 / {total} 个文件逐字节一致；"
          f"包根 {doc_total} 份文档与库一致）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
