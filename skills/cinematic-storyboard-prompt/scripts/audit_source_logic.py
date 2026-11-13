#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""原文逻辑审计：在写分镜之前，先把剧本自带的逻辑缺口找出来。

为什么要单独做这一层：分镜是从原文生成的，**原文的缺口会被原样继承**。
`audit_fidelity.py` 判的是「分镜与原文的差」，差为零就全绿——原文自己错的地方它永远抓不到。
所以正确的顺序是：**先审原文 → 把缺口标进分镜 → 再写画面**，而不是等稿子写完再回头查。

五类判据（都能机械判定，不猜语义）：

  L-01 群像来历缺失   开场只给「两道身影」，后文直接「身后三名死士」
  L-02 人数变化无交代 说好三名，后文变两名，中间没有减员的可见动作
  L-03 装备称谓互斥   同一集里既写「掌纹」又写「铁手套」
  L-04 场次时间跳变   日 → 夜，中间没有过渡场也没标闪回
  L-05 在场角色断层   上一场还在的人，下一场大半场没再出现，也没写他走

用法：
  python audit_source_logic.py --script work/剧本原文.txt --ep 8
  python audit_source_logic.py --script work/剧本原文.txt --ep 8 --markdown
  python audit_source_logic.py --script work/剧本原文.txt          # 全剧

`--markdown` 输出可直接贴进分镜稿的「原文缺口」清单，逐条写清：原文缺什么、建议怎么补。
补法一律遵守 `references/continuity-audit.md` §九的四条原则——不改剧情、不加镜头、
伏笔在前、补完能过 lint。
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

# 同目录共用常量：速度词时长区间、中文数字、说话人尾缀。
# 这些原本在每个脚本各抄一份，两份数据早晚会漂，抽到 `_shared.py`。
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from _shared import cn_num, force_utf8_stdout, read_text_any  # noqa: E402

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

# ---------------------------------------------------------------- 解析

EP_RE = re.compile(r"^第\s*(\d+)\s*集\s*$")
# 场头：`8-1 破庙外 日外` / `1-3 虚空幻境 无时空` / `27-1 王如晏府邸外 黄昏外`
SCENE_RE = re.compile(
    r"^(\d+)-(\d+)\s+(.+?)\s+"
    r"((?:日|夜|黄昏|清晨|黎明|傍晚|凌晨|正午|午后|晨|暮)(?:内|外)?|无时空)"
    # 场头后面常跟时间注记：「13-3 闪回 山涧寺后山 日外（二十年前）」。
    # 不容这个，整场会被漏掉——连带该场的角色、台词、缺口全丢。
    r"\s*(?:（[^）]*）|\([^)]*\))?\s*$")
TAG_RE = re.compile(r"^\[[^\]]+\]\s*")
ACTION = "△"

def time_bucket(tod: str):
    """「日外」「夜内」「黄昏外」→ 日/夜/暮。

    不剥内外的写法实测一个都匹配不上——场头的时间字段永远带内外。
    """
    if not tod:
        return None
    for k in ("无时空",):
        if k in tod:
            return None
    for k in ("黄昏", "傍晚", "暮", "清晨", "黎明", "凌晨", "晨", "正午", "午后", "日", "夜"):
        if k in tod:
            return TIME_BUCKET.get(k)
    return tod


TIME_BUCKET = {
    "日": "日", "夜": "夜",
    "黄昏": "暮", "傍晚": "暮", "暮": "暮",
    "清晨": "晨", "黎明": "晨", "凌晨": "晨", "晨": "晨",
    "正午": "日", "午后": "日",
    "无时空": None,
}


class Line:
    __slots__ = ("kind", "text", "who")

    def __init__(self, kind, text, who=""):
        self.kind = kind          # action / line / os / note
        self.text = text
        self.who = who            # 台词说话人

    def __repr__(self):
        return f"{self.kind}:{self.text[:20]}"


class Scene:
    __slots__ = ("sc", "place", "tod", "lines")

    def __init__(self, sc, place, tod):
        self.sc = sc
        self.place = place
        self.tod = tod
        self.lines: list[Line] = []

    @property
    def actions(self) -> list[str]:
        return [l.text for l in self.lines if l.kind == "action"]

    @property
    def body(self) -> str:
        return " ".join(l.text for l in self.lines)


