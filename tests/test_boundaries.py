"""代码默认成立、但没有显式校验的不变量（接着 test_invariants.py 的 I1–I8），和历史 bug 的整类推广。

  B1  解析：登记表的字节随便改，三个命令都不打堆栈，输出是合法的 JSON，退出码只有 0、1，且和结果一致。
  B2  换行：行号只认 LF、CRLF、CR；换页符、U+0085、U+2028 这类不算。读不成 UTF-8 时报的位置是对的。
  B3  日期：只认真实存在的公历日期；字符串的先后就是日期的先后（过期判断靠的是字符串比较）。
  B4  键重复：不管在哪一层、重复几次，都报出来，不静默取最后一个。
  B5  顺序无关：来源、条目换个次序，报的问题还是那些。
  B6  状态划分：list 按 open、decided、closed 列出来的，合起来正好是 all，次序不变。
  B7  谁能定：decided_by 的全部组合穷举；AI 只能用第 1 至 4 步（true 不算 1），exception 只能由委托人定。
  B8  行号边界：第 1 行到最后一行能引，别的都报，不绕回去从末尾数。
  B9  摘要：原文动一个字就报；标记以前的随便改都不报。每份文件只读一次，摘要和原句核的是同一份内容。
  B10 只读：三个命令都不改登记表和它点名的文件。
  B11 collide：行再长，片段里也有要查的词，长度有上限。
  B12 输出：标准输出关掉、管道提前断开时不打堆栈。
  B13 来源的 status 写错（任何 JSON 值），只报这一处，不顺带猜“只引了被取代的来源”（9bc75e6 的推广）。

FoundBugs 里的 k1–k12 是阶段性搜查时找到、后来修好的 bug，各留一个最小例子；换回修以前的脚本都会失败
（k3、k5 要在 Python 3.12 上，k11 要在 3.9 上）。
"""

import calendar
import contextlib
from datetime import date
import io
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate  # noqa: E402
import support  # noqa: E402

CR = generate.load_script()
SCRIPT = os.environ.get("RCC_SCRIPT") or str(support.SCRIPT)
SEPARATORS = "\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029"


def main(*argv):
    """在本进程里跑命令行，返回 (退出码, 标准输出)。"""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = CR.main([str(a) for a in argv])
    return code, out.getvalue()


def small(**changes):
    """一张没有问题的小登记表：一份来源、一份成果（三行）、没有条目。"""
    register = {"schema": support.SCHEMA, "project": "边界", "updated": "2026-01-01",
                "sources": [{"id": "s", "title": "s", "version": "1", "date": "2026-01-01", "status": "in_force",
                             "file": "rules/s.md"}],
                "texts": {"t": "texts/t.md"}, "items": []}
    register.update(changes)
    return register


def decided(**changes):
    item = {"id": "C", "kind": "conflict", "title": "C", "status": "decided", "resolution": "定了。",
            "sides": [{"source": "s", "where": "一"}, {"source": "s", "where": "二"}],
            "decided_by": {"who": "ai", "when": "2026-01-01", "rule_applied": 3}}
    item.update(changes)
    return item


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        support.write_text(self.dir / "rules/s.md", "甲\n乙\n")
        support.write_text(self.dir / "texts/t.md", "一\n二\n三\n")

    def write(self, register):
        return generate.write(self.dir, register)

    def problems(self, register):
        return CR.check(self.write(register), self.dir, as_of="2026-06-01")["problems"]

    def commands(self, path):
        return (["check", path, "--texts-root", self.dir], ["list", path, "--status", "all"],
                ["list", path, "--status", "all", "--markdown"],
                ["collide", "--register", path, "--texts-root", self.dir, "一"])

    COMMANDS = ("check", "list", "list-markdown", "collide", "help")

    def argv(self, name):
        item = decided(title="题" * 20000)   # 比管道的缓冲区大，断开以后一定写不进去
        path = self.write(small(items=[item]))
        tail = {"check": ["check", path], "list": ["list", path, "--status", "all"],
                "list-markdown": ["list", path, "--status", "all", "--markdown"],
                "collide": ["collide", "--register", path, "--texts-root", self.dir, "一"], "help": ["--help"]}[name]
        return [sys.executable, "-I", "-B", SCRIPT] + [str(a) for a in tail]

    def closed(self, name):
        if support.WINDOWS:
            self.skipTest("用 POSIX 的 shell 关掉标准输出")
        proc = subprocess.run(["sh", "-c", 'exec "$@" >&-', "sh"] + self.argv(name), stderr=subprocess.PIPE)
        self.assertNotIn("Traceback", proc.stderr.decode("utf-8", "replace"))   # --help 会改写到标准错误，不算错
        self.assertEqual(proc.returncode, 0)


