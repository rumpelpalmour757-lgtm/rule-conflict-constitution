"""自动合并的判定（.github/workflows/auto-merge.yml 里的那段 bash）：把修过的并发、状态类 bug 推广成整类检查。

取出工作流里的真脚本来跑，只把 gh 换成读本地 JSON 的假命令，把 sleep 换成不等。对应的修复：
  3d824b0  两个 PR 看着同一个 main 都合了进去；从 .github/ 改名移出没算改动；审阅人变了主意；接口失败。
  5e1df57  只有 push 的 CI、没有 PR 自己的 CI；核对期间 PR 变了；状态还没算出来。
发布附件里没有 .github/，Windows 上没有合用的 bash 和 jq：这两种情形跳过。
"""

import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate  # noqa: E402
import support  # noqa: E402

WORKFLOW = support.REPO / ".github" / "workflows" / "auto-merge.yml"
REPO = "o/r"
# 假的 gh：路径去掉查询串后对应一个 JSON 文件。PR 合并以后 main 就变了，别的 PR 都算落后。
GH = r"""#!/bin/bash
method=GET; path=; query=.; shift
while [ $# -gt 0 ]; do case "$1" in
  -X) method=$2; shift 2;; --jq) query=$2; shift 2;; -f) fields="$fields $2"; shift 2;; --paginate) shift;;
  *) path=$1; shift;; esac; done
path=${path#repos/o/r/}; file="$FAKE/$(tr / _ <<<"${path%%\?*}")"
case "$path" in *head_sha=*) sha=${path#*head_sha=}; file="$file.${sha%%&*}";; esac
if [ "$method" = PUT ]; then
  echo "$path$fields" >>"$FAKE/merged"
  for f in "$FAKE"/compare_*; do echo '{"behind_by":1}' >"$f"; done
  echo '{"merged":true}'; exit
fi
if [ "$method" = POST ]; then echo "$path" >>"$FAKE/posted"; exit; fi
if [ -e "$file.later" ] && [ -e "$file.seen" ]; then file="$file.later"; else : >"$file.seen"; fi
[ -e "$file" ] || { echo "no $file" >&2; exit 1; }
jq -r "$query" "$file"
"""


def script():
    """工作流里“run: |”下面那一段，去掉缩进。"""
    lines = WORKFLOW.read_text(encoding="utf-8").split("\n")
    start = next(number for number, line in enumerate(lines) if line.strip() == "run: |")
    indent = len(lines[start]) - len(lines[start].lstrip()) + 2
    return "\n".join(line[indent:] for line in lines[start + 1:])


def good(number):
    sha = "sha%d" % number
    run = {"status": "completed", "conclusion": "success"}
    return {"pr": {"number": number, "state": "open", "draft": False, "labels": [], "changed_files": 1,
                   "mergeable": True, "mergeable_state": "clean", "base": {"ref": "main", "sha": "base"},
                   "head": {"ref": "claude/x%d" % number, "sha": sha, "repo": {"full_name": REPO}}},
            "reviews": [], "files": [{"filename": "README.md"}],
            "runs": [dict(run, event="push"), dict(run, event="pull_request")], "total": None,
            "checks": [dict(run, name="tests")], "status": {"total_count": 0, "state": "pending"}, "behind": 0,
            "later": None}


def review(user, state):
    return {"user": {"login": user}, "state": state}


def change(path, value):
    def apply(case):
        *parents, last = path
        for key in parents:
            case = case[key]
        case[last] = value
    return apply


def later(path, value):
    """第一次读以后，PR 变成这样。"""
    def apply(case):
        case["later"] = copy.deepcopy(case["pr"])
        change(path, value)(case["later"])
    return apply


