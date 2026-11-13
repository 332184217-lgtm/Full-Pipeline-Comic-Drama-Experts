#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""八字段工作稿 → v2 段落表格（唯一交付契约）的**机械迁移器**。

为什么需要它：ADR-003 把交付格式改成 v2 之后，40 集存量全是八字段。
没有迁移器，格式就只是"新写的照着做"，存量永远进不了新闸门——
而真实生产的第 10 集到现在还是八字段稿（实测 64 镜 104 秒）。

**它只做结构迁移，不做创作。** 三类东西机械做不出来，必须留「待补」：
  ① 段落名（一节戏的名字，要人起）
  ② 角色瞬间（人物破绽，要人看戏）
  ③ 关键物状态（跨镜一致性，要人比台账）
留「待补」而不是编一个：编出来的会被下游当成已定稿，而 lint 有 W-24 专门拦它。

用法：
    python to_v2.py 照雪行40集分镜/第10集_分镜.txt --out work/_v2/第10集_v2.md
    python to_v2.py <原稿> --refs <资产索引> --out <输出>   # 带 @图N 参考行
    python to_v2.py <原稿> --stdout | head -40

退出码：0 出稿成功 / 2 读不了或解析不出（不写半成品文件）
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from _shared import force_utf8_stdout  # noqa: E402
from agglib.parser import ceil_step, parse_episode  # noqa: E402
from agglib.packer import ENV_WORDS, META_WORDS, STAGE_RE, make_focus  # noqa: E402
from agglib.spec import FLOOR, HARD, MAX_SHOT, TARGET  # noqa: E402
from lintlib import source_block as SB  # noqa: E402

TODO = "（待补）"


# ---------------------------------------------------------------- 切段

def _pack(durs: list[float]) -> list[tuple[int, int]]:
    """把一集的镜头按 [起, 止) 装箱成段落。段落 = 生成单元，所以受 4–15s / ≤12 机位约束。

    尾部短段必须并进前一段：一段 0.5 秒的戏模型生成不了，而且 P-04 会拦。
    并进去要在 15 秒硬上限内——超了就说明这段戏本身该重排，不做二次贪心掩盖。
    """
    spans: list[tuple[int, int]] = []
    i, n = 0, len(durs)
    while i < n:
        j, total = i, 0.0
        while j < n and (j - i) < MAX_SHOT:
            d = durs[j]
            if j > i and total + d > TARGET:
                break
            total += d
            j += 1
        # 剩余总时长不足下限 → 整段并入本段（前提是不破 15s）
        rest = sum(durs[j:])
        if 0 < rest < FLOOR and total + rest <= HARD:
            j, total = n, total + rest
        spans.append((i, j))
        i = j
    # 末段自己不足下限且是唯一一段 → 保留（单镜集数不该被强行拆）
    if len(spans) > 1:
        a, b = spans[-1]
        if sum(durs[a:b]) < FLOOR and spans[-2][1] == a:
            prev_a, _ = spans[-2]
            if sum(durs[prev_a:b]) <= HARD:
                spans[-2:] = [(prev_a, b)]
    return spans


# ---------------------------------------------------------------- 呼吸态

def _breath(idx: int, total: int) -> str:
    """按段落在集内的位置给一个默认呼吸态，**只是初值**，稿头 TODO 里要求按曲线复核。

    这不是"猜"：一集的结构本来就是起—蓄—爆—收，位置能决定大半。
    但不按真实张力表校正的话，Peak 段会被标成屏息，下游做曲线时会照抄错值。
    """
    if total <= 1:
        return "呼气（爆发释放）"
    pos = idx / (total - 1)
    if idx == 0:
        return "吸气（铺垫蓄势）"
    if idx == total - 1:
        return "喘息（收束余味）"
    if pos >= 0.6:
        return "呼气（爆发释放）"
    return "屏息（持续蓄压）"


# ---------------------------------------------------------------- 台词漏收审计

# 「角色名 + 表演方式 + 说话动词 + 引号」才算台词。正则与 lint 侧共用一份
# （`lintlib/source_block.SPEECH_RE`）——两处各写一份，改一处忘一处就会对不上，
# 而这条正则正是「原文台词 vs 声音层」对拍的唯一判据。


def _name_pool(scenes, refs_path) -> list[str]:
    """说话人候选名池：资产索引的角色（有就给）＋场头 cast。长名优先。"""
    names: set[str] = set()
    if refs_path and Path(refs_path).is_file():
        try:
            from asset_index import parse_index
            decided, _alias = parse_index(Path(refs_path))
            names.update(n for n, (kind, _f) in decided.items() if kind == "角色")
        except Exception:                                     # noqa: BLE001
            pass
    for sc in scenes:
        for c in re.split(r"[，,、/／]", sc.get("cast") or ""):
            c = c.strip()
            if 2 <= len(c) <= 5:
                names.add(c)
    return sorted(names, key=len, reverse=True)


