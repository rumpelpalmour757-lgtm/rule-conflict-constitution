"""属性测试：把修过的 bug 写成对随机登记表都要成立的性质。

每一类对应一个修过的 bug（提交号写在测试的说明里），先照文档写一个独立的“模型”算出该有的结果，
再和 check 的输出比。用旧版本的脚本跑这些测试，对应的那一项会失败（把环境变量 RCC_SCRIPT 指向旧脚本，可以自己看）。

  - 8b0dbdd：不加 --as-of 时拿登记表的 updated 当基准日；过期的临时规则还数进 in_force；
    open 条目只引了过期的规则也不算问题。
  - 7a8e274：过期加 pending 被当成“有现行规则”；关掉的条目也提醒“决定晚于期限”。
    2026-12-13 作者定了被取代加 pending 照样算问题（原来不报，见 test_invariants 的 I8）。
  - e47d737：Windows 检出成 CRLF 以后量出来的字节数不同（脚本这边：换行和 BOM 不能改变核对结果）。
  - v1.0 的约定：登记表的形状再怪，check 也只给出信息，不抛异常。
"""

import contextlib
from datetime import date
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate  # noqa: E402
import support  # noqa: E402

CR = generate.load_script()


def model(register, reference):
    """照文档算：哪些来源过期了、in_force 该数几份、每条 open 条目该不该报“没有现行规则”、
    哪些 AI 的决定该提醒复核。只看 check 用到的那几个字段，和脚本的写法无关。"""
    status = {s["id"]: s["status"] for s in register["sources"]}
    expires = {s["id"]: s.get("expires") for s in register["sources"]}
    expired = [s["id"] for s in register["sources"]
               if s["status"] == "in_force" and s.get("expires") and s["expires"] < reference]
    in_force = sum(1 for s in register["sources"] if s["status"] == "in_force") - len(expired)
    no_rule, superseded_only, superseded_pending, late = set(), set(), set(), set()
    for item in register["items"]:
        cited = [side["source"] for side in item["sides"]
                 if "source" in side and "text" not in side and side["source"] in status]
        if item["status"] == "open":
            has_expired = any(s in expired for s in cited)
            in_force_live = any(status[s] == "in_force" and s not in expired for s in cited)
            has_superseded = any(status[s] == "superseded" for s in cited)
            if has_expired and not in_force_live:
                no_rule.add(item["id"])
            elif has_superseded and not in_force_live:
                pending = any(status[s] == "pending" for s in cited)
                (superseded_pending if pending else superseded_only).add(item["id"])
        decided = item.get("decided_by")
        if item["status"] == "decided" and decided and decided["who"] == "ai":
            for s in dict.fromkeys(cited):
                if status[s] == "in_force" and expires[s] and expires[s] < decided["when"]:
                    late.add((item["id"], s))
    return {"expired": expired, "in_force": in_force, "no_rule": no_rule, "superseded_only": superseded_only,
            "superseded_pending": superseded_pending, "late": late}


def observed(result):
    def items_with(needle):
        return {p.split(" ")[1] for p in result["problems"] if p.startswith("条目 ") and needle in p}
    late = set()
    for w in result["warnings"]:
        if "的决定日期" in w:
            iid = w.split(" ")[1]
            sid = w.split("它引用的来源 ")[1].split(" ")[0]
            late.add((iid, sid))
    return {"expired": result["sources"].get("expired", []), "in_force": result["sources"]["in_force"],
            "no_rule": items_with("已过临时期限）"),
            "superseded_only": items_with("只引了被取代的来源"),
            "superseded_pending": items_with("只有被取代的和委托人还没定的"),
            "late": late}


