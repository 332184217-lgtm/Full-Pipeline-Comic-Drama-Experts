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

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "skills"
PKG = ROOT / "专家团/manju-storyboard-studio/skills"

# 挂进包的生产技能（与 §8.1 / §8.4 / §13 V6 同一份名单）。
# 包内出现名单外的技能目录 = 有人在包内加了东西（反模式 #7），按漂移报。
SKILLS = [
    "cinematic-storyboard-prompt", "b-roll-prompt", "ai-video-preproduction",
    "combat-storyboard", "script-continuity", "story-craft",
]


def snapshot(root: Path) -> dict[str, str]:
    """相对路径 → sha256。`__pycache__` 是编译产物，不是判据。"""
    out: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def compare(name: str) -> tuple[list[str], list[str], int]:
    """→ (漂移明细, 没查成的原因, 库侧文件数)。"""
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


def main() -> int:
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

    if missing:
        print(f"\n{len(missing)} 个技能没查成，结论不算数")
        return 2
    if drift:
        print("\n".join(drift))
        print(f"\ndrift≠0——先改库，再复制进包（§8.4），不要在包内改")
        return 1
    print(f"\ndrift=0（{len(SKILLS)} 个技能 / {total} 个文件逐字节一致）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
