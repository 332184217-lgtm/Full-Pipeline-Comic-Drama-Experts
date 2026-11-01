# -*- coding: utf-8 -*-
"""
剧本跨集一致性工具 —— 构建脚本

职责：
  1. 读取 data/episodes.json（每集的结构化抽取结果）
  2. 跨集 diff，找出所有"状态切换点"（服装/技能/身体状态/道具/场景）
  3. 合成资产台账（每个造型 ID 的出现区间）
  4. 渲染 HTML 看板 + 导出 Excel 交接表

用法：
  python build.py

不要手改 data/changes.json、data/assets.json，它们每次运行都会重算。
"""

import json
import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "libs"))
WORK = SKILL_DIR          # 由 main() 用 --workdir 覆盖

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# ---------------------------------------------------------------- 读取与校验

def load():
    src = WORK / "data" / "episodes.json"
    if not src.exists():
        sys.exit(f"[ERR] 找不到 {src}")
    data = json.loads(src.read_text(encoding="utf-8"))
    eps = data.get("episodes", [])
    if not eps:
        sys.exit("[ERR] episodes 为空")

    # 只把「已抽取」的集交给看板：costume_id 全部为空的集说明还没做完造型判定，
    # 强行纳入只会产出满屏假变更。跳过它们，并如实反映 analyzed 数量。
    total = data.get("total_episodes") or len(eps)
    filled = [e for e in eps if any((c.get("costume_id") or "").strip() for c in e.get("characters", []))]
    skipped = len(eps) - len(filled)
    if skipped:
        print(f"[INFO] 跳过 {skipped} 集未抽取数据（costume_id 为空）")
    eps = filled
    if not eps:
        sys.exit("[ERR] 没有任何一集完成抽取，先补 costume_id 再构建")
    data["episodes"] = eps
    data["total_episodes"] = total
    data["analyzed_episodes"] = len(eps)
    # 按集号排序，容忍乱序录入
    eps.sort(key=lambda e: e["ep"])
    problems = []
    for e in eps:
        if not e.get("characters"):
            problems.append(f"第{e['ep']}集：没有角色数据")
        for c in e.get("characters", []):
            if not c.get("costume_id"):
                problems.append(f"第{e['ep']}集 {c.get('name')}：缺 costume_id（造型无法追溯）")
            if not c.get("skill"):
                problems.append(f"第{e['ep']}集 {c.get('name')}：缺 skill 字段")
    if problems:
        print("[WARN] 数据校验问题：")
        for p in problems:
            print("       -", p)
    return data


# ---------------------------------------------------------------- 差分引擎

def _props_set(c):
    return set(c.get("props") or [])



# 造型编号格式：`缩写-原体（常服描述）` 或 `缩写-变体（临时造型描述）`
TIER_RE = re.compile(r"^(?:[A-Za-z0-9]+-)?(原体|变体)[（(](.+?)[）)]\s*$")


def parse_tier(cid):
    """返回 (tier, 服装名)。不符合命名规范时 tier 置空，由校验环节报出来。"""
    m = TIER_RE.match(cid or "")
    if m:
        return m.group(1), m.group(2)
    return "", (cid or "")



def safe_stem(name, limit=40):
    """把剧名变成可安全用于文件名的字符串（跨 Windows / 微信 / 网盘）。"""
    t = re.sub(r'[\\/:*?"<>|\r\n\t]', "-", name or "未命名")
    t = t.replace("\uff1a", "-").replace("\uff0f", "-")
    t = re.sub(r"-{2,}", "-", t).strip("- .")
    return (t[:limit] or "未命名")


# 身体状态是自由文本，直接比字符串会让"健康"→"健康，额头渗汗"这种妆造细节
# 淹没真正要命的伤情变化。所以按语义关键词分级：实质伤情才算必看。
SEVERE_WORDS = ["受伤", "划伤", "旧伤", "伤", "出血", "积血", "渗血", "裂",
                "麻醉", "危重", "意识", "昏迷", "瘫痪", "断"]
MINOR_WORDS = ["汗", "湿", "疲", "累", "喘", "抖", "冷"]


def _kw(txt, words):
    t = txt or ""
    return {w for w in words if w in t}


