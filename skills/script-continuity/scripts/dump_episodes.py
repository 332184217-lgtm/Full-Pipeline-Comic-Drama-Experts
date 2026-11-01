# -*- coding: utf-8 -*-
"""
把指定集数的剧本原文按「集 → 场」分段打印出来，供逐集判定造型时对照。

解析器只给结构化骨架和零散证据句；判定"这一集她到底穿什么、身上有没有伤"
必须回到原文，所以抽取阶段用这个工具按批取原文，避免一次读完整本剧本。

用法：
  python dump_episodes.py <剧本文件> --eps 1-4
  python dump_episodes.py <剧本文件> --eps 5,7,9
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from parse_script import SCENE_RE, EP_TITLE_RE, read_any  # noqa: E402


def parse_range(spec):
    out = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            out.update(range(int(a), int(b) + 1))
        elif part:
            out.add(int(part))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script")
    ap.add_argument("--eps", required=True, help="集范围，如 1-4 或 1,3,5")
    a = ap.parse_args()

    want = parse_range(a.eps)
    lines = read_any(a.script)

    cur_ep = None
    buf = {}
    for line in lines:
        m = SCENE_RE.match(line)
        if m:
            cur_ep = int(m.group(1))
        else:
            tm = EP_TITLE_RE.match(line)
            if tm:
                cur_ep = int(tm.group(1))
        if cur_ep is not None:
            buf.setdefault(cur_ep, []).append(line)

    for ep in sorted(want):
        block = buf.get(ep)
        if not block:
            print(f"\n=== 第{ep}集：未找到 ===\n")
            continue
        print("\n" + "=" * 70)
        print(f"第{ep}集")
        print("=" * 70)
        for line in block:
            print(line)


if __name__ == "__main__":
    main()
