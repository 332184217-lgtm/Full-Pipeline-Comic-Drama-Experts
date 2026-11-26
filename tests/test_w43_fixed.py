"""运镜层 W-43 固定镜头占比：全片 ≤30%（shot-grammar.md §十二 基础运镜下限）。

建议级：命中不阻断（rc=0）。用例覆盖越限、贴线不报、
「写着固定但确实在动」不算固定、消息点名首镜四条边界。
"""
import unittest
from pathlib import Path

from _util import mkdtemp, run_lint

NAMES = ["| @图1 | 沈照 | 主角 |", "| @图2 | 刀疤脸 | 反派 |", ""]


def _write(lines):
    d = Path(mkdtemp())
    d.mkdir(parents=True, exist_ok=True)
    p = d / "motion.md"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


def make_mv(mvs):
    """九字段稿：mvs 是每镜的运镜提示；景别按序轮换，避免同景别连串干扰。"""
    n = len(mvs)
    sizes = ["全景", "中景", "近景", "特写"]
    lines = list(NAMES)
    lines.append(f"### 生成单元 01 ｜ {1.5 * n:.1f} 秒 ｜ 覆盖 镜头 1-{n} ｜ 场 1-1 测试场")
    lines.append("")
    t = 0.0
    for i, mv in enumerate(mvs, 1):
        lines += [f"镜头编号：{i}", f"[{t:.1f}-{t + 1.5:.1f}]",
                  f"景别：{sizes[(i - 1) % 4]}",
                  f"焦点：沈照的脸", f"运镜提示：{mv}", ""]
        t += 1.5
    lines.append("全局约束：不换脸 / 不换衣 / 不跳场景 / 不丢道具")
    return _write(lines)


class TestW43StillShare(unittest.TestCase):
    """§十二：固定镜头全片 ≤30%。"""

    def test_four_of_ten_hits(self):
        """10 镜里 4 镜锁死＝40%，超过 30%（上限 3 镜）→ 命中，建议级不阻断。"""
        mvs = ["固定机位"] * 4 + ["缓慢推近", "横移跟拍", "摇摄", "升降", "环绕", "甩镜"]
        out, code = run_lint(make_mv(mvs), "--only", "W-43")
        self.assertIn("固定镜头 4/10 = 40%", out)
        self.assertEqual(code, 0)

    def test_three_of_ten_passes(self):
        """3/10＝30%，正好贴线不越限 → 不报。"""
        mvs = ["固定机位"] * 3 + ["缓慢推近", "横移跟拍", "摇摄", "升降", "环绕", "甩镜", "跟拍"]
        out, code = run_lint(make_mv(mvs), "--only", "W-43")
        self.assertNotIn("固定镜头 4/", out)
        self.assertNotIn("超过全片", out)
        self.assertEqual(code, 0)

    def test_fixed_but_moving_not_counted(self):
        """「固定机位，轻微手持呼吸」写着固定却在动 → 不算固定，5 个也不报。"""
        mvs = ["固定机位，轻微手持呼吸"] * 5 + ["缓慢推近", "横移跟拍", "摇摄", "升降", "环绕"]
        out, code = run_lint(make_mv(mvs), "--only", "W-43")
        self.assertNotIn("超过全片", out)
        self.assertEqual(code, 0)

    def test_message_names_first_fixed_shot(self):
        """消息要能直接定位：点名首个固定镜及其行号，并给出超了几镜。"""
        mvs = ["固定机位"] * 5 + ["缓慢推近", "横移跟拍", "摇摄", "升降", "环绕"]
        out, code = run_lint(make_mv(mvs), "--only", "W-43")
        self.assertIn("上限 3 镜，多 2 镜", out)
        self.assertIn("镜头1（L", out)
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
