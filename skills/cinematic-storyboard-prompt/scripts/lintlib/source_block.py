# -*- coding: utf-8 -*-
"""剧本原文块（v2.2 引文层）：段落头之后、分镜表之前的那一段「原文」。

## 为什么要有它

v2 表格**没有「关联剧本」这一列**。台词只要没进「音效·台词」列，迁移之后就
一点痕迹都没有——画面描述只会写「以口型、呼吸与眼神承载这句台词」，而 `W-19`
只在画面明写这句时才报（第 10 集实测 12 镜只报得出 2 镜）。剩下的台词在成片
时静默消失，配音阶段才发现，返工最贵。

把原文贴在每段正文前，等于把「这一段的依据」摆在上游：人一眼能看出哪句没拆、
哪句被改写、哪句台词根本没进声音层。**它不是为了好看，是为了让丢词可见。**

## 身份边界（三条，越界就变成双真源）

1. **引文层，不是提示词**：解析时不进 `unit["text"]`，所有既有规则（W-14/W-17/
   W-20…）都扫不到它，因此加入它不会改变任何既有规则的输出。
2. **只读**：原文永远是依据，不是可以回改的分镜。发现原文与画面打架，改分镜或
   走「原文缺口」流程（P-10/W-21），**不许就地改原文**。
3. **来源可追溯**：由八字段原稿的「关联剧本」字段按镜序拼接而成，可能有重复
   与省略——逐字以散文剧本 docx 为准。所以标签写「原文·镜 a–b」而不写「剧本原文」，
   不做逐字承诺。

## 拼接为什么要去重叠

原稿每镜的「关联剧本」是连续切片，相邻镜常有重叠（上一镜末句被下一镜重复引用）。
直接相加会出现「……他抬起头。他抬起头。」这种复制痕迹，人读着别扭，台词统计
还会把同一句算两遍。所以按「最长后缀=前缀」合并（≥3 字），并记录每镜在合并
文本里的区间——台词定位到镜号靠的就是这张区间表。
"""
from __future__ import annotations

import re

# 「角色/表演提示 + 说话动词 + 引号」才算台词。只认引号会把「脚下又是一声“咔嚓”」
# （拟声）当台词——第 08 集实测 4 镜中招。这条正则与 to_v2.py 的漏词审计同源，
# 所以挪到这里做单一真源：两处各写一份，早晚会漂。
_SPEAK_VERB = (r"(?:道|说|问|吼|喊|叫|喝|骂|笑|答|开口|低语|沉声|冷声|低声|失声|"
               r"嘶吼|声音发紧|故意拖延|从牙缝里挤出)")
SPEECH_RE = re.compile(
    rf"(?P<pre>[^：:“”\"]{{0,16}}?){_SPEAK_VERB}[：:]?\s*[“\"](?P<line>[^”\"]+)[”\"]")

# 声音层的台词：「完整台词 沈照（直述）："内容"」。v2 把这句写在表格格子里，
# 所以这里只认「完整台词…引号」，不要求行首。
# 闭合引号是**可选**的：表格单元有长度上限，早期迁移把 `"这世上有一种功法，以纯阳内力…`
# 截断在没有右引号的地方。要求闭合会把这些镜判成「一句都没收」，明明台词就在格子里。
SOUND_LINE_RE = re.compile(r"完整台词[^：:\n]{0,24}[：:]\s*[“\"]([^”\"]+)[”\"]?")

TAG = "原文"

# 剧本原文（`work/剧本原文.txt`）是 docx 抽出来的，每段带 `[Normal]` / `[Heading 1]`
# 前缀。`--source` 拿它做逐字核对，这些标记不属于原文，不剥掉会让每一句都差几个字符。
_DOCX_TAG_RE = re.compile(r"^\s*\[(?:Normal|Heading\s*\d+)\]\s?", re.M)


def strip_docx_tags(text: str) -> str:
    """剥掉 docx 抽取残留的 `[Normal]` / `[Heading N]` 段前缀。"""
    return _DOCX_TAG_RE.sub("", text or "")


# ---------------------------------------------------------------- 拼接

