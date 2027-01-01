#!/usr/bin/env python3
"""冲突登记表（conflict-register/1）的核对工具。只用 Python 标准库，Python 3.9 起能跑。

登记表是一个 JSON 文件，记三样东西：
  sources  规则文件：现行的（in_force）、被取代的（superseded）、委托人还没定的（pending）；
  texts    已采纳的成果：委托人采纳过的文档、代码、数据等文件，成果 id 对相对路径；
  items    每条一个冲突，列出两边的原句和位置，写明状态（open、decided、closed）。

命令：
  check   REGISTER [--texts-root DIR] [--as-of YYYY-MM-DD]
          核对登记表的结构；来源文件的版本（登记了 sha256 的，核文件现在的摘要）；
          来源一边的原句在不在那份文件里；规则一边写了 strength 的，只能是 must（必须）或 should（建议）。
          来源写了 expires（YYYY-MM-DD）时，按 --as-of 检查临时规则是否已过期；未给 --as-of 就按运行这一天
          （本机日期）。用的是哪一天、从哪来，写在 sources.reference_date 和 reference_date_from。
          过了期限的、被取代的、委托人还没定的（pending）都不算现行规则：open 条目引了过期的或被取代的来源、
          引的规则来源里又没有一份现行的，算问题（退出码 1）。
          给了 --texts-root，再核成果一边的行号和原句。
          warnings 里提醒没有核的地方、已过期的临时规则和可能写错的地方（不认识的键、没记 sha256 的本地来源、
          空的原句，以及一条必须一条建议却还等委托人定、各边引同一句话、mismatch 没引成果这三种条目）。
          登记表里没有 expires、也没给 --as-of 时不看日期，输出和日期无关。
  list    REGISTER [--status open|decided|closed|all] [--markdown]
          列出条目，默认列还没定的（open）。--markdown 出一张给委托人看的核对单，
          规则一边写了 strength 的标出“（必须）”“（建议）”（写的不是 must、should 的，照 JSON 的写法标出来，
          提醒先跑 check），值里的换行在核对单里换成“／”。
  collide --register REGISTER --texts-root DIR [--ignore-case] WORD [WORD ...]
          列出每个词在已采纳的成果里出现的行，看新叫法是不是已经指着别的东西。
          按字面找，区分大小写（--ignore-case 不区分），不认词形变化和近义词。

路径：来源的 file 相对登记表所在的目录；texts 的路径相对 --texts-root。
路径不限在这两个目录之内：写成绝对路径、../ 开头都照读。拿别人给的登记表来跑之前，
先看一眼它点名了哪些文件：collide 会把命中的整行写进输出，check 会给出文件的摘要。
文本按 UTF-8 读：开头的 BOM 不算，CRLF 和单独的 CR 都当一个换行；行号从 1 数起，
换页符、U+2028 这类字符不算换行。来源文件里有一行去掉首尾空白后正好是“<!-- 原文开始 -->”
或英文写法“<!-- original text begins -->”时，这一行之后才是原文：sha256 只算原文，原句也只在原文里找。
两种写法都出现时，以文件里第一处出现的那一行为准，后面那一行算原文的一部分。

退出码：
  0  check 没发现问题（warnings 只是提醒，不影响退出码）；list 列出来了；
     collide 每份登记的成果都读到了（有没有命中都是 0）。
  1  check 发现了问题；登记表找不到、不是 UTF-8、不是标准的 JSON 或格式不对；
     collide 有成果找不到、读不了，或登记表没列成果（结果里 complete 是 false）；
     输出没有写完（接到的 head 这类命令提前关掉了管道，或者磁盘满了）。
  2  命令用法不对。

它只核对登记表自己写的话和它点名的文件对不对得上。规则写得好不好、该不该留、
两条规则哪条更对、委托人该怎么定，它判断不了；成果本身写得对不对，它也不判。
"""

import argparse
import codecs
from datetime import date
import json
import math
import os
from pathlib import Path
import re
import stat
import sys

SCHEMA = "conflict-register/1"
MARKERS = ("<!-- 原文开始 -->", "<!-- original text begins -->")   # 原文标记的中文、英文写法
SOURCE_STATUS = ("in_force", "superseded", "pending")
KIND_LABEL = {"conflict": "规则打架", "mismatch": "描述和成果对不上", "collision": "新叫法撞上已有用法",
              "stale": "同一份文件前后不一致", "exception": "登记过的例外"}
KINDS = tuple(KIND_LABEL)
STATUS_LABEL = {"open": "还没定", "decided": "已定", "closed": "已关闭"}
ITEM_STATUS = tuple(STATUS_LABEL)
DECIDERS = ("principal", "ai")
STRENGTH_LABEL = {"must": "必须", "should": "建议"}   # 规则一边的强弱；“尽量”“一般”这类也算建议
STRENGTHS = tuple(STRENGTH_LABEL)
AI_STEPS = (1, 2, 3, 4)  # 裁决顺序的第 1 至 4 步 AI 可以自己用；第 5 步（还定不了）只能交委托人定
HEX64 = re.compile(r"[0-9a-fA-F]{64}")
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

# 各个对象里认得的键。别的键程序不读，check 在 warnings 里提醒（多半是拼错了）。note 在哪里都可以写。
TOP_KEYS = ("schema", "project", "updated", "note", "sources", "texts", "items")
SOURCE_KEYS = ("id", "title", "version", "date", "status", "label", "file", "sha256", "superseded_by", "external",
               "expires", "note")
ITEM_KEYS = ("id", "title", "kind", "sides", "status", "ask", "meanwhile", "since", "proposal", "resolution",
             "decided_by", "note")
SIDE_KEYS = ("source", "where", "quote", "strength", "text", "line", "note")
DECIDED_KEYS = ("who", "when", "words", "source", "rule_applied", "note")

HEADING = {"open": "还没定的条目", "decided": "已定的条目", "closed": "已关闭的条目", "all": "全部条目"}
NOT_REGULAR = "不是普通文件（是目录、设备或管道这类）"
SHAPE_ERRORS = (TypeError, AttributeError, KeyError, ValueError, IndexError, OSError, RecursionError)


class Unreadable(Exception):
    """文件或登记表读不了；str(error) 是给人看的原因。"""


def text_of(value):
    return isinstance(value, str) and bool(value.strip())


