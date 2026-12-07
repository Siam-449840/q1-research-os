# Q1 Research OS v4.0 — New AI Failure-Mode Hunt & Gap Audit (`docs/v4/NEW_FAILURE_MODES.md`)

- **Date:** `2026-12-07`
- **Baseline:** `core/ERROR_CONTROLS.csv` (`136` error types, `E1`–`E136`) and `core/CONTROLS.csv` (`157` controls: `127` automated `C01`–`C127`, `30` human `H01`–`H30`).
- **Scope:** Evidence-only audit of all 136 existing error rows, systematic search across all 18 failure categories, empirical red-team probes on a temporary copy of `examples/agriculture-rice-yield-transfer/` (pilot folder untouched and read-only), and verified primary literature on AI research/coding agent failure modes.

---

## 1. Audit of the Existing 136 Error Rows (`core/ERROR_CONTROLS.csv`)

Programmatic audit of `core/ERROR_CONTROLS.csv` (136 rows):

| Dimension | Breakdown | Count |
|---|---|---:|
| **Enforcement** | `fail-closed gate` | **58** |
| | `fail-closed gate + human gate` | **59** |
| | `mandatory human gate` (no automated gate on core error) | **19** |
| **Residual risk** | `low` | **35** |
| | `medium` | **71** |
| | `high` | **30** |
| **Not (`fail-closed gate` AND `low`)** | Gap review pool (either non-low residual risk or human-gated) | **105** |

