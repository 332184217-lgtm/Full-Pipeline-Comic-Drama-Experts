# -*- coding: utf-8 -*-
"""出稿后的两道审计：结构完整性，和**漏挂 / 多挂**。

结构审计（编号连续、文件存在、无闲置、无重复映射）全绿**不代表能投喂**：
实测漏挂 21 个配角 / 103 个镜头时，结构审计是绿的（ADR-002 §8.2）。
所以第二道必须对着原稿画面描述再扫一遍。
"""
import re
from pathlib import Path

from .parser import parse_episode
from .refs import _resolve_alias
from .spec import CAST_STOPWORDS
from .verify import iter_files

def audit_emitted(dir_path: Path, asset_root: Path | None = None):
    """审计已出稿的结构完整性。返回 (问题清单, 统计)。

    工具跑通不等于能投喂。这五项是实测踩出来的（详见 ADR-002 §八）：

    1. 清单里的文件**真实存在**（给了 --assets 才查，逐项验证磁盘）
    2. 编号 **1..N 连续无重复**
    3. 参考行用到的编号**都在清单里**
    4. 清单里**没有闲置编号**（列了却没有任何单元用到——会让用户多传图）
    5. **同单元没有两个号指向同一文件**（别名合并后容易漏）

    查不出的：漏挂（画面里有角色却没参考图）。那要对比原稿与资产库，见 ADR-002 §8.2。
    """
    files = sorted(dir_path.glob("第*集_单元稿.md"))
    problems: list[str] = []
    stat = {"集": len(files), "清单项": 0, "参考行": 0}
    for f in files:
        text = f.read_text(encoding="utf-8")
        m = re.search(r"## 本集参考图.*?\n\n(.*?)\n\n", text, re.S)
        listed: dict[str, tuple[str, str]] = {}
        if m:
            for ln in m.group(1).splitlines():
                mm = re.match(r"\|\s*(@图\d+)\s*\|\s*([^|]+?)\s*\|\s*`([^`]+)`\s*\|", ln)
                if mm:
                    listed[mm.group(1)] = (mm.group(2).strip(), mm.group(3).strip())
        stat["清单项"] += len(listed)

        if asset_root:
            for tag, (e, rel) in listed.items():
                if not (asset_root / rel).is_file():
                    problems.append(f"{f.name} {tag}（{e}）文件不存在：{rel}")
        rels = [v[1] for v in listed.values()]
        if len(rels) != len(set(rels)):
            problems.append(f"{f.name} 清单里有多个编号指向同一文件")
        if listed:
            nums = sorted(int(t.replace("@图", "")) for t in listed)
            if nums != list(range(1, len(nums) + 1)):
                problems.append(f"{f.name} 编号不连续或有重复：{nums[:10]}")

        used: set[str] = set()
        cur = "?"
        for line in text.splitlines():
            if line.startswith("### 生成单元"):
                cur = line[3:].strip()[:28]
            if not line.startswith("参考："):
                continue
            stat["参考行"] += 1
            tags = re.findall(r"@图\d+", line)
            if len(tags) != len(set(tags)):
                problems.append(f"{f.name} {cur} 参考行内编号重复")
            for t in tags:
                if t not in listed:
                    problems.append(f"{f.name} {cur} 用了 {t} 但清单里没有")
            used.update(tags)
            fs = [listed[t][1] for t in tags if t in listed]
            if len(fs) != len(set(fs)):
                problems.append(f"{f.name} {cur} 同单元两个号指向同一文件")

        idle = set(listed) - used
        if idle:
            problems.append(f"{f.name} 闲置编号 {sorted(idle)}（列了但没有任何单元用到）")
        if "[待确认]" in text:
            problems.append(f"{f.name} 仍有 [待确认] 实体，投喂前必须清零")
    return problems, stat


# ------------------------------------------------- 覆盖审计（漏挂 / 多挂）

COVER_RE = re.compile(r"覆盖\s*镜头\s*(\d+)\s*[-–—~]\s*(\d+)")
REF_ENT_RE = re.compile(r"@图\d+\s*=\s*([^｜|]+)")


def char_pool(decided: dict) -> list[str]:
    """资产库里可挂图的**角色**名，按长度降序（长名优先匹配）。

    场景不入选：场景是场级挂的，一段画面描述里不必出现「雨巷」二字。
    """
    return sorted((n for n, (k, _f) in decided.items()
                   if k == "角色" and len(n) >= 2 and n not in CAST_STOPWORDS),
                  key=len, reverse=True)


