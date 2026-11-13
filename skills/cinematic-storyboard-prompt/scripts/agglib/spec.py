# -*- coding: utf-8 -*-
"""聚合规则常量与字段映射。

**改这里 = 改规则**，必须同步 `references/unit-aggregation.md`。
4–15s 硬边界与 12 机位上限的裁决依据见
`docs/adr/ADR-001-storyboard-rule-conflicts.md` 冲突 #1。
"""
import re

# ---- 规则常量（改这里 = 改规则，需同步 unit-aggregation.md）----
TARGET = 12.0    # 装箱上限：取用 12s → 下单 14–15s，仍在 15s 硬上限内
HARD = 15.0      # P-04 上限
FLOOR = 4.0      # P-04 下限
MAX_SHOT = 12    # P-08 机位上限
MIN_AVG = 1.2    # W-18：9–12 机位时的均值下限

# 资产库里有同名图、但语义上不是「某一个具体角色」的词。
# 画面描述里出现它们时不能挂参考图——「几名高手」「一场战斗」不是同一张脸。
# 单字名（王 / 义 / 浪）不在此表，它们在 build_ep_refmap 里靠 len>=2 排除
# （单字会匹配到「王爷」「裴义」「浪花」，误报率极高）。
CAST_STOPWORDS = {"战斗", "对手", "高手", "群杂", "混混们", "十八名高手",
                  "攻击", "人群", "角色", "主角", "灵魂体"}

SCENE_RE = re.compile(r"^(\d+)-(\d+)\s+(.+?)\s+(\S{1,6})\s*$")
SHOT_RE = re.compile(r"^镜头编号\s*(?:[（(][^）)]*[）)])?\s*[：:]\s*(?:Shot\s*)?(\d+)", re.I)
FIELD_RE = re.compile(r"^([^：:]{1,80}?)\s*(?:[（(][^）)]*[）)])?\s*[：:]\s*(.*)$")
DUR_RE = re.compile(r"([\d.]+)\s*秒")
EPISODE_RE = re.compile(r"第\s*(\d+)\s*集")

# 字段名归一化（去掉空格后比对）
FIELD_KEYS = {
    "镜头编号": "no",
    "关联剧本": "script",
    "景别/视角/构图": "size",
    "画面描述": "desc",
    "情绪&节奏": "emo",
    "声音设计": "sound",
    "音效": "sound",   # 别名：与 lintlib SOUND_RE 双认口径对齐（2026-11 第9集返修，见 unit-aggregation.md §八）
    "衔接逻辑": "link",
    "运镜提示": "mv",
}
