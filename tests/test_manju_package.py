"""Guard read-only package validation and real source snapshot consistency."""
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / '专家团/manju-storyboard-studio'
SPEC = importlib.util.spec_from_file_location('manju_pack_check', PKG / 'scripts/pack_check.py')
PACK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PACK)


class ManjuPackageTest(unittest.TestCase):
    def test_source_package_matches_library(self):
        code, errors, notes = PACK.check(PKG, ROOT)
        self.assertEqual((code, errors), (0, []), notes)

    def test_check_never_creates_missing_legacy_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / 'package'
            shutil.copytree(PKG, target, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            settings = target / 'settings.json'
            if settings.exists():
                settings.unlink()
            before = PACK.snapshot(target)
            code, errors, notes = PACK.check(target, ROOT)
            self.assertEqual(code, 0, errors)
            self.assertFalse(settings.exists())
            self.assertEqual(before, PACK.snapshot(target))

    def test_wrong_identity_cannot_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            (target / '.codebuddy-plugin').mkdir()
            (target / '.codebuddy-plugin/plugin.json').write_text(json.dumps({'name': 'another-expert'}), encoding='utf-8')
            code, errors, _ = PACK.check(target, ROOT)
            self.assertEqual(code, 2)
            self.assertIn('unexpected expert identity', ' '.join(errors))


if __name__ == '__main__':
    unittest.main()
