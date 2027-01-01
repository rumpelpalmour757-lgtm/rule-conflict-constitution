#!/usr/bin/env python3
"""把版本号、日期、测试项数、卡片原文和示例登记表同步到各处显示的地方。只用标准库，Python 3.9 起能跑。

  python3 -I -B tools/sync_docs.py             改写，并列出改了哪些文件
  python3 -I -B tools/sync_docs.py --check     只核对，不写文件
  python3 -I -B tools/sync_docs.py --tests N   先把首页徽标上的测试项数定为 N，再同步
  python3 -I -B tools/sync_docs.py --check --expect-version vX.Y
                                               再核这份仓库是不是 vX.Y（发布工作流用）

以这几处为准，要改就改这里，别处由脚本跟着改：
  版本号和日期   CONSTITUTION.md 的“版本：”一行
  测试项数       README.md 徽标的说明文字（写的是已发布的那一版，不和现在的实际项数比）
  卡片           CARD.md、en/CARD.md（原文和字节数进展示页）
  示例登记表     examples/help-center/conflict-register.json（内容、条数和最后一条的编号进展示页和首页）

验证记录不自动改。“v1.3 共 151 项测试，某日在 Linux 上跑过，全部通过”这类话说的是发生过的事，
换个版本号就成了没发生的事（宪法第一节第 2 层）。这些地方脚本只核对版本号、项数和日期，对不上的列出来：
跑的日期不能早于这一版的日期，几处要写同一天。由人跑过测试以后照实改整句，不只改版本号。
CHANGELOG.md 和 docs/releases/ 同理，由人写。

出新版的次序：
  1. 改 CONSTITUTION.md 的版本行；CHANGELOG.md 的“未发布”改成“## vX.Y（日期）”；写 docs/releases/vX.Y.md。
  2. 跑全部测试，记下末尾“Ran N tests”的 N；python3 -I -B tools/sync_docs.py --tests N。
  3. 再跑全部测试。这时只剩验证记录没改，不拦测试。
  4. 照实改验证记录，以及 docs/app.js 里紧挨着的那句“vX.Y 改了什么、谁审过”（每版写法不同，脚本不核）。
  5. python3 -I -B tools/sync_docs.py --check --expect-version vX.Y 退出 0，再发布；发布工作流也会核。
和上一版同一天发布时，脚本看不出跑测试的日期是不是忘了改，要自己留意。

每一处都按前后文字定位，必须正好找到一处；找不到或找到几处，就报出来，一个文件也不写。

退出码：0 都一致（或已经改好）；1 有要人处理的，或 --check 发现不一致，或没写成；2 命令用法不对。
"""

import argparse
from datetime import date, timedelta
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
CARD_LIMIT = 5000   # 各处都写“不到 5000 字节”
TOKENS = {
    "version": r"v[0-9]+(?:\.[0-9]+)+",
    "date": r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
    "ran": r"[0-9]{4}-[0-9]{2}-[0-9]{2}",   # 验证记录里跑测试的日期
    "tests": r"[0-9]+",
    "items": r"[0-9]+", "open": r"[0-9]+", "decided": r"[0-9]+", "closed": r"[0-9]+",   # 示例登记表的条数
    "last": r"HC-[0-9]+",   # 示例登记表最后一条的编号
    "zh_bytes": r"[0-9,]+",
    "en_bytes": r"[0-9,]+",
}
SLOT = re.compile(r"\{(%s)\}" % "|".join(TOKENS))
VERSION_LINE = re.compile(r"^版本：(%(version)s)（(%(date)s)）" % TOKENS, re.M)
TESTS_ALT = ("README.md", 'alt="测试 {tests} 项"')

REGISTER = "examples/help-center/conflict-register.json"
# 展示页 docs/app.js 里整行嵌入的数据：变量名、来源文件。
EMBEDDED = (("CARD_TEXT_ZH", "CARD.md"), ("CARD_TEXT_EN", "en/CARD.md"),
            ("CONFLICT_REGISTER", REGISTER))

