# -*- coding: utf-8 -*-
"""出稿渲染：单元头 + 参考行 + 光环境 + 九字段。

**镜头内容一字不改**，只做分组与字段映射——所以本模块里没有任何文案生成逻辑。
"""
import re
from pathlib import Path

from .packer import make_focus
from .refs import format_ref

def _unit_ents(u, k, refinfo):
    """取本单元参考行的实体名。

    有 refinfo 时用它算好的 per_unit；没有（未传 --refs）时退回本场 cast——
    这条分支原来直接 `refinfo["per_unit"][k-1]`，**没给 --refs 就 TypeError**，
    于是「不带索引出稿」这个用法一直是坏的，只是没人跑到。
    """
    if refinfo and refinfo.get("per_unit") and k - 1 < len(refinfo["per_unit"]):
        return refinfo["per_unit"][k - 1]
    out = []
    for t in re.split(r"[，,、/]+", u["scene"].get("cast") or ""):
        t = t.strip()
        if t and t not in out:
            out.append(t)
    return out


def render_episode(ep_no, scenes, units, out_path: Path, src: Path, refinfo=None):
    lines = [f"# 《照雪行》第{ep_no}集 · 生成单元稿（由 {src.name} 自动聚合）",
             "",
             f"> 规则：`references/unit-aggregation.md`；单元 {len(units)} 个，"
             f"总时长 {round(sum(u['dur'] for u in units), 1)}s。",
             "> **原稿未改动。** 本稿为投喂用的九字段形态，镜头内容一字未改，只做了分组与字段映射。",
             ""]
    if refinfo and refinfo.get("files"):
        L = ["## 本集参考图（投喂前按此上传）", "",
             "| 编号 | 实体 | 文件（相对资产根） |", "|:--|:--|:--|"]
        for tag, (e, f, also) in sorted(refinfo["files"].items(),
                                        key=lambda kv: int(kv[0].replace("@图", ""))):
            label = e + (f"（同指 {'、'.join(also)}）" if also else "")
            L.append(f"| {tag} | {label} | `{f}` |")
        if refinfo.get("unresolved"):
            L.append("")
            L.append(f"> ⚠️ 未映射 {len(refinfo['unresolved'])} 个："
                     + "、".join(refinfo["unresolved"])
                     + "——需在 `_规范/资产索引.md` 里定版或加别名，否则这几张图没有对应文件。")
        L.append("")
        lines += L
    for k, u in enumerate(units, 1):
        sc = u["scene"]
        first, last = u["shots"][0]["no"], u["shots"][-1]["no"]
        lines.append(f"### 生成单元 {k:02d} ｜ {u['dur']:.1f} 秒 · 9:16 · 24fps "
                     f"｜ 覆盖 镜头 {first}–{last} ｜ 场 {sc['id']} {sc['name']}")
        # 原稿里「/」是并列分隔符（如「闪回·听雪楼 / 街道」），不是实体名的一部分
        lines.append(format_ref(_unit_ents(u, k, refinfo), refinfo))
        lines.append(f"光环境：{sc['tod']}——光源须能在画面里指认，从时代白名单里选")
        lines.append("")
        t = 0.0
        for sh in u["shots"]:
            d = sh["dur"]
            lines.append(f"镜头编号：{sh['no']}")
            lines.append(f"时长：{d:g} 秒（{t:g}-{t + d:g}）")
            size = (sh.get("size") or "").split("/")[0].strip() or "（未填）"
            lines.append(f"景别：{size}")
            lines.append(f"运镜提示：{sh.get('mv') or '（未填）'}")
            # 画面描述只出模型能用的画面内容。关联剧本不再拼进正文：
            # 那是给人看的溯源信息，混进提示词会让模型把「原文：行1455–1456」当画面内容，
            # 也违反「解释性语句不进正文」。全库曾因此污染 1393/4325 处（32.2%）。
            # 溯源需求改由原稿的「关联剧本」字段承担，不进投喂稿。
            desc = sh.get("desc") or "（未填）"
            desc = re.sub(r"^原文：[^｜]*｜", "", desc)
            lines.append(f"画面描述：{desc}")
            lines.append(f"音效：{sh.get('sound') or '（未填）'}")
            lines.append(f"焦点：{make_focus(sh.get('desc') or '')}")
            lines.append(f"衔接逻辑：{sh.get('link') or '（未填）'}")
            lines.append(f"情绪&节奏：{re.sub(r'[（(][^）)]*[）)]', '', sh.get('emo') or '').strip() or '（未填）'}")
            lines.append("　")
            t += d
        lines.append("")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
