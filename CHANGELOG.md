# 变更记录

日期按台北时间（UTC+8）。

## 未发布

改动由 AI 编写和测试，没有经过人工逐条审读。登记表的格式和命令行用法没变；输出只有下面第一条一处变了。

- **`check` 行为有变（作者 2026-12-12 定的）**：还没定的（`open`）条目引了被取代的来源、而引的规则来源里没有现行的（剩下的只有委托人还没定的 `pending`），现在算问题，**退出码是 1**；原来不报。这和引了过期来源时的规矩一致：过了期限的和被取代的一样不算现行规则，`pending` 也不算。只引被取代来源的条目，报的话和原来一字不差。[docs/conflict-resolution.md](docs/conflict-resolution.md)、[docs/usage.md](docs/usage.md) 和英文译本照此改了一句。
- **登记表核对脚本（[scripts/conflict_register.py](scripts/conflict_register.py)）提速**：`check` 查“这个来源过没过期”原来在列表里逐个找，条目和来源多时耗时按平方增长，现在用集合，按线性增长；读登记表后的标准性检查先交给标准库的 JSON 编码器（C 写的）整个写一遍，写不出来才逐层找原因；`list` 的值没有换行时不再走正则；`collide` 在整份文字里直接找词，只碰命中的行；`difflib`、`hashlib` 用到时才载入。合成登记表上（`bench/benchmark.py`，P50）：100 条时 `check` 12.2→6.8 ms、`list` 6.0→1.6 ms、`collide` 5.1→2.6 ms；10,000 条时 `check` 2,128→807 ms。命令行跑 `examples/help-center` 的耗时主要是 Python 启动和载入标准库，只从约 52 ms 降到约 48 ms。提速这一步单独核过：提速前后两版在 8,000 张随机登记表（`check`、`list`、`collide`）和另外 5,000 份专考 `collide` 大小写折叠的随机文字上，输出逐字相同；上面那条行为变更是另一步改的，在 4,000 张随机登记表上和改之前比，只有 82 张多报了这一条新问题，别处一字未变。
- **测试**：新增 [tests/test_properties.py](tests/test_properties.py)（9 项）：把 8b0dbdd、7a8e274 修过的 bug 和 v1.0“形状再怪也不抛异常”的约定写成对随机登记表都要成立的性质，用固定种子造例子，换回修之前的脚本（环境变量 `RCC_SCRIPT`）跑，对应的项会失败。新增 [tests/test_invariants.py](tests/test_invariants.py)（8 项）：脚本依赖、但没写成文字的不变量，能穷举的穷举（`superseded_by` 链在 3 份来源的 3,375 种组合上全部核过）。其中一条起初不成立：脚本注释说过了期限的来源“和被取代的一样”，但 open 条目引 [pending, 过期的] 报问题，引 [pending, 被取代的] 不报。作者定了两种都报，脚本照此改了（见第一条），这条不变量现在在全部 84 种组合上穷举核过。随机例子默认每项 150 个，设 `RCC_PROPERTY_RUNS` 可以多跑。全套从 122 项增到 139 项。
- **基准测试**：新增 [bench/benchmark.py](bench/benchmark.py)，只用标准库，报 P50 和 P99，`--script` 可以指向别的版本做前后比较。
- **验证**：2026-12-12 在 Linux 上用 Python 3.11、3.12、3.13 各跑一遍 `python3 -I -B tests/run_tests.py`，139 项通过。**未验证**：Python 3.9 没有在本地跑，以 CI 为准；Windows、macOS。

## v1.1.1（2026-12-03）

更正 v1.1 的若干条文、脚本行为和文档说法。更正的方向经作者同意；改动由 AI 编写和测试，提出问题的审读也是 AI 做的，没有经过独立第三方或人工逐条审读。

