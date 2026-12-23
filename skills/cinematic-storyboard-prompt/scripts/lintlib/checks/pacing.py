# -*- coding: utf-8 -*-
"""单镜节奏：速度词与实际时长必须对得上（模型按词理解、剪辑按时长执行）。"""
from _shared import speed_limit


def check(lines, units, args, rep):
    # 11d 情绪字段的两件事：有没有阶段、速度词跟时长对不对得上。
    # 这两条决定「节奏走向」到底有没有被写进去——单镜都对、集起来没有曲线，
    # 等于没做节奏设计（详见 references/emotion-and-music.md）。
    # 阶段只对**九字段投喂稿**查：八字段是存量工作稿，强行补会造 4000 条噪音。
    for u in units:
        for sh in u["shots"]:
            emo = (sh.get("emo") or "").strip()
            if not emo:
                continue
            # 速度词 vs 时长
            parts = [x.strip() for x in emo.split("/")]
            spd = parts[1].split("（")[0].split("(")[0].strip() if len(parts) > 1 else ""
            lim = speed_limit(spd)
            dur = sh.get("dur")
            if lim and isinstance(dur, (int, float)) and dur > 0:
                if not (lim[0] <= dur <= lim[1]):
                    rep.w("W-22",
                          f"单元{u['no']:02d} 镜头{sh['n']}：写「{spd}」，时长却是 {dur}s"
                          f"（该档应为 {lim[0]}–{lim[1]}s）——"
                          f"模型按速度词理解节奏，剪辑按时长执行，两个指令打架",
                          unit=u["no"], shot=sh["n"], line=sh["line"], key=spd)
    # 11k 台词时长：有声必有长，长则必拆（W-23）
    # 规则来源：用户 2026-11-09 定——默认台词语速按 5 字/秒（字数÷5 秒），现行放宽到
    # 字数÷4 秒为默认时长；单句超 5 秒必须拆成多镜，用对话、反应镜或场景镜冲淡枯燥。
    # 2026-11-14 主理人裁决（自 short-drama-director 语速实测修正吸收）：判定改双档——
    # 正常 4 字/秒、快念 6 字/秒（其用户实测：真人快念 5.5~6 字/秒是短剧常态而非极限）。
    # 2026-12-23 主理人裁决（香蕉包对拍 F8「f8允许宽一点」）：双档整体放宽——
    # 正常 5 字/秒、快念 6.5 字/秒（对齐 dialogue-and-offscreen.md §九四档的上两档，
    # 实测中位 4.00 仍在安全区）。口径不变：闸门通用保守照报；连快念都塞不下才是
    # 必须修（拆镜/压词），正常塞不下而快念可容只是提示（写明快念语气即可）。
    # 为什么要 lint：这条原来只写在 一致性锚点.md 第四节靠人守，机器一条规则都没有。
    # 实测第20集补回丢失台词后，镜头18/57 由「无台词纯画面镜(1.5s)」变成有台词镜，
    # 8 字该要 2.0s 却仍是 1.5s，而 W-19 计数反而从 12 降到 9——指标全变好、缺口被静默放行。
    import re as _re
    for u in units:
        for sh in u["shots"]:
            sound = sh.get("sound") or ""
            if "完整台词" not in sound:
                continue
            m = _re.search(r"完整台词[^：:]*[：:]\s*[“\"]([^”\"]*)[”\"]", sound)
            if not m:
                continue
            words = len(_re.sub(r"[\s，。！？、；：…—·（）()\-\[\]【】《》\"\"‘’“”]", "", m.group(1)))
            if words <= 0:
                continue
            need5 = words / 5.0        # 正常语速 5 字/秒（通用闸门口径，2026-12-23 裁决）
            need65 = words / 6.5       # 快念语速 6.5 字/秒（判定上限，2026-12-23 裁决）
            dur = sh.get("dur")
            if not isinstance(dur, (int, float)) or dur <= 0:
                continue
            if words > 32 or dur + 1e-6 < need65:
                # 真念不完：连快念 6.5 字/秒都塞不进本镜，或连快念都超 5 秒（6.5×5≈32 字）。
                why = (f"已超 5 秒上限（快念口径 6.5 字/秒 × 5 秒 ≈ 32 字）" if words > 32
                       else f"现时长 {dur:g}s")
                rep.w("W-23",
                      f"单元{u['no']:02d} 镜头{sh['n']}：这句台词 {words} 字，按快念 6.5 字/秒需 {need65:.1f}s，{why}——"
                      f"连快念都念不完，必须拆成多镜完成（补对话、反应镜或场景镜过渡）或压缩台词，"
                      f"一镜硬念口型必对不上",
                      unit=u["no"], shot=sh["n"], line=sh["line"], key="长台词")
            elif dur + 1e-6 < need5 or words > 25:
                # 正常口径塞不下／按正常超 5 秒，但快念可容——闸门仍报（通用保守），消息给快念出口。
                cap = "、按正常口径已超 5 秒" if words > 25 else ""
                rep.w("W-23",
                      f"单元{u['no']:02d} 镜头{sh['n']}：这句台词 {words} 字，按正常 5 字/秒需 {need5:.1f}s{cap}，"
                      f"现时长 {dur:g}s；快念 6.5 字/秒可容（{need65:.1f}s）——"
                      f"要么把语气写明快念（急促/连珠/抢话，见 dialogue-and-offscreen.md §九），"
                      f"要么补时长/拆镜",
                      unit=u["no"], shot=sh["n"], line=sh["line"], key="台词超时")

    # 阶段标注不在 lint 里查。判据的性质决定的：阶段是**段落级设计**
    # （起承转合落在场/单元上），不是单镜合规项。放在这里会破坏九字段
    # golden 的字节契约，而且指错了位置——该标在单元头，不是每镜。
    # 由 emotion_curve.py 的 E-07 按集检查。见 references/emotion-and-music.md。
