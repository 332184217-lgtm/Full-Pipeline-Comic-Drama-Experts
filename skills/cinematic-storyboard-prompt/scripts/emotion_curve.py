#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""情绪与节奏走向审计：回答「情绪曲线到底有没有被用上」。

## 为什么需要这个脚本

技能规定「全片排一条情绪曲线、按段落标阶段」（ADR-001 冲突 #11 定为段落级）。
实测 40 集 4341 镜、11 种情绪词、**阶段标注 0 处**——规定写了，没人执行，
也没有任何工具能发现它没被执行。这个脚本把「走向」变成可数的东西。

## 三个可数的量

1. **张力**（情绪强度 1–10）：由情绪词映射。看它在一集里有没有起伏。
2. **速度**（节奏快慢 1–10）：由速度词映射，并跟**实际时长**对照。
   这两者必须一致——声称「极快节奏」却给了 2 秒，字段就是装饰。
3. **切点密度**（镜/秒）：剪辑节奏的物理量，BGM 的 BPM 由它推导。

## 诊断的意义

单镜都对、集起来没有曲线，等于没有节奏设计。短剧的留存靠的是
「几十秒一个钩子」，而钩子必须在曲线上有位置。曲线平坦 = 没有钩子。

用法：
    python emotion_curve.py <分镜稿或目录> [--json]
    python emotion_curve.py <目录> --batch        # 全剧汇总
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

# 同目录共用常量：速度词时长区间、中文数字、说话人尾缀。
# 这些原本在每个脚本各抄一份，两份数据早晚会漂，抽到 `_shared.py`。
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from _shared import force_utf8_stdout, read_board_text, speed_limit  # noqa: E402

import argparse
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

# ---------------------------------------------------------------- 词表

# 张力：情绪词 → 1–10。数值不是「好坏」，是**观众被拽紧的程度**。
# 短剧的可用区间很窄：3 以下叫余韵（不能多），8 以上叫钩子（每集必须有）。
TENSION = {
    "暴怒": 9.5, "决绝": 9.0, "惊惶": 8.5, "悲怆": 8.5, "崩溃": 9.0, "疯狂": 9.0,
    "紧迫": 8.0, "肃杀残酷": 8.0, "肃杀": 7.5, "厮杀": 8.5, "命悬一线": 9.5,
    "紧绷": 6.5, "对抗": 7.0, "凶险": 8.0, "压迫": 6.5, "威压": 7.0,
    "惊疑": 5.5, "疑虑": 5.0, "悬停": 5.0, "试探": 5.5, "僵持": 6.0,
    "警觉": 5.0, "猜疑": 5.0, "戒备": 5.0,
    "冷峻沉静": 4.0, "冷峻": 4.0, "沉": 5.0, "静": 3.5, "死寂": 6.5,
    "苍凉余韵": 3.0, "苍凉": 3.5, "余韵": 2.5, "怅然": 3.0, "释然": 2.0,
    "温情": 3.0, "温柔": 3.0, "暖": 3.0, "喜悦": 4.0, "松弛": 2.5,
    "克制": 4.5, "隐忍": 5.0, "悲凉": 4.5, "哀伤": 4.5,
    "失态": 7.5, "失守": 7.0, "贪婪": 6.5, "悚然": 7.5,
}
# 未收录时的兜底：先按关键词猜，猜不出给 5（中性）。宁可中性，不要乱给高分。
TENSION_HINTS = [
    (r"暴|怒|狂|崩|裂|撕裂|炸|轰", 9.0),
    (r"惊|惶|骇|悚|恐|惧", 8.0),
    (r"急|迫|危|险|杀|战|斗|追|逃", 7.5),
    (r"紧|压|逼|忍|撑|抗", 6.5),
    (r"疑|惑|试|察|觉", 5.0),
    (r"静|沉|缓|稳|定", 4.0),
    (r"暖|柔|温|甜|笑|安", 3.0),
    (r"余|凉|怅|散|空|落", 2.5),
]

