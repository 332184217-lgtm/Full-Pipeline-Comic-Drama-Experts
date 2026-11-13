# -*- coding: utf-8 -*-
"""词表层：时代错位、外观重述、绝对化、群像人数、英文残留。"""
import re
from collections import Counter

from ..patterns import ANACHRONISM, APPEARANCE_WORDS, ABSOLUTE_WORDS, GROUP_RE, LATIN_RE, LATIN_ALLOW, DESC_RE, SHOT_RE
from ..parser import shot_of


def check(lines, units, args, rep):
    # 5) 时代错位词
    bad = ANACHRONISM.get(args.era, [])
    if bad:
        for u in units:
            for i, l in enumerate(u["text"], u["line"]):
                for w in bad:
                    if w in l and "不出现任何现代物件" not in l and "禁用" not in l:
                        rep.w("W-04",
                              f"单元{u['no']:02d} L{i}：出现「{w}」（{args.era}题材可能穿帮，确认是否为禁用清单里的列举）",
                              unit=u["no"], shot=shot_of(u, i), line=i, key=w)

    # 6) 外观重述（只看画面描述：字段块的「画面描述：」行，或旧时间轴行）
    for u in units:
        for i, l in enumerate(u["text"], u["line"]):
            st = l.strip()
            if not (DESC_RE.match(st) or SHOT_RE.match(st)):
                continue
            for w in APPEARANCE_WORDS:
                if w in l:
                    rep.w("W-05",
                          f"单元{u['no']:02d} L{i}：画面描述里出现「{w}」——多参生视频时外观应交给参考图",
                          unit=u["no"], shot=shot_of(u, i), line=i, key=w)

    # 7) 绝对化表述
    for u in units:
        for i, l in enumerate(u["text"], u["line"]):
            for w in ABSOLUTE_WORDS:
                if w in l:
                    rep.w("W-06", f"单元{u['no']:02d} L{i}：出现绝对化表述「{w}」——确认与场景图光源是否一致",
                          unit=u["no"], shot=shot_of(u, i), line=i, key=w)

    # 8) 群像人数一致性（同一主体的人数字不能变）
    whole = "\n".join(l for u in units for l in u["text"])
    # 前文若有"另一/两人一/两人中间/中间那/其中一"，这些是合法用法，跳过
    groups = {}
    for m in GROUP_RE.finditer(whole):
        num, noun = m.group(1), (m.group(2) or "群像")
        prev = whole[max(0, m.start() - 3):m.start()]
        if any(k in prev for k in ["另", "两人一", "两人中", "中间那", "其中"]):
            continue
        groups.setdefault(noun, Counter())[num] += 1
    for noun, c in groups.items():
        nums = [n for n in c if n not in ("一", "两")]
        if len(set(nums)) > 1:
            rep.w("W-07", f"「{noun}」的人数字不统一：" + "、".join(f"{k}×{v}" for k, v in sorted(c.items())),
                  key=noun, hits=sum(c.values()))

    # 9) 英文残留（本库要求提示词全中文；产品名/单位/扩展名在白名单里）
    if args.lang == "zh":
        found = {}
        for u in units:
            for i, l in enumerate(u["text"], u["line"]):
                # 字段名本身可能是中英对照（「景别 / 视角 / 构图 (Shot / Angle / Composition)：」），
                # 只查冒号后面的字段值，否则每条都会被自己的标签误报
                core = l.split("：", 1)[-1] if "：" in l else l
                # 八字段镜号「镜头编号 (Shot No.)：Shot 12」里的 Shot 是格式记号，不是正文英文。
                # 放行格式记号 ≠ 放行正文英文：正文写 tracking shot 照样报。
                # 见 docs/adr/ADR-001-storyboard-rule-conflicts.md 冲突 #7
                if re.fullmatch(r"\s*Shot\s+\d+\s*", core):
                    continue
                for w in LATIN_RE.findall(core):
                    if w.lower() in LATIN_ALLOW:
                        continue
                    found.setdefault(w, f"L{i}")
        if found:
            rep.w("W-08",
                  "英文残留（本库要求全中文，仅允许产品名/单位/文件扩展名）："
                  + "、".join(f"{w}（{loc}）" for w, loc in sorted(found.items())),
                  key="、".join(sorted(found)), hits=len(found))
