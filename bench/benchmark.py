#!/usr/bin/env python3
"""conflict_register.py 的基准测试：只用标准库。速度、内存、代码量都由它量，前后用同一份脚本比。

  python3 -I -B bench/benchmark.py [--script PATH] [--rounds 3] [--repeat 34] [--save 文件.json]
  python3 -I -B bench/benchmark.py --compare 之前.json 之后.json

场景（输入都是按固定的写法造出来的，每次一样）：
  命令行     起子进程跑 examples/help-center 的 check，包括 Python 启动的时间
  check 普通   1000 份规则文件、1000 条条目、100 份成果（每份 200 行）
  list 普通    同一张登记表，list --status all --markdown
  collide 普通  同一批成果，查 3 个词
  check 长链   2000 份来源，一份被下一份取代，连成一条链
  check 大文件  一份 2000 行的规则文件，2000 条条目各引其中一句
  collide 多词  10 份 2000 行的成果，查 300 个词，--ignore-case
后三种是刻意挑的：按现在的写法，用时随规模平方增长。

每个场景在单独的进程里跑 repeat 次，共 rounds 轮，各场景轮流来，样本合在一起算 P50、P99 和吞吐量。
内存另跑一次量，不算进时间：“Python 内存峰值”是 tracemalloc 记的这一次调用的峰值，“进程峰值”是整个进程的（Windows 上没有）。
“结果摘要”是输出的 sha256：新旧两版摘要不同，说明输出变了，快慢就不能直接比，--compare 会标出来并退出 1。
机器忙闲会让同一份脚本差出一成以上，差别小于这个数的不算变快。
代码量按语法树数：有效行不算空行、注释和 docstring；分支数是 if、for、while、except、and、or、条件表达式、推导式的个数。
"""

import argparse
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
import time
import tokenize
import tracemalloc

HERE = Path(__file__).resolve().parent
DEFAULT_SCRIPT = HERE.parent / "scripts" / "conflict_register.py"
AS_OF = "2026-12-01"


def load(script):
    spec = importlib.util.spec_from_file_location("conflict_register_under_test", str(script))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def save_register(folder, sources, texts, items):
    register = {"schema": "conflict-register/1", "project": "基准", "updated": AS_OF,
                "sources": sources, "texts": texts, "items": items}
    path = Path(folder) / "register.json"
    path.write_bytes(json.dumps(register, ensure_ascii=False).encode("utf-8"))
    return path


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
        t, line, now = i % n_texts, i % 200 + 1, i // 4 * 4 + 1   # now：现行、没有期限的那一份
        sides = [{"source": "r%d" % now, "where": "第 3 条", "quote": "第 3 句话", "strength": "must"},
                 {"text": "t%d" % t, "line": line, "quote": "第 %d 行" % line}]
        if i % 2:   # 一半的条目还引一份过了期限的，会有提醒
            sides.append({"source": "r%d" % (now - 1), "where": "第 5 条", "quote": "第 5 句话"})
        items.append({"id": "C-%d" % i, "kind": "mismatch", "title": "条目 %d" % i, "sides": sides,
                      "status": "open", "ask": "怎么办？", "meanwhile": "先不动。"})
    return save_register(folder, sources, texts, items)


def build_chain(folder, n):
    sources = [{"id": "r%d" % i, "title": "规则 %d" % i, "version": "1", "date": "2026-01-01", "external": True,
                "status": "superseded", "superseded_by": "r%d" % (i + 1)} for i in range(n)]
    del sources[-1]["superseded_by"]
    sources[-1]["status"] = "in_force"
    return save_register(folder, sources, {}, [])


def build_big_file(folder, n):
    lines = ["第 %d 条：第 %d 句规则的原话。" % (i, i) for i in range(n)]
    data = "\n".join(lines).encode("utf-8")
    (Path(folder) / "rules.md").write_bytes(data)
    source = {"id": "r", "title": "规则", "version": "1", "date": "2026-01-01", "status": "in_force",
              "file": "rules.md", "sha256": hashlib.sha256(data).hexdigest()}
    items = [{"id": "C-%d" % i, "kind": "exception", "title": "条目 %d" % i, "status": "closed",
              "sides": [{"source": "r", "where": "第 %d 条" % i, "quote": lines[i]}], "resolution": "照旧。",
              "decided_by": {"who": "principal", "when": "2026-01-02", "words": "好。", "source": "邮件"}}
             for i in range(n)]
    return save_register(folder, [source], {}, items)


