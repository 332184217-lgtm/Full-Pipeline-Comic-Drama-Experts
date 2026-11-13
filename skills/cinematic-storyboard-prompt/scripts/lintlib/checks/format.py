# -*- coding: utf-8 -*-
"""v2 交付稿的格式契约：稿头元信息、段落编号、待补、三方校验。

为什么单独一族：前面八族查的都是**内容**（画得出来吗、时长对不对、谁在说话），
这一族查的是**这份文件能不能被交接**。团队九个角色靠文件名+版本号+状态交接
（HANDOFF 禁止事项第 6 条），而"状态"决定下游敢不敢用——一篇自称定稿却留着
「待补」的稿子，比一篇老实标着「迁移稿」的稿子危险得多。

**只对 v2 段落表格稿生效**：九字段/八字段没有段落头与稿头，规则在这里必然误报，
而 golden 样本正是九字段——一旦无条件生效，校验器自己的回归就红了。
"""
import re
from collections import Counter

from .. import source_block as SB
from ..parser import collect_names
from ..patterns import TABLE_HEAD_RE, UNIT_RE

STATUS_RE = re.compile(r"状态\**\s*[:：]\s*([^\n｜|]*)")
FINAL_WORDS = ("定稿", "交付", "final")
DONE = "定稿"
# 段落头的「覆盖 镜头 a–b」与原文块标签的「镜 a–b」必须指同一段戏。
# 拆段/并段后忘了同步原文块，是这类格式最容易犯的错：表格改了、引文没改，
# 于是「依据」和「结果」对不上，而两边都看着像对的。
COVER_RE = re.compile(r"覆盖\s*镜头?\s*(\d+)\s*[–—\-~至]\s*(\d+)")


def _finalized(head: str) -> bool:
    m = STATUS_RE.search(head)
    if not m:
        return False
    # 「未定稿」「非定稿」「待定稿」都含「定稿」两个字——不先剔掉就会把
    # 一份老实标注"内容未定稿"的迁移稿判成假定稿，然后连报 11 条 P-11。
    val = re.sub(r"未定稿|非定稿|待定稿|不定稿|不是定稿", "", m.group(1))
    return any(w in val for w in FINAL_WORDS)


def _pname(tail):
    """段落头的尾巴 → 段落名。`破庙对峙 ｜ 覆盖 镜头 27–31` → `破庙对峙`。

    九字段的「生成单元 01 ｜ 12.0 秒 ｜ 覆盖 镜头 1-8 ｜ 场 1-1 …」没有段落名，
    第一项就是「覆盖…」，这时返回空串——空名不参与同名统计（不能因为都没名字就报同名）。
    """
    for part in re.split(r"[｜|]", tail or ""):
        p = part.strip()
        if p and "覆盖" not in p and not re.match(r"^场\s*\d", p):
            return p
    return ""


