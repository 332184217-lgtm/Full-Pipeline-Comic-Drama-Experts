#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""emit_feed.py —— 把 v2 交付稿（段落表格）派生为投喂视图（按模型家族）。

**只搬字段，不生成一个字的文案。** 裁决见 `docs/adr/ADR-003-delivery-format-v2.md`；
模型家族路由见 `references/model-feeding-templates.md`（主理人 2026-11-13 裁决）。

为什么需要它：v2 是给人读的（段落表格扫读快），模型吃的是逐镜字段块。
两者若靠手工转，必然漂移——所以派生必须是脚本，且带 `--check` 对拍。

两个家族：
- `--family seedance`（默认）：九字段投喂视图，中文，字节口径与历史一致；
- `--family h3`：MiniMax H3 字段化骨架——**只搬结构与官方固定句**（指令行、字段名、
  `[Shot N] At MM:SS.mmm` 切分、`<d>[中文] 台词</d>`、说话人 `(S1)` 编号、画外音固定短语），
  描述性内容仍为中文原文并标「（待译英文）」。官方要求正文英文（台词原语言保留），
  翻译是人的活，工具不代写——与 `to_v2.py` 的「（待补）」纪律同源。

用法：
    python emit_feed.py <v2稿.md>                                # seedance 九字段 → stdout
    python emit_feed.py <v2稿.md> --out 投喂稿.md                # 写文件
    python emit_feed.py <v2稿.md> --check <九字段稿.md>          # 逐镜对拍（仅 seedance）
    python emit_feed.py <v2稿.md> --family h3 [--h3-mode t2va|i2va|fl2va|l2va|ref2va]
    # --h3-mode 不传则按单元推断：有参考行（@图N）→ ref2va，无 → t2va

