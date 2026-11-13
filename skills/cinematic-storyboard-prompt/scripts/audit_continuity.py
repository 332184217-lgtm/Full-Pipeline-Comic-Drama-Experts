#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""连贯性审计：查「前后接不上」这一类问题。

`storyboard_lint.py` 查的是**单镜内部**是否合规（字段齐、时长网格、抽象词…）；
`audit_fidelity.py` 查的是**分镜 vs 剧本**是否忠实（台词、人物、场次）。
本脚本查第三类：**镜头与镜头之间**是否接得上——一个角色进了场却长时间不见、
一件道具前一镜是肉掌后一镜成了铁手套、一个人数说好三个转头剩两个说不清。

三类判据（都可机械判定，不需要读语义）：

  C-01 在场角色断层   参考行挂了这个角色，之后连续 N 镜画面/音效都没有他
  C-02 互斥道具并存   同一集里同时出现互相排斥的表述（裸掌纹 vs 手套）
  C-03 数字不变量断裂 明确人数/物件数在后续镜头里对不上（三名 → 两名 需有交代）

用法：
  python audit_continuity.py <九字段稿> [--gap 15] [--format json]
  python audit_continuity.py <生成稿目录> --batch [--gap 15]

判据来源见 `references/continuity-audit.md`。本脚本**只能查可数的东西**，
查不出「这个人该不该在这儿」「这句台词该不该他说」——那属 fidelity 与人工读稿。
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

# 同目录共用常量：速度词时长区间、中文数字、说话人尾缀。
# 这些原本在每个脚本各抄一份，两份数据早晚会漂，抽到 `_shared.py`。
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from _shared import cn_num, force_utf8_stdout, read_board_text  # noqa: E402

import argparse
import json
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------- 解析

UNIT_HEAD = re.compile(
    r"^###\s*生成单元\s*(\d+)\s*[｜|]\s*([\d.]+)\s*秒.*?覆盖\s*镜头\s*(\d+)\s*[–\-~]\s*(\d+)")
REF_TABLE = re.compile(r"^\|\s*@图(\d+)\s*\|\s*([^|]+?)\s*\|")
REF_INLINE = re.compile(r"@图(\d+)\s*=\s*([^｜|\s]+)")
SHOT_NO = re.compile(r"^镜头编号\s*[：:]\s*(?:Shot\s*)?(\d+)")
FIELD = re.compile(
    r"^(时长|景别|运镜提示|画面描述|音效|焦点|衔接逻辑|情绪\s*&\s*节奏)\s*[：:]\s*(.*)$")

# 场头：`镜头 1–4 ｜ 场 8-1 破庙外`
SCENE_IN_HEAD = re.compile(r"｜\s*场\s*([\d]+\-[\d]+)")


class Shot:
    __slots__ = ("no", "unit", "scene", "fields", "line")

    def __init__(self, no, unit, scene, line):
        self.no = no
        self.unit = unit
        self.scene = scene
        self.fields: dict[str, str] = {}
        self.line = line

    @property
    def body(self) -> str:
        return self.fields.get("画面描述", "")

    @property
    def sound(self) -> str:
        return self.fields.get("音效", "")

    @property
    def text(self) -> str:
        """判「这个角色在这一镜里有没有被看见」。不含衔接逻辑与情绪——
        那两格是写给读者的工作说明，不是画面内容。"""
        return self.body + " " + self.sound + " " + self.fields.get("焦点", "")


class Unit:
    __slots__ = ("no", "secs", "first", "last", "scene", "refs", "prev")

    def __init__(self, no, secs, first, last, scene):
        self.no = no
        self.secs = secs
        self.first = first
        self.last = last
        self.scene = scene
        self.refs: list[tuple[str, str]] = []      # (编号, 实体)
        self.prev = ""


class Doc:
    def __init__(self):
        self.units: list[Unit] = []
        self.shots: list[Shot] = []
        self.names: dict[str, str] = {}            # 实体名 → 类别（角色/场景）

    def shot(self, no):
        for s in self.shots:
            if s.no == no:
                return s
        return None


