# <img src="docs/images/logo.svg" width="32" height="32" alt=""> AI Collaboration Constitution

When project guidelines disagree, which rule should an AI follow, and when should a person decide? The constitution defines seven layers of precedence and five steps for resolving conflicts within a layer. It also sets out how to report what was checked, reviewed and accepted.

**[Start with the one-page card](en/CARD.md)** · [Full constitution](en/CONSTITUTION.md) · [Download v1.0 ZIP](https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/releases/download/v1.0/rule-conflict-constitution-v1.0.zip) · [中文正本](README.md)

## Three ways to use it

1. **In a chat.** Paste the [one-page card](en/CARD.md) into the project instructions or first message. Say who has the final say, which rules and versions apply, and which deliverables that person has already accepted. The card is under 5,000 bytes.
2. **With several project guidelines.** Paste the card and supply the [full constitution](en/CONSTITUTION.md), the [conflict resolution guide](en/docs/conflict-resolution.md) and the project guidelines. To keep a record of decisions, copy the [register template](templates/conflict-register.json). The [usage guide](en/docs/usage.md) covers delegation and file layout.
3. **To check a register.** Run the following command from the repository root with Python 3.9 or later. The script uses only the standard library. Before running it on a register from someone else, check which file paths it names, as the script will read them.

```sh
python3 -I -B scripts/conflict_register.py check examples/help-center/conflict-register.json --texts-root examples/help-center
```

## A worked example

A help center’s writing guide requires the informal Chinese “你” in refund articles. Its customer support guide requires the formal “您” in the same articles. Both rules are mandatory, equally specific and dated the same day. The first four steps yield no decision, so the AI presents both passages and their locations to the person in charge and leaves accepted articles as they stand. See entry HC-01 in the [help center example](en/examples/README.md). The [full example and command output](examples/README.md) are in Chinese, as are the register template and the script’s help and error messages.

[Precedence and resolution diagram](docs/images/cover-en.svg) · [Examples for each step](en/docs/conflict-resolution.md) · [Checking script](scripts/conflict_register.py)

## How far it has been verified

- **Register checker.** The v1.0 suite passed 102 tests on Linux. Windows coverage comes from GitHub CI. macOS remains unverified. Run `python3 -I -B tests/run_tests.py` from the repository root to check your copy. [CI results at release](https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/runs/43740706277) · [Recent test runs](https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/workflows/tests.yml)
- **AI adherence.** The author ran three rounds of scenarios using fresh instances of the same model (Claude). On all seven new questions in the third round, the control also answered correctly without being given the rules. Results on other models and on real projects remain unverified. The script checks the register against the files it cites. People and the AI apply the rules and record decisions. [Scenarios, methods and results](en/docs/scenario-tests.md)

## Sources and license

The authoritative Chinese text, v1.0, adapts the general provisions of the [Novel Writing Workshop](https://github.com/rumpelpalmour757-lgtm/novel-workshop) constitution NWC-1.7. The [BJM Portable](https://github.com/rumpelpalmour757-lgtm/bjm-portable) workflow has a separately versioned constitution of its own. The English translation has been checked by its translator only. [Source comparison](en/docs/source.md) · [Bilingual glossary](en/glossary.md) · [Changelog](CHANGELOG.md)

The author is Celeste. Claude wrote and tested the v1.0 text, documents and script following the author’s decisions. Copyright (c) 2026 Celeste. [MIT license](LICENSE)