# 自动改的地方：文件、带 {…} 的前后文字。
AUTO = (
    ("CARD.md", "# AI 协作宪法：一页卡片（{version}）"),
    ("CARD.md", "\n{date} 版的摘要，"),
    ("en/CARD.md", "One-Page Card ({version})"),
    ("en/CARD.md", "Summary of {version} ({date}) with"),
    ("CONSTITUTION.md", "写明改写自本宪法 {version}（"),
    ("en/CONSTITUTION.md", "\nVersion: {version} ({date})."),
    ("en/CONSTITUTION.md", "adapted from this constitution {version} ("),
    ("docs/usage.md", "比如“{version} 的法务团队改写本"),
    ("docs/usage.md", "并写明改写自本宪法 {version}（"),
    ("docs/usage.md", "名字，写明改写自本宪法 {version}（"),
    ("en/docs/usage.md", "adapted version of {version}, edition 1"),
    ("en/docs/usage.md", "and state that it is adapted from this constitution {version} ("),
    ("en/docs/usage.md", "new name, state that it is adapted from this constitution {version} ("),
    TESTS_ALT,
    ("README.md", 'alt="版本 {version}"'),
    ("README.md", "本仓库的中文正本为 {version}，"),
    ("README.en.md", 'alt="Version {version}"'),
    ("README.en.md", 'alt="{tests} tests"'),
    ("README.en.md", "The authoritative Chinese text, {version}, "),
    ("README.md", "HC-01~{last} 示例案例"),
    ("README.en.md", "HC-01–{last} example cases"),
    ("docs/images/cover.svg", ">AI 协作宪法 {version}<"),
    ("docs/images/cover-en.svg", ">AI Collaboration Constitution {version}<"),
    ("docs/images/home/badge-version.svg", 'aria-label="版本 {version}"'),
    ("docs/images/home/badge-version.svg", ">{version}</text>"),
    ("docs/images/home/badge-version-en.svg", 'aria-label="Version {version}"'),
    ("docs/images/home/badge-version-en.svg", ">{version}</text>"),
    ("docs/images/home/badge-tests.svg", 'aria-label="测试 {tests} 项"'),
    ("docs/images/home/badge-tests.svg", ">{tests} 项</text>"),
    ("docs/images/home/badge-tests-en.svg", 'aria-label="Tests {tests}"'),
    ("docs/images/home/badge-tests-en.svg", ">{tests}</text>"),
    ("docs/index.html", "<title>AI 协作宪法 {version} · "),
    ("docs/index.html", ">{version} · MIT</span>"),
    ("docs/index.html", 'id="heroEyebrow">AI 协作宪法 · {version} · '),
    ("docs/index.html", "可用脚本核对的 AI 协作宪法（{version}，"),
    ("docs/index.html", "（中文 {zh_bytes} B / 英文 {en_bytes} B，LF）"),
    ("docs/index.html", ">{tests} 项校验测试<"),
    ("docs/index.html", "HC-01~{last} 示例案例"),
    ("docs/index.html", "帮助中心示例案例（HC-01 ~ {last}）"),
    ("docs/index.html", "conflict-register/1 · {items} 条<"),
    ("docs/index.html", "<strong>AI 协作宪法 {version}</strong>"),
    ("docs/app.js", 'docTitle: "AI 协作宪法 {version} · '),
    ("docs/app.js", 'heroEyebrow: "AI 协作宪法 · {version} · '),
    ("docs/app.js", "可用脚本核对的 AI 协作宪法（{version}，"),
    ("docs/app.js", "（中文 {zh_bytes} B / 英文 {en_bytes} B，LF）"),
    ("docs/app.js", '"{tests} 项校验测试"'),
    ("docs/app.js", "<strong>AI 协作宪法 {version}</strong>"),
    ("docs/app.js", "HC-01~{last} 示例案例"),
    ("docs/app.js", "帮助中心示例案例（HC-01 ~ {last}）"),
    ("docs/app.js", "{items} 条示例条目"),
    ("docs/app.js", 'all: "全部 ({items})",\n        open: "待委托人定 open ({open})",\n'
                    '        decided: "已定 decided ({decided})",\n        closed: "已关闭 closed ({closed})"'),
    ("docs/app.js", 'docTitle: "AI Collaboration Constitution {version} · '),
    ("docs/app.js", 'heroEyebrow: "AI COLLABORATION CONSTITUTION · {version} · '),
    ("docs/app.js", "constitution for handing work to AI ({version}; "),
    ("docs/app.js", "(ZH {zh_bytes} B / EN {en_bytes} B, LF-normalized)"),
    ("docs/app.js", '"{tests} Checker Tests"'),
    ("docs/app.js", "<strong>AI Collaboration Constitution {version}</strong>"),
    ("docs/app.js", "Worked Examples: Help Center (HC-01 to {last})"),
    ("docs/app.js", "{items} example items"),
    ("docs/app.js", "HC-01 to {last} cases"),
    ("docs/app.js", 'all: "All ({items})",\n        open: "Pending principal: open ({open})",\n'
                    '        decided: "Decided ({decided})",\n        closed: "Closed ({closed})"'),
)