def classify_condition(a, b):
    if (a or "") == (b or ""):
        return None
    if _kw(a, SEVERE_WORDS) != _kw(b, SEVERE_WORDS):
        return "high"
    if _kw(a, MINOR_WORDS) != _kw(b, MINOR_WORDS):
        return "info"
    return None


# 发型同理：只关心束发方式，"低马尾，散两缕"→"低马尾，被雨打湿"不算换发型。
HAIR_STYLES = ["低马尾", "高马尾", "双马尾", "马尾", "长发全散", "全散", "散发",
               "盘发", "丸子头", "短发", "齐肩", "束发", "披发"]


def hair_core(txt):
    t = txt or ""
    for w in HAIR_STYLES:
        if w in t:
            return w
    return t


# 道具只在"关键固定件丢失"时才升级为需处理项——剧本里新增道具多半只是本集用到，
# 只有消失才会造成前后穿帮（比如工牌第6集没了，后面就不能再出现）。
KEY_PROPS = ["工牌", "挂绳", "作战外套", "背包", "手术包", "止血带", "绷带", "对讲机"]

# 技能字段里出现这些词，说明是"能力形态"切换（变身、觉醒、解锁），才升级为必看。
SKILL_FORM_WORDS = ["形态", "觉醒", "升级", "解锁", "获得", "失去", "进化",
                    "融合", "变身", "一段", "二段", "三段", "暴走"]