def name_hits(text: str, pool: list[str]) -> list[str]:
    """文本里命中的角色名。长名在前，剔掉被更长命中名包含的短名。

    「黑衣人甲」命中后不再算「黑衣人」，否则同一个人挂两张图。
    """
    kept: list[str] = []
    for n in pool:                       # pool 已按长度降序
        if n in text and not any(n != o and n in o for o in kept):
            kept.append(n)
    return kept


def audit_coverage(src_dir: Path, out_dir: Path, decided: dict, alias: dict):
    """对照**原稿画面描述**与**已出稿的参考行**，查双向错配。

    这是 `audit_emitted` 五项结构检查查不出的那一类（ADR-002 §8.2）：
    编号连续、文件存在、无闲置、无重复映射——但配角根本没拿到参考图。
    实测漏挂 21 个配角 / 103 个镜头，结构审计全绿。

    两个方向都查：
      • 漏挂（阻断）：画面描述出现某角色，该单元参考行没有他 → 模型看不见这张脸
      • 多挂（提示）：参考行挂了某角色，本单元画面里没有他 → 多传图、干扰注意力

    查不出的：**挂错了人**。「画面停在少年身上」里的少年在资产库有图、
    参考行也挂了，只是原文写的是「有人惊道」——语义错，结构上完全合法。
    这一类只能人读原文，工具给不了保证。
    """
    pool = char_pool(decided)
    problems: list[str] = []
    notes: list[str] = []
    stat = {"集": 0, "单元": 0, "漏挂": 0, "多挂": 0, "跳过": 0}

    for src in iter_files(src_dir):
        ep_no, scenes = parse_episode(src)
        if ep_no is None:
            m = re.match(r"第(\d+)集", src.name)
            ep_no = int(m.group(1)) if m else None
        if ep_no is None:
            continue
        out = out_dir / f"第{ep_no:02d}集_单元稿.md"
        if not out.is_file():
            problems.append(f"第{ep_no:02d}集 缺单元稿 {out.name}")
            continue
        stat["集"] += 1

        by_no = {}
        for sc in scenes:
            for sh in sc["shots"]:
                by_no[sh["no"]] = (sc, sh)

        for blk in out.read_text(encoding="utf-8").split("### 生成单元")[1:]:
            cu = COVER_RE.search(blk)
            if not cu:
                continue
            a, b = int(cu.group(1)), int(cu.group(2))
            ref = ""
            for ln in blk.splitlines():
                if ln.startswith("参考："):
                    ref = ln[3:]
                    break
            ents = [e.strip() for e in REF_ENT_RE.findall(ref)]
            if not ents:                 # 参考行还是占位符（没给 --refs 出的稿）
                stat["跳过"] += 1
                continue
            targets = {_resolve_alias(e, ep_no, alias) for e in ents}
            # 只扫**画面里真正能看见的东西**：desc / mv / size。
            # 不能扫 `script`（关联剧本）——「孤儿？沈青松的儿子，也配叫孤儿？」
            # 是被台词**提到**的人，不在画面里，扫了会造 142 处假漏挂。
            text = " ".join(
                (sh.get(k) or "")
                for no in range(a, b + 1)
                for sh in [by_no.get(no, (None, {}))[1]]
                for k in ("desc", "mv", "size"))
            hit = name_hits(text, pool)
            hit_t = {_resolve_alias(h, ep_no, alias) for h in hit}
            for h in hit:
                tgt = _resolve_alias(h, ep_no, alias)
                if tgt not in targets and decided.get(tgt, ("", ""))[0] == "角色":
                    problems.append(f"第{ep_no:02d}集 单元{a}-{b} 漏挂「{h}」"
                                    f"（画面描述出现，参考行没有）")
                    stat["漏挂"] += 1
            for tgt in sorted(targets):
                if decided.get(tgt, ("", ""))[0] != "角色" or tgt in hit_t:
                    continue
                notes.append(f"第{ep_no:02d}集 单元{a}-{b} 多挂「{tgt}」"
                             f"（参考行挂了，画面里没提到；若是代词指代可忽略）")
                stat["多挂"] += 1
            stat["单元"] += 1
    return problems, notes, stat