class Parsing(Base):
    def test_b1_damaged_bytes_never_crash_a_command(self):
        for seed, rng in generate.cases("bytes"):
            folder = self.dir / str(seed)
            path = generate.write(folder, generate.random_register(rng, folder))
            data = bytearray(path.read_bytes())
            for _ in range(rng.randint(1, 4)):
                at = rng.randrange(len(data))
                action = rng.randrange(4)
                if action == 0:
                    data[at] = rng.randrange(256)
                elif action == 1:
                    del data[at:at + rng.randint(1, 30)]
                elif action == 2:
                    data[at:at] = rng.choice((b"[", b"}", b'"', b"\\ud800", b"NaN", b"1e999", b"null", b"\xff", b"\x00"))
                else:
                    other = rng.randrange(len(data))
                    data[at:at] = data[other:other + rng.randint(1, 40)]
                data = data or bytearray(b"{}")
            path.write_bytes(bytes(data))
            for argv in self.commands(path):
                with self.subTest(seed=seed, command=argv[0]):
                    code, out = main(*argv)
                    self.assertIn(code, (0, 1))
                    if "--markdown" in argv and code == 0:
                        continue
                    value = json.loads(out)
                    if argv[0] == "check":
                        self.assertEqual(code == 0, value["status"] == "OK" and not value["problems"])
                    elif argv[0] == "collide":
                        self.assertEqual(code == 0, value["complete"])

    def test_b2_only_three_line_endings_count(self):
        for seed, rng in generate.cases("separators"):
            lines = ["".join(rng.choice("ab " + SEPARATORS) for _ in range(rng.randint(0, 6)))
                     for _ in range(rng.randint(1, 6))]
            lines.append("末")   # 最后一行不空，免得和“末尾的换行不多算一行”混在一起
            text = lines[0]
            for line in lines[1:]:
                # CR 后面紧跟 LF 就成了一个换行：上一行空着时不让两个不同的换行这样碰上
                text += rng.choice(("\n", "\r\n", "\r")) + line if not text.endswith("\r") else "\r" + line
            self.assertEqual(CR.split_lines(CR.decode(text.encode("utf-8"))), lines, "seed %d" % seed)
            self.assertEqual(CR.split_lines(CR.decode((text + "\n").encode("utf-8"))), lines, "seed %d" % seed)

    def test_b2_the_place_of_a_bad_byte_is_right(self):
        for seed, rng in generate.cases("bad-byte"):
            head = "".join(rng.choice(("字", "a", "\n", "\r\n", "\r")) for _ in range(rng.randint(0, 20))) + "|"
            bom = rng.choice((b"", b"\xef\xbb\xbf"))
            good = bom + head.encode("utf-8")
            with self.assertRaises(CR.Unreadable) as caught:
                CR.decode(good + b"\xff" + "后面\n".encode("utf-8"))
            line = len(head.replace("\r\n", "\n").replace("\r", "\n").split("\n"))
            self.assertIn("第 %d 行" % line, str(caught.exception), "seed %d" % seed)
            self.assertIn("第 %d 个字节" % (len(good) + 1), str(caught.exception), "seed %d" % seed)

    def test_b3_only_real_dates_and_text_order_is_date_order(self):
        def real(text):
            if len(text) != 10 or text[4] != "-" or text[7] != "-":
                return False
            digits = text[:4] + text[5:7] + text[8:]
            if not all(c in "0123456789" for c in digits):
                return False
            year, month, day = int(text[:4]), int(text[5:7]), int(text[8:])
            return year >= 1 and 1 <= month <= 12 and 1 <= day <= calendar.monthrange(year, month)[1]

        valid = []
        for seed, rng in generate.cases("dates", runs=generate.RUNS * 20):
            text = "%04d-%02d-%02d" % (rng.choice((0, 1, 999, 1900, 2000, 2024, 2026, 9999)), rng.randint(0, 13),
                                       rng.choice((0, 1, 28, 29, 30, 31, 32)))
            if rng.random() < 0.2:
                at = rng.randrange(len(text) + 1)
                text = text[:at] + rng.choice(("２", "٣", "²", " ", "\n", "-", "0", "")) + text[at + rng.randint(0, 1):]
            self.assertEqual(CR.valid_iso_date(text), real(text), (seed, text))
            if real(text):
                valid.append(text)
        self.assertGreater(len(valid), generate.RUNS)
        self.assertEqual(sorted(valid), sorted(valid, key=date.fromisoformat))

    def test_b4_a_repeated_key_is_always_reported(self):
        """登记表里任挑一层的一个键，再写一至三次：check 一定报出这个键。"""
        def dump(value, target, extra):
            if isinstance(value, dict):
                parts = ["%s: %s" % (json.dumps(k), dump(v, target, extra)) for k, v in value.items()]
                if value is target[0]:
                    parts += ["%s: %s" % (json.dumps(target[1]), json.dumps(value[target[1]]))] * extra
                return "{%s}" % ", ".join(parts)
            if isinstance(value, list):
                return "[%s]" % ", ".join(dump(v, target, extra) for v in value)
            return json.dumps(value)

        def objects(value):
            if isinstance(value, dict):
                return ([value] if value else []) + [o for v in value.values() for o in objects(v)]
            return [o for v in value for o in objects(v)] if isinstance(value, list) else []

        for seed, rng in generate.cases("repeated-keys"):
            folder = self.dir / str(seed)
            register = generate.random_register(rng, folder)
            owner = rng.choice(objects(register))
            key = rng.choice(list(owner))
            path = support.write_text(folder / "register.json", dump(register, (owner, key), rng.randint(1, 3)))
            self.assertTrue(any("键 %s 出现了两次" % key in p for p in CR.check(path, folder)["problems"]),
                            "seed %d key %s" % (seed, key))


