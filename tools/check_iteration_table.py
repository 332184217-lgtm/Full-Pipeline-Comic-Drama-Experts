#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G6 迭代表体检闸：让「按表迭代」不是一句口号。

r24 诊断出本库的病是「判据写下来没人查」「纪律不落到脚本上，等于没写」。
r25 把方向性计划投影成 `docs/自我迭代表.md` 主控表；如果这张表自己也只靠
人记得更新，就会变成新的纸面判据。本脚本把表的**内部一致性**与**表↔现场**
做成确定性检查，全部是「字符串 ↔ 文件系统」的事实对拍，不做语义推断。

检查项（口径固定，避免假红）：
  1. §3 任务主表：ID 唯一；状态在枚举内；`已完成` 行的「证据」列必须含
     轮报告路径，且文件真实存在；`进行中` 最多一行。
  2. §4 轮次记录：轮次唯一；每条「报告」列的路径真实存在。
  3. 表头「当前轮次」必须有 §4 对应记录，且该记录的报告文件存在。
  4. 只查「证据」列与「报告」列——「退出验收」列里写的是**未来产物**
     （例如还没建的对照表），不参与存活检查，否则必然假红。

不做的事：不检查任务是否真的做完（那是轮报告与人的判断）、不比对
状态快照里的数字（那是每轮实测填写）、不推断阶段顺序。

退出码三态（与本库其他脚本一致）：
    0 通过 / 1 查出缺陷 / 2 没查成（表不存在、读失败、章节或列缺失）
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _console import force_utf8_stdout  # noqa: E402

force_utf8_stdout()

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TABLE = ROOT / "docs" / "自我迭代表.md"

STATUS = {"待办", "进行中", "已完成", "阻塞", "待裁决", "已取消"}
PATH_RE = re.compile(r"`([^`]+\.md)`")
CURRENT_RE = re.compile(r"\|\s*当前轮次\s*\|\s*(r\d+)\s*\|")
TASKS_TITLE = re.compile(r"^##\s+\d+\.\s*阶段与任务主表")
ROUNDS_TITLE = re.compile(r"^##\s+\d+\.\s*轮次记录")
NEXT_SECTION = re.compile(r"^##\s")


def section_lines(lines: list[str], title: re.Pattern) -> list[str]:
    """取某 `## N. xxx` 章节到下一个 `## ` 之间的行。"""
    start = None
    for i, line in enumerate(lines):
        if title.match(line.strip()):
            start = i + 1
            break
    if start is None:
        return []
    out: list[str] = []
    for line in lines[start:]:
        if NEXT_SECTION.match(line.strip()):
            break
        out.append(line)
    return out


def parse_table(lines: list[str]) -> tuple[list[str] | None, list[dict[str, str]]]:
    """解析段落里第一张 markdown 表 → (表头, 行字典列表)。"""
    header: list[str] | None = None
    rows: list[dict[str, str]] = []
    for line in lines:
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if header is None:
            if "ID" in cells or "轮次" in cells:
                header = cells
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
            continue
        rows.append({h: (cells[i] if i < len(cells) else "")
                     for i, h in enumerate(header)})
    return header, rows


def main() -> int:
    ap = argparse.ArgumentParser(description="长期自我迭代表体检（G6）")
    ap.add_argument("--table", default=str(DEFAULT_TABLE), help="主控表路径")
    ap.add_argument("--root", default=str(ROOT), help="仓库根（相对路径基准）")
    ap.add_argument("--verbose", action="store_true", help="打印解析到的行数")
    args = ap.parse_args()

    table = Path(args.table)
    root = Path(args.root)
    if not table.is_file():
        print(f"❌ 没查成：主控表不存在 {table}", file=sys.stderr)
        return 2
    try:
        lines = table.read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, OSError) as e:
        print(f"❌ 没查成：读表失败 {table}: {e}", file=sys.stderr)
        return 2

    tasks_lines = section_lines(lines, TASKS_TITLE)
    rounds_lines = section_lines(lines, ROUNDS_TITLE)
    if not tasks_lines or not rounds_lines:
        print("❌ 没查成：缺「阶段与任务主表」或「轮次记录」章节", file=sys.stderr)
        return 2
    tasks_head, tasks = parse_table(tasks_lines)
    rounds_head, rounds = parse_table(rounds_lines)
    if not tasks_head or not rounds_head:
        print("❌ 没查成：章节内没解析到表格", file=sys.stderr)
        return 2
    for name, head, need in (("任务主表", tasks_head, ("ID", "状态", "证据")),
                             ("轮次记录", rounds_head, ("轮次", "报告"))):
        missing = [c for c in need if c not in head]
        if missing:
            print(f"❌ 没查成：{name}缺列 {missing}", file=sys.stderr)
            return 2

    problems: list[str] = []

    seen_ids: set[str] = set()
    in_progress = 0
    for row in tasks:
        rid = row.get("ID", "")
        if rid:
            if rid in seen_ids:
                problems.append(f"  DUP-ID 任务主表 ID 重复：{rid}")
            seen_ids.add(rid)
        status = row.get("状态", "")
        if status not in STATUS:
            problems.append(f"  BAD-STATUS {rid} 状态不在枚举内：{status!r}")
        if status == "进行中":
            in_progress += 1
        if status == "已完成":
            paths = PATH_RE.findall(row.get("证据", ""))
            if not paths:
                problems.append(f"  NO-EVIDENCE {rid} 标已完成，证据列却没有轮报告路径")
            for p in paths:
                if not (root / p).is_file():
                    problems.append(f"  MISSING {rid} 证据文件不存在：{p}")
    if in_progress > 1:
        problems.append(f"  MULTI-INPROGRESS 有 {in_progress} 行「进行中」，本表只允许一行")

    seen_rounds: set[str] = set()
    for row in rounds:
        rid = row.get("轮次", "")
        if rid:
            if rid in seen_rounds:
                problems.append(f"  DUP-ROUND 轮次重复：{rid}")
            seen_rounds.add(rid)
        paths = PATH_RE.findall(row.get("报告", ""))
        if not paths:
            problems.append(f"  NO-REPORT {rid} 轮次记录缺报告路径")
        for p in paths:
            if not (root / p).is_file():
                problems.append(f"  MISSING {rid} 轮报告文件不存在：{p}")

    m = CURRENT_RE.search("\n".join(lines))
    if not m:
        problems.append("  NO-CURRENT 表头缺「当前轮次」声明")
        current = ""
    else:
        current = m.group(1)
        if current not in seen_rounds:
            problems.append(f"  NO-ROUND 当前轮次 {current} 在轮次记录里没有对应行")

    if args.verbose:
        print(f"解析 {len(tasks)} 行任务 / {len(rounds)} 行轮次；当前轮次 {current or '未声明'}")
    if problems:
        print(f"❌ 迭代表体检发现 {len(problems)} 处缺陷：")
        for p in problems:
            print(p)
        return 1
    print(f"✅ 迭代表通过（{len(tasks)} 任务 / {len(rounds)} 轮记录；当前轮次 {current}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
