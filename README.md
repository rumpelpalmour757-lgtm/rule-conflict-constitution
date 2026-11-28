# <img src="docs/images/logo.svg" width="32" height="32" alt=""> AI 协作宪法

几份项目规范互相矛盾时，AI 该照哪条做？哪一步需要由人拍板？《AI 协作宪法》给出七层优先顺序和同层规则冲突的五步裁决，也约定怎样如实记录检查、审读和采纳结果。

**[从一页卡片开始](CARD.md)** · [宪法全文](CONSTITUTION.md) · [下载 v1.0 ZIP](https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/releases/download/v1.0/rule-conflict-constitution-v1.0.zip) · [English](README.en.md)

## 三种用法

1. **在对话里用。** 把[一页卡片](CARD.md)贴进项目指令或第一条消息。告诉 AI 谁对成果有最终决定权、采用哪几份规则及其版本、哪些成果已经采纳。卡片不到 5000 字节。
2. **有多份规范要一起用。** 除了贴卡片，把[宪法全文](CONSTITUTION.md)、[冲突裁决办法](docs/conflict-resolution.md)和项目自己的规范一起交给 AI。需要留存裁决时，复制一份[冲突登记表模板](templates/conflict-register.json)。团队授权和文件摆放见[使用指南](docs/usage.md)。
3. **核对一张登记表。** 在仓库根目录用 Python 3.9 或以上版本运行下面的命令。脚本只用标准库。运行别人提供的登记表之前，先确认表里列出的文件路径，因为脚本会读取它们。

```sh
python3 -I -B scripts/conflict_register.py check examples/help-center/conflict-register.json --texts-root examples/help-center
```

## 帮助中心里的一条冲突

示例里，帮助中心的写作规范要求退款文章称读者为“你”，客服规范要求称“您”。两份规范同一天生效，都写成硬性要求，适用范围也一样。前四步分不出先后，AI 就把两句原文及其位置列给负责人，保留已采纳的文章，等负责人决定。你可以在[帮助中心示例](examples/README.md)里看到这条冲突（HC-01）的登记内容，以及脚本生成的待决定清单。

[优先顺序与五步裁决图](docs/images/cover.svg) · [逐步裁决示例](docs/conflict-resolution.md) · [核对脚本](scripts/conflict_register.py)

## 验证到哪一步

- **登记表脚本。** v1.0 在 Linux 上通过了 102 项测试，Windows 的验证来自 GitHub CI，macOS 尚未验证。可在根目录运行 `python3 -I -B tests/run_tests.py`。[发布时的 CI 结果](https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/runs/43740706277) · [最近的测试运行](https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/workflows/tests.yml)
- **AI 是否照规则做。** 作者用同一模型（Claude）的新实例做了三轮场景测试。第三轮的七道新题，无规则对照也全部答对。其他模型和真实项目的效果尚未验证。脚本能核对登记表及其引用的文件，裁决和采纳仍由人和 AI 按条文执行。[场景、方法与各轮结果](docs/scenario-tests.md)

## 来源与许可

本仓库的中文正本为 v1.0，改写自[小说写作工坊](https://github.com/rumpelpalmour757-lgtm/novel-workshop)宪法 NWC-1.7 的通用部分。[BJM 通用迁移包](https://github.com/rumpelpalmour757-lgtm/bjm-portable)有自己的工作流和独立版本的宪法。英文译本以中文为准，仅经译者自查。[逐条来源对照](docs/source.md) · [中英术语表](en/glossary.md) · [变更记录](CHANGELOG.md)

作者 Celeste。v1.0 的条文、文档和脚本由 Claude 按作者的决定编写和测试。Copyright (c) 2026 Celeste. [MIT 许可](LICENSE)
