#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""各脚本共用的常量与纯函数。

## 为什么要有这个文件

下面几组数据原本在每个脚本里各抄一份，注释里写着「改一处必须改两处」——
那句话本身就是缺陷的供词。同一份数据存在两处，早晚会漂：

- `SPEED_LIMITS`（`storyboard_lint.py`）/ `SPEED_SEC_RANGE`（`emotion_curve.py`）
- `CN_NUM` 与 `_num`（`audit_continuity.py` / `audit_source_logic.py`）
- `SPK_TAIL` 与说话人清洗（`storyboard_lint.py` / `audit_fidelity.py`）

两个脚本对同一份稿子给出相反结论时，写作的人无法判断谁对。所以抽到这里。

**这些脚本必须与 `_shared.py` 放在同一目录**（`scripts/`）——它们是按
`python scripts/xxx.py` 直接运行的，`sys.path[0]` 就是该目录，`import _shared` 可行。
"""
from __future__ import annotations

import html
import re
import sys
import zipfile
from pathlib import Path

# ---------------------------------------------------------------- 输出编码

def force_utf8_stdout() -> None:
    """把 stdout/stderr 钉成 UTF-8。**每个 CLI 入口的第一句都调它。**

    Windows 控制台默认 cp936（GBK），本工具链打的 `✅`/`⚠️`/`❌` 一个都编不出来，
    会在第一行状态输出处 `UnicodeEncodeError` 崩掉——**整条工具链默认不可用**，
    而且症状长得像「稿子有问题」（V1 曾一次挂 81 条，全是这个）。

    这不是判据问题、不是稿件问题，是平台默认编码问题，所以在入口统一兜住，
    不让每个脚本各写一份。

    不传 `errors=`：UTF-8 能编码任意字符，传 `replace` 只会掩盖真问题
    （反模式 #3：宽容解码把汉字静默丢掉）。流被替换成非 TextIOWrapper
    （测试替身、已关闭的管道）时没有 `reconfigure`，此时保持原样——
    兜底自己再抛一个异常就本末倒置了。
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, OSError, ValueError):
            pass


# ---------------------------------------------------------------- 读文件

# 按顺序试的编码。剧本来源杂：docx 抽出来是 UTF-8，手工另存的可能是 GBK，
# Excel 导出的可能带 BOM。**逐个严格解码**，全失败才报错。
_TEXT_ENCODINGS = ("utf-8-sig", "utf-8", "gbk", "gb18030")


def _docx_text(path: Path) -> str:
    """从 .docx 里抽段落文本（stdlib，不依赖 python-docx）。

    只取 `word/document.xml` 的 `<w:p>` 段落，每段拼 `<w:t>` 文本。
    表格内的文字也在 `<w:t>` 里，会一并取出；样式（Heading/Normal）丢失——
    下游靠「集号重复」「场头正则」定位，不依赖样式，所以够用。
    """
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    out = []
    for para in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        pieces = re.findall(r"<w:t[^>]*>(.*?)</w:t>", para, re.S)
        out.append(html.unescape("".join(pieces)))
    return "\n".join(out)


def read_text_any(path) -> str:
    """读文本文件；.docx 自动抽正文；编码逐级严格尝试。

    **为什么不用 `errors="ignore"`**：它会静默删字节。一份 GBK 剧本按 UTF-8 读时
    汉字全被丢掉，只剩 ASCII 残渣，下游解析出 0 场然后报「格式不符」——
    症状（格式错）和病因（编码错）对不上，要查很久。严格解码失败会直接说
    「这文件不是 UTF-8」，一次指对方向。

    **为什么 .docx 要真解**：曾有一段 `if suffix == ".docx": from extract_docx import dump`
    然后不调用、直接 `read_text()` 把 zip 当文本读的代码——结果是「剧本 0 场 /
    台词 0 条」却继续跑，报出 9 项「台词不存在」。**读失败必须当场失败**。
    """
    p = Path(path)
    if p.suffix.lower() == ".docx":
        return _docx_text(p)
    raw = p.read_bytes()
    for enc in _TEXT_ENCODINGS:
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    # 直接抛 UnicodeDecodeError 会打一整屏栈，调用方还得自己捕。
    # 这里本身就是 CLI 用的读取层：给一句人话 + 退出码 2，栈里没有有用信息。
    print(f"❌ {p.name} 既不是 UTF-8 也不是 GBK/GB18030——请确认编码，"
          f"不要靠容错硬读（首字节 {raw[:4]!r}）", file=sys.stderr)
    raise SystemExit(2)


