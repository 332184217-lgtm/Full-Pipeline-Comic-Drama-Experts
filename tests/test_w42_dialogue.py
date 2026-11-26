"""台词层 W-42 单镜台词句数：一镜超过 2 句就报（提示级，不阻断）。

判据原文 `shot-grammar.md` §九「一镜对白 ≤2 句（漫画一框 ≤7 行的超限拆框规则）」。
和 W-23 分工：W-23 算字数念不念得完，W-42 算这一镜塞了几句。
用例覆盖四角：3 句命中 / 2 句边界不命中 / 省略号不算句 / v2.2 画面描述版面同样命中。
"""
import unittest
from pathlib import Path

from _util import mkdtemp, run_lint

NAMES = ["| @图1 | 沈照 | 主角 |", "| @图2 | 刀疤脸 | 反派 |", ""]


def _write(lines):
    d = Path(mkdtemp())
    d.mkdir(parents=True, exist_ok=True)
    p = d / "dlg.md"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


def make_nine(quotes, dur=3.0):
    """九字段稿：台词写在音效层（完整台词 … ："…"），quotes 是每镜的台词串。"""
    n = len(quotes)
    lines = list(NAMES)
    lines.append(f"### 生成单元 01 ｜ {dur * n:.1f} 秒 ｜ 覆盖 镜头 1-{n} ｜ 场 1-1 测试场")
    lines.append("")
    for i, q in enumerate(quotes, 1):
        t = (i - 1) * dur
        lines += [f"镜头编号：{i}", f"[{t:.1f}-{t + dur:.1f}]", "景别：近景",
                  "焦点：沈照的脸", "运镜提示：固定机位",
                  f'音效：环境音雨声。完整台词 沈照（直述）："{q}"', ""]
    lines.append("全局约束：不换脸 / 不换衣 / 不跳场景 / 不丢道具")
    return _write(lines)


def make_v22(quotes):
    """v2.2 版面：台词写在画面描述层（角色（方式）："…"），音效只写环境音。"""
    n = len(quotes)
    lines = list(NAMES)
    lines.append(f"### 生成单元 01 ｜ {3.0 * n:.1f} 秒 ｜ 覆盖 镜头 1-{n} ｜ 场 1-1 测试场")
    lines.append("")
    for i, q in enumerate(quotes, 1):
        t = (i - 1) * 3.0
        lines += [f"镜头编号：{i}", f"[{t:.1f}-{t + 3.0:.1f}]", "景别：近景",
                  "焦点：沈照的脸", "运镜提示：固定机位",
                  f'画面描述：沈照（低喝）："{q}"', "音效：环境音雨声。", ""]
    lines.append("全局约束：不换脸 / 不换衣 / 不跳场景 / 不丢道具")
    return _write(lines)


class TestW42ShotDialogueSentences(unittest.TestCase):
    """台词层第二条密度判据：单镜最多 2 句。"""

    def test_three_sentences_hit(self):
        """一镜 3 句：现场念出来只有一个口型 → 命中，提示级不阻断。"""
        out, code = run_lint(make_nine(["别跑。站住！你听见没有？"]), "--only", "W-42")
        self.assertIn("这一镜台词 3 句", out)
        self.assertEqual(code, 0)

    def test_two_sentences_boundary_ok(self):
        """一镜 2 句是判据允许的上限，不报。"""
        out, code = run_lint(make_nine(["别跑。站住！"]), "--only", "W-42")
        self.assertNotIn("这一镜台词", out)
        self.assertEqual(code, 0)

    def test_ellipsis_only_not_counted(self):
        """「……！」没有汉字，不算一句——否则每句犹豫的台词都会被误报。"""
        out, code = run_lint(make_nine(["……！……？……。"]), "--only", "W-42")
        self.assertNotIn("这一镜台词", out)
        self.assertEqual(code, 0)

    def test_v22_body_layout_also_checked(self):
        """v2.2 稿台词在画面描述层，同一判据同样要数——否则换版面就漏检。"""
        out, code = run_lint(make_v22(["你姓沈？叫沈照？你爹是谁？"]), "--only", "W-42")
        self.assertIn("这一镜台词 3 句", out)
        self.assertEqual(code, 0)