def diff_all(eps):
    """相邻集比对。比较基准是「该角色上次出场」，不是「上一集」。

    长剧里配角经常断档几集再回归，如果只跟上一集比，只能报一句"登场"，
    拿不到"造型变了没有"——而这恰恰是交接时最要命的信息。
    """
    changes = []
    prev_map = None
    prev_scenes = {}
    last_seen = {}          # name -> (ep, character) 最后一次出场时的状态

    for e in eps:
        cur_map = {c["name"]: c for c in e["characters"]}
        cur_locs = {}
        for s in e.get("scenes", []):
            cur_locs.setdefault(s["location"], s)

        if prev_map is None:
            for name, c in cur_map.items():
                changes.append({
                    "ep": e["ep"], "kind": "登场", "target": name,
                    "frm": "—", "to": c["costume_id"],
                    "detail": f"首次出场，造型 {c['costume_id']}：{c['costume']}",
                    "severity": "info",
                })
                last_seen[name] = (e["ep"], c)
            prev_map, prev_scenes = cur_map, cur_locs
            continue

        # —— 首次登场 / 断档回归（造型没变时才单独报回归，换了装由下面的服装比对负责）
        for name, c in cur_map.items():
            if name not in last_seen:
                changes.append({
                    "ep": e["ep"], "kind": "登场", "target": name,
                    "frm": "—", "to": c["costume_id"],
                    "detail": f"首次出场，造型 {c['costume_id']}：{c['costume']}",
                    "severity": "info",
                })
            elif name not in prev_map:
                pep, p = last_seen[name]
                gap = e["ep"] - pep - 1
                if c["costume_id"] == p["costume_id"]:
                    changes.append({
                        "ep": e["ep"], "kind": "回归", "target": name,
                        "frm": f"缺席 {gap} 集", "to": c["costume_id"],
                        "detail": f"第{pep}集后缺席 {gap} 集回归，造型沿用 {c['costume_id']}",
                        "severity": "warn",
                    })

        # —— 退场（这个只能跟上一集比）
        for name in prev_map:
            if name not in cur_map:
                changes.append({
                    "ep": e["ep"], "kind": "退场", "target": name,
                    "frm": prev_map[name]["costume_id"], "to": "未出场",
                    "detail": "本集不在场，剪辑衔接时注意空间与时间逻辑",
                    "severity": "info",
                })

        # —— 逐字段比对
        for name, c in cur_map.items():
            if name not in last_seen:
                continue
            pep, p = last_seen[name]
            gap = e["ep"] - pep
            sfx = "" if gap == 1 else f"　（与上次出场 E{pep:02d} 相隔 {gap-1} 集）"

            voiceless = ((c.get("presence") or "画面") == "声音"
                         or (p.get("presence") or "画面") == "声音")

            if voiceless:
                pass
            elif c["costume_id"] != p["costume_id"]:
                changes.append({
                    "ep": e["ep"], "kind": "服装", "target": name,
                    "frm": f"{p['costume_id']}｜{p['costume']}",
                    "to": f"{c['costume_id']}｜{c['costume']}",
                    "detail": f"造型切换。{c.get('note','')}{sfx}",
                    "severity": "high",
                })
            elif c.get("costume") != p.get("costume"):
                changes.append({
                    "ep": e["ep"], "kind": "服装细节", "target": name,
                    "frm": p["costume"], "to": c["costume"],
                    "detail": f"造型 ID 未变但描写有差异，确认是否同一套{sfx}",
                    "severity": "warn",
                })

            if not voiceless and c.get("hair") and hair_core(c.get("hair")) != hair_core(p.get("hair")):
                changes.append({
                    "ep": e["ep"], "kind": "发型", "target": name,
                    "frm": p.get("hair", ""), "to": c["hair"],
                    "detail": f"束发方式改变，接续镜头必须保持一致{sfx}",
                    "severity": "warn",
                })

            if c.get("skill") != p.get("skill"):
                blob = (c.get("skill", "") or "") + (p.get("skill", "") or "")
                form_hit = any(w in blob for w in SKILL_FORM_WORDS)
                changes.append({
                    "ep": e["ep"], "kind": "技能", "target": name,
                    "frm": p.get("skill", ""), "to": c["skill"],
                    "detail": ("能力形态变化，特效、动作与绑定资源需按新形态执行" if form_hit
                               else "本集主要行动内容不同，角色能力本身未变") + sfx,
                    "severity": "high" if form_hit else "info",
                })

            sev = classify_condition(p.get("condition", ""), c.get("condition", ""))
            if sev:
                changes.append({
                    "ep": e["ep"], "kind": "状态", "target": name,
                    "frm": p.get("condition", ""), "to": c["condition"],
                    "detail": ("身体状态实质变化，影响表演、妆造与动作设计"
                               if sev == "high" else "仅妆造细节变化（出汗/湿身/疲惫）") + sfx,
                    "severity": sev,
                })

            if c.get("presence", "画面") != p.get("presence", "画面"):
                changes.append({
                    "ep": e["ep"], "kind": "出镜", "target": name,
                    "frm": p.get("presence", "画面"), "to": c.get("presence", "画面"),
                    "detail": (f"本集为「{c.get('presence','画面')}」出场。"
                               + ("仅需配音，不需要妆造与镜头。" if c.get("presence") == "声音"
                                  else "恢复实拍出镜，需按当前造型准备服化道。")) + sfx,
                    "severity": "high",
                })

            add_p = _props_set(c) - _props_set(p)
            drop_p = _props_set(p) - _props_set(c)
            if voiceless:
                add_p = drop_p = set()
            if add_p or drop_p:
                parts = []
                if add_p:
                    parts.append("新增 " + "、".join(sorted(add_p)))
                if drop_p:
                    parts.append("消失 " + "、".join(sorted(drop_p)))
                key_hit = any(k in pp for pp in drop_p for k in KEY_PROPS)
                changes.append({
                    "ep": e["ep"], "kind": "道具", "target": name,
                    "frm": "、".join(sorted(_props_set(p))) or "无",
                    "to": "、".join(sorted(_props_set(c))) or "无",
                    "detail": "；".join(parts) + ("" if key_hit else "（不影响连续性）") + sfx,
                    "severity": "warn" if key_hit else "info",
                })

        # —— 场景（只跟上一集比）
        for s in e.get("scenes", []):
            loc = s["location"]
            if loc in prev_scenes:
                sa, sb = prev_scenes[loc].get("state", ""), s.get("state", "")
                if sa != sb:
                    soft = bool(sa and sb and (sa in sb or sb in sa))
                    changes.append({
                        "ep": e["ep"], "kind": "场景状态", "target": loc,
                        "frm": sa, "to": sb,
                        "detail": ("场景描写细化，置景本身未变" if soft
                                   else "同一场景状态变化，置景/美术按新状态执行"),
                        "severity": "info" if soft else "high",
                    })
            else:
                changes.append({
                    "ep": e["ep"], "kind": "新场景", "target": loc,
                    "frm": "—", "to": s.get("state", "完好"),
                    "detail": f"首次进入该场景（{s.get('time','')} / {s.get('light','')}）",
                    "severity": "info",
                })
        for loc in prev_scenes:
            if loc not in cur_locs:
                changes.append({
                    "ep": e["ep"], "kind": "离开场景", "target": loc,
                    "frm": "在场", "to": "不在场",
                    "detail": "本集不再出现该场景",
                    "severity": "info",
                })

        for name, c in cur_map.items():
            last_seen[name] = (e["ep"], c)
        prev_map, prev_scenes = cur_map, cur_locs

    return changes


