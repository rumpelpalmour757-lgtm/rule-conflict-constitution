"""expires 与 --as-of：临时规则期限校验、警告与核对单显示。

没给 --as-of 时脚本按运行这一天核。测试不靠真实日期：要么写明 --as-of，要么把“今天”传进 main() / check()。
"""

import contextlib
import datetime
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import support  # noqa: E402
from support import run  # noqa: E402


def load_script():
    """把脚本当模块载入（不写 __pycache__），好直接调 main() 和 check()，把“今天”传进去。"""
    before = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("conflict_register_under_test", str(support.SCRIPT))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = before
    return module


SCRIPT = load_script()


def run_on(today, *args):
    """在本进程里跑 main()，把 today（YYYY-MM-DD）当作运行这一天；返回 (退出码, 标准输出)。"""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = SCRIPT.main([str(a) for a in args], today=datetime.date.fromisoformat(today))
    return code, out.getvalue()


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
        self.assertEqual(res["sources"]["reference_date"], "2026-12-03")
        self.assertEqual(res["sources"]["reference_date_from"], "as_of")
        self.assertEqual(res["sources"]["in_force"], 3)
        self.assertFalse(any("临时期限" in w for w in res["warnings"]), res["warnings"])

    def test_expired_source_cited_beside_a_live_one_warns_and_stays_ok(self):
        # T-01 引了 metrics-v3（现行）和 layout（已过期）：还有现行的来源可依，只提醒，退出码 0。
        self.register["sources"][2]["expires"] = "2026-11-30"
        self.write_reg()
        code, out, err = run("check", self.register_path, "--texts-root", self.dir, "--as-of", "2026-12-03")
        self.assertEqual(code, 0, (out, err))
        res = json.loads(out)
        self.assertEqual(res["status"], "OK")
        self.assertEqual(res["problems"], [])
        self.assertEqual(res["sources"]["expired"], ["layout"])
        self.assertTrue(any("来源 layout 已过临时期限" in w and "2026-11-30" in w and "核对基准日 2026-12-03" in w
                            for w in res["warnings"]), res["warnings"])
        self.assertTrue(any("条目 T-01 是 open，引用的来源 layout 已过临时期限" in w for w in res["warnings"]),
                        res["warnings"])

    def test_open_item_relying_only_on_expired_rules_fails(self):
        # 宪法第一节、第六节：过了期限的临时规则不算现行规则。open 条目引的规则来源全过期了，和只引被取代的来源一样算问题。
        self.register["sources"][2]["expires"] = "2026-11-30"
        for side in self.register["items"][0]["sides"]:
            side.update(source="layout", where="第一条", quote="金额保留整数")
        self.write_reg()
        code, out, err = run("check", self.register_path, "--texts-root", self.dir, "--as-of", "2026-12-03")
        self.assertEqual(code, 1, (out, err))
        res = json.loads(out)
        self.assertEqual(res["status"], "FAIL")
        self.assertEqual(len(res["problems"]), 1, res["problems"])
        self.assertIn("条目 T-01 是 open，但引的规则来源里没有现行的（layout 已过临时期限）", res["problems"][0])
        # 期限当天还算现行：同一张表按 2026-11-30 核，没有问题。
        code, out, err = run("check", self.register_path, "--texts-root", self.dir, "--as-of", "2026-11-30")
        self.assertEqual(code, 0, (out, err))
        self.assertEqual(json.loads(out)["sources"]["expired"], [])

    def test_open_item_citing_expired_and_superseded_sources_only_fails(self):
        self.register["sources"][2]["expires"] = "2026-11-30"
        self.register["items"][0]["sides"][0].update(source="metrics-v2", where="第一条", quote="最近 7 天内登录过的用户")
        self.write_reg()
        code, out, err = run("check", self.register_path, "--texts-root", self.dir, "--as-of", "2026-12-03")
        self.assertEqual(code, 1, (out, err))
        self.assertTrue(any("没有现行的（layout 已过临时期限）" in p for p in json.loads(out)["problems"]), out)
        # 另一边换成委托人还没定的来源（pending）：没定的不算现行规则，照样算问题。
        self.register["sources"].append({"id": "draft", "title": "排版规范草稿", "version": "草稿",
                                         "date": "2026-11-20", "status": "pending"})
        self.register["items"][0]["sides"][0].update(source="draft", where="第一条", quote="金额保留一位小数")
        self.write_reg()
        code, out, err = run("check", self.register_path, "--texts-root", self.dir, "--as-of", "2026-12-03")
        self.assertEqual(code, 1, (out, err))
        res = json.loads(out)
        self.assertEqual(res["sources"]["pending"], 1)
        self.assertEqual(len(res["problems"]), 1, res["problems"])
        self.assertIn("条目 T-01 是 open，但引的规则来源里没有现行的（layout 已过临时期限）", res["problems"][0])
        # 没过期时（按 2026-11-30 核），现行来源对没定的来源是正常的待定条目。
        code, out, err = run("check", self.register_path, "--texts-root", self.dir, "--as-of", "2026-11-30")
        self.assertEqual(code, 0, (out, err))

    def test_expired_source_is_not_counted_as_in_force(self):
        # sources.in_force 只数现行的；status 写着 in_force 但已过期的列在 expired，不数进 in_force。
        self.register["sources"][2]["expires"] = "2026-01-01"
        self.write_reg()
        code, out, err = run("check", self.register_path, "--texts-root", self.dir, "--as-of", "2026-12-03")
        self.assertEqual(code, 0, (out, err))
        res = json.loads(out)
        self.assertEqual(res["sources"]["expired"], ["layout"])
        self.assertEqual(res["sources"]["in_force"], 2)
        code, out, err = run("check", self.register_path, "--texts-root", self.dir, "--as-of", "2025-12-03")
        self.assertEqual(json.loads(out)["sources"]["in_force"], 3)

    def test_without_as_of_expiry_is_judged_against_the_day_of_the_run(self):
        # 登记表的 updated 比 expires 早，三周没人动过：不加 --as-of 也要按运行这一天查出过期，并写明按哪一天核的。
        self.register["updated"] = "2026-11-01"
        self.register["sources"][2]["expires"] = "2026-11-10"
        self.write_reg()
        code, out = run_on("2026-12-03", "check", self.register_path, "--texts-root", self.dir)
        self.assertEqual(code, 0, out)
        res = json.loads(out)
        self.assertEqual(res["sources"]["expired"], ["layout"])
        self.assertEqual(res["sources"]["reference_date"], "2026-12-03")
        self.assertEqual(res["sources"]["reference_date_from"], "today")
        self.assertNotIn("as_of", res["sources"])
        self.assertTrue(any("来源 layout 已过临时期限" in w and "核对基准日 2026-12-03" in w for w in res["warnings"]),
                        res["warnings"])
        # 运行这一天还在期限内（含期限当天）：不算过期，和 updated 写的是哪天无关。
        for today in ("2026-11-05", "2026-11-10"):
            with self.subTest(today=today):
                self.register["updated"] = "2026-12-31"
                self.write_reg()
                code, out = run_on(today, "check", self.register_path, "--texts-root", self.dir)
                res = json.loads(out)
                self.assertEqual(res["sources"]["expired"], [])
                self.assertEqual(res["sources"]["reference_date"], today)
                self.assertEqual(res["sources"]["reference_date_from"], "today")

    def test_as_of_overrides_the_day_of_the_run(self):
        self.register["sources"][2]["expires"] = "2026-11-10"
        self.write_reg()
        code, out = run_on("2026-12-03", "check", self.register_path, "--as-of", "2026-11-01")
        res = json.loads(out)
        self.assertEqual(res["sources"]["expired"], [])
        self.assertEqual(res["sources"]["as_of"], "2026-11-01")
        self.assertEqual(res["sources"]["reference_date"], "2026-11-01")
        self.assertEqual(res["sources"]["reference_date_from"], "as_of")
        code, out = run_on("2026-11-01", "check", self.register_path, "--as-of", "2026-12-03")
        res = json.loads(out)
        self.assertEqual(res["sources"]["expired"], ["layout"])
        self.assertEqual(res["sources"]["reference_date_from"], "as_of")

    def test_non_iso_updated_does_not_affect_the_expiry_check(self):
        # updated 程序只核非空，不参与期限核对：写成别的样子，照样按运行这一天（或 --as-of）核。
        for updated in ("2026年12月3日", "9999/12/31", "2026-12-3"):
            with self.subTest(updated=updated):
                self.register["updated"] = updated
                self.register["sources"][2]["expires"] = "2026-01-01"
                self.write_reg()
                code, out = run_on("2026-12-03", "check", self.register_path, "--texts-root", self.dir)
                self.assertEqual(code, 0, out)
                res = json.loads(out)
                self.assertEqual(res["sources"]["expired"], ["layout"])
                self.assertEqual(res["sources"]["reference_date"], "2026-12-03")
                code, out = run_on("2025-12-03", "check", self.register_path, "--texts-root", self.dir)
                self.assertEqual(json.loads(out)["sources"]["expired"], [])

    def test_real_clock_is_used_when_nothing_is_injected(self):
        # 真跑一次命令行、不给 --as-of：基准日就是本机今天。只比“今天”，不比过期结果，跨午夜也不会错。
        self.register["sources"][2]["expires"] = "2026-12-31"
        self.write_reg()
        before = datetime.date.today().isoformat()
        code, out, err = run("check", self.register_path, "--texts-root", self.dir)
        after = datetime.date.today().isoformat()
        self.assertEqual(code, 0, err)
        res = json.loads(out)
        self.assertIn(res["sources"]["reference_date"], (before, after))
        self.assertEqual(res["sources"]["reference_date_from"], "today")

    def test_register_without_expires_does_not_look_at_the_date(self):
        # 没有 expires、也没给 --as-of：不核期限，输出里没有日期，哪天跑都一样（和 v1.0 的输出一样）。
        outputs = set()
        for today in ("2020-01-01", "2026-12-03", "2099-12-31"):
            code, out = run_on(today, "check", self.register_path, "--texts-root", self.dir)
            self.assertEqual(code, 0, out)
            outputs.add(out)
            sources = json.loads(out)["sources"]
            for key in ("expired", "reference_date", "reference_date_from", "as_of"):
                self.assertNotIn(key, sources)
        self.assertEqual(len(outputs), 1)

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

    def test_pending_and_external_sources_with_expires(self):
        # 只有 in_force 的来源才算过期：pending 的写了过去的 expires 不列；外部依据（external）是 in_force 的照列。
        self.register["sources"][2]["status"] = "pending"
        self.register["sources"][2]["expires"] = "2026-01-01"
        self.register["sources"][3]["expires"] = "2026-01-01"
        self.write_reg()
        code, out, err = run("check", self.register_path, "--texts-root", self.dir, "--as-of", "2026-12-03")
        self.assertEqual(code, 0, err)
        res = json.loads(out)
        self.assertEqual(res["sources"]["expired"], ["finance"])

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

    def test_check_function_rejects_a_bad_as_of_without_raising(self):
        # 命令行在进 check() 之前就拦了不合格的 --as-of；直接调用 check() 的也要拦住，不能拿它去和 expires 比。
        self.register["sources"][2]["expires"] = "2026-01-01"
        self.write_reg()
        for bad in ("9999", "2026-02-30", "today", "", 20261203):
            with self.subTest(bad=bad):
                res = SCRIPT.check(self.register_path, as_of=bad)
                self.assertEqual(res["status"], "FAIL")
                self.assertTrue(any("--as-of" in p for p in res["problems"]), res["problems"])
                self.assertEqual(res["sources"], {})
        good = SCRIPT.check(self.register_path, as_of="2026-12-03")
        self.assertEqual(good["status"], "OK")
        self.assertEqual(good["sources"]["expired"], ["layout"])
        injected = SCRIPT.check(self.register_path, today=datetime.date(2025, 6, 1))
        self.assertEqual(injected["sources"]["expired"], [])
        self.assertEqual(injected["sources"]["reference_date"], "2025-06-01")

    def test_ai_decision_dated_after_the_cited_rule_expired_gets_a_warning(self):
        # 宪法第六节：过了期限的临时规则不再算现行规则。AI 在期限之后还引着它定的条目，点出来请人复核。
        self.register["sources"][0]["expires"] = "2026-10-15"
        self.write_reg()
        code, out, err = run("check", self.register_path, "--texts-root", self.dir, "--as-of", "2026-10-01")
        self.assertEqual(code, 0, (out, err))
        res = json.loads(out)
        self.assertEqual(res["status"], "OK")
        late = [w for w in res["warnings"] if "决定日期" in w]
        self.assertEqual(len(late), 1, res["warnings"])
        self.assertIn("条目 T-02 的决定日期（2026-11-01）晚于它引用的来源 metrics-v3 的临时期限（2026-10-15）", late[0])
        # 期限当天或之前定的不提醒；委托人定的也不提醒。
        self.register["sources"][0]["expires"] = "2026-11-01"
        self.write_reg()
        code, out, err = run("check", self.register_path, "--texts-root", self.dir, "--as-of", "2026-10-01")
        self.assertFalse(any("决定日期" in w for w in json.loads(out)["warnings"]), out)
        self.register["sources"][0]["expires"] = "2026-10-15"
        self.register["items"][1]["decided_by"] = {"who": "principal", "when": "2026-11-01", "words": "摘要不动。",
                                                   "source": "委托人 2026-11-01 的邮件"}
        self.write_reg()
        code, out, err = run("check", self.register_path, "--texts-root", self.dir, "--as-of", "2026-10-01")
        self.assertEqual(code, 0, err)
        self.assertFalse(any("决定日期" in w for w in json.loads(out)["warnings"]), out)
        # 关掉的条目（closed）不提醒：规则过期了，AI 把引它的条目关掉，正是 check 让做的事。
        self.register["sources"][3]["expires"] = "2026-10-15"
        self.register["items"][3]["decided_by"] = {"who": "ai", "when": "2026-11-01", "rule_applied": 1}
        self.write_reg()
        code, out, err = run("check", self.register_path, "--texts-root", self.dir, "--as-of", "2026-10-01")
        self.assertEqual(code, 0, (out, err))
        res = json.loads(out)
        self.assertEqual(res["problems"], [])
        self.assertFalse(any("决定日期" in w for w in res["warnings"]), res["warnings"])

    def test_list_markdown_shows_expires_annotation(self):
        self.register["sources"][2]["expires"] = "2026-11-30"
        self.register["items"][0]["sides"][1]["source"] = "layout"
        self.write_reg()
        code, out, err = run("list", self.register_path, "--status", "open", "--markdown")
        self.assertEqual(code, 0, err)
        self.assertIn("（临时期限至 2026-11-30）", out)


if __name__ == "__main__":
    unittest.main()
