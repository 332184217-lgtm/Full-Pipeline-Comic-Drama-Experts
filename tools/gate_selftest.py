#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""十闸负样本统一跑法（GATE-BROKEN 守卫）。

规则真源：skills/self-iteration/references/vetting-protocol.md
「闸门自身的守线：负样本必红」（r74 立规，r76 落实现）。

每个闸配一条已知缺陷：把仓库的判据/表/语料/专家包复制到临时目录，
在副本里注入缺陷，跑**副本里的闸**（脚本 ROOT 由 __file__ 推出，指向副本），
要求退出码 rc==1（查出缺陷）：
    rc==0  → 闸没抓到      → GATE-BROKEN
    rc==2  → 闸没查成      → GATE-BROKEN（负样本验的是判定力，不是报错能力）
注入前先跑一次干净基线；基线不为 0 说明副本或闸本身有问题 → FIXTURE-STALE。

判退出码，不判日志文字（日志文案会改，退出码是契约）。

退出码：0 全部抓到 / 1 有闸漏抓 / 2 环境没搭起来
用法：
    python tools/gate_selftest.py                # 跑全部
    python tools/gate_selftest.py --only G6,G8   # 只跑指定闸
    python tools/gate_selftest.py --keep         # 保留临时目录便于排查
    python tools/gate_selftest.py -v             # 打印每个闸的输出尾部
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _console import force_utf8_stdout  # noqa: E402

force_utf8_stdout()

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
BT = chr(96)

COPY_DIRS = ["skills", "docs", "corpus", "专家团", "tools", "tests", "work/self-iteration"]
COPY_FILES = ["work/_ep8_v2.2.txt"]


def build_tree(dst: Path) -> None:
    for d in COPY_DIRS:
        src = ROOT / d
        if src.is_dir():
            shutil.copytree(src, dst / d, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for f in COPY_FILES:
        src = ROOT / f
        if src.is_file():
            target = dst / f
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)


def restore(tmp: Path, rels: list[str]) -> None:
    for rel in rels:
        src, dst = ROOT / rel, tmp / rel
        if src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        elif dst.exists():
            dst.unlink()


# ---------- 注入器：返回被改动的相对路径清单 ----------

def inj_g6(t: Path) -> list[str]:
    rel = "docs/自我迭代表.md"
    p = t / rel
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    fake = ("| 9-9 | 阶段 9 | 假任务 | 轴 | 准入 | 验收 | 已完成 | "
            + BT + "work/self-iteration/nope-r99.md" + BT + " | r99 |\n")
    for i, ln in enumerate(lines):
        if ln.startswith("| 11-1 "):
            lines.insert(i, fake)
            break
    else:
        raise RuntimeError("G6 前置：主表里找不到 11-1 行")
    p.write_text("".join(lines), encoding="utf-8")
    return [rel]


def inj_g8(t: Path) -> list[str]:
    """只在 §一「当前基线」节里改分，避开 §五 分诊与 §七 说明段的同名提及。"""
    rel = "skills/self-iteration/references/domain-baselines.md"
    p = t / rel
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    inside, done = False, False
    for i, ln in enumerate(lines):
        if ln.startswith("## 一、"):
            inside = True
            continue
        if inside and ln.startswith("## "):
            break
        if inside and ln.lstrip().startswith("|") and "叙事分镜" in ln:
            cells = ln.strip().strip("|").split("|")
            if len(cells) >= 2:
                cells[1] = " 101 "
                lines[i] = "|" + "|".join(cells) + "|\n"
                done = True
                break
    if not done:
        raise RuntimeError("G8 前置：§一 表里找不到叙事分镜行")
    p.write_text("".join(lines), encoding="utf-8")
    return [rel]


def inj_g5(t: Path) -> list[str]:
    rel = "docs/判据执行对照表.md"
    p = t / rel
    p.write_text(p.read_text(encoding="utf-8") + "\n\n| 假行 | P-99 | 注入 |\n", encoding="utf-8")
    return [rel]