DLG_RE = re.compile(r"^([\u4e00-\u9fa5A-Za-z0-9]{1,8})\s*[（(][^）)]*[）)]\s*[：:]\s*(.+)$")
OS_RE = re.compile(r"^【内心\s*OS\s*[：:]\s*([^】]+)】\s*(.*)$")


def read_text(path: Path) -> str:
    raw = read_text_any(path)      # 严格解码：读不了当场抛，不留半份乱码
    return "\n".join(TAG_RE.sub("", ln).rstrip() for ln in raw.splitlines())


def parse_script(path: Path) -> dict[int, list[Scene]]:
    """集 → 场列表。只读正文，切掉每集自带的「分镜脚本」区。

    剧本 docx 每集正文后面还有一段 `# 第N集《标题》` 开头的创作说明，
    那里的场头/台词是另一版，混进来会把「上游两版矛盾」算成原文缺口。
    """
    out: dict[int, list[Scene]] = defaultdict(list)
    cur_ep = None
    cur: Scene | None = None
    in_spec = False
    seen_ep: set[int] = set()
    for line in read_text(path).splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("#"):
            in_spec = True
            continue
        m = EP_RE.match(s)
        if m:
            ep = int(m.group(1))
            if ep in seen_ep:
                # 同一个「第N集」出现第二次——第 5–19 集都是正文在前、
                # 分镜脚本区在后，脚本区也用「第N集」开头（不是 `#`）。
                # 不切掉的话，脚本区的「镜头62（1.2秒）」会被当成正文动作句，
                # 造出「四名黑衣人变两名」这类假缺口（实测第5集 2 项全是这个来源）。
                in_spec, cur = True, None
                continue
            seen_ep.add(ep)
            cur_ep, cur, in_spec = ep, None, False
            continue
        if in_spec or cur_ep is None:
            continue
        m = SCENE_RE.match(s)
        if m:
            cur = Scene(f"{m.group(1)}-{m.group(2)}", m.group(3).strip(), m.group(4))
            out[cur_ep].append(cur)
            continue
        if cur is None:
            continue
        if s.startswith(ACTION):
            cur.lines.append(Line("action", s[1:].strip()))
            continue
        m = OS_RE.match(s)
        if m:
            cur.lines.append(Line("os", m.group(2).strip(), m.group(1).strip()))
            continue
        m = DLG_RE.match(s)
        if m:
            cur.lines.append(Line("line", m.group(2).strip(), m.group(1).strip()))
            continue
        cur.lines.append(Line("note", s))
    return out


def load_names(index: Path | None, script: dict[int, list[Scene]]) -> set[str]:
    """角色池：资产索引里的角色 + 台词说话人。

    不用「正文里高频 2–4 字词」那种猜法——会把「荒草」「庙门」当人名抓进来。
    """
    names: set[str] = set()
    if index and index.exists():
        for ln in index.read_text(encoding="utf-8").splitlines():
            c = [x.strip() for x in ln.strip("|").split("|")]
            if len(c) >= 5 and c[1] == "角色" and len(c[0]) >= 2:
                names.add(c[0])
    for scenes in script.values():
        for sc in scenes:
            for l in sc.lines:
                if l.who and 2 <= len(l.who) <= 5:
                    names.add(l.who)
    # 群像词不是角色名：「追兵」「黑衣人」没有固定形象，不该进角色池，
    # 否则每场都会被判成「上一场还在、这一场没提」。
    return {x for x in names
            if not any(g in x for g in GROUP_WORDS) and x not in {"众人", "全场"}}


# ---------------------------------------------------------------- L-01 群像来历

GROUP_WORDS = ("死士", "黑衣人", "侍卫", "随从", "护卫", "弟子", "手下", "喽啰",
               "甲士", "兵士", "家丁", "杀手", "刺客", "门客", "仆从", "军士",
               "追兵", "伏兵", "守军", "亲兵", "暗卫")
