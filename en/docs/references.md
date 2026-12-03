This is a translation; the Chinese text is authoritative. Chinese original: [references.md](../../docs/references.md).

# References and Industry Context

The AI Collaboration Constitution grew out of real rule conflicts inside the Novel Writing Workshop before being extracted into a general-purpose specification. This page gathers the industry standards, empirical studies, and security baselines verified up to **December 2026**, noting which parts of this constitution they corroborate—and **which problems text-level rules alone cannot solve**.

> Note: None of the external studies or frameworks below tested this repository directly. Their numbers measure their own benchmarks and setups; exact scope and boundaries are noted per entry.

## 1. Instruction Hierarchies and Writing "Why"

| Source | Date & Link | Key Finding | Relation to This Constitution |
| --- | --- | --- | --- |
| **Anthropic, *Claude's New Constitution*** | 2026-01-22 (CC0 1.0), [Announcement](https://www.anthropic.com/news/claudes-new-constitution) · [Overview](https://www.anthropic.com/constitution) | Shifted from 2022/2023 rule checklists to a reasoning-based 4-tier hierarchy: Broadly safe > Broadly ethical > Compliant > Genuinely helpful | Parallels Section 1's choice to attach an explicit reason to every precedence layer and resolution step; Anthropic bakes principles into weights while this constitution works at inference time in plain text |
| **OpenAI, *Model Spec* (Oct 2026 update)** | 2026-10-29, [Live Spec](https://model-spec.openai.com/) · [GitHub](https://github.com/openai/model_spec) | Reorganized around five core values (faithfulness to human intent, harm minimization, honesty and transparency, human agency, care) and Chain of Command (Platform > Developer > User > Tool/External Data), adding explicit rules for memory, context personalization, and human oversight | Mirrors Layers 1–4 and directly motivates v1.1 explicitly placing **AI long-term memory and auto-summaries** under "Materials are not instructions" |
| **OpenAI, *The Instruction Hierarchy*** | 2024-04, [arXiv:2404.13208](https://arxiv.org/abs/2404.13208) | Diagnoses why models treat all context tokens as equal authority and trains privileged hierarchy adherence | Training-time counterpart to this constitution's 7-layer precedence and untrusted-material rule |

## 2. Same-Layer Conflicts and Stale Rules vs. Reality

| Source | Date & Link | Quantitative Finding | Why It Matters Here |
| --- | --- | --- | --- |
| **WhoWins (Laddha, Pradhan, Srivastava)** | 2026-10, [arXiv:2610.33201](https://arxiv.org/abs/2610.33201) | Across 1,080 scenarios, 14 open-weight models (0.6B–122B), and 1,887,356 scored replies: when two conflicting lines sit in one message, the first line wins **72.42%–94.66%** via position bias; across messages, earlier sources retain **22.95%–62.65%**; and **at most 2.92%** of decided replies acknowledge or hedge the conflict | **Directly validates Step 5**: without an explicit stop-and-list rule, models overwhelmingly pick a side silently via position bias |
| **ManyIH-Bench (Zhang et al., JHU-CLSP)** | 2026-04, [arXiv:2604.09443](https://arxiv.org/abs/2604.09443) | Evaluates up to 12 privilege levels across 853 agentic tasks (427 coding + 426 IF, 46 agents); frontier models drop to roughly **~40% accuracy** as hierarchies scale | Shows pure natural-language hierarchies degrade under scale; deterministic checks belong in `conflict_register.py` (hashes, line numbers, expiration dates) and cards must stay concise |
| **Xu & Wu (Stale Instructions Override Code)** | 2026-10-22, [arXiv:2610.30571](https://arxiv.org/abs/2610.30571) | When stale `CLAUDE.md`/`AGENTS.md` files contradicted working code, **90.1%** of unmitigated choices followed the stale file (breaking tests); adding a one-sentence code-precedence rule reversed accuracy to **91.4%** and restored 100% test pass rate | Corroborates **Layer 4 (accepted deliverables and facts) > Layer 5 (project rules)** and **Step 2 (verified facts beat unverified descriptions)** |

## 3. "Quantity Is Not Quality" and Configuration Smells

| Source | Date & Link | Key Finding | Where Applied |
| --- | --- | --- | --- |
| **ETH Zurich (Gloaguen et al.)** | 2026-02-12, [arXiv:2602.11988](https://arxiv.org/abs/2602.11988) | Bloated or auto-generated context files do not meaningfully improve task success while increasing inference costs by **>20%**; minimal human constraints are recommended | Aligns with C11, Section 6.4 ("Quantity is not quality"), and the `<5,000 B` one-page card constraint |
| **Lulla et al.** | 2026-01 (v2 2026-03-30), [arXiv:2601.20404](https://arxiv.org/abs/2601.20404) | Across 10 repos and 124 PRs, concise `AGENTS.md` correlated with **28.64%** lower median runtime and **16.58%** fewer output tokens | Shows focused rules act primarily as guardrails against thrashing |
| **Santos et al. (Configuration Smells)** | 2026-06-14 (v5 2026-07-30), [arXiv:2606.15828](https://arxiv.org/abs/2606.15828) | **91%** of 100 popular OSS repos exhibit smells: *Lint Leakage* (62%), *Context Bloat* (>200 lines), *Skill Leakage*, *Conflicting Instructions*, *Init Fossilization*, *Blind References* | Basis for the rule-hygiene checklist added to Section 6.2 and [When rules conflict](conflict-resolution.md) in v1.1 |

## 4. Limits of Text Rules and System-Level Security

| Source | Date & Link | Key Takeaway | Boundary for Users |
| --- | --- | --- | --- |
| **CaMeL (Debenedetti et al.)** | 2025-03-24 (IEEE SaTML 2026), [arXiv:2503.18813](https://arxiv.org/abs/2503.18813) | Defeats indirect prompt injection by separating control flow from untrusted data flow with capability-based security policies | Underscores why "Materials are not instructions" in prose cannot replace runtime capability isolation for sensitive operations |
| **OWASP Top 10 for Agentic Applications (2026)** | 2026, [OWASP GenAI Security Project](https://genai.owasp.org/) | `ASI01` Agent Goal Hijack, `ASI02` Tool Misuse, `ASI03` Identity & Privilege Abuse, `ASI04` Supply Chain, `ASI05` RCE, `ASI06` **Memory & Context Poisoning**, `ASI07` **Insecure Inter-Agent Communication**, `ASI08` Cascading Failures, `ASI09` Human-Agent Trust Exploitation, `ASI10` Rogue Agents | Motivates v1.1 classifying unaccepted memory (`ASI06`) and subagent handoffs (`ASI07`) as untrusted material/candidates |
| **NIST AI Agent Standards Initiative** | Launched 2026-02-17, [NIST Announcement](https://www.nist.gov/news-events/news/2026/02/announcing-ai-agent-standards-initiative-interoperable-and-secure-innovation) | Calls for verifiable agent identities, least-agency, short-lived revocable tokens, and mandatory human-in-the-loop checkpoints for high-risk actions | Aligns with C01, Section 4's non-delegable ACCEPTANCE, and the paired `bjm-portable` graph runtime's approval tokens |