class States(Base):
    def test_b5_the_order_of_sources_and_items_does_not_matter(self):
        for seed, rng in generate.cases("order"):
            folder = self.dir / str(seed)
            register = generate.random_register(rng, folder)
            before = CR.check(generate.write(folder, register), folder, as_of="2026-06-01")
            rng.shuffle(register["sources"])
            rng.shuffle(register["items"])
            after = CR.check(generate.write(folder, register), folder, as_of="2026-06-01")
            for key in ("problems", "warnings"):
                self.assertEqual(sorted(after[key]), sorted(before[key]), "seed %d" % seed)
            self.assertEqual((after["counts"], after["kinds"]), (before["counts"], before["kinds"]), "seed %d" % seed)

    def test_b6_the_three_states_partition_the_items(self):
        for seed, rng in generate.cases("partition"):
            folder = self.dir / str(seed)
            path = generate.write(folder, generate.random_register(rng, folder))
            everything = CR.listing(path, "all")
            parts = {status: CR.listing(path, status) for status in CR.ITEM_STATUS}
            self.assertEqual(sum(map(len, parts.values())), len(everything), "seed %d" % seed)
            for status, part in parts.items():
                self.assertEqual(part, [i for i in everything if i["status"] == status], "seed %d" % seed)

    def test_b7_who_may_decide_what(self):
        cases = 0
        for status, kind, who, step, words, source in itertools.product(
                ("decided", "closed"), CR.KINDS, ("ai", "principal", "AI", None, 1, ["ai"]),
                (None, 0, 1, 4, 5, True, 1.0, "3", [1]), ("好。", " ", None), ("邮件", None)):
            by = {"who": who, "when": "2026-01-01", "rule_applied": step, "words": words, "source": source}
            sides = [{"source": "s", "where": "一"}, {"text": "t", "line": 1, "quote": "一"}]
            item = decided(kind=kind, status=status, decided_by=by, sides=sides)
            if who == "ai":
                want = kind != "exception" and type(step) is int and 1 <= step <= 4
            else:
                want = who == "principal" and words == "好。" and source == "邮件"
            got = not self.problems(small(items=[item]))
            self.assertEqual(got, want, (status, kind, by))
            cases += 1
        self.assertEqual(cases, 2 * 5 * 6 * 9 * 3 * 2)

    def test_b13_a_bad_status_is_reported_once_and_nothing_is_guessed(self):
        for seed, rng in generate.cases("bad-status"):
            bad = generate.random_json(rng)
            if bad in CR.SOURCE_STATUS:
                continue
            base = dict(small()["sources"][0], external=True)
            sources = [dict(base, id="bad", status=bad), dict(base, id="old", status="superseded", superseded_by="s"),
                       dict(base, id="p", status="pending"), dict(base, id="s")]
            cited = ["bad", "old"] + (["p"] if rng.random() < 0.5 else [])
            rng.shuffle(cited)
            item = {"id": "C", "kind": "conflict", "title": "C", "status": "open", "ask": "？", "meanwhile": "等。",
                    "sides": [{"source": sid, "where": "一"} for sid in cited]}
            problems = self.problems(small(sources=sources, items=[item]))
            self.assertEqual(len(problems), 1, (seed, bad, problems))
            self.assertIn("来源 bad：status 必须是", problems[0])