退出码三态（与本库其他脚本一致）：0 通过 / 1 查出差异 / 2 没查成。
"""
import argparse
from collections import Counter
import re
import sys
from pathlib import Path

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from _shared import clean_speaker, force_utf8_stdout  # noqa: E402
from lintlib.parser import parse_file  # noqa: E402
from lintlib.patterns import UNIT_RE  # noqa: E402

# 段落头的 ▸ 项：原文写法 → 注释里的标签
HEAD_ITEMS = ("叙事定位", "角色瞬间", "场景", "人物", "关键物", "参考")


def head_of(lines, unit):
    """取段落头下面的 ▸ 项（含关键物，不含原文块和镜头表）。"""
    out = {}
    start = unit["line"]          # 段落标题行（1 起）
    for l in lines[start:start + 12]:
        s = l.strip()
        if s.startswith("|"):
            break
        for k in HEAD_ITEMS:
            if s.startswith(f"▸ {k}") or s.startswith(f"▸{k}"):
                out[k] = s.split("：", 1)[-1].strip()
    return out


def _preamble(lines):
    """取 v2 稿头的 blockquote 元数据，作为投喂补充原样保留。"""
    first_unit = next((i for i, line in enumerate(lines)
                       if UNIT_RE.match(line.strip())), len(lines))
    return [line.strip()[1:].strip() for line in lines[:first_unit]
            if line.strip().startswith(">") and line.strip() != ">"]


def _uncovered(lines):
    """取稿尾「未覆盖声明」正文，保留检查未执行和放行边界。"""
    start = next((i for i, line in enumerate(lines)
                  if line.strip() == "## 未覆盖声明"), None)
    if start is None:
        return []
    out = []
    for line in lines[start + 1:]:
        s = line.strip()
        if s.startswith("## "):
            break
        if s:
            out.append(s[1:].strip() if s.startswith(">") else s)
    return out


def _f(x):
    """秒数一律一位小数（2.0 / 0.0）——九字段稿的习惯写法，也是 W-10 的 0.5 网格口径。"""
    if isinstance(x, (int, float)):
        return f"{float(x):.1f}"
    return str(x)


def render(path):
    lines, units, _implicit = parse_file(path)
    name = Path(path).name
    out = [f"# {name} · 九字段投喂视图",
           "",
           "> 由 `emit_feed.py` 从 v2 交付稿自动派生，**镜头内容一字未改**，只做字段搬运。",
           "> 改动请改 v2 交付稿后重新派生；直接改本文件会造成两个真源。",
           ""]
    preamble = _preamble(lines)
    if preamble:
        out += ["## 稿件交接补充"] + [f"> {line}" for line in preamble] + [""]
    for u in units:
        if not u["shots"]:
            continue
        h = head_of(lines, u)
        for k in ("叙事定位", "角色瞬间", "场景", "人物", "关键物"):
            if h.get(k):
                out.append(f"> 段落 {u['no']:02d} {k}：{h[k]}")
        if any(h.get(k) for k in ("叙事定位", "角色瞬间", "场景", "人物")):
            out.append("")

        first, last = u["shots"][0]["n"], u["shots"][-1]["n"]
        out.append(f"### 生成单元 {u['no']:02d} ｜ {_f(u['decl'])} 秒 ｜ 覆盖 镜头 {first}–{last}")
        # 参考行优先用段落头里那条（原文写法 `@图1 = 沈照｜…`）
        ref = h.get("参考")
        if ref:
            out.append(f"参考：{ref}")
        out.append("")

        t = 0.0
        for sh in u["shots"]:
            d = sh.get("dur") or 0.0
            s, e = t, round(t + d, 2)
            t = e
            out.append(f"镜头编号：{sh['n']}")
            out.append(f"时长：{_f(d)} 秒（{_f(s)}-{_f(e)}）")
            out.append(f"景别：{sh.get('size') or ''}")
            out.append(f"运镜提示：{sh.get('mv') or ''}")
            out.append(f"画面描述：{sh.get('body') or ''}")
            out.append(f"音效：{sh.get('sound') or ''}")
            out.append(f"光影氛围：{sh.get('light') or '—'}")
            out.append(f"焦点：{sh.get('focus') or ''}")
            out.append(f"衔接逻辑：{sh.get('link') or ''}")
            emo = (sh.get("emo") or "").strip()
            out.append(f"情绪&节奏：{emo}" if emo else "情绪&节奏：—")
            out.append("")
    uncovered = _uncovered(lines)
    if uncovered:
        out += ["## 未覆盖声明"] + [f"> {line}" for line in uncovered] + [""]
    return out


def derive_text(path) -> str:
    """v2 稿 → 九字段全文。给下游审计脚本复用（不要把派生逻辑抄第二份）。"""
    return "\n".join(render(path))


# ---------- H3 家族（MiniMax 海螺）投喂骨架 ----------
# 官方模版逐字出处：references/model-feeding-templates.md §三
#（调研报告 docs/reports/官方视频提示词模版调研-2026-11-13.md §一）。
# 纪律：只搬结构与官方固定句；描述性内容保持中文原文并标（待译英文）。

H3_MODES = ("t2va", "i2va", "fl2va", "l2va", "ref2va")

# 音效字段里的台词行：完整台词/内心独白 名字（标记）："内容"
_DLGLINE_RE = re.compile(
    r"(?:完整台词|内心独白)\s*([^（(\n：:]{1,24})"
    r"(?:[（(]([^）)]{0,24})[）)])?\s*[：:]\s*[“\"]([^”\"]+)[”\"]?")
# 画外音类标记（官方要求固定短语 says in an off-screen voiceover + 嘴唇闭合声明）
_VO_RE = re.compile(r"OS|画外|内心", re.I)


def _h3_time(t: float) -> str:
    """秒 → 官方 MM:SS.mmm（毫秒精度切点）。"""
    m, s = divmod(round(t, 3), 60)
    return f"{int(m):02d}:{s:06.3f}"


def _shot_dialogues(sh):
    """[(名字, 标记, 台词)]——从音效字段抽台词行。

    名字必须过 `clean_speaker`：字段里常写「沈照道：…」，不过清洗就会把
    「沈照道」和「沈照」当成两个说话人、编出两个 S 号。
    """
    out = []
    for m in _DLGLINE_RE.finditer(sh.get("sound") or ""):
        out.append((clean_speaker(m.group(1).strip()), (m.group(2) or "").strip(), m.group(3)))
    return out


def _ambient(shots):
    """台词以外的声音素材（去重）。官方 §4.6：soundscape 不重复台词、1–4 句概括。

    同一句环境音模板在每镜重复（W-14 模板句现象），原样搬会把一句抄 N 遍——
    官方口径是「概括」，机械去重保序即可，不代写概括。
    """
    parts, seen = [], set()
    for sh in shots:
        s = _DLGLINE_RE.sub("", sh.get("sound") or "")
        s = re.sub(r"\s+", " ", s).strip(" 。；;，,")
        if s and s not in seen:
            seen.add(s)
            parts.append(s)
    return " ".join(parts)


def _ref_subjects(ref):
    """参考行 `@图1 = 沈照｜@图2 = 陆霜白` → [(图号, 名字)]。"""
    return [(int(m.group(1)), m.group(2).strip())
            for m in re.finditer(r"@图\s*(\d+)\s*=\s*([^｜|]+)", ref or "")]


def _instruction(mode, n_shots, dur):
    """官方固定指令行（逐字），必须是 prompt 第一行。T2VA 无指令行。"""
    if mode == "i2va":
        return ("For the target video, at 0.00 seconds into the target video, "
                "<Picture 1> (from [Shot 1]) is fully referenced.")
    ss = f"{dur:.2f}"
    if mode == "fl2va":
        return ("How the reference pictures align with the target video — "
                "Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; "
                f"Picture 2 (from Shot {n_shots}) aligns with the {ss}-second mark of the target video.")
    if mode == "l2va":
        return ("How the reference pictures align with the target video — "
                f"<Picture 1> (from [Shot {n_shots}]) aligns with the {ss}-second mark of the target video.")
    return ""


def _h3_shot_segments(shots, speakers):
    """逐镜片段拼成一段（官方口径：multimodal description 是沿时间轴的连续段落）。

    首镜不带 At；后续镜 `[Shot N] At MM:SS.mmm, the camera cuts to`（官方切分短语）。
    台词：名字 (S1) says: <d>[中文] 原文</d>——官方 §4.4 要求台词逐字保留、不翻译，
    语言标签按原语言写；画外音走官方固定短语并附嘴唇闭合声明。
    """
    segs = []
    t = 0.0
    for k, sh in enumerate(shots, 1):
        d = sh.get("dur") or 0.0
        head = (f"[Shot {k}]" if k == 1
                else f"[Shot {k}] At {_h3_time(t)}, the camera cuts to")
        body = (f"（待译英文）景别·视角：{sh.get('size') or ''}"
                f"｜运镜：{sh.get('mv') or ''}｜画面：{sh.get('body') or ''}")
        dlgs = []
        for name, marker, line in _shot_dialogues(sh):
            sid = speakers.get(name)
            tag = f"{name} ({sid})" if sid else name
            if _VO_RE.search(marker):
                dlgs.append(f"{tag} says in an off-screen voiceover: <d>[中文] {line}</d> "
                            "while the on-screen character's lips remain completely closed")
            else:
                dlgs.append(f"{tag} says: <d>[中文] {line}</d>")
        seg = head + " " + body
        if dlgs:
            seg += " " + " ".join(dlgs)
        segs.append(seg)
        t = round(t + d, 3)
    return " ".join(segs)


def _render_unit_h3(u, h, mode):
    shots = u["shots"]
    first, last = shots[0]["n"], shots[-1]["n"]
    out = [f"### 生成单元 {u['no']:02d} ｜ {_f(u['decl'])} 秒 ｜ "
           f"覆盖 镜头 {first}–{last} ｜ H3 模式：{mode}"]
    # 投喂信息（代码框外，不进提示词——纯净度纪律同 seedance2-prompt-gates §二）
    speakers = {}
    for sh in shots:
        for name, _mk, _l in _shot_dialogues(sh):
            if name and name not in speakers:
                speakers[name] = f"S{len(speakers) + 1}"
    notes = []
    if speakers:
        notes.append("说话人编号 " + " / ".join(f"{v}＝{k}" for k, v in speakers.items())
                     + "；官方要求首次出现处用英文补身份描述（角色类型/年龄/性别/音色）")
    refs = _ref_subjects(h.get("参考"))
    if refs:
        notes.append("参考映射 " + " / ".join(f"@图{n}={name}→<Picture {n}>" for n, name in refs)
                     + "；<Subject>/<Picture> 标签定义需人工核对（官方规则见 model-feeding-templates §3.3）")
    for n in notes:
        out.append(f"# 投喂信息（不进提示词）：{n}")
    out += ["", "```text"]
    if mode == "ref2va":
        subj = " ".join(
            f"<Subject {i}> is {name}, appearance from <Picture {n}>（@图{n}）."
            for i, (n, name) in enumerate(refs, 1)
        ) or "（待补：本单元参考行没有 @图N 映射，先补 v2 段落头的「参考」项）"
        out += [
            "subject_definitions: " + subj
            + "（待译英文：按官方句式补身份描述）", "",
            "summary: （待补）任务类型前缀＋一句任务概述——前缀是固定英文枚举"
            "（如 [video generation + character consistency]），见 model-feeding-templates §3.3", "",
            "retention_analysis: （待补）参考保留度：fully_preserved / partially_preserved / "
            "attribute_transfer / weak_reference（音频 fully_copy / partially_copy / reference / "
            "weak_reference）", "",
            "detailed_description: （待译英文，目标 350–500 词）"
            + _h3_shot_segments(shots, speakers)]
    else:
        ins = _instruction(mode, len(shots), u["decl"] or 0.0)
        if ins:
            out += [ins, ""]
        out.append("integrated_multimodal_description: " + _h3_shot_segments(shots, speakers))
    amb = _ambient(shots)
    out += ["",
            "overall_soundscape: "
            + (f"（待译英文）{amb}" if amb else "（待补）本单元音效字段没有台词以外的声音素材"),
            "",
            "non_diegetic_music: N/A（v2 稿无逐段配乐字段，BGM 由 edit_plan.py 产出；"
            "需要配乐时人工改写为 1–3 句英文——官方禁情绪形容词）",
            "```", ""]
    return out


def render_h3(path, mode=""):
    """v2 稿 → H3 家族投喂骨架（每个生成单元＝一次生成任务＝一个提示词包）。"""
    lines, units, _implicit = parse_file(path)
    name = Path(path).name
    mode_note = (f"统一 {mode}（--h3-mode 指定）" if mode
                 else "按单元推断：有参考行→ref2va，无→t2va（--h3-mode 可覆盖）")
    out = [f"# {name} · H3 投喂视图（MiniMax H3 家族）",
           "",
           "> 由 `emit_feed.py --family h3` 从 v2 交付稿自动派生：只搬结构与官方固定句"
           "（指令行／字段名／`[Shot N] At MM:SS.mmm` 切分／`<d>[中文] 台词</d>`／说话人编号），"
           "**不生成一个字的英文文案**——描述性内容保持中文原文并标「（待译英文）」，"
           "按官方指南译成英文后才可投喂。",
           "> 官方模版：`references/model-feeding-templates.md` §三；逐字出处："
           "`docs/reports/官方视频提示词模版调研-2026-11-13.md`。",
           "> 改动请改 v2 交付稿后重新派生；直接改本文件会造成两个真源。",
           f"> 模式：{mode_note}。",
           ""]
    for u in units:
        if not u["shots"]:
            continue
        h = head_of(lines, u)
        m = mode or ("ref2va" if h.get("参考") else "t2va")
        out += _render_unit_h3(u, h, m)
    return out


# ---------- --check 对拍 ----------

CMP_KEYS = (("dur", "时长"), ("size", "景别"), ("mv", "运镜"),
            ("body", "画面描述"), ("sound", "音效"), ("light", "光影氛围"),
            ("focus", "焦点"), ("emo", "情绪&节奏"), ("link", "衔接"))


def _norm(v):
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:g}"
    return " ".join(str(v).replace("｜", "|").split())


def _key_items(lines):
    """按段落号取「关键物」；兼容 v2 段落头和已派生投喂补充。"""
    found = {}
    current = None
    for line in lines:
        s = line.strip()
        m = UNIT_RE.match(s)
        if m:
            current = int(m.group(1))
            continue
        m = re.match(r"^▸\s*关键物\s*[：:]\s*(.+?)\s*$", s)
        if m and current is not None:
            found[current] = m.group(1)
            continue
        m = re.match(r"^>\s*段落\s*(\d+)\s+关键物\s*[：:]\s*(.+?)\s*$", s)
        if m:
            found[int(m.group(1))] = m.group(2)
    return found


def _preamble_snapshot(lines):
    """归一化稿头交接补充，兼容 v2 原稿和派生视图。"""
    marker = next((i for i, line in enumerate(lines)
                   if line.strip() == "## 稿件交接补充"), None)
    if marker is not None:
        out = []
        for line in lines[marker + 1:]:
            s = line.strip()
            if not s:
                if out:
                    break
                continue
            if not s.startswith(">"):
                break
            out.append(s[1:].strip())
        return out
    return _preamble(lines)


def _uncovered_snapshot(lines):
    return _uncovered(lines)


_SHOT_FIELD_RE = re.compile(
    r"^(?:镜头编号|时长|景别|运镜提示|画面描述|音效|光影氛围|焦点|衔接逻辑|情绪&节奏)："
)


def _metadata_snapshot(lines):
    """保留派生视图的非镜头字段，避免 --check 漏掉段头/参考/单元头。

    首行含源文件名，允许在库内投喂稿与重跑结果之间不同；其余管理元数据
    都是派生契约的一部分，不能只靠逐镜字段对拍代替。
    """
    out = []
    for index, line in enumerate(lines):
        s = line.rstrip()
        if index == 0 and s.startswith("# "):
            continue
        if _SHOT_FIELD_RE.match(s):
            continue
        if not s:
            continue
        out.append(s)
    return out


def compare(v2_path, feed_path):
    """逐镜比字段值。返回 (差异列表, 说明)。"""
    _l1, u1, _ = parse_file(v2_path)
    _l2, u2, _ = parse_file(feed_path)
    s1 = {sh["n"]: sh for u in u1 for sh in u["shots"]}
    s2 = {sh["n"]: sh for u in u2 for sh in u["shots"]}
    if not s1 or not s2:
        return [], f"v2 解析 {len(s1)} 镜、九字段解析 {len(s2)} 镜——有一边没解析出来，无法对拍"
    diffs = []
    n1 = Counter(sh["n"] for u in u1 for sh in u["shots"])
    n2 = Counter(sh["n"] for u in u2 for sh in u["shots"])
    duplicates = sorted({n for n, count in n1.items() if count > 1}
                        | {n for n, count in n2.items() if count > 1})
    if duplicates:
        diffs.append("重复镜号无法安全逐镜对拍：" + ", ".join(map(str, duplicates)))
    for n in sorted(set(s1) | set(s2)):
        if n not in s1:
            diffs.append(f"镜头{n}：九字段稿有，v2 稿无")
            continue
        if n not in s2:
            diffs.append(f"镜头{n}：v2 稿有，九字段稿无")
            continue
        for key, label in CMP_KEYS:
            a, b = _norm(s1[n].get(key)), _norm(s2[n].get(key))
            if a != b:
                diffs.append(f"镜头{n} {label}：v2「{a[:40]}」≠ 投喂「{b[:40]}」")
    k1, k2 = _key_items(Path(v2_path).read_text(encoding="utf-8").splitlines()), \
        _key_items(Path(feed_path).read_text(encoding="utf-8").splitlines())
    for no in sorted(set(k1) | set(k2)):
        if _norm(k1.get(no)) != _norm(k2.get(no)):
            diffs.append(f"段落{no:02d} 关键物：v2「{k1.get(no, '')}」≠ 投喂「{k2.get(no, '')}」")
    p1 = _preamble_snapshot(Path(v2_path).read_text(encoding="utf-8").splitlines())
    p2 = _preamble_snapshot(Path(feed_path).read_text(encoding="utf-8").splitlines())
    if p1 != p2:
        diffs.append("稿件交接补充（版本/状态/未放行边界）不一致")
    u1 = _uncovered_snapshot(Path(v2_path).read_text(encoding="utf-8").splitlines())
    u2 = _uncovered_snapshot(Path(feed_path).read_text(encoding="utf-8").splitlines())
    if u1 != u2:
        diffs.append("未覆盖声明不一致")
    expected_meta = _metadata_snapshot(render(v2_path))
    actual_meta = _metadata_snapshot(Path(feed_path).read_text(encoding="utf-8").splitlines())
    if expected_meta != actual_meta:
        limit = min(len(expected_meta), len(actual_meta))
        first = next((i for i in range(limit) if expected_meta[i] != actual_meta[i]), limit)
        want = expected_meta[first] if first < len(expected_meta) else "<缺失>"
        got = actual_meta[first] if first < len(actual_meta) else "<缺失>"
        diffs.append(f"派生结构第{first + 1}项：期望「{want[:80]}」≠ 投喂「{got[:80]}」")
    return diffs, ""


def main():
    force_utf8_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("path", help="v2 交付稿")
    ap.add_argument("--out", default="", help="写文件（默认打到 stdout）")
    ap.add_argument("--check", default="", help="与另一份九字段稿逐镜对拍（仅 seedance 家族）")
    ap.add_argument("--family", default="seedance", choices=["seedance", "h3"],
                    help="投喂格式家族（主理人 2026-11-13 裁决，路由见 "
                         "references/model-feeding-templates.md）：seedance=九字段投喂视图"
                         "（默认，字节口径与历史一致）；h3=MiniMax H3 字段化骨架"
                         "（结构与官方固定句，英文文案标待译）")
    ap.add_argument("--h3-mode", default="", choices=("", *H3_MODES),
                    help="--family h3 的生成模式；不传按单元推断"
                         "（有参考行→ref2va，无→t2va）")
    args = ap.parse_args()

    if not Path(args.path).is_file():
        print(f"找不到文件: {args.path}")
        return 2
    if args.out and args.check:
        out_path = Path(args.out).resolve()
        check_path = Path(args.check).resolve()
        if out_path == check_path:
            print("--out 与 --check 不能指向同一文件：先写出再对拍会覆盖旧目标，无法证明派生一致")
            return 2
    if args.check and not Path(args.check).is_file():
        print(f"找不到对拍文件: {args.check}")
        return 2
    if args.check and args.family == "h3":
        print("--check 对拍只支持 seedance 九字段视图——H3 输出是待译骨架，没有对拍基准")
        return 2
    if args.h3_mode and args.family != "h3":
        print("--h3-mode 只在 --family h3 时有意义")
        return 2
    lines, units, _ = parse_file(args.path)
    if not any(u["shots"] for u in units):
        print("v2 稿一个镜头都没解析出来——表头是不是没写成 `| 镜号 | … | 画面内容 | … |`？")
        return 2

    if args.family == "h3":
        text = "\n".join(render_h3(args.path, args.h3_mode)) + "\n"
    else:
        text = "\n".join(render(args.path)) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"已写 {args.out}（{sum(len(u['shots']) for u in units)} 镜）")
    else:
        sys.stdout.write(text)

    if args.check:
        diffs, why = compare(args.path, args.check)
        if why:
            print(why)
            return 2
        if diffs:
            print(f"对拍不一致 {len(diffs)} 处：")
            for d in diffs[:20]:
                print("  • " + d)
            return 1
        print("对拍一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