def audit_dialogue(scenes, refs_path=None) -> list[tuple[int, str, str]]:
    """找「关联剧本」有台词、但「声音设计」没进 `完整台词` 的镜。

    这是 v2 格式最大的盲区：段落表格里**没有「关联剧本」这一列**。
    台词只要没进声音层，迁移后连痕迹都没有——画面描述只会写「以口型承载这句台词」，
    而 W-19 只在画面明写这句时才报，其余静默丢词（第 10 集实测 12 镜、
    第 08 集 5 镜）。丢的是台词，到配音/剪辑才发现，返工最贵。

    所以放在迁移时查：稿子一出来就带着告警，不指望下游有人回头比对原稿。
    """
    pool = _name_pool(scenes, refs_path)
    rows: list[tuple[int, str, str]] = []
    for sc in scenes:
        for s in sc["shots"]:
            snd = s.get("sound") or ""
            if "完整台词" in snd or "内心独白" in snd:
                continue
            scr = s.get("script") or ""
            for m in SB.SPEECH_RE.finditer(scr):
                pre = scr[:m.start()] + m.group("pre")
                # 最后一个出现的角色名 = 说话人（「沈照攥拳。赵横冷笑：」要判给赵横）
                best = None
                for n in pool:
                    p = pre.rfind(n)
                    if p >= 0 and (best is None or p > best[1]):
                        best = (n, p)
                if best:
                    rows.append((s["no"], best[0], m.group("line")))
    return rows


# ---------------------------------------------------------------- 取值

def _clip(s: str, n: int = 120) -> str:
    """表格单元格里不放超长句：超了截断并标 `…（见补充）`。

    实测第 10 集画面描述中位 81 字、P90 108、最长 125；第 9 集投喂稿中位 92、最长 183。
    所以 120 字能覆盖绝大多数镜，超出的是"两句以上叠写"的那种，本来也该拆。
    """
    s = s.replace("|", "｜").replace("\n", " ").strip()
    return s if len(s) <= n else s[:n].rstrip("，。、 ") + "…"


def _sound_cell(s: str, n: int = 60) -> str:
    """音效列：环境音可截断，**台词一个字都不能截**。

    表格格子按 60 字压会把台词从中间劈开（实测第 10 集镜 9：`"这世上有一种功法，以纯阳内力…`，
    连右引号都没了）。后果不只是难看：声音层的台词读不全，「原文台词有没有进声音层」
    就永远对不上——而这正是 v2.2 原文块要查的那件事。下游还会拿着半句话去配音。
    所以含「完整台词」时只压环境音部分。
    """
    s = (s or "").replace("|", "｜").replace("\n", " ").strip()
    i = s.find("完整台词")
    if i < 0:
        return s if len(s) <= n else s[:n].rstrip("，。、 ") + "…"
    head, tail = s[:i], s[i:]
    if len(head) > 24:
        head = head[:24].rstrip("，。、 ") + "…"
    return head + tail


def _framing(size: str) -> str:
    """景别列：八字段原稿的「景别 / 视角 / 构图（24mm 广角）」压成 `大全景／平视／24mm`。

    只取三段：景别、视角、焦段。构图说明（三分线、前景压边）**不搬**——
    实测它每镜都是同一句模板，搬进表格只会让 W-14 涨一片，且画面描述里已有等价信息。
    丢构图不是损失：它本来就是"这一场怎么拍"的场级决定，不该逐镜重写。
    """
    parts = [x.strip() for x in re.split(r"[/／]", size) if x.strip()]
    out = parts[:2]
    m = re.search(r"(\d+)\s*mm", size)
    if m:
        out.append(m.group(1) + "mm")
    return "／".join(out)


def _light(desc: str) -> str:
    """光影氛围：从画面描述里捞"光源可指认"的那一句。

    机械只能捞到明写光源的镜（第 10 集每镜开头都有「日光自窗棂斜切入室」）。
    捞不到的写 `—`，由人补——**不拿"氛围感"这类词凑数**，那是 W 级要拦的写法。
    """
    for s in re.split(r"[。；;]", desc):
        if re.search(r"日光|月光|火光|灯光|烛|天光|斜切|照亮|打亮|逆光|反光|阴影", s):
            return _clip(s.strip(), 40)
    return "—"