def build_many_words(folder, n):
    texts = {}
    for t in range(10):
        lines = "".join("成果 %d 第 %d 行：Active User %d 人，Label %d。\n" % (t, k, k, k % 977) for k in range(n))
        (Path(folder) / ("t%d.md" % t)).write_bytes(lines.encode("utf-8"))
        texts["t%d" % t] = "t%d.md" % t
    return save_register(folder, [], texts, [])


WORDS = ["active user %d 人" % (i * 7) if i % 3 else "没有的词 %d" % i for i in range(300)]
# 名字：(造输入, 规模, 每次处理的件数和单位, 怎么调用)
SCENARIOS = {
    "check 普通": (build, 1000, 1000, "条目", lambda m, p, d: m.check(p, d, as_of=AS_OF)),
    "list 普通": (build, 1000, 1000, "条目", lambda m, p, d: m.listing(p, "all", True)),
    "collide 普通": (build, 1000, 20000, "行", lambda m, p, d: m.collide(p, d, ["活跃用户", "第 7 行", "不存在的词"])),
    "check 长链": (build_chain, 2000, 2000, "来源", lambda m, p, d: m.check(p, d, as_of=AS_OF)),
    "check 大文件": (build_big_file, 2000, 2000, "条目", lambda m, p, d: m.check(p, d, as_of=AS_OF)),
    "collide 多词": (build_many_words, 2000, 20000, "行", lambda m, p, d: m.collide(p, d, WORDS, True)),
}
CLI = "命令行"


def timed(func, repeat):
    times = []
    for _ in range(repeat):
        start = time.perf_counter()
        func()
        times.append((time.perf_counter() - start) * 1000)
    return times


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def process_peak():
    """这个进程的内存峰值，MB。"""
    try:
        import resource
    except ImportError:
        return None
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 ** 2 if sys.platform == "darwin" else 1024)


def measure(name, script, repeat, memory):
    """在当前进程里量一个场景。memory 为真时只量内存和摘要。"""
    if name == CLI:
        example = HERE.parent / "examples" / "help-center"
        command = [sys.executable, "-I", "-B", str(script), "check", str(example / "conflict-register.json"),
                   "--texts-root", str(example), "--as-of", AS_OF]
        if memory:
            out = subprocess.run(command, capture_output=True, check=True).stdout
            return {"digest": digest(json.loads(out.decode("utf-8")))}
        return {"times": timed(lambda: subprocess.run(command, capture_output=True, check=True), repeat)}
    make, size, _, _, call = SCENARIOS[name]
    module = load(script)
    with tempfile.TemporaryDirectory() as folder:
        path = make(folder, size)
        if not memory:
            call(module, path, folder)   # 热身，不计时
            return {"times": timed(lambda: call(module, path, folder), repeat)}
        result = call(module, path, folder)
        peak = process_peak()
        tracemalloc.start()
        call(module, path, folder)
        traced = tracemalloc.get_traced_memory()[1] / 1024 ** 2
        # 出错的输出算得再快也没有意义
        assert not isinstance(result, dict) or result.get("status") == "OK" or result.get("complete"), str(result)[:300]
        return {"digest": digest(result), "python_mb": round(traced, 2), "process_mb": peak and round(peak, 1)}


def code_size(script):
    with open(str(script), "rb") as handle:
        tokens = list(tokenize.tokenize(handle.readline))
    tree = ast.parse(Path(script).read_bytes())
    lines = set()
    skip = (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENCODING,
            tokenize.ENDMARKER)
    for token in tokens:
        if token.type not in skip:
            lines.update(range(token.start[0], token.end[0] + 1))
    nodes = list(ast.walk(tree))
    functions = [node for node in nodes if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
    for node in functions + [tree] + [n for n in nodes if isinstance(n, ast.ClassDef)]:
        if ast.get_docstring(node, clean=False) is not None:
            lines.difference_update(range(node.body[0].lineno, node.body[0].end_lineno + 1))
    branches = sum(isinstance(node, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.IfExp, ast.comprehension))
                   + (len(node.values) - 1 if isinstance(node, ast.BoolOp) else 0) for node in nodes)
    longest = max(functions, key=lambda node: node.end_lineno - node.lineno)
    return {"有效行": len(lines), "函数": len(functions), "分支": branches,
            "最长的函数": "%s（%d 行）" % (longest.name, longest.end_lineno - longest.lineno + 1)}