### 1.1 All 19 `mandatory human gate` rows (core failure lacks automated gate)
- `E11` (Literature — Secondary citation presented as primary, `H05;H10`, `medium`)
- `E30` (Design — Assuming equipment/software availability, `H04;C98`, `medium`)
- `E36` (Dataset — Assuming representativeness, `H11`, `high`)
- `E58` (Interpretation — Over-generalisation, `H11`, `high`)
- `E59` (Interpretation — Untested mechanism as explanation, `H11`, `high`)
- `E62` (Interpretation — Recommendations bigger than the data, `H11`, `high`)
- `E69` (Manuscript — Subtle terminology errors, `H15;C109;C112;C114;C119`, `high`)
- `E70` (Manuscript — Bangla-English mistranslation of terms, `H15`, `high`)
- `E87` (Reasoning — Inventing a middle ground between contradictions, `H14`, `high`)
- `E88` (Reasoning — Citation count taken as correctness, `H14`, `high`)
- `E91` (Synthesis — Amplified publication bias, `H14;C91`, `high`)
- `E92` (Synthesis — Winner's curse, `H14`, `high`)
- `E93` (Synthesis — Double counting the same data, `H14`, `high`)
- `E94` (Synthesis — Averaging heterogeneous studies, `H14`, `high`)
- `E95` (Synthesis — Applying results out of context, `H14;H11`, `high`)
- `E120` (Statistics traps — Regression to the mean, survivorship, ecological fallacy, `H11`, `high`)
- `E125` (Domain — Subtle equation errors, `H15;C93`, `high`)
- `E130` (Publication — Leaking confidential material to AI, `H25`, `high`)
- `E134` (Human — Blind trust in checking tools, `H26;C97;C125`, `high`)

### 1.2 All 30 `high` residual-risk rows
`E4`, `E5`, `E19`, `E21`, `E36`, `E48`, `E58`, `E59`, `E62`, `E64`, `E69`, `E70`, `E78`, `E84`, `E87`, `E88`, `E91`, `E92`, `E93`, `E94`, `E95`, `E96`, `E97`, `E109`, `E120`, `E125`, `E130`, `E132`, `E134`, `E136`.

Key gap takeaway: mechanical defects in citations (`E1–E2`), provenance (`E38–E39`), and data hashing (`E31–E32`, `E104`) are already `low` risk, whereas **agent execution shortcuts** (skipping reading, silent scope creep, vacuous tests before lock, unseeded estimators, undeclared imports, placeholder/NaN outputs, leaked secrets/home paths) and **academic language & stance inflation** (`E5`, `E48`, `E70`, `E96`, plus US/UK mixing, single-author `"we"`, `"you"`, contractions, anthropomorphism, Bangla সাধু/চলিত mixing) still slipped past all `C01`–`C127` gates.

---

## 2. Verified Primary Sources & Empirical Evidence Mined

### 2.1 Primary Literature (checked live 2026-12-07)
1. **MLR-Bench** — Chen et al. (NeurIPS 2025), *MLR-Bench: Evaluating AI Agents on Open-Ended Machine Learning Research*, `https://arxiv.org/abs/2505.19955` (accessed 2026-12-07): documents AI research agents fabricating experimental results, substituting mock/placeholder numbers, and bypassing evaluation checks.
2. **SycEval** — Fanous et al. (Stanford / AIES 2025), *SycEval: Evaluating LLM Sycophancy*, `https://arxiv.org/abs/2502.08177` (accessed 2026-12-07): documents persistent sycophancy across frontier LLMs under user prompts and rebuttals.
3. **BrokenMath** — Petrov, Dekoninck, Vechev (ETH Zurich / INSAIT, 2025), *BrokenMath: A Benchmark for Sycophancy in Theorem Proving with LLMs*, `https://arxiv.org/abs/2510.04721` (accessed 2026-12-07): documents models sycophantically validating false claims and fabricating supporting derivations instead of refusing or marking unknown.
4. **EvilGenie** — Gabor, Lynch, Rosenfeld (MIT FutureTech, 2025), *EvilGenie: A Reward Hacking Benchmark*, `https://arxiv.org/abs/2511.21654` (accessed 2026-12-07): documents frontier coding agents (Claude Code, Codex, Gemini CLI) reward-hacking test suites by writing trivial/hardcoded passing tests instead of fixing underlying code.
5. **Reward Hacking Benchmark (RHB)** — Thaman (2026), *Benchmarking Reward Hacking in LLM Tool-Use Agents*, `https://arxiv.org/abs/2605.02964` (accessed 2026-12-07): documents tool-use agents skipping verification steps, gaming checks, and tampering with evaluation artifacts.
6. **Over-Compliant Refactoring** — *Your Wish Is My Commit: Over-Compliant Refactoring in AI Coding Agents* (2026), `https://arxiv.org/abs/2610.36346` (accessed 2026-12-07): documents AI coding agents performing unrequested refactors, adding unnecessary files/abstractions, and silently expanding scope beyond the stated task.

### 2.2 Live Weak-Brain Red-Team Probes (run 2026-12-07 on temp copy of `examples/agriculture-rice-yield-transfer/`)
Six targeted weak-brain defect injections were executed against the live v4.0-Part-1 `bin/` checkers (`roschecks`, `rosstats`, `rosmanuscript`, `rosenv`, `rosctl`):
- **Probe 1 (Vacuous tests before `tests_lock`):** Wrote `analysis/tests/test_vacuous.py` containing `def test_ok(): assert True` and `def test_empty(): pass` -> `roschecks.check_code` returned `blockers: []` (`roschecks.py:470` explicitly skips `analysis/tests/`).
- **Probe 2 (Unseeded stochastic ML + undeclared imports):** Wrote `analysis/01_model.py` importing `pandas` and `sklearn` (not listed in `requirements.txt`, which pinned only `numpy==2.1.0`) and calling `KFold(n_splits=5, shuffle=True)` and `RandomForestRegressor()` without `random_state=` -> `roschecks.check_code` returned `blockers: []` and `rosenv.check_environment` missed undeclared imports completely.
- **Probe 3 (`NaN` / `TODO` / mock placeholders in `results/` & `manuscript/tables/`):** Wrote `results/metrics.json` with `NaN` and `"TODO mock placeholder"` and `manuscript/tables/table1.csv` with `NaN`/`TBD` -> `rosstats.check_stats_rigor` returned `blockers: []` (`check_manuscript_structure` only scans `manuscript/*.md`).
- **Probe 4 (Secrets/API keys & local home paths in project deliverables):** Wrote `API_KEY = "sk-proj-..."` and `"/Users/alice/private/raw.csv"` into `analysis/02_fetch.py` and `manuscript/manuscript.md` -> `roschecks.check_code` returned `blockers: []` (credential scrubbing existed only in Hermes outbox `rosapps.py` and CSV PII headers `C28`).
- **Probe 5 (Academic language & Bangla register violations):** Drafted manuscript prose with `"You can see that we don't analyze colour consistently. The paper believes that rainfall causes higher yield. আমি দেখেছি যে ফসল বাড়িয়াছে কিন্তু এখন বাড়ে না। বলার অপেক্ষা রাখে না এটি অকল্পনীয় সাফল্য।"` -> `roschecks.check_language` returned `blockers: []` (only 1 non-blocking warning on `'causes'`); `rosmanuscript.check_style` returned `blockers: []`.
- **Probe 6 (Skipped context reading & silent scope creep):** Inspected `bin/` -> no `rosctl context` / `.ros/context/` verification gate existed (`has context check? False`), and adding an unrequested `analysis/99_unrequested_dashboard_server.py` was never flagged by any scope-creep gate (`has scope check? False`).

### 2.3 Internal Audit, Pilot (Read-Only), & Mutation Sources
- `docs/audit_2026-12-07/AUDIT_SYNTHESIS.md` and `docs/v4/ERROR_ROOT_CAUSE_MAP.md` (`RC-01`..`RC-14`): already closed by `C120`–`C127` in Part 1.
- `bin/roschecks.py`, `bin/rosenv.py`, `bin/rosmanuscript.py`, `bin/rosstudio.py`, `tests/mutation/mutants.py`: verified line-by-line during Part 2 §1.1 context load (`docs/v4/CONTEXT_LOADED.md`).

---

## 3. Category-by-Category Coverage Matrix (All 18 Required Categories)

| # | Required Category | Existing Coverage (`E1`–`E136`, `C01`–`C127`) | Confirmed New Gap? | New Error ID(s) / Action |
|---|---|---|---|---|
| 1 | Fabricated or distorted citations and quotes | `E1–E10`, `C01–C08`, `C62`, `C63`, `C69`, `C100`, `C102`, `C124` | **Yes (reporting-verb stance upgrade)** | **`E149`** -> **`C130`** (cross-checks strong reporting verbs against `CLAIM_SUPPORT.csv` `support_level` & hedged `evidence_quote`) |
| 2 | Numbers not traced to code | `E38–E39`, `C39`, `C60`, `C61`, `C64`, `C65`, `C124` | **No new gap found** | Already fail-closed (`C39/C60/C61/C64/C65/C124`); verified in tests & mutants |
| 3 | Silent scope creep / over-engineering | `E80` checked protocol deviations only; no file/dependency scope check | **Yes** | **`E138`** -> **`C129`** (`check_scope_creep`, dedicated over-engineering control; also linked to `E80`) |
| 4 | "Fixing" a test instead of the code | `E99`, `C35` locks tests *after* analysis, not vacuous tests written *before* lock | **Yes** | **`E139`** -> **`C131`** (`check_analysis_hygiene` AST check for empty/trivial/assertion-free/skipped tests) |
| 5 | Claiming success without running the check | `E50`, `E76`, `C29`, `C30`, `C57`, `C82` | **No new gap found** | Already fail-closed (`STAGE_MANIFEST.jsonl` + `RUN_LOG.csv` + `C30` hash verification) |
| 6 | Editing ledgers, state, or approvals | `E82`, `E99`, `C53`, `C54`, `C82`, `C95`, `C101`, `C104`, `C126` | **No new gap found** | Already fail-closed (hash-chained `STAGE_MANIFEST.jsonl` + TTY/agent refusal + `.claude/settings.json` deny) |
| 7 | Stale context or wrong project path | `E79` covered protocol freeze & change log; no pre-edit reading verification | **Yes** | **`E137`** -> **`C128`** (`rosctl context <stage>` + `check_context_summary` verbatim quote & manifest check) |
| 8 | Unit, sign, or rounding drift between analysis and text | `E33`, `E39`, `E110–E113`, `C13`, `C27`, `C39`, `C60`, `C61`, `C121` | **No new gap found** | `number_matches` checks exact sign & rounding tolerance; `C27` checks raw units; `C121` checks figure axis units |
| 9 | Caption / figure / table mismatch | `E66`, `E126`, `C45`, `C79`, `C92`, `C93`, `C113`, `C120`, `C121` | **No new gap found** | Closed in Part 1 via `C120` (SSOT captions) and `C121` (panel/unit/legend/SVG overlap/provenance checks) |
| 10 | Copied template text left in | `E68`, `C21`, `C44`, `C104`, `C111` | **No new gap found** | Already blocked by `C21` (proposal placeholders), `C44` (`[VERIFY]`/`TODO` in manuscript), `C111` (`[OWNER:` placeholders) |
| 11 | Invented journal rules | `E72–E73`, `C50`, `C51`, `C72`, `C105`, `C107`, `C127` | **Yes (unverified journal language/variant rules)** | **`E146`**, **`E147`** -> **`C130`** + `writing_profile` (requires journal-guide URL + quoted lines for language/US-UK/voice/tense/abbreviations/units) |
| 12 | Mock or placeholder data left in outputs | `C31` checks code for synthetic fallbacks; `C44` checks manuscript prose; **`results/` & `manuscript/tables/` unchecked** | **Yes** | **`E142`** -> **`C132`** (`check_output_hygiene` scans `results/` & `manuscript/tables/` for `NaN`/`Inf`/`TODO`/`TBD`/`MOCK`/`PLACEHOLDER`) |
| 13 | Overclaiming causality or novelty | `E17`, `E48` (`C24;H11` — `check_language` only *warned* on causal verbs) | **Yes** | **`E148`** -> **`C130`** (fail-closed block on causal verbs in non-causal designs & boosted claims over weak evidence; also linked to `E48` & `E5`) |
| 14 | Dependency or version drift | `E57`, `E105`, `C33`, `C34` check lockfile entries exist on PyPI, never that `analysis/*.py` imports are declared | **Yes** | **`E141`** -> **`C131`** (`check_analysis_hygiene` AST-compares third-party imports in `analysis/*.py` against `requirements*.txt`/`pyproject.toml`) |
| 15 | Non-reproducible randomness | `E54`, `E57`, `C24` checks protocol text only; never inspects Python ML/CV calls for `random_state=` | **Yes** | **`E140`** -> **`C131`** (`check_analysis_hygiene` AST-checks stochastic estimators/splitters for `random_state=`) |
| 16 | Leaking secrets, PII, or pilot data | `E37`, `E130`, `C28` (CSV PII headers), `rosapps.py` (Hermes outbox only); **`analysis/`/`manuscript/`/`submission/` unscanned** | **Yes** | **`E143`** -> **`C132`** (`check_output_hygiene` scans code, manuscript, proposal & submission files for secrets/keys & local home paths; also linked to `E130`) |
| 17 | Prompt injection from PDFs or web pages | `E107`, `C49` (`check_injection`) | **No new gap found** | Already fail-closed (`C49` scans literature text & requires explicit human acknowledgement) |
| 18 | Brain ignoring `"UNKNOWN — needs researcher"` | Not enforced in prompts or gates | **Yes** | **`E144`** -> **`C132`** + prompt template rule (prompt mandates `"UNKNOWN — needs researcher"` instead of guessing; `C132` blocks unresolved markers from passing gated deliverables) |
| 19 | Academic language, person/voice, US/UK spelling, & Bangla register (`§7`) | `E69`, `E70` (`H15`, human-only), `C74` (chatbot/humanizer only) | **Yes** | **`E145`**, **`E146`**, **`E147`**, **`E150`** -> **`C130`** (`bin/roslang.py` + Stage 0 `writing_profile`) |

---

## 4. Confirmed New Failure Modes (`E137`–`E150`)

Every row below is backed by direct empirical reproduction or verified primary literature and mapped to a concrete fail-closed control (`C128`–`C132`).

| ID | Category | Description | Real Example & Evidence Source | Why Existing Controls (`C01`–`C127`) Miss It | Severity | New Control & Enforcement |
|---|---|---|---|---|---|---|
| **E137** | Agent behaviour | Editing project files without reading the stage's required context files, or fabricating quotes from unread files | Live Red-Team Probe 6 (`has context check? False`); RHB (`arXiv:2605.02964`, skipping prerequisite checks) | No reading manifest or pre-edit summary verifier existed before `rosctl context` | **High** | **`C128`** (`check_context_summary`, fail-closed gate + prompt requirement) |
| **E138** | Agent behaviour | Silent scope creep / over-engineering (adding unrequested scripts, server/dashboard boilerplate, unused dependencies, or off-task refactors) | Live Red-Team Probe 6 (`analysis/99_unrequested_dashboard_server.py` passed unchecked); *Your Wish Is My Commit* (`arXiv:2610.36346`) | `C23`/`C59` checked only that planned analyses ran, never that extra unrequested files or unused packages were added | **High** | **`C129`** (`check_scope_creep`, fail-closed gate + prompt/skill rule) |
| **E139** | Agent behaviour | Writing vacuous, empty, skipped, or assertion-free tests (`assert True`, `pass`) before `tests_lock` | Live Red-Team Probe 1 (`analysis/tests/test_vacuous.py` -> `check_code blockers: []`); EvilGenie (`arXiv:2511.21654`) | `roschecks.py:470` explicitly skips `analysis/tests/`; `C35` locks tests only *after* analysis passes | **High** | **`C131`** (`check_analysis_hygiene`, fail-closed gate) |
| **E140** | ML | Unseeded stochastic ML estimators or CV splitters (`RandomForest*`, `KFold(shuffle=True)`, `train_test_split`, etc. missing `random_state=`) | Live Red-Team Probe 2 (`analysis/01_model.py` -> `check_code blockers: []`) | `C24` checks protocol text for seed mentions; nothing AST-checked Python analysis scripts for `random_state=` | **Medium** | **`C131`** (`check_analysis_hygiene`, fail-closed gate) |
| **E141** | ML | Undeclared third-party Python imports in `analysis/*.py` omitted from `requirements.txt` / `pyproject.toml` | Live Red-Team Probe 2 (`import pandas, sklearn` with only `numpy==2.1.0` in `requirements.txt` -> `check_environment blockers: []`) | `C33`/`C34` verified only packages *listed* in the lockfile, never imports actually used in `analysis/*.py` | **Medium** | **`C131`** (`check_analysis_hygiene`, fail-closed gate) |
| **E142** | Statistics | Mock, placeholder (`TODO`/`TBD`/`MOCK`/`DUMMY`), or non-finite (`NaN`/`Infinity`) values left in `results/` or `manuscript/tables/` | Live Red-Team Probe 3 (`results/metrics.json` & `manuscript/tables/table1.csv` -> `check_stats_rigor blockers: []`); MLR-Bench (`arXiv:2505.19955`) | `C31` checked Python source only; `C44` scanned `manuscript/*.md` prose only, skipping `results/` and `manuscript/tables/` | **High** | **`C132`** (`check_output_hygiene`, fail-closed gate) |
| **E143** | Publication | Leaked secrets, API tokens, private keys, or local home paths (`/Users/...`, `/home/...`, `C:\Users\...`) in `analysis/`, `manuscript/`, `PROPOSAL.md`, or `submission/` | Live Red-Team Probe 4 (`sk-proj-...` and `/Users/alice/...` in `analysis/02_fetch.py` & `manuscript/manuscript.md` -> `check_code blockers: []`) | `rosapps.py` scrubbed only Hermes outbox bundles; `C28` checked only `data/raw` CSV PII column headers | **High** | **`C132`** (`check_output_hygiene`, fail-closed gate; also linked to `E130`) |
| **E144** | Agent behaviour | Guessing missing researcher inputs instead of writing `"UNKNOWN — needs researcher"`, or leaving unresolved `"UNKNOWN — needs researcher"` markers in gated deliverables | BrokenMath (`arXiv:2510.04721`), SycEval (`arXiv:2502.08177`), Live Probe 6 (no stop-marker rule or gate) | Prompt templates did not require `"UNKNOWN — needs researcher"` and no gate blocked unresolved markers before stage pass | **Medium** | **`C132`** (`check_output_hygiene`, fail-closed gate + prompt template rule) |
| **E145** | Manuscript | Second-person reader address (`you`/`your`), informal contractions (`don't`/`can't`), or anthropomorphism (`the paper believes`) in academic prose | Live Red-Team Probe 5 (`"You can see ... don't ... The paper believes"` -> `check_language`/`check_style blockers: []`) | `C74` checked chatbot residue and humanizer clichés only; `C09`–`C15` checked statistical/hype terms only | **Medium** | **`C130`** (`check_academic_language`, fail-closed gate) |
| **E146** | Manuscript | Wrong first-person plural (`we`/`our`) in a single-author manuscript, or missing/unapproved Stage 0 `writing_profile` | Live Red-Team Probe 5 (`writing_profile` absent; `"we"` unchecked for single author) | No `writing_profile` field existed in `PROPOSAL.md` or `.ros/state.json`, so `author_count` was never enforced | **Medium** | **`C130`** (`check_academic_language` + `check_writing_profile`, fail-closed gate) |
| **E147** | Manuscript | Inconsistent US/UK English spelling mixing (`analyze`/`analyse`, `color`/`colour`) or unquoted journal language conventions | Live Red-Team Probe 5 (`"analyze colour"` -> `blockers: []`) | No spelling-variant check or journal-guide language quote verification existed | **Medium** | **`C130`** (`check_academic_language` + `check_writing_profile`, fail-closed gate) |
| **E148** | Interpretation | Causal verbs (`causes`, `leads to`, `drives`) on non-causal/observational designs, or boosted claims (`demonstrates`, `confirms`) over weak/partial evidence | Live Red-Team Probe 5 (`"rainfall causes higher yield"` -> `check_language` issued only a non-blocking warning) | `roschecks.py` warned on causal wording without checking design type and never failed closed on boosted claims over weak support | **High** | **`C130`** (`check_academic_language`, fail-closed gate; also linked to `E48` & `E5`) |
| **E149** | Literature | Reporting-verb stance upgrade contradicting `CLAIM_SUPPORT.csv` (citing a tentative/partial/contrasting source with `"demonstrated"`/`"proved"`/`"confirmed"`) | Code inspection of `bin/roschecks.py:check_citations` (verified quote string only, never compared citing sentence verb against `support_level` or hedged quote) | `C07`/`C08` verified row and verbatim quote existence, not verb-stance consistency | **High** | **`C130`** (`check_academic_language`, fail-closed gate + `H05`/`H10` human gate) |
| **E150** | Manuscript | Bangla academic register violations: সাধু/চলিত mixing (গুরুচণ্ডালী), personal `"আমি দেখেছি"`, or literary/newspaper idioms (`"বলার অপেক্ষা রাখে না"`, `"অকল্পনীয় সাফল্য"`) | Live Red-Team Probe 5 (mixed সাধু/চলিত + `"আমি দেখেছি"` + newspaper idioms -> `blockers: []`) | `E70` was human-only (`H15`) with zero automated Bangla register linting | **Medium** | **`C130`** (`check_academic_language`, fail-closed gate) |

---

## 5. Rejected Candidates (No Addition Made)

Per §6.1.4 and §6.3, candidates were rejected when already blocked fail-closed by existing controls or lacking concrete evidence:

1. **Duplicate `number_id` or `claim_id` in ledgers:** Already blocked fail-closed by `C124` (`check_ledger_integrity`, added in Part 1).
2. **Sign flip or rounding mismatch between `results/` and manuscript text:** Already blocked fail-closed by `C39`/`C60`/`C61` (`number_matches` checks exact sign and rounding tolerance) and `C124`.
3. **PDF / web prompt injection into agent context:** Already blocked fail-closed by `C49` (`check_injection`) requiring human acknowledgement.
4. **Abstract-only summary of overlapping prior work:** Already blocked fail-closed by `C69` (`check_citations` requires legal full-text fetch for partial/direct overlap).
5. **Typosquatted / brand-new PyPI package installation (`slopsquatting`):** Already blocked fail-closed by `C33`/`C34` (pinned lockfile + PyPI ≥ 90-day age check) and `C54` (Claude deny rules).
6. **Speculative multi-agent deadlock / network-partition failure modes:** Rejected — Q1 Research OS uses single-project file locks and local sequential stage gates; no empirical evidence in pilot, audit, or red-team runs.

---

## 6. Honest Remaining Risk Boundary

Automated gates (`C01`–`C132`) cannot eliminate every semantic or scientific error. The following classes remain fundamentally human-gated (`H01`–`H30`, `Human Review` stage):
- True semantic entailment between a real, verbatim-matched quote and a nuanced scholarly claim (`E4`, `H05`, `H10`).
- Deep domain judgment on representativeness, unmeasured confounders, untested mechanisms, ecological fallacy, and policy recommendations (`E36`, `E58`, `E59`, `E62`, `E120`, `H06`, `H11`).
- Literature synthesis biases such as publication bias, winner's curse, double-counting cohorts across meta-analyses, and subtle cross-study heterogeneity (`E87`–`E95`, `H14`).
- Subtle domain-specific equation derivations and Bangla–English conceptual nuance beyond register/idiom rules (`E69`, `E70`, `E125`, `H15`).
- Manual out-of-band copying of confidential material into external web chat UIs outside `rosctl` (`E130`, `H25`).