def build_assets(eps):
    """每个角色每个造型 ID 的出现区间；同时统计技能/状态的连续区间。"""
    assets = {}
    for e in eps:
        for c in e["characters"]:
            key = (c["name"], c["costume_id"])
            a = assets.setdefault(key, {
                "character": c["name"], "costume_id": c["costume_id"],
                "costume": c["costume"], "hair": c.get("hair", ""),
                "eps": [], "notes": [], "sound_eps": [],
            })
            if (c.get("presence") or "画面") == "声音":
                a["sound_eps"].append(e["ep"])
            else:
                a["eps"].append(e["ep"])
            if c.get("note") and c["note"] not in a["notes"]:
                a["notes"].append(c["note"])
    out = []
    for a in assets.values():
        eps_sorted = sorted(set(a["eps"])) or sorted(set(a["sound_eps"]))
        tier, cname = parse_tier(a["costume_id"])
        out.append({
            **a,
            "tier": tier, "cname": cname,
            "first_ep": eps_sorted[0],
            "last_ep": eps_sorted[-1],
            "ep_count": len(eps_sorted),
            "ep_list": eps_sorted,
            "sound_eps": sorted(set(a["sound_eps"])),
            "span": f"E{eps_sorted[0]:02d}–E{eps_sorted[-1]:02d}" if len(eps_sorted) > 1 else f"E{eps_sorted[0]:02d}",
            "note": " / ".join(a["notes"]),
        })
    out.sort(key=lambda x: (x["character"], 0 if x["tier"] == "原体" else 1, x["first_ep"]))
    return out



def build_roster(eps, assets, meta):
    """角色建档：首次正式出镜集、出场规模、造型套数、原体与变体清单。

    首次出镜只认「画面」出场——只出声的集不占演员档期，也不该拿去做身份名牌。
    """
    names = []
    for e in eps:
        for c in e["characters"]:
            if c["name"] not in names:
                names.append(c["name"])

    roster, bad = [], []
    for nm in names:
        appear, voice = [], []
        for e in eps:
            hit = [c for c in e["characters"] if c["name"] == nm]
            if not hit:
                continue
            if all((c.get("presence") or "画面") == "声音" for c in hit):
                voice.append(e["ep"])
            else:
                appear.append(e["ep"])

        mine = [a for a in assets if a["character"] == nm]
        prim = [a for a in mine if a["tier"] == "原体"]
        if len(prim) > 1:
            bad.append(f"{nm} 标了 {len(prim)} 个原体（{ '、'.join(x['costume_id'] for x in prim) }），应只有一个")
        nameless = [a["costume_id"] for a in mine if not a["tier"]]
        if nameless:
            bad.append(f"{nm} 的造型编号不符合「原体/变体（描述）」格式：{'、'.join(nameless)}")

        roster.append({
            "name": nm,
            "role": meta.get(nm, {}).get("role", ""),
            "desc": meta.get(nm, {}).get("desc", ""),
            "first_ep": min(appear) if appear else None,
            "first_label": f"E{min(appear):02d}" if appear else "—",
            "appear_count": len(appear),
            "voice_only": voice,
            "costume_count": len(mine),
            "primary": prim[0]["costume_id"] if prim else "",
            "costumes": [{
                "id": a["costume_id"], "tier": a["tier"], "cname": a["cname"],
                "span": a["span"], "ep_count": a["ep_count"],
            } for a in mine],
        })

    roster.sort(key=lambda r: (r["first_ep"] or 999, -r["appear_count"]))
    return roster, bad