def parse(path: Path) -> Doc:
    doc = Doc()
    cur_u = cur_s = None
    in_table = False
    for i, raw in enumerate(read_board_text(path).splitlines(), 1):
        line = raw.rstrip()
        s = line.strip()

        # 本集参考图表：| @图1 | 陆霜白 | `人物/陆霜白.png` |
        if s.startswith("|"):
            m = REF_TABLE.match(s)
            if m:
                in_table = True
                ent = m.group(2).strip()
                # 类别从文件路径读：`.../场景/xxx.jpg` 是场景，其余当角色。
                # 只有角色才查「在场断层」——场景不在画面里只是没拍它，不是缺陷。
                doc.names[ent] = "场景" if "/场景/" in s else "角色"
                continue
            if in_table and set(s) <= set("|-: "):
                continue
            in_table = False
        else:
            in_table = False

        m = UNIT_HEAD.match(s)
        if m:
            sm = SCENE_IN_HEAD.search(s)
            cur_u = Unit(int(m.group(1)), float(m.group(2)),
                         int(m.group(3)), int(m.group(4)),
                         sm.group(1) if sm else "")
            doc.units.append(cur_u)
            cur_s = None
            continue

        if cur_u and s.startswith("参考：") or (cur_u and s.startswith("参考:")):
            for no, ent in REF_INLINE.findall(s):
                e = re.sub(r"[（(].*$", "", ent).strip()
                if e:
                    cur_u.refs.append((no, e))
                    doc.names.setdefault(e, "")
            continue
        if cur_u and s.startswith("承接上一单元"):
            cur_u.prev = s.split("：", 1)[-1].split(":", 1)[-1].strip()
            continue

        m = SHOT_NO.match(s)
        if m:
            cur_s = Shot(int(m.group(1)), cur_u.no if cur_u else 0,
                         cur_u.scene if cur_u else "", i)
            doc.shots.append(cur_s)
            continue
        if cur_s is not None:
            m = FIELD.match(s)
            if m:
                cur_s.fields[re.sub(r"\s+", "", m.group(1))] = m.group(2).strip()

    doc.shots.sort(key=lambda x: x.no)
    return doc


# ---------------------------------------------------------------- C-01 在场角色断层

def check_gaps(doc: Doc, gap: int):
    """角色在同一场次内「挂参考的单元序列断了一截又接上」。

    为什么用这个判据：单纯「文字里没提他」查不出关键问题——第8集陆霜白
    镜头15 掠进殿，此后 12 个单元的参考行里都没有她，稿子等于宣布「她不在
    画面」，直到镜头76 才「从暗处闪出」。文字里确实没有她，所以只能看参考行。

    而「某单元没挂参考」本身不一定错：她可能只是没入画。真正错的是
    **挂 → 不挂若干单元 → 又挂**：同一个人在同一场次里不可能退出画面
    十几分钟再原地回来，中间那段要么漏挂了他（模型会把他画没），
    要么他确实离开了却没有可见交代。

    豁免：中间那段的承接句写明了他的去向——「已退出门外」「留在门外」，
    或者**「藏在某处暗处、本段只给轮廓不给脸」**。后者不算缺陷：人在画面里
    （观众看得见暗处有个人），但形态不足以挂参考图，硬挂反而会让模型把她画清楚。
    """
    probs = []
    # 角色 → [(单元号, 首镜, 末镜)]。按**整集**排，不按场次分——
    # 最典型的缺口正好跨场：陆霜白 8-1 镜头19 掠进殿，8-2 要到镜头76 才再出现。
    # 按场次分会把这段切成两半，两边都不到阈值，问题就漏了。
    where: dict[str, list[tuple[int, int, int, str]]] = {}
    for u in doc.units:
        for _n, e in u.refs:
            if doc.names.get(e) != "角色":
                continue
            where.setdefault(e, []).append((u.no, u.first, u.last, u.scene))

    for e, seq in where.items():
        seq.sort()
        for (u0, _f0, l0, sc0), (u1, f1, _l1, sc1) in zip(seq, seq[1:]):
            if u1 - u0 < 2:
                continue                     # 相邻单元连续挂，正常
            # 含恢复单元自己：豁免句通常写在「她一直在暗处」那一单元的承接行上，
            # 只查中间段会漏掉最自然的那种写法。
            between = [u for u in doc.units if u0 <= u.no <= u1]
            gap_shots = f1 - l0
            if gap_shots < gap:
                continue
            if any(any(w in u.prev for w in ("离开", "退出门", "留在门外",
                                             "先走", "不在", "已退", "昏迷",
                                             "暗处", "藏进", "不挂参考", "未现身"))
                   for u in between):
                continue
            probs.append({
                "rule": "C-01", "level": "提示", "name": "在场角色消失",
                "scene": sc0 if sc0 == sc1 else f"{sc0}→{sc1}",
                "shot": f"{l0 + 1}–{f1 - 1}",
                "detail": f"「{e}」镜头 {l0} 还在（单元 {u0:02d}／{sc0}），"
                          f"镜头 {f1} 又出现（单元 {u1:02d}／{sc1}），"
                          f"中间 {gap_shots} 镜没挂他的参考、"
                          f"画面里也没有他，且没有离开的交代——"
                          f"要么补一个可见的在场，要么写明他退到哪去了",
                "key": f"{e}@{u0}-{u1}",
            })
    return _dedup(probs)


