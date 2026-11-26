# -*- coding: utf-8 -*-
"""规则注册表与报告对象。

规则编号、级别、处置方式以这里为唯一真源；`references/delivery-protocol.md`
那张表由 `scripts/gen_rule_index.py` 从这里单向导出。
"""
from collections import Counter
from dataclasses import dataclass

# 时间轴步长：本库要求 0.5 秒为步长
STEP = 0.5

# 待确认项超过这个数就聚类显示；≤ 该值保持逐条平铺（也与历史输出保持一致）
FLAT_THRESHOLD = 12
DEFAULT_TOP = 3


# ---------- 规则注册表 ----------
# level：阻断=影响退出码；建议/提示=只提示
# fix  ：模板=改一处模板句清零一片；批量=统一替换；人工=逐条判断
# agg  ：聚合粒度，sentence/word 表示该规则可给出「高频 TOP N」

@dataclass(frozen=True)
class Rule:
    code: str
    title: str
    level: str
    fix: str
    agg: str = "none"


RULES = {
    # ---- 必须改（阻断）----
    "P-01": Rule("P-01", "镜号连续且唯一", "阻断", "人工"),
    "P-02": Rule("P-02", "单元声明时长 = 时间轴实际", "阻断", "人工"),
    "P-03": Rule("P-03", "相邻镜头时间轴不断裂", "阻断", "人工"),
    "P-04": Rule("P-04", "单元时长在 4–15s 生成范围", "阻断", "人工"),
    "P-05": Rule("P-05", "单元引用图 ≤ 9 张", "阻断", "人工"),
    "P-06": Rule("P-06", "能解析到镜头", "阻断", "人工"),
    "P-07": Rule("P-07", "单元不跨场", "阻断", "人工"),
    "P-08": Rule("P-08", "单元机位密度 ≤12", "阻断", "人工"),
    "P-09": Rule("P-09", "台词说话人必须是本场角色", "阻断", "批量"),
    "P-10": Rule("P-10", "原文缺口清单与标注未对齐", "阻断", "批量"),
    "P-11": Rule("P-11", "声明定稿却留待补/缺三方校验", "阻断", "人工"),
    "P-12": Rule("P-12", "声明定稿却缺剧本原文块", "阻断", "人工"),
    "P-13": Rule("P-13", "声明定稿却原文台词未进声音层", "阻断", "人工"),
    # ---- 需确认 ----
    "W-01": Rule("W-01", "时长区间与累计不符", "提示", "人工"),
    "W-02": Rule("W-02", "时间轴不从 0 开始", "提示", "人工"),
    "W-03": Rule("W-03", "缺「全局约束」", "提示", "人工"),
    "W-04": Rule("W-04", "时代错位词", "提示", "人工"),
    "W-05": Rule("W-05", "画面描述外观重述", "建议", "模板"),
    "W-06": Rule("W-06", "绝对化表述", "提示", "人工"),
    "W-07": Rule("W-07", "群像人数不一致", "提示", "人工"),
    "W-08": Rule("W-08", "英文残留", "建议", "批量"),
    "W-09": Rule("W-09", "时间用分秒格式", "建议", "批量"),
    "W-10": Rule("W-10", "时长/边界不在 0.5s 步长", "建议", "批量"),
    "W-11": Rule("W-11", "参考与固定的 @图 完全相同", "建议", "模板"),
    "W-12": Rule("W-12", "运镜提示重复了景别", "建议", "模板"),
    "W-13": Rule("W-13", "情绪行冗余注解", "建议", "模板"),
    "W-14": Rule("W-14", "模板句原样重复（≥18字）", "建议", "模板", "sentence"),
    "W-15": Rule("W-15", "画面描述抽象词", "提示", "人工", "word"),
    "W-16": Rule("W-16", "画面描述画外因果", "提示", "人工", "word"),
    "W-17": Rule("W-17", "元数据/重复约束/解释性话术", "建议", "批量", "word"),
    "W-18": Rule("W-18", "机位 9–12 但均值 <1.2s/镜", "提示", "人工"),
    "W-19": Rule("W-19", "声明承载台词却缺完整台词", "提示", "人工"),
    "W-20": Rule("W-20", "画面描述里夹带台词", "提示", "人工"),
    "W-21": Rule("W-21", "原文缺口标注无对应清单项", "提示", "批量"),
    "W-22": Rule("W-22", "速度词与实际时长不符", "提示", "批量"),
    "W-23": Rule("W-23", "台词时长不足或超 5 秒未拆镜", "提示", "人工"),
    "W-24": Rule("W-24", "段落头留「待补」未补", "提示", "人工"),
    "W-25": Rule("W-25", "段落编号不连续", "提示", "人工"),
    "W-26": Rule("W-26", "v2 稿缺稿头版本/状态", "提示", "批量"),
    "W-27": Rule("W-27", "三方校验未指认具体镜", "提示", "人工"),
    "W-28": Rule("W-28", "段落缺剧本原文块", "提示", "人工"),
    "W-29": Rule("W-29", "原文台词未进声音层", "提示", "人工"),
    "W-30": Rule("W-30", "原文块镜号区间与段落覆盖不符", "提示", "人工"),
    "W-31": Rule("W-31", "画面内容超 120 字", "建议", "人工"),
    "W-32": Rule("W-32", "同景别连串超限（特写>2／其它>3）", "建议", "人工"),
    "W-33": Rule("W-33", "台词开口叫称谓", "提示", "批量"),
    "W-34": Rule("W-34", "段落名重复", "建议", "人工"),
    "W-35": Rule("W-35", "说话人粘表演词", "提示", "批量"),
    "W-36": Rule("W-36", "每集场数超 4", "建议", "人工"),
    "W-37": Rule("W-37", "焦点写成参数说明", "提示", "批量"),
    "W-38": Rule("W-38", "原文块台词与剧本原文不逐字一致", "提示", "人工"),
    "W-39": Rule("W-39", "眼部毒词（眼眶泛红/泪光闪烁…）", "提示", "人工", "word"),
    "W-40": Rule("W-40", "同 setup 连切（同一说话人＋同景别＋同运镜）", "提示", "人工"),
    "W-41": Rule("W-41", "落差节律（连续 3 镜无 ≥2 级景别落差）", "提示", "人工"),
    "W-42": Rule("W-42", "单镜台词超过 2 句", "提示", "人工"),
    "W-43": Rule("W-43", "固定镜头占比超过全片 30%", "建议", "人工"),
}


@dataclass
class Finding:
    """一条问题。key 用于聚合（句/词），hits 是该 key 的出现次数。"""
    code: str
    msg: str
    unit: int = 0
    shot: int = 0
    line: int = 0
    key: str = ""
    hits: int = 1

    @property
    def level(self):
        return RULES[self.code].level

    @property
    def fix(self):
        return RULES[self.code].fix


class LintReport:
    def __init__(self, path, allowed=None):
        self.path = path
        self.P = []
        self.W = []
        self.coverage = []      # 覆盖范围声明（不是问题）
        self.implicit = False
        self.units = []
        self.alln = []
        self.allrefs = set()
        self._allowed = allowed

    def _ok(self, code):
        return self._allowed is None or code in self._allowed

    def p(self, code, msg, **ctx):
        if self._ok(code):
            self.P.append(Finding(code, msg, **ctx))
        return self

    def w(self, code, msg, **ctx):
        if self._ok(code):
            self.W.append(Finding(code, msg, **ctx))
        return self

    def counts(self):
        c = Counter(f.code for f in self.W)
        return c

    def hits_of(self, code):
        return sum(f.hits for f in self.W if f.code == code)

    @property
    def decl_total(self):
        return round(sum(u["decl"] for u in self.units), 2)