DONE = {"status": "completed", "conclusion": "success"}
# 每一项单独出现就不该合。
BLOCKERS = {
    "草稿": change(("pr", "draft"), True),
    "目标不是 main": change(("pr", "base", "ref"), "dev"),
    "no-automerge 标签": change(("pr", "labels"), [{"name": "x"}, {"name": "no-automerge"}]),
    "要求修改": change(("reviews",), [review("a", "APPROVED"), review("a", "CHANGES_REQUESTED")]),
    "要求修改以后只留了言": change(("reviews",), [review("a", "CHANGES_REQUESTED"), review("a", "COMMENTED")]),
    "别人批准抵不掉": change(("reviews",), [review("a", "CHANGES_REQUESTED"), review("b", "APPROVED")]),
    "改了 .github": change(("files",), [{"filename": "a"}, {"filename": ".github/workflows/tests.yml"}]),
    "从 .github 改名移出": change(("files",), [{"filename": "a", "previous_filename": ".github/a"}]),
    "文件太多": change(("pr", "changed_files"), 3001),
    "没有 CI": change(("runs",), []),
    "只有 push 的 CI": change(("runs",), [dict(DONE, event="push")]),
    "CI 没跑完": change(("runs",), [dict(DONE, event="push"), {"event": "pull_request", "status": "in_progress",
                                                             "conclusion": None}]),
    "CI 有一次没过": change(("runs",), [dict(DONE, event="pull_request"), dict(DONE, event="push",
                                                                          conclusion="failure")]),
    "CI 列表不全": change(("total",), 101),
    "别的检查没过": change(("checks",), [dict(DONE, name="x", conclusion="cancelled")]),
    "别的检查没跑完": change(("checks",), [{"name": "x", "status": "queued", "conclusion": None}]),
    "提交状态没过": change(("status",), {"total_count": 1, "state": "failure"}),
    "落后 main": change(("behind",), 2),
    "读不出落后几个": change(("behind",), None),
    "有冲突": change(("pr", "mergeable"), False),
    "合并受限": change(("pr", "mergeable_state"), "blocked"),
    "一直算不出能不能合": change(("pr", "mergeable"), None),
    "核对期间又推了提交": later(("head", "sha"), "other"),
    "核对期间 main 变了": later(("base", "sha"), "other"),
    "核对期间改回草稿": later(("draft",), True),
    "核对期间来源换成别的仓库": later(("head", "repo", "full_name"), "evil/r"),
    "核对期间分支改了名": later(("head", "ref"), "feature"),
    "核对期间关掉了": later(("state",), "closed"),
}
# 这些不影响合并。
HARMLESS = {
    "收回了要求": change(("reviews",), [review("a", "CHANGES_REQUESTED"), review("a", "DISMISSED")]),
    "改成批准": change(("reviews",), [review("a", "CHANGES_REQUESTED"), review("a", "APPROVED")]),
    "跳过的检查": change(("checks",), [dict(DONE, name="x", conclusion="skipped"), dict(DONE, name="y",
                                                                                  conclusion="neutral")]),
    "提交状态过了": change(("status",), {"total_count": 1, "state": "success"}),
    "别的标签": change(("pr", "labels"), [{"name": "automerge"}]),
    "名字像 .github": change(("files",), [{"filename": "docs/.github/a"}, {"filename": ".githubx"}]),
}


@unittest.skipUnless(WORKFLOW.is_file() and not support.WINDOWS and shutil.which("bash") and shutil.which("jq"),
                     "要有 .github/、bash 和 jq")
