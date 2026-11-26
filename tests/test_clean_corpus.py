#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G7 语料清洗闸回归测试：正反用例覆盖假阳与漏报。

只测确定性事实（字节、行数、退出码），不做语义判断。
源盘一律用临时目录，绝不触碰真实资料盘；清洗产物也只写临时 out。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "clean_corpus.py"

try:
    import pypdf  # noqa: F401
    HAS_PYPDF = True
except ImportError:
    HAS_PYPDF = False


def make_env(with_zip: bool = True, with_docx: bool = True):
    """造一个含各种形态的最小源盘 → (TemporaryDirectory, src, out)。

    调用方负责用 `with tmp:` 或 tearDown 里 tmp.cleanup()。
    """
    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    src, out = root / "src", root / "out"
    src.mkdir()
    (src / "a.md").write_bytes("# 标题\n第一行\r\n第二行\r\n".encode("utf-8"))
    (src / "b.txt").write_bytes(b"\xef\xbb\xbf" + "中文BOM测试\n".encode("utf-8"))
    (src / "gbk.txt").write_bytes("GBK编码内容\n".encode("gb18030"))
    (src / "._a.md").write_bytes(b"\x00\x05Mac OS X\x00\x02 junk")   # AppleDouble
    (src / "dup1.txt").write_bytes("完全相同内容\n".encode("utf-8"))
    (src / "dup2.txt").write_bytes("完全相同内容\n".encode("utf-8"))
    (src / "old.doc").write_bytes(b"\xd0\xcf\x11\xe0 binary doc")
    (src / "pic.jpg").write_bytes(b"\xff\xd8\xff\xe0 fake jpeg")
    (src / "电影资料").mkdir()
    (src / "电影资料" / "笔记.md").write_bytes("中文目录名下的文本\n".encode("utf-8"))
    if with_zip:
        with zipfile.ZipFile(src / "deepwhite-screenwriting-v1.0.1.zip", "w") as z:
            z.writestr("notes/readme.md", "包内文本\r\n带CRLF\r\n")
            z.writestr("img/logo.png", b"\x89PNG fake")
            # 包内 macOS 资源叉：必须排除，不能报成「未洗成」
            z.writestr("__MACOSX/notes/._readme.md", b"\x00\x05Mac OS X junk")
            z.writestr("notes/._options.md", b"\x00\x05Mac OS X junk")
        # 非白名单包：必须只登记、不抽文本
        with zipfile.ZipFile(src / "任意大包.zip", "w") as z:
            z.writestr("secret.md", "不该被抽出来\n")
    if with_docx:
        with zipfile.ZipFile(src / "note.docx", "w") as z:
            z.writestr("word/document.xml",
                       '<?xml version="1.0"?><w:document xmlns:w="x"><w:body>'
                       '<w:p><w:r><w:t>正文第一段</w:t></w:r></w:p>'
                       '<w:p><w:r><w:t>第二段 &amp; 符号</w:t></w:r></w:p>'
                       '</w:body></w:document>')
    return tmp, src, out


def run(src: Path, out: Path, check: bool = False) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPT), "--source", str(src), "--out", str(out)]
    if check:
        cmd.append("--check")
    # 入口钉 UTF-8（tools/_console），父进程按 UTF-8 解，否则 GBK 解码崩。
    return subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def run_blocked_pypdf(src: Path, out: Path, check: bool = False) -> subprocess.CompletedProcess:
    """跑 CLI 但屏蔽 pypdf：PYTHONPATH 影子模块在 import 时抛 ImportError，
    模拟 r28 接手实测的「环境缺依赖」（不依赖环境里 pypdf 的真实有无）。"""
    shadow = Path(tempfile.mkdtemp(prefix="pypdf-shadow-"))
    try:
        (shadow / "pypdf.py").write_text(
            "raise ImportError('blocked for test')\n", encoding="utf-8")
        env = dict(os.environ)
        env["PYTHONPATH"] = str(shadow) + os.pathsep + env.get("PYTHONPATH", "")
        cmd = [sys.executable, str(SCRIPT), "--source", str(src), "--out", str(out)]
        if check:
            cmd.append("--check")
        return subprocess.run(cmd, capture_output=True, text=True, env=env,
                              encoding="utf-8", errors="replace")
    finally:
        shutil.rmtree(shadow, ignore_errors=True)


