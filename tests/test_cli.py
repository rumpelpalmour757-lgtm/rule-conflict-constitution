"""命令行：帮助文字、用法错误的退出码、只用标准库。"""

import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import support  # noqa: E402
from support import run  # noqa: E402


class CommandLine(unittest.TestCase):
    def test_help_runs_under_isolated_mode_and_says_what_it_cannot_judge(self):
        code, out, err = run("--help")
        self.assertEqual(code, 0, err[-300:])
        for word in ("check", "list", "collide", "conflict-register/1", "退出码", support.MARKER, support.MARKER_EN,
                     "委托人还没定的（pending）都不算现行规则"):
            self.assertIn(word, out)
        self.assertIn("判断不了", out)
        for command in ("check", "list", "collide"):
            code, out, err = run(command, "--help")
            self.assertEqual(code, 0, (command, err[-300:]))

    def test_usage_errors_exit_2_without_a_traceback(self):
        for args in ((), ("frobnicate",), ("check",), ("collide", "--register", "x.json", "词")):
            with self.subTest(args=args):
                code, out, err = run(*args)
                self.assertEqual(code, 2)
                self.assertNotIn("Traceback", err)

    @unittest.skipIf(support.WINDOWS, "Windows 的命令行参数是 Unicode，传不了不能按 UTF-8 解的字节")
    def test_arguments_that_are_not_utf8_do_not_crash(self):
        # 命令行参数里有不能按 UTF-8 解的字节（比如终端用的是别的编码）：要查的词按用法错误退出 2，
        # 登记表路径照常报“找不到”，都不出错误堆栈。
        base = [sys.executable, "-I", "-B", str(support.SCRIPT)]
        with tempfile.TemporaryDirectory() as tmp:
            register = support.make_project(tmp)
            word = subprocess.run([os.fsencode(a) for a in base + ["collide", "--register", str(register),
                                                                    "--texts-root", tmp]] + [b"\xff\xfe"],
                                  capture_output=True)
            self.assertEqual(word.returncode, 2)
            self.assertNotIn(b"Traceback", word.stderr)
            path = subprocess.run([os.fsencode(a) for a in base + ["check"]] + [os.fsencode(tmp) + b"/\xff.json"],
                                  capture_output=True)
        self.assertEqual(path.returncode, 1)
        self.assertNotIn(b"Traceback", path.stderr)
        self.assertIn("找不到登记表", json.loads(path.stdout.decode("utf-8"))["problems"][0])

    @unittest.skipIf(support.WINDOWS, "Windows 上管道提前关掉时报的错不一样，没有核过")
    def test_a_closed_pipe_ends_quietly(self):
        with tempfile.TemporaryDirectory() as tmp:
            register = support.make_project(tmp)
            for args in (["list", str(register), "--status", "all"], ["check", str(register)],
                         ["check", "--help"]):
                with self.subTest(args=args[0]):
                    reader, writer = os.pipe()
                    os.close(reader)
                    done = subprocess.run([sys.executable, "-I", "-B", str(support.SCRIPT)] + args,
                                          stdout=writer, stderr=subprocess.PIPE)
                    os.close(writer)
                    self.assertEqual((done.returncode, done.stderr), (1, b""))

    def test_no_standard_output_is_not_an_error(self):
        # pythonw 运行，或者标准输出被关掉时，sys.stdout 是 None。
        with tempfile.TemporaryDirectory() as tmp:
            register = support.make_project(tmp)
            code = ("import runpy, sys; sys.stdout = None; sys.argv = sys.argv[1:]; "
                    "runpy.run_path(sys.argv[0], run_name='__main__')")
            done = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(support.SCRIPT), "list", str(register)],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual((done.returncode, done.stderr), (0, b""))

    def test_only_the_standard_library_is_imported(self):
        tree = ast.parse(support.SCRIPT.read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                names.add(node.module.split(".")[0])
        allowed = {"argparse", "codecs", "datetime", "difflib", "hashlib", "json", "math", "os", "pathlib", "re",
                   "stat", "sys"}
        self.assertLessEqual(names, allowed, names - allowed)

    def test_the_wording_is_the_general_one(self):
        # 通用版不用写小说时的叫法。
        files = [support.SCRIPT, support.TEMPLATE] + sorted(p for p in support.EXAMPLES.rglob("*") if p.is_file())
        for path in files:
            text = path.read_text(encoding="utf-8")
            for word in ("小说", "作者", "工坊", "正文", "章节"):
                self.assertNotIn(word, text, (path.name, word))


if __name__ == "__main__":
    unittest.main()
