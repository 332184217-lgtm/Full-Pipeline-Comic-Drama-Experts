# -*- coding: utf-8 -*-
"""场内装箱：贪心装到 12s + 尾合并 + 二分回退。

装箱边界只认三条：4s 下限、15s 硬上限、12 机位。**动作不切**靠单元内镜头
连续来保证（单元永远取场内一段连续镜头）。
"""
import re

from .spec import FLOOR, HARD, TARGET

# ---------------------------------------------------------------- 装箱

def pack(durs: list[float]) -> tuple[list[list[int]], list[str]]:
    """场内贪心装箱 + 尾合并 + 二分回退。返回 (单元们, 违反说明)。"""
    units: list[list[int]] = []
    cur: list[int] = []
    cur_t = 0.0
    for i, d in enumerate(durs):
        if cur and cur_t + d > TARGET:
            units.append(cur)
            cur, cur_t = [], 0.0
        cur.append(i)
        cur_t += d
    if cur:
        units.append(cur)

    notes: list[str] = []
    # 尾合并 / 二分（unit-aggregation.md 第四节）
    if len(units) >= 2:
        total = lambda u: sum(durs[i] for i in u)  # noqa: E731
        if total(units[-1]) < FLOOR - 1e-6:
            merged = units[-2] + units[-1]
            mt = total(merged)
            if mt <= HARD + 1e-6:
                units[-2] = merged
                units.pop()
                notes.append(f"尾合并：{mt:g}s")
            else:
                acc, cut = 0.0, 0
                for k, i in enumerate(merged):
                    acc += durs[i]
                    if acc >= mt / 2:
                        cut = k + 1
                        break
                a, b = merged[:cut], merged[cut:]
                ta, tb = total(a), total(b)
                if ta >= FLOOR - 1e-6 and tb >= FLOOR - 1e-6 and ta <= HARD + 1e-6 and tb <= HARD + 1e-6:
                    units[-2] = a
                    units[-1] = b
                    notes.append(f"二分：{ta:g}s + {tb:g}s")
                else:
                    units[-2] = merged
                    units.pop()
                    notes.append(f"W-19 无法二分，保留 {mt:g}s")
    return units, notes


def build_units(scenes: list[dict]) -> tuple[list[dict], list[str]]:
    """把场列表变成单元列表。单元：{scene, idxs, shots, dur, notes}"""
    out: list[dict] = []
    all_notes: list[str] = []
    for sc in scenes:
        shots = [s for s in sc["shots"] if s.get("dur")]
        if not shots:
            continue
        units, notes = pack([s["dur"] for s in shots])
        for n in notes:
            all_notes.append(f"场{sc['id']} {n}")
        for u in units:
            out.append({"scene": sc, "shots": [shots[i] for i in u],
                        "dur": round(sum(shots[i]["dur"] for i in u), 2)})
    return out, all_notes


# ---------------------------------------------------------------- 渲染

ENV_WORDS = ("日光", "阳光", "月光", "光线", "光柱", "逆光", "斜切", "过曝",
             "阴影", "色温", "天色", "光比", "补光", "轮廓光", "反射")
# 原稿的模板句（W-14 报的那批）会被当成长短语选进焦点，必须排除。
# 实测第 08 集 20 镜里有 5 镜中招——「情绪不靠表情幅度而靠这些微动作传递」。
META_WORDS = ("情绪不靠", "微动作传递", "呼吸起伏", "被这一下", "余势未消",
              "情绪不靠表情", "可被看见")
STAGE_RE = re.compile(r"[（(](?:准备|执行|反馈|建立镜头|无台词|纯画面)[）)]")
# 原稿常用「先…随即…而是…」串动作阶段，取到的短语会带着这些连词，作焦点读起来别扭
LEAD_WORDS = ("而是", "随即", "接着", "然后", "最后", "随后", "紧接着", "先", "再", "又")


def _strip_lead(p: str) -> str:
    for w in LEAD_WORDS:
        if p.startswith(w) and len(p) > len(w) + 3:
            return p[len(w):].strip()
    return p


def make_focus(desc: str) -> str:
    """焦点：画面描述里的主体，≤20 字。

    实测踩坑两个：
      ① 直接取第一句会拿到「日光斜切」这类光线描写 → 先跳过环境句
      ② 取最长短语会拿到模板句 → 排除 META_WORDS
    另外剥掉（准备）（执行）（反馈）这类阶段标注。

    **这是启发式，不是判据。** 按 unit-aggregation.md 第八节，S4 抽检合格率 <80%
    就整体回退成「全画面」（九字段允许），另起专项做焦点提取规则。
    """
    if not desc:
        return "全画面"
    desc = re.sub(r"^原文：[^｜]*｜", "", desc)
    desc = STAGE_RE.sub("", desc)
    sents = [s.strip() for s in re.split(r"[。；;]", desc) if s.strip()]
    cand: list[str] = []
    for s in sents:
        if any(w in s for w in ENV_WORDS):
            continue
        for p in re.split(r"[，,]", s):
            p = _strip_lead(p.strip())
            if len(p) < 4 or any(w in p for w in META_WORDS):
                continue
            cand.append(p)
    if not cand:
        cand = [_strip_lead(p.strip()) for s in sents for p in re.split(r"[，,]", s)
                if p.strip() and not any(w in p for w in META_WORDS)]
    return max(cand, key=len)[:20] if cand else "全画面"