# ---------------------------------------------------------------- Excel 导出

HEAD_FILL = PatternFill("solid", fgColor="1F3A5F")
HEAD_FONT = Font(color="FFFFFF", bold=True, size=10)
BASE_FONT = Font(size=10)
THIN = Side(style="thin", color="D6DCE4")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
HIGH_FILL = PatternFill("solid", fgColor="FDECEA")


def _sheet(wb, title, headers, widths):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for cell in ws[1]:
        cell.fill = HEAD_FILL
        cell.font = HEAD_FONT
        cell.alignment = Alignment(vertical="center", horizontal="center")
        cell.border = BORDER
    ws.row_dimensions[1].height = 26
    ws.freeze_panes = "A2"
    return ws


def export_xlsx(data, changes, assets, roster=None):
    wb = Workbook()
    wb.remove(wb.active)

    # Sheet0 角色建档（放第一页：打印出来就能拿去做身份名牌）
    if roster:
        ws0 = _sheet(wb, "角色建档",
                     ["角色", "定位", "首次正式出镜", "出场集数", "造型套数", "原体", "变体清单", "仅声音集"],
                     [10, 12, 14, 9, 9, 26, 50, 16])
        for r in roster:
            ws0.append([
                r["name"], r["role"], r["first_label"], r["appear_count"], r["costume_count"],
                r["primary"] or "（未设原体，全为变体）",
                "；".join(c["id"] for c in r["costumes"] if c["tier"] == "变体") or "—",
                "、".join(f"E{x:02d}" for x in r["voice_only"]) or "—",
            ])
        for row in ws0.iter_rows(min_row=2):
            for cell in row:
                cell.font = BASE_FONT
                cell.border = BORDER
                cell.alignment = Alignment(vertical="top", wrap_text=True)
            if row[2].value == "E01":
                for cell in row:
                    cell.fill = PatternFill("solid", fgColor="EAF3F6")
        ws0.auto_filter.ref = ws0.dimensions

    # Sheet1 分集明细
    ws = _sheet(wb, "分集明细",
                ["集", "标题", "时长(s)", "角色", "定位", "造型ID", "造型描述", "发型",
                 "技能", "身体状态", "道具", "本集备注", "本集场景"],
                [6, 14, 8, 9, 8, 10, 34, 16, 22, 24, 26, 40, 34])
    meta = data.get("characters_meta", {})
    for e in data["episodes"]:
        scene_txt = " / ".join(
            f"{s['location']}（{s.get('time','')}·{s.get('light','')}·{s.get('state','')}）"
            for s in e.get("scenes", []))
        for c in e["characters"]:
            ws.append([
                e["ep"], e["title"], e.get("duration_sec", ""),
                c["name"], meta.get(c["name"], {}).get("role", ""),
                c["costume_id"], c["costume"], c.get("hair", ""),
                c.get("skill", ""), c.get("condition", ""),
                "、".join(c.get("props") or []), c.get("note", ""), scene_txt,
            ])
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.font = BASE_FONT
            cell.border = BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    ws.auto_filter.ref = ws.dimensions

    # Sheet2 造型台账
    ws2 = _sheet(wb, "造型台账",
                 ["角色", "档位", "造型编号", "造型描述", "发型", "首现集", "末现集", "出现集数", "出现集列表", "备注"],
                 [10, 7, 26, 34, 18, 8, 8, 9, 20, 48])
    for a in assets:
        ws2.append([a["character"], a.get("tier", ""), a["costume_id"], a["costume"], a["hair"],
                    a["first_ep"], a["last_ep"], a["ep_count"],
                    ",".join(str(x) for x in a["ep_list"]), a["note"]])
    for row in ws2.iter_rows(min_row=2):
        for cell in row:
            cell.font = BASE_FONT
            cell.border = BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    ws2.auto_filter.ref = ws2.dimensions

    # Sheet3 变更点
    ws3 = _sheet(wb, "变更点",
                 ["集", "类型", "对象", "原状态", "新状态", "影响说明", "级别"],
                 [6, 10, 12, 34, 34, 44, 8])
    order = {"high": 0, "warn": 1, "info": 2}
    for ch in sorted(changes, key=lambda x: (x["ep"], order.get(x["severity"], 3))):
        ws3.append([ch["ep"], ch["kind"], ch["target"], ch["frm"], ch["to"],
                    ch["detail"], {"high": "必看", "warn": "注意", "info": "信息"}.get(ch["severity"], "")])
    for row in ws3.iter_rows(min_row=2):
        for cell in row:
            cell.font = BASE_FONT
            cell.border = BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        if row[6].value == "必看":
            for cell in row:
                cell.fill = HIGH_FILL
    ws3.auto_filter.ref = ws3.dimensions

    stem = safe_stem(data.get("drama", ""))
    out = WORK / "output" / f"{stem}_交接明细.xlsx"
    wb.save(out)
    return out