# 真正交代「从哪来」的动词。**「身后」不算**——它只说位置，不说来历：
# 「示意身后三名死士停下」时，读者还不知道这三个人是什么时候跟上来的。
ORIGIN_VERBS = ("带", "率", "领", "随", "跟着", "跟来", "追来", "赶来", "赶到",
                "唤", "召", "派出", "调来", "一块", "一道来", "同行")
GROUP_RE = re.compile(r"([一二两三四五六七八九十\d]+)\s*(?:名|个|众人|人)\s*(" + "|".join(GROUP_WORDS) + ")")
LIMIT_RE = re.compile(r"([一二两三四五六七八九十\d]+)\s*(?:道|个|名)\s*(?:身影|人影|人)")



def check_group_origin(ep, scenes):
    probs = []
    for sc in scenes:
        # 本场前两句里出现的群像，是场景的初始状态（「巷口六名黑衣人拦住去路」），
        # 不需要交代来历。只有**中段才冒出来**的群像才缺交代。
        for i, l in enumerate(sc.lines):
            if l.kind != "action" or i < 2:
                continue
            m = GROUP_RE.search(l.text)
            if not m:
                continue
            n = cn_num(m.group(1))
            if not n or n < 2:
                continue
            # 「另两名死士」「剩下两名」是复指上文那批人，不是首次引入。
            # 当首次出现报，会把「掉了一个还剩两个」这种正常推进也报成缺口。
            if any(w in l.text[max(0, m.start() - 4):m.start()]
                   for w in ("另", "剩下", "其余", "余下", "剩")):
                continue
            # 只看「本句 + 前两句」。看全文会误判：
            # 第8集前文有「赵横紧随其后」，「随」命中了引入动词，
            # 但那是赵横跟着陆霜白，不是死士跟着赵横——施动者根本不是同一个人。
            near = " ".join(x.text for x in sc.lines[max(0, i - 2):i + 1])
            if any(v in near for v in ORIGIN_VERBS):
                break                    # 交代过了，本场不再查
            # 收紧到「前文已经用总数限死过在场人数」。没有总数限定的群像突现
            # 大多是设计（埋伏从屋顶涌出、援兵赶到），不该报：
            # 第1集「巷口六名黑衣人」、第16集「劈翻两名黑衣人」、第28集「数十名涌出」
            # 全是这一类，实测这三个占了 90% 的假警。
            lim = LIMIT_RE.search(" ".join(x.text for x in sc.lines[:i]))
            if not lim or (cn_num(lim.group(1)) or 0) >= n:
                break
            detail = (f"{n} 名{m.group(2)}在本场直接以「{l.text[:24]}」出现，"
                      f"前文没有任何交代他们从哪来")
            if lim:
                detail += f"；而开场限定的是「{lim.group(0)}」"
            probs.append({
                "rule": "L-01", "ep": ep, "scene": sc.sc,
                "quote": l.text,
                "detail": detail,
                "fix": f"两条路选一条：① 开场那个总数改成含他们的数（「两道身影」→"
                       f"「前面两道、后面还跟着{m.group(2)}」）；② 在最远的镜头里带出"
                       f"「{m.group(2)}」——不给特写，写在坡下/远处的一排影子里。半句话，不加镜头",
            })
            break                        # 一场只报一次
    return probs


# ---------------------------------------------------------------- L-02 人数

TOTAL_RE = re.compile(r"([一二两三四五六七八九十\d]+)\s*(?:名|个|人)\s*(?:的)?(" + "|".join(GROUP_WORDS) + ")")
# 「劈翻两名黑衣人」「击倒三名死士」——N 名X 是动作的对象，不是现存人数。
OBJECT_VERBS = ("劈翻", "击倒", "斩杀", "砍翻", "砍倒", "打退", "逼退", "震飞",
                "刺倒", "劈死", "杀死", "斩杀", "拦住", "挡住", "拖住", "围住")