# 验证记录：只核对，不改。
RECORDS = (
    ("README.md", "**登记表脚本。** {version} 共 {tests} 项测试，{ran} 在"),
    ("README.en.md", "**Register checker.** {version} has {tests} tests; on {ran} they were run"),
    ("docs/app.js", 'title: "{tests} 项测试：{version} 在'),
    ("docs/app.js", '"{version} 共 {tests} 项测试，{ran} 在'),
    ("docs/app.js", 'title: "{tests} tests: {version} run'),
    ("docs/app.js", '"{version} has {tests} tests; on {ran} they were run'),
)


class Problem(Exception):
    """没法同步；str(error) 是给人看的原因。"""


def locate(text, name, template):
    """按前后文字找到唯一的一处，返回匹配结果；各个 {…} 依次是第 1、2……组。"""
    pattern, last = "", 0
    for slot in SLOT.finditer(template):
        pattern += re.escape(template[last:slot.start()]) + "(%s)" % TOKENS[slot.group(1)]
        last = slot.end()
    pattern += re.escape(template[last:])
    found = list(re.finditer(pattern, text))
    if len(found) != 1:
        raise Problem("%s：应当正好有一处“%s”，找到 %d 处；改了这句话的，也要改 tools/sync_docs.py"
                      % (name, template.strip(), len(found)))
    return found[0]


def filled(template, values):
    return SLOT.sub(lambda slot: values[slot.group(1)], template)


class Files:
    """读进来的文件（换行统一成 LF）和改过以后的样子；write() 之前不碰磁盘。"""

    def __init__(self, root):
        self.root, self.old, self.new = Path(root), {}, {}

    def __getitem__(self, name):
        if name not in self.new:
            try:
                text = (self.root / name).read_bytes().decode("utf-8").replace("\r\n", "\n")
            except (OSError, UnicodeDecodeError) as error:
                raise Problem("读不了 %s（%s）" % (name, error))
            self.old[name] = self.new[name] = text
        return self.new[name]

    def __setitem__(self, name, text):
        self[name]   # 先读进来，才知道改没改
        self.new[name] = text

    def changed(self):
        return sorted(name for name in self.new if self.new[name] != self.old[name])

    def write(self):
        data = {name: self.new[name].encode("utf-8") for name in self.changed()}   # 先全部编好码，再动磁盘
        done = []
        for name, content in data.items():
            try:
                (self.root / name).write_bytes(content)
            except OSError as error:
                raise Problem("写到一半停了：%s 写不进去（%s）；已经写好的：%s。处理好再跑一遍就行"
                              % (name, error, "、".join(done) or "没有"))
            done.append(name)


def read_register(files):
    """示例登记表，和展示页上要写的条数、最后一条的编号。"""
    try:
        register = json.loads(files[REGISTER])
        json.dumps(register, ensure_ascii=False).encode("utf-8")   # 不成对的 \\ud83d 这类写不出来
        items = register["items"]
        states = [item["status"] for item in items]
        last = items[-1]["id"]
    except (ValueError, TypeError, KeyError, IndexError) as error:
        raise Problem("%s 读不了或形状不对（%s: %s）" % (REGISTER, type(error).__name__, error))
    if not re.fullmatch(TOKENS["last"], str(last)):
        raise Problem("%s 最后一条的编号不是 HC- 加数字：%s" % (REGISTER, last))
    numbers = {state: str(states.count(state)) for state in ("open", "decided", "closed")}
    return register, dict(numbers, items=str(len(items)), last=last)


def embed(files, variable, value):
    """把内容写成 docs/app.js 里的一行 const。"""
    prefix = "  const %s = " % variable
    lines = files["docs/app.js"].split("\n")
    at = [number for number, line in enumerate(lines) if line.startswith(prefix)]
    if len(at) != 1:
        raise Problem("docs/app.js：应当正好有一行“%s…”，找到 %d 行" % (prefix.strip(), len(at)))
    lines[at[0]] = prefix + json.dumps(value, ensure_ascii=False) + ";"
    files["docs/app.js"] = "\n".join(lines)


