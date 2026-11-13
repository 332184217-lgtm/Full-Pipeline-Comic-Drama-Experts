#!/usr/bin/env python3
"""剧本 ↔ 分镜 一致性审计：查分镜有没有编造原文不存在的人与剧情。

背景：分镜的「关联剧本」字段不是逐字摘录，是二次改写。改写本身正常（把叙述
拆成可拍的镜头），但有两类越界必须拦：

  1. **台词归属错**：剧本里是甲的内心 OS，分镜写成乙开口
     —— 第26集 26-1 Shot 9，剧本是「【内心OS：沈照】上钩了。」，
        分镜写成「沈青松心中冷冷道："上钩了。"」，人换了。
  2. **具名人物凭空加戏**：剧本只写「台下众人屏息」，分镜给萧浪、陆霜白、
     武当长老各自安排了具体反应 —— 观众会以为这里有剧情，实际没有。

这两类结构检查（编号、lint、资产映射）都查不出来，只能对着原文读。

用法：
    python audit_fidelity.py --script work/剧本原文.txt --board 照雪行40集分镜
    python audit_fidelity.py --script ... --board ... --ep 26     # 只看一集
    python audit_fidelity.py --script ... --board ... --format json

剧本格式（本工具认的）：
    第26集
    26-1 武林大会擂台 日外
    △ 王如晏缓缓站起身。
    王如晏（朗声）： 这位少侠好身手。
    【内心OS：沈照】上钩了。
    【台词：刀疤脸：死吧！】
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

# 同目录共用常量：速度词时长区间、中文数字、说话人尾缀。
# 这些原本在每个脚本各抄一份，两份数据早晚会漂，抽到 `_shared.py`。
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from _shared import clean_speaker, force_utf8_stdout, read_text_any  # noqa: E402

import argparse
import difflib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

# ---- 剧本侧
EP_RE = re.compile(r"^第(\d+)集\s*$")
# 场头最后一段是「时间+内外」的合并串，不只「日外/夜内」——第27集是「黄昏外」，
# 只认日夜会把整场漏掉，连带整场台词全被判成「剧本没有」。
SCENE_RE = re.compile(
    r"^(\d+)-(\d+)\s+(.+?)\s+"
    r"((?:日|夜|黄昏|清晨|黎明|傍晚|凌晨|正午|午后|晨|暮)(?:内|外)?)\s*$")
# 台词三种写法：`角色（提示）： 台词` / `角色： 台词` / `【内心OS：角色】台词` / `【台词：角色：台词】`
LINE_RE = re.compile(r"^([\u4e00-\u9fa5A-Za-z0-9]{1,8})\s*(?:[（(][^）)]*[）)])?\s*[：:]\s*(.+)$")
# 这些前缀不是说话人，是镜头/技术标记
NOT_SPEAKER = {"音效", "音", "画面", "镜头", "字幕", "画外", "全景", "特写", "近景",
               "中景", "远景", "俯拍", "仰拍", "大特写", "中近景", "时间", "地点", "人物"}
OS_RE = re.compile(r"^【内心OS[：:]\s*([^】]+)】\s*(.*)$")
# 第8集实测变体：`【内心 OS：赵横：这小子在耍什么花样？】`——「内心」与「OS」之间
# 有空格，且说话人与台词**都**在括号内。原 OS_RE 匹配不到，这句 OS 就从剧本端
# 台词表里消失，分镜端如实转写反而被报「台词不存在」——把「工具没读到」判成
# 「剧本里没有」，正是静默失败审计拦过的那类病。
OS_INLINE_RE = re.compile(r"^【内心\s*OS[：:]\s*([^：:】]{1,8})[：:]\s*([^】]*)】\s*$")
# 两种写法：`【台词：沈照】别硬接他的掌！`（台词在括号外）与 `【台词：刀疤脸：死吧！】`
Q_RE = re.compile(r"^【台词[：:]\s*([^】]+)】\s*(.*)$")
# 正文里夹带的镜头提示行：`【内心OS镜头】沈青松继续："但现在还不能说破。"`
# 这类行常与正文的 `【内心OS：沈照】` 打架——同一句话两个归属。必须读进来，
# 否则会把「剧本自己矛盾」误判成「分镜写错」。
# 附带脚本区里的台词：`沈青松（OS）："照儿的记忆……"`、`【内心OS镜头】沈青松继续："……"`
ALT_RE = re.compile(r'([\u4e00-\u9fa5]{2,6}(?:继续|道|说)?)\s*(?:[（(][^）)]*[）)])?\s*[：:]\s*[\u201c"](.+?)[\u201d"]')
CAM_RE = re.compile(r'^【[^】]*镜头】\s*([^：:\u201c\u201d"]{1,10}?)\s*(?:继续|道|说|问)?\s*[：:]\s*(.+)$')

# ---- 分镜侧
SHOT_RE = re.compile(r"^镜头编号\s*(?:[（(][^）)]*[）)])?\s*[：:]\s*(?:Shot\s*)?(\d+)", re.I)
CAST_RE = re.compile(r"^出场人物\s*[：:]\s*(.+)$")
DESC_RE = re.compile(r"^画面描述\s*(?:[（(][^）)]*[）)])?\s*[：:]\s*(.+)$")
REL_RE = re.compile(r"^关联剧本\s*(?:[（(][^）)]*[）)])?\s*[：:]\s*(.+)$")
# `完整台词 王如晏（直述）："……"`，角色可能带空格
DLG_RE = re.compile(r"完整台词\s*([^（(：:]{1,10}?)\s*[（(]([^）)]*)[）)]\s*[：:]\s*[\"“](.+?)[\"”]")

PUNCT = re.compile(r"[【】\[\]（）()“”\"'‘’、，,。.！!？?：:；;—\-…\s]")

# 只有这两类计入退出码：分镜里出现「剧本没有的台词」＝编造，是硬错。
# 其余（说话人缺失、人物跨场、缺场/多场…）是提示级，退出码为 0 **不代表没问题**，
# 所以渲染时会把「有多少项没计入」明写出来，避免 CI 拿退出码当合格证。
BLOCKING = ("台词归属错", "台词不存在")

# 分镜写说话人时常带动作尾缀：「沈照道（直述）」= 沈照说。比对人名要剥掉。




def norm(s: str) -> str:
    """归一化：去标点空白，用于跨稿比对。"""
    return PUNCT.sub("", s or "")


def read_text(path: Path) -> str:
    """读剧本/分镜。.docx 真解析，编码逐级严格尝试。

    **原来这里是个假分支**：判到 `.docx` 只 `import extract_docx` 却从不调用，
    接着照旧 `read_text(errors="replace")` 去读 zip 二进制。结果是
    「剧本 0 场 / 台词 0 条」，然后报出 9 项「台词不存在（最相近 0%）」——
    零数据被当成「剧本里没有」，全部判成编造。**读失败必须当场失败**。
    """
    return read_text_any(path)


# ---------------------------------------------------------------- 剧本

def parse_script(path: Path):
    """返回 (scenes, dialogues, alt)。

    scenes: {(集, 场号): {"text": 归一化全文, "raw": [行], "cast": [...]}}
    dialogues: [(集, 场号, 说话人, 归一化台词)]
    """
    scenes: dict[tuple[int, str], dict] = {}
    dialogues: list[tuple[int, str, str, str]] = []
    alt: list[tuple[int, str, str, str]] = []   # 附带脚本区的另一版台词，只用于冲突判定
    strip_tag = re.compile(r"^\[[^\]]+\]\s*")
    cur_ep = None
    cur_sc = None
    in_spec = False          # 是否在读「附带的创作说明/分镜脚本」区
    for raw in read_text(path).splitlines():
        line = strip_tag.sub("", raw.strip())
        if not line:
            continue
        # 剧本 docx 每集正文后面还附一段「分镜脚本 / 创作说明」，格式是 `# 第N集《标题》`。
        # 那段里的台词说话人可能与正文冲突（第04集正文是「沈照（OS）」，
        # 附带脚本写成「沈青松（OS）」）。混着读会把正确的那条盖掉，必须切掉。
        if line.startswith("#"):
            in_spec = True
            continue
        m = EP_RE.match(line)
        if m:
            cur_ep, cur_sc = int(m.group(1)), None
            in_spec = False
            continue
        m = SCENE_RE.match(line)
        if m and cur_ep:
            cur_sc = f"{m.group(1)}-{m.group(2)}"
            if in_spec:            # 脚本区的场头只用来定位，不建场、不进正文
                continue
            scenes.setdefault((cur_ep, cur_sc),
                              {"raw": [], "cast": [], "place": m.group(3), "tod": m.group(4)})
            continue
        if in_spec:
            for spk, txt in ALT_RE.findall(line):
                alt.append((cur_ep, cur_sc or "?", clean_speaker(spk), norm(txt)))
            continue
        if cur_ep is None or cur_sc is None:
            continue
        sc = scenes.setdefault((cur_ep, cur_sc),
                               {"raw": [], "cast": [], "place": "", "tod": ""})
        if line.startswith(("#", "**", "---", "（本集完）")):
            continue
        sc["raw"].append(line)
        m = OS_RE.match(line)
        if m:
            dialogues.append((cur_ep, cur_sc, m.group(1).strip(), norm(m.group(2))))
            continue
        m = OS_INLINE_RE.match(line)
        if m:
            dialogues.append((cur_ep, cur_sc, clean_speaker(m.group(1)), norm(m.group(2))))
            continue
        m = Q_RE.match(line)
        if m:
            who, body = m.group(1).strip(), m.group(2).strip()
            if not body and "：" in who:
                who, body = [x.strip() for x in who.split("：", 1)]
            elif not body and ":" in who:
                who, body = [x.strip() for x in who.split(":", 1)]
            dialogues.append((cur_ep, cur_sc, who, norm(body)))
            continue
        m = CAM_RE.match(line)
        if m:
            dialogues.append((cur_ep, cur_sc, m.group(1).strip(), norm(m.group(2))))
            continue
        if not line.startswith("△"):
            m = LINE_RE.match(line)
            if m and m.group(1) not in NOT_SPEAKER and not m.group(2).startswith("//"):
                dialogues.append((cur_ep, cur_sc, m.group(1).strip(), norm(m.group(2))))
    for k, v in scenes.items():
        v["text"] = norm(" ".join(v["raw"]))
    return scenes, dialogues, alt


# ---------------------------------------------------------------- 分镜

def parse_board(directory: Path):
    """返回 (board, shots_by_ep)。

    board: {(集, 场号): {"cast": [...], "desc": [...], "rel": [...]}}
    """
    board: dict[tuple[int, str], dict] = {}
    for p in sorted(directory.glob("第*集_分镜.txt")):
        m = re.search(r"第(\d+)集", p.name)
        if not m:
            continue
        ep = int(m.group(1))
        cur = None
        for line in read_text_any(p).splitlines():
            s = line.strip()
            m2 = re.match(r"^(\d+)-(\d+)\s+\S+\s+\S{1,6}\s*$", s)
            if m2:
                cur = f"{m2.group(1)}-{m2.group(2)}"
                board.setdefault((ep, cur), {"cast": "", "desc": [], "rel": [], "dialogue": []})
                continue
            if cur is None:
                continue
            d = board[(ep, cur)]
            m2 = CAST_RE.match(s)
            if m2:
                d["cast"] = m2.group(1)
                continue
            m2 = DESC_RE.match(s)
            if m2:
                d["desc"].append(m2.group(1))
                continue
            m2 = REL_RE.match(s)
            if m2:
                d["rel"].append(m2.group(1))
                continue
            for spk, kind, txt in DLG_RE.findall(s):
                d["dialogue"].append((clean_speaker(spk), kind.strip(), txt.strip()))
    return board


# ---------------------------------------------------------------- 检查

def match_char(spk: str, names: set[str]):
    """把分镜的说话人写法对到角色名。对不上说明写的是表演提示，不是人名。

    `霜白` → 陆霜白（简称）；`赵横道` → 赵横（尾缀已在 clean_speaker 剥掉）；
    `低喝` / `冷笑` / `目光一厉` → None——这些是提示语，不是说话人。
    """
    if not spk:
        return None
    if spk in names:
        return spk
    for n in sorted(names, key=len, reverse=True):
        if n in spk or spk in n:
            return n
    return None


def check_dialogue(scenes, dialogues, board, names, alt=()):
    """台词归属：分镜说某角色讲某句，剧本里这句是不是他讲的。"""
    problems = []
    no_speaker = []
    # 台词归一化索引：(集) → [(说话人, 台词)]
    idx: dict[int, list[tuple[str, str]]] = defaultdict(list)
    for ep, _sc, spk, txt in dialogues:
        if txt:
            idx[ep].append((spk, txt))
    alt_idx: dict[int, list[tuple[str, str]]] = defaultdict(list)
    for ep, _sc, spk, txt in alt:
        if txt:
            alt_idx[ep].append((spk, txt))

    for (ep, sc), d in sorted(board.items()):
        for spk, kind, txt in d["dialogue"]:
            t = norm(txt)
            if len(t) < 4:
                continue
            who = match_char(spk, names)
            pool = idx.get(ep, [])
            # 先在本场找，找不到再全剧找（台词可能被挪场，这本身也是问题）
            same = [(s, x) for s, x in pool if t[:10] in x or x[:10] in t]
            if not same:
                # 正文里没有，但剧本自带的镜头稿里有 → 算「剧本有」，不算编造
                alt_same = [(s2, x) for s2, x in alt_idx.get(ep, [])
                            if t[:10] in x or x[:10] in t]
                if alt_same:
                    if who and any(who in s2 or s2 in who for s2, _ in alt_same):
                        continue
                    problems.append({
                        "type": "剧本内部矛盾", "ep": ep, "scene": sc, "who": who or spk,
                        "detail": f"「{txt[:16]}」只在剧本的镜头稿里，写的是"
                                  f"「{'、'.join(sorted({s2 for s2, _ in alt_same}))}」——"
                                  f"正文没有这句，分镜取了镜头稿版",
                        "text": txt,
                    })
                    continue
                # 区分「改写」与「凭空编造」：找全剧最相似的一句
                best = (0.0, "", "")
                for s, x in pool:
                    r = difflib.SequenceMatcher(None, t, x).ratio()
                    if r > best[0]:
                        best = (r, s, x)
                if best[0] >= 0.55:
                    problems.append({
                        "type": "台词改写", "ep": ep, "scene": sc, "who": spk,
                        "detail": f"剧本是「{best[1]}：{best[2][:20]}」，分镜改成"
                                  f"「{spk}：{txt[:18]}」（相似度 {best[0]:.0%}）", "text": txt,
                    })
                else:
                    problems.append({
                        "type": "台词不存在", "ep": ep, "scene": sc, "who": spk,
                        "detail": f"剧本第{ep}集找不到这句，最相近的也只有 {best[0]:.0%}："
                                  f"「{txt[:26]}」", "text": txt,
                    })
                continue
            speakers = sorted({s for s, _ in same})
            real = "、".join(speakers)
            if who is None:
                # 分镜这一格写的是表演提示（低喝/冷笑/目光一厉），投喂时模型不知道谁说话
                no_speaker.append({
                    "type": "说话人缺失", "ep": ep, "scene": sc, "who": spk,
                    "detail": f"分镜只写了「{spk}」，剧本里是「{real}」：「{txt[:24]}」",
                    "text": txt,
                })
                continue
            if any(who in s or s in who for s in speakers):
                continue                     # 正文里这个人确实说过这句，算对上
            # 正文没写他，但剧本附带的「分镜脚本」那一版写的是他 → 剧本自己两版打架
            alt_spk = {spk2 for spk2, x in alt_idx.get(ep, [])
                       if t[:8] in x or x[:8] in t}
            if alt_spk and any(who in a or a in who for a in alt_spk):
                problems.append({
                    "type": "剧本内部矛盾", "ep": ep, "scene": sc, "who": who,
                    "detail": f"「{txt[:16]}」正文写「{real}」，剧本附带的镜头脚本写"
                              f"「{'、'.join(sorted(alt_spk))}」，分镜取了后者——需人定",
                    "text": txt,
                })
                continue
            if len(speakers) > 1:
                problems.append({
                    "type": "剧本内部矛盾", "ep": ep, "scene": sc, "who": who,
                    "detail": f"同一句「{txt[:18]}」剧本里出现两次，说话人分别写"
                              f"「{real}」；分镜取了「{who}」——需人定哪个对",
                    "text": txt,
                })
                continue
            if True:
                problems.append({
                    "type": "台词归属错", "ep": ep, "scene": sc, "who": spk,
                    "detail": f"剧本里是「{real}」说的，分镜写成「{spk}」：「{txt[:26]}」",
                    "text": txt,
                })
    return problems + no_speaker


MENTION_CTX = ("如出一辙", "一样", "相似", "像是", "如同", "仿佛", "说起", "提及",
               "想起", "提到", "记得", "像极了")


def _only_mentioned(text: str, name: str, span: int = 14) -> bool:
    """名字只出现在比较/提及句里，不算这个人入画。"""
    start, found = 0, False
    while True:
        i = text.find(name, start)
        if i < 0:
            return found          # 每次出现都带比较词才算「只是被提及」
        found = True
        if not any(w in text[max(0, i - span):i + len(name) + span] for w in MENTION_CTX):
            return False
        start = i + len(name)


def check_cast(scenes, board, name_pool):
    """具名人物：分镜画面描述里出现、剧本里却没有这个人。

    分两档，因为分镜普遍把连续 2–3 场并成一场（第18集把 18-2/18-3 并了），
    按场比对会把「并场」全判成编造：
      · **全剧无此人** → 真编造，必须删（阻断）
      · 全集有、本场无 → 多为并场，提示即可
    """
    pool = sorted(name_pool, key=len, reverse=True)
    # 闪回/回忆：原文没有这一段，但素材来自前作，不是凭空造人。单独一档。
    FLASH = ("闪回", "回忆", "叠画", "当年", "二十年前", "十年前", "幼年", "年幼",
             "曾经", "往事", "幻境", "虚影", "梦中", "记忆")
    ep_text: dict[int, str] = defaultdict(str)
    for (ep, _sc), v in scenes.items():
        ep_text[ep] += v["text"]
    problems = []
    for (ep, sc), d in sorted(board.items()):
        src = scenes.get((ep, sc))
        if not src:
            continue
        text = " ".join(d["desc"])
        hit: list[str] = []
        for n in pool:
            if n in text and not any(n != o and n in o for o in hit):
                hit.append(n)
        for n in hit:
            if n in src["text"]:
                continue
            # 「和雨夜袭击陆无名的人如出一辙」——名字在，人在画面外，是被提及
            if _only_mentioned(text, n):
                problems.append({
                    "type": "人物仅被提及", "ep": ep, "scene": sc, "who": n,
                    "detail": f"「{n}」在画面描述里是比较参照，不是在场（可忽略）",
                })
                continue
            if n not in ep_text.get(ep, ""):
                ctx = " ".join(d["desc"]) + " " + " ".join(d["rel"])
                if any(w in ctx for w in FLASH):
                    problems.append({
                        "type": "闪回新增人物", "ep": ep, "scene": sc, "who": n,
                        "detail": f"剧本第{ep}集没有「{n}」，分镜加了一段闪回把他带进来",
                    })
                else:
                    problems.append({
                        "type": "人物全书不存在", "ep": ep, "scene": sc, "who": n,
                        "detail": f"剧本第{ep}集从头到尾没有「{n}」，分镜画面却写了他",
                    })
            else:
                problems.append({
                    "type": "人物跨场出现", "ep": ep, "scene": sc, "who": n,
                    "detail": f"剧本第{ep}集有「{n}」，但不在 {sc} 这一场（多为并场，需确认）",
                })
    return problems


def check_scenes(scenes, board):
    """场次对齐：剧本有分镜无（丢场或合并）、分镜有剧本无（编造场）。"""
    problems = []
    s_eps = defaultdict(set)
    b_eps = defaultdict(set)
    for ep, sc in scenes:
        s_eps[ep].add(sc)
    for ep, sc in board:
        b_eps[ep].add(sc)
    for ep in sorted(set(s_eps) | set(b_eps)):
        miss = sorted(s_eps[ep] - b_eps[ep], key=lambda x: int(x.split("-")[1]))
        extra = sorted(b_eps[ep] - s_eps[ep], key=lambda x: int(x.split("-")[1]))
        if miss:
            problems.append({"type": "缺场", "ep": ep, "scene": ",".join(miss),
                             "detail": f"剧本有 {miss}，分镜里没有（多为并入前一场，需确认内容没丢）"})
        if extra:
            problems.append({"type": "多场", "ep": ep, "scene": ",".join(extra),
                             "detail": f"分镜有 {extra}，剧本里没有这个场号（多为拆分，需确认是拆不是编）"})
    return problems


# ---------------------------------------------------------------- 输出

def render(problems, stat, limit=40):
    print(f"剧本 {stat['剧本场']} 场 / 台词 {stat['剧本台词']} 条"
          f"｜分镜 {stat['分镜场']} 场 / 台词 {stat['分镜台词']} 条")
    if not problems:
        print("\n✅ 未发现编造：台词归属、具名人物、场次三项全对")
        return
    by_type = defaultdict(list)
    for p in problems:
        by_type[p["type"]].append(p)
    order = ["台词归属错", "台词不存在", "台词改写", "人物全书不存在",
             "闪回新增人物", "剧本内部矛盾", "说话人缺失", "人物跨场出现",
             "人物仅被提及", "缺场", "多场"]
    print(f"\n共 {len(problems)} 项：")
    for t in order:
        rows = by_type.get(t, [])
        if not rows:
            continue
        print(f"\n【{t}】{len(rows)} 项")
        for r in rows[:limit]:
            print(f"  • 第{r['ep']:02d}集 {r['scene']}：{r['detail']}")
        if len(rows) > limit:
            print(f"  …另有 {len(rows) - limit} 项")
    others = sum(len(v) for k, v in by_type.items() if k not in BLOCKING)
    if others:
        print(f"\n注：本脚本只把「台词不存在 / 台词归属错」计入退出码；"
              f"另有 {others} 项（{'、'.join(sorted({k for k in by_type if k not in BLOCKING}))}）"
              f"不计入——退出码为 0 不代表这些已处理，仍需逐条看。")


def main(argv=None) -> int:
    force_utf8_stdout()
    ap = argparse.ArgumentParser(description="剧本 ↔ 分镜 一致性审计")
    ap.add_argument("--script", required=True, help="剧本原文（.txt / .md，docx 请先抽文本）")
    ap.add_argument("--board", required=True, help="分镜目录（第N集_分镜.txt）")
    ap.add_argument("--index", help="资产索引，用来补充角色名池（不强求）")
    ap.add_argument("--ep", type=int, help="只看某一集")
    ap.add_argument("--format", choices=["text", "json"], default="text")
    args = ap.parse_args(argv)

    scenes, dialogues, alt = parse_script(Path(args.script))
    board = parse_board(Path(args.board))
    if args.ep:
        eps_have = sorted({k[0] for k in scenes})
        scenes = {k: v for k, v in scenes.items() if k[0] == args.ep}
        board = {k: v for k, v in board.items() if k[0] == args.ep}
        dialogues = [d for d in dialogues if d[0] == args.ep]
        alt = [d for d in alt if d[0] == args.ep]
        if not scenes and eps_have:
            print(f"❌ 剧本里没有第{args.ep}集（现有 {eps_have[0]}–{eps_have[-1]} 集，"
                  f"共 {len(eps_have)} 集）", file=sys.stderr)
            return 2

    # 零数据必须当场失败。曾经剧本读成 0 场却继续跑，逐条比对全落空，
    # 输出「9 项台词不存在（最相近 0%）」——把「没读到」判成了「剧本里没有」。
    if not scenes or not dialogues:
        print(f"❌ 剧本解析为 0 场 / {len(dialogues)} 条台词：{args.script}",
              file=sys.stderr)
        print("   不是格式问题就是编码问题（.docx 会自动抽正文）。"
              "此处不继续——零数据跑出来的比对结果全是假阳性。", file=sys.stderr)
        return 2
    if not board:
        print(f"❌ 分镜解析为 0 场：{args.board}"
              + (f"（第{args.ep}集）" if args.ep else ""), file=sys.stderr)
        return 2
    if args.index and not Path(args.index).is_file():
        print(f"⚠️  资产索引不存在，角色名池只用分镜 cast：{args.index}", file=sys.stderr)

    # 角色名池：分镜 cast 全词 + 索引里的角色
    names = set()
    for d in board.values():
        for t in re.split(r"[，,、/]+", d["cast"]):
            if len(t.strip()) >= 2:
                names.add(t.strip())
    if args.index and Path(args.index).is_file():
        for line in read_text_any(args.index).splitlines():
            c = [x.strip() for x in line.strip("|").split("|")]
            if len(c) >= 5 and c[1] == "角色" and c[4] == "已定" and len(c[0]) >= 2:
                names.add(c[0])
    names -= {"战斗", "对手", "高手", "群杂", "人群", "主角", "角色", "攻击", "灵魂体"}

    problems = []
    problems += check_scenes(scenes, board)
    problems += check_dialogue(scenes, dialogues, board, names, alt)
    problems += check_cast(scenes, board, names)

    stat = {
        "剧本场": len(scenes), "剧本台词": len(dialogues),
        "分镜场": len(board), "分镜台词": sum(len(d["dialogue"]) for d in board.values()),
    }
    if args.format == "json":
        print(json.dumps({"stat": stat, "problems": problems}, ensure_ascii=False, indent=2))
    else:
        render(problems, stat)
    return 1 if any(p["type"] in BLOCKING for p in problems) else 0


if __name__ == "__main__":
    sys.exit(main())