# 「两名暗卫冲入」是从队里点两个人进门，也不是总数。
ARRIVE_VERBS = ("冲入", "奔出", "闯入", "赶到", "涌出", "扑来", "杀出", "赶来")
# 「陆霜白身边只剩一个黑衣人」是局部，不是总数。
LOCAL_WORDS = ("身边", "周围", "附近", "身侧", "脚下", "身旁", "左右")
LEAVE_WORDS = ("坠", "掉进", "落进", "坑", "倒下", "毙命", "战死", "身死", "死了",
               "退出门", "留在门外", "被擒", "押走", "逃")


def check_count(ep, scenes):
    probs = []
    seq = []
    for sc in scenes:
        for i, l in enumerate(sc.lines):
            for m in TOTAL_RE.finditer(l.text):
                # 动作词可能在**前面**（「剑光横扫，劈翻两名黑衣人」），
                # 也可能在后面（「两名暗卫冲入」＝从队里点两个进门）。
                # 只查一边都会漏，实测第16/18集各漏一次。
                tail = l.text[m.end():m.end() + 4]
                if any(v in tail for v in OBJECT_VERBS + ARRIVE_VERBS):
                    continue             # 动作对象 / 新到达的局部，不是总数
                if any(v in l.text[max(0, m.start() - 6):m.start()]
                       for v in OBJECT_VERBS):
                    continue             # 被劈翻/击倒的那两个，不是现存人数
                pre = l.text[max(0, m.start() - 8):m.start()]
                if any(w in pre for w in LOCAL_WORDS):
                    continue             # 局部范围，不是总数
                # 「另两名」「其余两名」是复指上文那批人，不构成新的总数。
                # 「剩下两名」不一样——它是减员后的总数，必须参与比较。
                if any(w in pre for w in ("其中", "另", "其余", "余下")):
                    continue
                v = cn_num(m.group(1))
                if v:
                    seq.append((sc.sc, i, v, m.group(0), l.text, m.group(2)))
    for (sc0, i0, n0, w0, t0, k0), (sc1, i1, n1, w1, t1, k1) in zip(seq, seq[1:]):
        if n1 >= n0 or k0 != k1:
            continue                     # 群像换了（死士→黑衣人）就不是同一批人
        # 「数十名黑衣人涌来」→「一名黑衣人探出弩机」是从队里点出一个人，不是减员。
        if n1 == 1 and not any(x in t1 for x in ("只剩", "剩下", "余下", "仅剩", "最后")):
            continue
        btw = " ".join(
            x.text for s_ in scenes
            for x in s_.lines
            if (s_.sc > sc0) or (s_.sc == sc0 and x in s_.lines[i0 + 1:])
        )
        if any(w in btw for w in LEAVE_WORDS):
            continue
        probs.append({
            "rule": "L-02", "ep": ep, "scene": sc0,
            "quote": f"{w0} → {w1}",
            "detail": f"「{t0[:20]}」之后变成「{t1[:20]}」，人数少了 {n0 - n1} 个，"
                      f"中间没有减员的可见交代",
            "fix": "补一个可见的减员动作（被击倒/坠坑/退到门外），或改说法把人数说圆",
        })
    return probs


# ---------------------------------------------------------------- L-03 装备互斥

EXCLUSIVE = [
    {"name": "手部：裸手 vs 铁手套",
     "a": ("掌纹", "指甲", "指腹的纹"),
     "b": ("铁手套", "手套"),
     "fix": "统称一种。以资产图为准——「铁掌」若是外号、外观是铁手套，正文只写铁手套"},
]


def check_equipment(ep, scenes):
    probs = []
    for grp in EXCLUSIVE:
        hit_a = [(sc.sc, l.text) for sc in scenes for l in sc.lines
                 for w in grp["a"] if w in l.text]
        hit_b = [(sc.sc, l.text) for sc in scenes for l in sc.lines
                 for w in grp["b"] if w in l.text]
        if hit_a and hit_b:
            probs.append({
                "rule": "L-03", "ep": ep, "scene": hit_a[0][0],
                "quote": f"{hit_a[0][1][:20]}｜{hit_b[0][1][:20]}",
                "detail": f"{grp['name']}：第{ep}集里两种写法都出现"
                          f"（{len(hit_a)} 处裸手、{len(hit_b)} 处手套）",
                "fix": grp["fix"],
            })
    return probs


# ---------------------------------------------------------------- L-04 时间跳变