class Properties(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.case = 0

    def tearDown(self):
        self._tmp.cleanup()

    def folder(self):
        self.case += 1
        return self.root / str(self.case)

    def test_the_reference_date_never_comes_from_updated(self):
        """8b0dbdd：不加 --as-of 时，结果和登记表的 updated 写的是哪一天无关。"""
        for seed, rng in generate.cases("updated"):
            folder = self.folder()
            register = generate.random_register(rng, folder)
            results = []
            for updated in ("2026-01-01", "2026-12-02"):
                register["updated"] = updated
                path = generate.write(folder, register)
                results.append(CR.check(path, folder))
            self.assertEqual(results[0], results[1], "seed %d" % seed)

    def test_without_as_of_the_day_of_the_run_is_used(self):
        """8b0dbdd：不加 --as-of 时按运行这一天核，输出写明是哪一天、从哪来。"""
        for seed, rng in generate.cases("today"):
            folder = self.folder()
            register = generate.random_register(rng, folder)
            today = date.fromisoformat(rng.choice(generate.DATES))
            result = CR.check(generate.write(folder, register), folder, today=today)
            has_expires = any("expires" in s for s in register["sources"])
            self.assertEqual("reference_date" in result["sources"], has_expires, "seed %d" % seed)
            if has_expires:
                self.assertEqual(result["sources"]["reference_date"], today.isoformat(), "seed %d" % seed)
                self.assertEqual(result["sources"]["reference_date_from"], "today", "seed %d" % seed)
            self.assertEqual(observed(result)["expired" if has_expires else "in_force"],
                             model(register, today.isoformat())["expired" if has_expires else "in_force"],
                             "seed %d" % seed)

    def test_expired_rules_are_not_counted_as_in_force(self):
        """8b0dbdd：expired 列出的正是 expires 早于基准日的 in_force 来源（同一天不算过期），
        sources.in_force 不数它们。"""
        for seed, rng in generate.cases("expired"):
            folder = self.folder()
            register = generate.random_register(rng, folder)
            as_of = rng.choice(generate.DATES)
            got, want = observed(CR.check(generate.write(folder, register), folder, as_of=as_of)), model(register, as_of)
            self.assertEqual(got["expired"], want["expired"], "seed %d" % seed)
            self.assertEqual(got["in_force"], want["in_force"], "seed %d" % seed)

    def test_an_open_item_needs_a_rule_in_force(self):
        """8b0dbdd、7a8e274、2026-12-13 作者定的规矩：open 条目引了过期的或被取代的规则、又没有引一份现行的
        （pending 不算现行），是问题。别的情况都不报。"""
        for seed, rng in generate.cases("open", runs=generate.RUNS * 2):
            folder = self.folder()
            register = generate.random_register(rng, folder)
            as_of = rng.choice(generate.DATES)
            got, want = observed(CR.check(generate.write(folder, register), folder, as_of=as_of)), model(register, as_of)
            self.assertEqual(got["no_rule"], want["no_rule"], "seed %d" % seed)
            self.assertEqual(got["superseded_only"], want["superseded_only"], "seed %d" % seed)
            self.assertEqual(got["superseded_pending"], want["superseded_pending"], "seed %d" % seed)

    def test_the_late_decision_reminder_is_for_ai_decisions_only(self):
        """8b0dbdd、7a8e274：AI 定的（decided）条目，决定日期晚于所引 in_force 来源的期限时提醒复核；
        委托人定的、关掉的（closed）、还没定的都不提醒。和核对基准日无关。"""
        for seed, rng in generate.cases("late"):
            folder = self.folder()
            register = generate.random_register(rng, folder)
            path = generate.write(folder, register)
            want = model(register, "2026-01-01")["late"]
            for as_of in ("2026-01-01", "2026-12-02"):
                self.assertEqual(observed(CR.check(path, folder, as_of=as_of))["late"], want, "seed %d" % seed)

    def test_line_endings_and_a_bom_do_not_change_the_result(self):
        """e47d737 一类：同一份文件另存成 CRLF、单独的 CR 或带 BOM，核对结果（摘要、原句、行号）不变。"""
        for seed, rng in generate.cases("newlines"):
            folder = self.folder()
            register = generate.random_register(rng, folder)
            path = generate.write(folder, register)
            before = CR.check(path, folder, as_of="2026-06-01")
            style = rng.choice(("\r\n", "\r"))
            bom = rng.random() < 0.5
            for file in list((folder / "rules").glob("*.md")) + list((folder / "texts").glob("*.md")):
                data = file.read_bytes().replace(b"\n", style.encode("ascii"))
                file.write_bytes((b"\xef\xbb\xbf" if bom else b"") + data)
            self.assertEqual(CR.check(path, folder, as_of="2026-06-01"), before, "seed %d" % seed)

    def test_check_never_raises_whatever_the_shape(self):
        """v1.0 的约定：登记表的形状再怪，check 也只返回结果，status 是 FAIL 当且仅当有 problems。
        list 和 collide 在命令行上不抛异常，退出码只有 0 和 1。"""
        for seed, rng in generate.cases("shapes", runs=generate.RUNS * 2):
            folder = self.folder()
            folder.mkdir()
            value = generate.random_json(rng)
            if isinstance(value, dict) and rng.random() < 0.7:
                value["schema"] = support.SCHEMA
            path = support.write_json(folder / "register.json", value)
            result = CR.check(path, folder, as_of="2026-06-01")
            self.assertIn(result["status"], ("OK", "FAIL"), "seed %d" % seed)
            self.assertEqual(result["status"] == "FAIL", bool(result["problems"]), "seed %d" % seed)
            for argv in (["list", str(path), "--status", "all", "--markdown"], ["list", str(path)],
                         ["collide", "--register", str(path), "--texts-root", str(folder), "x"]):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertIn(CR.main(argv), (0, 1), "seed %d %s" % (seed, argv))

    def test_collide_finds_exactly_the_lines_that_contain_the_word(self):
        """collide 的说明：按字面找，每一行一个词最多记一次，按成果、行号的顺序；--ignore-case 按 casefold 比。"""
        for seed, rng in generate.cases("collide"):
            folder = self.folder()
            register = generate.random_register(rng, folder)
            if not register["texts"]:
                continue
            path = generate.write(folder, register)
            words = rng.sample(generate.WORDS, 3)
            ignore = rng.random() < 0.5
            fold = (lambda s: s.casefold()) if ignore else (lambda s: s)
            result = CR.collide(path, folder, words, ignore)
            self.assertTrue(result["complete"], "seed %d" % seed)
            for word in words:
                want = []
                for tid, rel in register["texts"].items():
                    lines = (folder / rel).read_text(encoding="utf-8").split("\n")[:-1]
                    want += [(tid, n) for n, line in enumerate(lines, 1) if fold(word) in fold(line)]
                got = [(hit["text"], hit["line"]) for hit in result["words"][word]]
                self.assertEqual(got, want, "seed %d word %s" % (seed, word))
                for hit in result["words"][word]:
                    self.assertIn(fold(word), fold(hit["snippet"]), "seed %d" % seed)

    def test_the_checklist_keeps_every_value_on_its_line(self):
        """list --markdown：每条条目正好一行“- **”开头，值里的换行不会跑出列表项。"""
        for seed, rng in generate.cases("listing"):
            folder = self.folder()
            register = generate.random_register(rng, folder)
            for item in register["items"]:
                if rng.random() < 0.5:
                    item["title"] = rng.choice(("一\n二", "三\r\n四", "五\r六", "\n- **假条目**"))
            path = generate.write(folder, register)
            text = CR.listing(path, "all", True)
            self.assertNotIn("\r", text, "seed %d" % seed)
            heads = [line for line in text.split("\n") if line.startswith("- **")]
            self.assertEqual(len(heads), len(register["items"]), "seed %d" % seed)
            self.assertTrue(all(line == "" or line.startswith(("## ", "- ", "  - ", "没有。"))
                                for line in text.split("\n")), "seed %d\n%s" % (seed, text))


if __name__ == "__main__":
    unittest.main()