# 速度：词 → 1–10（越大越快）。数值对应「单位时间内的信息量」。
SPEED = {
    "极快节奏": 9.0, "极快": 9.0, "快节奏": 7.0, "快": 7.0,
    "中速推进": 5.0, "中速": 5.0, "匀速": 5.0,
    "沉缓": 2.5, "缓慢": 2.5, "极缓": 2.0, "慢": 2.5,
}
# 声称的速度 vs 实际时长的合理区间在 `_shared.py`（与 lint 的 W-22 同源）。

# 阶段：ADR-001 冲突 #11 定为**段落级**（标单元头/分段表），不是每镜。
# 这里仍兼容镜头级写法（有人写了也不该报错），只是不作为必填项。
STAGE_PAT = re.compile(r"(起|承|转|合|开场|建置|推进|转折|高潮|收束|收尾|钩子|悬念)")
# 段落头的呼吸四态 = 阶段（ADR-001 冲突 #11：阶段是段落属性，不逐镜标）。
# 映射到 STAGE_PAT 的同名词，好让 E-07 用一个口径统计两种写法。
BREATH_STAGE = {"吸气": "建置", "屏息": "推进", "呼气": "高潮", "喘息": "收束"}
# emit_feed 把段落头写成 `> 段落 01 叙事定位：吸气（铺垫蓄势）`
UNIT_STAGE = re.compile(r"^>\s*段落\s*(\d+)\s*叙事定位[：:]\s*(\S{2})")

EMO_FIELD = re.compile(r"^情绪\s*&\s*节奏\s*(?:\([^)]*\))?\s*[：:]\s*(.+)$")
SHOT_NO = re.compile(r"^镜头编号\s*(?:\([^)]*\))?\s*[：:]\s*(?:Shot\s*)?(\d+)")
DUR_FIELD = re.compile(r"^时长\s*(?:\([^)]*\))?\s*[：:]\s*([\d.]+)\s*秒")
UNIT_HDR = re.compile(r"^###\s*生成单元\s*(\d+)")
# 九字段把场景写在单元头里（`… ｜ 场 8-2 破庙大殿`），八字段是独立场头行。
# 只认行首会漏掉九字段的全部场景——曲线图上一排「?」就是这么来的。
UNIT_SCENE = re.compile(r"场\s*(\d+)-(\d+)")
SCENE_HDR = re.compile(r"^(\d+)-(\d+)\s+\S")


def tension_of(word: str) -> float:
    w = (word or "").strip()
    if not w:
        return 5.0
    if w in TENSION:
        return TENSION[w]
    for k, v in TENSION.items():
        if k in w or w in k:
            return v
    for pat, v in TENSION_HINTS:
        if re.search(pat, w):
            return v
    return 5.0


def speed_of(word: str) -> float:
    w = (word or "").strip()
    if not w:
        return 5.0
    for k, v in SPEED.items():
        if k == w:
            return v
    # 「快节奏（含停顿）」这类带注记的写法
    for k, v in sorted(SPEED.items(), key=lambda kv: -len(kv[0])):
        if w.startswith(k):
            return v
    return 5.0


def speed_bucket(word: str) -> str:
    """速度词 → 分档键（保留原写法，用于本集统计分组）。

    与 `_shared.speed_key()` **不是一回事**：那个把简称归一成标准四档名
    （「快」→「快节奏」），这个保留命中的原前缀（「快」→「快」）。
    曾同名，已改名以免被当成重复实现合并掉。
    """
    w = (word or "").strip()
    for k in ("极快节奏", "极快", "快节奏", "中速推进", "中速", "沉缓", "缓慢", "极缓", "慢"):
        if w.startswith(k):
            return k
    return w or "未标"


# ---------------------------------------------------------------- 解析