def check_time_jump(ep, scenes):
    probs = []
    # 闪回/回忆/幻境是另一个时空，日夜当然可以跳——那不是时间断层，是叙事结构。
    FLASH = ("闪回", "回忆", "幻境", "梦境", "梦", "虚影", "当年", "年前")
    buckets = [(sc.sc, time_bucket(sc.tod), sc.place) for sc in scenes]
    buckets = [(a, b, c) for a, b, c in buckets if not any(w in c for w in FLASH)]
    for (s0, b0, p0), (s1, b1, p1) in zip(buckets, buckets[1:]):
        if not b0 or not b1 or b0 == b1:
            continue
        if {b0, b1} == {"日", "夜"}:
            probs.append({
                "rule": "L-04", "ep": ep, "scene": f"{s0}→{s1}",
                "quote": f"{p0} {b0} → {p1} {b1}",
                "detail": f"从「{b0}」直接跳到「{b1}」，同集内没有过渡场",
                "fix": "若要保留这个时间跨度，在换场处给一个可见的时间标记"
                       "（灯已上/天光转色/更漏），并在光环境里写明",
            })
    return probs


# ---------------------------------------------------------------- L-05 在场断层

LEAVE_SELF = ("退下", "离开", "走出", "离去", "告退", "不见了", "消失", "先行")


def check_presence(ep, scenes, names):
    """本场后段才第一次露面的人——他是什么时候进的场。

    **只判场内，不跨场。** 跨场判必然误报：第 2 集「乱葬岗群戏 → 沈照走出乱葬岗」，
    赵横留在原地是正常的叙事收束，报成「消失」是噪音（实测 30 集 7 项全是这一种）。

    场内判据准得多：一个早就在这个故事里的人，不该在本场 70% 之后才被第一次提到。
    第 8 集正是如此——陆霜白镜头 15 就跃进了殿，8-2 里却到第 27/37 个动作句才「从暗处闪出」。

    再加一层约束降噪：**只判「本集更早的场次里已经出现过」的角色**。
    这样把「本场才登场的新人物」（救兵、新反派）排掉——他们后段出现是设计，不是缺陷。
    """
    probs = []
    seen_before: set[str] = set()
    FLASH = ("闪回", "回忆", "幻境", "梦境", "虚影")
    for sc in scenes:
        if any(w in sc.place for w in FLASH):
            # 闪回是另一个时空，上一场在场的人不该延续过来。
            seen_before = set()
        acts = sc.actions
        total = len(acts)
        if total >= 8:
            pos = {}
            for idx, a in enumerate(acts):
                for n in names:
                    if n in a:
                        pos.setdefault(n, idx)
            for n, idx in sorted(pos.items(), key=lambda kv: kv[1]):
                if idx / total <= 0.6 or n not in seen_before:
                    continue
                if any(f"{n}{w}" in a or f"{n}已{w}" in a
                       for a in acts for w in LEAVE_SELF):
                    continue
                probs.append({
                    "rule": "L-05", "ep": ep, "scene": sc.sc,
                    "quote": acts[idx][:26],
                    "detail": f"「{n}」在本集前面已经出场，本场却到第 {idx + 1}/{total} "
                              f"个动作句才第一次露面，前面 {idx} 句完全没有他",
                    "fix": f"给两到三处极轻的在场：位置（暗处/门边/画面边缘）＋一个动作，"
                           f"不给台词。若要让他真的不在，就在他上次出现的末尾写一句他去了哪",
                })
        # 短场也要记：第8集 8-1 只有 13 句，若是 5 句的短场漏记，
        # 下一场就查不出「他早就出场了」。
        seen_before |= set(pos) if total >= 8 else {
            n for n in names if any(n in a for a in acts)}
    return probs


# ---------------------------------------------------------------- 汇总

ORDER = ["L-01", "L-02", "L-03", "L-04", "L-05"]
RULE_NAME = {
    "L-01": "群像来历缺失", "L-02": "人数变化无交代", "L-03": "装备称谓互斥",
    "L-04": "场次时间跳变", "L-05": "在场角色断层",
}


