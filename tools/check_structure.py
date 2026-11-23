#!/usr/bin/env python3
"""结构体检闸：把 self-iteration 步骤 5.9 的文档校验机械化。

背景：SKILL.md 写了「改完必跑四项机械校验」，其中「`##` 层级是否连续」与
「SKILL.md 引用的 references 是否都存在」一直靠人记得跑。r15/r23 增补后
连续留下三处编号错乱，11-17 只修了 shot-grammar.md 一个点，没有全库扫描。
本脚本把这两项变成可执行闸门，避免同一个坑反复踩。

检查项：
  1. skills/**/references/*.md 顶层中文编号章节连续、不重复；
  2. skills/*/SKILL.md 引用的 references/*.md 是否存在（断链）；
  3. 生成块豁免：gen_rule_index.py 硬编码的 `## 十、规则总表` 不参与人工编号，
     它带 RULE-INDEX:BEGIN 标记，改标题会破坏脚本与历史引用。

退出码：0 通过 / 1 发现缺陷 / 2 没查成（根目录不存在等）。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _console import force_utf8_stdout  # noqa: E402

force_utf8_stdout()

CN = "零一二三四五六七八九"


def cn_to_int(s: str) -> int | None:
    if s == "零":
        return 0
    if s in CN:
        return CN.index(s)
    if s == "十":
        return 10
    if s.startswith("十") and len(s) == 2 and s[1] in CN:
        return 10 + CN.index(s[1])
    if s.endswith("十") and len(s) == 2 and s[0] in CN:
        return 10 * CN.index(s[0])
    if len(s) == 3 and s[1] == "十" and s[0] in CN and s[2] in CN:
        return 10 * CN.index(s[0]) + CN.index(s[2])
    return None


HEAD_NUM = re.compile(r"^##\s+([零一二三四五六七八九十]+)[、\.]")
REF = re.compile(r"references/[^\s`|)'\"，、；()\[\]*<>?]+\.md")


def generated_heading_lines(lines: list[str]) -> set[int]:
    """返回「由脚本生成」的章节标题行号（0-based），不参与编号连续性。"""
    out: set[int] = set()
    for i, line in enumerate(lines):
        if "RULE-INDEX:BEGIN" in line:
            for j in range(i - 1, max(-1, i - 12), -1):
                m = HEAD_NUM.match(lines[j])
                if m:
                    out.add(j)
                    break
                if lines[j].startswith("## ") and not m:
                    break
    return out


def check_file(path: Path) -> list[str]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, OSError) as e:
        return [f"  READ-FAIL {path}: {e}"]
    generated = generated_heading_lines(lines)
    seq: list[tuple[int, str, int, str]] = []
    for i, line in enumerate(lines):
        m = HEAD_NUM.match(line)
        if m and i not in generated:
            v = cn_to_int(m.group(1))
            if v is not None:
                seq.append((v, m.group(1), i + 1, line[:70]))
    problems: list[str] = []
    for v, label, lineno, text in seq:
        if sum(1 for x in seq if x[0] == v) > 1:
            problems.append(f"  DUP  {path}:{lineno}  §{label} 重复  {text}")
    for k in range(1, len(seq)):
        prev, cur = seq[k - 1], seq[k]
        if cur[0] != prev[0] + 1:
            problems.append(
                f"  JUMP {path}:{cur[2]}  §{prev[1]}({prev[2]}) -> §{cur[1]}({cur[2]})  {cur[3]}"
            )
    return problems


def check_skill_refs(root: Path) -> list[str]:
    """指针存活检查：只查「引用指向的文件在不在」，不做内容比对。

    口径（r24 收窄，避免假红）：引用允许跨技能——SKILL.md 里写
    `cinematic-storyboard-prompt/references/xxx.md` 或裸 `references/xxx.md`
    指向别的技能都合法。因此按「全库 references 下的文件名」判存活，
    而不是按「本技能目录下是否存在」。这与缺陷计划 P1-5 的口径一致。
    """
    problems: list[str] = []
    known = {p.name for p in root.glob("**/references/*.md")}
    for skill_md in sorted(root.glob("*/SKILL.md")):
        try:
            text = skill_md.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError) as e:
            problems.append(f"  READ-FAIL {skill_md}: {e}")
            continue
        for ref in sorted(set(REF.findall(text))):
            name = Path(ref).name
            if name in known:
                continue
            if (skill_md.parent / ref).exists():
                continue
            problems.append(f"  BROKEN {skill_md.relative_to(root)} -> {ref}")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description="skills 文档结构体检（编号连续 + 引用存活）")
    ap.add_argument("--root", default="skills", help="技能根目录，默认 skills")
    ap.add_argument("--verbose", action="store_true", help="打印扫描到的文件数")
    args = ap.parse_args()
    root = Path(args.root)
    if not root.is_dir():
        print(f"❌ 没查成：目录不存在 {root}", file=sys.stderr)
        return 2

    refs = sorted(root.glob("**/references/*.md"))
    problems: list[str] = []
    for p in refs:
        problems.extend(check_file(p))
    problems.extend(check_skill_refs(root))

    if args.verbose:
        print(f"扫描 {len(refs)} 份 references + {len(list(root.glob('*/SKILL.md')))} 份 SKILL.md")
    if problems:
        print(f"❌ 结构体检发现 {len(problems)} 处缺陷：")
        for p in problems:
            print(p)
        return 1
    print(f"✅ 结构体检通过（{len(refs)} 份 references，编号连续、引用无断链）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
