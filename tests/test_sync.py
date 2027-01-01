"""tools/sync_docs.py：仓库里各处显示的版本、项数、卡片和登记表是一致的；脚本改该改的，不改验证记录。

除了第一项，都在临时目录里复制一份要用的文件来试，不动仓库。
"""

import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import support  # noqa: E402

TOOL = support.REPO / "tools" / "sync_docs.py"
_spec = importlib.util.spec_from_file_location("sync_docs", str(TOOL))
sync_docs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sync_docs)
NAMES = sorted({name for name, _ in sync_docs.AUTO + sync_docs.RECORDS} | {name for _, name in sync_docs.EMBEDDED})


class Sync(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name in NAMES:
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(support.REPO / name, self.root / name)
        self.settle()

    def run_tool(self, *args, root=None):
        proc = subprocess.run([sys.executable, "-I", "-B", str(TOOL), "--root", str(root or self.root)] + list(args),
                              capture_output=True)
        self.assertEqual(proc.stderr.decode("utf-8", "replace"), "")
        return proc.returncode, proc.stdout.decode("utf-8").replace("\r\n", "\n")   # Windows 的管道里换行是 CRLF

    def read(self, name):
        return (self.root / name).read_bytes().decode("utf-8").replace("\r\n", "\n")

    def edit(self, name, old, new):
        text = self.read(name)
        self.assertIn(old, text)
        support.write_text(self.root / name, text.replace(old, new, 1))

    def settle(self, old_dates=False):
        """当作人已经照实改好了验证记录（old_dates：只改版本号和项数，忘了改日期）。这样别的测试和仓库里改没改无关。"""
        version, day = sync_docs.VERSION_LINE.search(self.read("CONSTITUTION.md")).groups()
        tests = sync_docs.locate(self.read("README.md"), *sync_docs.TESTS_ALT).group(1)
        for name, template in sync_docs.RECORDS:
            found = sync_docs.locate(self.read(name), name, template)
            slots = dict(zip(sync_docs.SLOT.findall(template), found.groups()))
            slots.update({"version": version, "tests": tests}, ran="2020-01-01" if old_dates else day)
            support.write_text(self.root / name, self.read(name).replace(found.group(0),
                                                                         sync_docs.filled(template, slots)))

    def snapshot(self):
        return {name: (self.root / name).read_bytes() for name in NAMES}

    def set_version(self, version, date):
        text = self.read("CONSTITUTION.md")
        new = sync_docs.VERSION_LINE.sub("版本：%s（%s）" % (version, date), text, count=1)
        self.assertNotEqual(new, text)
        support.write_text(self.root / "CONSTITUTION.md", new)

    def test_the_repository_is_in_sync(self):
        # 验证记录没改不拦测试：要先有一次全部通过的运行，才能照实写“全部通过”。发布工作流会拦。
        files = sync_docs.Files(support.REPO)
        sync_docs.sync(files)
        self.assertEqual(files.changed(), [], "运行 python3 -I -B tools/sync_docs.py")

    def test_a_new_version_reaches_every_display_but_no_record(self):
        records = {(name, template): sync_docs.locate(self.read(name), name, template).group(0)
                   for name, template in sync_docs.RECORDS}
        self.set_version("v9.8", "2026-12-31")
        code, out = self.run_tool()
        self.assertEqual(code, 1, out)   # 验证记录还要人改
        for name, template in sync_docs.AUTO:
            found = sync_docs.locate(self.read(name), name, template)
            for slot, value in zip(sync_docs.SLOT.findall(template), found.groups()):
                if slot in ("version", "date"):
                    with self.subTest(name=name, template=template):
                        self.assertEqual(value, {"version": "v9.8", "date": "2026-12-31"}[slot])
        for (name, template), before in records.items():
            with self.subTest(record=template):
                self.assertEqual(sync_docs.locate(self.read(name), name, template).group(0), before)
        self.assertEqual(out.count("写的是"), len(sync_docs.RECORDS), out)
        before = self.snapshot()
        self.assertEqual(self.run_tool()[0], 1)   # 再跑一遍不再改文件，仍然提醒
        self.assertEqual(self.snapshot(), before)

    def test_it_is_done_once_the_records_are_updated_by_hand(self):
        self.set_version("v9.8", "2026-12-31")
        self.run_tool()
        self.settle(old_dates=True)   # 只改版本号，日期还是上一版跑测试的那天：不算改好
        code, out = self.run_tool("--check")
        self.assertEqual((code, out.count("写的是")), (1, 4), out)
        self.settle()
        self.assertEqual(self.run_tool("--check"), (0, "都一致。\n"))

    def test_a_new_test_count_reaches_the_badges_but_no_record(self):
        code, out = self.run_tool("--tests", "987")
        self.assertEqual(code, 1, out)
        self.assertEqual(out.count("写的是"), len(sync_docs.RECORDS), out)
        self.assertIn('alt="测试 987 项"', self.read("README.md"))
        self.assertIn('aria-label="Tests 987"', self.read("docs/images/home/badge-tests-en.svg"))
        self.assertNotIn("987 项测试，", self.read("README.md"))

    def test_card_and_register_edits_reach_the_showcase(self):
        self.edit("en/CARD.md", "# AI Collaboration", "# A “quoted” \\ AI Collaboration")
        support.write_text(self.root / "en/CARD.md", self.read("en/CARD.md")[:4000])
        register = self.root / "examples/help-center/conflict-register.json"
        value = json.loads(register.read_text(encoding="utf-8"))
        value["note"] = "改过的说明"
        value["items"].append(dict(value["items"][0], id="HC-77", status="closed"))
        support.write_json(register, value)
        code, out = self.run_tool()
        self.assertEqual(code, 0, out)
        app = self.read("docs/app.js")
        line = re.search(r"^  const CARD_TEXT_EN = (.*);$", app, re.M).group(1)
        self.assertEqual(json.loads(line), self.read("en/CARD.md"))
        line = re.search(r"^  const CONFLICT_REGISTER = (.*);$", app, re.M).group(1)
        self.assertEqual(json.loads(line), value)
        size = format(len(self.read("en/CARD.md").encode("utf-8")), ",")
        self.assertIn("EN %s B" % size, app)
        self.assertIn("英文 %s B" % size, self.read("docs/index.html"))
        self.assertIn("%d 条示例条目" % len(value["items"]), app)
        self.assertIn('closed: "已关闭 closed (%d)"' % sum(i["status"] == "closed" for i in value["items"]), app)
        self.assertIn("HC-01~HC-77 示例案例", self.read("README.md"))

    def test_check_writes_nothing(self):
        self.edit("docs/images/home/badge-tests-en.svg", 'aria-label="Tests ', 'aria-label="Tests 9')
        before = self.snapshot()
        code, out = self.run_tool("--check")
        self.assertEqual(code, 1)
        self.assertIn("不一致：docs/images/home/badge-tests-en.svg", out)
        self.assertEqual(self.snapshot(), before)

    def test_any_problem_means_nothing_is_written(self):
        def reworded():
            self.edit("docs/app.js", "Checker Tests", "Tests of the checker")

        def repeated():
            support.write_text(self.root / "README.md", self.read("README.md") + "\n本仓库的中文正本为 v1.0，\n")

        def big_card():
            support.write_text(self.root / "CARD.md", self.read("CARD.md") + "x" * 5000)

        def missing():
            (self.root / "docs/images/cover.svg").unlink()

        def broken_register():
            support.write_text(self.root / "examples/help-center/conflict-register.json", "{")

        def lone_surrogate():
            self.edit("examples/help-center/conflict-register.json", '"note": "', '"note": "\\ud83d')

        def long_version():
            self.set_version("v10.10.10", "2026-12-31")

        for spoil in (reworded, repeated, big_card, missing, broken_register, lone_surrogate, long_version):
            with self.subTest(spoil=spoil.__name__):
                self.setUp()
                self.set_version("v9.8", "2026-12-31")
                spoil()
                before = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
                code, out = self.run_tool()
                self.assertEqual(code, 1, out)
                self.assertIn("一个文件也没写", out)
                self.assertEqual({path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}, before)

    def test_the_release_gate_wants_the_right_version(self):
        version = sync_docs.VERSION_LINE.search(self.read("CONSTITUTION.md")).group(1)
        self.assertEqual(self.run_tool("--check", "--expect-version", version)[0], 0)
        code, out = self.run_tool("--check", "--expect-version", "v9.8")
        self.assertEqual(code, 1)
        self.assertIn("不是 v9.8", out)

    def test_impossible_or_future_run_dates_are_refused(self):
        day = sync_docs.VERSION_LINE.search(self.read("CONSTITUTION.md")).group(2)
        for wrong in ("2026-02-30", "9999-01-01"):
            with self.subTest(wrong=wrong):
                self.settle()
                self.edit("README.md", "项测试，%s 在" % day, "项测试，%s 在" % wrong)
                self.assertEqual(self.run_tool("--check")[0], 1)
                self.edit("README.md", "项测试，%s 在" % wrong, "项测试，%s 在" % day)

    def test_bad_usage_exits_two(self):
        for value in ("0", "-3", "abc"):
            proc = subprocess.run([sys.executable, "-I", "-B", str(TOOL), "--root", str(self.root), "--tests=" + value],
                                  capture_output=True)
            self.assertEqual(proc.returncode, 2, value)


class ExampleIsMadeUp(unittest.TestCase):
    def test_the_example_is_not_called_real(self):
        # 帮助中心的例子是编的（登记表的 note 写着），首页和展示页不能说成真实案例。
        for name in ("README.md", "README.en.md", "docs/index.html", "docs/app.js", "examples/README.md",
                     "en/examples/README.md"):
            text = (support.REPO / name).read_text(encoding="utf-8")
            with self.subTest(name=name):
                self.assertIsNone(re.search(r"真实(案例|条目)|\breal (worked|help-center|items|entries|cases)",
                                            text, re.I))
        for name, times, needle in (("README.md", 1, "都是编的"), ("README.en.md", 1, "made-up"),
                                    ("docs/index.html", 1, "都是为这个例子编的。直接"), ("docs/app.js", 1, "编的。直接"),
                                    ("docs/app.js", 1, "made up for this example")):
            with self.subTest(name=name, needle=needle):
                self.assertEqual((support.REPO / name).read_text(encoding="utf-8").count(needle), times)


if __name__ == "__main__":
    unittest.main()