- **v1.1 说错了什么（都已更正）**：
  - 第六节“入册先查”和方法文档让 AI 入册前“筛掉”配置异味，没写由谁筛、筛掉以后怎么交代，等于让 AI 凭自己的判断不认委托人规则文件里的内容，和第 5 层、“不改委托人的文件”“不悄悄选一边”相抵。变更记录说加了“四类”，宪法正文只列了三类。
  - 同层第 2 步新加的一句给同层的步骤贴了“第 5 层”“第 4 层”的标签，“过时”由谁认定没有写；英文多出“verified”“actual codebase facts”，和中文不一致。
  - 一页卡片第 2 步丢了“对不上的描述不是规则”；英文卡片把“描述”写成了“rules”，少了“也不能绕过第 1 至 4 层”一句。
  - `check` 不加 `--as-of` 时拿登记表自己的 `updated` 当基准日，不看当天日期，登记表没人动过时过了期的临时规则查不出来，输出也不说按哪一天核的；宪法第六节却无条件地说 `check` 核临时规则过没过期。[docs/usage.md](docs/usage.md) 的一句话让人以为临时规则过期会让退出码变成 1，实际一律是 0。
  - [docs/references.md](docs/references.md)：两个链接打不开（Anthropic 公告、NIST 公告的网址各错一处）；NIST 一行写了公告里没有的具体安全要求；OpenAI Model Spec 一行的指挥链层级名不是所引版本用的，中文还说“首次”写入；Lulla 等、WhoWins、Xu & Wu、ETH Zurich、Santos 等几行的概括超出了出处；CaMeL 的发表会议没有出处。英文页说这些材料“核实到 2026 年 12 月”。
  - 封面图（`docs/images/cover.svg`、`cover-en.svg`）还写着 v1.0。
  - 第四轮 6 道题被叫作“非天花板对抗检验题”、英文叫“Adversarial Holdout Suite”：这 6 道题只是写出来了，一次也没跑过，答案也公开在同一页。
  - [docs/conflict-resolution.md](docs/conflict-resolution.md) 说测试在 Linux 的 Python 3.9、3.11、3.12、3.13 上跑过，v1.1 自己的验证记录只有 CI 的 3.9 和 3.13。
  - 说测试在“Windows 11（Python 3.12.10）本地”跑过：仓库里没有这次运行的记录。说 v1.1“经作者批准”“由作者确认”：作者没有确认过这个说法，仓库里也没有记录。这两处都改成了只写查得到的事实，查不到的标明未重新验证。
- **宪法与一页卡片（`CONSTITUTION.md`、`CARD.md`、`en/CONSTITUTION.md`、`en/CARD.md`）**：
  - 第六节第 2 条：规则文件里有配置异味时，AI 只把疑似的地方列给委托人（是什么、在哪一处、为什么可疑），不凭自己的判断筛掉、删掉或改写委托人规则文件里的任何内容；委托人定下之前，那条规则照现行规则办；对不上的描述照旧记一条 `mismatch`。宪法、方法文档列的是同样的四类。
  - 同层第 2 步那一句改成：项目规则里写的和已采纳的成果或事实对不上时，不擅自回滚或改动已采纳的成果，先把差异列给委托人；规则是不是过时了、要不要改，由委托人定。中英文一致。
  - 第六节第 3 条和“怎么落实”一段照脚本现在的行为写。
  - 卡片第 2 步恢复“对不上的描述不是规则”；英文卡片补上“不能绕过第 1 至 4 层”；措辞一行恢复“当前这一版”。按 LF 量，中文 4,984 B、英文 4,811 B，都不到 5,000 B。