class StaleProductTest(unittest.TestCase):
    """r77：重算不会生成的陈旧文件必须报 UNEXPECTED（此前只查缺失与漂移，多余文件被放过）。"""

    def test_stale_book_file_is_reported(self) -> None:
        tmp, src, out = make_env(with_zip=False, with_docx=False)
        with tmp:
            self.assertEqual(run(src, out).returncode, 0, "基线必须先干净")
            stale = out / "text" / "99-已删载体的旧分册.md"
            stale.write_bytes("# 旧分册\n".encode("utf-8"))
            r = run(src, out, check=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("UNEXPECTED", r.stdout)
            self.assertIn("99-已删载体的旧分册.md", r.stdout)

    def test_readme_md_is_allowed(self) -> None:
        tmp, src, out = make_env(with_zip=False, with_docx=False)
        with tmp:
            self.assertEqual(run(src, out).returncode, 0)
            (out / "README.md").write_bytes("# 语料底座说明\n".encode("utf-8"))
            self.assertEqual(run(src, out, check=True).returncode, 0,
                             "README.md 是人写说明，不算陈旧产物")


def manifest(out: Path) -> list[dict]:
    return [json.loads(l) for l in
            (out / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


def all_book_text(out: Path) -> str:
    return "\n".join(p.read_text(encoding="utf-8")
                     for p in sorted((out / "text").glob("*.md")))


class CleanCorpusTest(unittest.TestCase):

    def test_01_clean_pass_and_products_exist(self):
        tmp, src, out = make_env()
        with tmp:
            r = run(src, out)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            for f in ("manifest.jsonl", "stats.json"):
                self.assertTrue((out / f).is_file(), f)
            self.assertTrue(list((out / "text").glob("*.md")))
            self.assertIn("通过", r.stdout)

    def test_02_bom_and_crlf_normalized(self):
        tmp, src, out = make_env()
        with tmp:
            self.assertEqual(run(src, out).returncode, 0)
            body = all_book_text(out)
            self.assertNotIn("\ufeff", body, "UTF-8 BOM 必须去掉")
            self.assertNotIn("\r", body, "CRLF/CR 必须统一成 LF")
            self.assertIn("中文BOM测试", body)
            self.assertIn("第一行", body)
            self.assertIn("中文目录名下的文本", body, "中文路径不能丢")

    def test_03_strict_decode_no_silent_drop(self):
        """GB18030 文本必须真解出汉字，不能靠 errors=ignore/replace 静默删字节。"""
        tmp, src, out = make_env()
        with tmp:
            self.assertEqual(run(src, out).returncode, 0)
            self.assertIn("GBK编码内容", all_book_text(out))
            rec = [x for x in manifest(out) if x["src"] == "gbk.txt"][0]
            self.assertEqual(rec["action"], "纳入")
            self.assertEqual(rec["enc"], "gb18030")

    def test_04_appledouble_excluded(self):
        tmp, src, out = make_env()
        with tmp:
            self.assertEqual(run(src, out).returncode, 0)
            rec = [x for x in manifest(out) if x["src"] == "._a.md"][0]
            self.assertEqual(rec["cat"], "JUNK")
            self.assertEqual(rec["action"], "排除")
            self.assertNotIn("junk", all_book_text(out))

    def test_05_duplicate_marked_not_deleted(self):
        """去重只做标注，原件仍在 manifest、不删不改。"""
        tmp, src, out = make_env()
        with tmp:
            self.assertEqual(run(src, out).returncode, 0)
            mf = manifest(out)
            self.assertEqual(len([x for x in mf if x["src"].startswith("dup")]), 2)
            dup2 = [x for x in mf if x["src"] == "dup2.txt"][0]
            self.assertIn("重复", dup2["note"])

    def test_06_manifest_covers_every_source_file(self):
        tmp, src, out = make_env()
        with tmp:
            self.assertEqual(run(src, out).returncode, 0)
            n_disk = len([p for p in src.rglob("*") if p.is_file()])
            self.assertEqual(len(manifest(out)), n_disk)
            stats = json.loads((out / "stats.json").read_text(encoding="utf-8"))
            self.assertEqual(stats["source_files"], n_disk)

    def test_07_binary_and_legacy_registered_not_copied(self):
        tmp, src, out = make_env()
        with tmp:
            self.assertEqual(run(src, out).returncode, 0)
            mf = {x["src"]: x for x in manifest(out)}
            self.assertEqual(mf["pic.jpg"]["action"], "登记")
            self.assertEqual(mf["old.doc"]["cat"], "DOC")
            self.assertIn("NEED-CONVERT old.doc", run(src, out, check=True).stdout,
                          "需转换项必须显式列出，不许静默跳过")

    def test_08_zip_whitelist_only(self):
        """白名单包抽文本、非白名单包只登记——不能把任意大包全文灌进语料。"""
        tmp, src, out = make_env()
        with tmp:
            self.assertEqual(run(src, out).returncode, 0)
            body = all_book_text(out)
            self.assertIn("包内文本", body)
            self.assertNotIn("不该被抽出来", body)
            mf = {x["src"]: x for x in manifest(out)}
            self.assertEqual(mf["任意大包.zip"]["action"], "登记")
            chk = run(src, out, check=True)
            self.assertIn("ZIP-REGISTERED 任意大包.zip", chk.stdout)
            # 包内 AppleDouble 噪声：排除并计数，绝不逐条报 UNREADABLE（闸门零误报）
            self.assertNotIn("Mac OS X junk", body)
            self.assertNotIn("ZIP-MEMBER-UNREADABLE", chk.stdout)
            self.assertIn("排除 2 个包内 AppleDouble 噪声",
                          mf["deepwhite-screenwriting-v1.0.1.zip"]["note"])

    def test_08b_encoding_label_not_all_sig(self):
        """只有真带 BOM 的文件标 utf-8-sig；其余标 utf-8，不许全体误标。"""
        tmp, src, out = make_env(with_zip=False, with_docx=False)
        with tmp:
            self.assertEqual(run(src, out).returncode, 0)
            mf = {x["src"]: x for x in manifest(out)}
            self.assertEqual(mf["b.txt"]["enc"], "utf-8-sig")
            self.assertEqual(mf["a.md"]["enc"], "utf-8")
            self.assertEqual(mf["gbk.txt"]["enc"], "gb18030")

    def test_09_docx_extracted_with_provenance(self):
        tmp, src, out = make_env()
        with tmp:
            self.assertEqual(run(src, out).returncode, 0)
            body = all_book_text(out)
            self.assertIn("正文第一段", body)
            self.assertIn("第二段 & 符号", body)   # html.unescape 生效
            self.assertIn("〔来源〕note.docx", body)

    def test_10_check_is_idempotent(self):
        tmp, src, out = make_env()
        with tmp:
            self.assertEqual(run(src, out).returncode, 0)
            self.assertEqual(run(src, out, check=True).returncode, 0)
            self.assertEqual(run(src, out, check=True).returncode, 0)

    def test_11_tampered_product_detected(self):
        """漏报防护：改一个字节必须报 DRIFT + exit 1。"""
        tmp, src, out = make_env()
        with tmp:
            self.assertEqual(run(src, out).returncode, 0)
            book = sorted((out / "text").glob("*.md"))[0]
            orig = book.read_bytes()
            book.write_bytes(orig + b"\nTAMPER\n")
            r = run(src, out, check=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("DRIFT", r.stdout)
            book.write_bytes(orig)
            self.assertEqual(run(src, out, check=True).returncode, 0)

    def test_12_missing_manifest_line_detected(self):
        """覆盖数不符必须报 COVERAGE，不能因为产物还在就放过。"""
        tmp, src, out = make_env()
        with tmp:
            self.assertEqual(run(src, out).returncode, 0)
            mf = out / "manifest.jsonl"
            lines = mf.read_text(encoding="utf-8").splitlines()
            mf.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
            r = run(src, out, check=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("COVERAGE", r.stdout)

    def test_13_missing_source_is_exit2_not_false_green(self):
        """三态最关键一条：源盘没了 = 没查成，绝不许退化成 0。"""
        tmp, src, out = make_env()
        with tmp:
            r = run(src.parent / "NO_SUCH_DIR", out, check=True)
            self.assertEqual(r.returncode, 2)
            self.assertIn("没查成", r.stderr)
            self.assertIn("全部未执行", r.stderr)
            r2 = run(src.parent / "NO_SUCH_DIR", out)   # 清洗模式同样不许假绿
            self.assertEqual(r2.returncode, 2)

    def test_14_unreadable_text_is_a_problem(self):
        """非 UTF-8/GB18030 的「文本」必须标未洗成，不许当成正常处理。"""
        tmp, src, out = make_env(with_zip=False, with_docx=False)
        with tmp:
            (src / "bad.md").write_bytes(b"\xff\xfe\x00\x80\x81\x82\xff\xff")
            r = run(src, out, check=True)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("UNWASHED", r.stdout)
            self.assertIn("bad.md", r.stdout)

    def test_15_gitattributes_protects_corpus_eol(self):
        """G7 逐字节对拍的前提：corpus/** 必须 -text，否则 autocrlf=true 检出后假红。"""
        ga = ROOT / ".gitattributes"
        self.assertTrue(ga.is_file(), "缺少 .gitattributes")
        self.assertIn("corpus/** -text", ga.read_text(encoding="utf-8"))

    def test_16_pdf_dep_missing_is_exit2_not_drift(self):
        """r28 接手实测病：pypdf 缺失被 except 吞成 unreadable → G7 假报 DRIFT。
        修复后：依赖缺失 = 没查成 exit 2，不报对拍不一致 / 未洗成 / 覆盖数。"""
        tmp, src, out = make_env(with_zip=False, with_docx=False)
        with tmp:
            (src / "doc.pdf").write_bytes(b"%PDF-1.4 fake-for-dep-test")
            r = run_blocked_pypdf(src, out, check=True)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn("没查成", r.stderr)
            self.assertIn("pypdf", r.stderr)
            # 依赖缺失绝不能误报成语料问题（三态边界：没查成 ≠ 查出问题）
            self.assertNotIn("DRIFT", r.stdout)
            self.assertNotIn("UNWASHED", r.stdout)
            self.assertNotIn("COVERAGE", r.stdout)

    def test_17_dep_missing_rebuild_writes_nothing(self):
        """清洗模式同样不许在缺依赖时落盘：写出的产物会把 PDF 段悄悄变少。"""
        tmp, src, out = make_env(with_zip=False, with_docx=False)
        with tmp:
            (src / "doc.pdf").write_bytes(b"%PDF-1.4 fake-for-dep-test")
            r = run_blocked_pypdf(src, out)   # 清洗模式
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn("没查成", r.stderr)
            self.assertFalse((out / "manifest.jsonl").exists(),
                             "缺依赖时不得写任何产物")

    @unittest.skipUnless(HAS_PYPDF, "pypdf 不在环境里时跳过（此时真盘 G7 本就报 exit 2）")
    def test_18_broken_pdf_with_pypdf_is_unwashed(self):
        """对照：pypdf 在场时真打不开的 PDF 仍是「未洗成」exit 1——
        修复只改「依赖缺失」的归类，不碰「文件真坏」的路径。"""
        tmp, src, out = make_env(with_zip=False, with_docx=False)
        with tmp:
            (src / "doc.pdf").write_bytes(b"%PDF-1.4 fake-broken")
            r = run(src, out, check=True)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("UNWASHED", r.stdout)
            self.assertIn("doc.pdf", r.stdout)


if __name__ == "__main__":
    unittest.main()
