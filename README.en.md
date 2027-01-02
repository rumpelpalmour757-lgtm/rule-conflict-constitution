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
  <a href="#interactive-showcase"><b>Showcase</b></a>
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
  <a href="CHANGELOG.md"><img alt="Version v1.3.1" src="docs/images/home/badge-version-en.svg" width="114" height="26"></a>
  <a href="en/CONSTITUTION.md#2-twelve-principles"><img alt="12 principles" src="docs/images/home/badge-principles-en.svg" width="108" height="26"></a>
  <a href="#how-far-it-has-been-verified"><img alt="205 tests" src="docs/images/home/badge-tests-en.svg" width="88" height="26"></a>
  <a href="en/CARD.md"><img alt="Card under 5,000 bytes" src="docs/images/home/badge-card-en.svg" width="114" height="26"></a>
  <a href="LICENSE"><img alt="License MIT" src="docs/images/home/badge-license-en.svg" width="102" height="26"></a>
  <a href="https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/workflows/tests.yml"><img alt="Status of the test workflow on GitHub" src="https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/workflows/tests.yml/badge.svg"></a>
</p>

<p align="center">
  <a href="https://rumpelpalmour757-lgtm.github.io/rule-conflict-constitution/?lang=en"><img alt="Open interactive showcase (GitHub Pages)" src="docs/images/home/cta-showcase-en.svg" width="210" height="38"></a>
  <a href="https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/releases"><img alt="Go to GitHub Releases" src="docs/images/home/cta-download-en.svg" width="150" height="38"></a>
  <a href="en/CARD.md"><img alt="Copy the one-page card" src="docs/images/home/cta-card-en.svg" width="157" height="38"></a>
</p>

