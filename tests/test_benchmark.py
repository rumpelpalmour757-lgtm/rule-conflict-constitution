"""bench/benchmark.py 的测试：造的输入要合格，代码量数得对，输出变了要认得出来。不量快慢。"""

import contextlib
import copy
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import support

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("benchmark", str(ROOT / "bench" / "benchmark.py"))
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)


class Benchmark(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_every_scenario_measures_a_clean_run(self):
        """拿不合格的登记表量，量的是报错那条路。"""
        module = bench.load(bench.DEFAULT_SCRIPT)
        for name, (make, _, _, _, call) in bench.SCENARIOS.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                result = call(module, make(folder, 20), folder)
                if isinstance(result, dict):
                    self.assertEqual(result.get("problems", []), [])
                    self.assertNotEqual(result.get("complete"), False)
                if name.startswith("collide"):
                    self.assertTrue(any(result["words"].values()))
                    self.assertFalse(all(result["words"].values()))

    def test_code_size_counts_only_effective_lines(self):
        path = support.write_text(self.dir / "a.py", '"""说明\n第二行"""\n\n# 注释\nX = (1,\n     2)\n\n'
                                  'def f(a):\n    """说明"""\n    # 注释\n    if a and X or 1:\n'
                                  '        return [b for b in a]\n    return """两\n行"""\n')
        size = bench.code_size(path)
        self.assertEqual((size["有效行"], size["函数"], size["分支"]), (7, 1, 4))

    def test_compare_refuses_a_changed_output(self):
        result = json.loads((ROOT / "bench" / "baseline.json").read_text(encoding="utf-8"))

        def compare(change):
            after = copy.deepcopy(result)
            change(after)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = bench.compare(result, after)
            return code, out.getvalue()
        self.assertEqual(compare(lambda after: None)[0], 0)
        code, out = compare(lambda after: after["scenarios"]["check 长链"].update(digest="0"))
        self.assertEqual(code, 1)
        self.assertIn("不能直接比：check 长链", out)
        self.assertEqual(compare(lambda after: after.update(python="2.7"))[0], 1)
        self.assertEqual(compare(lambda after: after.update(benchmark_sha256="0"))[0], 1)


if __name__ == "__main__":
    unittest.main()
