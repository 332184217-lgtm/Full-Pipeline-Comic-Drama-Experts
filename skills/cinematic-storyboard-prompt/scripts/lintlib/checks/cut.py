# -*- coding: utf-8 -*-
"""刀口层：落差节律（W-41 / shot-grammar.md §十八 S-03）。

判据原文（§十八 S-03）：
    每 3 段内至少一次 ≥2 级景别落差（级差口径同 §一 五式：远景/全景/中景/近景/特写）。

## 为什么是「每 3 段」

观众看的是**变化**。三个镜头连排，如果景别只在中景/中近景/近景之间横向挪一级，
画面在动、机位也在动，但**画框的松紧没变**——观感就是「一直在同一个距离上看」。
§二管的是同档重复（一档四连），本条管的是**邻档平铺**（四档之间每步只差一级），
两者互补：一条抓「没换」，一条抓「换了跟没换一样」。

## 判法（不是逐窗口报，而是收集「平原」）

把一场内的镜头按序排开，取相邻两镜的景别级差。级差 ≥2 的地方是「一次落差」，
它把序列切开；两处落差之间那段**级差全程 ≤1** 的连续镜头叫一段「平原」。
平原长度 ≥3 就违反「每 3 段内至少一次 ≥2 级落差」。

为什么不按滑动窗口（每 3 镜一窗）报：同一片平原会被报 ⌈n-2⌉ 次，
人看到的是一堆重复条目，不是「哪一段平」。平原只报一次，长度写进消息里。

## 条件与豁免

1. **景别缺失不判**：tier() 认不出（主观/过肩/航拍/空值）的镜**不进序列**，
   相邻关系按剩下的镜重算。缺得多就说缺得多（覆盖声明），不硬猜。
2. **跨场不判**：一场的收尾与下一场的起手是两次独立选择，segments() 已按场切段。
3. **单镜/双镜场不判**：平原长度本来就不足 3。
4. 判据没有「刻意跳切」豁免——本条罚的是**落差不够**，跳切是落差过大（§十五 那条管
   >3 级），两件事。把跳切声明搬来免这条，等于允许全场平铺。
5. **正反打对切免报**：若平原内每一刀都换了主体（A／B／A／B，焦点字段可判），
   观众每镜都拿到一张新脸，距离虽没变但信息在变——与 W-32 同一条理由。
   实测 40 集里这类只占 12/449，免掉不影响召回。

## 不做的事

- 不判「落差方向对不对」（该收还是该放是叙事问题）；
- 不判「落差有没有动机」（建立→揭示之外还有大量合法跳变）；
- 不统计平原里换没换主体——换主体不改变「画框松紧没变」这个观感事实。
"""
from ..conditions import TIER_NAME, subjects, tier
from ..parser import collect_names
from .sequence import segments


def check(lines, units, args, rep):
    segs, mode = segments(units, lines, args)

    # 缺景别的镜不进序列。缺得多时口径要说出来，否则「0 命中」分不清是干净还是没判。
    total = sum(len(seg) for seg in segs)
    missing = 0
    alternating = 0
    names = collect_names(lines)

    for seg in segs:
        seq = []
        for u, sh in seg:
            t = tier(sh.get("size"))
            if t is None:
                missing += 1
                continue
            seq.append((u, sh, t, subjects(sh, names)[0]))

        i = 0
        while i < len(seq):
            j = i
            while j + 1 < len(seq) and abs(seq[j + 1][2] - seq[j][2]) < 2:
                j += 1
            n = j - i + 1
            subs = [seq[k][3] for k in range(i, j + 1)]
            pure_cut = all(a and b and a != b for a, b in zip(subs, subs[1:])) if n >= 2 else False
            if n >= 3 and pure_cut:
                alternating += 1
            elif n >= 3:
                a, b = seq[i][1]["n"], seq[j][1]["n"]
                u0, u1 = seq[i][0]["no"], seq[j][0]["no"]
                where = (f"单元{u0:02d}" if u0 == u1 else f"单元{u0:02d}–{u1:02d}")
                names = "→".join(TIER_NAME.get(seq[k][2], "?") for k in range(i, j + 1))
                span = max(seq[k][2] for k in range(i, j + 1)) - min(seq[k][2] for k in range(i, j + 1))
                rep.w("W-41",
                      f"{where} 镜头{a}–{b}：连续 {n} 个镜头景别 {names}"
                      f"（总跨度 {span} 级，无一步 ≥2 级）"
                      f"——画框松紧没变，观众只觉得在原地看；"
                      f"在这段里插一个 ≥2 级的落差（全景切近景／近景切全景），"
                      f"或把这几个镜合并成一镜再重新分切",
                      unit=u0, shot=a, line=seq[i][1].get("line"),
                      key=f"plain{n}")
            i = j + 1

    if alternating:
        rep.coverage.append(
            ("W-41", f"其中 {alternating} 段是正反打对切（每一刀都换了主体）已免报"
                     f"——距离没变但观众每镜都拿到新面孔，与 W-32 同一条理由", False))
    if missing:
        rep.coverage.append(
            ("W-41", f"有 {missing}/{total} 镜没有可识别的景别（主观/过肩/航拍/空缺）"
                     f"——这些镜不参与级差计算，相邻关系按其余镜重算，命中的平原可能比实际短",
                     missing * 2 >= total))
    if mode == "unit-only":
        rep.coverage.append(
            ("W-41", "跨单元的平原未统计（既没有场号也没有场头行）——按单元各自成段，"
                     "两个单元接缝处的平铺不会被告警，结果偏少", True))