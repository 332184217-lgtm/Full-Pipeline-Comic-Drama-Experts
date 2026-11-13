"""资产索引与 @图 编号的测试。

测四类东西：
1. **索引解析**：只认「已定」，别名能跳转，别把表头当数据
2. **决策保留**：重跑不丢人工定版（这是最容易坏的，本轮真坏过一次）
3. **@图 编号**：集内唯一、从 1 起、未映射不静默
4. **端到端**：出稿带上传清单，且清单里的文件路径与索引一致
"""
import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills/cinematic-storyboard-prompt/scripts"
sys.path.insert(0, str(SCRIPTS))

import asset_index as AI          # noqa: E402
import aggregate_units as AU      # noqa: E402

INDEX_MD = """# 测试索引

## 一、多版本

| 名称 | 类型 | 文件 | 尺寸 | 状态 | 引用 | 建议 |
|:--|:--|:--|:--|:--|--:|:--|
| 甲 | 角色 | `a/甲1.png` | 100×100 | 弃用 | 3 |  |
| 甲 | 角色 | `a/甲2.png` | 100×100 | 已定 | 3 |  |

## 二、无图

| 名称 | 引用 | 状态 | 处理建议 |
|:--|--:|:--|:--|
| 乙 | 2 | 无图 | 补图 |
| 丙 | 1 | 接受无图 | 不挂图 |

## 三、已定

| 名称 | 类型 | 文件 | 尺寸 | 状态 | 引用 |
|:--|:--|:--|:--|:--|--:|
| 丁 | 场景 | `s/丁.jpg` | 200×100 | 已定 | 5 |

## 四、别名

| 原写法 | 指向名称 | 依据 |
|:--|:--|:--|
| 乙别名 | 丁 | 测试 |
"""