# ---------------------------------------------------------------- HTML 渲染

def render_html(data, changes, assets, roster=None):
    tpl_path = SKILL_DIR / "assets" / "dashboard.html"
    tpl = tpl_path.read_text(encoding="utf-8")
    payload = {
        "drama": data.get("drama", ""),
        "genre": data.get("genre", ""),
        "total_episodes": data.get("total_episodes", 0),
        "analyzed_episodes": data.get("analyzed_episodes", 0),
        "characters_meta": data.get("characters_meta", {}),
        "episodes": data["episodes"],
        "changes": changes,
        "assets": assets,
        "roster": roster or [],
    }
    blob = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    blob = blob.replace("</", "<\\/")
    html = tpl.replace("__PAYLOAD__", blob)
    stem = safe_stem(payload.get("drama", ""))
    out = WORK / "output" / f"{stem}_造型一致性看板.html"
    out.write_text(html, encoding="utf-8")
    # 预览用副本单独放 _preview，不混进交付目录——交付目录里只该有
    # 用户要发给别人的文件，多一个都会让人犹豫该传哪个。
    prev_dir = WORK / "_preview"
    prev_dir.mkdir(parents=True, exist_ok=True)
    (prev_dir / "dashboard.html").write_text(html, encoding="utf-8")

    # 双击入口：用通配符挑 output 里的 html，bat 内容保持全 ASCII，
    # 避免中文在 GBK 代码页下乱码。output 里只放一个 html，不会挑错。
    bat_body = ('@echo off\n'
                'cd /d "%~dp0"\n'
                'for %%f in (*.html) do (\n'
                '  start "" "%%f"\n'
                '  exit /b\n'
                ')\n')
    (out.parent / "双击打开看板.bat").write_text(bat_body, encoding="ascii")
    return out


# ---------------------------------------------------------------- 入口

def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", required=True, help="项目目录（含 data/episodes.json）")
    ap.add_argument("--title", default="", help="覆盖剧名")
    a = ap.parse_args()
    global WORK
    WORK = Path(a.workdir).resolve()
    (WORK / "output").mkdir(parents=True, exist_ok=True)
    data = load()
    if a.title:
        data["drama"] = a.title
    changes = diff_all(data["episodes"])
    assets = build_assets(data["episodes"])
    (WORK / "data" / "changes.json").write_text(
        json.dumps(changes, ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / "data" / "assets.json").write_text(
        json.dumps(assets, ensure_ascii=False, indent=2), encoding="utf-8")
    roster, bad = build_roster(data["episodes"], assets, data.get("characters_meta", {}))
    if bad:
        print("[WARN] 造型命名问题：")
        for b in bad:
            print("       -", b)
    xlsx = export_xlsx(data, changes, assets, roster)
    html = render_html(data, changes, assets, roster)

    high = sum(1 for c in changes if c["severity"] == "high")
    print(f"[OK] 已分析 {len(data['episodes'])} 集 / 共 {data.get('total_episodes','?')} 集")
    print(f"[OK] 变更点 {len(changes)} 条，其中必看 {high} 条")
    print(f"[OK] 造型资产 {len(assets)} 张")
    print(f"[OUT] {html}")
    print(f"[OUT] {xlsx}")
    print("[SEND] output/ 整个目录可直接打包发给他人：对方双击即开，无需联网、无需本机常开")


if __name__ == "__main__":
    main()
