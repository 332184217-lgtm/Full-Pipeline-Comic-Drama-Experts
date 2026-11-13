"""剧本 ↔ 分镜 一致性审计的测试。

这个脚本的每一处复杂度都是被真实数据逼出来的，测试就锁这四条：

1. 剧本 docx 每集正文后面还附一段「分镜脚本」，两版人物归属会打架，必须切开
2. 场头时间词不止「日/夜」，第27集是「黄昏外」，认漏会丢整场
3. 台词在不在原文、是不是这个人说的（这是唯一能抓「把甲的 OS 记成乙」的手段）
4. 「和雨夜袭击陆无名的人如出一辙」——名字在、人不在画面，不能算编造
"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/cinematic-storyboard-prompt/scripts"))

import audit_fidelity as AF      # noqa: E402

SCRIPT = """第1集
1-1 雨巷 夜外
△ 沈照踉跄奔逃。
刀疤脸（低喝）： 别让他跑了！
【内心OS：沈照】他终于上钩了。
沈照： 求之不得。

# 第一集分镜脚本

1-1 雨巷 夜外
镜头1（2秒）【远景】沈照踉跄奔逃。刀疤脸（低喝）："别让他跑了！"
镜头2（2秒）【近景】沈青松（OS）："他终于上钩了。"
"""

BOARD = """第1集
1-1 雨巷 夜外
出场人物：沈照，刀疤脸，沈青松

镜头编号 (Shot No.)：Shot 1
关联剧本 (Related Script)：刀疤脸低喝："别让他跑了！"
画面描述 (Visual Description)：沈照站在雨里，刀疤脸贴墙逼近。
声音设计 (Sound Design)：完整台词 刀疤脸（直述）："别让他跑了！"

镜头编号 (Shot No.)：Shot 2
关联剧本 (Related Script)：沈青松开口："他终于上钩了。"
画面描述 (Visual Description)：画面停在沈青松身上，以口型承载这句台词。
声音设计 (Sound Design)：完整台词 沈青松（直述）："他终于上钩了。"

镜头编号 (Shot No.)：Shot 3
关联剧本 (Related Script)：沈照看着刀疤脸。
画面描述 (Visual Description)：沈照站着，和雨夜袭击陆无名的人如出一辙。
"""


class TestFidelity(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.script = self.dir / "剧本.txt"
        self.script.write_text(SCRIPT, encoding="utf-8")
        self.board = self.dir / "board"
        self.board.mkdir()
        (self.board / "第01集_分镜.txt").write_text(BOARD, encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _run(self):
        scenes, dl, alt = AF.parse_script(self.script)
        board = AF.parse_board(self.board)
        names = {"沈照", "刀疤脸", "沈青松", "陆无名"}
        probs = AF.check_dialogue(scenes, dl, board, names, alt)
        probs += AF.check_cast(scenes, board, names)
        return scenes, dl, alt, probs

    def test_spec_section_is_cut_from_body(self):
        """附带脚本区里的「沈青松（OS）」不能盖掉正文的「沈照」OS。"""
        scenes, dl, alt = AF.parse_script(self.script)
        body = [d for d in dl if "上钩了" in d[3]]
        self.assertTrue(body, "正文里的「上钩了」没读到")
        self.assertEqual({d[2] for d in body}, {"沈照"}, body)
        self.assertTrue(any("上钩了" in a[3] for a in alt), "附带脚本区没读到")

    def test_spec_conflict_is_reported_not_blamed_on_board(self):
        """正文沈照 / 附带脚本沈青松，分镜取了后者 → 报「剧本内部矛盾」。"""
        _s, _d, _a, probs = self._run()
        kinds = {p["type"] for p in probs}
        self.assertIn("剧本内部矛盾", kinds, probs)
        self.assertNotIn("台词归属错", kinds, probs)

    def test_dusk_scene_header_is_recognised(self):
        """第27集是「黄昏外」，只认日/夜会把整场漏掉。"""
        p = self.dir / "dusk.txt"
        p.write_text("第27集\n27-1 王如晏府邸外 黄昏外\n沈照：他敢请，我就敢去。\n",
                     encoding="utf-8")
        scenes, dl, _alt = AF.parse_script(p)
        self.assertIn((27, "27-1"), scenes, scenes)
        self.assertTrue(any("他敢请" in d[3] for d in dl), dl)

    def test_named_person_not_in_episode_is_caught(self):
        _s, _d, _a, probs = self._run()
        self.assertTrue(any(p["type"] == "人物全书不存在" and p["who"] == "沈青松"
                            for p in probs), probs)

    def test_mention_only_is_not_a_fabrication(self):
        """「和雨夜袭击陆无名的人如出一辙」——陆无名不在画面里。"""
        _s, _d, _a, probs = self._run()
        self.assertFalse(any(p["who"] == "陆无名" and p["type"] == "人物全书不存在"
                             for p in probs), probs)
        self.assertTrue(any(p["type"] == "人物仅被提及" and p["who"] == "陆无名"
                            for p in probs), probs)


if __name__ == "__main__":
    unittest.main()
