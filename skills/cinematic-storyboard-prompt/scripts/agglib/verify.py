# -*- coding: utf-8 -*-
"""出稿前的结构自检：时长区间、机位上限、镜号完整性、--scenes 生成。

`--scenes` 必须由工具生成，不许手填——手填必有漏，漏了 P-07 就空转。
"""
from pathlib import Path

from .packer import build_units
from .parser import parse_episode
from .spec import FLOOR, HARD, MAX_SHOT, MIN_AVG

# ---------------------------------------------------------------- 检查

def check_file(path: Path) -> dict:
    ep_no, scenes = parse_episode(path)
    units, notes = build_units(scenes)
    bad: list[str] = []      # 阻断：影响退出码
    warn: list[str] = []     # 提示：不影响退出码，需人工判断
    # 0 场 / 0 镜必须算阻断。否则一份解析失败的稿子贡献 0 单元 0 镜，
    # 汇总照样印「阻断 0 项」并退出 0——它什么都没查，却和「查过且合格」长得一样。
    if not scenes:
        bad.append("解析出 0 场（文件为空、格式不符或集号缺失）——本集未被检查")
    elif not any(s["shots"] for s in scenes):
        bad.append("解析出 0 镜——本集未被检查")
    seen: list[int] = []
    for s in scenes:
        for sh in s["shots"]:
            if not sh.get("dur"):
                bad.append(f"镜头{sh['no']}（L{sh['line']}）没有时长——无法聚合")
            else:
                seen.append(sh["no"])
    for u in units:
        n = len(u["shots"])
        tag = f"单元({u['scene']['id']} 镜头{u['shots'][0]['no']}-{u['shots'][-1]['no']})"
        if u["dur"] > HARD + 1e-6:
            bad.append(f"{tag} 时长 {u['dur']:g}s > {HARD:g}s")
        if u["dur"] < FLOOR - 1e-6:
            bad.append(f"{tag} 时长 {u['dur']:g}s < {FLOOR:g}s")
        if n > MAX_SHOT:
            bad.append(f"{tag} {n} 个机位 > {MAX_SHOT}")
        elif n >= 9 and u["dur"] / n < MIN_AVG:
            warn.append(f"{tag} {n} 机位均值 {u['dur'] / n:.2f}s < {MIN_AVG:g}s")
    # 覆盖完整性：镜头号不应有缺漏/重复
    if seen and seen != list(range(min(seen), max(seen) + 1)):
        bad.append("镜头号不连续或有重复")
    return {"path": path, "ep": ep_no, "scenes": len(scenes), "units": len(units),
            "shots": len(seen), "dur": round(sum(u["dur"] for u in units), 1),
            "bad": bad, "warn": warn, "notes": notes}


def scenes_arg(scenes: list[dict]) -> str:
    """生成 lint 的 --scenes 参数（场号:镜头范围）。

    规则见 unit-aggregation.md 第十节第二条：--scenes 由工具生成，不许手填。
    手填必有漏，漏了 P-07 就空转。
    """
    parts = []
    for sc in scenes:
        shots = [s for s in sc["shots"] if s.get("dur")]
        if not shots:
            continue
        parts.append(f"{sc['id']}:{shots[0]['no']}-{shots[-1]['no']}")
    return ",".join(parts)


def iter_files(target: Path) -> list[Path]:
    if target.is_file():
        return [target]
    files = [p for p in sorted(target.glob("第*集_分镜.txt"))]
    return files
