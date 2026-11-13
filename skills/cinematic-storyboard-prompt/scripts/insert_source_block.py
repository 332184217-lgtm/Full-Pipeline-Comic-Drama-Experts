#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给**已经人工补完**的 v2 交付稿回填「剧本原文块」（v2.2 引文层）。

为什么不直接用 `to_v2.py` 重新迁移一遍：迁移器只做结构，段落名/角色瞬间/关键物/
三方校验四处都是「（待补）」——重迁移等于把人写的东西全冲掉。这个脚本只动一件事：
在每个段落头与分镜表之间插入（或替换）本段的原文块，其余字节原样保留。

用法：
    python insert_source_block.py work/_v2/第10集_v2.md --src 照雪行40集分镜/第10集_分镜.txt --out /tmp/x.md
    python insert_source_block.py <v2稿> --src <八字段原稿> --inplace

幂等：已有原文块则整块替换（改过段落边界后重跑即可），不会叠成两块。

退出码：0 成功 / 2 没查成（读不了、段落没有「覆盖」行、源稿缺该镜的关联剧本）
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from _shared import force_utf8_stdout            # noqa: E402
from agglib.parser import parse_episode          # noqa: E402
from lintlib import source_block as SB           # noqa: E402
from lintlib.patterns import UNIT_RE             # noqa: E402

COVER_RE = re.compile(r"覆盖\s*镜头?\s*(\d+)\s*[–—\-~至]\s*(\d+)")
SRC_HEAD = re.compile(r"^>\s*〔原文")

# 段落止于下一个段落头、稿尾声明或文件结束
STOP_RE = re.compile(r"^(?:#{2,}\s*未覆盖声明|#{1,6}\s)")


def _scripts_of(src_path: Path) -> dict[int, str]:
    _ep, scenes = parse_episode(src_path)
    out: dict[int, str] = {}
    for sc in scenes:
        for s in sc["shots"]:
            out[s["no"]] = s.get("script") or ""
    return out


def _fix_segment(seg_lines: list[str], scripts: dict[int, str], seg_no: int) -> tuple[list[str], str]:
    """返回 (新段落行, 说明)。说明为 `ok` / `empty` / `skip:<原因>`。"""
    head = seg_lines[0]
    m = COVER_RE.search(head)
    if not m:
        return seg_lines, f"skip:段落{seg_no:02d} 标题没有「覆盖 镜头 a–b」"
    n0, n1 = int(m.group(1)), int(m.group(2))

    missing = [n for n in range(n0, n1 + 1) if n not in scripts]
    if missing:
        raise ValueError(f"段落{seg_no:02d} 覆盖镜 {n0}–{n1}，"
                         f"但源稿里没有镜 {missing[:6]}——镜号对不上，先对齐再用")

    # 删掉已有原文块（从 `> 〔原文` 起到连续 > 行结束）
    kept: list[str] = []
    i = 0
    while i < len(seg_lines):
        if SRC_HEAD.match(seg_lines[i].strip()):
            i += 1
            while i < len(seg_lines) and seg_lines[i].strip().startswith(">"):
                i += 1
            continue
        kept.append(seg_lines[i])
        i += 1

    # 插到分镜表之前（表格首行 `|`）
    k = next((x for x, l in enumerate(kept) if l.strip().startswith("|")), None)
    if k is None:
        return seg_lines, f"skip:段落{seg_no:02d} 没有分镜表"

    block = SB.render(n0, n1, [(n, scripts[n]) for n in range(n0, n1 + 1)])
    empty = "（源稿「关联剧本」为空" in block[0]

    # 表格前的连续空行收掉（否则「原文块 + 原空行 + 新空行」会叠出两个空行）
    while k > 0 and not kept[k - 1].strip():
        k -= 1
    rest = k
    while rest < len(kept) and not kept[rest].strip():
        rest += 1
    new = kept[:k] + [""] + block + [""] + kept[rest:]
    return new, ("empty" if empty else "ok")


def process(board: Path, src: Path) -> tuple[str, list[str]]:
    scripts = _scripts_of(src)
    text = board.read_text(encoding="utf-8")
    lines = text.split("\n")

    out: list[str] = []
    notes: list[str] = []
    i = 0
    while i < len(lines):
        m = UNIT_RE.match(lines[i].strip())
        if not m:
            out.append(lines[i])
            i += 1
            continue
        seg_no = int(m.group(1))
        j = i + 1
        while j < len(lines) and not UNIT_RE.match(lines[j].strip()) and not STOP_RE.match(lines[j].strip()):
            j += 1
        new, note = _fix_segment(lines[i:j], scripts, seg_no)
        out.extend(new)
        notes.append(f"段落{seg_no:02d} {note}")
        i = j

    return "\n".join(out), notes


def main(argv=None) -> int:
    force_utf8_stdout()
    ap = argparse.ArgumentParser(description="给 v2 交付稿回填剧本原文块")
    ap.add_argument("board", help="v2 交付稿")
    ap.add_argument("--src", required=True, help="八字段原稿（提供「关联剧本」）")
    ap.add_argument("--out", help="输出路径（缺省打印到 stdout）")
    ap.add_argument("--inplace", action="store_true", help="原地改写")
    args = ap.parse_args(argv)

    board, src = Path(args.board), Path(args.src)
    for p in (board, src):
        if not p.is_file():
            print(f"读不到文件：{p}", file=sys.stderr)
            return 2
    try:
        text, notes = process(board, src)
    except Exception as e:                                  # noqa: BLE001
        print(f"回填失败（{e}）——不写半成品", file=sys.stderr)
        return 2

    skipped = [n for n in notes if n.split(" ", 1)[-1].startswith("skip")]
    empty = [n for n in notes if n.endswith("empty")]
    print(f"段落 {len(notes)} 个：成功 {len(notes) - len(skipped)}、"
          f"源稿无原文 {len(empty)}、跳过 {len(skipped)}")
    for n in empty:
        print("  · " + n + "（源稿关联剧本为空，块内已注明）")
    if skipped:
        for n in skipped:
            print("  · " + n, file=sys.stderr)
        print("有段落没插上原文块——这属于「没查成」，不写文件", file=sys.stderr)
        return 2

    if args.inplace:
        board.write_text(text, encoding="utf-8")
        print(f"已原地改写：{board}")
    elif args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        print(f"已写出：{p}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