def inj_g7(t: Path) -> list[str]:
    rel = "corpus/manifest.jsonl"
    p = t / rel
    lines = [ln for ln in p.read_text(encoding="utf-8").splitlines(keepends=True) if ln.strip()]
    if len(lines) < 10:
        raise RuntimeError("G7 前置：manifest 行数太少")
    lines.pop()
    p.write_text("".join(lines), encoding="utf-8")
    return [rel]


def inj_v2(t: Path) -> list[str]:
    rel = "skills/cinematic-storyboard-prompt/references/delivery-protocol.md"
    p = t / rel
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    out, dropped = [], 0
    for ln in lines:
        if dropped == 0 and ln.startswith("| " + BT + "P-01" + BT + " |"):
            dropped = 1
            continue
        out.append(ln)
    if not dropped:
        raise RuntimeError("V2 前置：delivery-protocol.md 里找不到 P-01 表格行")
    p.write_text("".join(out), encoding="utf-8")
    return [rel]


BAD_UNIT = """### 生成单元 01 ｜ 20 秒 ｜ 覆盖 镜头 1-1 ｜ 场 1-1 雨巷
[00:00-00:20] 镜头1｜固定机位 大全景：一个人站在雨里，不动。
全局约束：古装，无现代物件。
"""


def inj_v3(t: Path) -> list[str]:
    rel = "work/_selftest_bad_unit.md"
    p = t / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(BAD_UNIT, encoding="utf-8")
    return []


def inj_v6(t: Path) -> list[str]:
    rel = "skills/self-iteration/references/domain-baselines.md"
    p = t / rel
    p.write_text(p.read_text(encoding="utf-8") + "\n<!-- drift-probe -->\n", encoding="utf-8")
    return [rel]


def inj_v7(t: Path) -> list[str]:
    rel = "skills/cinematic-storyboard-prompt/references/acting-motivation.md"
    p = t / rel
    p.write_text(p.read_text(encoding="utf-8") + "\n## 十、注入的跳号章节\n\n占位。\n", encoding="utf-8")
    return [rel]


def inj_anch(t: Path) -> list[str]:
    rel = "tests/fixtures/scoring_anchors/S01.md"
    p = t / rel
    p.write_text(p.read_text(encoding="utf-8") + "\n<!-- tamper -->\n", encoding="utf-8")
    return [rel]


def inj_pack(t: Path) -> list[str]:
    rel = "专家团/manju-storyboard-studio/settings.json"
    p = t / rel
    if not p.is_file():
        raise RuntimeError("pack 前置：settings.json 不存在")
    data = json.loads(p.read_text(encoding="utf-8-sig"))
    data["agent"] = "WRONG-AGENT"
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return [rel]


def lint_cmd(t: Path, target: str) -> list[str]:
    return [PY, str(t / "skills/cinematic-storyboard-prompt/scripts/storyboard_lint.py"),
            str(t / target), "--era", "古装"]


