<p align="center">
  <img src="docs/images/logo.svg" alt="" width="76" height="76">
</p>

<h1 align="center">AI Collaboration Constitution</h1>

<p align="center">
  <b>What comes first, what must be reported truthfully, and how rule conflicts are decided.</b>
</p>

<p align="center">
  <sub>This is a translation; the Chinese text is authoritative. Chinese original: <a href="README.md">README.md</a>.</sub>
</p>

<p align="center">
  <a href="#what-it-is"><b>What it is</b></a>
  &nbsp;·&nbsp;
  <a href="#a-worked-example"><b>Worked example</b></a>
  &nbsp;·&nbsp;
  <a href="en/docs/usage.md"><b>Usage guide</b></a>
  &nbsp;·&nbsp;
  <a href="#three-ways-to-use-it"><b>Three ways to use it</b></a>
  &nbsp;·&nbsp;
  <a href="#how-far-it-has-been-verified"><b>Verification</b></a>
  &nbsp;·&nbsp;
  <a href="en/CONSTITUTION.md"><b>Constitution</b></a>
  &nbsp;·&nbsp;
  <a href="README.md"><b>中文</b></a>
</p>

<p align="center">
  <a href="https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/stargazers"><img alt="Stars" src="https://img.shields.io/github/stars/rumpelpalmour757-lgtm/rule-conflict-constitution?style=flat-square&color=634E9F&logo=github&logoColor=white&label=Stars"></a>
  <a href="CHANGELOG.md"><img alt="Version v1.0" src="https://img.shields.io/badge/Version-v1.0-1F2A44?style=flat-square"></a>
  <a href="en/CONSTITUTION.md#2-twelve-principles"><img alt="12 principles" src="https://img.shields.io/badge/Principles-12-1F2A44?style=flat-square"></a>
  <a href="#how-far-it-has-been-verified"><img alt="102 tests" src="https://img.shields.io/badge/Tests-102-1F2A44?style=flat-square"></a>
  <a href="en/CARD.md"><img alt="Card under 5,000 bytes" src="https://img.shields.io/badge/Card-under%205%2C000%20bytes-1F2A44?style=flat-square"></a>
  <a href="LICENSE"><img alt="License MIT" src="https://img.shields.io/badge/License-MIT-1F2A44?style=flat-square"></a>
  <a href="https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/workflows/tests.yml"><img alt="Status of the test workflow on GitHub" src="https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/workflows/tests.yml/badge.svg"></a>
</p>

<p align="center">
  <a href="https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/releases/download/v1.0/rule-conflict-constitution-v1.0.zip"><img alt="Download the release (v1.0)" src="https://img.shields.io/badge/Download%20the%20release-634E9F?style=for-the-badge"></a>
  <a href="en/CARD.md"><img alt="Copy the one-page card" src="https://img.shields.io/badge/Copy%20the%20card-1F2A44?style=for-the-badge"></a>
</p>

![The order of precedence and the five resolution steps of the AI Collaboration Constitution: on the left, seven layers, higher binds lower; on the right, when rules in the same layer conflict, tell musts from recommendations first, a recommendation yields to a must, only two musts go through the five steps, the AI may decide by steps 1 to 4, and if those do not decide it, step 5: apply neither rule; step 5 is the principal's alone](docs/images/cover-en.svg)

## What it is

The constitution is for people and teams who hand work to AI. It defines seven layers of precedence, sets out how to resolve conflicting requirements within a layer, and explains how to report checks, reviews and acceptance separately.

## Three ways to use it

1. **In a chat.** Paste the [one-page card](en/CARD.md) into the project instructions or first message. Say who has the final say, which rules and versions apply, and which deliverables that person has already accepted. The card is under 5,000 bytes.
2. **With several project guidelines.** Paste the card and supply the [full constitution](en/CONSTITUTION.md), the [conflict resolution guide](en/docs/conflict-resolution.md) and the project guidelines. To keep a record of decisions, copy the [register template](templates/conflict-register.json). The [usage guide](en/docs/usage.md) covers delegation and file layout.
3. **To check a register.** Run the following command from the repository root with Python 3.9 or later. The script uses only the standard library. Before running it on a register from someone else, check which file paths it names, as the script will read them.

```sh
python3 -I -B scripts/conflict_register.py check examples/help-center/conflict-register.json --texts-root examples/help-center
```

## A worked example

A help center’s writing guide requires the informal Chinese “你” in refund articles. Its customer support guide requires the formal “您” in the same articles. Both rules are mandatory, equally specific and dated the same day. The first four steps yield no decision, so the AI presents both passages and their locations to the person in charge and leaves accepted articles as they stand. See entry HC-01 in the [help center example](en/examples/README.md). The [full example and command output](examples/README.md) are in Chinese, as are the register template and the script’s help and error messages.

[Examples for each step](en/docs/conflict-resolution.md) · [Checking script](scripts/conflict_register.py)

## How far it has been verified

- **Register checker.** The v1.0 suite passed 102 tests on Linux. Windows coverage comes from GitHub CI. macOS remains unverified. Run `python3 -I -B tests/run_tests.py` from the repository root to check your copy. [CI results at release](https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/runs/43740706277) · [Recent test runs](https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/workflows/tests.yml)
- **AI adherence.** The author ran three rounds of scenarios using fresh instances of the same model (Claude). On all seven new questions in the third round, the control also answered correctly without being given the rules. Results on other models and on real projects remain unverified. The script checks the register against the files it cites. People and the AI apply the rules and record decisions. [Scenarios, methods and results](en/docs/scenario-tests.md)

## Sources and license

The authoritative Chinese text, v1.0, adapts the general provisions of the [Novel Writing Workshop](https://github.com/rumpelpalmour757-lgtm/novel-workshop) constitution NWC-1.7. The [BJM Portable](https://github.com/rumpelpalmour757-lgtm/bjm-portable) workflow has a separately versioned constitution of its own. The English translation has been checked by its translator only. [Source comparison](en/docs/source.md) · [Bilingual glossary](en/glossary.md) · [Changelog](CHANGELOG.md)

The author is Celeste. Claude wrote and tested the v1.0 text, documents and script following the author’s decisions. Copyright (c) 2026 Celeste. [MIT license](LICENSE)
