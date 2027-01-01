"""新旧两版核对脚本逐字对比：精简、提速以后，用它证明行为没有变。

  git show <旧提交>:scripts/conflict_register.py > /tmp/old.py
  python3 -I -B tests/differential.py --old /tmp/old.py [--new 脚本] [--runs 3000] [--seed 1] [--coverage]

每一例先造一张大致合格的登记表，再随机动几刀：换成怪值、删掉、改键名、重复一项、写出重复的键、弄坏或搬走文件。
然后让两版各跑 check、list、collide，标准输出、标准错误和退出码要一字不差，提醒的先后次序也算。
有一例不同就打印出来，退出 1。--coverage 列出旧脚本里一次也没走到的行：没走到的，这里的“没有不同”不能算数。
不是 test_ 开头，不随测试套件跑：往后有意改了输出，两版本来就会不同。
"""

import argparse
import contextlib
import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import random
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate
import support

ODD = (None, True, False, 0, 1, 2, -1, 2.5, 3.0, 10 ** 20, "", " ", "x", "s0", "s1", "t0", "nope", "in_force", "superseded",
       "pending", "open", "decided", "closed", "conflict", "mismatch", "exception", "must", "should", "ai",
       "principal", "2026-06-01", "2026-6-1", "2026-02-30", "a" * 64, "A" * 64, "zz", "活跃\n用户", "a\r\nb", "两\r行",
       "rules/none.md", "rules", "/dev/null", "/nonexistent/x.md", "a" * 300, "a\0b", "../x", [], {}, [1], {"a": 1},
       ["s0"], {"id": "s0"}, [None], "ß", "﷽", " s0 ", support.SCHEMA)
NEAR = {"quote": (" ", "", "第"), "when": ("2026-6-9", "六月", "2026-12-02"), "sha256": ("zz", "A" * 64, None), "line": (0, 1, 9, True),
        "superseded_by": ("s0", "s1", "s2", "x", None), "external": (True, False, "true"), "strength": ("must", "Must"),
        "where": (None, " ", "第二条"), "texts": (None, {}, []), "expires": ("2026-06-01", "2026-6-1", None)}   # 容易写错成的样子
KEYS = ("schema", "project", "updated", "note", "sources", "texts", "items", "id", "title", "version", "date", "status",
        "label", "file", "sha256", "superseded_by", "external", "expires", "kind", "sides", "ask", "meanwhile", "since",
        "proposal", "resolution", "decided_by", "source", "where", "quote", "strength", "text", "line", "who", "when",
        "words", "rule_applied", "SHA256", "titel", "Status", "qoute", "extra", "")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.utf8_stdio = lambda: None   # 输出接在 StringIO 上
    return module


def nodes(value):
    """所有能动刀的位置：(容器, 键或下标)。"""
    found = []
    for key in (list(value) if isinstance(value, dict) else range(len(value))):
        found.append((value, key))
        if isinstance(value[key], (dict, list)):
            found += nodes(value[key])
    return found


def enrich(rng, register):
    """补上 random_register 不写的可选字段。"""
    for item in register["items"]:
        for key, value in (("since", "2026-01-01"), ("proposal", "建议\n两行"), ("note", "备注")):
            if rng.random() < 0.3:
                item[key] = value
        for side in item["sides"]:
            if "source" in side and rng.random() < 0.15:
                side["strength"] = "must"
            if "source" in side and rng.random() < 0.15:
                side["quote"] = "同一句"
    for source in register["sources"]:
        if rng.random() < 0.3:
            source["label"] = "甲 " + source["id"]


