"""文档、模板和脚本里的几处说法前后一致：登记表的 schema 名、原文标记的两种写法。

只读几处固定位置上跟着发布附件走的文件（.github/、docs/releases/ 这类不进附件的不读），解压出来的附件里也能跑。
工作树里另外放的目录（比如照例子说明复制出来的一份例子，或者自己项目的文件）不读。
"""

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import support  # noqa: E402

EXAMPLE_DATA = support.EXAMPLES / "help-center"
SOURCE_NOTES = {support.REPO / "docs" / "source.md", support.REPO / "en" / "docs" / "source.md"}
# 给人看的文件（文档、模板、脚本）放在这几处。docs/releases/ 不在 docs/*.md 里：发布说明只在仓库里，不进附件。
# examples/ 下只看 examples/README.md：例子的规则文件本身带着标记行，那是数据，不是讲标记的文字。
SHIPPED = ("README.md", "README.en.md", "CHANGELOG.md", "CONSTITUTION.md", "CARD.md", "docs/*.md", "en/**/*.md",
           "templates/*.json", "scripts/*.py", "examples/README.md")


def shipped_files(*suffixes, root=support.REPO):
    """root 下 SHIPPED 列的文件里，后缀是 suffixes 之一的，按路径排好。"""
    found = set()
    for pattern in SHIPPED:
        found.update(path for path in root.glob(pattern) if path.is_file() and path.suffix in suffixes)
    return sorted(found)


class Wording(unittest.TestCase):
    def test_the_old_schema_name_is_only_in_the_source_notes(self):
        # 工坊的登记表叫 rule-conflicts/1；这里格式不同，另起名 conflict-register/1。旧名只在来源说明里提一次。
        files = shipped_files(".md", ".json", ".py")
        self.assertTrue(files)
        for path in files:
            text = path.read_text(encoding="utf-8")
            with self.subTest(path=str(path.relative_to(support.REPO))):
                if path in SOURCE_NOTES:
                    self.assertIn("rule-conflicts/1", text)
                    self.assertIn("conflict-register/1", text)
                else:
                    self.assertNotIn("rule-conflicts/1", text)
        register = (EXAMPLE_DATA / "conflict-register.json").read_text(encoding="utf-8")
        self.assertIn('"schema": "conflict-register/1"', register)

    def test_every_page_that_names_the_marker_names_both_spellings(self):
        named = 0
        for path in shipped_files(".md", ".json", ".py"):
            text = path.read_text(encoding="utf-8")
            if support.MARKER in text or support.MARKER_EN in text:
                named += 1
                with self.subTest(path=str(path.relative_to(support.REPO))):
                    self.assertIn(support.MARKER, text)
                    self.assertIn(support.MARKER_EN, text)
        self.assertGreaterEqual(named, 8)

    def test_other_folders_in_the_working_tree_are_not_read(self):
        # 照 examples/README.md 复制一份例子放在 examples/ 下，或者把自己项目的文件放进仓库目录，
        # 这些文件里的标记行是数据，只写了中文写法也不能让这里的测试失败。
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("docs/usage.md", "examples/README.md", "examples/hc5/rules/writing-guide.md",
                         "my-project/rules/guide.md", "docs/releases/v9.md", "tests/notes.md"):
                support.write_text(root / name, support.MARKER + "\n")
            found = [path.relative_to(root).as_posix() for path in shipped_files(".md", root=root)]
        self.assertEqual(found, ["docs/usage.md", "examples/README.md"])

    def test_the_docs_say_the_first_marker_counts(self):
        for name, needle in (("docs/conflict-resolution.md", "以文件里第一处出现的那一行为准"),
                             ("en/docs/conflict-resolution.md", "the first one in the file counts")):
            with self.subTest(name=name):
                self.assertIn(needle, (support.REPO / name).read_text(encoding="utf-8"))

    def test_the_field_table_explains_strength(self):
        doc = (support.REPO / "docs" / "conflict-resolution.md").read_text(encoding="utf-8")
        for needle in ("| 规则 | `strength` |", "`must`", "`should`"):
            self.assertIn(needle, doc)