def _emotion(emo: str) -> str:
    """八字段的「情绪 & 节奏：肃杀残酷 / 中速推进（2.0秒，建立镜头）」→ v2 的「肃杀残酷 / 中速推进」。

    两个必须对齐的点（实测踩过）：
      ① **半角 `/` 带空格**。`emotion_curve.py` 用 `raw.partition("/")` 切左右半，
         迁移稿初版写成全角 `／`，结果整集 64 镜的速度全被判成「未标」——
         曲线报「节奏单一 100%」，其实是分隔符不认。
      ② **速度词必须是标准四档**（极快节奏/快节奏/中速推进/沉缓）。
         缩成单字「中」既进不了 `_shared.SPEED_LIMITS`（W-22 查不了），
         也不在 `emotion_curve.speed_bucket` 的识别表里。
    """
    from _shared import speed_key
    head = emo.split("（")[0].strip()
    parts = [p.strip() for p in re.split(r"[/／]", head) if p.strip()]
    emo_word = parts[0] if parts else ""
    speed = ""
    m = re.search(r"极快节奏|极快|快节奏|中速推进|中速|匀速|沉缓|缓慢|极缓|慢", head)
    if m:
        speed = speed_key(m.group(0))
    return f"{emo_word} / {speed}" if speed else emo_word


def _cast_in(desc: str, cast: str) -> list[str]:
    """段落人物：以**画面描述里真的出现**为准，不照抄场头的「出场人物」。

    场头 cast 两头都不可靠（实测：裴敬 cast 38 场但画面只提 160 镜；某场 cast 写了裴敬
    却 64 镜 0 次出现）。段落是生成单元，挂错的角色会让模型凭空画一个人出来。
    """
    names = [c.strip() for c in re.split(r"[，,、/／]", cast) if c.strip()]
    hit = [n for n in names if n and n in desc]
    return hit or names


# ---------------------------------------------------------------- 渲染

def _beat(descs: list[str]) -> str:
    """角色瞬间的**提示句**：排除环境铺陈与模板句后，取最长的一句当线索。

    机械永远提不出"人物破绽"（那是要读戏的）。但直接拿"本段最长镜"会撞上
    「日光自窗棂斜切入室…」——第 10 集实测 10 段里有 9 段最长镜是这句模板。
    所以按 make_focus 同一套排除法先滤一遍，剩下的才是真正在写动作的句子。
    """
    cand: list[str] = []
    for d in descs:
        for s in re.split(r"[。；;]", STAGE_RE.sub("", d)):
            s = s.strip()
            if not s or any(w in s for w in ENV_WORDS):
                continue
            if any(w in s for w in META_WORDS):
                continue
            cand.append(s)
    if not cand:
        return TODO
    head = max(cand, key=len)
    for c in cand:                      # 优先带神态/身体动作词的句子
        if re.search(r"手|眼|喉|肩|指|呼吸|看|盯|笑|跪|站|退|停|抖|攥|松", c):
            head = c
            break
    return _clip(head, 42)


def build_plan(scenes: list[dict]) -> list[tuple[dict, int, int, int]]:
    """所有段落先算完（呼吸态按位置给初值需要总段数，参考图编号也需要先知道段落边界）。"""
    plan: list[tuple[dict, int, int, int]] = []
    seg = 0
    for sc in scenes:
        durs = [ceil_step(s.get("dur") or 0.0) for s in sc["shots"]]
        for a, b in _pack(durs):
            seg += 1
            plan.append((sc, a, b, seg))
    return plan


def plan_units(plan: list[tuple[dict, int, int, int]]) -> list[dict]:
    """把段落包成 `agglib.refs` 认的「单元」。

    必须用**本脚本自己的段落边界**，不能另调 `agglib.packer.build_units()`：
    两边的装箱口径（是否先向上补齐到 0.5 秒）不同，边界一旦错开，
    @图N 就会挂到隔壁段落的角色上——比不挂更坏，模型会凭空画一个人。
    """
    units = []
    for sc, a, b, _seg in plan:
        chunk = sc["shots"][a:b]
        units.append({"scene": sc, "shots": chunk,
                      "dur": round(sum(ceil_step(s.get("dur") or 0.0) for s in chunk), 2)})
    return units


