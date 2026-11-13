# -*- coding: utf-8 -*-
"""可见性：抽象词/心理描写、画外因果——都是模型画不出来的东西。"""
from ..patterns import ABSTRACT_WORDS, DESC_RE
from ..parser import shot_of


def check(lines, units, args, rep):
    # 11e 画面描述里出现抽象词 / 心理描写（模型画不出来，要转成可见动作）
    for u in units:
        for i, l in enumerate(u["text"], u["line"]):
            if not DESC_RE.match(l.strip()):
                continue
            # 「掌心里」「眉心中间」是身体部位，不是心理描写——先剔掉再匹配，
            # 否则「心里」「心中」会把它们全抓出来（实测占该类 4/5）。
            probe = l.replace("掌心", "").replace("眉心", "").replace("中心", "")
            for w in ABSTRACT_WORDS:
                if w in probe:
                    rep.w("W-15",
                          f"单元{u['no']:02d} L{i}：画面描述里出现抽象词「{w}」"
                          f"——模型画不出来，转成可见动作",
                          unit=u["no"], shot=shot_of(u, i), line=i, key=w)
    # 11f 画面描述出现画外因果（写了画面里看不到的：不在画面的目标、心理状态、因果推理、没做什么）
    OFFSCREEN_TRIGGERS = [
        # 不在画面里的目标/地点
        "朝破庙", "逃向", "奔向", "跃向", "扑向", "躲进", "冲进",
        # 心理状态 / 意图
        "紧追不舍", "等待指令", "蓄势待发",
        # 描述"没做什么"
        "没有继续", "没有出手",
        # 因果词
        "顺势",
    ]
    for u in units:
        for i, l in enumerate(u["text"], u["line"]):
            st = l.strip()
            # 跳过修订说明区域
            if st.startswith("**v") or st.startswith("- 镜头") or st.startswith("| "):
                continue
            if not DESC_RE.match(st):
                continue
            for w in OFFSCREEN_TRIGGERS:
                if w in l:
                    rep.w("W-16",
                          f"单元{u['no']:02d} L{i}：画面描述里出现画外因果「{w}」"
                          f"——只写当下画面可见的动作/物品/表情，不写画面里看不到的目标/意图/因果",
                          unit=u["no"], shot=shot_of(u, i), line=i, key=w)
