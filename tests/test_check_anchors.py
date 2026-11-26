# -*- coding: utf-8 -*-
"""tools/check_anchors.py 的守线测试：干净放行、锚点被改报红、源漂移默认警告/--strict 报红、清单缺失返回 2。"""
import json, os, shutil, subprocess, sys, tempfile, unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(REPO, 'tools', 'check_anchors.py')
FIX = os.path.join(REPO, 'tests', 'fixtures', 'scoring_anchors')


class CheckAnchorsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='anchors_')
        dst = os.path.join(self.tmp, 'tests', 'fixtures', 'scoring_anchors')
        shutil.copytree(FIX, dst)
        man = json.load(open(os.path.join(dst, 'manifest.json'), encoding='utf-8'))
        # 只保留两条，并放两个假源，避免依赖本机专家团目录
        keep = man['anchors'][:2]
        for a in keep:
            rel = 'src/' + a['file']
            os.makedirs(os.path.join(self.tmp, 'src'), exist_ok=True)
            shutil.copyfile(os.path.join(dst, a['file']), os.path.join(self.tmp, rel))
            a['source'] = rel
            a['source_kind'] = 'file'
            import hashlib
            a['source_sha256'] = hashlib.sha256(open(os.path.join(self.tmp, rel), 'rb').read()).hexdigest()
        man['anchors'] = keep
        json.dump(man, open(os.path.join(dst, 'manifest.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        self.dst = dst
        self.man_path = os.path.join(dst, 'manifest.json')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_tool(self, strict=False):
        cmd = [sys.executable, TOOL, '--root', self.tmp] + (['--strict'] if strict else [])
        # 工具自己 force_utf8_stdout()，父进程必须按 UTF-8 解，否则 GBK 控制台下 out 变 None
        p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        return p.returncode, p.stdout

    def test_clean_passes(self):
        rc, out = self.run_tool()
        self.assertEqual(rc, 0, out)
        self.assertIn('锚点集 2 段', out)

    def test_tampered_anchor_fails(self):
        man = json.load(open(self.man_path, encoding='utf-8'))
        with open(os.path.join(self.dst, man['anchors'][0]['file']), 'a', encoding='utf-8') as f:
            f.write('改动一行\n')
        rc, out = self.run_tool()
        self.assertEqual(rc, 1, out)
        self.assertIn('ANCHOR-TAMPERED', out)

    def test_source_drift_warns_by_default(self):
        man = json.load(open(self.man_path, encoding='utf-8'))
        man['anchors'][0]['source_sha256'] = '0' * 64
        json.dump(man, open(self.man_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        rc, out = self.run_tool()
        self.assertEqual(rc, 0, out)
        self.assertIn('SOURCE-DRIFT', out)
        self.assertIn('源漂移仅提示', out)

    def test_source_drift_fails_in_strict(self):
        man = json.load(open(self.man_path, encoding='utf-8'))
        man['anchors'][0]['source_sha256'] = '0' * 64
        json.dump(man, open(self.man_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        rc, out = self.run_tool(strict=True)
        self.assertEqual(rc, 1, out)
        self.assertIn('SOURCE-DRIFT', out)

    def test_missing_manifest_returns_2(self):
        os.remove(self.man_path)
        rc, out = self.run_tool()
        self.assertEqual(rc, 2, out)


if __name__ == '__main__':
    unittest.main()