def cut(rng, register):
    """动一刀。"""
    places = nodes(register)
    if not places:
        return
    box, key = rng.choice(places)
    what = rng.random()
    near = [(a, b) for a, b in places if b in NEAR]
    if what < 0.25 and near:
        box, key = rng.choice(near)
        box[key] = copy.deepcopy(rng.choice(NEAR[key]))
    elif what < 0.55:
        box[key] = copy.deepcopy(rng.choice(ODD))
    elif what < 0.75:
        del box[key]
    elif isinstance(box, dict):
        if what < 0.85:
            box[rng.choice(KEYS)] = box.pop(key)
        else:
            box[rng.choice(KEYS)] = copy.deepcopy(rng.choice(ODD))
    else:
        box.append(copy.deepcopy(box[key]))


def damage(rng, folder):
    """弄坏一份文件。"""
    files = sorted(path for path in folder.rglob("*.md") if path.is_file())
    if not files:
        return
    path = rng.choice(files)
    data = path.read_bytes()
    what = rng.randrange(7)
    if what == 0:
        path.unlink()
    elif what == 1:
        path.unlink()
        path.mkdir()
    elif what == 2:
        path.write_bytes(data[:5] + b"\xff" + data[5:])
    elif what == 3:
        path.write_bytes(b"\xef\xbb\xbf" + data.replace(b"\n", b"\r\n"))
    elif what == 4:
        path.write_bytes(data.replace(b"\n", b"\r"))
    elif what == 5:
        path.write_bytes(b"")
    else:
        path.write_bytes(("字" * rng.randint(30, 200)).encode("utf-8") + data.rstrip(b"\n") * 3)


def as_json(rng, register):
    """写成 JSON；偶尔写出重复的键、不标准的值、截断的文字。"""
    text = json.dumps(register, ensure_ascii=rng.random() < 0.3)
    roll = rng.random()
    if roll < 0.06:
        places = [i for i in range(len(text)) if text[i] == "{"]
        i = rng.choice(places) if places else 0
        text = text[:i + 1] + '"id": "s0", "id": "重", "title": 1, ' + text[i + 1:]
    elif roll < 0.1:
        spot = text.find(": ") + 2
        text = text[:spot] + rng.choice(("NaN", "1e400", '"\\ud800"', "-Infinity", "9" * 5000, "[" * 3000)) + ", " + \
            text[spot:] if rng.random() < 0.4 else \
            '{"x": %s, %s' % (rng.choice(("NaN", "1e400", '"\\ud800"', "-Infinity", "9" * 5000,
                                          "[" * 300 + "]" * 300, "[" * 200000 + "]" * 200000)), text[1:])
    elif roll < 0.11:
        text = text[:rng.randrange(len(text) + 1)]
    return text


def build(rng, folder):
    """在 folder 里造一例，返回要跑的命令行参数列表。"""
    register = generate.random_register(rng, folder)
    enrich(rng, register)
    for _ in range(rng.choice((0, 1, 1, 2, 2, 3, 5, 8))):
        cut(rng, register)
    if rng.random() < 0.02:
        register = generate.random_json(rng)
    if rng.random() < 0.3:
        damage(rng, folder)
    path = folder / "register.json"
    data = as_json(rng, register).encode("utf-8")
    if rng.random() < 0.02:
        data = rng.choice((b"\xef\xbb\xbf" + data, data[:9] + b"\xff" + data[9:], data.replace(b" ", b"\r\n")))
    path.write_bytes(data)
    target = str(path) if rng.random() > 0.01 else rng.choice((str(folder), str(folder / "no.json"), "/dev/null",
                                                               str(folder / ("a" * 300)), "a\0b"))
    root = rng.choice((str(folder),) * 12 + (str(folder / "none"), str(path), " ", "a\0b"))
    check = ["check", target]
    if rng.random() < 0.8:
        check += ["--texts-root", root]
    if rng.random() < 0.85:
        check += ["--as-of", rng.choice(generate.DATES * 4 + ("2026-6-1", ""))]
    words = rng.sample(generate.WORDS + ("STRASSE", "ss", "i", "。", "没有", "标\r", " ", "\udcff"), rng.randint(1, 4)) \
        if rng.random() < 0.2 else rng.sample(generate.WORDS + ("ss", "。", "字", "没有"), rng.randint(1, 4))
    collide = ["collide", "--register", target, "--texts-root", root] + words + \
        (["--ignore-case"] if rng.random() < 0.5 else [])
    status = rng.choice(("open", "decided", "closed", "all"))
    return [check, ["list", target, "--status", status], ["list", target, "--status", status, "--markdown"], collide]


