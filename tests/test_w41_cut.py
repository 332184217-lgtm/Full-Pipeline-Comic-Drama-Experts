"""刀口层 W-41 落差节律：连续 3 镜无 ≥2 级景别落差的「平原」。

判据原文 shot-grammar.md §十八 S-03。提示级：命中不阻断（rc=0），
只说明画框松紧一直没变。用例覆盖命中、免报（真有落差）、样本不足、
正反打对切豁免、景别缺失不崩五条边界。
"""
import unittest
from pathlib import Path

from _util import mkdtemp, run_lint

NAMES = ["| @图1 | 沈照 | 主角 |", "| @图2 | 刀疤脸 | 反派 |", ""]


def _write(lines):
    d = Path(mkdtemp())
    d.mkdir(parents=True, exist_ok=True)
    p = d / "cut.md"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


def make_cut(shots):
    """简稿：shots = [(景别, 焦点 or None), ...]；每镜 1.5 秒，单场。"""
    n = len(shots)
    lines = list(NAMES)
    lines.append(f"### 生成单元 01 ｜ {1.5 * n:.1f} 秒 ｜ 覆盖 镜头 1-{n} ｜ 场 1-1 测试场")
    lines.append("")
    t = 0.0
    for i, (size, _focus) in enumerate(shots, 1):
        lines.append(f"[{t:.1f}-{t + 1.5:.1f}] 镜头{i}｜{size}：人物在画框里")
        t += 1.5
    lines += ["", "全局约束：不换脸 / 不换衣 / 不跳场景 / 不丢道具", ""]
    return _write(lines)


def make_nine(shots):
    """九字段稿：shots = [(景别, 焦点), ...]。焦点是 conditions.subjects() 唯一的来源。"""
    n = len(shots)
    lines = list(NAMES)
    lines.append(f"### 生成单元 01 ｜ {1.5 * n:.1f} 秒 ｜ 覆盖 镜头 1-{n} ｜ 场 1-1 测试场")
    lines.append("")
    t = 0.0
    for i, (size, focus) in enumerate(shots, 1):
        lines += [f"镜头编号：{i}", f"[{t:.1f}-{t + 1.5:.1f}]", f"景别：{size}",
                  f"焦点：{focus}", "运镜提示：固定机位", ""]
        t += 1.5
    lines.append("全局约束：不换脸 / 不换衣 / 不跳场景 / 不丢道具")
    return _write(lines)


class TestW41DropOffRhythm(unittest.TestCase):
    """S-03：每 3 段内至少一次 ≥2 级景别落差。"""

    def test_three_neighbour_tiers_hit(self):
        """中景→中近景→近景：每步只差一级，观众觉得一直在原地看 → 命中（提示级不阻断）。"""
        out, code = run_lint(make_cut([("中景", None), ("中近景", None), ("近景", None)]), "--only", "W-41")
        self.assertIn("连续 3 个镜头景别 中景→中近景→近景", out)
        self.assertEqual(code, 0)

    def test_real_drop_clears(self):
        """全景→近景 是 3 级落差，把序列切开；特写→中景 又切一次 → 不成平原。"""
        out, code = run_lint(make_cut([("全景", None), ("近景", None), ("特写", None), ("中景", None)]), "--only", "W-41")
        self.assertNotIn("连续 3 个镜头景别", out)
        self.assertEqual(code, 0)

    def test_two_shots_not_enough(self):
        """只有两镜：平原长度本来就不足 3，不判。"""
        out, code = run_lint(make_cut([("中景", None), ("近景", None)]), "--only", "W-41")
        self.assertNotIn("连续 3 个镜头景别", out)
        self.assertEqual(code, 0)

    def test_reverse_shot_exempt(self):
        """近景 A／近景 B／近景 A／近景 B：距离没变，但每刀都换了新脸 → 免报。

        用「同景别同机位、只差焦点」的两份稿对照：无焦点版按平原报，
        交替焦点版免报——差异只能来自主体轮换这一条，不是别的规则碰巧放了它。
        """
        flat = [("近景", None)] * 4
        out_flat, _ = run_lint(make_cut(flat), "--only", "W-41")
        self.assertIn("连续 4 个镜头景别", out_flat)
        rev = [("近景", "沈照"), ("近景", "刀疤脸"), ("近景", "沈照"), ("近景", "刀疤脸")]
        out_rev, code = run_lint(make_nine(rev), "--only", "W-41")
        self.assertNotIn("连续 4 个镜头景别", out_rev)
        self.assertEqual(code, 0)

    def test_missing_size_skipped(self):
        """主观镜头不是景别档位：不进序列、不崩，并在覆盖范围里说清缺了几镜。"""
        out, code = run_lint(make_cut([("中景", None), ("主观", None), ("近景", None)]), "--only", "W-41", "--verbose")
        self.assertNotIn("连续 3 个镜头景别", out)
        self.assertIn("没有可识别的景别", out)
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