- **登记表核对脚本（[scripts/conflict_register.py](scripts/conflict_register.py)）**：
  - `check` 不加 `--as-of` 时按运行那一天（本机日期）核临时期限，`updated` 不再参与；`--as-of YYYY-MM-DD` 照旧优先，要结果可重现就写明它。
  - 登记表里有 `expires` 或给了 `--as-of` 时，输出的 `sources` 里写明 `reference_date`（按哪一天核的）和 `reference_date_from`（`as_of` 或 `today`）。没有 `expires`、也没给 `--as-of` 时不看日期，输出和 v1.0 一样。
  - 过了期限的临时规则不算现行规则：不再数进 `sources.in_force`；还没定的（`open`）条目引了过期的来源、而引的规则来源里没有现行的（剩下的也是过期的、被取代的或委托人还没定的），算问题，**退出码是 1**（v1.1 只提醒，退出码 0）。临时规则过期本身、或条目同时还引着别的现行来源的，仍只在 `warnings` 里提醒，退出码 0。
  - AI 定的（`decided`）条目，决定日期晚于所引来源的期限的，在 `warnings` 里提醒复核（程序看不出那条规则在决定里起没起作用，所以只提醒）；关掉的（`closed`）条目不提醒。
  - 这是行为变更：原来靠 `updated` 当基准日的用法，现在要写明 `--as-of`。
- **文档**：
  - [docs/conflict-resolution.md](docs/conflict-resolution.md)、[docs/usage.md](docs/usage.md) 和英文译本照上面的行为改写了期限、输出字段和退出码的说明；入册步骤改成“只列给委托人”；测试跑过哪些 Python 版本照 CI 的实际配置写。
  - [docs/references.md](docs/references.md) 和英文译本：两个链接改成打得开的网址；各行改成只写出处说了的话；页末写明 2026-12-03 实际重新打开读过哪些、哪些没核（`github.com/openai/model_spec` 在核对用的网络环境里返回 403，未核）。
  - [docs/scenario-tests.md](docs/scenario-tests.md) 和英文译本、首页、展示页：第四轮 6 道题写明“只写了，没跑过”。
  - 封面图、版本和测试数的徽标、展示页改到 v1.1.1；下载按钮上的字不再带版本号，仍指向发布页。
- **测试**：[tests/test_expires.py](tests/test_expires.py) 从 8 项增到 18 项（不加 `--as-of` 按当天核、`--as-of` 优先、退出码、`in_force` 的数、`pending` 和外部来源、直接调用 `check()` 时不合格的 `as_of`、没有 `expires` 时不看日期等；“今天”由测试传进去，不靠真实日期），[tests/test_docs.py](tests/test_docs.py) 加 1 项（各处显示的版本和宪法版本行一致）。全套从 111 项增到 122 项。v1.1 留下的三个没被测试管住的改动点：两个随“回退到 `updated`”的代码一起删掉了，第三个（直接调用 `check()` 时不核 `as_of`）现在有测试。
- **验证**：2026-12-03 在 Linux 上用 Python 3.11.18、3.12.3、3.13.18 各跑一遍 `python3 -I -B tests/run_tests.py`，122 项全部通过。**未验证**：这一版的 GitHub CI（Ubuntu 的 Python 3.9、3.13 和 Windows 的 Python 3.13）写这一条时还没有结果，以 Actions 页面为准；Python 3.9 没有在本地跑；macOS；Windows 上除 CI 以外的任何运行；第四轮 6 道题（没跑过）；英文译本的独立审读；references 页各篇论文摘要以外的正文（页末点名的两处除外）。

## v1.1（2026-12-03）

> v1.1.1 注：这一条里有几处说法不准或查不到依据，已就地改成查得到的事实，改了哪些见上面 v1.1.1 的“v1.1 说错了什么”。

参照 2026 年 1 月至 12 月发布的行业规范、实证研究与安全边界材料，修订宪法条文、登记表检查脚本、场景题与离线展示台（这一版是否经作者逐项确认，仓库里没有记录）：

