# -*- coding: utf-8 -*-
"""原文缺口：清单与标注双向对齐（列了没标 = 没改；标了没列 = 凭空加戏）。"""
import re

from ..parser import shot_of


def check(lines, units, args, rep):
    # 11k 原文缺口：清单与标注双向对齐（P-10 / W-21）
    # 清单是「审原文查出来的问题」，标注是「这一镜怎么补的」。两者必须一一对应：
    # 列了没标 = 问题没落地（等于只是知道了却没改）；标了没列 = 补法没有依据（凭空加的戏）。
    # 编号：L-xx 来自 audit_source_logic.py 机检，M-xx 是人工读稿发现、脚本判不了的。
    GAP_HDR = re.compile(r"^\|\s*((?:L|M)-\d{2})\s*[|｜]")
    GAP_MARK = re.compile(r"^原文缺口\s*[：:]\s*((?:L|M)-\d{2})\s*[｜|]")
    listed = {}
    for i, l in enumerate(lines, 1):
        m = GAP_HDR.match(l.strip())
        if m:
            listed.setdefault(m.group(1), i)
    marked = {}
    for u in units:
        for i, l in enumerate(u["text"], u["line"]):
            m = GAP_MARK.match(l.strip())
            if m:
                marked.setdefault(m.group(1), []).append(shot_of(u, i))
    for k in sorted(listed):
        if k not in marked:
            rep.p("P-10",
                  f"L{listed[k]}：缺口清单列了 {k}，正文里没有任何「原文缺口：{k}｜…」标注"
                  f"——问题记下来了但没落到画面里",
                  line=listed[k], key=f"{k}:missing")
    for k in sorted(marked):
        if k not in listed:
            rep.w("W-21",
                  f"正文标了「原文缺口：{k}」但本集缺口清单里没有这一项"
                  f"（镜头 {marked[k][:4]}）——补法没有依据，或忘了登记",
                  shot=marked[k][0], key=f"{k}:extra")