def audit(script, ep, names):
    scenes = script.get(ep, [])
    if not scenes:
        return []
    probs = []
    probs += check_group_origin(ep, scenes)
    probs += check_count(ep, scenes)
    probs += check_equipment(ep, scenes)
    probs += check_time_jump(ep, scenes)
    probs += check_presence(ep, scenes, names)
    probs.sort(key=lambda p: (ORDER.index(p["rule"]), p["scene"]))
    return probs


def render_md(ep, scenes, probs) -> str:
    if not probs:
        return (f"## 第{ep}集：原文未发现可数缺口\n\n"
                f"（{len(scenes)} 场，五类判据全过。这只说明「可数的都对得上」，"
                f"因果与动机仍需读稿。）\n")
    out = [f"## 第{ep}集：原文缺口 {len(probs)} 项", ""]
    out.append("> 生成分镜时逐条标注在受影响镜头的「原文缺口」字段里；"
               "补法一律不改剧情、不加镜头。")
    out.append("")
    for p in probs:
        out.append(f"### {p['rule']} {RULE_NAME[p['rule']]}／{p['scene']}")
        out.append("")
        out.append(f"- 原文：`{p['quote']}`")
        out.append(f"- 问题：{p['detail']}")
        out.append(f"- 补法：{p['fix']}")
        out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    force_utf8_stdout()
    ap = argparse.ArgumentParser(description="原文逻辑审计（写分镜之前跑）")
    ap.add_argument("--script", required=True, help="剧本原文 txt（docx 先用 tools/extract_docx.py 抽）")
    ap.add_argument("--index", help="资产索引，用于取角色名池")
    ap.add_argument("--ep", type=int, help="只看某一集")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--markdown", action="store_true",
                    help="输出可贴进分镜稿的「原文缺口」清单（含补法建议）")
    args = ap.parse_args(argv)

    src = Path(args.script)
    if not src.exists():
        print(f"❌ 找不到剧本：{src}", file=sys.stderr)
        print("   docx 先用 tools/extract_docx.py 抽成 txt", file=sys.stderr)
        return 2
    script = parse_script(src)
    if not script:
        print(f"❌ 解析不到任何场次：{args.script}", file=sys.stderr)
        print("   检查是不是剧本原文格式（场头应为 `8-1 破庙外 日外`）", file=sys.stderr)
        return 2
    names = load_names(Path(args.index) if args.index else None, script)

    # 集号必须真的存在于剧本里。曾经 `--ep 99` 拿到空场列表，
    # 五类判据一条也没命中，输出「✅ 原文未发现可数缺口（1 集，五类判据全过）」——
    # 「没有这一集」被说成了「这一集没问题」，是最坏的一种通过。
    if args.ep and args.ep not in script:
        have = sorted(script)
        print(f"❌ 剧本里没有第{args.ep}集（现有 {have[0]}–{have[-1]} 集，共 {len(have)} 集）",
              file=sys.stderr)
        return 2

    eps = [args.ep] if args.ep else sorted(script)
    total = 0
    buf = []
    for ep in eps:
        probs = audit(script, ep, names)
        total += len(probs)
        if args.markdown:
            buf.append(render_md(ep, script[ep], probs))
        else:
            if not probs:
                continue
            buf.append(f"第{ep}集（{len(script[ep])} 场）：{len(probs)} 项")
            for p in probs:
                buf.append(f"  [{p['rule']}] {p['scene']} {RULE_NAME[p['rule']]}")
                buf.append(f"        原文：{p['quote'][:50]}")
                buf.append(f"        问题：{p['detail']}")
                buf.append(f"        补法：{p['fix']}")
            buf.append("")

    if args.format == "json":
        print(json.dumps({"episodes": eps, "total": total,
                          "problems": [p for ep in eps for p in audit(script, ep, names)]},
                         ensure_ascii=False, indent=2))
        return 1 if total else 0

    if not buf:
        print(f"✅ 原文未发现可数缺口（{len(eps)} 集，五类判据全过）")
    else:
        print("\n".join(buf))
        if not args.markdown:
            print(f"合计 {total} 项。加 --markdown 输出可贴进分镜稿的清单。")
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
