# -*- coding: utf-8 -*-
"""台词三层：说话人必须是本场角色、声明承载就得给台词、台词不进画面描述。"""
import re

from ..patterns import (DLG_SPK_RE, DLG_CARRIER, DLG_IN_DESC, KINSHIP_OPEN_RE,
                        SPK_EMO_TAIL, DLG_QUOTE_RE, DLG_BODY_QUOTE_RE, SENT_SPLIT_RE)
from ..parser import collect_names, match_name, shot_of


def check(lines, units, args, rep):
    # 11h 台词说话人必须是本场角色（P-09）
    # 实测 24 处写成「完整台词 低喝（直述）」「完整台词 冷笑（直述）」——
    # 表演提示占了说话人的位置，模型读到这行不知道谁开口，只能猜。
    names = collect_names(lines)
    if names:
        for u in units:
            for i, l in enumerate(u["text"], u["line"]):
                st = l.strip()
                if not st.startswith(("音效", "声音设计")):
                    continue
                for spk, kind in DLG_SPK_RE.findall(st):
                    if match_name(spk, names) is not None:
                        continue
                    rep.p("P-09",
                          f"单元{u['no']:02d} L{i}：台词说话人写成「{spk}」（表演提示），"
                          f"不是角色名——模型不知道这句谁开口。改成「角色名（{kind}）」",
                          unit=u["no"], shot=shot_of(u, i), line=i,
                          key=f"{spk}（{kind}）")

    # 11i 声明「以口型承载这句台词」却没有「完整台词」（W-19）
    # 第26集 26-1 Shot 9 就是这样：画面写「以口型…承载这句台词」，音效里一个字都没有。
    for u in units:
        for sh in u["shots"]:
            body = sh.get("body") or ""
            sound = sh.get("sound") or ""
            if any(w in body for w in DLG_CARRIER) and "完整台词" not in sound:
                rep.w("W-19",
                      f"单元{u['no']:02d} 镜头{sh['n']}：画面写了「以口型承载台词」，"
                      f"音效里却没有「完整台词」——这句台词在使用时就丢了",
                      unit=u["no"], shot=sh["n"], line=sh["line"], key="台词丢失")

    # 11j 画面描述里夹带台词（W-20）
    # 豁免：聚合器为了保留对照，会给画面描述加「原文：……｜」前缀，里面本来就有台词。
    # 那是已知债（ADR-001 冲突 #9「未解决」），不算本稿的错，否则 40 集 560 条噪音淹没真问题。
    for u in units:
        for sh in u["shots"]:
            body = sh.get("body") or ""
            bar = body.find("｜") if body.startswith("原文：") else -1
            for m in DLG_IN_DESC.finditer(body):
                if 0 <= bar and m.start() < bar:
                    continue
                rep.w("W-20",
                      f"单元{u['no']:02d} 镜头{sh['n']}：画面描述里夹带台词「{m.group(0)}」"
                      f"——画面层只写可见物，台词移到音效，否则生图会把字画进画面",
                      unit=u["no"], shot=sh["n"], line=sh["line"], key=m.group(0))

    # 11k 台词开口叫称谓（W-33）
    # 判据：舟桥和郎 48 讲——称呼只用于加强语气，不能拿它给观众交代关系，
    # 否则一问一答就变成访谈（「妈，您去哪儿」「爸，您别管」）。
    # 古装里「大人，」「师父，」本身自然，所以只做**提示**：报出来让人看一眼
    # 这句到底是「加强语气」还是「信息硬塞」。宁可报三条让人划掉，也不漏掉硬塞。
    for u in units:
        for sh in u["shots"]:
            sound = sh.get("sound") or ""
            for mm in KINSHIP_OPEN_RE.finditer(sound):
                rep.w("W-33",
                      f"单元{u['no']:02d} 镜头{sh['n']}：台词开口叫称谓「{mm.group(1)}，」"
                      f"——若只是交代关系或引出话题就删掉，让台词直接从内容切入；"
                      f"只有真要加重语气（争执、恳求、身份对撞）时才留",
                      unit=u["no"], shot=sh["n"], line=sh.get("line"),
                      key=f"称谓:{mm.group(1)}")

    # 11l 说话人粘了表演词（W-35）
    # 写法 `完整台词 沈照喝道（直述）："…"`——角色名后面粘了「喝道」。
    # P-09 抓不到它：`沈照喝道` 模糊匹配得上本场角色池，于是放行；但下游按说话人
    # 名字分发发音色时，「沈照喝道」就是个新名字，会多配一个音色。
    # **只报表演词**（吼/喝/惨叫/回答…），不报「X 道/X 问」——后者是剧本传统简写，
    # 实测 228 处全是合法用法，报进去就把真问题淹了。
    if names:
        for u in units:
            for i, l in enumerate(u["text"], u["line"]):
                st = l.strip()
                if not st.startswith(("音效", "声音设计")):
                    continue
                for spk, kind in DLG_SPK_RE.findall(st):
                    c = match_name(spk, names)
                    if not c or c == spk or c not in spk or len(spk) <= len(c):
                        continue
                    tail = spk.replace(c, "", 1)
                    if not any(e in tail for e in SPK_EMO_TAIL):
                        continue
                    rep.w("W-35",
                          f"单元{u['no']:02d} 镜头{shot_of(u, i)}：说话人写成「{spk}」"
                          f"——角色名后面粘了表演词「{tail}」。表演写在括号里，"
                          f"角色名只留「{c}」，否则下游按名分配发音色会多出一个人",
                          unit=u["no"], shot=shot_of(u, i), line=i, key=f"spk:{tail}")

    # 11m 单镜台词句数 >2（W-42，r97 实装；判据 shot-grammar.md §九「一镜对白 ≤2 句」）
    # W-23 管「字数念不完」，这条管「一镜塞了几句」：两句压进一镜，生成时只有一张嘴
    # 在动，观众分不清哪句是哪句。九字段稿台词在音效层（完整台词 … ："…"），
    # v2.2 稿台词在画面描述层（角色（方式）："…"）——两种版面都数。
    dlg_shots = 0
    for u in units:
        for sh in u["shots"]:
            sound = sh.get("sound") or ""
            body = sh.get("body") or ""
            quotes = DLG_QUOTE_RE.findall(sound)
            if not quotes:
                quotes = DLG_BODY_QUOTE_RE.findall(body)
            if not quotes:
                continue
            dlg_shots += 1
            n = 0
            for q in quotes:
                for seg in SENT_SPLIT_RE.split(q):
                    if re.search(r"[\u4e00-\u9fa5]", seg):
                        n += 1
            if n <= 2:
                continue
            first = "".join(quotes).strip()
            if len(first) > 24:
                first = first[:24] + "…"
            rep.w("W-42",
                  f"单元{u['no']:02d} 镜头{sh['n']}：这一镜台词 {n} 句（{first}）"
                  f"——一镜超过 2 句，生成时会被压成一个口型；拆成两镜，"
                  f"或删掉只为交代信息的句子（连发问句用反应镜隔开）",
                  unit=u["no"], shot=sh["n"], line=sh.get("line"), key=f"句数{n}")
    if dlg_shots == 0:
        rep.coverage.append(("W-42", "本稿未见台词行（九字段「完整台词」或 v2.2 画面描述里的 角色（方式）：…），单镜台词句数未统计"))