class CardAndSteps(unittest.TestCase):
    def test_the_card_is_under_5000_bytes(self):
        # 中英文的首页和“怎么用”都说卡片不到 5000 字节，可以整页贴进 AI 的项目指令。
        # 按 LF 换行量：Windows 上检出成 CRLF 时每行多一个字节，贴进 AI 的内容并没有变多
        # （2026-11-15 第一次在 GitHub 的 Windows 上跑 CI 时，就是这样多出了 47、49 个字节）。
        for name in ("CARD.md", "en/CARD.md"):
            with self.subTest(name=name):
                data = (support.REPO / name).read_bytes().replace(b"\r\n", b"\n")
                self.assertLess(len(data), 5000)

    def test_showcase_embedded_cards_match_card_files(self):
        import json as _json
        app_js = (support.REPO / "docs" / "app.js").read_text(encoding="utf-8")
        for var_name, rel_path in (("CARD_TEXT_ZH", "CARD.md"), ("CARD_TEXT_EN", "en/CARD.md")):
            with self.subTest(var_name=var_name):
                prefix = f"  const {var_name} = "
                matches = [line for line in app_js.splitlines() if line.startswith(prefix)]
                self.assertEqual(len(matches), 1, var_name)
                literal = matches[0][len(prefix):].rstrip(";")
                embedded = _json.loads(literal)
                disk = (support.REPO / rel_path).read_text(encoding="utf-8").replace("\r\n", "\n")
                self.assertEqual(embedded, disk)

    def test_the_version_is_the_same_wherever_it_is_shown(self):
        # v1.1 发布时封面图上还写着 v1.0。版本以 CONSTITUTION.md 的版本行为准，别处显示的要和它一样。
        import re as _re
        found = _re.search(r"^版本：(v\d+(?:\.\d+)+)（", (support.REPO / "CONSTITUTION.md").read_text(encoding="utf-8"), _re.M)
        self.assertIsNotNone(found)
        version = found.group(1)
        shown = (
            ("CARD.md", "一页卡片（%s）" % version),
            ("en/CARD.md", "One-Page Card (%s)" % version),
            ("en/CONSTITUTION.md", "Version: %s (" % version),
            ("CHANGELOG.md", "\n## %s（" % version),
            ("README.md", 'alt="版本 %s"' % version),
            ("README.md", "本仓库的中文正本为 %s，" % version),
            ("README.en.md", 'alt="Version %s"' % version),
            ("README.en.md", "The authoritative Chinese text, %s, " % version),
            ("CONSTITUTION.md", "改写自本宪法 %s（" % version),
            ("en/CONSTITUTION.md", "this constitution %s (" % version),
            ("docs/usage.md", "改写自本宪法 %s（" % version),
            ("en/docs/usage.md", "this constitution %s (" % version),
            ("docs/index.html", "<title>AI 协作宪法 %s · " % version),
            ("docs/app.js", 'docTitle: "AI Collaboration Constitution %s · ' % version),
            ("docs/images/cover.svg", "AI 协作宪法 %s<" % version),
            ("docs/images/cover-en.svg", "AI Collaboration Constitution %s<" % version),
            ("docs/images/home/badge-version.svg", ">%s</text>" % version),
            ("docs/images/home/badge-version-en.svg", ">%s</text>" % version),
        )
        for name, needle in shown:
            with self.subTest(name=name, needle=needle):
                text = (support.REPO / name).read_text(encoding="utf-8").replace("\r\n", "\n")
                self.assertIn(needle, text)

    def test_the_test_count_is_the_same_wherever_it_is_shown(self):
        # 首页、徽标和展示页都写着这一版有多少项测试，以首页徽标的说明文字为准。
        # 只核几处一致，不和实际项数比：没发布的改动会加测试，首页写的是已发布的那一版。
        import re as _re
        found = _re.search(r'alt="测试 (\d+) 项"', (support.REPO / "README.md").read_text(encoding="utf-8"))
        self.assertIsNotNone(found)
        count = found.group(1)
        shown = (
            ("README.md", " 共 %s 项测试，" % count),
            ("README.en.md", 'alt="%s tests"' % count),
            ("README.en.md", " has %s tests; " % count),
            ("docs/index.html", ">%s 项校验测试<" % count),
            ("docs/app.js", '"%s 项校验测试"' % count),
            ("docs/app.js", 'title: "%s 项测试：' % count),
            ("docs/app.js", " 共 %s 项测试，" % count),
            ("docs/app.js", '"%s Checker Tests"' % count),
            ("docs/app.js", 'title: "%s tests: ' % count),
            ("docs/app.js", " has %s tests; " % count),
            ("docs/images/home/badge-tests.svg", ">%s 项</text>" % count),
            ("docs/images/home/badge-tests-en.svg", ">%s</text>" % count),
        )
        for name, needle in shown:
            with self.subTest(name=name, needle=needle):
                self.assertIn(needle, (support.REPO / name).read_text(encoding="utf-8"))

    def test_the_reread_rule_is_in_the_text_and_on_the_card(self):
        # 压缩以后要重读原文：宪法写全，卡片要有一句。卡片精简过字数，免得以后被挤掉。
        for name, needles in (("CONSTITUTION.md", ("**摘要替代不了原文。**", "核不到的不算数", "不算数")),
                              ("CARD.md", ("对话压缩、换会话后，先重读本卡",)),
                              ("en/CONSTITUTION.md", ("**A summary does not replace the original.**",
                                                      "counts only once it has been checked at the source it names")),
                              ("en/CARD.md", ("After compaction or in a new session, reread this card",))):
            text = (support.REPO / name).read_text(encoding="utf-8")
            for needle in needles:
                with self.subTest(name=name, needle=needle):
                    self.assertIn(needle, text)

    def test_the_three_v13_passages_are_in_both_languages(self):
        # v1.3 补的三处：能都照做的不算打架、拦路的规则照样算数、授权转手不会变大。卡片只留第一处。
        for name, needles in (("CONSTITUTION.md", ("**先看能不能都照做。**", "**拦路的规则照样算数。**", "授权转手不会变大")),
                              ("CARD.md", ("能都照做的不算打架",)),
                              ("en/CONSTITUTION.md", ("**First, see whether both can be followed.**",
                                                      "**A rule that stands in the way still counts.**",
                                                      "Authorization does not grow as it is passed on")),
                              ("en/CARD.md", ("if both can be followed, no conflict",))):
            text = (support.REPO / name).read_text(encoding="utf-8")
            for needle in needles:
                with self.subTest(name=name, needle=needle):
                    self.assertIn(needle, text)

    def test_both_reference_pages_cite_the_same_sources(self):
        import re as _re
        links = [sorted(_re.findall(r"\]\((https?://[^)]+)\)", (support.REPO / name).read_text(encoding="utf-8")))
                 for name in ("docs/references.md", "en/docs/references.md")]
        self.assertGreater(len(links[0]), 15)
        self.assertEqual(*links)

    def test_the_five_steps_keep_their_numbers(self):
        # 登记表里 AI 定的条目写 rule_applied 1 至 4，第 5 步只能由委托人定；脚本认的是这个编号。
        steps = ("委托人最新的明确决定", "核实过的规定胜过没核实的描述", "专门的胜过通用的", "同样具体的，日期新的胜过旧的",
                 "还定不了的，两条都不执行")
        for name in ("CONSTITUTION.md", "CARD.md"):
            text = (support.REPO / name).read_text(encoding="utf-8")
            section = text.split("同一层之内", 1)[1]
            with self.subTest(name=name):
                for number, step in enumerate(steps, 1):
                    self.assertIn("\n%d. **%s" % (number, step), section)


if __name__ == "__main__":
    unittest.main()
