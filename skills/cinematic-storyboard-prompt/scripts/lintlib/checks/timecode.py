# -*- coding: utf-8 -*-
"""时间写法：秒数直写 + 0.5 秒步长。"""
from ..spec import STEP


def check(lines, units, args, rep):
    # 10) 时间写法：秒数直写 + 0.5 秒步长
    ms_fmt = [(u["no"], sh["n"]) for u in units for sh in u["shots"] if not sh["plain"]]
    if ms_fmt:
        rep.w("W-09",
              "时间轴用了分秒格式（本库要求秒数直写，如 [0-1.5]）："
              + "、".join(f"单元{u:02d} 镜头{n}" for u, n in ms_fmt[:6])
              + ("…" if len(ms_fmt) > 6 else ""),
              hits=len(ms_fmt))
    # 时长本身是否落在 0.5 步长上（根因）与边界是否落在网格上（症状，会级联）
    off_dur, off_bnd = [], []
    for u in units:
        for sh in u["shots"]:
            # 八字段把时长写在情绪行括号里，那是口型物理量 ceil(字数÷5)，不是排期量。
            # 强行拉到 0.5 网格会让 791 个镜头平均多 0.3s、全剧多出约 4 分钟，而口型不会因此变准。
            # 见 docs/adr/ADR-001-storyboard-rule-conflicts.md 冲突 #8
            if sh.get("dur_emo"):
                continue
            if sh["dur"] is not None and abs(sh["dur"] / STEP - round(sh["dur"] / STEP)) > 1e-6:
                off_dur.append((u["no"], sh["n"], float(sh["dur"])))
            for v in (sh["start"], sh["end"]):
                if abs(v / STEP - round(v / STEP)) > 1e-6:
                    off_bnd.append(f"单元{u['no']:02d} 镜头{sh['n']}={v:g}s")
    if off_dur:
        shown = "、".join(f"单元{u:02d} 镜头{n}={v:g}s" for u, n, v in off_dur[:8])
        rep.w("W-10",
              f"镜头时长不在 {STEP:g} 秒步长上（本库要求）：{shown}"
              + ("…" if len(off_dur) > 8 else "")
              + f"——这些时长会把后面所有时间边界连带推离网格（本题受影响边界 {len(off_bnd)} 处）；"
                f"先改时长，边界会自动归位",
              hits=len(off_dur))
    elif off_bnd:
        rep.w("W-10",
              f"时间边界不是 {STEP:g} 秒的整数倍（本库要求 {STEP:g} 秒步长）："
              + "、".join(off_bnd[:8]) + ("…" if len(off_bnd) > 8 else ""),
              hits=len(off_bnd))