def check(lines, units, args, rep):
    if not any(TABLE_HEAD_RE.match(l.strip()) for l in lines):
        # 不是 v2 稿，本族不适用。但**传了 --source 却什么都没核**是真降级：
        # 不标 must 露头，用户会以为逐字核对跑过了，而它一秒都没跑（假绿）。
        if getattr(args, "source_text", None):
            rep.coverage.append(
                ("W-38", "本稿不是 v2 段落表格稿、没有原文块，台词逐字核对无对象", True))
        return                                   # 不是 v2 稿，本族不适用
    head = "\n".join(lines[:40])
    final = _finalized(head)

    # W-26 稿头元信息：交接靠它（"凭我发你了"不算交接）
    has_ver = re.search(r"版本\**\s*[:：]", head) is not None
    has_status = STATUS_RE.search(head) is not None
    if not (has_ver and has_status):
        miss = [n for n, ok in (("版本", has_ver), ("状态", has_status)) if not ok]
        rep.w("W-26",
              f"v2 交付稿缺稿头「{'／'.join(miss)}」——交接要凭版本号与状态，"
              f"缺了就分不清这稿是迁移半成品还是定稿；在文件开头加一行 "
              f"`> 版本：v2.1 ｜ 状态：迁移稿/定稿`",
              key="head")

    # 段落编号连续（投喂按段落顺序切批次，缺号会让下游以为漏传）
    # 只查相邻差为 1，**不要求从 1 开始**：单段节选（只贴第 7 段给人看）是正常用法，
    # 强制从 1 起会把节选稿判成错，进而逼人把节选改成整集——那才是真的坏规矩。
    heads = [(int(m.group(1)), _pname(m.group(3))) for l in lines
             for m in [UNIT_RE.match(l.strip())] if m and "段落" in l]
    nums = [n for n, _ in heads]
    if len(nums) >= 2:
        gaps = [(a, b) for a, b in zip(nums, nums[1:]) if b != a + 1]
        if gaps:
            rep.w("W-25",
                  f"段落编号不连续：{nums[0]}→{nums[-1]} 之间跳号（"
                  + "、".join(f"{a}→{b}" for a, b in gaps[:3]) + "）"
                  f"——投喂按段落顺序切批次，缺号会被当成漏传",
                  key="seq")

    # 段落同名（W-34）：一段 40 秒拆成 4 个段落，段落名就是这 4 段的分工说明
    # （起手／试探／翻脸／收）。4 段同名等于没分工——读稿人不知道每段该演什么，
    # 生成时也失去「这一段只做一件事」的约束。只查单集内，跨集同名不管。
    names = [n for _, n in heads if n]
    if len(names) >= 2:
        dup = [(nm, c) for nm, c in Counter(names).items() if c > 1]
        for nm, c in dup:
            rep.w("W-34",
                  f"段落名「{nm}」在本集出现 {c} 次——段落名要写明这一段只做的那件事"
                  f"（起手／试探／翻脸／收），同名等于没分工",
                  key=f"pname:{nm}")

    # 待补 / 三方校验：按稿头状态分级
    todo_units = []
    for u in units:
        blob = "\n".join(u["text"])
        if "待补" in blob:
            todo_units.append(u["no"])
            if final:
                rep.p("P-11",
                      f"段落{u['no']:02d}：稿头声明「{DONE}」，正文却有「待补」"
                      f"——假定稿会被下游当已定稿用；要么补完，要么把状态改回「迁移稿」",
                      unit=u["no"], key="todo")
            else:
                rep.w("W-24",
                      f"段落{u['no']:02d}：留「待补」（稿头状态非定稿，允许存在但不可放行）"
                      f"——清完这一项才能改状态为「{DONE}」",
                      unit=u["no"], key="todo")

    # 三方校验：写了就必须指认到镜（"本段无风险"这种一句顶三行的话不许出现）
    tri = [l.strip() for l in lines
           if re.match(r"^(沙恩·布莱克|摄影指导|剪辑师|美术指导|声音设计)视角[：:]", l.strip())]
    if tri:
        for t in tri:
            # 认这几种：`镜 3`／`镜头3`／`第 3 镜`／`27→28`／`镜 27-31`。
            # 「1→2」这种区间是最常见的写法，漏掉它会把合规稿判成意见稿。
            if not re.search(r"镜头?\s*\d+|第\s*\d+\s*镜|\d+\s*[→\-–~]\s*\d+", t):
                rep.w("W-27", f"三方校验未指认具体镜：「{t[:40]}…」"
                              f"——不落到镜号的风险提示，审稿人没法执行",
                      key="tri:" + t[:12])
    elif final:
        rep.p("P-11",
              f"稿头声明「{DONE}」，却没有任何三方视角校验——"
              f"这三行是审稿人最先看的，缺了等于把风险留给下游",
              key="tri-missing")

    _check_source_block(lines, units, final, rep, args)


def _cover_of(u):
    """段落覆盖的镜号区间：优先读段落头的「覆盖 镜头 a–b」，没有就取段内首末镜。"""
    m = COVER_RE.search(u.get("scene") or "")
    if m:
        return int(m.group(1)), int(m.group(2))
    shots = u.get("shots") or []
    return (shots[0]["n"], shots[-1]["n"]) if shots else None