def sync(files, tests=None):
    """在内存里改好 files，返回要人改的验证记录（每条一句话）。"""
    source = VERSION_LINE.search(files["CONSTITUTION.md"])
    if not source:
        raise Problem("CONSTITUTION.md 里没有“版本：vX.Y（YYYY-MM-DD）”这一行")
    real_date(source.group(2), "CONSTITUTION.md 的版本行")
    values = {"version": source.group(1), "date": source.group(2),
              "tests": str(tests) if tests is not None else locate(files[TESTS_ALT[0]], *TESTS_ALT).group(1)}
    # 徽标的宽度是画死的，放得下 v1.1.2 和三位数；再长就要重画。
    if len(values["version"]) > 6 or len(values["tests"]) > 3:
        raise Problem("徽标放不下 %s、%s 项：先把 docs/images/home/ 下的徽标画宽，再放宽这里的限制"
                      % (values["version"], values["tests"]))

    def replace(name, template):
        found = locate(files[name], name, template)
        text = files[name]
        files[name] = text[:found.start()] + filled(template, values) + text[found.end():]

    # 先改卡片：展示页要用改好以后的原文和字节数。
    cards = ("CARD.md", "en/CARD.md")
    for name, template in AUTO:
        if name in cards:
            replace(name, template)
    for key, name in (("zh_bytes", "CARD.md"), ("en_bytes", "en/CARD.md")):
        size = len(files[name].encode("utf-8"))
        if size >= CARD_LIMIT:
            raise Problem("%s 有 %d 字节，各处都写着不到 %d 字节，先精简" % (name, size, CARD_LIMIT))
        values[key] = format(size, ",")
    register, numbers = read_register(files)
    values.update(numbers)
    for variable, name in EMBEDDED:
        embed(files, variable, register if name == REGISTER else files[name])
    for name, template in AUTO:
        if name not in cards:
            replace(name, template)

    return check_records(files, values)


def real_date(text, where):
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise Problem("%s写的日期不存在：%s" % (where, text))


def check_records(files, values):
    found = [(name, template, locate(files[name], name, template)) for name, template in RECORDS]
    dates = [match.group(SLOT.findall(template).index("ran") + 1) for _, template, match in found if "{ran}" in template]
    for day in dates:
        if real_date(day, "验证记录里") > date.today() + timedelta(days=1):   # 日期按台北时间写，可能比本机早一天到
            raise Problem("验证记录里跑测试的日期还没到：%s" % day)
    ran = max(dates)   # 几处写的不是同一天时，以最晚的为准，别的列出来
    stale = []
    for name, template, match in found:
        wrong = match.group(0) != filled(template, dict(values, ran=ran))
        if wrong or ("{ran}" in template and ran < values["date"]):
            line = files[name].count("\n", 0, match.start()) + 1
            stale.append("%s 第 %d 行：写的是“%s”；现在是 %s（%s）、%s 项"
                         % (name, line, match.group(0), values["version"], values["date"], values["tests"]))
    return stale


def positive(text):
    if not re.fullmatch(r"[1-9][0-9]*", text):
        raise argparse.ArgumentTypeError("要写正整数：%s" % text)
    return int(text)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="把版本号、测试项数、卡片和示例登记表同步到各处显示的地方。")
    parser.add_argument("--check", action="store_true", help="只核对，不写文件")
    parser.add_argument("--tests", type=positive, metavar="N", help="把显示的测试项数定为 N")
    parser.add_argument("--expect-version", metavar="vX.Y", help="CONSTITUTION.md 的版本不是这一版就算不对")
    parser.add_argument("--root", type=Path, default=ROOT, help="仓库根目录（默认是脚本所在的仓库）")
    args = parser.parse_args(argv)
    files = Files(args.root)
    try:
        stale = sync(files, args.tests)
        version = VERSION_LINE.search(files["CONSTITUTION.md"]).group(1)
        if args.expect_version not in (None, version):
            raise Problem("CONSTITUTION.md 写的是 %s，不是 %s" % (version, args.expect_version))
    except Problem as error:
        print("没有同步，一个文件也没写：%s" % error)
        return 1
    changed = files.changed()
    if not args.check:
        try:
            files.write()
        except Problem as error:
            print(error)
            return 1
    for name in changed:
        print("%s：%s" % ("不一致" if args.check else "已改", name))
    if changed and args.check:
        print("运行 python3 -I -B tools/sync_docs.py 改好。")
    if stale:
        print("下面是验证记录，脚本不改。跑过测试以后照实改整句（版本、项数、日期、在哪些环境跑的、结果）；"
              "项数要变的，用 --tests 一起改徽标：")
        for line in stale:
            print("  " + line)
    if not changed and not stale:
        print("都一致。")
    return 1 if stale or (changed and args.check) else 0


if __name__ == "__main__":
    sys.exit(main())
