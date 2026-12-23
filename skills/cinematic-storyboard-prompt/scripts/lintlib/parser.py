# -*- coding: utf-8 -*-
"""把分镜文件解析成镜头结构。

两种写法都认：九字段块（每镜一块、可带单元头）与八字段块（时长在情绪行括号里）。
一个镜头都解析不出来时由 P-06 报错——曾经 0 镜也报全绿，闸门形同虚设。
"""
import bisect
import re

from _shared import clean_speaker, read_text_any

from .patterns import (
    DESC_RE, DUR_RE, EMO_RE, MV_RE, REF_LINE_RE, REF_RE, SHOT_RE, SHOTNO_RE,
    FOCUS_RE, LIGHT_RE, LINK_RE, SIZE_RE, SOUND_RE, SOURCE_HEAD_RE, SUPPLEMENT_RE,
    TABLE_HEAD_RE, TABLE_SEP_RE, UNIT_RE,
)

def tsec(h, s, plain):
    """把时间轴起点/终点转成秒；plain 非空＝秒数直写，否则为 mm:ss。"""
    return float(plain) if plain is not None else int(h) * 60 + float(s)


def shot_of(u, line):
    """给定行号，反查它属于哪个镜头（隐式单单元文件里 usize 定位全靠这个）。"""
    sl = u.get("shot_lines") or []
    if not sl:
        return 0
    i = bisect.bisect_right([x[0] for x in sl], line) - 1
    return sl[i][1] if i >= 0 else 0


# ---------- 解析 ----------

def _split_row(s):
    """`| 27 | 中景 | … |` → ['27', '中景', …]；不是整行表格返回 None。"""
    if not (s.startswith("|") and s.endswith("|")):
        return None
    return [c.strip() for c in s[1:-1].split("|")]


# 表头列名 → 内部键。用**包含匹配**而非位置，所以列序可换、可少列。
# 「音效·台词」落在 sound：这一列整体是声音层，台词只是其中一项（ADR-001 冲突 #9）。
_COLS = [
    (("镜号",), "n"),
    (("景别",), "size"),
    (("运镜", "机位"), "mv"),
    (("画面", "内容"), "body"),
    (("音效", "声音", "台词"), "sound"),
    (("时长",), "dur"),
    (("光影", "光线", "影调", "光环境"), "light"),
    (("焦点",), "focus"),
    (("情绪",), "emo"),
    (("衔接", "剪辑", "转场"), "link"),
]


def _col_map(header):
    """表头 → {列序号: 内部键}。同一键只取第一列，避免「画面内容」与「内容备注」互相抢。"""
    out = {}
    for i, name in enumerate(header):
        for pats, key in _COLS:
            if any(p in name for p in pats) and key not in out.values():
                out[i] = key
                break
    return out


def _v2_shot(cells, cols, line):
    """一行表格 → 一个镜头。键名与九字段块完全一致，所以 32 条规则不用改就能跑。"""
    d = {}
    for i, key in cols.items():
        if i < len(cells):
            d[key] = cells[i].strip()
    nraw = d.get("n", "")
    if not nraw.isdigit():
        return None
    dur = None
    m = re.search(r"([\d.]+)", d.get("dur", "") or "")
    if m:
        try:
            dur = float(m.group(1))
        except ValueError:
            dur = None
    return {
        "n": int(nraw), "dur": dur, "rng": None,
        "start": None, "end": None,
        "size": d.get("size", ""), "body": d.get("body", ""),
        "mv": d.get("mv", ""), "sound": d.get("sound", ""),
        "light": d.get("light", ""), "focus": d.get("focus", ""),
        "link": d.get("link", ""), "emo": d.get("emo", ""),
        "plain": True, "line": line, "v2": True,
    }


def _v2_pseudo(sh):
    """把一行表格展开成「字段名：值」的合成行，喂给逐行检查。

    为什么必须有这一步：metadata / visibility / wording 里有一批规则是**按行首字段名**
    找正文的（`画面描述：` `音效：` `焦点：`），而 v2 的正文在表格格子里、行首是 `|`。
    不合成，`W-05`/`W-17`/`P-09` 在新格式上会**静默空转**——闸门看起来通电，实际断路。

    **代价（已知且接受）**：合成行会插在表格行之后，使后续行号整体后移，
    lint 对 v2 报的 `L` 号是估算值，以「镜头 N」定位为准。写在
    `references/delivery-format-v2.md` 的「与工具的对应」一节。
    """
    out = []
    for key, label in (("body", "画面描述"), ("mv", "运镜提示"),
                       ("focus", "焦点"), ("sound", "音效")):
        v = (sh.get(key) or "").strip()
        if v:
            out.append(f"{label}：{v}")
    return out