def outcome(module, argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = module.main(argv, today=generate_today())
        except SystemExit as stop:
            code = stop.code
        except Exception as error:   # 漏出来的异常也要一样
            code = "%s: %s" % (type(error).__name__, error)
    return code, out.getvalue(), err.getvalue()


def direct(module, folder):
    """命令行挡住了、只有当模块调用才走得到的两处。"""
    path, found = folder / "register.json", []
    for call in (lambda: module.check(path, folder, as_of="2026-6-1"),
                 lambda: module.collide(path, folder, ["", "x"], True)):
        try:
            found.append(call())
        except Exception as error:
            found.append("%s: %s" % (type(error).__name__, error))
    return found


def generate_today():
    import datetime
    return datetime.date(2026, 6, 15)


class Lines:
    """记下一份脚本里走到过的行。"""
    def __init__(self, path):
        self.path, self.seen = str(path), set()

    def __enter__(self):
        sys.settrace(self.trace)

    def __exit__(self, *_):
        sys.settrace(None)

    def trace(self, frame, event, arg):
        if frame.f_code.co_filename != self.path:
            return None
        self.seen.add(frame.f_lineno)
        return self.trace

    def missed(self):
        import dis
        code, wanted = [compile(Path(self.path).read_text(encoding="utf-8"), self.path, "exec")], set()
        while code:
            current = code.pop()
            inner = [const for const in current.co_consts if hasattr(const, "co_code")]
            code += inner
            if current.co_name != "<module>" and current.co_flags & 2:   # 函数里的行
                wanted |= {line for _, line in dis.findlinestarts(current) if line and line > current.co_firstlineno}
        return sorted(wanted - self.seen)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--old", required=True)
    parser.add_argument("--new", default=str(support.SCRIPT))
    parser.add_argument("--runs", type=int, default=3000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--coverage", action="store_true")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    old, new = load(args.old, "old_script"), load(args.new, "new_script")
    lines, different, seen = Lines(args.old), 0, {}
    base = Path(tempfile.mkdtemp())
    try:
        for k in range(args.runs):
            folder = base / "case"
            folder.mkdir()
            for argv in build(random.Random("%d/%d" % (args.seed, k)), folder):
                with lines if args.coverage else contextlib.nullcontext():
                    before = outcome(old, argv)
                after = outcome(new, argv)
                name = "%s 退出 %s" % (argv[0], before[0])
                seen[name] = seen.get(name, 0) + 1
                if before != after:
                    different += 1
                    if different <= 3:
                        print("第 %d 例不同：%r\n登记表：%s" % (k, argv, (folder / "register.json").read_bytes()[:3000]))
                        for which, a, b in zip(("退出码", "标准输出", "标准错误"), before, after):
                            if a != b:
                                print("%s\n  旧：%s\n  新：%s" % (which, str(a)[-3000:], str(b)[-3000:]))
            with lines if args.coverage else contextlib.nullcontext():
                before = direct(old, folder)
            if before != direct(new, folder):
                different += 1
                print("第 %d 例直接调用不同" % k)
            shutil.rmtree(folder)
    finally:
        shutil.rmtree(base)
    print("%d 例，%d 处不同；%s" % (args.runs, different, "，".join("%s %d 次" % pair for pair in sorted(seen.items()))))
    if args.coverage:
        text = Path(args.old).read_text(encoding="utf-8").split("\n")
        print("旧脚本里没走到的行：")
        for number in lines.missed():
            print("  %d: %s" % (number, text[number - 1].strip()))
    return 1 if different else 0


if __name__ == "__main__":
    sys.exit(main())
