# -*- coding: utf-8 -*-
"""生理层：眼部毒词（W-39）。

为什么单独一族：`W-15` 管抽象词（画不出来的心理）、`W-16` 管画外因果，都是「文字指不到画面」。
眼部毒词是另一类——**文字指得到，但指错了渲染**：「眼眶泛红」要求模型画「眼球表面湿润/反光/
整体泛红」，视频模型只会给整体充血或高光，出片就是红眼圈或玻璃眼。稿面上读着挺对，
只有片子出来才知道穿帮，所以只能在稿面上扫。

判据出处 `references/facs-micro-expression.md` §十：
- F-01 十词禁用（词表 `patterns.EYE_POISON`），扫到即改，不看语境；
- F-02 四档替代：L1 忍住 / L2 蓄泪 / L3 落泪 / L4 哭后，必须落到看得见的生理结果；
- F-04 眼红必须有可见成因：熬夜 / 哭过 / 进沙 / 被打 / 充血——只写「眼红」不写成因＝不合格。

**扫描范围只到画面描述**：`关联剧本` 行与原文块是引文，剧本里的「眼眶泛红」是作者原文，
改了就是改戏；要改的是提示词层对它的转写。这与 `source_block` 只挂不并、W-15/W-17 不扫引文
是同一条边界（见 `lintlib/patterns.py` SOURCE_HEAD_RE 注释）。
"""
from ..parser import shot_of
from ..patterns import DESC_RE, EYE_POISON, SHOT_RE

# F-02 的落点：替换必须落到四档之一，不许换同义毒词（泪眼婆娑/眼中含泪）。
HINT = ("改用看得见的生理结果（L1 下眼睑发红／L2 睫毛成束、眨眼后未干／"
        "L3 泪痕线／L4 眼白充血），或把成因写进同段（熬夜、进沙、被打、烟熏）")


def check(lines, units, args, rep):
    for u in units:
        for i, l in enumerate(u["text"], u["line"]):
            st = l.strip()
            m_desc = DESC_RE.match(st)
            m_shot = SHOT_RE.match(st) if not m_desc else None
            if not (m_desc or m_shot):
                continue
            # 八字段老稿把画面写在时间轴行的「镜头N｜」之后，只查这一段，不查行首标签
            body = m_desc.group(1) if m_desc else m_shot.group("body")
            for w in EYE_POISON:
                if w in body:
                    rep.w("W-39",
                          f"单元{u['no']:02d} L{i}：画面描述里出现眼部毒词「{w}」——{HINT}",
                          unit=u["no"], shot=shot_of(u, i), line=i, key=w)