class Evidence(Base):
    def test_b8_line_numbers_do_not_wrap_around(self):
        quotes = {1: "一", 2: "二", 3: "三"}
        for line in (-4, -3, -1, 0, 1, 2, 3, 4, 5, 2 ** 63, 2 ** 64, True, False, 1.0, "1", None, [1]):
            for quote in quotes.values():
                side = {"text": "t", "line": line, "quote": quote}
                item = decided(kind="exception", sides=[side], decided_by={
                    "who": "principal", "when": "2026-01-01", "words": "好。", "source": "邮件"})
                want = type(line) is int and quotes.get(line) == quote
                self.assertEqual(not self.problems(small(items=[item])), want, side)

    def test_b9_any_change_to_the_original_is_noticed_and_none_to_the_note(self):
        for seed, rng in generate.cases("digest-edits"):
            note, text = generate.body(rng, rng.randint(0, 3)), generate.body(rng, rng.randint(1, 4))
            marker = rng.choice((support.MARKER, support.MARKER_EN))
            register = small()
            register["sources"][0]["sha256"] = support.original_digest(text)
            support.write_text(self.dir / "rules/s.md", note + marker + "\n" + text)
            self.assertEqual(self.problems(register), [], "seed %d" % seed)
            support.write_text(self.dir / "rules/s.md", generate.body(rng, 2) + marker + "\n" + text)
            self.assertEqual(self.problems(register), [], "seed %d" % seed)
            at = rng.randrange(len(text))
            changed = rng.choice((text[:at] + text[at + 1:], text[:at] + "改" + text[at:], text[:at] + " " + text[at:]))
            support.write_text(self.dir / "rules/s.md", note + marker + "\n" + changed)
            result = CR.check(self.write(register), self.dir)
            self.assertEqual(result["sources"]["stale"], ["s"], "seed %d" % seed)
            self.assertEqual(result["status"], "FAIL", "seed %d" % seed)

    def test_b9_each_file_is_read_once(self):
        """分两次读，中间文件被改掉，摘要和原句核的就不是同一份内容。"""
        for seed, rng in generate.cases("read-once", runs=50):
            folder = self.dir / str(seed)
            path = generate.write(folder, generate.random_register(rng, folder))
            read, real = [], Path.read_bytes
            with mock.patch.object(Path, "read_bytes", lambda self: (read.append(str(self)), real(self))[1]):
                CR.check(path, folder)
            self.assertEqual(len(read), len(set(read)), "seed %d" % seed)

    def test_b10_no_command_changes_a_file(self):
        for seed, rng in generate.cases("read-only", runs=50):
            folder = self.dir / str(seed)
            path = generate.write(folder, generate.random_register(rng, folder))

            def state():
                return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in folder.rglob("*") if p.is_file()}
            before = state()
            for argv in self.commands(path):
                main(*argv)
            self.assertEqual(state(), before, "seed %d" % seed)

    def long_line(self, rng, ignore_case):
        alphabet = "ßsSİiﬃǅ x字" if ignore_case else "abß 字İ"
        word = "".join(rng.choice(alphabet.replace(" ", "")) for _ in range(rng.randint(1, 8)))
        fill = ["".join(rng.choice(alphabet) for _ in range(rng.randint(0, 200))) for _ in range(2)]
        return word, fill[0] + word + fill[1]

    def test_b11_a_long_line_keeps_the_word_in_the_snippet(self):
        for seed, rng in generate.cases("long-lines"):
            word, line = self.long_line(rng, False)
            support.write_text(self.dir / "texts/t.md", line + "\n")
            hit, = CR.collide(self.write(small()), self.dir, [word])["words"][word]
            self.assertIn(word, hit["snippet"], "seed %d" % seed)
            self.assertLessEqual(len(hit["snippet"]), 80 + len(word) + 2, "seed %d" % seed)

    def test_b11_the_same_when_case_is_ignored(self):
        """k1 的推广：行里写的是要查的词的另一种大小写，长度可能不同，片段里也要有完整的一处。"""
        for seed, rng in generate.cases("long-folded-lines"):
            word, line = self.long_line(rng, True)
            word *= rng.randint(1, 30)
            fill = line[:rng.randint(0, 150)]
            written = rng.choice((word.upper(), word.lower(), word.casefold(), word))
            if word.casefold() not in written.casefold():
                continue   # İ 这类字改了大小写就不是同一个折叠结果
            support.write_text(self.dir / "texts/t.md", fill + written + fill + "\n")
            hit, = CR.collide(self.write(small()), self.dir, [word], True)["words"][word]
            self.assertIn(word.casefold(), hit["snippet"].casefold(), "seed %d" % seed)
            self.assertLessEqual(len(hit["snippet"]), 80 + len(word.casefold()) + 2, "seed %d" % seed)

    def test_b11_the_place_of_a_folded_match_is_right(self):
        """casefold 会改变长度；换算回去的位置正好是折叠后那个字所在的原字。"""
        for seed, rng in generate.cases("folded-index"):
            _, line = self.long_line(rng, True)
            owner = [index for index, char in enumerate(line) for _ in char.casefold()]
            for at in range(len(owner)):
                self.assertEqual(CR.original_index(line, at), owner[at], "seed %d" % seed)


