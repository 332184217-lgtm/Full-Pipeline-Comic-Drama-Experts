# -*- coding: utf-8 -*-
"""元数据与模板句：@图编号进画面字段、解释性话术、同句跨单元原样重复。"""
import re

from ..parser import shot_of


def check(lines, units, args, rep):
    # 11g 单元正文里出现 AI 读不到的元数据 / 重复约束（全局：时长/画幅/帧率、参考图约束句）
    # **参考行是例外**：九字段契约规定参考行写成 `@图1 = 陆霜白｜…`，
    # 资产索引（ADR-002）就是靠这个格式反查文件的。禁掉它等于把映射链切断。
    # 要禁的是「画面描述里写 @图1」——那是给模型看的，它只认名字。
    META_RE = re.compile(r"@图\d+")
    REPEATED_REF_CONSTRAINTS = ["外观一律", "参考图为准", "全程不变"]
    EXPLANATORY_PHRASES = [
        # 「露出来」不算——「眼白露出来」「木茬露在外面」是可见描述。
        # 只有「第一次露出来」那种是元数据（在讲结构）。
        "做铺垫", "留出动机", "为镜头", "为整场", "第一次露出来",
        "本镜把", "意味着", "解释", "不是", "而是", "升级为",
    ]
    for u in units:
        for i, l in enumerate(u["text"], u["line"]):
            st = l.strip()
            # 跳过修订说明区域
            if st.startswith("**v") or st.startswith("- 镜头") or st.startswith("| "):
                continue
            # 只在**投喂给模型**的字段里查 @图N。参考行是上传清单（必须有编号），
            # 修订说明/待确认区是写给人看的（会大量引用编号），都不该报。
            if (META_RE.search(st)
                    and st.startswith(("画面描述：", "运镜提示：", "焦点：", "音效："))):
                rep.w("W-17", f"单元{u['no']:02d} L{i}：画面字段出现 @图编号「{st[:50]}…」"
                              f"——模型读不懂 @图N，只认角色名/场景名；"
                              f"编号只写在参考行与资产表里",
                      unit=u["no"], shot=shot_of(u, i), line=i, key="a:" + st[:20])
            if st.startswith("参考"):
                for w in REPEATED_REF_CONSTRAINTS:
                    if w in st:
                        rep.w("W-17", f"单元{u['no']:02d} L{i}：参考行重复约束「{w}」"
                                      f"——约束头已有的规则不要在单元里反复写，只保留角色名/场景名",
                              unit=u["no"], shot=shot_of(u, i), line=i, key="b:" + w)
            if st.startswith("全局："):
                rep.w("W-17", f"单元{u['no']:02d} L{i}：出现生产参数行「{st[:50]}…」"
                              f"——时长/画幅/帧率放单元标题，不写进正文",
                      unit=u["no"], shot=shot_of(u, i), line=i, key="c:全局")
            # 只管**投喂给模型**的三格。衔接逻辑是写给人看的说明字段，
            # 「不是追不上，是不敢」正是它该说的话——管它等于把说明书也禁了。
            if st.startswith(("画面描述：", "运镜提示：", "焦点：")):
                for w in EXPLANATORY_PHRASES:
                    if w in st:
                        rep.w("W-17", f"单元{u['no']:02d} L{i}：提示词字段里出现解释性话术「{w}」"
                                      f"——提示词只写可见承接/画面动作；解释放修订说明或审查备注",
                              unit=u["no"], shot=shot_of(u, i), line=i, key="d:" + w)
    # 11d 同一句（≥18 字）在多个单元原样重复 → 模板句等于没写
    dup = {}
    for u in units:
        for i, l in enumerate(u["text"], u["line"]):
            t = l.strip()
            if len(t) < 18 or t.startswith(("#", "|", ">", "-")):
                continue
            # 段落头的固定行天然会跨段重复（同一场的人物、场景、关键物），
            # 把它们当模板句报，等于逼人把「人物：沈照」写成六种说法。
            # 「角色瞬间」不在豁免内——那一段该是这一节戏独有的，抄了才是真问题。
            if t.startswith(("光环境", "承接", "参考", "全局",
                             "▸ 叙事定位", "▸ 场景", "▸ 人物", "▸ 参考", "▸ 关键物")):
                continue
            dup.setdefault(t, []).append((u["no"], shot_of(u, i), i))
    for t, occ in sorted(dup.items(), key=lambda kv: -len(kv[1])):
        if len(occ) < 2:
            continue
        us = sorted({o[0] for o in occ})
        rep.w("W-14",
              f"同一句在 {len(occ)} 处原样重复（单元{','.join(str(x) for x in us)}）：{t[:44]}…"
              f"——模板句等于没写，改成这一镜特有的",
              unit=us[0], shot=occ[0][1], line=occ[0][2], key=t, hits=len(occ))