![The order of precedence and the five resolution steps of the AI Collaboration Constitution: on the left, seven layers, higher binds lower; on the right, when rules in the same layer conflict, tell musts from recommendations first, a recommendation yields to a must, only two musts go through the five steps, the AI may decide by steps 1 to 4, and if those do not decide it, step 5: apply neither rule; step 5 is the principal's alone](docs/images/cover-en.svg)

## What it is

The constitution is for people and teams who hand work to AI. It defines seven layers of precedence, sets out how to resolve conflicting requirements within a layer, and explains how to report checks, reviews and acceptance separately.

## Interactive showcase

No local setup required: open the [bilingual interactive showcase (GitHub Pages)](https://rumpelpalmour757-lgtm.github.io/rule-conflict-constitution/?lang=en), or double-click [docs/index.html](docs/index.html) offline after downloading the release (zero external dependencies, instant Chinese/English switch, light and dark themes):

- **7 precedence layers**: inspect binding hierarchy and the hard boundaries that source material is not an instruction and unverified work must be reported honestly.
- **5-step conflict simulator & HC-01–HC-06 example cases**: test `must` vs `should` rules through steps 1–5 and browse every entry of the made-up help-center register.
- **One-page card preview & copy**: read and copy `en/CARD.md` or `CARD.md` verbatim with a live UTF-8 byte counter.

## Three ways to use it

1. **In a chat.** Paste the [one-page card](en/CARD.md) into the project instructions; if there are none, paste it into the first message, and again after the conversation is compacted. Say who has the final say, which rules and versions apply, and which deliverables that person has already accepted. The card is under 5,000 bytes.
2. **With several project guidelines.** Paste the card and supply the [full constitution](en/CONSTITUTION.md), the [conflict resolution guide](en/docs/conflict-resolution.md) and the project guidelines. To keep a record of decisions, copy the [register template](templates/conflict-register.json). The [usage guide](en/docs/usage.md) covers delegation and file layout.
3. **To check a register.** Run the following command from the repository root with Python 3.9 or later. The script uses only the standard library. Before running it on a register from someone else, check which file paths it names, as the script will read them.

```sh
python3 -I -B scripts/conflict_register.py check examples/help-center/conflict-register.json --texts-root examples/help-center
```

## A worked example

A help center’s writing guide requires the informal Chinese “你” in refund articles. Its customer support guide requires the formal “您” in the same articles. Both rules are mandatory, equally specific and dated the same day. The first four steps yield no decision, so the AI presents both passages and their locations to the person in charge and leaves accepted articles as they stand. See entry HC-01 in the [help center example](en/examples/README.md). The [full example and command output](examples/README.md) are in Chinese, as are the register template and the script’s help and error messages.

[Examples for each step](en/docs/conflict-resolution.md) · [Checking script](scripts/conflict_register.py)

## How far it has been verified

- **Register checker.** v1.3.1 has 205 tests; on 2027-01-02 they were run on Linux with Python 3.9, 3.11, 3.12 and 3.13, and all passed. GitHub CI runs three jobs on pushes and pull requests (Python 3.9 on Ubuntu 24.04, Python 3.13 on Ubuntu-latest, Python 3.13 on Windows-latest); the CI results for this version are not stated here in advance, see "Recent test runs". On the commit released as v1.1, all three CI jobs passed (111 tests at the time; the Windows job skipped 1). v1.1 also said the suite passed "on local Windows 11, Python 3.12.10"; the repository holds no record of that run and it has not been re-verified. macOS remains unverified. Run `python3 -I -B tests/run_tests.py` from the repository root to check your copy. [v1.1 CI results](https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/runs/47090962655) · [Recent test runs](https://github.com/rumpelpalmour757-lgtm/rule-conflict-constitution/actions/workflows/tests.yml)
- **AI adherence.** In v1.0, fresh instances of the same model (Claude) ran three rounds of scenarios (with all 7 third-round questions also answered correctly without rules); the 6 Round 4 candidate questions written for v1.1 (position bias, stale rules, memory poisoning, subagent sign-off, etc.) have only been written and have never been run. Results on other models and on real projects remain unverified. The script checks the register against the files it cites. People and the AI apply the rules and record decisions. [Scenarios, methods and results](en/docs/scenario-tests.md) · [2026 References & context](en/docs/references.md)

## Sources and license

The authoritative Chinese text, v1.3.1, adapts the general provisions of the [Novel Writing Workshop](https://github.com/rumpelpalmour757-lgtm/novel-workshop) ([showcase](https://rumpelpalmour757-lgtm.github.io/novel-workshop/)) constitution NWC-1.7. The [BJM Portable](https://github.com/rumpelpalmour757-lgtm/bjm-portable) ([showcase](https://rumpelpalmour757-lgtm.github.io/bjm-portable/)) workflow has a separately versioned constitution of its own (`BJM-AIC-1.3`). The same suite also includes [Cross-Platform Privacy Environment Kit](https://github.com/rumpelpalmour757-lgtm/cross-platform-privacy-environment-kit) ([showcase](https://rumpelpalmour757-lgtm.github.io/cross-platform-privacy-environment-kit/)). The English translation has been checked by its translator only. [Source comparison](en/docs/source.md) · [References & context](en/docs/references.md) · [Bilingual glossary](en/glossary.md) · [Changelog](CHANGELOG.md)

The author is Celeste. Claude wrote and tested the v1.0 text, documents and script following the author’s decisions. v1.1 revised and extended v1.0; the repository holds no record of whether the author confirmed the v1.1 content item by item. v1.1.1 corrects several statements and behaviours of v1.1; the direction of the corrections was agreed by the author, the changes were written and tested by AI, and they have not been reviewed by an independent third party. v1.1.2 changes the checking script, its tests and the documentation, not the text of the constitution; the changes were written and tested by AI and have not been reviewed by an independent third party. v1.2 adds one provision and corrects one sentence of the text in light of 2026 research; the changes were written and tested by AI and have not been reviewed by an independent third party. v1.3 adds three passages to the text after comparing it with version 2 of Claude's constitution; the changes were written and tested by AI and have not been reviewed by an independent third party. v1.3.1 changes the checking script, its tests and the documentation, not the text of the constitution; the changes were written and tested by AI and have not been reviewed by an independent third party. Copyright (c) 2026 Celeste. [MIT license](LICENSE)