def parse_doc(path: Path) -> dict:
    """吃八字段与九字段两种稿。

    八字段时长写在情绪行里（`紧绷 / 快节奏（1.5秒，无台词）`），
    九字段时长独立成 `时长：1.5 秒（0-1.5）`。两条路都要认，
    否则同一套诊断在两种稿子上会给出不同结论。
    """
    text = read_board_text(path)
    ep = 1
    m = re.search(r"第\s*(\d+)\s*集", path.name) or re.search(r"第\s*(\d+)\s*集", text[:400])
    if m:
        ep = int(m.group(1))

    shots: list[dict] = []
    cur = None
    unit, scene = "", ""
    unit_stage = ""          # 段落头给出的阶段，对该单元所有镜生效
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        us = UNIT_STAGE.match(s)
        if us:
            unit_stage = BREATH_STAGE.get(us.group(2), us.group(2))
            for sh in shots:                    # 段落注释在单元头部，往回补到该单元已解析的镜
                if sh["unit"] == f"{int(us.group(1)):02d}" and not sh["stage"]:
                    sh["stage"] = unit_stage
            continue
        h = UNIT_HDR.match(s)
        if h:
            unit = f"{int(h.group(1)):02d}"
            ms = UNIT_SCENE.search(s)
            if ms:
                scene = f"{ms.group(1)}-{ms.group(2)}"
            continue
        sc = SCENE_HDR.match(s)
        if sc and len(s) < 60:
            scene = f"{sc.group(1)}-{sc.group(2)}"
            continue
        no = SHOT_NO.match(s)
        if no:
            cur = {"no": int(no.group(1)), "unit": unit, "scene": scene,
                   "emo": "", "speed": "", "dur": None, "stage": unit_stage}
            shots.append(cur)
            continue
        if cur is None:
            continue
        d = DUR_FIELD.match(s)
        if d:
            cur["dur"] = float(d.group(1))
            continue
        e = EMO_FIELD.match(s)
        if e and not cur["emo"]:
            raw = e.group(1)
            # 全角 ／ 也认：分镜作者手写时常混用，只认半角会让整集速度静默变「未标」。
            _parts = re.split(r"[/／]", raw, maxsplit=1)
            left = _parts[0]
            right = _parts[1] if len(_parts) > 1 else ""
            cur["emo"] = left.strip()
            right = right.strip()
            sec = re.search(r"([\d.]+)\s*秒", right) or re.search(r"([\d.]+)\s*秒", raw)
            if sec and cur["dur"] is None:
                cur["dur"] = float(sec.group(1))
            cur["speed"] = speed_bucket(right.split("（")[0].split("(")[0])
            sm = STAGE_PAT.search(raw)
            if sm and sm.group(1) not in ("起",):
                cur["stage"] = sm.group(1)
            elif sm:
                cur["stage"] = sm.group(1)
            continue

    for sh in shots:
        sh["tension"] = tension_of(sh["emo"])
        sh["spd"] = speed_of(sh["speed"])
        sh["secs"] = sh["dur"] if sh["dur"] and sh["dur"] > 0 else None
    shots = [x for x in shots if x["secs"]]
    return {"ep": ep, "path": str(path), "shots": shots,
            "dur": round(sum(x["secs"] for x in shots), 2)}


# ---------------------------------------------------------------- 曲线

def smooth(vals: list[float], win: int = 5) -> list[float]:
    if len(vals) <= 2:
        return list(vals)
    out, h = [], win // 2
    for i in range(len(vals)):
        a, b = max(0, i - h), min(len(vals), i + h + 1)
        out.append(sum(vals[a:b]) / (b - a))
    return out


def curve(doc: dict) -> dict:
    shots = doc["shots"]
    t = [x["tension"] for x in shots]
    v = [x["spd"] for x in shots]
    st = smooth(t, 5)
    n = len(shots)
    # 峰/谷位置从**原始序列**取。平滑会把一个 2 镜宽的峰摊成 5 镜宽的丘，
    # 峰位就从「第 7 镜」漂到「第 5 镜」——而剪辑要的是真实那一镜在哪。
    peak_i = max(range(n), key=lambda i: t[i]) if n else 0
    low_i = min(range(n), key=lambda i: t[i]) if n else 0
    # 切点密度：每多少秒切一次。这是剪辑节奏的物理量，BGM 的 BPM 由它推。
    dur = doc["dur"] or 1
    cut_rate = n / dur
    return {
        "n": n, "dur": doc["dur"], "cut_rate": round(cut_rate, 3),
        "avg_sec": round(dur / n, 2) if n else 0,
        "tension_mean": round(statistics.mean(t), 2) if n else 0,
        "tension_max": round(max(t), 1) if n else 0,
        "tension_min": round(min(t), 1) if n else 0,
        "tension_std": round(statistics.pstdev(t), 2) if n > 1 else 0,
        "peak_at": peak_i + 1 if n else 0,
        "peak_ratio": round((peak_i + 1) / n, 2) if n else 0,
        "low_at": low_i + 1 if n else 0,
        "speed_mean": round(statistics.mean(v), 2) if n else 0,
        "speed_std": round(statistics.pstdev(v), 2) if n > 1 else 0,
        "series_tension": [round(x, 2) for x in st],
        "series_speed": [round(x, 2) for x in smooth(v, 5)],
        "series_raw_tension": t,
    }


