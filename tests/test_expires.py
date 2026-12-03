"""expires 与 --as-of：临时规则期限校验、警告与核对单显示。"""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import support  # noqa: E402
from support import run  # noqa: E402


class ExpiresTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.register_path = support.make_project(self.dir)
        self.register = json.loads(self.register_path.read_text(encoding="utf-8"))

    def tearDown(self):
        self._tmp.cleanup()

    def write_reg(self, data=None):
        support.write_json(self.register_path, data or self.register)

    def test_valid_future_expires_has_no_warning_and_lists_empty_expired(self):
        self.register["sources"][2]["expires"] = "2026-12-31"
        self.write_reg()
        code, out, err = run("check", self.register_path, "--texts-root", self.dir, "--as-of", "2026-12-03")
        self.assertEqual(code, 0, err)
        res = json.loads(out)
        self.assertEqual(res["status"], "OK")
        self.assertEqual(res["sources"]["expired"], [])
        self.assertEqual(res["sources"]["as_of"], "2026-12-03")
        self.assertFalse(any("临时期限" in w for w in res["warnings"]), res["warnings"])

    def test_expired_in_force_source_warns_using_as_of_and_open_item(self):
        self.register["sources"][2]["expires"] = "2026-11-30"
        self.register["items"][0]["sides"][1]["source"] = "layout"
        self.write_reg()
        code, out, err = run("check", self.register_path, "--texts-root", self.dir, "--as-of", "2026-12-03")
        self.assertEqual(code, 0, err)
        res = json.loads(out)
        self.assertEqual(res["status"], "OK")
        self.assertEqual(res["sources"]["expired"], ["layout"])
        self.assertTrue(any("来源 layout 已过临时期限" in w and "2026-11-30" in w for w in res["warnings"]), res["warnings"])
        self.assertTrue(any("条目 T-01 是 open，引用的来源 layout 已过临时期限" in w for w in res["warnings"]), res["warnings"])

    def test_expired_falls_back_to_updated_date_when_as_of_omitted(self):
        self.register["updated"] = "2026-12-03"
        self.register["sources"][2]["expires"] = "2026-12-01"
        self.write_reg()
        code, out, err = run("check", self.register_path, "--texts-root", self.dir)
        self.assertEqual(code, 0, err)
        res = json.loads(out)
        self.assertEqual(res["sources"]["expired"], ["layout"])
        self.assertNotIn("as_of", res["sources"])

    def test_exact_expiry_day_is_not_yet_expired(self):
        self.register["sources"][2]["expires"] = "2026-12-03"
        self.write_reg()
        code, out, err = run("check", self.register_path, "--as-of", "2026-12-03")
        self.assertEqual(code, 0, err)
        res = json.loads(out)
        self.assertEqual(res["sources"]["expired"], [])

    def test_superseded_source_with_past_expires_is_not_flagged(self):
        self.register["sources"][1]["expires"] = "2026-01-01"
        self.write_reg()
        code, out, err = run("check", self.register_path, "--as-of", "2026-12-03")
        self.assertEqual(code, 0, err)
        res = json.loads(out)
        self.assertEqual(res["sources"]["expired"], [])

    def test_invalid_expires_format_fails_check(self):
        for bad in ("2026-2-1", "2026-02-30", "next week", 20261203, True):
            with self.subTest(bad=bad):
                self.register["sources"][2]["expires"] = bad
                self.write_reg()
                code, out, err = run("check", self.register_path)
                self.assertEqual(code, 1, out)
                res = json.loads(out)
                self.assertEqual(res["status"], "FAIL")
                self.assertTrue(any("expires" in p for p in res["problems"]), res["problems"])

    def test_invalid_as_of_cli_exits_2_without_traceback(self):
        for bad in ("2026-2-3", "2026-02-29", "today", ""):
            with self.subTest(bad=bad):
                code, out, err = run("check", self.register_path, "--as-of", bad)
                self.assertEqual(code, 2, (out, err))
                self.assertNotIn("Traceback", err)

    def test_list_markdown_shows_expires_annotation(self):
        self.register["sources"][2]["expires"] = "2026-11-30"
        self.register["items"][0]["sides"][1]["source"] = "layout"
        self.write_reg()
        code, out, err = run("list", self.register_path, "--status", "open", "--markdown")
        self.assertEqual(code, 0, err)
        self.assertIn("（临时期限至 2026-11-30）", out)


if __name__ == "__main__":
    unittest.main()
