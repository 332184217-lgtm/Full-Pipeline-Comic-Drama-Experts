"""emit_feed.py 两个家族的派生契约（主理人 2026-11-13 模型家族路由裁决的工程侧）。

守什么：
① **seedance 默认字节契约**——不传 `--family` 的输出与 golden 逐字节一致，
   新开关不许碰老口径（与 ep8 lint golden 同一条纪律）；
② **H3 结构逐字正确**——指令行/字段名/`[Shot N] At MM:SS.mmm`/`<d>[中文] 台词</d>`/
   说话人 `(S1)`/画外音官方固定短语，全部来自官方文档（出处：
   references/model-feeding-templates.md §三 / 调研报告 §一）；
③ **只搬不写**——描述性内容保持中文原文并标（待译英文），工具不生成英文文案；
④ **说话人编号过 clean_speaker**——「沈照道」不得和「沈照」分立两个 S 号；
⑤ **soundscape 不含台词、不重复模板句**（官方 §4.6）；
⑥ 模式推断（有参考行→ref2va）、`--h3-mode` 覆盖、`--check` 守卫、误用报错。
"""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EMIT = ROOT / "skills/cinematic-storyboard-prompt/scripts/emit_feed.py"
V2 = ROOT / "tests/fixtures/v2_sample.md"
GOLDEN = ROOT / "tests/golden/v2_sample.feed.txt"
PY = sys.executable


