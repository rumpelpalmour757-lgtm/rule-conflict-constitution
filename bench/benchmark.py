#!/usr/bin/env python3
"""conflict_register.py 的基准测试：只用标准库。

  python3 -I -B bench/benchmark.py [--sizes 100,1000,10000] [--repeat 21] [--script PATH]

在临时目录里造一张合成的登记表：N 份规则文件（一半过了临时期限，四分之一被取代）、N 条条目
（每条两边：一边引规则，一边引成果的某一行）、N/10 份成果（每份 200 行）。
对 check（带 --texts-root 和 --as-of）、list --markdown、collide 各量 repeat 次，报 P50 和 P99（毫秒）。
另外量一次真实的命令行：起子进程跑 examples/help-center 的 check，包括 Python 启动的时间。
--script 可以指向别的版本的脚本（比如 git show main:scripts/conflict_register.py 存下来的），好比较前后；
新旧要交替着各跑几轮再比，机器忙闲会让同一份脚本差出一成以上。v1.0 的脚本没有 --as-of，量不了。
"""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
DEFAULT_SCRIPT = HERE.parent / "scripts" / "conflict_register.py"


def load(script):
    spec = importlib.util.spec_from_file_location("conflict_register_under_test", str(script))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(folder, n):
    folder = Path(folder)
    (folder / "rules").mkdir(parents=True)
    (folder / "texts").mkdir()
    sources = []
    for i in range(n):
        body = "".join("第 %d 条：规则 %d 的第 %d 句话。\n" % (k, i, k) for k in range(20))
        (folder / "rules" / ("r%d.md" % i)).write_bytes(body.encode("utf-8"))
        entry = {"id": "r%d" % i, "title": "规则 %d" % i, "version": "1", "date": "2026-01-01",
                 "file": "rules/r%d.md" % i, "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()}
        if i % 4 == 3:
            entry.update(status="superseded", superseded_by="r%d" % (i - 1))
        else:
            entry["status"] = "in_force"
            if i % 2 == 0:
                entry["expires"] = "2026-06-01"   # 按 --as-of 2026-12-01 算，已过期
        sources.append(entry)
    n_texts = max(1, n // 10)
    texts = {}
    for t in range(n_texts):
        lines = "".join("成果 %d 第 %d 行：活跃用户 %d 人。\n" % (t, k + 1, k) for k in range(200))
        (folder / "texts" / ("t%d.md" % t)).write_bytes(lines.encode("utf-8"))
        texts["t%d" % t] = "texts/t%d.md" % t
    items = []
    for i in range(n):
        t, line = i % n_texts, i % 200 + 1
        items.append({"id": "C-%d" % i, "kind": "mismatch", "title": "条目 %d" % i,
                      "sides": [{"source": "r%d" % ((i // 2) * 2 + 1 if (i // 2) * 2 + 1 < n else 1),
                                 "where": "第 3 条", "quote": "第 3 句话", "strength": "must"},
                                {"text": "t%d" % t, "line": line, "quote": "第 %d 行" % line}],
                      "status": "open", "ask": "怎么办？", "meanwhile": "先不动。"})
    register = {"schema": "conflict-register/1", "project": "基准", "updated": "2026-12-01",
                "sources": sources, "texts": texts, "items": items}
    path = folder / "register.json"
    path.write_bytes(json.dumps(register, ensure_ascii=False).encode("utf-8"))
    return path


def percentiles(func, repeat):
    times = []
    for _ in range(repeat):
        start = time.perf_counter()
        func()
        times.append((time.perf_counter() - start) * 1000)
    times.sort()
    p99 = times[min(len(times) - 1, int(round(0.99 * (len(times) - 1))))]
    return {"p50": round(statistics.median(times), 3), "p99": round(p99, 3)}


def cli(script, repeat):
    example = HERE.parent / "examples" / "help-center"
    command = [sys.executable, "-I", "-B", str(script), "check", str(example / "conflict-register.json"),
               "--texts-root", str(example), "--as-of", "2026-12-01"]
    return percentiles(lambda: subprocess.run(command, capture_output=True, check=True), repeat)


def main():
    if hasattr(sys.stdout, "reconfigure"):   # 输出重定向到非中文编码的管道或文件时也写得出来
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--sizes", default="100,1000,10000")
    parser.add_argument("--repeat", type=int, default=21)
    parser.add_argument("--script", default=str(DEFAULT_SCRIPT))
    args = parser.parse_args()
    module = load(args.script)
    rows = [{"n": "cli-example", "check": cli(args.script, args.repeat)}]
    print("命令行跑 examples/help-center：P50 %.1f ms，P99 %.1f ms" % (rows[0]["check"]["p50"], rows[0]["check"]["p99"]),
          flush=True)
    for n in (int(s) for s in args.sizes.split(",")):
        with tempfile.TemporaryDirectory() as tmp:
            path = build(tmp, n)
            root = str(Path(tmp))
            result = module.check(path, root, as_of="2026-12-01")
            assert result["counts"]["open"] == n, result["problems"][:3]
            row = {"n": n,
                   "check": percentiles(lambda: module.check(path, root, as_of="2026-12-01"), args.repeat),
                   "list": percentiles(lambda: module.listing(path, "all", True), args.repeat),
                   "collide": percentiles(lambda: module.collide(path, root, ["活跃用户", "第 7 行", "不存在的词"]),
                                          args.repeat)}
            rows.append(row)
            print("n=%-6d " % n + "  ".join("%s P50 %.1f ms / P99 %.1f ms" % (k, row[k]["p50"], row[k]["p99"])
                                            for k in ("check", "list", "collide")), flush=True)
    print(json.dumps(rows))


if __name__ == "__main__":
    sys.exit(main())
