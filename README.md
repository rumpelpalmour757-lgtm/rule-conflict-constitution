<p align="center">
  <img src="docs/images/logo.svg" alt="" width="76" height="76">
</p>

<h1 align="center">AI 协作宪法</h1>

<p align="center">
  <b>把工作交给 AI 以后什么优先、什么必须如实交代；几份规范打架时怎么定。</b>
</p>

<p align="center">
  <a href="#这是什么"><b>这是什么</b></a>
  &nbsp;·&nbsp;
  <a href="#交互展示台"><b>交互展示台</b></a>
  &nbsp;·&nbsp;
  <a href="#帮助中心里的一条冲突"><b>裁决示例</b></a>
  &nbsp;·&nbsp;
  <a href="docs/usage.md"><b>使用指南</b></a>
  &nbsp;·&nbsp;
  <a href="#三种用法"><b>三种用法</b></a>
  &nbsp;·&nbsp;
  <a href="#验证到哪一步"><b>验证到哪一步</b></a>
  &nbsp;·&nbsp;
  <a href="CONSTITUTION.md"><b>宪法全文</b></a>
  &nbsp;·&nbsp;
  <a href="README.en.md"><b>English</b></a>
</p>

<p align="center">
  <a href="CHANGELOG.md"><img alt="版本 v1.3.1" src="docs/images/home/badge-version.svg" width="91" height="26"></a>
  <a href="CONSTITUTION.md#二十二条原则"><img alt="原则 12 条" src="docs/images/home/badge-principles.svg" width="86" height="26"></a>
  <a href="#验证到哪一步"><img alt="测试 205 项" src="docs/images/home/badge-tests.svg" width="93" height="26"></a>
  <a href="CARD.md"><img alt="卡片不到 5000 字节" src="docs/images/home/badge-card.svg" width="149" height="26"></a>
  <a href="LICENSE"><img alt="许可 MIT" src="docs/images/home/badge-license.svg" width="79" height="26"></a>
  <a href="https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/workflows/tests.yml"><img alt="GitHub 上测试工作流的状态" src="https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/workflows/tests.yml/badge.svg"></a>
</p>

<p align="center">
  <a href="https://rumpelpalmour757-lgtm.github.io/rule-conflict-constitution/"><img alt="打开交互展示台（GitHub Pages）" src="docs/images/home/cta-showcase.svg" width="151" height="38"></a>
  <a href="https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/releases"><img alt="前往 GitHub Releases 下载" src="docs/images/home/cta-download.svg" width="155" height="38"></a>
  <a href="CARD.md"><img alt="复制一页卡片 CARD.md" src="docs/images/home/cta-card.svg" width="138" height="38"></a>
</p>

![AI 协作宪法的优先顺序和五步裁决：左边是七层优先顺序，上面的约束下面的；右边是同一层里规则打架时，先分强弱，建议和必须撞上，建议让位，两条都是必须的才按五步定，AI 可以按第 1 至 4 步自己定，前四步定不了的，第 5 步两条都不执行，只能由委托人定](docs/images/cover.svg)

## 这是什么

《AI 协作宪法》供把工作交给 AI 的人和团队使用。它列出七层规则的优先顺序，约定同一层的两条硬性要求发生冲突时怎样裁决，也说明交付时该怎样分别记录检查、审读和采纳结果。

## 交互展示台

