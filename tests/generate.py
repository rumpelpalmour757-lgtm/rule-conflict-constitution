"""属性测试用的随机登记表：只用标准库，种子固定，结果可重现。

每个属性测试用 cases(名字) 拿到一串固定种子的随机数发生器，一个发生器造一张登记表。
默认每个属性跑 RUNS 次；要多跑，设环境变量 RCC_PROPERTY_RUNS（比如 5000），换一批种子设 RCC_PROPERTY_SEED。
出错时断言信息里带着种子，照着它能单独重现那一例。

脚本按文件路径载入同一个进程里调用（不起子进程），这样几百个例子几秒钟就跑完；
命令行本身的行为（退出码、编码）由别的测试文件起子进程核。
"""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import random

import support

RUNS = int(os.environ.get("RCC_PROPERTY_RUNS", "150"))
BASE_SEED = int(os.environ.get("RCC_PROPERTY_SEED", "20261212"))

# 日期都取在几个边界附近：同一天、前一天、后一天最容易出错。
DATES = ("2026-01-01", "2026-05-31", "2026-06-01", "2026-06-02", "2026-11-30", "2026-12-01", "2026-12-02")
WORDS = ("活跃用户", "金额", "两位小数", "整数", "第一条", "Straße", "STRASSE", "ǅ", "İ", "x", "旧版")


def load_script():
    """载入 scripts/conflict_register.py；设了 RCC_SCRIPT 就载入它指的那一份（比如旧版本，看这些属性抓不抓得住旧 bug）。"""
    script = os.environ.get("RCC_SCRIPT") or str(support.SCRIPT)
    spec = importlib.util.spec_from_file_location("conflict_register", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cases(name, runs=None):
    """名字不同的属性用不同的种子序列；返回 (种子, random.Random) 的列表。"""
    salt = int(hashlib.sha256(name.encode("utf-8")).hexdigest()[:8], 16)
    return [(BASE_SEED + salt + k, random.Random(BASE_SEED + salt + k)) for k in range(runs or RUNS)]


def sentence(rng):
    return "".join(rng.choice(WORDS) + rng.choice(("，", "。", " ", "")) for _ in range(rng.randint(1, 6)))


def body(rng, lines):
    return "".join(sentence(rng) + "\n" for _ in range(lines))


def random_register(rng, folder, n_sources=None, n_items=None, statuses=None):
    """在 folder 下写出规则文件和成果，返回一张登记表（dict，还没写盘）。

    来源 id 不重复、status 合法、日期合法；别的（superseded_by 指向哪里、sha256 对不对、原句在不在、
    行号对不对、条目状态和 decided_by）随机，好让 check 走到各个分支。"""
    folder = Path(folder)
    n_sources = rng.randint(1, 5) if n_sources is None else n_sources
    sources, texts_on_disk = [], {}
    ids = ["s%d" % i for i in range(n_sources)]
    for sid in ids:
        status = rng.choice(statuses or ("in_force", "in_force", "superseded", "pending"))
        entry = {"id": sid, "title": "规则 " + sid, "version": "1", "date": "2026-01-01", "status": status}
        if status == "superseded":
            entry["superseded_by"] = rng.choice(ids + ["missing"])
        if rng.random() < 0.6:
            entry["expires"] = rng.choice(DATES)
        roll = rng.random()
        if roll < 0.2:
            entry["external"] = True
        elif roll < 0.9:
            text = body(rng, rng.randint(1, 5))
            if rng.random() < 0.3:
                text = "AI 的加注\n" + rng.choice((support.MARKER, support.MARKER_EN)) + "\n" + text
            support.write_text(folder / "rules" / (sid + ".md"), text)
            entry["file"] = "rules/%s.md" % sid
            pick = rng.random()
            if pick < 0.5:
                entry["sha256"] = support.original_digest(text)
            elif pick < 0.6:
                entry["sha256"] = "0" * 64
        sources.append(entry)
    texts = {}
    for t in range(rng.randint(0, 2)):
        tid = "t%d" % t
        lines = body(rng, rng.randint(1, 8))
        support.write_text(folder / "texts" / (tid + ".md"), lines)
        texts[tid] = "texts/%s.md" % tid
        texts_on_disk[tid] = lines.split("\n")[:-1]
    items = []
    for k in range(rng.randint(0, 4) if n_items is None else n_items):
        kind = rng.choice(("conflict", "mismatch", "collision", "stale", "exception"))
        sides = []
        for _ in range(rng.randint(1, 3)):
            if texts and rng.random() < 0.3:
                tid = rng.choice(list(texts))
                line = rng.randint(1, len(texts_on_disk[tid]) + 1)
                quote = texts_on_disk[tid][line - 1][:3] if line <= len(texts_on_disk[tid]) and rng.random() < 0.7 \
                    else rng.choice(WORDS)
                sides.append({"text": tid, "line": line, "quote": quote or "x"})
            else:
                side = {"source": rng.choice(ids + (["nope"] if rng.random() < 0.1 else [])), "where": "第一条"}
                if rng.random() < 0.5:
                    side["quote"] = rng.choice(WORDS)
                if rng.random() < 0.3:
                    side["strength"] = rng.choice(("must", "should"))
                sides.append(side)
        status = rng.choice(("open", "decided", "closed"))
        item = {"id": "C-%d" % k, "kind": kind, "title": "条目 %d" % k, "sides": sides, "status": status}
        if status == "open":
            item.update(ask="怎么办？", meanwhile="先不动。")
        else:
            item["resolution"] = "定了。"
            if status == "decided" or rng.random() < 0.5:
                if rng.random() < 0.5:
                    item["decided_by"] = {"who": "ai", "when": rng.choice(DATES), "rule_applied": rng.randint(1, 4)}
                else:
                    item["decided_by"] = {"who": "principal", "when": rng.choice(DATES), "words": "就这样。",
                                          "source": "邮件"}
        items.append(item)
    return {"schema": support.SCHEMA, "project": "属性测试", "updated": rng.choice(DATES),
            "sources": sources, "texts": texts, "items": items}


def write(folder, register):
    return support.write_json(Path(folder) / "register.json", register)


def random_json(rng, depth=0):
    """形状随意的 JSON 值，键多半取登记表认得的键，好钻进 check 的各个分支。"""
    keys = ("schema", "project", "updated", "sources", "texts", "items", "id", "title", "version", "date",
            "status", "file", "sha256", "superseded_by", "external", "expires", "kind", "sides", "source",
            "text", "line", "quote", "where", "strength", "decided_by", "who", "when", "rule_applied", "words",
            "resolution", "ask", "meanwhile", "label")
    roll = rng.random()
    if depth > 3 or roll < 0.35:
        return rng.choice((None, True, False, 0, 1, -1, 2.5, "", " ", "in_force", "open", "conflict", "ai",
                           "2026-06-01", "2026-02-30", support.SCHEMA, "s0", "rules/none.md", "a" * 64, [], {}))
    if roll < 0.6:
        return [random_json(rng, depth + 1) for _ in range(rng.randint(0, 3))]
    return {rng.choice(keys): random_json(rng, depth + 1) for _ in range(rng.randint(0, 5))}


def as_text(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)
