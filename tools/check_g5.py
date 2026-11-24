#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G5 机械闸：判据入库必须答「谁查它」——对照表 ↔ 代码 ↔ 台账三方一致性检查。

r30 落地（推进计划 §二①）。G5 原是登记纪律（台账 §四第 6 条，r28 1-2 落地）；
纯人脑纪律已被全库 19 条勘误证明不可靠，本闸把它机械化。

五项检查（互相独立，查出任何一项即 exit 1）：
  1. UNMAPPED   spec.py 53 条规则号必须全部出现在对照表 §2.1「已机检」节
                （范围记法如 P-01~P-03 / 斜杠组 W-03/W-09 均展开后再比）。
  2. NO-SUCH-RULE 对照表引用的规则号必须真实存在：
                P/W 码 ⊆ spec.py；L/C/E 码 ⊆ 对应审计工具脚本文本。
  3. MISSING-REF 对照表引用的 skills/*/references/*.md 必须存在（防幻觉路径）。
  4. G5-CLAUSE-GONE 台账 §四 G5 条款必须存活
                （「判据入库必须答」+「两份文件一起改」两句锚都在）。
  5. SUM-MISMATCH 对照表 §一 分域行相加必须等于「合计」行，且每行
                机检+人工+纸面 = 带特征判据（口径自洽）。

退出码：0 通过 / 1 查出问题 / 2 没查成（三份真源文件任一缺失）。

用法：
    python tools/check_g5.py                     # 检查本仓库
    python tools/check_g5.py --root DIR         # 检查另一目录（测试用）
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _console import force_utf8_stdout  # noqa: E402

force_utf8_stdout()

SPEC = Path("skills/cinematic-storyboard-prompt/scripts/lintlib/spec.py")
TABLE = Path("docs/判据执行对照表.md")
BACKLOG = Path("docs/lint-rule-backlog.md")
TOOLS_DIR = Path("skills/cinematic-storyboard-prompt/scripts")

CODE_RE = re.compile(r"\b([PWLC])-(\d{2})\b")
SPEC_CODE_RE = re.compile(r'"([PW]-\d{2})"\s*:\s*Rule\(')
REF_RE = re.compile(r"skills/[a-z0-9-]+/references/[^\s`）)\]，。|]+?\.md")


def codes_in(text: str, letters: str = "PW") -> set[str]:
    """提取文本中出现的规则码（不展开范围记法）。"""
    return {f"{p}-{n}" for p, n in CODE_RE.findall(text) if p in letters}


def expand_ranges(text: str) -> set[str]:
    """展开 `P-01~P-03` 与 `W-03/W-09` 记法后提取 §2.1 的已机检码全集。"""
    out: set[str] = set()
    expanded = re.sub(
        r"\b([PW])-(\d{2})~\1-(\d{2})\b",
        lambda m: "/".join(f"{m.group(1)}-{i:02d}"
                           for i in range(int(m.group(2)), int(m.group(3)) + 1)),
        text)
    out |= codes_in(expanded, "PW")
    return out


def section(text: str, start: str, end: str) -> str:
    i = text.find(start)
    if i < 0:
        return ""
    j = text.find(end, i)
    return text[i:j if j > 0 else len(text)]


def parse_head_table(table: str) -> tuple[bool, str]:
    """检查 5：解析 §一 总表——分域行求和 = 合计行；行内 机检+人工+纸面 = 带特征。"""
    rows: dict[str, list[int]] = {}
    total: list[int] | None = None
    for line in table.splitlines():
        m = re.match(r"^\|\s*\*{0,2}(.+?)\*{0,2}\s*\|\s*\*{0,2}(\d+)\*{0,2}\s*\|\s*\*{0,2}(\d+)\*{0,2}\s*\|\s*\*{0,2}(\d+)\*{0,2}\s*\|\s*\*{0,2}(\d+)\*{0,2}\s*\|", line)
        if not m:
            continue
        name = m.group(1).strip()
        nums = [int(m.group(k)) for k in range(2, 6)]  # 带特征/机检/人工/纸面
        if name.startswith("合计"):
            total = nums
        else:
            rows[name] = nums
    if total is None or not rows:
        return False, "未找到 §一 合计行或分域行"
    for name, nums in rows.items():
        if nums[1] + nums[2] + nums[3] != nums[0]:
            return False, f"行内不自洽：{name} 机检{nums[1]}+人工{nums[2]}+纸面{nums[3]} ≠ 带特征{nums[0]}"
    sums = [sum(r[i] for r in rows.values()) for i in range(4)]
    for col, label in enumerate(("带特征", "机检", "人工", "纸面")):
        if sums[col] != total[col]:
            return False, f"分域{label}合计 {sums[col]} ≠ 合计行 {total[col]}"
    return True, ""


def run(root: Path) -> int:
    spec_p, table_p, backlog_p = root / SPEC, root / TABLE, root / BACKLOG
    for p in (spec_p, table_p, backlog_p):
        if not p.is_file():
            print(f"[G5] 没查成：真源文件缺失 → {p}", file=sys.stderr)
            print("[G5] 未跑：五项检查（全部未执行）", file=sys.stderr)
            return 2
    spec = spec_p.read_text(encoding="utf-8")
    table = table_p.read_text(encoding="utf-8")
    backlog = backlog_p.read_text(encoding="utf-8")

    problems: list[str] = []

    # 1. spec ⊆ 对照表已机检节
    spec_codes = set(SPEC_CODE_RE.findall(spec))
    sec21 = section(table, "### 2.1 已机检", "### 2.2 已人工检")
    mapped = expand_ranges(sec21)
    unmapped = sorted(spec_codes - mapped)
    if unmapped:
        problems.append(f"UNMAPPED {len(unmapped)} 条 spec 规则未映射进对照表 §2.1："
                        + "、".join(unmapped[:8]))

    # 2. 对照表引用的码必须真实存在
    table_codes = codes_in(table, "PW")
    ghosts = sorted(table_codes - spec_codes)
    if ghosts:
        problems.append(f"NO-SUCH-RULE 对照表引用了 {len(ghosts)} 个不存在的 P/W 规则号："
                        + "、".join(ghosts[:8]))
    for letter, script, label in (("L", "audit_source_logic.py", "L"),
                                   ("C", "audit_continuity.py", "C"),
                                   ("E", "emotion_curve.py", "E")):
        want = codes_in(table, letter)
        have = codes_in((root / TOOLS_DIR / script).read_text(encoding="utf-8"),
                        letter) if (root / TOOLS_DIR / script).is_file() else set()
        missing = sorted(want - have)
        if missing:
            problems.append(f"NO-SUCH-RULE 对照表引用了 {len(missing)} 个 {script} 里不存在的 {label} 码："
                            + "、".join(missing[:8]))

    # 3. 引用的 references 文件必须存在
    missing_ref = sorted({r for r in REF_RE.findall(table)
                          if not (root / r).is_file()})
    if missing_ref:
        problems.append(f"MISSING-REF 对照表引用了 {len(missing_ref)} 个不存在的 references 文件："
                        + "、".join(missing_ref[:6]))

    # 4. 台账 §四 G5 条款存活
    sec4 = section(backlog, "## 四、登记规则", "---")
    for anchor in ("判据入库必须答", "两份文件一起改"):
        if anchor not in sec4:
            problems.append(f"G5-CLAUSE-GONE 台账 §四 缺锚句「{anchor}」——G5 登记纪律被删或漂移")

    # 5. §一 合计自洽
    ok, why = parse_head_table(table)
    if not ok:
        problems.append(f"SUM-MISMATCH {why}")

    n_spec = len(spec_codes)
    n_pw = len(codes_in(table, "PW"))
    n_tool = len(codes_in(table, "L")) + len(codes_in(table, "C")) + len(codes_in(table, "E"))
    print(f"[G5] 对照表 {table_p.name}｜spec {n_spec} 条｜引用 P/W {n_pw}｜引用 L/C/E {n_tool}")
    if problems:
        for p in problems:
            print("[G5] " + p)
        print(f"[G5] 查出 {len(problems)} 项问题")
        return 1
    print("[G5] 通过：五项一致（spec↔对照表↔台账；无幻觉规则号 / 无断链 / 合计自洽 / G5 条款存活）")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="G5 机械闸：判据入库必须答「谁查它」")
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    return run(ap.parse_args().root)


if __name__ == "__main__":
    sys.exit(main())
