#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""emit_feed.py —— 把 v2 交付稿（段落表格）派生为九字段投喂视图。

**只搬字段，不生成一个字的文案。** 裁决见 `docs/adr/ADR-003-delivery-format-v2.md`。

为什么需要它：v2 是给人读的（段落表格扫读快），模型吃的是逐镜九字段块。
两者若靠手工转，必然漂移——所以派生必须是脚本，且带 `--check` 对拍。

用法：
    python emit_feed.py <v2稿.md>                      # 打到 stdout
    python emit_feed.py <v2稿.md> --out 投喂稿.md       # 写文件
    python emit_feed.py <v2稿.md> --check <九字段稿.md>  # 逐镜对拍，0=一致 1=有差异 2=没查成

退出码三态（与本库其他脚本一致）：0 通过 / 1 查出差异 / 2 没查成。
"""
import argparse
import sys
from pathlib import Path

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from _shared import force_utf8_stdout  # noqa: E402
from lintlib.parser import parse_file  # noqa: E402
from lintlib.patterns import UNIT_RE  # noqa: E402

# 段落头的 ▸ 项：原文写法 → 注释里的标签
HEAD_ITEMS = ("叙事定位", "角色瞬间", "场景", "人物", "参考")


def head_of(lines, unit):
    """取段落头下面的 ▸ 项（叙事定位/角色瞬间/场景/人物/参考）。"""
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
    for u in units:
        if not u["shots"]:
            continue
        h = head_of(lines, u)
        for k in ("叙事定位", "角色瞬间", "场景", "人物"):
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
            out.append(f"焦点：{sh.get('focus') or ''}")
            out.append(f"衔接逻辑：{sh.get('link') or ''}")
            emo = (sh.get("emo") or "").strip()
            out.append(f"情绪&节奏：{emo}" if emo else "情绪&节奏：—")
            out.append("")
    return out


def derive_text(path) -> str:
    """v2 稿 → 九字段全文。给下游审计脚本复用（不要把派生逻辑抄第二份）。"""
    return "\n".join(render(path))


# ---------- --check 对拍 ----------

CMP_KEYS = (("dur", "时长"), ("size", "景别"), ("mv", "运镜"),
            ("body", "画面描述"), ("sound", "音效"), ("focus", "焦点"), ("link", "衔接"))


def _norm(v):
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:g}"
    return " ".join(str(v).replace("｜", "|").split())


def compare(v2_path, feed_path):
    """逐镜比字段值。返回 (差异列表, 说明)。"""
    _l1, u1, _ = parse_file(v2_path)
    _l2, u2, _ = parse_file(feed_path)
    s1 = {sh["n"]: sh for u in u1 for sh in u["shots"]}
    s2 = {sh["n"]: sh for u in u2 for sh in u["shots"]}
    if not s1 or not s2:
        return [], f"v2 解析 {len(s1)} 镜、九字段解析 {len(s2)} 镜——有一边没解析出来，无法对拍"
    diffs = []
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
    return diffs, ""


def main():
    force_utf8_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("path", help="v2 交付稿")
    ap.add_argument("--out", default="", help="写文件（默认打到 stdout）")
    ap.add_argument("--check", default="", help="与另一份九字段稿逐镜对拍")
    args = ap.parse_args()

    if not Path(args.path).is_file():
        print(f"找不到文件: {args.path}")
        return 2
    if args.check and not Path(args.check).is_file():
        print(f"找不到对拍文件: {args.check}")
        return 2

    lines, units, _ = parse_file(args.path)
    if not any(u["shots"] for u in units):
        print("v2 稿一个镜头都没解析出来——表头是不是没写成 `| 镜号 | … | 画面内容 | … |`？")
        return 2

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