# ---------------------------------------------------------------- 诊断

def diagnose(doc: dict, cv: dict, all_eps: dict | None = None) -> list[dict]:
    """七条判据。每条都对应一个真实的失败模式，不是凑数。"""
    shots, P = doc["shots"], []
    n = len(shots)
    if not n:
        return [{"rule": "E-00", "level": "阻断", "name": "无可用镜头",
                 "detail": "解析出 0 镜——先确认稿子格式（八字段或九字段）"}]

    # E-01 情绪单调：一集里只有两三种情绪，观众感觉不到变化
    cnt = Counter(x["emo"] for x in shots)
    kinds = len(cnt)
    top, top_n = cnt.most_common(1)[0]
    if kinds <= 2:
        P.append({"rule": "E-01", "level": "提示", "name": "情绪词单调",
                  "detail": f"全片只有 {kinds} 种情绪（{'、'.join(cnt)}），"
                            f"「{top}」独占 {top_n}/{n}（{top_n / n:.0%}）——"
                            f"曲线上是一条平线，观众接收不到起伏",
                  "fix": "按场次分段定基调：每场至少一个与主基调相反的情绪点"
                         "（肃杀场里插一拍温情/荒诞，温情场里插一拍不安）"})
    elif top_n / n > 0.5:
        P.append({"rule": "E-01", "level": "提示", "name": "情绪主导过重",
                  "detail": f"「{top}」占 {top_n}/{n}（{top_n / n:.0%}）——"
                            f"超过一半的镜头同一个情绪，等同于没有情绪设计",
                  "fix": "把「{0}」拆细：{0}也分压抑的、爆发的、冷下来的，写法不同".format(top)})

    # E-02 节奏单一
    sc = Counter(x["speed"] for x in shots)
    if sc:
        s_top, s_n = sc.most_common(1)[0]
        if s_n / n > 0.8 and len(sc) <= 2:
            P.append({"rule": "E-02", "level": "提示", "name": "节奏单一",
                      "detail": f"「{s_top}」占 {s_n}/{n}（{s_n / n:.0%}），"
                                f"全片几乎没有快慢交替——没有呼吸，紧张感会疲劳",
                      "fix": "每 15–20 镜插一个长镜（3s 以上）做呼吸点；"
                             "短剧的钩子要靠「慢下来」反衬"})

    # E-03 声称的速度与实际时长不一致（字段变成装饰）
    by = defaultdict(list)
    for x in shots:
        by[x["speed"]].append(x["secs"])
    bad = []
    for k, secs in by.items():
        lo, hi = speed_limit(k) or (0, 99)
        m = statistics.mean(secs)
        if len(secs) >= 3 and not (lo <= m <= hi):
            bad.append((k, round(m, 2), f"{lo}–{hi}", len(secs)))
    if bad:
        P.append({"rule": "E-03", "level": "提示", "name": "速度词与实际时长背离",
                  "detail": "；".join(f"「{k}」写的是这一档，实测均 {m}s（该档应为 {r}s，n={c}）"
                                    for k, m, r, c in bad),
                  "fix": "两种改法选一：① 改时长去贴合速度词；② 改速度词去贴合时长。"
                         "不要放着——模型是按速度词理解节奏的，时长是给剪辑的，两者不一致等于给了两个指令"})

    # E-04 呼吸点：慢镜占多少。全剧 4341 镜只有 195 个沉缓（4.5%），
    # 等于 40 集全程高压——观众会脱敏，钩子也就不值钱了。
    slow = [x for x in shots if x["spd"] < 4.0]
    slow_ratio = len(slow) / n
    run = best = 0
    best_at = 0
    for i, x in enumerate(shots, 1):
        if x["spd"] >= 4.0:
            run += 1
            if run > best:
                best, best_at = run, i
        else:
            run = 0
    if slow_ratio < 0.05:
        P.append({"rule": "E-04", "level": "提示", "name": "整集没有呼吸点",
                  "detail": f"慢镜（沉缓/中速以下）只有 {len(slow)}/{n}（{slow_ratio:.0%}），"
                            f"最长连续 {best} 镜（镜头 {best_at - best + 1}–{best_at}）没有一次慢下来"
                            f"——全程同一压强，观众会脱敏",
                  "fix": "每 15–20 镜插一个 3–4 秒的静镜（空景/手部特写/背影），不给台词。"
                         "短剧的钩子靠「慢下来那一下」反衬，不是靠一直快"})
    elif best >= max(30, int(n * 0.35)):
        P.append({"rule": "E-04", "level": "提示", "name": "长段无呼吸点",
                  "detail": f"镜头 {best_at - best + 1}–{best_at} 连续 {best} 镜"
                            f"（占全片 {best / n:.0%}）没有慢镜",
                  "fix": "在这段中点加一个停顿镜，把长段切成两半"})

    # E-05 无峰值：一整集没有能叫钩子的镜头
    if cv["tension_max"] < 8.0:
        P.append({"rule": "E-05", "level": "提示", "name": "无情绪峰值",
                  "detail": f"全集最高张力只有 {cv['tension_max']}（钩子线是 8.0）——"
                            f"没有一处足以让人想往下看",
                  "fix": "在集末前 20% 处设一个峰值：揭示/反转/濒死任选一个，"
                         "情绪词至少写到「惊惶」「决绝」「暴怒」这一档"})

    # E-06 结尾没有落：收在最高点等于没有收束，情绪会悬空
    tail = [x["tension"] for x in shots[-max(3, n // 10):]]
    if tail and cv["peak_ratio"] > 0.85 and statistics.mean(tail) >= cv["tension_mean"] + 0.5:
        P.append({"rule": "E-06", "level": "提示", "name": "结尾没有落",
                  "detail": f"峰值在第 {cv['peak_at']}/{n} 镜（{cv['peak_ratio']:.0%} 处），"
                            f"末段平均张力 {statistics.mean(tail):.1f} 仍高于全集均值 "
                            f"{cv['tension_mean']}——情绪一直悬着，没有落点",
                  "fix": "末尾留 1–2 镜降档（0.5–1 档即可），或用空镜收；"
                         "短剧可以「悬着」，但要有意识地悬，不是忘了收"})

    # E-09 曲线形态。σ 小说明没有起伏；峰在开头说明没有递进；谷浅说明没有松。
    # 这三条是「有没有做情绪设计」最直接的证据，比逐条看情绪词准。
    seg = max(1, n // 3)
    head = statistics.mean([x["tension"] for x in shots[:seg]]) if n >= 3 else 0
    mid = statistics.mean([x["tension"] for x in shots[seg:seg * 2]]) if n >= 3 else 0
    tail3 = statistics.mean([x["tension"] for x in shots[seg * 2:]]) if n >= 3 else 0
    if n >= 20 and cv["tension_std"] < 0.8:
        P.append({"rule": "E-09", "level": "提示", "name": "曲线过平",
                  "detail": f"张力波动 σ 只有 {cv['tension_std']}（正常剧情集应在 1.2 以上）——"
                            f"首段 {head:.1f}／中段 {mid:.1f}／末段 {tail3:.1f}，三段几乎一样高。"
                            f"这意味着观众看完记不住哪一段最紧",
                  "fix": "先定三个数再写镜头：开场张力、峰值张力、收尾张力。"
                         "三者至少拉开 2 分，曲线才有形状"})
    if cv["peak_ratio"] < 0.2 and n >= 20:      # 与 E-10 的中段下限(0.2)接上，不留缝
        P.append({"rule": "E-09", "level": "提示", "name": "峰值在开场",
                  "detail": f"最高张力出现在第 {cv['peak_at']}/{n} 镜（{cv['peak_ratio']:.0%} 处）"
                            f"——开局就顶到最高，后面全是下坡或平行，等于没有递进",
                  "fix": "把最强那一镜往后挪到 70–85% 处，前面的高张力压到 6–7 分，"
                         "给结局留出上升空间"})
    # 峰位在中段（20–60%）——短剧最隐形的失败。它既不是「开场就顶满」（E-09 抓得住），
    # 也不是「结尾没落」（E-06 要求峰位 > 85%），落在中间就没人管。
    # 实测 40 集峰值位置中位 39%，正是这一带：高潮演在中段，最后 40% 靠余波。
    if n >= 20 and 0.2 <= cv["peak_ratio"] <= 0.6:
        P.append({"rule": "E-10", "level": "提示", "name": "峰在中段，结尾没有上升",
                  "detail": f"最高张力在第 {cv['peak_at']}/{n} 镜（{cv['peak_ratio']:.0%} 处），"
                            f"之后还有 {n - cv['peak_at']} 镜（{(1 - cv['peak_ratio']) * 100:.0f}% 的篇幅）"
                            f"在没有更高点的情况下走完——高潮演在中段，结尾靠余波收",
                  "fix": "把集末前 20% 的那一镜（揭示/反转/濒死）提为最高点："
                         "给它最高的情绪词档位、最长的停留、最重的音效；"
                         "中段那个峰降半档，避免两峰相争"})
    if n >= 20 and (cv["tension_min"] > cv["tension_mean"] - 0.8):
        P.append({"rule": "E-09", "level": "提示", "name": "没有低谷",
                  "detail": f"最低张力 {cv['tension_min']}，只比均值 {cv['tension_mean']} 低 "
                            f"{cv['tension_mean'] - cv['tension_min']:.1f}——全程没有一个可以喘气的低点，"
                            f"峰值也就失去了对比",
                  "fix": "在峰值之前放一个 2–3 分的低点（日常、玩笑、安静的对视），"
                         "落差越大，峰值越响"})

    # E-07 阶段标注缺失（技能规定要标，实际几乎没人标）
    staged = sum(1 for x in shots if x["stage"])
    if staged / n < 0.1:
        P.append({"rule": "E-07", "level": "提示", "name": "无阶段标注",
                  "detail": f"{staged}/{n} 镜标了所处阶段（{staged / n:.0%}）——"
                            f"技能要求按段落标阶段（单元头或集头分段表），实际一处都没有，"
                            f"曲线只能事后算，不能事前设计",
                  "fix": "在情绪字段前加阶段前缀：`转 · 紧绷 / 快节奏`。"
                         "一集的分段先定，再往段里填镜头，曲线才是设计出来的"})

    # E-08 集间无差异（需要全剧上下文）
    if all_eps and len(all_eps) >= 3:
        eps = sorted(all_eps)
        i = eps.index(doc["ep"]) if doc["ep"] in eps else -1
        if i > 0:
            prev, nxt = all_eps[eps[i - 1]], all_eps.get(eps[i + 1]) if i + 1 < len(eps) else None
            if prev and abs(cv["avg_sec"] - prev) < 0.1:
                near = f"第{eps[i + 1]}集 {nxt:.2f}s" if nxt else ""
                P.append({"rule": "E-08", "level": "提示", "name": "集间节奏无差异",
                          "detail": f"上一集均镜长 {prev:.2f}s，本集 {cv['avg_sec']:.2f}s，差不到 0.1s"
                                    + (f"；下一集 {near}" if near else "")
                                    + "——连续多集同一速度，观众会失去「这一集不一样」的体感",
                          "fix": "按集功能分档：动作集压到 1.2–1.3s/镜，"
                                 "文戏集放到 1.8–2.2s/镜，形成「快—慢—快」的集间呼吸"})
    return P


def load(path: Path) -> tuple[list[dict], list[tuple[str, str]]]:
    """返回 (成功解析的集, [(文件名, 原因)])。

    第二项是**没纳入统计的文件**。原来只在抛异常时打一行到 stderr，
    解析出 0 镜的文件直接 `if d["shots"]` 静默丢掉：批量跑 40 集，
    输出「全剧汇总（39 集）」，没人会去数少的是哪一集。
    第 99 集那次实验就是靠这个漏洞「通过」的。
    """
    if path.is_dir():
        files = sorted(path.glob("*.md")) + sorted(path.glob("*.txt"))
        # 只认「第N集…」的正式稿。试验稿（v3-第8集…）混进来会让第 8 集
        # 出现两条曲线，全剧统计直接失真。
        files = [f for f in files
                 if re.match(r"^第\d+集", f.name) and "_lint" not in f.name]
    else:
        files = [path]
    out, skipped = [], []
    for f in files:
        try:
            d = parse_doc(f)
        except Exception as e:  # noqa: BLE001
            skipped.append((f.name, f"解析抛错：{e}"))
            continue
        if not d["shots"]:
            skipped.append((f.name, "解析出 0 镜（格式不符或空文件）"))
            continue
        out.append(d)
    return out, skipped


def main(argv=None) -> int:
    force_utf8_stdout()
    ap = argparse.ArgumentParser(description="情绪与节奏走向审计")
    ap.add_argument("target", help="分镜稿（.md/.txt）或目录")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--batch", action="store_true", help="多集汇总（需要目录）")
    a = ap.parse_args(argv)

    p = Path(a.target)
    if not p.exists():
        print(f"❌ 找不到：{p}", file=sys.stderr)
        return 2
    docs, skipped = load(p)
    if not docs:
        print("❌ 没解析出任何镜头", file=sys.stderr)
        for n, why in skipped:
            print(f"   {n}：{why}", file=sys.stderr)
        return 2

    avgs = {d["ep"]: round(d["dur"] / len(d["shots"]), 2) for d in docs}
    results = []
    for d in docs:
        cv = curve(d)
        probs = diagnose(d, cv, avgs if len(docs) > 1 else None)
        results.append({"ep": d["ep"], "curve": cv, "problems": probs,
                        "path": d["path"]})

    if a.json:
        print(json.dumps({"results": results,
                          "skipped": [{"file": n, "why": w} for n, w in skipped]},
                         ensure_ascii=False, indent=2))
        return 2 if skipped else 0

    for r in results:
        cv = r["curve"]
        print(f"\n{'=' * 62}")
        print(f"第{r['ep']}集 ｜ {cv['n']} 镜 ｜ {cv['dur']}s ｜ "
              f"均 {cv['avg_sec']}s/镜 ｜ 切点密度 {cv['cut_rate']}/秒")
        print(f"张力 均{cv['tension_mean']} 峰{cv['tension_max']} 谷{cv['tension_min']} "
              f"波动σ{cv['tension_std']} ｜ 峰值在第 {cv['peak_at']} 镜（{cv['peak_ratio']:.0%}）")
        print(f"速度 均{cv['speed_mean']}/10 σ{cv['speed_std']}")
        if r["problems"]:
            print(f"\n问题 {len(r['problems'])} 项：")
            for x in r["problems"]:
                print(f"  [{x['rule']}] {x['name']}：{x['detail']}")
        else:
            print("\n✅ 曲线与节奏未发现问题")

    if a.batch and len(results) > 1:
        print(f"\n{'=' * 62}\n全剧汇总（{len(results)} 集）")
        rows = sorted(((r["ep"], r["curve"]["avg_sec"], r["curve"]["cut_rate"],
                        r["curve"]["tension_mean"], r["curve"]["tension_std"],
                        len(r["problems"])) for r in results))
        print(f"{'集':>4}{'均镜长':>8}{'切点/秒':>9}{'张力均':>8}{'张力σ':>7}{'问题':>5}")
        for ep, sec, cr, tm, ts, np_ in rows:
            print(f"{ep:>4}{sec:>8.2f}{cr:>9.2f}{tm:>8.2f}{ts:>7.2f}{np_:>5}")
        print(f"\n集均镜长 中位 {statistics.median([x[1] for x in rows]):.2f}s｜"
              f"极差 {max(x[1] for x in rows) - min(x[1] for x in rows):.2f}s")

    if skipped:
        print(f"\n⚠️ 未纳入统计 {len(skipped)} 个（上面的汇总只覆盖其余 {len(docs)} 集）：")
        for n, why in skipped:
            print(f"   {n}：{why}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