# ---------------------------------------------------------------- C-02 互斥道具

# 每组是「不能同时成立」的表述。命中的镜头会被逐条报出。
EXCLUSIVE = [
    {
        "name": "手部：裸手 vs 铁手套",
        # 「指节」不算裸手特征——铁手套也有指节。只留裸手独有、手套上不可能有的。
        "a": ("掌纹", "指甲", "指腹的纹"),
        "b": ("铁手套", "手套", "覆着手套"),
        "why": "同一双手不能既是能看清掌纹的裸手、又戴着铁手套。"
               "外观以资产图为准，正文只写一种。",
    },
]


def check_exclusive(doc: Doc):
    probs = []
    for grp in EXCLUSIVE:
        hit_a, hit_b = [], []
        for sh in doc.shots:
            t = sh.text
            if any(w in t for w in grp["a"]):
                hit_a.append(sh.no)
            if any(w in t for w in grp["b"]):
                hit_b.append(sh.no)
        if hit_a and hit_b:
            # 同一镜里同时出现 → 必然是错的（一双手不能既是裸手又戴手套），阻断。
            # 跨镜出现 → 可能分属两个人（沈照的裸手 vs 赵横的铁手套），只提示，
            # 由人按角色归属判。这一层区分不做，40 集每集都会有一次假阻断。
            same = sorted(set(hit_a) & set(hit_b))
            probs.append({
                "rule": "C-02",
                "level": "阻断" if same else "提示",
                "name": "互斥道具并存" if same else "互斥道具备选（需按角色归属判）",
                "scene": doc.shots[0].scene if doc.shots else "",
                "shot": f"{hit_a[0]}/{hit_b[0]}",
                "detail": (f"{grp['name']}：镜头 {same} 内同时出现两种写法。{grp['why']}"
                           if same else
                           f"{grp['name']}：镜头 {hit_a[:6]} 写裸手，"
                           f"镜头 {hit_b[:6]} 写手套，不在同一镜——"
                           f"若分属不同角色则正常，按角色归属逐条确认；"
                           f"{grp['why']}"),
                "key": grp["name"],
            })
    return probs


# ---------------------------------------------------------------- C-03 人数不变量

# 只认「总量」：三名死士 / 死士三人 / 剩下两名。排除「其中一名」「另一个」——
# 那是从队伍里点个人出来，不是总量变化。
COUNT_PAT = re.compile(
    r"(?<![其另\d])([一二两三四五六七八九十\d]+)\s*(?:名|个|人)\s*死士")
TOTAL_CTX = ("共", "只剩", "剩下", "余下", "三人", "两名", "三人站", "队伍")