def valid_iso_date(value):
    """严格检查 YYYY-MM-DD 公历日期；不合格式或无效日期（如 2026-02-30）返回 False。"""
    if not isinstance(value, str) or not ISO_DATE.fullmatch(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def shown(value):
    """放进出错信息里的值：字符串原样，别的按 JSON 写。"""
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def as_list(value):
    """不是列表的当空列表，好接着往下核；该不该报由用的地方定。"""
    return value if isinstance(value, list) else []


def encodable(value):
    """字符串能不能按 UTF-8 写出来（不成对的代理项，比如 \\ud800 或命令行里解不了的字节，写不出来）。"""
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


# --- 读文件 -----------------------------------------------------------------------------------------------------

def decode(data):
    """字节按 UTF-8 解成文本：开头的 BOM 去掉，CRLF 和单独的 CR 都换成 LF。不是 UTF-8 的抛 Unreadable。"""
    skip = len(codecs.BOM_UTF8) if data.startswith(codecs.BOM_UTF8) else 0
    try:
        text = data[skip:].decode("utf-8")
    except UnicodeDecodeError as error:
        offset = skip + error.start
        before = data[skip:offset].replace(b"\r\n", b"\n").replace(b"\r", b"\n")   # 和读文本时一样数行
        raise Unreadable("不是 UTF-8 文本（第 %d 行有不能按 UTF-8 读的字节，从文件的第 %d 个字节起）"
                         % (before.count(b"\n") + 1, offset + 1))
    return text.replace("\r\n", "\n").replace("\r", "\n")


def path_kind(path):
    """路径指着什么：返回 (种类, 原因)，种类是 file、dir、other（设备、管道这类）、missing 或 error。
    stat 出错（文件名太长、没有权限这类）不抛异常，原因放在第二项。"""
    try:
        mode = os.stat(path).st_mode
    except (FileNotFoundError, NotADirectoryError):
        return "missing", ""
    except OSError as error:
        return "error", error.strerror or str(error)
    except ValueError as error:   # 路径里有 NUL 这类字符
        return "error", str(error)
    if stat.S_ISREG(mode):
        return "file", ""
    if stat.S_ISDIR(mode):
        return "dir", ""
    return "other", ""


def read_text(path):
    try:
        with open(path, "rb", buffering=0) as file:   # 一次读完，用不着缓冲
            data = file.read()
    except OSError as error:
        raise Unreadable("读不出来（%s）" % (error.strerror or error))
    return decode(data)


def split_lines(text):
    """按 LF 分行（decode 已经把 CRLF、CR 换成 LF）；末尾的换行不多算一行。"""
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    return lines


def original_part(text):
    """有标记行（MARKERS 里的任一种写法，去掉首尾空白后整行正好是它）时，取第一处标记行之后的文字；没有就是全文。"""
    lines = text.split("\n")
    for number, line in enumerate(lines):
        if line.strip() in MARKERS:
            return "\n".join(lines[number + 1:])
    return text


def original_sha256(original):
    """原文（original_part 取出的文字）的 SHA-256，按 UTF-8 编码后算。

    文字是 decode 读出来的，所以 Windows 上另存的一份（CRLF、带 BOM）和原来是同一个摘要；
    标记之前的加注改了，摘要也不变。对一个 UTF-8、LF、没有 BOM、没有标记的文件，
    这就是文件字节的 SHA-256（和 sha256sum 算的一样）。"""
    import hashlib   # 只有 check 用得着，list、collide 不必在启动时载入（载入要几毫秒）
    return hashlib.sha256(original.encode("utf-8")).hexdigest()


def not_standard(value):
    """登记表读出来以后再查一遍：不成对的代理项、溢出成无穷大的数。有就返回说明，没有返回 None。

    先让标准库的 JSON 编码器（C 写的）整个写一遍：它遇到无穷大抛 ValueError，写出的文字里有不成对的代理项时
    按 UTF-8 编码会抛 UnicodeEncodeError。写得出来就没有问题。写不出来（或嵌套太深）时再用一个栈逐层查，
    找出是哪一种，不用递归，嵌套得再深也不会出错。"""
    try:
        json.dumps(value, ensure_ascii=False, allow_nan=False, check_circular=False).encode("utf-8")
        return None
    except (ValueError, UnicodeEncodeError, RecursionError):
        pass
    stack = [value]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            stack.extend(current.keys())
            stack.extend(current.values())
        elif isinstance(current, list):
            stack.extend(current)
        elif isinstance(current, str):
            if not encodable(current):
                return "有不成对的 \\uD800 这类转义，不是有效的 Unicode 文本"
        elif isinstance(current, float) and not math.isfinite(current):
            return "有超出范围的数（比如 1e400），标准 JSON 读不出这样的数"
    return None


def load_register(path):
    """读登记表，返回 (登记表, 重复出现的键)。读不了抛 Unreadable，原因是整句。"""
    path = Path(path)
    kind, reason = path_kind(path)
    if kind != "file":
        why = {"dir": "给的是目录，不是登记表文件", "missing": "找不到登记表", "other": "登记表不是普通文件",
               "error": "读不了登记表（%s）" % reason}[kind]
        raise Unreadable("%s：%s" % (why, path))
    try:
        text = read_text(path)
    except Unreadable as error:
        raise Unreadable("登记表%s：%s；另存为 UTF-8 再试" % (error, path))
    duplicates = []

    def pairs(items):
        value = dict(items)
        if len(value) == len(items):   # 绝大多数对象没有重复的键
            return value
        value, repeated = {}, []
        for key, item in items:
            if key in value and key not in repeated:
                repeated.append(key)
            value[key] = item
        owner = value.get("id")
        for key in repeated:
            where = "id 为 %s 的对象" % owner if isinstance(owner, str) else "同一个对象"
            duplicates.append("%s里键 %s 出现了两次（JSON 只留最后一个）" % (where, key))
        return value

    def constant(name):
        raise Unreadable("登记表里有 %s，标准 JSON 没有这样的值：%s" % (name, path))

    try:
        register = json.loads(text, object_pairs_hook=pairs, parse_constant=constant)
    except json.JSONDecodeError as error:
        raise Unreadable("登记表不是合法的 JSON（第 %d 行第 %d 列：%s）：%s" % (error.lineno, error.colno, error.msg, path))
    except RecursionError:
        raise Unreadable("登记表嵌套得太深，读不了：%s" % path)
    except ValueError:   # 语法没错，只可能是整数太长：Python 默认不转 4300 位以上的整数
        raise Unreadable("登记表里有位数太多的整数，读不了：%s" % path)
    why = not_standard(register)
    if why:
        raise Unreadable("登记表里%s：%s" % (why, path))
    return register, duplicates


def wrong_top(register):
    """最外层和 schema 哪里不对，返回一句话；没有不对返回 None。"""
    if not isinstance(register, dict):
        return "登记表最外层必须是一个 JSON 对象"
    if register.get("schema") != SCHEMA:
        return "schema 必须是 %s（现在是 %s）" % (SCHEMA, shown(register.get("schema")))
    return None


def load_for_reading(path):
    """list 和 collide 用：读登记表，核最外层和 schema。不对就抛 Unreadable。"""
    register, _ = load_register(path)
    why = wrong_top(register)
    if why:
        raise Unreadable("%s：%s" % (why, path))
    return register


# --- check ------------------------------------------------------------------------------------------------------

def empty_result(problems):
    return {"status": "FAIL", "problems": problems, "warnings": [], "counts": {}, "kinds": {}, "sources": {},
            "texts_checked": False}


def check(register_path, texts_root=None, as_of=None, today=None):
    """核对登记表，返回 {"status": "OK" 或 "FAIL", "problems", "warnings", "counts", "kinds", "sources",
    "texts_checked"}。登记表的形状再怪也只给出信息，不抛异常。
    as_of 是核临时期限的基准日（YYYY-MM-DD）；不给就用 today（一个 datetime.date，不给时取本机今天的日期）。"""
    try:
        return _check(Path(register_path), texts_root, as_of, today)
    except Unreadable as error:
        return empty_result([str(error)])
    except SHAPE_ERRORS as error:
        return empty_result(["登记表的格式不对，核到一半停了（%s: %s）" % (type(error).__name__, error)])


def _check(register_path, texts_root, as_of, today):
    if as_of is not None and not valid_iso_date(as_of):
        raise Unreadable("--as-of 必须是 YYYY-MM-DD 格式的合法公历日期（现在是 %s）" % shown(as_of))
    register, duplicates = load_register(register_path)
    why = wrong_top(register)
    if why:
        return empty_result(duplicates + [why])

    # 核临时期限的基准日：给了 --as-of 用它，没给用运行这一天。登记表的 updated 不参与。
    reference_date = as_of if as_of is not None else (today or date.today()).isoformat()
    checker = Checker(duplicates, reference_date)
    checker.warn_unknown_keys(register, TOP_KEYS, "最外层")
    checker.need(text_of(register.get("project")), "project 要写项目名称")
    checker.need(text_of(register.get("updated")), "updated 要写最近一次核对的日期")
    checker.check_sources(register.get("sources"), register_path.parent)
    texts_checked = checker.check_texts(register.get("texts"), texts_root)
    checker.check_items(register.get("items"))
    return {"status": "FAIL" if checker.problems else "OK", "problems": checker.problems,
            "warnings": checker.warnings, "counts": checker.counts, "kinds": checker.kinds,
            "sources": checker.sources_summary(as_of), "texts_checked": texts_checked}


class Checker:
    """一次核对。先核来源，再核成果，最后核条目：条目要用到前两节记下的东西。"""

    def __init__(self, problems, reference_date):
        self.problems, self.warnings = problems, []
        self.reference_date = reference_date
        # 来源一节记下的，都以来源 id 为键，按登记的顺序。
        self.by_id = {}      # 登记的那一项
        self.standing = {}   # 算不算现行：in_force、superseded、pending，过了临时期限的是 expired，status 写错的是 unknown
        self.expires = {}    # 临时规则（in_force 且写了合格的 expires）的期限
        self.originals = {}  # 读到的原文
        self.no_file = {}    # 没有本地文件可核的：为什么没有
        self.unchecked = {}  # 没有本地文件可核的：引它的原句有几处没核
        self.stale, self.digests = [], {}
        # 成果一节记下的，以成果 id 为键。
        self.text_paths = {}
        self.text_lines = {}
        # 条目一节数出来的。
        self.counts = dict.fromkeys(ITEM_STATUS, 0)
        self.kinds = dict.fromkeys(KINDS, 0)

    def need(self, condition, message):
        """条件不成立就记一条问题；返回这个条件，好接着判断。"""
        if not condition:
            self.problems.append(message)
        return condition

    def warn_unknown_keys(self, entry, known, label):
        """entry 里程序不认识的键，各写一句提醒；大小写不同或拼得很像的，点出可能是哪个键。"""
        for key in entry:
            if key in known:
                continue
            guess = [name for name in known if name.casefold() == key.casefold()]
            if not guess:
                import difflib   # 只在有不认识的键时才载入（载入要好几毫秒）
                guess = difflib.get_close_matches(key, known, n=1, cutoff=0.75)
            hint = "（是不是 %s？）" % guess[0] if guess else ""
            self.warnings.append("%s里有不认识的键 %s，程序不读它%s" % (label, key, hint))

    def read_named(self, label, folder, name, missing, missing_absolute):
        """读登记表点名的一份文件，name 相对 folder。读不了就记一条问题，返回 None；
        missing、missing_absolute 是找不到时的说法：name 是相对路径的、是绝对路径的。"""
        path = folder / name
        kind, reason = path_kind(path)
        if kind == "missing":
            self.problems.append("%s：%s" % (label, (missing_absolute if Path(name).is_absolute() else missing) % name))
        elif kind == "error":
            self.problems.append("%s：读不了 %s（%s）" % (label, name, reason))
        elif kind != "file":
            self.problems.append("%s：%s %s" % (label, name, NOT_REGULAR))
        else:
            try:
                return read_text(path)
            except Unreadable as error:
                self.problems.append("%s：%s %s；另存为 UTF-8 再核" % (label, name, error))
        return None

    # sources：规则文件

    def check_sources(self, sources, folder):
        self.need(as_list(sources), "sources 必须是非空列表：每份规则文件一项")
        for entry in as_list(sources):
            if not self.need(isinstance(entry, dict) and text_of(entry.get("id")), "每个来源都要有 id（非空字符串）"):
                continue
            sid = entry["id"]
            if self.need(sid not in self.by_id, "来源 id %s 出现了两次" % sid):
                self.by_id[sid] = entry
                self.check_source(sid, entry)
                self.check_source_file(sid, entry, folder)
        ends = {}
        for sid, entry in self.by_id.items():
            # 没写 superseded_by 的，check_source 已经报过
            if entry.get("status") == "superseded" and text_of(entry.get("superseded_by")):
                self.check_successor(sid, entry["superseded_by"], self.chain_end(sid, ends))

    def check_source(self, sid, entry):
        """一个来源里除了文件以外的各项，并定下它算不算现行（standing）。"""
        self.warn_unknown_keys(entry, SOURCE_KEYS, "来源 %s " % sid)
        for key in ("title", "version", "date"):
            self.need(text_of(entry.get(key)), "来源 %s 缺 %s" % (sid, key))
        for key in ("file", "sha256", "superseded_by", "label"):
            self.need(entry.get(key) is None or isinstance(entry[key], str),
                      "来源 %s：%s 必须是字符串（或不写）" % (sid, key))
        status, expires = entry.get("status"), entry.get("expires")
        self.standing[sid] = status if status in SOURCE_STATUS else "unknown"
        if expires is not None and not valid_iso_date(expires):
            self.problems.append("来源 %s：expires 必须是 YYYY-MM-DD 格式的合法公历日期（现在是 %s）" % (sid, shown(expires)))
        elif expires is not None and status == "in_force":
            self.expires[sid] = expires
            if expires < self.reference_date:
                self.standing[sid] = "expired"
                self.warnings.append("来源 %s 已过临时期限（expires=%s，核对基准日 %s），不再算现行规则；请更新状态或复核引用它的条目"
                                     % (sid, expires, self.reference_date))
        # external 会关掉文件、哈希和原句的核对，所以只认 JSON 的 true；写错了的照本地文件核。
        external = entry.get("external")
        if external is not None and not isinstance(external, bool):
            self.problems.append("来源 %s：external 只能是 JSON 的 true 或 false（写 null 或不写算 false），现在是 %s"
                                 % (sid, json.dumps(external, ensure_ascii=False)))
        self.need(status in SOURCE_STATUS, "来源 %s：status 必须是 %s 之一" % (sid, "、".join(SOURCE_STATUS)))
        if status == "superseded":
            self.need(text_of(entry.get("superseded_by")),
                      "来源 %s 是 superseded，但没写 superseded_by（被哪一份取代）" % sid)
        else:
            self.need(not entry.get("superseded_by"), "来源 %s 是 %s，却写了 superseded_by" % (sid, shown(status)))

    def check_source_file(self, sid, entry, folder):
        """来源的文件和 sha256。file 相对登记表所在的目录 folder。"""
        name, registered, external = entry.get("file"), entry.get("sha256"), entry.get("external") is True
        actual = None
        if external:
            self.no_file[sid] = "是外部依据（external）"
        elif not text_of(name):
            self.no_file[sid] = "没写 file"
        else:
            text = self.read_named("来源 %s" % sid, folder, name, "找不到文件 %s（路径相对登记表所在的目录）", "找不到文件 %s")
            if text is not None:
                self.originals[sid] = original_part(text)
                actual = self.digests[sid] = original_sha256(self.originals[sid])

        if isinstance(registered, str):
            if not HEX64.fullmatch(registered):
                hint = "（%s 现在的摘要是 %s，核过原文后可以照抄）" % (name, actual) if actual else ""
                self.problems.append("来源 %s：sha256 必须是 64 位十六进制字符%s" % (sid, hint))
            elif actual and registered.lower() != actual:
                self.problems.append("来源 %s：%s 在登记之后改过（登记的 sha256 是 %s，现在是 %s）；"
                                     "先重核引用它的条目，再更新 sha256" % (sid, name, registered.lower(), actual))
                self.stale.append(sid)
            if sid in self.no_file:
                self.warnings.append("来源 %s 写了 sha256，但%s，没有本地文件可核，sha256 没有核"
                                     % (sid, self.no_file[sid]))
        elif registered is None and actual:
            self.warnings.append("来源 %s 没有记 sha256：%s 的原文改了，check 报不出来；核过原文后可以从 "
                                 "sources.digests 照抄" % (sid, name))
        if sid in self.no_file and not external and entry.get("status") == "in_force":
            self.problems.append("来源 %s 是 in_force 且不是 external，要写 file（相对登记表所在目录的路径）" % sid)

    def chain_end(self, sid, ends):
        """被取代的来源 sid，顺着 superseded_by 找下去落到哪一份没被取代的来源；断了的、绕成圈的是 None。

        找到头以后，一路经过的都在 ends 里记下同一个结果，别的来源再走到这里就不用重走：每份只走一次，链再长也是。"""
        passed, current = [], sid
        while self.standing.get(current) == "superseded" and current not in ends:
            ends[current] = None   # 还没找到头又走回这里的，就是绕成了圈
            passed.append(current)
            following = self.by_id[current].get("superseded_by")
            current = following if isinstance(following, str) else None
        end = ends.get(current, current)
        if end not in self.by_id:
            end = None
        for name in passed:
            ends[name] = end
        return end

    def check_successor(self, sid, target, end):
        """被取代的来源 sid：target 是取代它的那份，end 是顺着找下去落到的那份（见 chain_end）。"""
        if target not in self.by_id:
            self.problems.append("来源 %s：superseded_by 写的 %s 不在 sources 里" % (sid, target))
        elif end is None:
            self.problems.append("来源 %s：superseded_by 顺着找下去，必须落到一个 in_force 或 pending 的来源" % sid)
        elif self.standing[end] == "expired":
            self.warnings.append("来源 %s：superseded_by 顺着找下去落到 %s，它已过临时期限（%s），不算现行规则；"
                                 "请确认现在该用哪一份" % (sid, end, self.expires[end]))

    def sources_summary(self, as_of):
        # in_force 只数现行的：status 写着 in_force 但已过临时期限的不数，列在 expired 里。
        standings = list(self.standing.values())
        summary = {status: standings.count(status) for status in SOURCE_STATUS}
        summary.update(stale=self.stale, digests=self.digests)
        if as_of is not None or any(entry.get("expires") is not None for entry in self.by_id.values()):
            summary["expired"] = [sid for sid, standing in self.standing.items() if standing == "expired"]
            # 核期限用的是哪一天、这一天从哪来：as_of 是 --as-of 给的，today 是运行这一天（本机日期）。
            summary["reference_date"] = self.reference_date
            summary["reference_date_from"] = "as_of" if as_of is not None else "today"
        if as_of is not None:
            summary["as_of"] = as_of
        return summary

    # texts：已采纳的成果

    def check_texts(self, texts, texts_root):
        """核 texts；给了 texts_root 就把成果读进来。返回成果一边有没有核。"""
        if texts is None:
            texts = {}   # 不写、写 null 都算空
        if self.need(isinstance(texts, dict), "texts 必须是对象：成果 id 对相对路径"):
            for tid, rel in texts.items():
                if self.need(text_of(tid) and text_of(rel),
                             "texts 里的 %s：要有 id，路径必须是非空字符串" % shown(tid)):
                    self.text_paths[tid] = rel
        if texts_root is None:
            if self.text_paths:
                self.warnings.append("没有给 --texts-root，成果一边的行号和原句没有核；"
                                     "要核就加上 --texts-root（成果路径的起点目录）")
            return False
        root = Path(texts_root)
        if not self.need(path_kind(root)[0] == "dir", "--texts-root 不是目录：%s" % texts_root):
            return False
        for tid, rel in self.text_paths.items():
            text = self.read_named("成果 %s" % tid, root, rel, "在 --texts-root 下找不到 %s", "找不到 %s")
            if text is not None:
                self.text_lines[tid] = split_lines(text)
        return True

    # items：每条一个冲突

    def check_items(self, items):
        self.need(isinstance(items, list), "items 必须是列表")
        item_ids = set()
        for item in as_list(items):
            if not self.need(isinstance(item, dict) and text_of(item.get("id")), "每个条目都要有 id（非空字符串）"):
                continue
            self.need(item["id"] not in item_ids, "条目 id %s 出现了两次" % item["id"])
            item_ids.add(item["id"])
            self.check_item(item["id"], item)
        for sid, number in self.unchecked.items():
            why = self.no_file[sid]
            if self.by_id[sid].get("external") is True:
                why += "，没有本地文件"
            self.warnings.append("来源 %s %s，引它的 %d 处原句没有核" % (sid, why, number))

    def check_item(self, iid, item):
        self.warn_unknown_keys(item, ITEM_KEYS, "条目 %s " % iid)
        self.need(text_of(item.get("title")), "条目 %s 缺 title" % iid)
        kind, status, decided = item.get("kind"), item.get("status"), item.get("decided_by")
        if self.need(kind in KINDS, "条目 %s：kind 必须是 %s 之一" % (iid, "、".join(KINDS))):
            self.kinds[kind] += 1
        sides = as_list(item.get("sides"))
        minimum = 1 if kind == "exception" else 2
        self.need(len(sides) >= minimum,
                  "条目 %s：sides 至少要有 %d 项（必须是列表；exception 至少 1 项，别的至少 2 项）" % (iid, minimum))
        cited = self.check_sides(iid, sides)
        self.warn_doubtful_sides(iid, kind, status, sides, cited)
        if self.need(status in ITEM_STATUS, "条目 %s：status 必须是 %s 之一" % (iid, "、".join(ITEM_STATUS))):
            self.counts[status] += 1
        if status == "open":
            self.need(text_of(item.get("ask")), "条目 %s 是 open，要写 ask：委托人要定什么" % iid)
            self.need(text_of(item.get("meanwhile")), "条目 %s 是 open，要写 meanwhile：定下之前怎么办" % iid)
            self.need(not item.get("resolution") and not decided,
                      "条目 %s 是 open，却写了 resolution 或 decided_by" % iid)
            self.check_open_sources(iid, cited)
        elif status == "decided":
            self.need(text_of(item.get("resolution")), "条目 %s 是 decided，要写 resolution：怎么定的" % iid)
            self.check_decided_by(iid, decided, kind)
            self.warn_decided_late(iid, decided, cited)
        elif status == "closed":
            self.need(text_of(item.get("resolution")), "条目 %s 是 closed，要写 resolution：为什么关掉" % iid)
            if decided is not None:   # closed 可以不写谁定的；写了就照 decided 的规矩核
                self.check_decided_by(iid, decided, kind)

    def check_sides(self, iid, sides):
        """逐项核 sides，返回引到的来源 id（登记过的，按第一次引用的顺序，不重复）。"""
        cited = {}   # dict 当有序集合用
        for number, side in enumerate(sides, 1):
            label = "条目 %s 第 %d 项 sides" % (iid, number)
            if not self.need(isinstance(side, dict), label + " 必须是对象"):
                continue
            self.warn_unknown_keys(side, SIDE_KEYS, label + " ")
            if "source" in side and "text" in side:
                self.problems.append(label + " 只能引一个来源（source）或一份成果（text），不能两个都写")
            elif "source" in side:
                sid = side["source"]
                known = isinstance(sid, str) and sid in self.by_id
                if self.need(known, label + " 引了不存在的来源 %s" % shown(sid)):
                    cited[sid] = True
                self.check_rule_side(label, side, sid if known else None)
            elif "text" in side:
                self.check_text_side(label, side)
            else:
                self.problems.append(label + " 必须引一个来源（source）或一份成果（text）")
        return list(cited)

    def check_rule_side(self, label, side, sid):
        """规则一边。sid 是引的来源；引了不存在的来源时是 None，原句没处可核。"""
        self.need(text_of(side.get("where")), label + " 要写 where（来源里的哪一节、哪一条）")
        if side.get("line") is not None:
            self.warnings.append(label + "：line 只写在成果一边（text），规则一边的不核")
        strength, quote = side.get("strength"), side.get("quote")
        if strength is not None and strength not in STRENGTHS:
            self.problems.append(label + "：strength 只能是 must（必须）或 should（建议），现在是 %s"
                                 % json.dumps(strength, ensure_ascii=False))
        if quote is None:
            return
        if not isinstance(quote, str):
            self.problems.append(label + "：quote 必须是字符串")
        elif not quote.strip():
            self.warnings.append(label + "：quote 是空的，原句没有核；写上原句，或者整项不写")
        elif sid in self.originals:
            self.need(quote in self.originals[sid], label + "：原句在 %s 里找不到" % self.by_id[sid]["file"])
        elif sid in self.no_file:
            self.unchecked[sid] = self.unchecked.get(sid, 0) + 1

    def check_text_side(self, label, side):
        """成果一边：行号和那一行里的原话。"""
        tid, line, quote = side["text"], side.get("line"), side.get("quote")
        known = self.need(isinstance(tid, str) and tid in self.text_paths, label + " 引了不存在的成果 %s" % shown(tid))
        if side.get("where") is not None:
            self.warnings.append(label + "：where 只写在规则一边（source），成果一边的不核")
        self.need(side.get("strength") is None, label + "：strength 只写在规则一边（source），成果一边（text）不写")
        line_ok = self.need(type(line) is int and line >= 1, label + "：line 必须是正整数（从 1 数起）")
        quote_ok = self.need(text_of(quote), label + " 要写 quote（那一行里的原话）")
        if known and line_ok and quote_ok and tid in self.text_lines:
            lines = self.text_lines[tid]
            if self.need(line <= len(lines), label + "：%s 只有 %d 行，没有第 %d 行" % (tid, len(lines), line)):
                self.need(quote in lines[line - 1], label + "：原句不在 %s 第 %d 行" % (tid, line))

    def warn_doubtful_sides(self, iid, kind, status, sides, cited):
        """两边的写法和宪法的规矩对不上、但不好断定写错了的，只提醒。形状不对的由 check_sides 报。"""
        rules = [side for side in sides if isinstance(side, dict) and "source" in side and "text" not in side]
        if any(isinstance(side, dict) and "text" in side for side in sides):
            return   # 下面三种都是没引成果的
        if kind == "conflict" and len(rules) >= 2:
            strengths = [side.get("strength") for side in rules]
            if status == "open" and all(s in STRENGTHS for s in strengths) and strengths.count("must") <= 1:
                self.warnings.append("条目 %s 是 open，但各边里写 must（必须）的不到两条：建议撞上必须，建议让位，"
                                     "两条都是建议的按目的选一条，都不算打架，不用交委托人定；"
                                     "请复核两边的强弱，或者关掉这一条" % iid)
            quotes = [side.get("quote") for side in rules]
            if all(text_of(q) for q in quotes) and len({q.strip() for q in quotes}) == 1:
                self.warnings.append("条目 %s 各边引的是同一句话，看不出哪里打架；请核对 quote" % iid)
        if kind == "mismatch" and rules and not any(self.by_id[sid].get("external") is True for sid in cited):
            self.warnings.append("条目 %s 是 mismatch（规则里的描述和已采纳的成果对不上），却没有引成果（text）；"
                                 "补上对不上的那一处成果，或者改 kind" % iid)

    def check_open_sources(self, iid, cited):
        """open 条目引的规则来源里，要有一份现行的：委托人还没定的、过了临时期限的、被取代的都不算。"""
        standings = {self.standing[sid] for sid in cited}
        expired = [sid for sid in cited if self.standing[sid] == "expired"]
        if "in_force" in standings:
            for sid in expired:
                self.warnings.append("条目 %s 是 open，引用的来源 %s 已过临时期限（%s），请按现行规则重核"
                                     % (iid, sid, self.expires[sid]))
        elif expired:
            self.problems.append("条目 %s 是 open，但引的规则来源里没有现行的（%s 已过临时期限）；"
                                 "过了期限的临时规则不算现行规则，先按现行的规则重核，或关掉这一条"
                                 % (iid, "、".join(expired)))
        elif "superseded" not in standings:
            return   # 没引规则来源，或者引的都还没定：不在这里报
        elif "unknown" in standings:
            return   # status 写错或没写的（check_source 已经报过），是不是现行的说不准，下面两句就不报
        elif "pending" in standings:
            self.problems.append("条目 %s 是 open，但引的规则来源里没有现行的（只有被取代的和委托人还没定的）；"
                                 "委托人还没定的不算现行规则，先按现行的版本重核，把现行的那一份也写进 sides；"
                                 "新版还没定、旧版其实还在用的，旧版的 status 改回 in_force、去掉 superseded_by；"
                                 "或者关掉这一条" % iid)
        else:
            self.problems.append("条目 %s 是 open，但只引了被取代的来源；先按现行的版本重核" % iid)

    def check_decided_by(self, iid, decided, kind):
        """decided_by：谁定的、哪天定的、依据什么。exception 是委托人明示有意为之的做法，只能由委托人定。"""
        who = decided.get("who") if isinstance(decided, dict) else None
        if not self.need(who in DECIDERS, "条目 %s：decided_by.who 必须是 principal 或 ai"
                                          "（principal 是委托人定的，ai 是 AI 按裁决顺序定的）" % iid):
            return
        self.warn_unknown_keys(decided, DECIDED_KEYS, "条目 %s 的 decided_by " % iid)
        self.need(text_of(decided.get("when")), "条目 %s：decided_by.when 没写（哪天定的）" % iid)
        if who == "principal":
            self.need(text_of(decided.get("words")), "条目 %s：委托人定的，要写委托人或他授权的人的原话（words）" % iid)
            self.need(text_of(decided.get("source")), "条目 %s：委托人定的，要写原话的出处（source）" % iid)
            return
        self.need(kind != "exception",
                  "条目 %s 是 exception（委托人明示有意为之的做法），decided_by.who 必须是 principal" % iid)
        step = decided.get("rule_applied")
        self.need(type(step) is int and step in AI_STEPS,
                  "条目 %s：AI 定的，要写 rule_applied：按裁决顺序第 1 至 4 步的哪一步（整数）；"
                  "第 5 步只能由委托人定" % iid)

    def warn_decided_late(self, iid, decided, cited):
        """AI 定的条目，决定的日期晚于所引临时规则的期限：只比这两个写在登记表里的日期，和核对基准日无关。

        程序看不出那条规则在决定里是赢是输，所以只提醒复核。委托人定的不提醒；
        关掉的条目（closed）不再据哪条规则办事，也不提醒（规则过期了把条目关掉，正是该做的）。"""
        temporary = [sid for sid in cited if sid in self.expires]
        if not temporary or not isinstance(decided, dict) or decided.get("who") != "ai" \
                or not text_of(decided.get("when")):
            return
        when = decided["when"]
        if not valid_iso_date(when):
            self.warnings.append("条目 %s：decided_by.when 写的是 %s，不是 YYYY-MM-DD 格式的合法公历日期，"
                                 "决定日期是不是晚于所引临时规则的期限没有核" % (iid, when))
            return
        for sid in temporary:
            if self.expires[sid] < when:
                self.warnings.append("条目 %s 的决定日期（%s）晚于它引用的来源 %s 的临时期限（%s）；"
                                     "过了期限的临时规则不算现行规则，请复核这条决定"
                                     % (iid, when, sid, self.expires[sid]))


# --- list -------------------------------------------------------------------------------------------------------

def one_line(value):
    """放进核对单的值：换行换成“／”，免得续行跑出列表项、凭空造出标题。"""
    text = "" if value is None else shown(value)
    if "\n" not in text and "\r" not in text:
        return text.strip()
    parts = [part.strip() for part in re.split(r"\r\n|\r|\n", text)]
    return "／".join(part for part in parts if part)


def label_of(labels, value):
    """labels 里有 value 的叫法就用那个叫法，没有就照登记表里写的。"""
    return labels[value] if isinstance(value, str) and value in labels else one_line(value)


def listing(register_path, status="open", markdown=False):
    """status 为 all 时列全部。返回条目列表，或 --markdown 的核对单文字。读不了、格式不对抛 Unreadable。"""
    register = load_for_reading(register_path)
    items = register.get("items")
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise Unreadable("items 必须是由对象组成的列表；先运行 check 看具体问题")
    wanted = [item for item in items if status == "all" or item.get("status") == status]
    if not markdown:
        return wanted
    names, expires = {}, {}
    for source in as_list(register.get("sources")):
        if isinstance(source, dict) and isinstance(source.get("id"), str):
            sid = source["id"]
            names[sid] = one_line(next((source[k] for k in ("label", "title") if text_of(source.get(k))), sid))
            if valid_iso_date(source.get("expires")):
                expires[sid] = source["expires"]
    paths = register.get("texts") if isinstance(register.get("texts"), dict) else {}
    lines = ["## %s：%s（共 %d 条）" % (one_line(register.get("project")) or "（没写项目名）", HEADING[status], len(wanted)),
             ""]
    if not wanted:
        lines.append("没有。")
    for item in wanted:
        lines.extend(item_lines(item, names, expires, paths))
    return "\n".join(lines) + "\n"


def item_lines(item, names, expires, paths):
    """核对单里的一个条目。names 是来源 id 对叫法，expires 是来源 id 对临时期限，paths 是登记表的 texts。"""
    lines = [item_head(item)]
    if item.get("status") == "open" and text_of(item.get("meanwhile")):
        lines.append("  - 定下之前：" + one_line(item["meanwhile"]))
    for side in as_list(item.get("sides")):
        if isinstance(side, dict) and "source" in side:
            lines.append(rule_line(side, names, expires))
        elif isinstance(side, dict) and "text" in side:
            lines.append(text_line(side, paths))
    if text_of(item.get("proposal")):
        lines.append("  - AI 的建议：" + one_line(item["proposal"]))
    decided = item.get("decided_by")
    if item.get("status") == "decided" and isinstance(decided, dict):
        when = one_line(decided.get("when"))
        if decided.get("who") == "principal":
            lines.append("  - 定的人：委托人，%s，原话：“%s”（%s）"
                         % (when, one_line(decided.get("words")), one_line(decided.get("source"))))
        elif decided.get("who") == "ai":
            lines.append("  - 定的人：AI，%s，按裁决顺序第 %s 步" % (when, one_line(decided.get("rule_applied"))))
    return lines


def item_head(item):
    """核对单里一个条目的头一行：id、种类和状态、标题，open 的接着写要定什么，别的接着写怎么定的。"""
    is_open = item.get("status") == "open"
    tags = [label_of(KIND_LABEL, item.get("kind")), label_of(STATUS_LABEL, item.get("status"))]
    if is_open and text_of(item.get("since")):
        tags.append("自 %s 起" % one_line(item["since"]))
    head = "- **%s**（%s）%s" % (one_line(item.get("id")), "，".join(t for t in tags if t), one_line(item.get("title")))
    tail = item.get("ask" if is_open else "resolution")
    return head + "：" + one_line(tail) if text_of(tail) else head


def rule_line(side, names, expires):
    """核对单里规则一边的一行。"""
    sid, strength = side["source"], side.get("strength")
    line = "  - %s，%s" % (label_of(names, sid), one_line(side.get("where")))
    if isinstance(sid, str) and sid in expires:
        line += "（临时期限至 %s）" % expires[sid]
    if strength in STRENGTHS:   # list 不核 strength 的值（由 check 核），写错了的照 JSON 的写法标出来
        line += "（%s）" % STRENGTH_LABEL[strength]
    elif strength is not None:
        line += "（strength 写的是 %s，先跑 check）" % json.dumps(strength, ensure_ascii=False)
    if text_of(side.get("quote")):
        line += "：" + one_line(side["quote"])
    return line


def text_line(side, paths):
    """核对单里成果一边的一行。"""
    tid = side["text"]
    path = paths.get(tid) if isinstance(tid, str) else None
    where = "%s（%s）" % (one_line(tid), one_line(path)) if text_of(path) else one_line(tid) + " "
    return "  - %s第 %s 行：%s" % (where, one_line(side.get("line")), one_line(side.get("quote")))


# --- collide ----------------------------------------------------------------------------------------------------

def snippet(line, at, width, room=40):
    """命中的那一行；行太长时只取词前后各 room 个字，截掉的地方用“…”标出。"""
    if len(line.strip()) <= 2 * room + width:
        return line.strip()
    start, end = max(0, at - room), min(len(line), at + width + room)
    return ("…" if line[:start].strip() else "") + line[start:end].strip() + ("…" if line[end:].strip() else "")


def original_index(line, folded_at):
    """casefold 改变了长度（比如 ß 变成 ss）时，把折叠后文字里的位置换回原行里的位置。"""
    total = 0
    for index, char in enumerate(line):
        total += len(char.casefold())
        if total > folded_at:
            return index
    return len(line)


def matches(lines, whole, needle):
    """含 needle 的每一行：[(行号, 那一行的摘录)]。whole 是各行接起来、每行末尾带换行的整份文字；
    不区分大小写时 whole 和 needle 都折叠过。casefold 逐字折叠，不会造出换行，所以折叠后的行和 lines 一一对应。

    在整份文字里直接找词，找到一处就记下那一行，从下一行接着找：只碰命中的行，不逐行地找。"""
    if not needle:   # 逐行找时，空词每行都命中
        return [(number, snippet(line, 0, 0)) for number, line in enumerate(lines, 1)]
    if "\n" in needle:   # 逐行找时，带换行的词哪一行也不命中
        return []
    found = []
    at, number, counted = whole.find(needle), 1, 0
    while at >= 0:
        number += whole.count("\n", counted, at)
        start, end = whole.rfind("\n", 0, at) + 1, whole.find("\n", at)
        line, first, last = lines[number - 1], at - start, at - start + len(needle) - 1
        if end - start != len(line):   # 折叠改变了长度：头尾都换回原行里的位置
            first, last = original_index(line, first), original_index(line, last)
        found.append((number, snippet(line, first, last - first + 1)))
        counted = start
        at = whole.find(needle, end)
    return found


def collide(register_path, texts_root, words, ignore_case=False):
    """每份登记的成果里含这些词的每一行。complete 只在每份登记的成果都读到时为 true：
    找不到的列在 missing_texts，读不了的（比如不是 UTF-8）列在 unreadable_texts，
    所以“没读到”不会看起来像“读了，没撞上”。"""
    hits = {word: [] for word in words}
    missing, unreadable = [], []
    result = {"complete": False, "words": hits, "texts": [], "checked": [], "missing_texts": missing,
              "unreadable_texts": unreadable}
    try:
        texts = load_for_reading(register_path).get("texts")
        if texts is not None and not isinstance(texts, dict):
            raise Unreadable("texts 必须是对象：成果 id 对相对路径；先运行 check 看具体问题")
        if not texts:   # 不写、写 null 都算空，和 check 一样
            raise Unreadable("登记表的 texts 是空的：没有列已采纳的成果，没有文件可查")
    except Unreadable as error:
        result["error"] = str(error)
        return result
    result["texts"] = list(texts)
    root = Path(texts_root)
    if path_kind(root)[0] != "dir":
        result["error"] = "--texts-root 不是目录：%s" % texts_root
        missing.extend({"text": tid, "path": rel} for tid, rel in texts.items())
        return result

    def fold(value):
        return value.casefold() if ignore_case else value

    needles = {word: fold(word) for word in hits}
    for tid, rel in texts.items():
        kind, reason = path_kind(root / rel) if text_of(rel) else ("missing", "")
        if kind == "missing":
            missing.append({"text": tid, "path": rel})
            continue
        try:
            if kind != "file":
                raise Unreadable("读不了（%s）" % reason if kind == "error" else NOT_REGULAR)
            lines = split_lines(read_text(root / rel))
        except Unreadable as error:
            unreadable.append({"text": tid, "path": rel, "reason": str(error)})
            continue
        result["checked"].append(tid)
        whole = fold("\n".join(lines) + "\n")
        for word, needle in needles.items():
            hits[word].extend({"text": tid, "line": number, "snippet": found}
                              for number, found in matches(lines, whole, needle))
    result["complete"] = not missing and not unreadable
    return result


# --- 命令行 -----------------------------------------------------------------------------------------------------

def utf8_stdio():
    """输出一律 UTF-8；不然 Windows 的管道会用本地代码页（比如 GBK），有的字写不出来。
    写不出来的（比如命令行里解不了的字节）写成 \\udcff 这样的转义，不让输出半路断掉。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")


def as_json(value):
    return json.dumps(value, ensure_ascii=False, indent=1) + "\n"


def failure_reason(error):
    """list、collide 做不下去时的一句话：读不了的照说，别的是遇到了没料到的形状。"""
    if isinstance(error, Unreadable):
        return str(error)
    if isinstance(error, RecursionError):
        return "登记表嵌套得太深，列不出来"
    return "登记表的格式不对（%s: %s）；先运行 check 看具体问题" % (type(error).__name__, error)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        try:
            super().error(message)
        except OSError:   # 标准错误写不进去：话说不出来，退出码还是 2（Python 3.9）
            raise SystemExit(2)


def parse_command(argv):
    """读命令行。用法不对就说一句、以退出码 2 退出（SystemExit）。"""
    parser = Parser(prog="conflict_register.py", description=__doc__,
                    formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True, metavar="{check,list,collide}")
    p_check = commands.add_parser("check", help="核对登记表的结构、来源版本和哈希、证据的原句和行号")
    p_check.add_argument("register", help="登记表（JSON 文件）")
    p_check.add_argument("--texts-root", help="成果路径的起点目录；不给就不核成果一边的行号和原句")
    p_check.add_argument("--as-of", help="按这一天（YYYY-MM-DD）核对写了 expires 的临时规则是否过期；不给时按运行这一天（本机日期）。"
                                         "要结果可重现（比如在测试里）就写明这一天")
    p_list = commands.add_parser("list", help="列出条目，默认列还没定的；--markdown 出给委托人的核对单")
    p_list.add_argument("register", help="登记表（JSON 文件）")
    p_list.add_argument("--status", default="open", choices=ITEM_STATUS + ("all",),
                        help="列哪一种状态的条目，all 是全部；默认 open")
    p_list.add_argument("--markdown", action="store_true", help="输出 Markdown 核对单，不输出 JSON")
    p_collide = commands.add_parser("collide", help="列出每个词在已采纳的成果里出现的行")
    p_collide.add_argument("--register", required=True, help="登记表（JSON 文件）")
    p_collide.add_argument("--texts-root", required=True, help="成果路径的起点目录")
    p_collide.add_argument("--ignore-case", action="store_true", help="不区分大小写")
    p_collide.add_argument("words", nargs="+", metavar="WORD", help="要查的词，按字面找")
    args = parser.parse_args(argv)

    if args.command == "list":
        return args
    usage_error = (p_check if args.command == "check" else p_collide).error
    if args.texts_root is not None and not args.texts_root.strip():
        usage_error("--texts-root 不能是空的")
    if args.command == "check":
        if args.as_of is not None and not valid_iso_date(args.as_of):
            usage_error("--as-of 必须是 YYYY-MM-DD 格式的合法公历日期")
        return args
    if any(not word.strip() for word in args.words):
        usage_error("要查的词不能是空的")
    if any("\n" in word or "\r" in word for word in args.words):
        usage_error("要查的词里不能有换行（CR、LF）：按行找，这样的词一处也查不到；"
                    "从 Windows 的词表里逐行取词的，先去掉行尾的 CR")
    if not all(encodable(word) for word in args.words):
        usage_error("要查的词里有不能按 UTF-8 解的字节；把终端或脚本的编码改成 UTF-8 再查")
    return args


def main(argv=None, today=None):
    """today 只给测试用：没给 --as-of 时拿它当“今天”；平时不传，取本机日期。"""
    utf8_stdio()
    args = parse_command(argv)
    if args.command == "check":
        result = check(args.register, args.texts_root, as_of=args.as_of, today=today)
        text, complete = as_json(result), result["status"] == "OK"
    else:
        try:
            if args.command == "list":
                result, complete = listing(args.register, args.status, args.markdown), True
                text = result if args.markdown else as_json(result)   # 核对单已经是文字
            else:
                result = collide(args.register, args.texts_root, args.words, args.ignore_case)
                text, complete = as_json(result), result["complete"]
        except (Unreadable,) + SHAPE_ERRORS as error:
            complete = False
            if args.command == "list":
                text = as_json({"status": "FAIL", "problems": [failure_reason(error)]})
            else:
                text = as_json({"complete": False, "error": failure_reason(error)})
    print(text, end="")   # 没有标准输出时（sys.stdout 是 None）print 什么也不做
    return 0 if complete else 1


def flushed(stream):
    """把缓冲区写出去。写不出去就把这个流接到空设备（免得退出时 Python 再写一次，打出堆栈），返回原因；没事返回 None。"""
    try:
        if stream is not None:   # 被关掉时（pythonw、2>&-）Python 给的是 None
            stream.flush()
        return None
    except OSError as error:
        os.dup2(os.open(os.devnull, os.O_WRONLY), stream.fileno())
        return error


def run():
    """跑 main。输出写不出去（管道提前关掉、磁盘满）时退出 1，不打出 Python 的出错堆栈；
    管道关掉是 head 这类命令的正常用法，不说话，别的说一句原因。"""
    if sys.stderr is None:   # Python 3.9 的 argparse 要往这里写，没有就出错
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    failed = None
    try:
        code = main()
    except SystemExit as stop:  # argparse 打完 --help 或用法错误时这样退出
        code = stop.code
    except OSError as error:   # 读文件的错 main 里都接住了，到这里的只有写输出的
        code, failed = 1, error
    failed = flushed(sys.stdout) or failed
    if failed is not None and code != 2:
        code = 1
        if not isinstance(failed, BrokenPipeError):
            try:
                print("输出没有写完：%s" % (failed.strerror or failed), file=sys.stderr)
            except OSError:
                pass
    flushed(sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(run())
