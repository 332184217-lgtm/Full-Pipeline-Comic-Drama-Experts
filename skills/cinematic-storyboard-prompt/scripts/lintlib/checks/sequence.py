# -*- coding: utf-8 -*-
"""镜序层：同景别连串 + 每集场数。

为什么单独一族：`W-07` 管「人数变不变」、`P-08` 管「切几刀」，都不管**切出来的
刀口长得是不是一样**。连续四个近景，观众得不到新信息，只觉得在拖延——
镜头在动、画面没变，这是漫剧最容易犯的「假节奏」。

阈值依据 `references/shot-grammar.md`：
- §二「景别重复即疲劳：连续 3 个同景别必须换」——所以限值取 **3**，第 4 个才违规；
  同节「同景别等长镜串…**忌超 3 镜**」说的是同一件事，两条互相印证。
- §二「**特写串收紧**：连续特写 ≤2 即插中景/全身缓冲」——特写档限值取 **2**。

**跨场不算连串**：上一场以特写收、下一场以特写起，是两场各自的收尾与起手，
不是串。所以先按场切段再统计。

场界有四个来源，优先级从高到低（每一条都是真实稿子里见过的写法）：
1. `--scenes` 参数给的镜号区间——人工指定，最可信；
2. 独立场头行（`2-1 门外 夜 外`）——`.txt` 八字段老稿的写法，逐镜位置明确；
3. **单元头里的场号**（`### 生成单元 05 ｜ … ｜ 场 31-2 裴敬府邸地下密室`）——
   40 集 `.md` 单元稿全是这种写法，**没有独立场头行**；它只说「这一段属于哪场」，
   不划分镜，所以排在 2 之后；
4. 都没有时按单元各自一段，并**披露**「跨单元连串未统计」——宁少报，不假报。

第 3 条是本轮补的：初版只认场头行，结果在 40 集现役 `.md` 稿上 W-36 一次都报不出来、
W-32 每次都要打「按场切分的统计未执行」——闸门通电不接地。两种写法都要认，
人才不用记「这次是什么格式」。
"""
import bisect
import re

from ..conditions import TIER_NAME, subjects, tier
from ..parser import collect_names
from ..patterns import SCENE_HEAD_RE

# 档位 → 允许的最长连串
TIER_LIMIT = {7: 2}          # 特写档（7 特写 / 8 大特写）：2 连可以，3 连必断
DEFAULT_LIMIT = 3            # 其余档：3 连可以，4 连必断

# 单元头尾部的场号：`场 31-2 裴敬府邸地下密室` → `31-2`
SCENE_NO_RE = re.compile(r"场\s*(\d+-\d+)")

# 每集场数上限（W-36）：`script-to-shot.md`「每集场景转换 ≤3 次」→ 场数上限 4。
# 来源是微短剧（90 秒）的经验值；2 分钟集比它长一倍，仍按 4 卡住——
# 实测 40 集里 4 场已是 P97（3 集），只有第 31 集群戏到 6 场。这不是「不能写群戏」，
# 是「一场戏该在哪个空间发生变化」没想清时，用换场掩盖了场内的失败。
SCENE_MAX = 4


def _unit_scene(u):
    """单元头里的场号；没有返回空串。"""
    m = SCENE_NO_RE.search(u.get("scene") or "")
    return m.group(1) if m else ""


def _arg_bars(args):
    """`--scenes "1-1:1-35,1-2:36-81"` → [(1, 35), (36, 81)]；写法不对返回 None。"""
    if not args.scenes:
        return None
    out = []
    for part in args.scenes.split(","):
        try:
            _k, rng = part.split(":")
            lo, hi = rng.split("-")
            out.append((int(lo), int(hi)))
        except ValueError:
            return None             # 写法不对由 P-07 报，这里不重复报
    return out


def _line_key(shot_line, bars):
    """按镜号区间判段：命中的区间序号；不在任何区间里返回 -1（每镜自成一串）。"""
    for k, (lo, hi) in enumerate(bars):
        if lo <= shot_line <= hi:
            return k
    return -1


def _scene_count(units, lines):
    """本集几场：优先独立场头行（逐镜可数），其次单元头场号；都没有返回 (None, None)。

    为什么场头行优先：一个单元头只有一个场号，装不下「单元里换了 3 场」这种情况；
    场头行是逐行的，永远是更细的那个读数。两者冲突时取细的。

    与切段方式解耦：`--scenes` 给的是镜号区间，数区间个数得到的是「给了几段」，
    不是「戏发生在几个地方」——拿它当场数会得出与稿子无关的数字。
    """
    heads = [i for i, l in enumerate(lines, 1) if SCENE_HEAD_RE.match(l.strip())]
    if heads:
        return len(heads), "head"
    keys = [_unit_scene(u) for u in units]
    seen = []
    for k in keys:
        if k and (not seen or seen[-1] != k):
            seen.append(k)
    if seen:
        return len(seen), "unit"
    return None, None


