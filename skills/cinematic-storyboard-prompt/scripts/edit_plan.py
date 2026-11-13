#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""剪辑节奏曲线 + BGM 推荐，输出成一份 Word。

## 为什么这两件事放同一份文档

因为它们是**同一个决定的两面**：切点密度决定 BPM，BPM 又反过来约束每一段能切多快。
分开写就会出现「节奏表说这段要快，BGM 却是 70BPM 的慢板」这种自相矛盾。

## BPM 不是拍脑袋给的

切点密度（镜/秒）是物理量。若想让**每 k 拍落一个切点**，则

    均镜长 = k × 60 / BPM   →   BPM = 60k / 均镜长

k 取使 BPM 落在 72–144（短剧实用区间）且最接近 120 的整数。
这样选出来的 BPM，剪辑师按拍子切就能对齐，不需要边剪边数。

用法：
    python edit_plan.py <分镜稿> [-o 输出.docx] [--title 标题]
    python edit_plan.py <目录> --ep 8 -o 第8集_剪辑与BGM.docx
"""
from __future__ import annotations

import argparse
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _shared import force_utf8_stdout  # noqa: E402
import emotion_curve as EC  # noqa: E402

# ---------------------------------------------------------------- 曲风库

# 情绪 → (音色, 调式, 动态, 参考风格)。参考风格写的是**做法**不是曲名，
# 直接点名商业曲目会有版权与「找得到找不到」两个问题。
STYLE = {
    "肃杀": ("低音弦乐长音 + 大鼓单点 + 箫/尺八气声", "羽调式（小调）", "克制、留白多",
             "武侠片追杀段：鼓点稀疏，弦乐只在转场处进"),
    "肃杀残酷": ("低频嗡鸣 + 金属摩擦采样 + 不谐和二度", "半音下行", "压抑、几乎无旋律",
                 "暗黑武侠：以噪音质感代替旋律"),
    "紧绷": ("拨弦（琵琶/筝）细碎轮指 + 心跳低频", "羽调式", "推进感，节奏先行",
             "悬疑对峙：一个音型反复，逐渐加层"),
    "紧迫": ("十六分音符弦乐断奏 + 梆子/板鼓", "徵调式转羽", "快、密、不留缝",
             "追逐段：节奏型固定，靠配器加厚提速"),
    "惊惶": ("高频颤音弦乐 + 不规则打击", "无调性片段", "失序、突然静默",
             "惊变瞬间：先抽掉低频，再一次性砸下"),
    "悲怆": ("大提琴独奏 + 二胡", "商调式", "抒情、长气息",
             "诀别/悼亡：单声部为主，不叠和声"),
    "暴怒": ("全编制 + 大鼓连击 + 铜管", "羽调式强奏", "满、炸、短",
             "爆发段：以强拍砸点，不留尾音"),
    "决绝": ("弦乐齐奏上行 + 单面大鼓", "羽调式→宫调式", "渐强到断",
             "赴死/立誓：旋律只走一次，不反复"),
    "温情": ("钢琴单音 + 箫 + 轻弦乐", "宫调式", "轻、留白、慢起",
             "回忆/相守：旋律简单到能哼"),
    "苍凉余韵": ("箫独奏 + 极轻的环境声", "羽调式", "几乎无伴奏",
                 "收尾：只留一个长音和一个气声"),
    "冷峻沉静": ("低音提琴拨弦 + 极轻的电子底噪", "羽调式", "静态、少变化",
                 "冷开场：一个持续音撑满一段"),
    "惊疑": ("单音钢琴 + 高频泛音", "游移无主音", "悬着、不解决",
             "试探段：和声一直不给落点"),
}
DEFAULT_STYLE = ("弦乐 pad + 轻打击", "羽调式", "中动态", "通用叙事底：不抢画面")

# 段落功能决定**配器密度**，情绪只决定**音色**。两者混在一起会自相矛盾：
# 「建置」段该只铺底，却按情绪给出「十六分音符断奏」——和处理栏「不起节奏」直接打架。
SPARSE = ("建置", "低位铺垫", "回落", "收束")
SPARSE_STYLE = {
    "默认": ("单声部弦乐长音 / 箫独奏 + 环境声", "不铺节奏层，只给持续音"),
    "收束": ("原旋律拆成单声部，撤掉打击", "只走一次，收在长音上"),
}

# 段落功能：由该段在曲线上的位置与斜率推断
def seg_function(pos: float, slope: float, tension: float) -> str:
    if pos < 0.15:
        return "建置" if slope <= 0 else "冷开场"
    if pos > 0.85:
        return "收束"
    if slope > 0.6:
        return "上升"
    if slope < -0.6:
        return "回落"
    return "高位维持" if tension >= 7 else "低位铺垫"


def bpm_for(avg_sec: float) -> tuple[int, int]:
    """返回 (BPM, 每几拍一个切点)。"""
    # 初值必须是 None。写成 (120,1) 会出人命：k=1 算出来 30BPM（不在区间），
    # 而「比 120 更接近 120」永远不成立，于是 best 一直是那个假的 120/1，
    # 输出「每 1 拍一切」——比真实值密 4 倍，剪辑师照做会切碎。
    best = None
    for k in (1, 2, 3, 4, 6, 8):
        bpm = 60 * k / max(avg_sec, 0.1)
        if not (72 <= bpm <= 144):
            continue
        if best is None or abs(bpm - 120) < abs(best[0] - 120):
            best = (int(round(bpm)), k)
    if best is None:                       # 极端镜长：退到 2 拍切
        best = (max(72, min(144, int(round(60 / max(avg_sec, 0.1))))), 1)
    return best


# ---------------------------------------------------------------- 分段

def segments(doc: dict, per: int = 8) -> list[dict]:
    """按场景切段；场景过长再按每 per 镜切一小段。

    为什么按场景而不是固定时长：音乐段落要跟叙事单元对齐，
    场景切换点天然是音乐换气的地方。
    """
    shots = doc["shots"]
    by_scene: dict[str, list[dict]] = {}
    order: list[str] = []
    for sh in shots:
        k = sh["scene"] or "?"
        if k not in by_scene:
            by_scene[k] = []
            order.append(k)
        by_scene[k].append(sh)
    out = []
    for k in order:
        grp = by_scene[k]
        chunks = [grp[i:i + per] for i in range(0, len(grp), per)] if len(grp) > per * 1.4 else [grp]
        for c in chunks:
            out.append({"scene": k, "shots": c})
    total = len(shots)
    acc = 0
    for i, sg in enumerate(out):
        n = len(sg["shots"])
        secs = sum(x["secs"] for x in sg["shots"])
        t = [x["tension"] for x in sg["shots"]]
        v = [x["spd"] for x in sg["shots"]]
        sg.update({
            "no": i + 1, "n": n, "secs": round(secs, 1),
            "from": acc + 1, "to": acc + n,
            "tension": round(statistics.mean(t), 1),
            "speed": round(statistics.mean(v), 1),
            "avg": round(secs / n, 2) if n else 0,
            "pos": round((acc + n / 2) / total, 2) if total else 0,
            "dom_emo": Counter(x["emo"] for x in sg["shots"]).most_common(1)[0][0],
        })
        acc += n
    for i, sg in enumerate(out):
        nxt = out[i + 1]["tension"] if i + 1 < len(out) else sg["tension"]
        sg["slope"] = round(nxt - sg["tension"], 2)
        sg["func"] = seg_function(sg["pos"], sg["slope"], sg["tension"])
    return out


# ---------------------------------------------------------------- 绘图

def draw_curve(doc: dict, cv: dict, segs: list[dict], out_png: Path) -> bool:
    """曲线图。**分层顺序很重要**：填充 → 网格 → 线，反了网格会被填充盖住。"""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False
    W, H = 1600, 820
    L, R, T, B = 120, 70, 96, 132
    img = Image.new("RGB", (W, H), "#FFFFFF")
    d = ImageDraw.Draw(img)

    def font(size, bold=False):
        for p in ("C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc",
                  "C:/Windows/Fonts/simhei.ttf",
                  "/System/Library/Fonts/PingFang.ttc",
                  "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"):
            try:
                return ImageFont.truetype(p, size)
            except Exception:  # noqa: BLE001
                continue
        return ImageFont.load_default()

    f_title, f_lbl, f_small = font(34, True), font(21), font(18)
    n = cv["n"]
    pw, ph = W - L - R, H - T - B

    def X(i):
        return L + (i - 1) / max(n - 1, 1) * pw

    def Y(v):
        return T + (10 - v) / 10 * ph

    ts, vs = cv["series_tension"], cv["series_speed"]

    # 1) 张力面积（先铺底）
    pts = [(X(i + 1), Y(v)) for i, v in enumerate(ts)]
    d.polygon(pts + [(X(n), Y(0)), (X(1), Y(0))], fill="#FCEFEB")

    # 2) 网格与轴
    for v in range(0, 11, 2):
        y = Y(v)
        d.line([(L, y), (W - R, y)], fill="#E6E6EA", width=1)
        d.text((L - 18, y - 11), str(v), font=f_lbl, fill="#8A8A92", anchor="ra")
    d.line([(L, T), (L, Y(0))], fill="#C8C8D0", width=2)
    d.line([(L, Y(0)), (W - R, Y(0))], fill="#C8C8D0", width=2)

    # 3) 场景分界：线在区内，标签挂在图底外侧，不压任何文字
    seen = set()
    for sg in segs:
        if sg["scene"] in seen:
            continue
        seen.add(sg["scene"])
        x = X(sg["from"])
        if sg["from"] > 1:
            d.line([(x, T), (x, Y(0))], fill="#CFCFD6", width=1)
        d.text((x + 8, Y(0) - 26), f"场 {sg['scene']}", font=f_small, fill="#8A8A92")

    # 4) 曲线
    d.line(pts, fill="#C8402F", width=4, joint="curve")
    d.line([(X(i + 1), Y(v)) for i, v in enumerate(vs)], fill="#3A6B8F", width=3, joint="curve")

    # 5) 峰值
    pi = cv["peak_at"]
    d.ellipse([X(pi) - 9, Y(cv["tension_max"]) - 9, X(pi) + 9, Y(cv["tension_max"]) + 9],
              fill="#C8402F", outline="#FFFFFF", width=2)
    d.text((X(pi) + 16, Y(cv["tension_max"]) - 32),
           f"峰 {cv['tension_max']} @镜{pi}", font=f_small, fill="#C8402F")

    # 6) 标题与图例
    d.text((L, 34), f"第{doc['ep']}集 · 情绪张力与剪辑速度曲线", font=f_title, fill="#20202A")
    lx, ly = W - R - 340, 42
    d.line([(lx, ly + 12), (lx + 46, ly + 12)], fill="#C8402F", width=4)
    d.text((lx + 56, ly), "张力（情绪强度）", font=f_small, fill="#4A4A54")
    d.line([(lx + 208, ly + 12), (lx + 254, ly + 12)], fill="#3A6B8F", width=3)
    d.text((lx + 264, ly), "速度（节奏）", font=f_small, fill="#4A4A54")

    # 7) 图下三行，行距 30px，互不重叠
    lo, hi = cv["tension_min"], cv["tension_max"]
    gap = hi - lo
    y1 = Y(0) + 44
    d.text((L, y1), f"张力实际只占 {lo}–{hi}，纵向只用了 {gap / 10 * 100:.0f}% 的空间"
           + ("　← 曲线过平，情绪没有拉开" if gap < 2 else ""),
           font=f_small, fill="#B04A3A" if gap < 2 else "#6A6A74")
    d.text((L, y1 + 32),
           f"{n} 镜　｜　{cv['dur']}s　｜　均 {cv['avg_sec']}s/镜　｜　"
           f"切点密度 {cv['cut_rate']}/秒　｜　整集建议每 {bpm_for(cv['avg_sec'])[1]} 拍一个切点"
           f"（{bpm_for(cv['avg_sec'])[0]} BPM）",
           font=f_small, fill="#6A6A74")
    img.save(out_png)
    return True


# ---------------------------------------------------------------- 结论

def peak_segment(cv: dict, shots: list[dict], segs: list[dict]):
    """全局峰值镜所在的段。

    **不能取「段平均张力最高的段」**——平均值和峰值是两件事。
    第 8 集机械稿的峰在第 72 镜（70% 处），但段平均最高的是开头那段，
    用平均值定位会把它报成「峰值在段 01」，结论整个反过来。
    """
    if not segs or not shots:
        return None
    idx = max(0, min(cv["peak_at"] - 1, len(shots) - 1))
    no = shots[idx]["no"]
    return next((x for x in segs if x["from"] <= no <= x["to"]), None)


def verdict_of(cv: dict, seg: dict | None) -> str:
    """一句话结论：峰位在前段/中段/后段，各给各的修法。

    判前中后一律用**全局峰位** `peak_ratio`，不用段的中心位置——
    机械稿峰在 70%，所在段覆盖 65–72、中心 68%，用段位置会被误判成「中段」。
    """
    if seg is None:
        return "没有可定位的分段，先按场次切段。"
    pos = cv["peak_ratio"]
    head = f"峰值在段 {seg['no']:02d}（第 {cv['peak_at']} 镜，{pos:.0%} 处）"
    if pos < 0.3:
        return (f"{head}——开局就顶满，后面 {(1 - pos) * 100:.0f}% 的篇幅没有更高点。"
                f"音乐不要跟着一起顶，把最强那一下留到集末。")
    if pos >= 0.65:
        return (f"{head}——符合短剧「集末给钩子」的节奏。"
                f"主题句放这一段的开头两镜，别等到最后。")
    return (f"{head}——高潮演在中段，之后 {(1 - pos) * 100:.0f}% 靠余波走完。"
            f"把集末前 20% 那一镜提为最高点，中段这个峰降半档。")


# ---------------------------------------------------------------- Word

def _cn(run, name="微软雅黑"):
    from docx.oxml.ns import qn
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)


def build_docx(doc: dict, cv: dict, segs: list[dict], problems: list[dict],
               out: Path, png: Path | None) -> None:
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt, RGBColor

    D = Document()
    st = D.styles["Normal"]
    st.font.name = "微软雅黑"
    st.font.size = Pt(10)
    st.element.rPr.rFonts.set(__import__("docx").oxml.ns.qn("w:eastAsia"), "微软雅黑")

    def h(text, size=16, color="20202A", space=10):
        p = D.add_paragraph()
        p.paragraph_format.space_before = Pt(space)
        p.paragraph_format.space_after = Pt(4)
        r = p.add_run(text)
        r.bold = True
        r.font.size = Pt(size)
        r.font.color.rgb = RGBColor.from_string(color)
        _cn(r)
        return p

    def para(text, size=10, color="33333C", italic=False):
        p = D.add_paragraph()
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(text)
        r.font.size = Pt(size)
        r.font.color.rgb = RGBColor.from_string(color)
        r.italic = italic
        _cn(r)
        return p

    def table(headers, rows, widths=None):
        t = D.add_table(rows=1, cols=len(headers))
        t.style = "Light Grid Accent 1"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, hh in enumerate(headers):
            c = t.rows[0].cells[i]
            c.text = ""
            r = c.paragraphs[0].add_run(hh)
            r.bold = True
            r.font.size = Pt(9)
            _cn(r)
        for row in rows:
            cells = t.add_row().cells
            for i, v in enumerate(row):
                cells[i].text = ""
                r = cells[i].paragraphs[0].add_run(str(v))
                r.font.size = Pt(9)
                _cn(r)
        if widths:
            for row in t.rows:
                for i, w in enumerate(widths):
                    row.cells[i].width = Cm(w)
        return t

    # ── 标题
    p = D.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"第{doc['ep']}集　剪辑节奏与配乐方案")
    r.bold = True
    r.font.size = Pt(20)
    _cn(r)

    bpm, k = bpm_for(cv["avg_sec"])
    para(f"{cv['n']} 个镜头　{cv['dur']} 秒　均镜长 {cv['avg_sec']}s　"
         f"切点密度 {cv['cut_rate']}/秒　建议主 BPM {bpm}（每 {k} 拍一个切点）",
         size=10, color="6A6A74")

    # ── 一、曲线
    h("一、情绪与节奏曲线")
    para("红线是张力（观众被拽紧的程度，1–10），蓝线是速度（节奏快慢，1–10）。"
         "两条线应该同向——紧张的地方既要张力高，也要切得快。"
         "如果红线起了蓝线没起，说明情绪是靠台词撑的，画面没跟上。", size=9, color="55555F")
    if png and png.exists():
        D.add_picture(str(png), width=Cm(16.4))
        D.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    else:
        para("（绘图库不可用，曲线图已跳过）", size=9, color="B04A3A")

    # ── 二、诊断
    h("二、曲线诊断")
    if problems:
        table(["规则", "问题", "说明"],
              [[x["rule"], x["name"], x["detail"]] for x in problems],
              widths=[1.6, 3.2, 12.0])
        fixes = [x for x in problems if x.get("fix")]
        if fixes:
            para("")
            for x in fixes:
                para(f"· {x['name']} → {x['fix']}", size=9, color="3A5A7A")
    else:
        para("曲线与节奏未发现问题。", size=9, color="3A7A4A")

    # ── 三、分段节奏
    h("三、分段剪辑节奏")
    para("每段给出该段的实际均镜长与对应 BPM。节奏曲线不是一条平滑线，"
         "而是分段台阶——剪辑师按段落换挡，比按整集一个速度更接近成片。", size=9, color="55555F")
    rows = []
    for sg in segs:
        b, kk = bpm_for(sg["avg"])
        rows.append([f"{sg['no']:02d}", f"{sg['scene']}", f"{sg['from']}–{sg['to']}",
                     sg["n"], f"{sg['secs']}s", f"{sg['avg']}s",
                     f"{sg['tension']}", f"{sg['speed']}", b, f"每 {kk} 拍一切", sg["func"]])
    table(["段", "场", "镜头", "镜数", "时长", "均长", "张力", "速度", "BPM", "切点对齐", "功能"],
          rows, widths=[0.9, 1.9, 2.0, 1.2, 1.5, 1.4, 1.2, 1.2, 1.2, 2.4, 2.2])

    # ── 四、BGM
    h("四、推荐 BGM")
    dom = Counter(x["emo"] for x in doc["shots"]).most_common(3)
    base = STYLE.get(dom[0][0], DEFAULT_STYLE)
    para(f"主导情绪：{'、'.join(f'{k}（{v} 镜）' for k, v in dom)}", size=10)
    para(f"音色骨架：{base[0]}", size=10)
    para(f"调式：{base[1]}　｜　动态：{base[2]}", size=10)
    para(f"参考做法：{base[3]}", size=10, italic=True, color="6A6A74")

    para("")
    para("配乐结构（跟着曲线走，不跟时长走）：", size=10, color="20202A").runs[0].bold = True
    mrows = []
    for sg in segs:
        b, _k = bpm_for(sg["avg"])
        full = STYLE.get(sg["dom_emo"], DEFAULT_STYLE)
        # 功能决定用不用满编制：建置/铺垫/回落/收束 只铺底，不铺节奏层。
        inst = SPARSE_STYLE.get(sg["func"], SPARSE_STYLE["默认"])[0] \
            if sg["func"] in SPARSE else full[0]
        note = {
            "冷开场": "先出声场，音乐在 3–5 秒后进，只给一个持续低音",
            "建置": "铺 pad，不起节奏；让观众先适应空间",
            "上升": "加层：先加打击，再加弦乐，旋律留到最后",
            "高位维持": "节奏型固定不换，靠配器加厚维持压强",
            "回落": "撤掉打击，只留弦乐长音，给下一段留空间",
            "低位铺垫": "只留环境声 + 单音，允许完全静默 1–2 秒",
            "收束": "旋律只走一次，收在长音上，不反复",
        }.get(sg["func"], "维持当前配器")
        mrows.append([f"{sg['no']:02d}", f"{sg['from']}–{sg['to']}", f"{sg['func']}",
                      f"{sg['dom_emo']}", inst, f"{b}", note])
    table(["段", "镜头", "功能", "主导情绪", "配器", "BPM", "处理"],
          mrows, widths=[0.9, 2.0, 2.0, 1.8, 5.2, 1.2, 5.0])
    para("功能决定配器密度：建置／铺垫／回落／收束只铺底，不铺节奏层；"
         "上升／高位维持才上完整编制。情绪只决定音色（用什么乐器），不决定多厚。",
         size=9, color="55555F")

    para("")
    para("选曲三条硬规则：", size=10).runs[0].bold = True
    for t in [
        "1. BPM 允许 ±8% 浮动，超出就换曲——不要为了迁就曲子去改剪辑点，改完节奏就散了。",
        "2. 强拍要落在段落分界（场景切换、反转镜）上，不是落在每句话上。",
        "3. 副歌/主题句只出现一次，放在峰值那一段；重复两次以上会抢戏。",
    ]:
        para(t, size=9, color="3A5A7A")

    # ── 五、一句话
    h("五、本集一句话")
    para(verdict_of(cv, peak_segment(cv, doc["shots"], segs)), size=10)

    out.parent.mkdir(parents=True, exist_ok=True)
    D.save(str(out))


# ---------------------------------------------------------------- 主流程

def plan_one(path: Path, out: Path, title: str | None = None) -> dict:
    doc = EC.parse_doc(path)
    if not doc["shots"]:
        raise SystemExit(f"❌ {path} 解析出 0 镜")
    cv = EC.curve(doc)
    probs = EC.diagnose(doc, cv)
    segs = segments(doc)
    png = out.with_suffix(".png")
    ok = draw_curve(doc, cv, segs, png)
    build_docx(doc, cv, segs, probs, out, png if ok else None)
    return {"ep": doc["ep"], "n": cv["n"], "dur": cv["dur"], "segs": len(segs),
            "problems": len(probs), "out": str(out), "bpm": bpm_for(cv["avg_sec"])}


def main(argv=None) -> int:
    force_utf8_stdout()
    ap = argparse.ArgumentParser(description="剪辑节奏曲线 + BGM 推荐（输出 Word）")
    ap.add_argument("target", help="分镜稿（.md/.txt）或目录")
    ap.add_argument("-o", "--out", help="输出 docx 路径")
    ap.add_argument("--ep", type=int, help="目录模式下指定集号")
    ap.add_argument("--title", help="标题前缀（默认「第N集」）")
    a = ap.parse_args(argv)

    p = Path(a.target)
    if not p.exists():
        print(f"❌ 找不到：{p}", file=sys.stderr)
        return 2

    if p.is_dir():
        if a.ep:
            cand = [f for f in p.iterdir()
                    if f.suffix in (".md", ".txt") and f"第{a.ep:02d}集" in f.name]
            if not cand:
                print(f"❌ 目录里没有第 {a.ep} 集的稿子", file=sys.stderr)
                return 2
            src = cand[0]
        else:
            print("❌ 目录模式请用 --ep 指定集号", file=sys.stderr)
            return 2
    else:
        src = p

    out = Path(a.out) if a.out else src.with_name(f"{src.stem}_剪辑与BGM.docx")
    r = plan_one(src, out)
    print(f"✅ 第{r['ep']}集｜{r['n']} 镜｜{r['dur']}s｜{r['segs']} 段｜"
          f"问题 {r['problems']} 项｜主 BPM {r['bpm'][0]}（每 {r['bpm'][1]} 拍一切）")
    print(f"   → {r['out']}")
    png = Path(r["out"]).with_suffix(".png")
    if png.exists():
        print(f"   → {png}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
