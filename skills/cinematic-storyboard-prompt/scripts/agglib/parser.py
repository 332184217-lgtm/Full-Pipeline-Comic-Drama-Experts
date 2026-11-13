# -*- coding: utf-8 -*-
"""原稿（八字段镜头级）→ 场/镜头结构。

只做读取与字段映射，不改一个字；时长在此就地向上取到 0.5 网格（见 ceil_step）。
"""
import math
import re
from pathlib import Path

from _shared import read_text_any

from .spec import DUR_RE, EPISODE_RE, FIELD_KEYS, FIELD_RE, SCENE_RE, SHOT_RE

# ---------------------------------------------------------------- 解析

def ceil_step(x: float, step: float = 0.5) -> float:
    """向上取到 0.5 的倍数。

    八字段的时长写在情绪行里，是口型物理量 ceil(字数÷5)，允许 1.2s；
    一旦拆成九字段的「时长」字段，它就成了排期量，必须落在 0.5 网格上（W-10）。
    见 docs/adr/ADR-001-storyboard-rule-conflicts.md 冲突 #8。
    向上取而不是四舍五入：宁可多给 0.3 秒余量，也不要剪的时候缺帧。
    """
    return math.ceil(round(x / step, 6)) * step


def parse_episode(path: Path) -> tuple[int | None, list[dict]]:
    """返回 (集号, 场列表)。场：{id, name, tod, cast, shots}"""
    # 严格解码（曾用 errors="replace"）：GBK 原稿读成乱码后，场头/镜头头全部匹配不上，
    # 结果是「0 场 → 出稿 0 单元」却照样写出一个空文件，比直接报错难查得多。
    text = read_text_any(path)
    lines = text.split("\n")
    ep_no = None
    scenes: list[dict] = []
    cur_scene = None
    cur_shot = None

    for i, raw in enumerate(lines, 1):
        l = raw.strip()
        if not l or l.startswith("---"):
            continue

        if ep_no is None:
            m = EPISODE_RE.search(l)
            if m and len(l) <= 12:
                ep_no = int(m.group(1))

        m = SCENE_RE.match(l)
        if m:
            a, b, name, tod = m.groups()
            cur_scene = {"id": f"{a}-{b}", "name": name.strip(), "tod": tod.strip(),
                         "cast": "", "shots": []}
            scenes.append(cur_scene)
            cur_shot = None
            continue

        m = SHOT_RE.match(l)
        if m:
            if cur_scene is None:                      # 没有场头也要能收
                cur_scene = {"id": "?", "name": "未命名场", "tod": "", "cast": "", "shots": []}
                scenes.append(cur_scene)
            cur_shot = {"no": int(m.group(1)), "line": i, "dur": None}
            cur_scene["shots"].append(cur_shot)
            continue

        if cur_shot is None:
            # 场级字段（出场人物）在第一个镜头之前
            m = FIELD_RE.match(l)
            if m and m.group(1).replace(" ", "") == "出场人物" and cur_scene is not None:
                cur_scene["cast"] = m.group(2).strip()
            continue

        m = FIELD_RE.match(l)
        if not m:
            continue
        key = FIELD_KEYS.get(m.group(1).replace(" ", "").replace("&", "&"))
        if key is None:
            continue
        val = m.group(2).strip()
        cur_shot[key] = val
        if key == "emo":
            d = DUR_RE.search(val)
            if d:
                raw = float(d.group(1))
                cur_shot["dur_raw"] = raw
                cur_shot["dur"] = ceil_step(raw)

    return ep_no, scenes