def _is_total(shot_text: str, m, v: int) -> bool:
    """这条计数说的是总量还是个体。

    「一名死士从队伍里出来」是个体动作，不是「全队只剩一人」——
    这类误判会让每集都报一次假警，必须排掉。
    """
    if v == 1:
        ctx = shot_text[max(0, m.start() - 10):m.start() + 12]
        # 只有「只剩一名」「剩下一名」才是总量
        return any(w in ctx for w in ("只剩", "剩下", "余下", "仅剩"))
    ctx = shot_text[max(0, m.start() - 8):m.start()]
    return not any(w in ctx for w in ("其中", "另", "每"))


def check_counts(doc: Doc):
    """人数要守恒：说好三名，掉下去一个，之后就该是两名。

    报的不是「数字不同」，而是「数字变了但没有减员的可见交代」。
    """
    probs = []
    seq = []          # (镜号, 数量)
    for sh in doc.shots:
        for m in COUNT_PAT.finditer(sh.text):
            v = cn_num(m.group(1))
            if v and _is_total(sh.text, m, v):
                seq.append((sh.no, v))
    if len(seq) < 2:
        return probs
    for (n0, c0), (n1, c1) in zip(seq, seq[1:]):
        if c1 >= c0:
            continue
        # 减员要有可见原因：坠落/倒地/退出画面
        between = " ".join(s.text for s in doc.shots if n0 < s.no <= n1)
        if any(w in between for w in ("坠", "掉进", "落进", "坑", "倒下", "退出门", "留在门外")):
            continue
        probs.append({
            "rule": "C-03", "level": "提示", "name": "人数跳变",
            "scene": doc.shots[0].scene if doc.shots else "",
            "shot": f"{n0}→{n1}",
            "detail": f"镜头 {n0} 是 {c0} 人，镜头 {n1} 变成 {c1} 人，"
                      f"中间没有减员的可见交代",
        })
    return probs


# ---------------------------------------------------------------- C-04 位置口径

# 同场相邻镜头里描述同一个人「离某参照物多远」，口径必须一致。
# 只查「五步 / 三步 / 一步」这类明确距离 + 「门槛内 / 门槛外」。
# 「退到第五步」「离庙门五步」算数；「不到两寸」「不止三步」不算——那是否定或约量。
DIST = re.compile(
    r"(?:离|距|门外|停在|退到|走到|到)(?<!不到)[^，。]{0,6}?"
    r"([一二两三四五七八九十\d]+)\s*(步|寸|尺)")
IN_OUT = re.compile(r"门槛(内|外)|门(内|外)")


def check_position(doc: Doc):
    """距离口径突变：镜头16 说「五步」，镜头17 说「门槛前一寸」。

    这是同一场里同一件事的两个数——必须对不上就是硬伤，观众会记住前一个。
    """
    probs = []
    prev = None
    for sh in doc.shots:
        m = DIST.search(sh.body)
        if not m:
            continue
        cur = (sh.no, cn_num(m.group(1)), m.group(2))
        # 单位不同（五步 vs 一寸）本身就是口径冲突；同单位差 ≥2 才算跳变
        conflict = bool(prev and prev[1] and cur[1] and (
            prev[2] != cur[2] or abs(prev[1] - cur[1]) >= 2))
        if conflict:
            # 中间要有「走过去/追上来」的可见位移，否则算跳变
            between = " ".join(s.body for s in doc.shots if prev[0] < s.no < cur[0])
            if not any(w in between for w in ("走到", "跨过", "上前", "逼近", "退到", "挪")):
                probs.append({
                    "rule": "C-04", "level": "提示", "name": "距离口径跳变",
                    "scene": sh.scene, "shot": f"{prev[0]}→{cur[0]}",
                    "detail": f"镜头 {prev[0]} 写「{prev[1]} 步」，"
                              f"镜头 {cur[0]} 写「{cur[1]} 步」，中间没有可见位移",
                })
        prev = cur
    return probs


# ---------------------------------------------------------------- 汇总

def _dedup(probs):
    seen, out = set(), []
    for p in probs:
        k = (p["rule"], p.get("key", ""), p.get("shot", ""))
        if k in seen:
            continue
        seen.add(k)
        out.append(p)
    return out


ORDER = ["C-02", "C-03", "C-04", "C-01"]