def _check_source_block(lines, units, final, rep, args):
    """剧本原文块（v2.2）：缺块、区间不符、原文台词没进声音层、台词与剧本原文不逐字一致。

    **台词对拍是这一族存在的主要理由。** v2 表格没有「关联剧本」列，一句台词
    只要没进「音效·台词」，迁移后就完全不可见——画面只会写「以口型承载这句台词」，
    而 W-19 只抓得到画面明写的那几镜（第 10 集 12 镜漏词，W-19 只报得出 2 镜）。
    原文块一贴，漏一句就报一句，不用等配音阶段才发现。

    **`W-38` 补的是这条链上最后一环**：`P-13`/`W-29` 只回答「这句台词进声音层了吗」，
    它拿原文块当依据——**依据本身错不错，此前没人查**。原文块是按镜取原稿
    「关联剧本」切片拼出来的（`source_block.merge_fragments`），切片被改写、漏字、
    或拼接时串了行，`P-13`/`W-29` 一句都查不出：声音层忠实抄了那句被改过的话。
    传 `--source` 后逐句拿散文剧本原文核对，才把「依据可靠」这件事也变成机械判据。
    粒度取**台词行**不取整句：原文块是把各镜切片缝起来的，整句跨 Script 行拼接
    本就不连续（实测 ep10 整句级 71/85＝83.5%，14 条假阳全是拼接造成的），
    而台词行是自洽的短句（实测 13/13＝100%，零假阳）。

    定稿态（`P-12`/`P-13`）阻断、迁移态（`W-28`/`W-29`/`W-38`）只提示——口径与 `P-11`/`W-24`
    一致：留缺口却自称定稿，比老实标着迁移稿危险得多。

    `--source` 没传时只声明「没做这项核对」；传了但本稿不是 v2 稿时由 `check()`
    标 `must` 披露——两种「没查」都要看得见。
    """
    src_norm = getattr(args, "source_text", None)
    if src_norm is None:
        rep.coverage.append(("W-38", "未传 --source，未做原文块台词的逐字核对"))
    names = collect_names(lines)
    for u in units:
        shots = u.get("shots") or []
        if not shots:
            continue
        src = u.get("source")
        if not src or not src["text"].strip():
            (rep.p if final else rep.w)(
                "P-12" if final else "W-28",
                f"段落{u['no']:02d}：没有「剧本原文块」——v2 表格没有「关联剧本」列，"
                f"原文不贴在正文前，这一段的依据就只剩画面描述：漏词、改写、多拆都没有对照物",
                unit=u["no"], key="src-missing")
            continue

        cov = _cover_of(u)
        if cov and (src["n0"], src["n1"]) != cov:
            rep.w("W-30",
                  f"段落{u['no']:02d}：原文块标「镜 {src['n0']}–{src['n1']}」，"
                  f"段落覆盖「镜 {cov[0]}–{cov[1]}」——拆段/并段后忘了同步原文块，"
                  f"依据与结果对不上，两边各自看都像对的",
                  unit=u["no"], key="src-range")
        if src.get("dup"):
            rep.w("W-30",
                  f"段落{u['no']:02d}：本段有 2 个原文块（后一个覆盖前一个）"
                  f"——一段一引，多余的删掉",
                  unit=u["no"], key="src-dup")

        got = [m.group(1) for sh in shots
               for m in SB.SOUND_LINE_RE.finditer(sh.get("sound") or "")]
        seen = set()
        for pos, _pre, dlg in SB.speech_hits(src["text"]):
            k = SB.norm_line(dlg)
            if not k or k in seen:
                continue
            seen.add(k)
            who = SB.speaker_of(src["text"], pos, names) or "未署名"
            # W-38：依据本身可不可靠。与「有没有进声音层」正交，所以放在分支之前——
            # 一句台词完全可能既进了声音层、又被改过字，那才是最难发现的一种。
            if src_norm is not None and k not in src_norm:
                rep.w("W-38",
                      f"段落{u['no']:02d}：原文块的台词「{dlg}」（{who}）在 --source "
                      f"剧本原文里找不到逐字对应——原文块是按镜取原稿「关联剧本」拼出来的，"
                      f"一旦被改写或漏字，声音层就照抄那句改过的话，而 P-13/W-29 只比对"
                      f"声音层、查不出这层偏差（要么改回原文，要么确认原文块该更新）",
                      unit=u["no"], key="src-verbatim:" + k[:12])
            if any(SB.same_line(dlg, g) for g in got):
                continue
            (rep.p if final else rep.w)(
                "P-13" if final else "W-29",
                f"段落{u['no']:02d}：原文有台词「{dlg}」（{who}），"
                f"但本段声音层（已收 {len(got)} 句）里没有这一句"
                f"——不补进「音效·台词」列，这句会在成片时静默消失；"
                f"补进后还要按台词重排时长（W-23 会报）",
                unit=u["no"], key="src-dlg:" + k[:12])