无需本地配置，可直接打开 [线上双语交互展示台（GitHub Pages）](https://rumpelpalmour757-lgtm.github.io/rule-conflict-constitution/)，或在下载发布包后离线双击 [docs/index.html](docs/index.html)（零外部依赖、支持中英即时切换与明暗双主题）：

- **七层优先顺序浏览**：逐层查看约束关系与“资料不是指令”“诚实交代”底线。
- **五步裁决模拟器与 HC-01~HC-06 示例案例**：交互试算 `must` / `should` 强弱与五步裁决结果，浏览帮助中心登记表的全部条目（团队、规范和成果都是编的）。
- **一页卡片预览与一键复制**：直接查看并复制 `CARD.md` / `en/CARD.md` 原文（附实时 UTF-8 字节数）。

## 三种用法

1. **在对话里用。** 把[一页卡片](CARD.md)贴进项目指令；没有项目指令的，贴在第一条消息里，对话压缩以后重贴一次。告诉 AI 谁对成果有最终决定权、采用哪几份规则及其版本、哪些成果已经采纳。卡片不到 5000 字节。
2. **有多份规范要一起用。** 除了贴卡片，把[宪法全文](CONSTITUTION.md)、[冲突裁决办法](docs/conflict-resolution.md)和项目自己的规范一起交给 AI。需要留存裁决时，复制一份[冲突登记表模板](templates/conflict-register.json)。团队授权和文件摆放见[使用指南](docs/usage.md)。
3. **核对一张登记表。** 在仓库根目录用 Python 3.9 或以上版本运行下面的命令。脚本只用标准库。运行别人提供的登记表之前，先确认表里列出的文件路径，因为脚本会读取它们。

```sh
python3 -I -B scripts/conflict_register.py check examples/help-center/conflict-register.json --texts-root examples/help-center
```

## 帮助中心里的一条冲突

示例里，帮助中心的写作规范要求退款文章称读者为“你”，客服规范要求称“您”。两份规范同一天生效，都写成硬性要求，适用范围也一样。前四步分不出先后，AI 就把两句原文及其位置列给负责人，保留已采纳的文章，等负责人决定。你可以在[帮助中心示例](examples/README.md)里看到这条冲突（HC-01）的登记内容，以及脚本生成的待决定清单。

[逐步裁决示例](docs/conflict-resolution.md) · [核对脚本](scripts/conflict_register.py)

## 验证到哪一步

- **登记表脚本。** v1.3.1 共 205 项测试，2027-01-02 在 Linux 上用 Python 3.9、3.11、3.12、3.13 各跑一遍，全部通过。GitHub CI 在推送和合并请求时跑三项（Ubuntu 24.04 的 Python 3.9、Ubuntu-latest 的 Python 3.13、Windows-latest 的 Python 3.13）；这一版的 CI 结果这里不预先写，以“最近的测试运行”为准。v1.1 发布的那次提交，CI 三项都通过（当时 111 项；Windows 一项跳过 1 项）。v1.1 还写过“本机 Windows 11、Python 3.12.10 通过”，仓库里没有这次运行的记录，未重新验证。macOS 尚未验证。可在根目录运行 `python3 -I -B tests/run_tests.py`。[v1.1 CI 运行记录](https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/runs/47090962655) · [最近的测试运行](https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/workflows/tests.yml)
- **AI 是否照规则做。** v1.0 曾用同一模型（Claude）的新实例做了三轮场景测试（第三轮 7 道题无规则对照也全部答对）；v1.1 新写的第四轮 6 道候选题（位置偏见、过时规则、记忆投毒、子代理代签等）只是写出来了，一次也没跑过。其他模型和真实项目的效果尚未验证。脚本能核对登记表及其引用的文件，裁决和采纳仍由人和 AI 按条文执行。[场景、方法与各轮结果](docs/scenario-tests.md) · [2026 年参照与行业对照](docs/references.md)

## 来源与许可

本仓库的中文正本为 v1.3.1，改写自[小说写作工坊](https://github.com/rumpelpalmour757-lgtm/novel-workshop)（[展示台](https://rumpelpalmour757-lgtm.github.io/novel-workshop/)）宪法 NWC-1.7 的通用部分。[BJM 通用迁移包](https://github.com/rumpelpalmour757-lgtm/bjm-portable)（[展示台](https://rumpelpalmour757-lgtm.github.io/bjm-portable/)）有自己的工作流和独立版本的宪法（`BJM-AIC-1.3`）；同系列还包括[跨平台网络隐私与本机环境工具包](https://github.com/rumpelpalmour757-lgtm/cross-platform-privacy-environment-kit)（[展示台](https://rumpelpalmour757-lgtm.github.io/cross-platform-privacy-environment-kit/)）。英文译本以中文为准，仅经译者自查。[逐条来源对照](docs/source.md) · [参照与行业对照](docs/references.md) · [中英术语表](en/glossary.md) · [变更记录](CHANGELOG.md)

作者 Celeste。v1.0 的条文、文档和脚本由 Claude 按作者的决定编写和测试。v1.1 是在 v1.0 上的修订与扩展；v1.1 的内容作者是否逐项确认过，仓库里没有记录。v1.1.1 更正 v1.1 的若干说法和行为，更正的方向经作者同意，改动由 AI 编写和测试，没有经过独立第三方审读。v1.1.2 改的是核对脚本、测试和说明，条文没动；改动由 AI 编写和测试，没有经过独立第三方审读。v1.2 按 2026 年的新研究补了一条、更正了一句条文；改动由 AI 编写和测试，没有经过独立第三方审读。v1.3 参照 Claude 宪法第二版补了三处条文；改动由 AI 编写和测试，没有经过独立第三方审读。v1.3.1 改的是核对脚本、测试和说明，条文没动；改动由 AI 编写和测试，没有经过独立第三方审读。Copyright (c) 2026 Celeste. [MIT 许可](LICENSE)