def build_seg_refs(ep, scenes, plan, refs_path) -> dict[int, dict]:
    """生成「段号 → {参考行, 人物列表}」。**段落级**，不是场级（ADR-002 铁律②）。

    挂场级会把全场的角色都写进每一段：第 08 集破庙大殿一场几十分钟，
    一场 15 段就会被要求上传同一批图 15 次，而每段画面里其实只有两三个人。

    人物列表**与参考行同源**（都是 `unit_entities`：扫画面描述）。不能一边用
    场头 cast、一边用画面扫描——实测第 10 集段落 08，场头 cast 只有沈照，
    画面里镜 52–54 明明有萧浪与陆霜白，「人物」行写两个、「参考」行挂四个，
    同一段落头自相矛盾，审读与模型各读一半。
    """
    from agglib.refs import (build_ep_refmap, format_ref, load_refs,
                             unit_entities)
    from agglib.refs import _resolve_alias          # 别名：集级优先于全局
    decided, alias = load_refs(Path(refs_path))
    if not decided:
        raise RuntimeError(f"{refs_path} 里没有「已定」条目，参考行无法生成")
    units = plan_units(plan)
    refinfo = build_ep_refmap(scenes, units, decided, alias, ep)
    out: dict[int, dict] = {}
    for (sc, a, b, seg), u in zip(plan, units):
        ents = unit_entities(sc, u, refinfo)
        if not ents:
            continue          # 真空镜（道具特写/光纹）不挂参考，挂了就是废图
        chars = [e for e in ents
                 if decided.get(_resolve_alias(e, ep, alias), ("", ""))[0] == "角色"]
        out[seg] = {"refs": "▸ " + format_ref(ents, refinfo), "cast": chars}
    return out


def render(ep: int | None, scenes: list[dict], src_name: str,
           seg_refs: dict[int, dict] | None = None,
           lost: list[tuple[int, str, str]] | None = None) -> str:
    seg_refs = seg_refs or {}
    lost = lost or []
    total_shots = sum(len(s["shots"]) for s in scenes)
    durs_all = [ceil_step(s.get("dur") or 0.0) for sc in scenes for s in sc["shots"]]

    plan = build_plan(scenes)
    total_seg = len(plan)

    blocks: list[str] = []
    for sc, a, b, seg in plan:
        shots = sc["shots"]
        durs = [ceil_step(s.get("dur") or 0.0) for s in shots]
        chunk = shots[a:b]
        cdur = sum(durs[a:b])
        n0, n1 = chunk[0]["no"], chunk[-1]["no"]
        name = f"{sc['name']}·{seg:02d}"
        descs = [s.get("desc", "") for s in chunk]
        joined = "；".join(descs)
        info = seg_refs.get(seg, {})
        # 人物与参考行同源（都是画面扫描结果）。没传资产索引时才退回场头 cast——
        # 那个字段两头都不可靠，但总比空着强。
        cast = info.get("cast") or _cast_in(joined, sc.get("cast", ""))

        head = (
            f"### 段落 {seg:02d} ｜ {cdur:.1f} 秒 ｜ {name} ｜ 覆盖 镜头 {n0}–{n1}\n"
            f"▸ 叙事定位：{_breath(seg - 1, total_seg)}{TODO}\n"
            f"▸ 角色瞬间：{_beat(descs)}{TODO}\n"
            f"▸ 场景：{sc['name']}（{sc.get('tod', '')}）\n"
            f"▸ 人物：{'／'.join(c + '（见画面）' for c in cast) or TODO}\n"
            f"▸ 关键物：{TODO}（本段需跨镜一致的物件与状态）\n"
        )
        if info.get("refs"):
            head += info["refs"] + "\n"
        # 剧本原文块（v2.2 引文层）：把这一段的「关联剧本」按镜序拼回原文，贴在表格前。
        # 不贴的话，台词只要没进声音层就彻底消失（v2 表格没有「关联剧本」列），
        # 到配音时才发现丢词——`W-29` 能查的前提就是这段引文存在。
        head += "\n" + "\n".join(
            SB.render(n0, n1, [(s["no"], s.get("script")) for s in chunk])) + "\n"

        rows = ["| 镜号 | 景别·视角 | 运镜 | 画面内容 | 音效·台词 | 时长 | 光影氛围 | 焦点 | 情绪 | 衔接·剪辑 |",
                "|:-:|:--|:--|:--|:--|:-:|:--|:--|:--|:--|"]
        prev_light = None
        for s in chunk:
            d = s.get("desc", "")
            size = _framing(s.get("size") or "")
            lg = _light(d)
            # 同一段里光环境通常不变。每镜重抄一遍整句，表格会被同一句话填满，
            # 读者反而看不出"哪一镜真的换了光"。变化才写全，不变写「同上」。
            light_cell = "同上" if lg == prev_light and lg != "—" else lg
            prev_light = lg
            rows.append(
                f"| {s['no']} | {_clip(size, 24)} | {_clip(s.get('mv', ''), 40)} "
                f"| {_clip(d)} | {_sound_cell(s.get('sound', ''))} "
                f"| {ceil_step(s.get('dur') or 0.0):.1f} | {light_cell} "
                f"| {_clip(s.get('focus') or make_focus(d), 20)} "
                f"| {_clip(_emotion(s.get('emo', '')), 24)} "
                f"| {_clip(s.get('link', ''), 40)} |")
        blocks.append(head + "\n" + "\n".join(rows) + "\n")

    head_block = (
        f"# 第 {ep or '?'} 集 · v2 交付稿（机械迁移）\n\n"
        f"> **迁移工具**：`to_v2.py`\n"
        f"> **版本**：v2.2 ｜ **状态**：迁移稿（结构已合规，内容未定稿） ｜ "
        f"**来源**：`{src_name}`（八字段工作稿）\n"
        f"> 以下 {TODO} 项必须人工补完，"
        f"补完前不得作为交付放行（`W-24` 会拦）：\n"
        f"> 1. 段落名（现在按「场名·序号」生造，一节戏的名字要人起）\n"
        f"> 2. 角色瞬间（人物破绽，机械提取不出；给了提示句供改写）\n"
        f"> 3. 叙事定位（现按段落在集内的位置给默认呼吸态，须按分段情绪表校正）\n"
        f"> 4. 关键物（本段需跨镜一致的物件与状态，须对道具状态台账）\n"
        f"> 5. 三方视角校验（迁移稿不生成——套话比不写更坏）\n"
        f"> 共 {total_seg} 段 / {total_shots} 镜 / {sum(durs_all):.1f} 秒"
        f"（八字段原稿时长已按 0.5 网格向上补齐）。\n\n"
    )
    if lost:
        # 放在稿头而不是只打到 stderr：稿子会被转手、会进 git，stderr 不会。
        # 这一条丢的是台词，到配音阶段才发现就晚了。
        detail = "、".join(f"镜 {n}（{who}）" for n, who, _l in lost[:12])
        more = f" 等 {len(lost)} 镜" if len(lost) > 12 else ""
        head_block += (
            f"> ⚠ **迁移告警：台词未进声音层 {len(lost)} 镜**——{detail}{more}。\n"
            f"> 这些镜的「关联剧本」有台词，但「声音设计」里没有 `完整台词`。"
            f"v2 表格没有「关联剧本」列，**迁移后这些台词不可见**，"
            f"不补进声音层就会在成片时静默丢词；补进后还需按台词重排时长（W-23 会报）。\n\n"
        )
    no_refs = not seg_refs
    tail_block = (
        "\n---\n\n## 未覆盖声明\n\n"
        "- 三方视角校验：**未写**（迁移稿不生成套话）\n"
        + ("- `@图N` 参考行：**未挂**（未传资产索引）\n" if no_refs else "")
    )
    return head_block + "\n".join(blocks) + tail_block