def summary(name, times):
    times = sorted(times)
    row = {"p50": round(statistics.median(times), 3),
           "p99": round(times[min(len(times) - 1, int(round(0.99 * (len(times) - 1))))], 3), "samples": len(times)}
    count, unit = SCENARIOS[name][2:4] if name != CLI else (1, "次")
    row["throughput"] = round(count / (statistics.mean(times) / 1000), 1)
    row["unit"] = unit + "/秒"
    return row


def worker(name, script, repeat, memory):
    command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--worker", name, "--script", str(script),
               "--repeat", str(repeat)] + (["--memory"] if memory else [])
    # 按当前环境的编码传中文参数，Windows 上也走 UTF-16，不受影响
    return json.loads(subprocess.run(command, stdout=subprocess.PIPE, check=True).stdout.decode("ascii"))


def run_all(script, rounds, repeat):
    names = [CLI] + list(SCENARIOS)
    times = {name: [] for name in names}
    for _ in range(rounds):
        for name in names:
            times[name] += worker(name, script, repeat, False)["times"]
    rows = {name: dict(summary(name, times[name]), **worker(name, script, 1, True)) for name in names}
    return {"python": platform.python_version(), "system": platform.platform(), "cpus": os.cpu_count(),
            "script_sha256": hashlib.sha256(Path(script).read_bytes()).hexdigest(),
            "benchmark_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "code": code_size(script), "scenarios": rows}


def show(result):
    print("Python %(python)s，%(system)s，%(cpus)s 核" % result)
    print("代码量：" + "，".join("%s %s" % pair for pair in result["code"].items()) + "\n")
    print("| 场景 | P50 ms | P99 ms | 吞吐量 | Python 内存峰值 MB | 进程峰值 MB |\n| --- | ---: | ---: | ---: | ---: | ---: |")
    for name, row in result["scenarios"].items():
        print("| %s | %.1f | %.1f | %s %s | %s | %s |" % (
            name, row["p50"], row["p99"], format(row["throughput"], ",.0f"), row["unit"],
            row.get("python_mb", "—"), row.get("process_mb") or "—"))


def compare(before, after):
    """两次结果的对比表；输出变了、或者不是同一份基准脚本、同一版 Python 量的，退出 1。"""
    bad = [key for key in ("python", "benchmark_sha256") if before[key] != after[key]]
    print("| 场景 | P50 ms | P99 ms | 快了几倍（P50） | Python 内存峰值 MB | 输出 |\n| --- | ---: | ---: | ---: | ---: | --- |")
    for name, old in before["scenarios"].items():
        new = after["scenarios"][name]
        same = old["digest"] == new["digest"]
        bad += [] if same else [name]
        print("| %s | %.1f → %.1f | %.1f → %.1f | %.2f | %s → %s | %s |" % (
            name, old["p50"], new["p50"], old["p99"], new["p99"], old["p50"] / new["p50"],
            old.get("python_mb", "—"), new.get("python_mb", "—"), "一样" if same else "**变了**"))
    print()
    for key, old in before["code"].items():
        new = after["code"][key]
        print("%s：%s → %s%s" % (key, old, new, "（%+.0f%%）" % ((new - old) / old * 100) if isinstance(old, int) else ""))
    if bad:
        print("\n不能直接比：" + "、".join(bad))
    return 1 if bad else 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--script", default=str(DEFAULT_SCRIPT))
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--repeat", type=int, default=34)
    parser.add_argument("--save", metavar="文件.json")
    parser.add_argument("--compare", nargs=2, metavar=("之前.json", "之后.json"))
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    parser.add_argument("--memory", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(measure(args.worker, args.script, args.repeat, args.memory)))
        return 0
    if hasattr(sys.stdout, "reconfigure"):   # 输出重定向到非中文编码的管道或文件时也写得出来
        sys.stdout.reconfigure(encoding="utf-8")
    if args.compare:
        return compare(*(json.loads(Path(path).read_text(encoding="utf-8")) for path in args.compare))
    result = run_all(args.script, args.rounds, args.repeat)
    show(result)
    if args.save:
        Path(args.save).write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