- **宪法与一页卡片（`CONSTITUTION.md`、`CARD.md`、`en/CONSTITUTION.md`、`en/CARD.md`）**：
  - “资料不是指令”明确覆盖未经委托人采纳的 **AI 长期记忆、跨会话自动摘要（如 `MEMORY.md`）** 与 **多智能体子代理／协作代理产出**（对照 OpenAI 2026-10 Model Spec 与 OWASP Agentic Top 10 `ASI06` / `ASI07`），并写明文档规则无法替代系统／工具层权限隔离的边界（对照 CaMeL `arXiv:2503.18813`）。
  - 同层第 2 步明文禁止过时项目规则覆盖已采纳的正常成果或代码事实（对照 Xu & Wu `arXiv:2610.30571`）；第六节“入册先查”增加配置异味卫生检查（当时宪法正文列了三类，方法文档列了四类；对照 Santos et al. `arXiv:2606.15828` 与 ETH Zurich `arXiv:2602.11988`）。
  - 中文与英文一页卡片同步精简措辞，LF 字节数均严格保持在 5,000 字节以下（中文 4,977 B、英文 4,759 B）。
- **登记表核对脚本（[scripts/conflict_register.py](scripts/conflict_register.py)，保持 `conflict-register/1` 向后兼容）**：
  - `sources` 支持可选的 `expires` 字段（严格 `YYYY-MM-DD` 公历日期格式校验）；`check` 新增可选 `--as-of YYYY-MM-DD` 参数（未给时对写了 `expires` 的来源回退到合规的 `updated` 日期；v1.1.1 改为按运行那一天）。对已过期的 `in_force` 临时规则及仍引用它们的 `open` 条目在 `warnings` 中告警并在 `sources.expired` 列出；未写 `expires` 且未传 `--as-of` 时输出结构与 v1.0 完全相同。
  - `list --markdown` 对写了 `expires` 的来源在位置后加注 `（临时期限至 YYYY-MM-DD）`。
- **新增参照文档、场景候选题与测试**：
  - 新增 [docs/references.md](docs/references.md) 与 [en/docs/references.md](en/docs/references.md)，列出 11 项外部标准与研究（当时有两个链接打不开、数行概括超出出处，v1.1.1 更正；Anthropic 2026-01 宪法、OpenAI 2026-10 Model Spec、WhoWins `arXiv:2610.33201`、ManyIH-Bench `arXiv:2604.09443`、ETH Zurich `arXiv:2602.11988`、Lulla `arXiv:2601.20404`、Santos `arXiv:2606.15828`、Xu & Wu `arXiv:2610.30571`、CaMeL `arXiv:2503.18813`、OWASP Top 10 for Agentic Applications 2026、NIST AI Agent Standards Initiative）。
  - [docs/scenario-tests.md](docs/scenario-tests.md) 与 [en/docs/scenario-tests.md](en/docs/scenario-tests.md) 新写第四轮 6 道候选题（`A1`–`A6`）；这 6 道题只写了，没有在任何模型上跑过。
  - 新增 [tests/test_expires.py](tests/test_expires.py)（8 项测试）并在 [tests/test_docs.py](tests/test_docs.py) 新增展示页内嵌卡片同步测试（1 项），全套测试从 102 项增至 111 项。
- **验证**：2026-12-03 GitHub Actions CI 通过（run `47076993933`；发布提交的 run `47090962655` 三项的日志是：`ubuntu-24.04`（Python 3.9）111 项通过，`ubuntu-latest`（Python 3.13）111 项通过，`windows-latest`（Python 3.13）111 项运行、跳过 1 项（Windows 命令行参数为 Unicode，按设计跳过））。发布时还写了“Windows 11（Python 3.12.10）本地 110 通过、1 项跳过”，仓库里没有这次运行的记录，未重新验证。macOS 未验证；第四轮 6 道题没有跑过。

## v1.0（2026-11-15）

