# -*- coding: utf-8 -*-
"""机位连切：同一 setup 连切两镜（W-40）。

为什么单独一族：`W-32` 管「同景别连串」——数的是景别重复、算的是疲劳；本族管
「两刀切出来的画面一模一样」——同一说话人、同一景别、同一运镜提示，连着切两镜，
观众看到的不是两个镜头，是同一个镜头抖了一下：跳切。

判据出处：
- `references/shot-grammar.md` §十八 S-02「禁一句台词一镜」：连续都是「一段一句台词 +
  同机位」＝站桩对话，必须插动作镜或换机位；
- `references/dialogue-and-offscreen.md` §回合制切镜：「同说话人连续 ≥2 镜＝站桩对话」。

**为什么只做这个窄口径**：`机位` 在本库稿里不是独立字段（40 集实测，镜头字段只有
body/dur/emo/end/focus/line/link/mv/n/plain/rng/size/sound/start），30° 线
（`shot-grammar.md` §七）判不了。能把「同一 setup」证成的只有三件事同时相同：
说话人、景别（含机位角度）、运镜提示（剥掉「（动机：…）」后逐字相同）。
同景别＋同运镜但换了说话人（正反打）不算——角度可能不同，八字段稿里同 setup 相邻
每集都有几十对，换说话人的全是合法覆盖。

**景别键取法**（两种稿形态的写法不一样，键必须归一，否则规则在批量口径上永远 0 命中）：
- 八字段 `.txt`：`景别` 行是「近景 / 平视（眼高） / 纵深透视构图，主体位于…」，
  取**前两段**＝景别＋机位角度；角度不同就不是同一 setup，正好用上这一段；
- 九字段 `.md`：`景别：近景` 是干净词，只有一段，键就是它自己。

**只在单元内相邻两镜判**：跨单元＝跨生成片段，中间隔着聚合与接缝处理，不在本稿的
可控范围；宁少报，不假报。八字段稿没有「生成单元」头（整集一个隐式单元），
相邻关系按整集算——这是已知的口径放宽，实测命中的 4 处都在同一场内。

实测：八字段 40 集 / 4325 镜 → **4 处 / 3 集**（第 24 集 S58→59、第 31 集 S11→12 与
S45→46、第 32 集 S84→85）；九字段 `生成稿/*_单元稿.md` → 5 处 / 4 集（多第 20 集
U12 S72→73）。全部是「近景 ＋ 短距推入面部后收住，焦点锁眼」连切两镜、只换台词，
是真的跳切。所以定**提示级**：不阻断，人看一眼改切听者 / 手部 / 物件，或换景别，
或把两句并进一镜。
"""
import re

# 运镜提示里的「（动机：…）」是给模型解释为什么这样运镜，不构成机位差异——
# 两镜动机不同、机位相同，仍然是跳切，所以比较前先剥掉。
MV_MOTIVE_RE = re.compile(r"（动机[^）]*）")

# 说话人：`完整台词 沈照（直述）："…"` 取到「沈照」。这里不复用 DLG_SPK_RE——
# 那条要求后面必带「（表演提示）」，而现役稿里也大量直接写「完整台词 沈照："…"」。
SPK_RE = re.compile(r"完整台词\s*([^：:（(]+)")

# 八字段稿的景别行分隔符：全角斜杠与半角斜杠都见过
SIZE_SEP_RE = re.compile(r"[/／]")

# 取景别＋机位角度两段；九字段稿只有一段，取到几段算几段
SIZE_PARTS = 2


def _size_key(sh):
    """景别键：八字段取「景别＋机位角度」，九字段取干净的景别词。"""
    parts = [t.strip() for t in SIZE_SEP_RE.split(sh.get("size") or "") if t.strip()]
    return "/".join(parts[:SIZE_PARTS])


def _mv_key(sh):
    return MV_MOTIVE_RE.sub("", sh.get("mv") or "").strip()


def check(lines, units, args, rep):
    for u in units:
        shots = u["shots"]
        for i in range(len(shots) - 1):
            a, b = shots[i], shots[i + 1]
            ma = SPK_RE.search(a.get("sound") or "")
            mb = SPK_RE.search(b.get("sound") or "")
            if not (ma and mb):
                continue                      # 两镜都得有台词，才谈得上「一句台词一镜」
            spk = ma.group(1).strip()
            if not spk or spk != mb.group(1).strip():
                continue                      # 换说话人＝正反打，不报
            size, mv = _size_key(a), _mv_key(a)
            if not size or not mv or size != _size_key(b) or mv != _mv_key(b):
                continue                      # 景别／角度／运镜任一不同，就不是同一 setup
            rep.w("W-40",
                  f"单元{u['no']:02d} 镜头{a['n']}→{b['n']}：{spk}连着两镜同一 setup"
                  f"（{size}｜{mv}）——同机位连切＝跳切，观众只看到画面抖了一下；"
                  f"改切听者/手部/物件，或换景别，或把两句并进一镜",
                  unit=u["no"], shot=b["n"], line=b["line"], key=spk)