# ---------------------------------------------------------------- 入口

def main(argv: list[str] | None = None) -> int:
    force_utf8_stdout()
    ap = argparse.ArgumentParser(description="八字段工作稿 → v2 段落表格")
    ap.add_argument("src", help="八字段原稿路径")
    ap.add_argument("--out", help="输出路径（缺省打印到 stdout）")
    ap.add_argument("--refs", help="资产索引 md（给了才生成 @图N 参考行）")
    ap.add_argument("--stdout", action="store_true", help="强制输出到 stdout")
    args = ap.parse_args(argv)

    src = Path(args.src)
    if not src.exists():
        print(f"读不到原稿：{src}", file=sys.stderr)
        return 2
    try:
        ep, scenes = parse_episode(src)
    except Exception as e:                                    # noqa: BLE001
        print(f"解析失败：{e}", file=sys.stderr)
        return 2
    if not scenes or not any(s["shots"] for s in scenes):
        print("解析出 0 场或 0 镜——不写半成品，先对齐原稿格式", file=sys.stderr)
        return 2

    seg_refs: dict[int, str] = {}
    if args.refs:
        try:
            seg_refs = build_seg_refs(ep, scenes, build_plan(scenes), args.refs)
        except Exception as e:                                # noqa: BLE001
            # 给了 --refs 却出不来参考行，**必须停**：出稿继续写下去，
            # 用户拿到的是份没有 @图N 的稿子、却以为挂上了（上一版就是这样静默跳过的）。
            print(f"参考行生成失败（{e}）——不写半成品稿", file=sys.stderr)
            return 2

    text = render(ep, scenes, src.name, seg_refs, audit_dialogue(scenes, args.refs))
    if args.out and not args.stdout:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        print(f"已出稿：{p}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
