# -*- coding: utf-8 -*-
"""运镜层：固定镜头占比（W-43 / shot-grammar.md §十二 基础运镜下限）。

判据原文（§十二）：
    基础运镜也有下限：固定镜头全片 ≤30%；禁连续 3 个固定、禁连续 3 个平视。

## 为什么只装「占比」，不装「连排」

「禁连续 3 个固定」的处置条件写在 §十四.4 条件表（串内承载台词、主体在换 → 允许连固定；
无台词、主体变了还不动 → 报），要判它得先定「串」的口径。文档 §十四.5 记的实测是
「连续 ≥3 固定 70 串 → 加条件后 6 串」，而用本库现成检测器按单元内连续计只有 2 串——
两套口径对不上，**先不装**（台账 §3.1 已记，等口径统一）。

## 判法

「固定」= `运镜` 字段写了固定语义（固定/静止/不动/稳定机位/锁定机位），
且**没有**运镜动词（推拉摇移跟升降环绕甩变焦手持）——
「固定机位，轻微手持呼吸」是有运动的，不算固定。
分母是全稿镜头数（不是有台词的镜头数，也不是有运镜描述的镜头数）。

## 边界

- 小样本分母粗：21 镜时一个点 = 4.8 个百分点，6 固定 = 28.6% 贴线。
  所以镜头数 <40 时另发一条覆盖声明，别把「差一镜」读成趋势。
- 不判「固定有没有写理由」（§十二 SHT-04 要求固定必须写理由）：理由在不在运镜文本里
  没法与「固定机位，理由：…」之外的写法可靠区分，属人工。
- 不判「禁连续 3 个平视」：平视存在 `运镜` 与视角声明两处，口径未统一。
"""
from ..patterns import MOTION_RE, STILL_RE

LIMIT = 0.30          # §十二：固定镜头全片 ≤30%
SMALL_SAMPLE = 40     # 低于此镜数，占比分辨率不足 2.5 个百分点，只提示不判趋势


def is_still(mv):
    """运镜字段是不是「真的不动」：有固定语义且不带运镜动词。"""
    mv = mv or ""
    return bool(STILL_RE.search(mv)) and not MOTION_RE.search(mv)


def check(lines, units, args, rep):
    shots = [(u, sh) for u in units for sh in u["shots"]]
    total = len(shots)
    if not total:
        return
    still = [(u, sh) for u, sh in shots if is_still(sh.get("mv"))]
    rep.coverage.append(("W-43", "只判全片占比，不判「禁连续 3 个固定」与「禁连续 3 个平视」（口径未统一，见台账 §3.1）"))
    if total < SMALL_SAMPLE:
        rep.coverage.append(("W-43", f"全稿仅 {total} 镜，占比分辨率约 {100.0 / total:.1f} 个百分点，贴线不读趋势"))
    if len(still) <= total * LIMIT:
        return
    max_ok = int(total * LIMIT)
    sample = "、".join(f"镜头{sh['n']}（L{sh['line']}）" for _u, sh in still[:3])
    rep.w("W-43",
          f"固定镜头 {len(still)}/{total} = {len(still) * 100.0 / total:.0f}%，超过全片 ≤30%（上限 {max_ok} 镜，多 {len(still) - max_ok} 镜）；先看这几镜是否非锁不可：{sample}",
          unit=0, shot=0, line=still[0][1]["line"] if still else 0)