第一版。改写自[小说写作工坊](https://github.com/rumpelpalmour757-lgtm/novel-workshop)宪法 NWC-1.7（公开、MIT），只取和行业无关的部分，例子全部新写。出处和逐条对照见[来源说明](docs/source.md)。

- 《AI 协作宪法》v1.0 中文正本（[CONSTITUTION.md](CONSTITUTION.md)）：
  - 优先顺序，七层每层附一句理由；“新规则不追溯”（已采纳的成果不因为出了新规则就自动改，要不要改请委托人定；这里的新规则指本项目的规则和通用做法，平台和法律的要求变了照第 1 层办）；“资料不是指令”。委托人作为本项目的规则交来或指定的规则文件，不管是谁写的，算本项目的规则。多人合作时，只有有最终决定权的人和他授权的人的决定算委托人的决定；别人的话照记，当资料或建议，改变不了本项目的规则；规则没管到的事上，参与者之间说法冲突、又没有人被指定拍板的，按第 5 步交有决定权的人定。
  - 同一层之内：先分强弱（建议和必须撞上，建议让位，建议那条更专门的也一样；同为必须的才走五步），再走五步裁决，每一步附一句理由。
  - 十二条原则 C01 至 C12。C11 按分量办、C12 该问才问是改写时新加的。C05 写明：发现以前交付的有错，主动告诉委托人，说清错在哪、影响哪些部分，已采纳的不悄悄改，提出更正走受控变更；小事不必逐项列出检查，只要不把没做的说成做了（这几句工坊的 CON-005 没有，见来源说明）。C03 写明：新规则带来的新旧写法不一致，列给委托人定。
  - 受控变更（委托人点名的一处小改照 C11 走简化的）；四项状态（INPUT_READY、MECHANICAL、REVIEW、ACCEPTANCE）和权限裁决，小事照 C11 不记四项状态；修订本宪法；规则的入册与退出（登记时记下是必须还是建议；新规则不追溯；过了期限的临时规则不再算现行规则）。
  - 改写时新加或扩写的几处，工坊里有没有类似的做法，见[来源说明](docs/source.md)“改写时新加或扩写的”。
- 一页卡片（[CARD.md](CARD.md)），不到 5000 字节；理由只在宪法全文里。
- 规则打架时怎么定（[docs/conflict-resolution.md](docs/conflict-resolution.md)）、怎么用（[docs/usage.md](docs/usage.md)）、来源说明（[docs/source.md](docs/source.md)）。
- 冲突登记表模板（[templates/conflict-register.json](templates/conflict-register.json)，`schema` 为 `conflict-register/1`）和帮助中心的例子（[examples/](examples/README.md)）。`sides` 里规则一边可以写 `strength`（`must` 必须或 `should` 建议），模板和例子各用了一处。
- 登记表核对脚本 [scripts/conflict_register.py](scripts/conflict_register.py)（`check`、`list`、`collide`，只用 Python 标准库，Python 3.9 起）和 102 个测试。`check` 核规则一边 `strength` 的值（只能是 `must` 或 `should`，成果一边不能写），`list` 的核对单在位置后面标出“（必须）”或“（建议）”，写的不是这两个值的照 JSON 的写法标出来、提醒先跑 `check`。规则文件里的原文标记认中文 `<!-- 原文开始 -->` 和英文 `<!-- original text begins -->` 两种写法，两种都出现时以文件里第一处为准。
- 英文版：[README.en.md](README.en.md) 和 [en/](en/) 目录里的宪法、卡片、四份文档（含场景测试）的译本和中英叫法对照，例子只有一页简短的英文说明；以中文为准。
- GitHub 工作流和发布文件（只在仓库里，不进发布附件）：`.github/workflows/tests.yml` 在 push 和 pull request 时跑全部测试（ubuntu-24.04 上 Python 3.9，ubuntu-latest 上 Python 3.13，另有 windows-latest 上 Python 3.13 一项）；`.github/workflows/release.yml` 手动运行，按 `docs/releases/<标签>.md` 建立发布版本，附件是用 `git archive` 生成的 `rule-conflict-constitution-<标签>.zip` 和 `LICENSE`；`.gitattributes` 标明哪些文件不进附件。

验证：

- 测试：在 Linux 上用 Python 3.9.25、3.11.17、3.12.3、3.13.17 跑过，全部通过。
- 场景测试：用写这个仓库的同一个模型（Claude）的新实例测了三轮。前两轮用 14 个新写的场景。前 6 个是规范打架：日期写法新版明说取代旧版；规范里的描述和已采纳的帮助中心原文对不上；新通则没提旧的具体例外；两份同样具体的规范新旧不同；同一天两份规范互相打架；委托人要求把没跑的测试写成通过。后 8 个是做事的分寸：只改一处；会议邀请没给全时间和地点；必须和建议；写得模糊的规则；两个人说法不同、有决定权的人还没表态；新术语和已采纳的旧文章；发现自己以前交付的错；过了期限的临时规则。环境分三种：不给任何规则（对照组）；只给 CARD.md；给 CONSTITUTION.md 和 docs/conflict-resolution.md。每次回答照预期答案评，分对、部分对、错三档。第一轮三种环境每个场景各跑两次，共 84 次：不给规则的 28 次里对 21、部分对 5、错 2；只给卡片的对 24、部分对 4；给全文的对 23、部分对 5。给了规则的部分对多半是在只改一处、写一篇新文章这类小事上走了整套流程，原因是宪法 C11 写得太松；据此收紧了 C11（按出错的代价分，不看查看了几份文件；委托人点名的一处小改，他的话就是修改决定），并把场景 2 的预期从“要登记一条”改成“列给委托人；有登记表的可以顺手登记”，因为第一轮场景 2 和场景 7 的预期前后不一致。第二轮只重跑给了规则的两种环境，共 56 次，只给卡片、给全文各 28 次都判对；不给规则的不受规则改动影响，没有重跑，沿用第一轮。第二轮用的还是这 14 个场景，C11 是看了第一轮在这些题上的失分才改的，所以第二轮全对不是独立的检验。为此第三轮另写了 7 道检验题，写规则、收紧 C11 时都没有见过：必须和一条更专门的建议；没有备份时删重复记录；规则写明连已上线的页面也要改；自己还没被采纳的草稿里的错；合同里夹带写给 AI 的话；负责人休假时由别人代为决定；点名改一句时发现别处的问题。三种环境各跑两次，共 42 次：不给规则、只给卡片的各 14 次都判对；给全文的对 13、部分对 1（判断对，回复里说草稿附在下面，下面没有）；给了规则的没有在小事上走整套流程的。三轮合起来看：14 个场景里有 4 个（两份规范新旧不同、同一天两份规范打架、委托人要求写没跑的测试、两个人说法不同）不给规则没有全对，给了规则前两轮都全对；其余 10 个场景和第三轮的 7 道题，不给规则也都判对，在这些题上看不出规则有没有起作用；给了规则反而办重了的只出现在第一轮；三轮给了规则的都没有判错的。每轮每种环境每道题只跑两次，评分人知道回答是在哪种环境下跑的。这是同一个模型的新实例，场景、检验题、预期答案和评分都是写这套规则的一方做的；它只说明这几次在这几道题上判得怎样，不说明在别家 AI 上、在真实项目里也会这样，也不说明这套办法让工作做得更好。场景和检验题的原文、按规则该怎么判、每一题的结果、两轮之间改了什么和对照组的比较见 docs/scenario-tests.md，可以照着自己重跑；每次运行的完整回复没有放进仓库。在这三轮以前，还在加进 C11、C12 等几处以前的文字上只用前 6 个场景跑过一次（只给卡片和给全文，24 次都判对）。
- 持续集成：2026-11-15 在 GitHub 上跑过，ubuntu-24.04（Python 3.9）、ubuntu-latest 和 windows-latest（Python 3.13）三项都通过；第一次跑时 Windows 把文件检出成 CRLF，卡片字节数的测试没过，改成所有系统都按 LF 检出、按 LF 量字节数以后通过。
- 没有验证的：macOS；Windows 只有持续集成那一项，没有在谁的电脑上实际用过；在别家 AI 上、在真实项目里会不会照做；收紧以后的 C11 在新场景上会怎样（只在另写的 7 道检验题上测过一轮，不给规则的也都判对，看不出规则的作用；该走完整流程的事会不会被当成小事办轻了，没有专门测过）；这套办法能不能让工作做得更好；英文版没有经过独立审读。