# ---------------------------------------------------------------- 中文数字

CN_NUM = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
          "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}



def read_board_text(path) -> str:
    """读一份分镜稿的正文，**并统一成九字段形态**。

    为什么不是各脚本自己认三种格式：v2 的解析只有一条权威路径
    （`lintlib.parser` + `emit_feed.render`）。在这里再写一套表格解析，
    等于多一个会漂的真源——而"同一事实两处写法"正是本库最容易出问题的地方。

    v2 交付稿 → 派生成九字段文本；八字段/九字段 → 原样返回。
    """
    text = read_text_any(path)
    from lintlib.patterns import TABLE_HEAD_RE
    if not any(TABLE_HEAD_RE.match(l.strip()) for l in text.split("\n")):
        return text
    import emit_feed
    return emit_feed.derive_text(path)

def cn_num(s: str):
    """「三」→3、「12」→12、认不出→None。"""
    if not s:
        return None
    return CN_NUM.get(s, int(s) if s.isdigit() else None)


# ---------------------------------------------------------------- 速度与时长

# 速度词 → 合理时长区间（秒）。**这是一张物理表，不是口味表**：
# 短于 0.5s 人眼来不及辨认内容，只剩闪烁；长于 1.5s 的「极快」观众感知不到快。
# 表中只有标准四档；「极快」「快」「慢」这类简称先经 speed_key() 归一。
SPEED_LIMITS = {
    "极快节奏": (0.5, 1.5),
    "快节奏": (0.8, 2.2),
    "中速推进": (1.5, 3.5),
    "沉缓": (2.5, 8.0),
}

# 简称/变体 → 标准档。顺序有意义：先长后短，避免「极快节奏」被「快」先吃掉。
_SPEED_ALIAS = [
    ("极快节奏", "极快节奏"), ("快节奏", "快节奏"), ("中速推进", "中速推进"),
    ("极快", "极快节奏"), ("中速", "中速推进"),
    ("沉缓", "沉缓"), ("缓慢", "沉缓"), ("极缓", "沉缓"), ("快", "快节奏"), ("慢", "沉缓"),
]


def speed_key(word: str) -> str:
    """速度词归一到标准四档；归不了返回原词（调用方按「未收录」处理）。"""
    w = (word or "").strip()
    if not w:
        return ""
    for k, v in _SPEED_ALIAS:
        if w.startswith(k):
            return v
    return w


def speed_limit(word: str):
    """取该速度词的合法时长区间；未收录返回 None。

    注意「极快节奏（含停顿）」这类带注记的写法要能命中——先切括号再归一。
    """
    w = re.split(r"[（(]", (word or "").strip())[0]
    return SPEED_LIMITS.get(speed_key(w))


# ---------------------------------------------------------------- 说话人

# 分镜写说话人常带动作尾缀：「沈照道（直述）」＝沈照说。比对人名要剥掉。
# 「笑道/惊道/沉声道」这类必须排在单字「道」前面，否则只剥掉一个字。
SPK_TAIL = re.compile(
    r"(笑道|惊道|喝道|吼道|沉声道|低声道|冷冷道|继续道|继续|道|说|问|答)$")


def clean_speaker(s: str) -> str:
    """把「赵横道」剥成「赵横」；剥完不足两字就返回原样（可能是单名或提示词）。"""
    s = (s or "").strip()
    s2 = SPK_TAIL.sub("", s)
    return s2 if len(s2) >= 2 else s