def segments(units, lines, args):
    """把全稿镜头按场切成 [(段号, 段内镜头)]，段内保持镜序、可跨单元。

    返回 (段列表, mode)。mode 说明用的是哪一级场界，供 check 决定要不要披露口径。
    **刀口层（`cut.py` 的景别跳跃 / 连续固定）直接复用本函数**——同一份稿只能有
    一套场界，两个族各切一次，切法迟早会不一样。
    """
    # ① --scenes：按镜号区间
    bars = _arg_bars(args)
    if bars:
        segs = {}
        for u in units:
            for sh in u["shots"]:
                k = _line_key(sh.get("line") or 0, bars)
                if k < 0:
                    continue
                segs.setdefault(k, []).append((u, sh))
        return ([segs[k] for k in sorted(segs)], "arg")

    # ② 独立场头行：按行号切。位置明确、逐镜可判，比单元头的场号更细，
    #    所以两者同时存在时以它为准（单元头只说「这一段属于哪场」，不划分镜）。
    heads = [i for i, l in enumerate(lines, 1) if SCENE_HEAD_RE.match(l.strip())]
    if heads:
        segs = {}
        for u in units:
            for sh in u["shots"]:
                k = bisect.bisect_right(heads, sh.get("line") or 0)
                segs.setdefault(k, []).append((u, sh))
        return ([segs[k] for k in sorted(segs)], "head")

    # ③ 单元头场号：同场号视为同一场（相邻单元常同场，要并段）。
    #    现役 40 集 `.md` 单元稿没有独立场头行，场号只在这里。
    keys = [_unit_scene(u) for u in units]
    if any(keys):
        order, cur = [], None
        for u, k in zip(units, keys):
            if not u["shots"]:
                continue
            if not k:                       # 该单元没写场号：自成一段，不与邻段合并
                order.append([(u, sh) for sh in u["shots"]])
                cur = None
                continue
            if k != cur:
                order.append([])
                cur = k
            order[-1].extend((u, sh) for sh in u["shots"])
        return (order, "unit")

    # ④ 都没有：每单元一段（单元本身就是合理的阅读段），披露跨单元未统计
    return ([[(u, sh) for sh in u["shots"]] for u in units if u["shots"]], "unit-only")


def check(lines, units, args, rep):
    segs, mode = segments(units, lines, args)
    n_scene, _src = _scene_count(units, lines)

    # 口径收窄必须说出来。「没说」与「没问题」在报告里长得一样，是本库最贵的一类 bug。
    if mode == "unit-only":
        rep.coverage.append(
            ("W-32", "跨单元的连串未统计（既没有场号也没有场头行）"
                     "——按单元各自成段，两个单元接缝处的同景别不会被告警，结果偏少", True))

    if n_scene is None:
        rep.coverage.append(
            ("W-36", "场数未统计（既没有单元头场号，也没有场头行）"
                     "——本稿没有可识别的场界，无法判断一集是否装得下这么多空间变化", True))
    elif n_scene > SCENE_MAX:
        rep.w("W-36",
              f"本集 {n_scene} 场（上限 {SCENE_MAX}）——场景转换 {n_scene - 1} 次，"
              f"2 分钟装不下这么多空间变化。先问「哪几场其实是同一场、只是换了个说法」，"
              f"把能合的并在场内解决；群戏确需多空间时，写明每场各解决哪一件不同的事",
              key="scene-count")

    names = collect_names(lines)
    # 主体条件只在「本稿真的写了主体」时可用。八字段老稿没有 `焦点` 字段，
    # 主体恒为空——此时若仍按 (档位, 主体) 切，所有镜的主体都是空集，等价于
    # 没加条件，但报告上看不出来。所以：判不了就说判不了。
    has_subj = any(subjects(sh, names)[0] for u in units for sh in u["shots"])
    if not has_subj:
        rep.coverage.append(
            ("W-32", "「同主体」条件未生效（本稿没有任何一镜的焦点含角色名）"
                     "——按同档连串直接统计，正反打的对切会被算成重复，结果偏多", True))
    for seg in segs:
        # 串的定义是「同档 **且** 同主体」。为什么必须带主体：
        # 正反打（近景 A ／ 近景 B ／ 近景 A ／ 近景 B）在景别上是四连，但它每切一刀
        # 都换了人——观众每镜都拿到新信息，不是疲劳。不带主体条件，W-32 会把
        # 全剧最常见的合法写法报成缺陷（实测占 65%）。判据原文「连续 3 个同景别必须换」
        # 的前提本就是「同一个人被反复拍」；换人了就不叫"没换"。
        seq = [(u, sh, tier(sh.get("size")),
                subjects(sh, names)[0] if has_subj else frozenset()) for u, sh in seg]
        i = 0
        while i < len(seq):
            t, sub = seq[i][2], seq[i][3]
            j = i
            while (j + 1 < len(seq) and t is not None
                   and seq[j + 1][2] == t and seq[j + 1][3] == sub):
                j += 1
            run = j - i + 1
            if t is not None:
                limit = TIER_LIMIT.get(t, DEFAULT_LIMIT)
                if run > limit:
                    a, b = seq[i][1]["n"], seq[j][1]["n"]
                    u0, u1 = seq[i][0]["no"], seq[j][0]["no"]
                    where = (f"单元{u0:02d}" if u0 == u1 else f"单元{u0:02d}–{u1:02d}")
                    who = ("、".join(sorted(sub)[:2]) + "（同一主体）") if sub else "同一对象"
                    rep.w("W-32",
                          f"{where} 镜头{a}–{b}：连续 {run} 个"
                          f"{TIER_NAME.get(t, '同档')}，{who}（上限 {limit}）"
                          f"——景别重复即疲劳，镜头在动但画面没变；"
                          f"在串中插一个不同档（特写串插中景/全身，中景串插全景或特写），"
                          f"或换到另一主体的反应镜上",
                          unit=u0, shot=a, line=seq[i][1].get("line"),
                          key=f"tier{t}")
            i = j + 1
