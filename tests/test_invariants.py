"""脚本里没写成文字、但处处依赖的不变量：能穷举的在小范围内穷举（有界穷举，范围内等于证明），
不能穷举的用随机例子核；不成立的写出可重现的反例。

  I1  superseded_by 链：顺着 superseded_by 找，check 不报问题，当且仅当最后落到一份不是 superseded 的已登记来源、
      中途不绕圈。3 份来源的全部组合穷举（状态 3^3 × 指向 5^3 = 3375 种）；链的循环每走一步 seen 多一个、
      不超过来源总数，所以一定停。更长的链、环和岔路用随机例子和“逐份从头追”的笨办法对照；
      用调用次数（不用时间）确认工作量随来源数按比例增长，不是按平方。
  I2  过期随基准日单调：基准日往后挪，过期的来源只增不减；同一天不算过期。全部日期组合穷举。
  I3  不带 expires、也不给 --as-of 的登记表，结果和“今天”是哪天无关。
  I4  没有标记行、UTF-8、LF、没有 BOM 的文件，记的摘要就是文件字节的 sha256（和 sha256sum 一样）；
      标记行之前的字改了，摘要不变；两种标记都出现时以第一处为准。
  I5  计数：counts 各项之和等于 status 合法的条目数；kinds 各项之和等于 kind 合法的条目数；
      sources 里 in_force + expired 正好是 status 为 in_force 的来源数。
  I6  给 open 条目添一项引现行来源（in_force、没过期）的 sides，不会多出任何问题。
  I7  同一份输入跑两遍，结果一样（不依赖字典顺序、文件系统的列目录顺序等）。
  I8  过了期限的和被取代的一样，不算现行的来源；open 条目引了这两种之一，就要至少引一份现行的（pending 不算）。
      84 种组合穷举。原来 [pending, 被取代的] 不报、[pending, 过期的] 报，是反例；v1.1.2 起两种都报。
"""

from datetime import date
import hashlib
import itertools
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate  # noqa: E402
import support  # noqa: E402

CR = generate.load_script()
CHAIN_PROBLEM = "superseded_by 顺着找下去"


def external(sid, status, superseded_by=None, expires=None):
    entry = {"id": sid, "title": sid, "version": "1", "date": "2026-01-01", "status": status, "external": True}
    if superseded_by is not None:
        entry["superseded_by"] = superseded_by
    if expires is not None:
        entry["expires"] = expires
    return entry


def register_of(sources, items=()):
    return {"schema": support.SCHEMA, "project": "不变量", "updated": "2026-01-01", "sources": list(sources),
            "items": list(items)}


def open_item(iid, cited):
    return {"id": iid, "kind": "conflict", "title": iid, "status": "open", "ask": "？", "meanwhile": "先不动。",
            "sides": [{"source": sid, "where": "第一条"} for sid in cited]}


