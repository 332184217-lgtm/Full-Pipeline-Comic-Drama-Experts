# -*- coding: utf-8 -*-
"""参考图映射：实体 → 集内 @图N。

三条铁律（ADR-002）：
  ① @图N 是**集内编号**，不是全局编号
  ② 参考图是**单元级**（只挂本单元画面里出现的角色），不是场级
  ③ 编号从「单元里真正用到的实体」算起，不是从场级 cast 算起
"""
import re
import sys
from pathlib import Path

from .spec import CAST_STOPWORDS

_VOICE_CACHE: set = set()


def load_refs(index_path: Path):
    """读资产索引，返回 (已定映射, 别名映射)。读不到就返回空——不阻断出稿。"""
    if not index_path or not index_path.is_file():
        return {}, {}
    try:
        from asset_index import parse_index
    except ImportError:
        sys.path.insert(0, str(Path(__file__).parent))
        from asset_index import parse_index
    _VOICE_CACHE.clear()
    _VOICE_CACHE.update(_voice_only_names(index_path))
    return parse_index(index_path)


def _resolve_alias(e: str, ep_no, alias: dict) -> str:
    """解析别名，**集级优先于全局**。

    同一个写法在不同集可能指不同的人：第05集的「少年」是「少年沈照」（童年闪回），
    第40集的「少年」是另一个独立角色。全局一张表表达不了，所以支持
    `第05集·少年 → 沈照幼年` 这种集级键。
    分隔符用间隔号 `·` 而不用竖线——竖线是 markdown 表格分隔符，会把别名表解析崩掉。
    """
    if ep_no is not None:
        for k in (f"第{ep_no}集·{e}", f"第{ep_no:02d}集·{e}"):
            if k in alias:
                return alias[k]
    return alias.get(e, e)


def build_ep_refmap(scenes, units, decided: dict, alias: dict, ep_no=None) -> dict:
    """把全集**实际用到**的实体编成集内 `@图N`。

    编号从「单元里真正用到的实体」算起，**不是从场级 cast 算起**。
    否则上传清单会列出全集的 cast——实测 21 集共 27 个号从没被任何参考行用到，
    因为原稿「出场人物」把 OS 说话者和只在台词里被提及的人都算进去了
    （第04集 4-1：沈青松是画外音、陆无名只在台词里被提到，两人都不在画面里）。

    **候选池 = 原稿 cast ∪ 资产索引里的角色名。** 只用 cast 会漏人：原稿 cast
    全剧只登记了 19 个角色，而实际在画面描述里出现的配角有 21 个（刀疤脸、伙计、
    黑衣人甲乙丙、太医…），这些人都拿不到参考图。实测 103 个镜头受影响。

    **编号是集内编号**（每集从 @图1 起），与人工基线一致。
    """
    chars = []
    for sc in scenes:
        for t in re.sub(r"[，,、/]+", " ", sc.get("cast") or "").split():
            if t and t not in chars:
                chars.append(t)
    for n, (kind, _f) in decided.items():
        if kind == "角色" and len(n) >= 2 and n not in CAST_STOPWORDS and n not in chars:
            chars.append(n)
    probe = {"chars": chars}
    # 「整场空镜」才允许退回场级 cast。判据用**同场是否还有其他单元识别到人**：
    # 能识别说明人名在画面描述里是可用的，本单元 0 命中就是真空镜。
    scene_has_hit: dict[str, bool] = {}
    for u in units:
        if unit_char_hits(u["scene"], u, chars):
            scene_has_hit[u["scene"]["id"]] = True
    per_unit = [unit_entities(u["scene"], u, probe,
                             allow_cast_fallback=not scene_has_hit.get(u["scene"]["id"], False))
                for u in units]
    order = []
    for ents in per_unit:
        for e in ents:
            if e not in order:
                order.append(e)
    # 编号时按**解析后的目标**去重：`闪回·听雪楼` 与 `街道` 都别名指向
    # `听雪楼_街道.jpg`，若各占一个号，同一单元会把同一张图挂两次、
    # 清单里也会出现两个编号指同一文件（实测第05集 7 处）。
    refmap, unresolved, files = {}, [], {}
    seen: dict[str, str] = {}      # 解析后名称 → @图N
    for e in order:
        key = _resolve_alias(e, ep_no, alias)
        if key not in decided:
            unresolved.append(e)
            continue
        if key in seen:
            tag = seen[key]
            refmap[e] = tag
            files[tag][2].append(e)          # 记下「同指」，清单里标出来
            continue
        tag = f"@图{len(seen) + 1}"
        seen[key] = tag
        refmap[e] = tag
        files[tag] = (e, decided[key][1], [])
    return {"map": refmap, "unresolved": unresolved, "order": order,
            "chars": chars, "files": files, "per_unit": per_unit}