def parse_file(path):
    # 曾经是 `open(..., errors="ignore")`：GBK 稿按 UTF-8 读会把汉字全丢掉，
    # 只剩「Shot」「No」这种 ASCII 残渣，于是解析出 0 镜、再由 P-06 报「格式不符」——
    # 症状是格式，病因是编码，方向一错就要查半天。现在严格解码，读不了当场抛。
    lines = read_text_any(path).split("\n")
    units = []
    cur = None
    cur_shot = None
    implicit = not any(UNIT_RE.match(l.strip()) for l in lines)
    # 无「生成单元」头时，整份文件按一个隐式单元处理——
    # 否则八字段/九字段块（每镜一块、不带单元头）会被静默解析成 0 镜，检查全部空转。
    if implicit:
        cur = {"no": 1, "decl": 0.0, "scene": "", "shots": [], "guard": False,
               "line": 1, "refs": set(), "text": [], "shot_lines": [], "implicit": True}
    for i, l in enumerate(lines, 1):
        m = UNIT_RE.match(l.strip())
        if m:
            if cur:
                units.append(cur)
            cur = {"no": int(m.group(1)), "decl": float(m.group(2)),
                   "scene": m.group(3).strip(), "shots": [], "guard": False,
                   "line": i, "refs": set(), "text": [], "shot_lines": []}
            cur_shot = None
            continue
        if cur is None:
            continue
        # 生成单元结束后的修订说明/待确认/附录不是提示词正文，避免误报
        if re.match(r"^#{2,}\s*(八、修订说明|九、待确认|附[:：]|附：|附录)", l.strip()):
            units.append(cur)
            cur = None
            cur_shot = None
            continue
        # ---- 剧本原文块（v2.2 引文层）：挂 unit["source"]，**不进 unit["text"]** ----
        # 不进 text 是刻意的：原稿散文里的「仿佛」「不是…而是」在剧本里是合法修辞，
        # 一旦混进提示词检查就会被 W-15/W-17 报一片——原文加入不得改变任何既有规则的输出。
        if cur.get("src_open"):
            if l.strip().startswith(">") and not SUPPLEMENT_RE.match(l.strip()):
                cur["src_raw"].append(l.strip())
                continue
            cur["src_open"] = False
        m_src = SOURCE_HEAD_RE.match(l.strip())
        if m_src:
            if "src_range" in cur:
                cur["src_dup"] = True          # 一段里有两个原文块：后者覆盖前者，由 W-30 报
            cur["src_open"] = True
            cur["src_range"] = (int(m_src.group(1)), int(m_src.group(2)))
            cur["src_raw"] = [m_src.group(3)] if m_src.group(3).strip() else []
            cur_shot = None
            continue
        cur["text"].append(l)
        if "全局约束" in l:
            cur["guard"] = True
        for r in REF_RE.findall(l):
            cur["refs"].add(int(r))
        # ---- v2 表格（ADR-003）：表头定列序 → 数据行成镜 → 补充行并入画面内容 ----
        # 必须放在九/八字段匹配之前：表格行不会被那些正则命中，但一旦落到
        # 字段行分支就会被静默吞掉，结果是「表格在、镜头 0 个」——正是 P-06 要拦的假绿。
        st = l.strip()
        if TABLE_HEAD_RE.match(st):
            cur["cols"] = _col_map(_split_row(st) or [])
            cur_shot = None
            continue
        if cur.get("cols"):
            if TABLE_SEP_RE.match(st):
                continue
            ms = SUPPLEMENT_RE.match(st)
            if ms:
                tgt = next((x for x in cur["shots"] if x["n"] == int(ms.group(1))), None)
                if tgt is not None:
                    tgt["body"] = (tgt["body"] + " " + ms.group(2)).strip()
                continue
            cells = _split_row(st)
            if cells and cells[0].isdigit():
                sh = _v2_shot(cells, cur["cols"], i)
                if sh is not None:
                    cur["shots"].append(sh)
                    cur["shot_lines"].append((i, sh["n"]))
                    cur["text"].extend(_v2_pseudo(sh))
                    cur_shot = sh
                    continue
        s = SHOT_RE.match(l.strip())
        if s:
            cur["shots"].append({
                "n": int(s.group("n")),
                "start": tsec(s.group("sh"), s.group("ss"), s.group("s")),
                "end": tsec(s.group("eh"), s.group("es"), s.group("e")),
                "size": s.group("body").split("：")[0].strip(),
                "body": s.group("body"),
                "plain": s.group("s") is not None,
                "dur": None, "rng": None, "line": i,
            })
            cur["shot_lines"].append((i, int(s.group("n"))))
            cur_shot = None
            continue
        m = SHOTNO_RE.match(l.strip())
        if m:
            cur_shot = {"n": int(m.group(1)), "dur": None, "rng": None,
                        "start": None, "end": None, "size": "", "body": "",
                        "plain": True, "line": i}
            cur["shots"].append(cur_shot)
            cur["shot_lines"].append((i, int(m.group(1))))
            continue
        if cur_shot is not None:
            m = DUR_RE.match(l.strip())
            if m:
                cur_shot["dur"] = float(m.group(1))
                if m.group(2) is not None:
                    cur_shot["rng"] = (float(m.group(2)), float(m.group(3)))
                continue
            m = SIZE_RE.match(l.strip())
            if m:
                cur_shot["size"] = m.group(1)
                continue
            m = MV_RE.match(l.strip())
            if m:
                cur_shot["mv"] = m.group(1)
                continue
            m = EMO_RE.match(l.strip())
            if m:
                cur_shot["emo"] = m.group(1)
                # 八字段写法把时长写在情绪行括号里：（2.5秒，建立镜头）
                if cur_shot.get("dur") is None:
                    md = re.search(r"([\d.]+)\s*秒", m.group(1))
                    if md:
                        cur_shot["dur"] = float(md.group(1))
                        cur_shot["dur_emo"] = True
                continue
            m = DESC_RE.match(l.strip())
            if m:
                cur_shot["body"] = m.group(1)
                continue
            m = SOUND_RE.match(l.strip())
            if m:
                cur_shot["sound"] = m.group(1)
                continue
            m = LIGHT_RE.match(l.strip())
            if m:
                cur_shot["light"] = m.group(1)
                continue
            m = FOCUS_RE.match(l.strip())
            if m:
                cur_shot["focus"] = m.group(1)
                continue
            m = LINK_RE.match(l.strip())
            if m:
                cur_shot["link"] = m.group(1)
                continue
        m = REF_LINE_RE.match(l.strip())
        if m:
            cur.setdefault("ref_lines", []).append(
                (m.group(1), frozenset(REF_RE.findall(m.group(2)))))
    if cur:
        units.append(cur)
    # 原文块的临时收集字段在这里收口，单元字典对下游只暴露 source={n0,n1,text,dup}
    for u in units:
        if "src_raw" in u:
            u["source"] = {"n0": u["src_range"][0], "n1": u["src_range"][1],
                           "text": "".join(s.lstrip(">").strip() for s in u["src_raw"]),
                           "dup": u.pop("src_dup", False)}
            for k in ("src_raw", "src_range", "src_open"):
                u.pop(k, None)
    return lines, units, implicit


