# -*- coding: utf-8 -*-
"""篇幅层：画面内容写太长，模型读不到后半截。

为什么单独一族：`P-04`/`P-08` 管的是「多少镜、多少秒」，管不到「一格写多满」。
一镜的画面内容写到 160 字时，多出来的是**修饰**而不是**信息**——模型按前几句
建场景，后面的句子只稀释权重。真实症状是「写得越细，出来越不像」。
"""
import re

# 阈值来源：`references/delivery-format-v2.md` §5——原定 80 字，实测中位就到
# 81–92（50–69% 超限），于是改判到 **约 120 字，超出优先拆镜**，拆不动再用
# `> 镜头 N 补充：`。九字段稿实测 P99=123、max=163（4325 镜），120 正好是
# 「明显过长」而不是「正常长度」——所以两种格式共用同一阈值，不做双标准。
LIMIT = 120

# 聚合器给画面描述加的「原文：……｜」前缀是**对照物**，不是本镜的提示词，
# 算进字数会把每一镜都推过线（ADR-001 冲突 #9 的已知债）。
SRC_PREFIX_RE = re.compile(r"^原文[:：].*?[｜|]")


def check(lines, units, args, rep):
    for u in units:
        for sh in u["shots"]:
            body = (sh.get("body") or "").strip()
            body = SRC_PREFIX_RE.sub("", body)
            n = len(re.sub(r"\s", "", body))
            if n <= LIMIT:
                continue
            rep.w("W-31",
                  f"单元{u['no']:02d} 镜头{sh['n']}：画面内容 {n} 字，超过 {LIMIT} 字"
                  f"——超出部分多半是修饰不是信息，模型只按前几句建场景；"
                  f"先把可拆的下一个动作拆成独立镜头，拆不动再用「> 镜头 {sh['n']} 补充：」挂到镜后",
                  unit=u["no"], shot=sh["n"], line=sh.get("line"), key="long-body")