def merge_fragments(pairs, min_overlap: int = 3):
    """[(镜号, 剧本片段)] → (合并文本, [(镜号, 起, 止)])。

    三种情况：
      · 片段已完整出现在累积文本里（重复引用上一镜）→ 不追加，只登记区间
      · 片段前缀与累积文本后缀重叠 → 只补重叠之后的部分
      · 无重叠 → 直接接上（中文不加分隔符，剧本本身就是连读的）
    """
    out = ""
    spans: list[list[int]] = []
    for n, frag in pairs:
        frag = (frag or "").strip()
        if not frag:
            continue
        if not out:
            out = frag
            spans.append([n, 0, len(frag)])
            continue
        pos = out.find(frag)
        if pos >= 0:
            spans.append([n, pos, pos + len(frag)])
            continue
        k = 0
        for L in range(min(len(frag), 60), min_overlap - 1, -1):
            if out.endswith(frag[:L]):
                k = L
                break
        start = len(out) - k
        out += frag[k:]
        spans.append([n, start, len(out)])
    return out, spans


def _sentences(text: str) -> list[str]:
    """按句末标点断句，**但不在引号内断**。

    踩过的坑：`赵横大笑道：“你？一个经脉尽断的废人？”` 按 `？` 切开会把台词劈成两半，
    第二行开头孤零零一个右引号——原文块一断错，读者就看不出这是同一句话，
    台词对拍也会把一句算成两句。
    """
    out, buf, depth = [], "", 0
    for ch in text:
        buf += ch
        if ch in "“「『":
            depth += 1
        elif ch in "”」』":
            depth = max(0, depth - 1)
        elif ch in "。！？；" and depth == 0:
            out.append(buf)
            buf = ""
    if buf.strip():
        out.append(buf)
    return out


def wrap(text: str, width: int = 60) -> list[str]:
    """每行约 60 字。太长的单行让人读不进、review 时也没法逐句指认。

    单句本身超过 width 时独占一行，**不硬切**——中文硬切会断在词中间，
    比行长难看得多。
    """
    out, buf = [], ""
    for seg in _sentences(text):
        seg = seg.strip()
        if not seg:
            continue
        if buf and len(buf) + len(seg) > width:
            out.append(buf)
            buf = seg
        else:
            buf += seg
    if buf:
        out.append(buf)
    return out or [""]


def render(n0: int, n1: int, pairs) -> list[str]:
    """生成原文块（若干行，均以 `> ` 开头）。pairs 为空时写一句明说，不留空白。"""
    tag = f"> 〔{TAG}·镜 {n0}–{n1}〕"
    text, _spans = merge_fragments(pairs)
    if not text:
        return [tag + "（源稿「关联剧本」为空，无可引原文）"]
    return [tag] + ["> " + s for s in wrap(text)]


# ---------------------------------------------------------------- 解析侧

def parse_block(raw_lines) -> dict:
    """把原文块的多行正文还原成 {text, spans, n0, n1}。

    区间表在 lint 侧要重建——稿子里只有合并后的文本，没有 offset。
    重建方式：按 `> ` 行顺序拼回，再用「镜号区间」等分是错的（各镜长短不一），
    所以这里不重建精确区间，定位靠 `locate()`：先按句找镜号锚点，找不到就退回段落首镜。
    """
    body = []
    for l in raw_lines:
        s = l.strip()
        if s.startswith(">"):
            s = s[1:].strip()
        body.append(s)
    return {"text": "".join(body)}


def speech_hits(text: str):
    """[(起点, 台词内容)]。说话人由调用方按 `pre` 里的最近角色名推断。"""
    return [(m.start(), m.group("pre"), m.group("line")) for m in SPEECH_RE.finditer(text)]


def speaker_of(text: str, pos: int, names) -> str | None:
    """台词前文里**最后出现**的角色名 = 说话人。

    「沈照攥拳。赵横冷笑：“……”」要判给赵横，不是沈照——所以取 rfind 最大者。
    """
    best = None
    for n in names or ():
        p = text.rfind(n, 0, pos + 16)
        if p >= 0 and (best is None or p > best[1]):
            best = (n, p)
    return best[0] if best else None


def norm_line(s: str) -> str:
    """比对用归一化：去引号、标点、空白。台词比对的是「同一句话」，不是同一排版。"""
    return re.sub(r"[“”\"「」『』，。、！？…·\s]", "", s or "")


def same_line(a: str, b: str) -> bool:
    """两句是否同一句。容忍迁移时被截断的写法（`这世上有一种功法，以纯阳内力…`）。

    截断判定要求前缀 ≥8 字：太短的前缀（「我不会」）会把两句无关台词判成同一句。
    """
    x, y = norm_line(a), norm_line(b)
    if not x or not y:
        return False
    if x == y:
        return True
    short, long_ = (x, y) if len(x) <= len(y) else (y, x)
    return len(short) >= 8 and long_.startswith(short)