class TestIndexParse(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.p = self.dir / "索引.md"
        self.p.write_text(INDEX_MD, encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_only_decided_is_usable(self):
        """只有「已定」能用；弃用/无图/接受无图 都不算。"""
        decided, _alias = AI.parse_index(self.p)
        self.assertIn("甲", decided)
        self.assertEqual(decided["甲"][1], "a/甲2.png", "应取已定的那张，不是弃用那张")
        self.assertIn("丁", decided)
        self.assertNotIn("乙", decided)
        self.assertNotIn("丙", decided)

    def test_header_not_treated_as_data(self):
        """表头行不能被当成一条别名。"""
        _d, alias = AI.parse_index(self.p)
        self.assertNotIn("原写法", alias)
        self.assertNotIn("名称", alias)
        self.assertEqual(alias.get("乙别名"), "丁")

    def test_accepted_none_is_not_pending(self):
        """`接受无图` 不算未就绪，`无图` 算。"""
        accepted = AI.parse_accepted(self.p)
        self.assertIn("丙", accepted)
        self.assertNotIn("乙", accepted)

    def test_status_survives_rerun(self):
        """重跑时，人工写下的「已定/弃用」必须原样保留。

        没有这条保护，脚本每跑一次就把「哪张图是定稿」的判断冲掉——
        而这个判断是最贵、最不该重复做的。
        """
        st = AI.parse_status(self.p)
        self.assertEqual(st[("甲", "a/甲2.png")], "已定")
        self.assertEqual(st[("甲", "a/甲1.png")], "弃用")
        self.assertEqual(st[("丙", "—")], "接受无图", "无图表的状态也要保住")


class TestRefMap(unittest.TestCase):
    def _scenes(self):
        return [
            {"id": "1-1", "name": "雨巷", "tod": "夜外", "cast": "沈照，黑衣人",
             "shots": [{"no": 1, "dur": 2.0, "desc": "沈照在雨里回头", "mv": "", "size": "中景"},
                       {"no": 2, "dur": 2.0, "desc": "黑衣人逼近", "mv": "", "size": "近景"}]},
            {"id": "1-2", "name": "雨巷反向", "tod": "夜外", "cast": "沈照",
             "shots": [{"no": 3, "dur": 2.0, "desc": "沈照退到墙边", "mv": "", "size": "中景"}]},
        ]

    @staticmethod
    def _units(scenes):
        """每个场当一个单元，测试够用。"""
        return [{"scene": sc, "shots": sc["shots"],
                 "dur": sum(s["dur"] for s in sc["shots"])} for sc in scenes]

    def _ref(self, decided, alias=None):
        s = self._scenes()
        return AU.build_ep_refmap(s, self._units(s), decided, alias or {})

    def test_numbering_starts_at_one_and_is_unique(self):
        ref = self._ref({"沈照": ("角色", "p.png"), "黑衣人": ("角色", "h.png"),
                         "雨巷": ("场景", "s.jpg"), "雨巷反向": ("场景", "s2.jpg")})
        m = ref["map"]
        self.assertEqual(m["沈照"], "@图1")
        self.assertEqual(len(set(m.values())), len(m), "@图 编号不能重复")

    def test_idle_entities_get_no_number(self):
        """只在 cast 里出现、画面里根本没出现的角色，不该占编号。

        实测来源：第04集 4-1 的 cast 写了「沈青松，陆无名」，但沈青松是画外音 OS、
        陆无名只在台词里被提到，两人都不在画面里。按全集 cast 编号会让上传清单
        多出用不到的图——那次全库有 21 集共 27 个号从没被任何参考行用到。
        """
        scenes = [{"id": "1-1", "name": "街", "tod": "日外",
                   "cast": "沈照，沈青松，陆无名",
                   "shots": [{"no": 1, "dur": 2.0, "desc": "沈照走在街上",
                              "mv": "", "size": "中景"}]}]
        ref = AU.build_ep_refmap(scenes, self._units(scenes),
                                 {"沈照": ("角色", "p.png"), "沈青松": ("角色", "a.png"),
                                  "陆无名": ("角色", "b.png"), "街": ("场景", "s.jpg")}, {})
        self.assertIn("沈照", ref["map"])
        self.assertNotIn("沈青松", ref["map"], "画外音不该占参考图编号")
        self.assertNotIn("陆无名", ref["map"], "只在台词里被提及不该占编号")
        self.assertEqual(len(ref["map"]), 2, "只有沈照和场景该有编号")

    def test_unmapped_is_not_silent(self):
        """没定版的实体必须进 unresolved，不许静默丢弃。"""
        ref = self._ref({"沈照": ("角色", "p.png")})
        self.assertIn("黑衣人", ref["unresolved"])
        self.assertIn("雨巷", ref["unresolved"])

    def test_alias_resolves(self):
        ref = self._ref({"沈照": ("角色", "p.png")}, {"黑衣人": "沈照"})
        self.assertIn("黑衣人", ref["map"])
        self.assertNotIn("黑衣人", ref["unresolved"])

    def test_unit_level_entities_narrow_by_text(self):
        """单元级参考只列本单元画面里出现的角色——全场的都挂上会干扰模型。"""
        scenes = self._scenes()
        ref = self._ref({"沈照": ("角色", "p.png"), "黑衣人": ("角色", "h.png"),
                         "雨巷": ("场景", "s.jpg")})
        # 第一个单元两个角色都在
        ents = AU.unit_entities(scenes[0], {"shots": scenes[0]["shots"][:2]}, ref)
        self.assertIn("沈照", ents)
        self.assertIn("黑衣人", ents)
        # 构造一个只有沈照的单元，黑衣人应被排除
        only = {"shots": [{"desc": "沈照退到墙边", "mv": "", "size": "中景"}]}
        ents2 = AU.unit_entities(scenes[1], only, ref)
        self.assertIn("沈照", ents2)
        self.assertNotIn("黑衣人", ents2)

    def test_falls_back_to_cast_when_nothing_matched(self):
        """一个都没扫到时退回场级 cast，不许出空参考行。"""
        scenes = self._scenes()
        ref = self._ref({"沈照": ("角色", "p.png"), "黑衣人": ("角色", "h.png")})
        ents = AU.unit_entities(scenes[0], {"shots": [{"desc": "空镜", "mv": "", "size": ""}]}, ref)
        self.assertIn("沈照", ents)

    def test_format_ref_marks_pending(self):
        """未映射的实体在参考行里必须可见地标出来。"""
        ref = self._ref({"沈照": ("角色", "p.png")})
        line = AU.format_ref(["沈照", "黑衣人"], ref)
        self.assertIn("@图1 = 沈照", line)
        self.assertIn("[待确认]", line)

    def test_no_refs_keeps_placeholder(self):
        """不给 --refs 时保持旧行为（占位符），不假装映射过。"""
        line = AU.format_ref(["沈照", "雨巷"], None)
        self.assertIn("需与资产表核对", line)
        self.assertNotIn("@图1", line, "没给索引就不该编出编号")


class TestEmitWithRefs(unittest.TestCase):
    """端到端：出稿要带「本集参考图」清单，且路径来自索引。"""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.src = self.dir / "第01集_分镜.txt"
        self.src.write_text(
            "第1集\n"
            "1-1 雨巷 夜外\n出场人物：沈照，黑衣人\n\n"
            "镜头编号 (Shot No.)：Shot 1\n"
            "时长：2 秒\n景别：中景\n运镜提示：固定机位\n"
            "画面描述：雨幕中沈照回头。\n音效：雨声。\n"
            "衔接逻辑：建立。\n情绪 & 节奏：紧张（2秒，建立镜头）\n\n"
            "镜头编号 (Shot No.)：Shot 2\n"
            "时长：2 秒\n景别：近景\n运镜提示：固定机位\n"
            "画面描述：黑衣人从雨里逼近。\n音效：脚步声。\n"
            "衔接逻辑：推进。\n情绪 & 节奏：紧张（2秒）\n",
            encoding="utf-8")
        self.idx = self.dir / "索引.md"
        self.idx.write_text(INDEX_MD.replace(
            "| 丁 | 场景 | `s/丁.jpg` | 200×100 | 已定 | 5 |",
            "| 丁 | 场景 | `s/丁.jpg` | 200×100 | 已定 | 5 |\n"
            "| 沈照 | 角色 | `p/沈照.png` | 100×100 | 已定 | 1 |\n"
            "| 黑衣人 | 角色 | `p/黑衣人.png` | 100×100 | 已定 | 1 |\n"
            "| 雨巷 | 场景 | `s/雨巷.png` | 100×100 | 已定 | 1 |"),
            encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_emit_has_upload_list(self):
        out = self.dir / "out"
        with contextlib.redirect_stdout(io.StringIO()):
            AU.main(["--emit", str(self.src), "--out", str(out),
                     "--refs", str(self.idx), "--quiet"])
        md = (out / "第01集_单元稿.md").read_text(encoding="utf-8")
        self.assertIn("本集参考图", md)
        self.assertIn("@图1 = 沈照", md)
        self.assertIn("`p/沈照.png`", md, "清单里应给出可上传的实际路径")
        self.assertNotIn("[待确认]", md, "两个角色都定了，不该还有待确认")
        self.assertNotIn("未映射", md)


if __name__ == "__main__":
    unittest.main()


class TestAudit(unittest.TestCase):
    """产出结构审计本身要可靠——它是我用来判断「能不能投喂」的唯一依据。"""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _write(self, name, body):
        (self.dir / name).write_text(body, encoding="utf-8")

    def _good(self, name="第01集_单元稿.md"):
        self._write(name,
            "# 第1集\n\n## 本集参考图（投喂前按此上传）\n\n"
            "| 编号 | 实体 | 文件（相对资产根） |\n|:--|:--|:--|\n"
            "| @图1 | 沈照 | `p/沈照.png` |\n| @图2 | 雨巷 | `s/雨巷.png` |\n\n"
            "### 生成单元 01 ｜ 4.0 秒\n参考：@图1 = 沈照｜@图2 = 雨巷\n")

    def test_clean_passes(self):
        self._good()
        probs, st = AU.audit_emitted(self.dir)
        self.assertEqual(probs, [], f"干净的稿不该报问题：{probs}")
        self.assertEqual(st["清单项"], 2)
        self.assertEqual(st["参考行"], 1)

    def test_idle_number_is_caught(self):
        """清单列了但没有任何单元用到 → 必须报出来。

        这是真实缺陷：初版按全集 cast 编号，21 集共 27 个号从没被用到，
        等于让用户上传一堆废图。
        """
        self._good()
        t = (self.dir / "第01集_单元稿.md").read_text(encoding="utf-8")
        t = t.replace("| @图2 | 雨巷 | `s/雨巷.png` |\n",
                      "| @图2 | 雨巷 | `s/雨巷.png` |\n| @图3 | 巷口 | `s/巷口.png` |\n")
        (self.dir / "第01集_单元稿.md").write_text(t, encoding="utf-8")
        probs, _ = AU.audit_emitted(self.dir)
        self.assertTrue(any("闲置编号" in p for p in probs), probs)

    def test_ref_using_missing_tag_is_caught(self):
        self._good()
        t = (self.dir / "第01集_单元稿.md").read_text(encoding="utf-8")
        t = t.replace("参考：@图1 = 沈照｜@图2 = 雨巷", "参考：@图1 = 沈照｜@图9 = 巷口")
        (self.dir / "第01集_单元稿.md").write_text(t, encoding="utf-8")
        probs, _ = AU.audit_emitted(self.dir)
        self.assertTrue(any("但清单里没有" in p for p in probs), probs)

    def test_duplicate_file_mapping_is_caught(self):
        """两个编号指向同一文件——别名合并后最容易出这个错。"""
        self._good()
        t = (self.dir / "第01集_单元稿.md").read_text(encoding="utf-8")
        t = t.replace("| @图2 | 雨巷 | `s/雨巷.png` |", "| @图2 | 巷口 | `p/沈照.png` |")
        (self.dir / "第01集_单元稿.md").write_text(t, encoding="utf-8")
        probs, _ = AU.audit_emitted(self.dir)
        self.assertTrue(any("指向同一文件" in p for p in probs), probs)

    def test_missing_file_is_caught_when_assets_given(self):
        self._good()
        probs, _ = AU.audit_emitted(self.dir, self.dir)   # 资产根=空目录
        self.assertTrue(any("文件不存在" in p for p in probs), probs)

    def test_pending_marker_is_caught(self):
        self._good()
        t = (self.dir / "第01集_单元稿.md").read_text(encoding="utf-8")
        t = t.replace("参考：@图1 = 沈照｜@图2 = 雨巷", "参考：@图1 = 沈照｜巷口[待确认]")
        (self.dir / "第01集_单元稿.md").write_text(t, encoding="utf-8")
        probs, _ = AU.audit_emitted(self.dir)
        self.assertTrue(any("待确认" in p for p in probs), probs)