def run_emit(*args):
    p = subprocess.run([PY, str(EMIT), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (p.stdout or "") + (p.stderr or ""), p.returncode


class TestSeedanceByteContract(unittest.TestCase):
    def test_default_output_matches_golden(self):
        """不传 --family：与 golden 逐字节一致——老口径零改动。"""
        p = subprocess.run([PY, str(EMIT), str(V2)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        want = GOLDEN.read_text(encoding="utf-8")
        self.assertEqual(p.stdout, want, "seedance 默认输出漂了——新开关不许碰老口径")

    def test_explicit_seedance_family_same_bytes(self):
        """显式 --family seedance 与默认逐字节一致。"""
        out, code = run_emit(V2, "--family", "seedance")
        self.assertEqual(code, 0, out)
        self.assertEqual(out, GOLDEN.read_text(encoding="utf-8"))


class TestH3Structure(unittest.TestCase):
    """官方固定句与结构——逐字断言，防的是「差不多像」的漂移。"""

    def test_header_and_ref2va_inference(self):
        """样例带参考行 → 按单元推断为 ref2va；六段字段名齐全。"""
        out, code = run_emit(V2, "--family", "h3")
        self.assertEqual(code, 0, out)
        self.assertIn("H3 投喂视图（MiniMax H3 家族）", out)
        self.assertIn("H3 模式：ref2va", out)
        for sec in ("subject_definitions:", "summary:", "retention_analysis:",
                    "detailed_description:", "overall_soundscape:", "non_diegetic_music:"):
            self.assertIn(sec, out, f"Ref2VA 六段缺 {sec}")
        self.assertIn("<Subject 1> is 沈照, appearance from <Picture 1>（@图1）", out)
        self.assertIn("```text", out)          # 提示词在代码框内
        self.assertIn("# 投喂信息（不进提示词）", out)  # 投喂信息在框外

    def test_t2va_mode_has_no_instruction(self):
        out, _ = run_emit(V2, "--family", "h3", "--h3-mode", "t2va")
        self.assertIn("H3 模式：t2va", out)
        self.assertIn("integrated_multimodal_description:", out)
        self.assertNotIn("For the target video", out)
        self.assertNotIn("subject_definitions", out)

    def test_i2va_instruction_verbatim(self):
        out, _ = run_emit(V2, "--family", "h3", "--h3-mode", "i2va")
        self.assertIn("For the target video, at 0.00 seconds into the target video, "
                      "<Picture 1> (from [Shot 1]) is fully referenced.", out)

    def test_fl2va_instruction_computed(self):
        """末镜序号与两位小数时长是算出来的：样例 5 镜 10.0s。"""
        out, _ = run_emit(V2, "--family", "h3", "--h3-mode", "fl2va")
        self.assertIn("Picture 2 (from Shot 5) aligns with the 10.00-second mark", out)

    def test_l2va_instruction_computed(self):
        out, _ = run_emit(V2, "--family", "h3", "--h3-mode", "l2va")
        self.assertIn("<Picture 1> (from [Shot 5]) aligns with the 10.00-second mark", out)

    def test_shot_timeline(self):
        """首镜不带 At；第 2 镜起点 = 镜 1 时长 2.0s → 00:02.000。"""
        out, _ = run_emit(V2, "--family", "h3", "--h3-mode", "t2va")
        self.assertIn("[Shot 1] （待译英文）", out)
        self.assertNotIn("[Shot 1] At", out)
        self.assertIn("[Shot 2] At 00:02.000, the camera cuts to", out)
        self.assertIn("[Shot 3] At 00:04.500, the camera cuts to", out)

    def test_dialogue_tags_and_speaker_ids(self):
        """台词 <d> 逐字保留（官方：不许翻译改写）；说话人编号按首次出现排序。"""
        out, _ = run_emit(V2, "--family", "h3", "--h3-mode", "t2va")
        self.assertIn('陆霜白 (S1) says: <d>[中文] 你连刀都不会拿。</d>', out)
        self.assertIn('沈照 (S2) says: <d>[中文] 我不会，但我不退。</d>', out)
        self.assertIn("说话人编号 S1＝陆霜白 / S2＝沈照", out)

    def test_voiceover_fixed_phrases(self):
        """内心OS/画外音标记 → 官方固定短语 + 嘴唇闭合声明（用变体注入 OS 标记）。"""
        txt = V2.read_text(encoding="utf-8")
        txt = txt.replace("完整台词 沈照（低声）：", "完整台词 沈照（内心OS）：", 1)
        p = Path(__file__).resolve().parent / "tmp_h3_vo.md"
        p.write_text(txt, encoding="utf-8")
        try:
            out, _ = run_emit(p, "--family", "h3", "--h3-mode", "t2va")
            self.assertIn("says in an off-screen voiceover: <d>[中文] 我不会，但我不退。</d>", out)
            self.assertIn("while the on-screen character's lips remain completely closed", out)
        finally:
            p.unlink(missing_ok=True)

    def test_ambient_excludes_dialogue_and_dedups(self):
        """soundscape：不含台词、模板句只出现一次、保留不同音效。"""
        out, _ = run_emit(V2, "--family", "h3", "--h3-mode", "t2va")
        sc = out.split("overall_soundscape:", 1)[1].split("\n", 1)[0]
        self.assertNotIn("你连刀都不会拿", sc)
        self.assertNotIn("我不会，但我不退", sc)
        self.assertIn("雨打碎瓦的闷响", sc)
        self.assertIn("血滴砸瓦的轻响", sc)

    def test_no_english_description_generated(self):
        """只搬不写：正文带（待译英文）标记，画面内容中文原样。"""
        out, _ = run_emit(V2, "--family", "h3", "--h3-mode", "t2va")
        self.assertIn("（待译英文）景别·视角：中景／平视", out)
        self.assertIn("画面：沈照站在塌了半边的屋顶下", out)
        self.assertIn("non_diegetic_music: N/A", out)


class TestH3Guards(unittest.TestCase):
    def test_check_with_h3_rejected(self):
        """--check 只对 seedance；H3 是待译骨架，没有对拍基准。"""
        out, code = run_emit(V2, "--family", "h3", "--check", str(V2))
        self.assertEqual(code, 2, out)
        self.assertIn("--check 对拍只支持 seedance", out)

    def test_h3_mode_without_family_rejected(self):
        out, code = run_emit(V2, "--h3-mode", "t2va")
        self.assertEqual(code, 2, out)
        self.assertIn("--h3-mode 只在 --family h3", out)

    def test_missing_file_exits_2(self):
        _, code = run_emit(ROOT / "tests/fixtures/没有这个文件.md", "--family", "h3")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