class Invariants(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def run_check(self, register, **options):
        return CR.check(support.write_json(self.dir / "register.json", register), **options)

    def test_i1_superseded_chains_exhaustively(self):
        ids = ("a", "b", "c")
        targets = ids + ("missing", None)
        cases = 0
        for statuses in itertools.product(("in_force", "superseded", "pending"), repeat=3):
            for pointers in itertools.product(targets, repeat=3):
                sources = [external(sid, status, pointer if status == "superseded" else None)
                           for sid, status, pointer in zip(ids, statuses, pointers)]
                by_id = {s["id"]: s for s in sources}
                want = set()
                for s in sources:
                    if s["status"] != "superseded" or s.get("superseded_by") not in by_id:
                        continue   # 没写或指向不存在的，由别的问题报，不算链的问题
                    seen, current = {s["id"]}, s["superseded_by"]
                    while current in by_id and by_id[current]["status"] == "superseded" and current not in seen:
                        seen.add(current)
                        current = by_id[current].get("superseded_by")
                    if current not in by_id or current in seen or by_id[current]["status"] == "superseded":
                        want.add(s["id"])
                got = {p.split(" ")[1].split("：")[0] for p in self.run_check(register_of(sources))["problems"]
                       if CHAIN_PROBLEM in p}
                self.assertEqual(got, want, (statuses, pointers))
                cases += 1
        self.assertEqual(cases, 3 ** 3 * 5 ** 3)

    def test_i2_expiry_is_monotone_in_the_reference_date(self):
        dates = generate.DATES
        sources = [external("e%d" % k, "in_force", expires=d) for k, d in enumerate(dates)]
        previous = []
        for as_of in sorted(dates):
            expired = self.run_check(register_of(sources), as_of=as_of)["sources"]["expired"]
            self.assertTrue(set(previous) <= set(expired), as_of)
            self.assertEqual(expired, ["e%d" % k for k, d in enumerate(dates) if d < as_of], as_of)
            previous = expired

    def test_i3_without_expires_the_date_does_not_matter(self):
        for seed, rng in generate.cases("no-expires"):
            folder = self.dir / str(seed)
            register = generate.random_register(rng, folder)
            for source in register["sources"]:
                source.pop("expires", None)
            path = generate.write(folder, register)
            first = CR.check(path, folder, today=date(2026, 1, 1))
            self.assertEqual(CR.check(path, folder, today=date(2030, 12, 31)), first, "seed %d" % seed)
            self.assertNotIn("reference_date", first["sources"], "seed %d" % seed)

    def test_i4_the_digest_is_the_file_digest_or_the_part_after_the_first_marker(self):
        for seed, rng in generate.cases("digest"):
            text = generate.body(rng, rng.randint(0, 5))
            path = support.write_text(self.dir / "plain.md", text)
            self.assertEqual(CR.original_sha256(CR.original_part(CR.read_text(path))),
                             hashlib.sha256(path.read_bytes()).hexdigest(), "seed %d" % seed)
            first, second = rng.sample((support.MARKER, support.MARKER_EN), 2)
            marked = generate.sentence(rng) + "\n  " + first + " \n" + text + second + "\n"
            other_note = "另一段加注\n" + "  " + first + " \n" + text + second + "\n"
            self.assertEqual(CR.original_part(marked), text + second + "\n", "seed %d" % seed)
            self.assertEqual(CR.original_sha256(CR.original_part(marked)),
                             CR.original_sha256(CR.original_part(other_note)), "seed %d" % seed)

    def test_i5_the_counts_add_up(self):
        for seed, rng in generate.cases("counts"):
            folder = self.dir / str(seed)
            register = generate.random_register(rng, folder)
            for item in register["items"]:
                roll = rng.random()
                if roll < 0.1:
                    item["status"] = "pending"
                elif roll < 0.2:
                    item["kind"] = "bug"
            result = CR.check(generate.write(folder, register), folder, as_of=rng.choice(generate.DATES))
            items = register["items"]
            self.assertEqual(sum(result["counts"].values()),
                             sum(1 for i in items if i["status"] in CR.ITEM_STATUS), "seed %d" % seed)
            self.assertEqual(sum(result["kinds"].values()), sum(1 for i in items if i["kind"] in CR.KINDS),
                             "seed %d" % seed)
            sources = result["sources"]
            self.assertEqual(sources["in_force"] + len(sources["expired"]),
                             sum(1 for s in register["sources"] if s["status"] == "in_force"), "seed %d" % seed)

    def test_i6_citing_a_rule_in_force_never_adds_a_problem(self):
        for seed, rng in generate.cases("monotone"):
            folder = self.dir / str(seed)
            register = generate.random_register(rng, folder)
            register["sources"].append(external("live", "in_force"))
            path = generate.write(folder, register)
            before = set(CR.check(path, folder, as_of="2026-06-01")["problems"])
            for item in register["items"]:
                if item["status"] == "open":
                    item["sides"].append({"source": "live", "where": "第一条"})
            after = set(CR.check(generate.write(folder, register), folder, as_of="2026-06-01")["problems"])
            self.assertTrue(after <= before, ("seed %d" % seed, after - before))

    def test_i7_the_same_input_gives_the_same_result(self):
        for seed, rng in generate.cases("deterministic", runs=50):
            folder = self.dir / str(seed)
            path = generate.write(folder, generate.random_register(rng, folder))
            self.assertEqual(CR.check(path, folder, as_of="2026-06-01"), CR.check(path, folder, as_of="2026-06-01"))
            self.assertEqual(CR.listing(path, "all", True), CR.listing(path, "all", True))

    def test_i8_expired_counts_as_superseded(self):
        """I8：open 条目引的来源里，把过了期限的换成被取代的（或反过来），报不报“没有现行规则”不变；
        都要至少有一份现行的（in_force、没过期），pending 不算。引 1 至 3 份来源、每份取 4 种状态之一，
        全部 84 种组合穷举。原来 [pending, 被取代的] 不报、[pending, 过期的] 报，是反例；
        v1.1.2 起两种都报。"""
        kinds = ("in_force", "expired", "superseded", "pending")

        def flagged(combo):
            sources = [external("n", "in_force")]
            for k, kind in enumerate(combo):
                if kind == "expired":
                    sources.append(external("x%d" % k, "in_force", expires="2026-01-01"))
                elif kind == "superseded":
                    sources.append(external("x%d" % k, "superseded", superseded_by="n"))
                else:
                    sources.append(external("x%d" % k, kind))
            item = open_item("C-1", ["x%d" % k for k in range(len(combo))])
            problems = self.run_check(register_of(sources, [item]), as_of="2026-06-01")["problems"]
            for problem in problems:
                if "只有被取代的和委托人还没定的" in problem:  # 这一条要写明怎么改
                    for way in ("把现行的那一份也写进 sides", "旧版的 status 改回 in_force、去掉 superseded_by", "关掉这一条"):
                        self.assertIn(way, problem)
            return any("C-1 是 open，但" in p for p in problems)

        cases = 0
        for size in (1, 2, 3):
            for combo in itertools.product(kinds, repeat=size):
                swapped = tuple("superseded" if k == "expired" else k for k in combo)
                want = ("expired" in combo or "superseded" in combo) and "in_force" not in combo
                self.assertEqual(flagged(combo), want, combo)
                self.assertEqual(flagged(combo), flagged(swapped), (combo, swapped))
                cases += 1
        self.assertEqual(cases, 4 + 16 + 64)


class LongChains(unittest.TestCase):
    """I1 的推广：来源多的时候。"""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def check(self, sources):
        return CR.check(generate.write(self.dir, register_of(sources)), as_of="2026-06-01")

    def test_i1_same_as_walking_from_every_source(self):
        for seed, rng in generate.cases("superseded-graphs", 600):
            ids = ["s%d" % k for k in range(rng.randint(1, 12))]
            sources = []
            for k, sid in enumerate(ids):
                if rng.random() < 0.75:
                    target = rng.choice(ids + ["nope"] + [ids[(k + 1) % len(ids)]] * 12)
                    sources.append(external(sid, "superseded", target))
                else:
                    sources.append(external(sid, rng.choice(("in_force", "pending")),
                                            expires=rng.choice((None, "2026-01-01", "2026-12-01"))))
            by_id = {entry["id"]: entry for entry in sources}
            broken, expired = [], []
            for sid in ids:
                seen, current = set(), sid
                while current in by_id and current not in seen and by_id[current]["status"] == "superseded":
                    seen.add(current)
                    current = by_id[current]["superseded_by"]
                if sid not in seen or by_id[sid]["superseded_by"] not in by_id:
                    continue
                if current not in by_id or current in seen:
                    broken.append(sid)
                elif by_id[current]["status"] == "in_force" and by_id[current].get("expires") == "2026-01-01":
                    expired.append((sid, current))
            result = self.check(sources)
            self.assertEqual([p.split("：")[0][3:] for p in result["problems"] if CHAIN_PROBLEM in p], broken, seed)
            self.assertEqual([(w.split("：")[0][3:], w.split("落到 ")[1].split("，")[0])
                              for w in result["warnings"] if CHAIN_PROBLEM in w], expired, seed)

    def test_i1_a_link_of_the_wrong_type_in_the_middle(self):
        """中间一份的 superseded_by 写成列表、对象：只算断了，照常核完，不是“核到一半停了”。"""
        for wrong in ([], ["s2"], {"id": "s2"}, 1, True):
            with self.subTest(wrong=wrong):
                result = self.check([external("s0", "superseded", "s1"), external("s1", "superseded", wrong),
                                     external("s2", "in_force")])
                self.assertEqual(len([p for p in result["problems"] if "来源 s0：" + CHAIN_PROBLEM in p]), 1)
                self.assertEqual(result["sources"]["superseded"], 2)

    def test_i1_work_grows_in_proportion(self):
        def calls(n, last, step, reported):
            sources = [external("s%d" % k, "superseded", "s%d" % (k + 1)) for k in range(n - 1)]
            sources.append(external("s%d" % (n - 1), *last))
            path, count = generate.write(self.dir, register_of(sources[::step])), [0]

            def note(frame, event, arg):
                count[0] += 1
            sys.setprofile(note)
            try:
                result = CR.check(path)
            finally:
                sys.setprofile(None)
            self.assertEqual(sum(CHAIN_PROBLEM in p for p in result["problems"]), reported(n))
            return count[0]
        for last, reported in ((("in_force",), lambda n: 0), (("superseded", "s0"), lambda n: n),   # 落得到、绕成圈
                               (("superseded", "nope"), lambda n: n - 1)):   # 断了：最后一份报的是“不在 sources 里”
            for step in (1, -1):   # 顺着登记、倒着登记
                with self.subTest(last=last, step=step):
                    self.assertLess(calls(3000, last, step, reported), 2.5 * calls(1500, last, step, reported))


if __name__ == "__main__":
    unittest.main()
