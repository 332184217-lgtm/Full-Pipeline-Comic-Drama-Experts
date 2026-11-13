# -*- coding: utf-8 -*-
"""字段内容规范：字段名对了、位置对了，但**装进去的不是该装的东西**。

与 `format.py` 的分工：那一族管「文件级交接契约」（有没有稿头、编号连不连续、
三方校验落没落到镜号）；本族管「单个字段说的内容是不是这个字段该说的」。

第一条：`焦点`（W-37）。

`焦点` 的定义是**本镜视觉落点，一个名词短语**（`delivery-format-v2.md` 焦点行），
带一个明确的反例清单（「注意细节」「突出」）。实测 40 集里 82 镜写的是
「焦点锁死、不做情绪化处理」——这是**生成参数**，教模型「别让焦点飘」，
并不是「看哪里」。

为什么这条值得单独查，而不是当措辞问题放过：
- 生成侧：模型拿不到落点指令，「焦点」这一列等于空转，但报告里看不出来；
- 检查侧：`conditions.subjects()` 按焦点取主体，取到的是参数句 → 主体为空 →
  「同一主体」这层条件失效，W-32 的对切豁免随之失效。
**一个字段的误用会让一整层判据静默失效**，这是把它做成规则的理由。
"""
from ..parser import collect_names
from ..patterns import PARAM_FOCUS_WORDS

MAX_SHOW = 24


def check(lines, units, args, rep):
    names = collect_names(lines)
    for u in units:
        for sh in u["shots"]:
            foc = (sh.get("focus") or "").strip()
            if not foc:
                continue
            hit = next((w for w in PARAM_FOCUS_WORDS if w in foc), None)
            if not hit:
                continue
            # 有具体落点就不报：`焦点固定在沈照脸上` 里同时有主体名，
            # 参数只是附注，落点还在——这类是合法写法，报进去就是误伤。
            if any(n in foc for n in names):
                continue
            rep.w("W-37",
                  f"单元{u['no']:02d} 镜头{sh['n']}：焦点写成了「{foc[:MAX_SHOW]}」"
                  f"——这是生成参数，不是视觉落点。焦点只答一件事：这一镜观众该看什么"
                  f"（一个名词短语，如「沈照握刀的手」）；没有特定落点就写「—」。"
                  f"「{hit}」这类话要么删掉，要么挪到音效/运镜列",
                  unit=u["no"], shot=sh["n"], line=sh.get("line"), key="param-focus")
