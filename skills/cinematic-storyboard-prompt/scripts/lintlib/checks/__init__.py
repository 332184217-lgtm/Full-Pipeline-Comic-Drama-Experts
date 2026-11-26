# -*- coding: utf-8 -*-
"""run_checks 编排层。

**调用顺序就是报告顺序。** golden 样本（tests/golden/ep8_v2.2.lint.txt）是
逐字节比对的，调换任意两个 check 的先后都会让它红——这是有意的：
报告顺序变了，人看的顺序就变了，这属于契约变更，不该顺手发生。
"""
from . import (cut, dialogue, field, format, gap, metadata, motion, pacing, physiology, redundancy,
               sequence, setup, size, structure, timecode, visibility, wording)


def run_checks(lines, units, args, rep):
    alln = [sh["n"] for u in units for sh in u["shots"]]
    rep.units, rep.alln = units, alln

    if not args.scenes:
        rep.coverage.append(("P-07", "未传 --scenes，不做跨场检测"))

    structure.check(lines, units, args, rep)     # 0~3 结构与时轴 + 4 跨场
    wording.check(lines, units, args, rep)       # 5~9 词表
    timecode.check(lines, units, args, rep)      # 10 时间写法
    redundancy.check(lines, units, args, rep)    # 11a~11c 字段间冗余
    pacing.check(lines, units, args, rep)        # W-22 速度词 vs 时长
    visibility.check(lines, units, args, rep)    # 11e / 11f 画不出来的东西
    metadata.check(lines, units, args, rep)      # 11g 元数据 + W-14 模板句
    dialogue.check(lines, units, args, rep)      # P-09 / W-19 / W-20
    gap.check(lines, units, args, rep)           # P-10 / W-21
    format.check(lines, units, args, rep)        # P-11 / W-24~W-27 交付格式契约

    # 新增的四条排在最后：报告顺序＝调用顺序，把它们插在中间会让既有报告的
    # 条目位置整体后移，历史报告与 golden 都没法逐行对照（见本文件开头）。
    size.check(lines, units, args, rep)          # W-31 画面内容超长
    sequence.check(lines, units, args, rep)      # W-32 同景别连串
    field.check(lines, units, args, rep)         # W-37 焦点写成参数说明
    physiology.check(lines, units, args, rep)    # W-39 眼部毒词（r34 实装）
    setup.check(lines, units, args, rep)         # W-40 同 setup 连切（r36 实装）
    cut.check(lines, units, args, rep)           # W-41 落差节律（r95 实装）
    motion.check(lines, units, args, rep)        # W-43 固定镜头占比（r99 实装）

    # 12) 参考图汇总
    allrefs = set()
    for u in units:
        allrefs |= u["refs"]
    rep.allrefs = allrefs
    return rep