# ---------- 名池 ----------

def collect_names(lines):
    """本稿涉及的角色名池：参考图表里的实体 + 出场人物行。

    九字段单元稿没有「出场人物」字段，只能靠本集参考图表反推——
    参考行里的实体就是本集要用图的人与场景，台词说话人必须落在这个池子里。
    """
    names = set()
    for l in lines:
        s = l.strip()
        m = re.match(r"^\|\s*@图\d+\s*\|\s*([^|]+?)\s*\|", s)
        if m:
            e = re.sub(r"[（(]同指.*$", "", m.group(1)).strip()
            if 2 <= len(e) <= 10:
                names.add(e)
            continue
        # 行内参考：「参考：@图1 = 沈照｜@图2 = 刀疤脸」
        for mm in re.finditer(r"@图\d+\s*=\s*([^｜|（(]+)", s):
            e = mm.group(1).strip()
            if 2 <= len(e) <= 10:
                names.add(e)
        # 音色标记：「@音色 沈青松」——只出声不出画的角色（如寄居他人体内的灵魂）。
        # 不进 @图N 编号、不挂参考图，但仍算本场角色，否则 P-09 会把它当表演提示。
        for mm in re.finditer(r"@音色\s*([^｜|（(]+)", s):
            e = mm.group(1).strip()
            if 2 <= len(e) <= 10:
                names.add(e)
        # 老稿的「参考：陆霜白 赵横 死士 破庙外」——空格分隔，没有 @图 编号。
        # 不认这一行，ep8 定稿的名池只剩一个解析残渣「死士）」，于是 P-09 无台词可查
        # （pass），而新加的「同一主体」条件全部失效却看不出来。
        # 含 @图 的行已由上面两个循环处理，这里跳过，避免把「@图1 = 沈照」切碎。
        if "@图" in s or "@音色" in s:
            continue
        m = re.match(r"^参考\s*[：:]\s*(.+)$", s)
        if m:
            for t in re.split(r"[\s，,、/]+", m.group(1)):
                t = t.strip()
                if 2 <= len(t) <= 10:
                    names.add(t)
            continue
        m = re.match(r"^出场人物\s*[：:]\s*(.+)$", s)
        if m:
            for t in re.split(r"[，,、/]+", m.group(1)):
                t = t.strip()
                if 2 <= len(t) <= 10:
                    names.add(t)
    return names


def match_name(spk, names):
    """说话人写法 → 名池里的名字；对不上返回 None。

    `霜白` → 陆霜白（简称）；`赵横道` → 赵横（尾缀剥掉）；
    `低喝` / `冷笑` / `目光一厉` → None，这些是表演提示，不是人名。
    """
    if not spk:
        return None
    for cand in (spk, clean_speaker(spk)):
        if len(cand) < 2:
            continue
        if cand in names:
            return cand
        for n in sorted(names, key=len, reverse=True):
            if n in cand or cand in n:
                return n
    return None