def audit(path: Path, gap: int = 15):
    doc = parse(path)
    if not doc.shots:
        raise SystemExit(f"❌ 解析 0 镜：{path}\n"
                         f"   这是九字段单元稿吗？本脚本按 `### 生成单元` + "
                         f"`镜头编号：N` 解析。")
    probs = []
    probs += check_exclusive(doc)
    probs += check_counts(doc)
    probs += check_position(doc)
    probs += check_gaps(doc, gap)
    probs.sort(key=lambda p: (ORDER.index(p["rule"]), p.get("shot", "")))
    return doc, probs


def render(path: Path, doc: Doc, probs) -> str:
    lines = [f"# 连贯性审计：{path.name}", ""]
    lines.append(f"单元 {len(doc.units)} 个｜镜头 {len(doc.shots)} 个"
                 f"｜总时长 {sum(u.secs for u in doc.units):.1f}s")
    block = [p for p in probs if p["level"] == "阻断"]
    hint = [p for p in probs if p["level"] != "阻断"]
    lines.append(f"│ 必须改 {len(block)} 项｜需确认 {len(hint)} 项")
    for title, group in (("必须改", block), ("需确认", hint)):
        if not group:
            continue
        lines.append(f"\n## {title}（{len(group)} 项）")
        for p in group:
            lines.append(f"- **{p['rule']} {p['name']}** "
                         f"{p['scene']} 镜头 {p['shot']}")
            lines.append(f"  {p['detail']}")
    if not probs:
        lines.append("\n✅ 四项可数判据全过。注意：这只证明「可数的都对得上」，"
                     "不证明「接得上」——因果、动机、该不该在这儿仍需读稿。")
    return "\n".join(lines)


def main(argv=None) -> int:
    force_utf8_stdout()
    ap = argparse.ArgumentParser(description="九字段稿连贯性审计")
    ap.add_argument("target", help="九字段稿文件，或 --batch 时的目录")
    ap.add_argument("--batch", action="store_true", help="目录下全部单元稿逐个审计并汇总")
    ap.add_argument("--gap", type=int, default=15,
                    help="角色连续多少镜未出现算断层（默认 15）")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    args = ap.parse_args(argv)

    if args.batch:
        d = Path(args.target)
        if not d.is_dir():
            print(f"❌ 不是目录：{d}", file=sys.stderr)
            return 2
        files = sorted(d.glob("第*集_单元稿.md"))
        if not files:
            print(f"❌ 目录里没有 `第*集_单元稿.md`：{d}", file=sys.stderr)
            return 2
        rows, total, failed = [], 0, []
        for f in files:
            try:
                doc, probs = audit(f, args.gap)
            except SystemExit as e:
                print(f"⚠️ {f.name}: {e}", file=sys.stderr)
                failed.append(f.name)
                continue
            block = sum(1 for p in probs if p["level"] == "阻断")
            total += len(probs)
            rows.append((f.name, len(doc.shots), len(probs), block))
        print(f"{'文件':<22}{'镜数':>6}{'问题':>6}{'阻断':>6}")
        for name, n, p, b in rows:
            flag = "  ←" if b else ""
            print(f"{name:<22}{n:>6}{p:>6}{b:>6}{flag}")
        print(f"\n合计 {len(rows)} 集｜问题 {total} 项")
        # 全部解析失败时曾经 return 0：一集没查，退出码却说「通过」。
        # 未纳入的文件数必须能把退出码翻成失败，否则批量结果无从判断覆盖率。
        if failed:
            print(f"⚠️ {len(failed)}/{len(files)} 个文件没解析出来，本次只覆盖其余 {len(rows)} 集："
                  f"{'、'.join(failed[:5])}{' 等' if len(failed) > 5 else ''}")
            return 2
        return 1 if total else 0

    p = Path(args.target)
    doc, probs = audit(p, args.gap)
    if args.format == "json":
        print(json.dumps({"file": p.name, "units": len(doc.units),
                          "shots": len(doc.shots),
                          "problems": probs}, ensure_ascii=False, indent=2))
    else:
        print(render(p, doc, probs))
    return 1 if any(x["level"] == "阻断" for x in probs) else 0


if __name__ == "__main__":
    raise SystemExit(main())