GATES = [
    dict(name="G6", what="迭代表：已完成行证据文件必须存在",
         base=lambda t: [PY, str(t / "tools/check_iteration_table.py")],
         neg=None, inject=inj_g6),
    dict(name="G8", what="域分表：0–100、满分行进溢出清单、依据必填",
         base=lambda t: [PY, str(t / "tools/check_scores.py"), "--root", str(t)],
         neg=None, inject=inj_g8),
    dict(name="V2", what="规则总表与 spec.py 一致",
         base=lambda t: [PY, str(t / "skills/cinematic-storyboard-prompt/scripts/gen_rule_index.py"), "--check"],
         neg=None, inject=inj_v2),
    dict(name="V3", what="lint 必须抓到 20 秒超长单元（P-04）",
         base=lambda t: lint_cmd(t, "work/_ep8_v2.2.txt"),
         neg=lambda t: lint_cmd(t, "work/_selftest_bad_unit.md"), inject=inj_v3),
    dict(name="V6", what="库与专家包镜像漂移",
         base=lambda t: [PY, str(t / "tools/check_drift.py")],
         neg=None, inject=inj_v6),
    dict(name="V7", what="references 中文编号跳号",
         base=lambda t: [PY, str(t / "tools/check_structure.py"), "--root", str(t / "skills")],
         neg=None, inject=inj_v7),
    dict(name="G5", what="对照表引用不存在的规则码",
         base=lambda t: [PY, str(t / "tools/check_g5.py"), "--root", str(t)],
         neg=None, inject=inj_g5),
    dict(name="G7", what="语料 manifest 与源盘对不上",
         base=lambda t: [PY, str(t / "tools/clean_corpus.py"), "--check", "--out", str(t / "corpus")],
         neg=None, inject=inj_g7),
    dict(name="ANCH", what="锚点字节被改必须报哈希不符",
         base=lambda t: [PY, str(t / "tools/check_anchors.py"), "--root", str(t)],
         neg=None, inject=inj_anch),
    dict(name="PACK", what="专家包 settings 与 plugin 不一致",
         base=lambda t: [PY, str(t / "专家团/manju-storyboard-studio/scripts/pack_check.py")],
         neg=None, inject=inj_pack),
]


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items()}
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, timeout=600)


def main() -> int:
    ap = argparse.ArgumentParser(description="十闸负样本统一跑法")
    ap.add_argument("--only", default="", help="逗号分隔的闸名，如 G6,G8")
    ap.add_argument("--keep", action="store_true", help="保留临时目录")
    ap.add_argument("-v", "--verbose", action="store_true", help="打印每个闸输出尾部")
    a = ap.parse_args()

    want = {s.strip().upper() for s in a.only.split(",") if s.strip()}
    selected = [g for g in GATES if not want or g["name"].upper() in want]
    if not selected:
        print("❌ 没有匹配的闸名：" + a.only, file=sys.stderr)
        return 2

    tmp = Path(tempfile.mkdtemp(prefix="gate-selftest-"))
    try:
        build_tree(tmp)
    except Exception as e:
        print("❌ 环境没搭起来：%s" % e, file=sys.stderr)
        shutil.rmtree(tmp, ignore_errors=True)
        return 2

    rows, broken = [], 0
    for g in selected:
        name = g["name"]
        base = run(g["base"](tmp), tmp)
        if base.returncode != 0:
            rows.append((name, "FIXTURE-STALE",
                         "基线 rc=%d（干净副本上闸就红了：副本不全或闸本身有问题）" % base.returncode))
            broken += 1
            if a.verbose:
                print("---- %s baseline tail ----\n%s" % (name, (base.stdout + base.stderr)[-800:]))
            continue
        try:
            touched = g["inject"](tmp)
        except Exception as e:
            rows.append((name, "FIXTURE-STALE", "注入失败：%s" % e))
            broken += 1
            continue
        try:
            cmd = (g["neg"] or g["base"])(tmp)
            after = run(cmd, tmp)
            rc = after.returncode
        finally:
            restore(tmp, touched)
        if rc == 1:
            rows.append((name, "OK", "注入后 rc=1，抓到"))
        else:
            rows.append((name, "GATE-BROKEN", "注入后 rc=%d，没抓到（%s）" % (rc, g["what"])))
            broken += 1
        if a.verbose:
            print("---- %s neg tail ----\n%s" % (name, (after.stdout + after.stderr)[-800:]))

    width = max(len(r[0]) for r in rows) + 2
    print("十闸负样本自检（每个闸注入一条已知缺陷，要求 rc=1）")
    print("-" * 78)
    for name, verdict, note in rows:
        print("%-*s %-14s %s" % (width, name, verdict, note))
    print("-" * 78)
    ok = sum(1 for r in rows if r[1] == "OK")
    print("结果：%d/%d 抓到%s" % (ok, len(rows),
                                 "，GATE-BROKEN %d 个" % broken if broken else "，全过"))
    if not a.keep:
        shutil.rmtree(tmp, ignore_errors=True)
    else:
        print("临时目录保留：%s" % tmp)
    return 0 if broken == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