class AutoMerge(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        gh = support.write_text(self.dir / "bin" / "gh", GH)
        gh.chmod(0o755)
        self.script = "sleep() { :; }\n" + script()

    def run_workflow(self, cases, drop=(), listed=None):
        """跑一遍，返回 (退出码, 合了哪几个 PR 的哪次提交)。drop 里的文件删掉，当作接口失败。"""
        fake = self.dir / "fake"
        shutil.rmtree(fake, ignore_errors=True)
        fake.mkdir()

        def put(name, value):
            (fake / name).write_text(json.dumps(value), encoding="utf-8")
        put("pulls", listed or [case["pr"] for case in cases])
        for case in cases:
            pr = case["pr"]
            number, sha = pr["number"], pr["head"]["sha"]
            put("pulls_%d" % number, pr)
            if case["later"]:
                put("pulls_%d.later" % number, case["later"])
            put("pulls_%d_reviews" % number, case["reviews"])
            put("pulls_%d_files" % number, case["files"])
            put("issues_%d_comments" % number, [])
            total = len(case["runs"]) if case["total"] is None else case["total"]
            put("actions_workflows_tests.yml_runs.%s" % sha, {"total_count": total, "workflow_runs": case["runs"]})
            put("commits_%s_check-runs" % sha, {"check_runs": case["checks"]})
            put("commits_%s_status" % sha, case["status"])
            put("compare_main...%s" % sha, {"behind_by": case["behind"]})
        for name in drop:
            (fake / name).unlink()
        env = dict(os.environ, PATH="%s%s%s" % (self.dir / "bin", os.pathsep, os.environ["PATH"]), FAKE=str(fake),
                   REPO=REPO, CI_FILE="tests.yml", DISPATCH_CI="false", GITHUB_STEP_SUMMARY=str(self.dir / "summary"))
        proc = subprocess.run(["bash", "-c", self.script], env=env, capture_output=True)
        self.log = (proc.stdout + proc.stderr).decode("utf-8", "replace")
        merged = (fake / "merged").read_text(encoding="utf-8").split("\n")[:-1] if (fake / "merged").exists() else []
        return proc.returncode, merged

    def test_each_blocker_alone_stops_the_merge(self):
        cases, names = [], list(BLOCKERS)
        for number, name in enumerate(names, 1):
            case = good(number)
            BLOCKERS[name](case)
            cases.append(case)
        code, merged = self.run_workflow(cases)
        self.assertEqual((code, [names[int(line.split("/")[1]) - 1] for line in merged]), (0, []), self.log)
        for number, name in enumerate(names, 1):
            with self.subTest(blocker=name):
                self.assertIn("#%d 不合：" % number, self.log)

    def test_forks_and_other_branches_are_never_merged(self):
        """列表里就筛掉，不留日志；列表和详情对不上时（列表里像是自己的），详情那一关也要拦住。"""
        for path, value in ((("head", "repo", "full_name"), "evil/r"), (("head", "ref"), "feature"),
                            (("head", "ref"), "xclaude/a")):
            with self.subTest(path=path, value=value):
                case = good(7)
                change(("pr",) + path, value)(case)
                self.assertEqual(self.run_workflow([case]), (0, []), self.log)
                self.assertEqual(self.run_workflow([case], listed=[good(7)["pr"]]), (0, []), self.log)
                self.assertIn("#7 不合：", self.log)

    def test_harmless_differences_do_not(self):
        for name, apply in HARMLESS.items():
            with self.subTest(name=name):
                case = good(7)
                apply(case)
                code, merged = self.run_workflow([case])
                self.assertEqual((code, merged), (0, ["pulls/7/merge merge_method=merge sha=sha7"]), self.log)

    def test_a_random_queue_merges_at_most_the_first_clean_one(self):
        """合进去一个，main 就变了，后面的都算落后：一次运行最多合一个，而且正是排在最前面的那个没毛病的。"""
        for seed, rng in generate.cases("auto-merge", runs=12):
            cases, clean = [], []
            for number in range(1, rng.randint(2, 5)):
                case, faults = good(number), rng.sample(sorted(BLOCKERS), rng.choice((0, 0, 1, 2)))
                for name in rng.sample(sorted(HARMLESS), rng.randint(0, 2)) + faults:
                    (BLOCKERS.get(name) or HARMLESS[name])(case)
                cases.append(case)
                if not faults:
                    clean.append(number)
            code, merged = self.run_workflow(cases)
            want = ["pulls/%d/merge merge_method=merge sha=sha%d" % (n, n) for n in clean[:1]]
            self.assertEqual((code, merged), (0, want), "seed %d\n%s" % (seed, self.log))

    def test_a_failed_api_call_never_counts_as_a_pass(self):
        for name in ("pulls_7", "pulls_7_reviews", "pulls_7_files", "actions_workflows_tests.yml_runs.sha7",
                     "commits_sha7_check-runs", "commits_sha7_status", "compare_main...sha7"):
            with self.subTest(name=name):
                code, merged = self.run_workflow([good(7)], drop=[name])
                self.assertNotEqual(code, 0, self.log)
                self.assertEqual(merged, [])

    def test_the_whole_repository_shares_one_queue(self):
        """两次运行同时看着同一个 main，就会都合：整个仓库只能有一个并发组，名字里不带分支或 PR 号。"""
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("\nconcurrency:\n  group: auto-merge\n  cancel-in-progress: false\n", text)


if __name__ == "__main__":
    unittest.main()