class Output(Base):
    def test_b12_a_pipe_closed_early(self):
        if support.WINDOWS:
            self.skipTest("Windows 上管道断开的报错不同，没有验证")
        for name in self.COMMANDS:
            with self.subTest(command=name):
                proc = subprocess.Popen(self.argv(name), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                proc.stdout.close()
                err = proc.stderr.read().decode("utf-8", "replace")
                proc.stderr.close()
                self.assertEqual((proc.wait(), err), (1, ""))

    def test_b12_no_standard_output(self):
        for name in self.COMMANDS:
            with self.subTest(command=name):
                self.closed(name)


class FoundBugs(Base):
    """每项是一个最小例子，说明写的是修以前的样子。"""

    def test_k1_ignore_case_snippet_can_cut_the_word(self):
        """查 ﬃ×21（21 个字），行里写的是 FFI×21（63 个字）：片段按查的词的长度截，只留 61 个字，词被截断。"""
        word, line = "ﬃ" * 21, "字" * 100 + "FFI" * 21 + "字" * 100
        support.write_text(self.dir / "texts/t.md", line + "\n")
        hit, = CR.collide(self.write(small()), self.dir, [word], True)["words"][word]
        self.assertIn(word.casefold(), hit["snippet"].casefold())

    def test_k2_markdown_list_without_standard_output(self):
        """list --markdown 在标准输出关掉时直接写 None：AttributeError。别的命令没事（8934f2b 漏了这一处）。"""
        self.closed("list-markdown")

    def test_k3_deep_nesting_in_list(self):
        """note 嵌套 1100 层：Python 3.12 读得进来，list 按缩进写出去时递归太深，打出堆栈。"""
        text = json.dumps(small(items=[decided(note=0)])).replace('"note": 0', '"note": ' + "[" * 1100 + "]" * 1100)
        path = support.write_text(self.dir / "deep.json", text)
        proc = subprocess.run([sys.executable, "-I", "-B", SCRIPT, "list", str(path), "--status", "all"],
                              capture_output=True)
        self.assertEqual(proc.stderr.decode("utf-8", "replace"), "")
        self.assertIn(proc.returncode, (0, 1))

    def test_k4_disk_full(self):
        """写不进去（磁盘满）：打出堆栈，退出码 120，不在说明写的 0、1、2 里。"""
        if not os.path.exists("/dev/full"):
            self.skipTest("没有 /dev/full")
        with open("/dev/full", "wb") as full:
            proc = subprocess.run(self.argv("list"), stdout=full, stderr=subprocess.PIPE)
        self.assertNotIn("Traceback", proc.stderr.decode("utf-8", "replace"))
        self.assertEqual(proc.returncode, 1)

    def test_k5_deep_nesting_in_collide(self):
        """texts 的值嵌套 1100 层：和 k3 同一个原因，走的是 collide 那一路，只修 list 修不到。"""
        text = json.dumps(small(texts={"t": 0})).replace('"t": 0', '"t": ' + "[" * 1100 + "]" * 1100)
        path = support.write_text(self.dir / "deep.json", text)
        proc = subprocess.run([sys.executable, "-I", "-B", SCRIPT, "collide", "--register", str(path), "--texts-root",
                               str(self.dir), "x"], capture_output=True)
        self.assertEqual(proc.stderr.decode("utf-8", "replace"), "")
        self.assertEqual(proc.returncode, 1)

    def test_k6_a_word_with_a_line_break_looks_searched(self):
        """查“一\\r”（从 CRLF 的词表里逐行取词就会这样）：永远查不到，却报 complete: true、退出码 0，像是查过没撞上。"""
        path, codes = self.write(small()), []
        for word in ("一\r", "一\n"):
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    codes.append(main("collide", "--register", path, "--texts-root", self.dir, word)[0])
            except SystemExit as stop:   # 当作用法错误也行
                codes.append(stop.code)
        self.assertEqual(codes, [2, 2])

    def test_k7_a_chain_may_end_at_an_expired_rule(self):
        """旧版被一份已过期限的临时规则取代：文档说要落到现行或待定的来源，过期的不算现行，check 却不提旧版。"""
        base = dict(small()["sources"][0], external=True)
        sources = [dict(base, id="old", status="superseded", superseded_by="tmp"),
                   dict(base, id="tmp", expires="2026-01-01")]
        result = CR.check(self.write(small(sources=sources)), self.dir, as_of="2026-06-01")
        self.assertEqual(result["problems"], [])   # 只提醒，不算错
        self.assertEqual(len([line for line in result["warnings"] if "来源 old" in line and "落到 tmp" in line]), 1)
        self.assertFalse([line for line in CR.check(self.write(small(sources=sources)), self.dir, as_of="2026-01-01")
                          ["warnings"] if "来源 old" in line])   # 期限当天还没过期

    def test_k8_a_bad_sha256_hides_behind_a_missing_file(self):
        """sha256 写成 zz、文件又找不到：只报找不到文件，补上文件以后才报 sha256，要改两轮。"""
        register = small()
        register["sources"][0].update(file="rules/none.md", sha256="zz")
        self.assertTrue([p for p in self.problems(register) if "64 位十六进制" in p])

    def test_k9_a_key_on_the_wrong_side_is_ignored_silently(self):
        """规则一边写了 line: 999（只有成果一边才读）：没有任何提醒，写的人会以为核过。"""
        item = decided(sides=[{"source": "s", "where": "一", "line": 999}, {"source": "s", "where": "二"}])
        result = CR.check(self.write(small(items=[item])), self.dir)
        self.assertEqual(len([line for line in result["warnings"] if "line 只写在成果一边" in line]), 1)
        item = decided(sides=[{"source": "s", "where": "一"}, {"text": "t", "line": 1, "quote": "一", "where": "二"}])
        result = CR.check(self.write(small(items=[item])), self.dir)
        self.assertEqual(len([line for line in result["warnings"] if "where 只写在规则一边" in line]), 1)

    def test_k10_a_huge_integer_is_called_a_wrong_format(self):
        """note 是 5000 位的整数，JSON 合法：报的是“格式不对”和 Python 的英文报错，不说是哪个文件、为什么。"""
        text = json.dumps(small(note=0)).replace('"note": 0', '"note": ' + "9" * 5000)
        path = support.write_text(self.dir / "huge.json", text)
        if not hasattr(sys, "set_int_max_str_digits"):
            self.skipTest("这一版 Python 不限整数的位数")
        problem, = CR.check(path, self.dir)["problems"]
        self.assertIn("位数太多的整数", problem)
        self.assertIn(str(path), problem)

    def test_k11_a_usage_error_without_standard_error(self):
        """标准错误关掉时命令写错：Python 3.9 上退出码是 1（说明里是“发现问题”），应当是 2。"""
        if support.WINDOWS:
            self.skipTest("用 POSIX 的 shell 关掉标准错误")
        code = subprocess.run(["sh", "-c", 'exec "$@" 2>&-', "sh", sys.executable, "-I", "-B", SCRIPT, "bogus"]).returncode
        self.assertEqual(code, 2)

    def test_k11_standard_error_full(self):
        """标准错误写不进去（磁盘满）：用法错误退出 120，应当是 2。"""
        if not os.path.exists("/dev/full"):
            self.skipTest("没有 /dev/full")
        with open("/dev/full", "wb") as full:
            for argv, want in ((["bogus"], 2), (["list", str(self.dir / "none.json")], 1)):
                code = subprocess.run([sys.executable, "-I", "-B", SCRIPT] + argv, stdout=full, stderr=full).returncode
                self.assertEqual(code, want, argv)

    def test_k12_a_malformed_decision_date_is_not_skipped_silently(self):
        """AI 的决定日期写成 2026-6-9：晚于期限的提醒不声不响地没了。委托人定的、没引临时规则的不提醒。"""
        register = small()
        register["sources"][0]["expires"] = "2026-06-01"

        def reminders(when, **changes):
            item = decided(**changes)
            item["decided_by"]["when"] = when
            result = CR.check(self.write(dict(register, items=[item])), self.dir, as_of="2026-01-01")
            self.assertEqual(result["problems"], [])
            return [line for line in result["warnings"] if "条目 C" in line]
        for when in ("2026-6-9", "六月九日", "2026-02-30", "2026-06-09 "):
            self.assertEqual(len(reminders(when)), 1, when)
            self.assertIn("没有核", reminders(when)[0])
            self.assertEqual(reminders(when, status="closed"), [])
            self.assertEqual(reminders(when, decided_by={"who": "principal", "words": "好。", "source": "邮件"}), [])
        self.assertIn("晚于", reminders("2026-06-09")[0])
        self.assertEqual(reminders("2026-06-01"), [])
        del register["sources"][0]["expires"]
        self.assertEqual(reminders("2026-6-9"), [])


if __name__ == "__main__":
    unittest.main()
