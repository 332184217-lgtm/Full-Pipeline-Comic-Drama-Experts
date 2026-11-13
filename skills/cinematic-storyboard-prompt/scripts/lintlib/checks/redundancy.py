# -*- coding: utf-8 -*-
"""字段间冗余：参考/固定重复、运镜重复景别、情绪行冗余注解。"""


def check(lines, units, args, rep):
    # 11) 冗余自检（跨层 / 跨字段重复——最容易被忽略的一类）
    # 11a 「参考」与「固定」的 @图 完全相同 → 两行是一回事
    for u in units:
        refs = dict(u.get("ref_lines", []))
        if "参考" in refs and "固定" in refs and refs["参考"] == refs["固定"]:
            rep.w("W-11", f"单元{u['no']:02d}：「参考」与「固定」的 @图 完全相同——合并成一行", unit=u["no"])
    # 11b 「运镜提示」里重复了「景别」
    for u in units:
        for sh in u["shots"]:
            sz, mv = (sh.get("size") or "").strip(), (sh.get("mv") or "")
            if sz and sz in mv:
                rep.w("W-12", f"单元{u['no']:02d} 镜头{sh['n']}：运镜提示里重复了景别「{sz}」",
                      unit=u["no"], shot=sh["n"], line=sh["line"], key=sz)
    # 11c 「情绪&节奏」写了与「时长」重复 / 不改变生成结果的注解
    for u in units:
        for sh in u["shots"]:
            emo = sh.get("emo") or ""
            if sh.get("dur_emo"):
                continue    # 八字段写法时长本来就在情绪行里，不是重复
            if "秒" in emo or "无台词" in emo or "建立镜头" in emo:
                rep.w("W-13",
                      f"单元{u['no']:02d} 镜头{sh['n']}：情绪&节奏里有冗余注解「{emo}」"
                      f"——秒数与「时长」字段重复，镜种注解不改变生成结果",
                      unit=u["no"], shot=sh["n"], line=sh["line"], key=emo)
