#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G8 机械闸：域基线与评分口径的自洽检查（r65 落地）。

背景（r65 体检实测）：量表 `scoring-rubric.md` 五维加权上限 100，但
`domain-baselines.md` 曾出现叙事分镜 107、打斗 102 两行越界；12 行域分没有
任何一行带维度分解，Δ 靠每轮自由裁量累加；83 份轮报告只有 r29/r30 出现过双评。

五项检查（任一不过 exit 1）：
  1. OUT-OF-RANGE          §一 表内每个域分必须是 0–100 的整数
  2. NO-OVERFLOW           越界（>100）的域必须在 §七 溢出清单里列名
  3. SATURATED-NO-LEDGER   满分行（=100）必须出现在 §七 溢出清单（增量留痕）
  4. NO-EVIDENCE           每行「依据」列必须含轮次号 rNN 或具体日期 20dd-dd
  5. NO-STATUS             §七 必须声明评分状态（provisional / verified）

退出码：0 通过 / 1 查出问题 / 2 没查成（基线表缺失）。
用法：python tools/check_scores.py [--root DIR]

范围：只检历史文档评分表的格式/引用标记，不验证分数真实性、评委独立性或成片效果。
r101 修正负数被静默跳过、数值后缀被截断的假绿；元目标不再以本闸通过为生产能力证据。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _console import force_utf8_stdout  # noqa: E402

force_utf8_stdout()

BASELINE = Path("skills/self-iteration/references/domain-baselines.md")
SCORE_RE = re.compile(r"\*{0,2}(-?\d+)\*{0,2}")
EVIDENCE_RE = re.compile(r"\br\d{1,3}\b|20\d\d-\d\d")
STATUS_WORDS = ("provisional", "verified", "overstated")
STATUS_LINE_RE = re.compile(r"评分状态\**\s*[：:].*(provisional|verified|overstated)")


def split_sections(text: str) -> dict[str, str]:
    """按 `## ` 二级标题切段，键是标题行原文去掉井号与空白。"""
    out: dict[str, str] = {}
    cur = "_preamble"
    buf: list[str] = []
    for line in text.splitlines():
        if line.startswith("## "):
            out[cur] = "\n".join(buf)
            cur = line[3:].strip()
            buf = []
        else:
            buf.append(line)
    out[cur] = "\n".join(buf)
    return out


def parse_rows(section: str) -> list[tuple[str, str, str]]:
    """→ [(域名, 分数字符串, 依据)]，跳过表头与分隔行。"""
    rows: list[tuple[str, str, str]] = []
    for line in section.splitlines():
        t = line.strip()
        if not t.startswith("|") or set(t) <= set("|-: "):
            continue
        cells = [c.strip() for c in t.strip("|").split("|")]
        if len(cells) < 3:
            continue
        name, score, basis = cells[0], cells[1], cells[2]
        if name in ("域",) or score.startswith(":-") or score.startswith(":--"):
            continue
        # 保留非法单元格，让检查层报错；跳过会把坏行从分母里抹掉。
        m = SCORE_RE.fullmatch(score)
        rows.append((name.replace("**", "").strip(), m.group(1) if m else score, basis))
    return rows





def parse_ledger_names(ledger: str) -> set[str]:
    """只取「### 溢出清单」子表里的域名集合。

    整段子串匹配会把说明段里的「叙事分镜 / 打斗」也算进去，注入缺陷就测不出来
    （r65 首跑两个假绿即此因）。
    """
    part = ledger.split("### 溢出清单", 1)[-1] if "### 溢出清单" in ledger else ledger
    part = part.split("### ", 1)[0] if part is not ledger else part
    names: set[str] = set()
    for line in part.splitlines():
        t = line.strip()
        if not t.startswith("|") or set(t) <= set("|-: "):
            continue
        cells = [c.strip() for c in t.strip("|").split("|")]
        if len(cells) < 4:
            continue
        first = cells[0].replace("**", "").strip()
        if first in ("域", "") or set(first) <= set("-: "):
            continue
        names.add(first)
    return names



def check(root: Path) -> tuple[int, list[str], list[str]]:
    """→ (exit code, 问题列表, 通过项列表)。"""
    path = root / BASELINE
    if not path.is_file():
        return 2, [f"MISSING {BASELINE} 不存在，没查成"], []
    text = path.read_text(encoding="utf-8")
    sections = split_sections(text)
    body = next((v for k, v in sections.items() if k.startswith("一、")), None)
    ledger = next((v for k, v in sections.items() if k.startswith("七、")), None)
    if body is None:
        return 2, ["MISSING §一「当前基线」节不存在，没查成"], []
    if ledger is None:
        return 1, ["NO-STATUS §七「评分状态与溢出清单」节不存在（r65 起必需）"], []

    rows = parse_rows(body)
    if not rows:
        return 2, ["MISSING §一 表内没解析出任何域分行，没查成"], []
    ledger_names = parse_ledger_names(ledger)
    status_ok = bool(STATUS_LINE_RE.search(ledger))

    problems: list[str] = []
    passed: list[str] = []
    for name, score_s, basis in rows:
        if not re.fullmatch(r"-?\d+", score_s):
            problems.append(f"INVALID-SCORE {name} 的分数必须是完整整数：{score_s!r}")
            continue
        score = int(score_s)
        if not 0 <= score <= 100:
            problems.append(f"OUT-OF-RANGE {name} = {score}（量表上限 100）")
        if score >= 100 and name not in ledger_names:
            tag = "NO-OVERFLOW" if score > 100 else "SATURATED-NO-LEDGER"
            problems.append(f"{tag} {name} = {score}，但 §七 溢出清单表格里没有它")
        if not EVIDENCE_RE.search(basis):
            problems.append(f"NO-EVIDENCE {name} 的依据列没有轮次号或日期")
    if not status_ok:
        problems.append("NO-STATUS §七 没有「评分状态：」行声明 provisional / verified")

    passed.append(f"域分行 {len(rows)} 行，全部 0–100 且带依据")
    passed.append("满分行均在溢出清单内，状态已声明")
    return (1 if problems else 0), problems, passed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="G8 域基线自洽闸")
    ap.add_argument("--root", default=".", help="仓库根（默认当前目录）")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    code, problems, passed = check(root)
    if code == 2:
        for p in problems:
            print(f"✗ {p}")
        return 2
    for p in problems:
        print(f"✗ {p}")
    if code == 0:
        for p in passed:
            print(f"✔ {p}")
        print("G8 通过：域基线与评分口径自洽")
    else:
        print(f"G8 失败：{len(problems)} 项问题")
    return code


if __name__ == "__main__":
    sys.exit(main())