def unit_char_hits(sc, u, chars) -> list[str]:
    """本单元画面里**真正出现**的角色。

    只扫 desc / mv / size——`script`（关联剧本）里被台词**提到**的人不算，
    「孤儿？沈青松的儿子」里的沈青松不在这一镜里。
    长名优先：命中「黑衣人甲」后不再算「黑衣人」，否则同一人挂两张图。
    **过滤完要恢复 chars 原顺序**，否则编号会被名字长度决定，每集跳来跳去没法核对。
    """
    text = " ".join((sh.get(k) or "") for sh in u["shots"]
                    for k in ("desc", "mv", "size"))
    hit = sorted((c for c in chars if c in text), key=len, reverse=True)
    kept: list[str] = []
    for c in hit:
        if not any(c != o and c in o for o in kept):
            kept.append(c)
    return [c for c in chars if c in kept]


def unit_entities(sc, u, refinfo, allow_cast_fallback: bool = True) -> list:
    """本单元真正用到的实体：画面里出现的角色 + 场景。

    用**单元级**而不是场级：一个场可能跨 6 个单元，把全场的角色都挂到每个单元上，
    模型会被用不到的参考图干扰。人工基线（`work/_ep8_v2.2.txt`）就是单元级的。

    `allow_cast_fallback`：一个角色都没扫到时是否退回场级 cast。
    只有**整场都没识别到人**才该退回（不认识人名，只能靠 cast 保底）；
    同场别的单元能识别人名，本单元 0 命中就是真的没人入画（空镜、道具特写），
    把全 cast 挂上去等于让用户多传废图。实测第38集镜头23–30 全是水珠与光纹，
    却挂了沈照/沈青松/裴敬/凝神玉 四张。
    """
    cast = [t for t in re.sub(r"[，,、/]+", " ", sc.get("cast") or "").split() if t]
    chars = refinfo.get("chars") or cast
    kept = unit_char_hits(sc, u, chars)
    ents = list(kept)
    if not kept and allow_cast_fallback:
        ents = list(cast)
    for part in re.sub(r"[，,、/]+", " ", sc.get("name") or "").split():
        if part and part not in ents:
            ents.append(part)
    return ents


# 只出声、不出画的角色：不进 @图N 编号，改写 @音色 标记。
# 判据是「这个角色在画面里画不出来/不该被画」——典型是寄居他人体内的灵魂：
# 沈青松第1集就死了，他的内心OS由沈照的声带发出，把他当参考图挂上去
# 等于请模型画一具遗体的定妆照。
# 名单从资产索引读（状态列写「仅音色」），不在这里硬编码：
# 写死一个人名，下一部戏换角色就得改代码。
def _voice_only_names(index_path) -> set:
    """资产索引里状态标了「仅音色」的实体。读不到就返回空集（不阻断出稿）。"""
    if not index_path or not Path(index_path).is_file():
        return set()
    try:
        text = Path(index_path).read_text(encoding="utf-8")
    except OSError:
        return set()
    out = set()
    for line in text.splitlines():
        if "仅音色" not in line or not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and 2 <= len(cells[0]) <= 10:
            out.add(cells[0])
    return out


def format_ref(ents, refinfo, voice_only=None) -> str:
    if not refinfo or not refinfo.get("map"):
        return f"参考：{' '.join(ents)}（@图 编号需与资产表核对）"
    voices_only = _VOICE_CACHE if voice_only is None else voice_only
    parts, seen, voices = [], set(), []
    for e in ents:
        if e in voices_only:
            voices.append(e)
            continue
        tag = refinfo["map"].get(e)
        if tag is None:
            parts.append(f"{e}[待确认]")
            continue
        if tag in seen:
            continue          # 两个写法指向同一张图，只写一次
        seen.add(tag)
        parts.append(f"{tag} = {e}")
    for e in voices:
        parts.append(f"@音色 {e}")
    return "参考：" + "｜".join(parts)
