# Q1 Research OS v4.0 "Ultra" — Evidence & Primary-Source Index (`docs/v4/EVIDENCE.md`)

- **Date:** `2026-12-07`
- **Branch:** `feat/v4-ultra` (branched from `aa5101c`; `main` untouched at `b2e6146`)
- **Rule:** Every claim, gate rule, failure-mode addition, prompt contract, template standard, and verification figure in v4.0 traces directly to a commit SHA, `file:line`, executed command output, or primary publisher/research source with URL/DOI and access date.

---

## 1. Commit Ledger (`main` `b2e6146` -> `feat/v4-ultra`)

| Commit SHA | Phase | Summary |
|---|---|---|
| `3be5c28` | Phase A (prior audit) | Harden gates, security, studio, domain packs, and docs parity |
| `f5812d9` | Phase A (prior audit) | Close all 31 findings from independent adversarial code review |
| `aa5101c` | Phase A (prior audit) | Add 9 comprehensive Bangla audit and validation reports (`docs/audit_2026-12-07/`) |
| `5af1754` | Part 1 — Phase B | Error root-cause map (`docs/v4/ERROR_ROOT_CAUSE_MAP.md`) + fail-closed gates `C120–C124` (`bin/rosv4.py`, `rosctl sync-captions`) |
| `41b78a3` | Part 1 — Phase C | Always-on local Hermes learning agent (`bin/roshermes.py`, `C125`, `docs/v4/HERMES_LEARNING.md`, Studio brain prompt injection) |
| `6982857` | Part 1 — Phase D | Stage `human_review` (position 10 of 13), `C126`, `H30`, `VERSION = "4.0.0"`, `STATE_VERSION = 3`, `rosctl migrate`, `docs/v4/HUMAN_REVIEW_STAGE.md` |
| `5460d99` | Part 1 — Phase E | LaTeX-first submission (`bin/roslatex.py`, `C127`), official templates (`TEMPLATE_SOURCE.csv`), Aries EM 2025 checks, DOCX polish, flat pack, `docs/v4/SUBMISSION_LATEX.md` |
| `35be72a` | Part 1 — Phase F | Honest & safe AI declaration hardening (`C43`, `C117`), false-denial guard, verifiable `https://` `ai_policy_url` |
| `1efd030` | Part 1 — Phase G | Studio / Hermes / Maintainer UX & accessibility upgrades (`docs/v4/UX_AUDIT.md`), real loopback HTTP tests (`tests/test_v4_apps_http.py`), Playwright E2E spec |
| `a9b15f7` | Part 1 — Phase H | Weak-brain red-team suite (`tests/test_v4_redteam.py`), 6 new mutation phases (+50 mutants), `TIMEOUT` = failure, hardened CI/release workflows |
| `6752385` | Part 1 — Phase H | Close 6 surviving mutants across `desktop`, `v4_gates`, and `v1.0_v1.4` |
| `55aff6d` | Part 1 Review R1 | Remediate all 20 CRITICAL/HIGH/MEDIUM findings from independent `scholar-code-reviewer` |
| `6855832` | Part 1 Review R2 | Close all remaining follow-up findings & 2 regressions (independent reviewer verdict: **APPROVE**, 0 CRITICAL / 0 HIGH) |
| `e13da02` | Part 1 Mutation | Guard `threading.Event.wait` in `tests/test_desktop.py` so `desktop M3` kills immediately (527/527 KILLED) |
| `9c9bcb7` | Part 1 Docs | Add Part 1 validation report, primary-source evidence index, and scrub local workspace path |
| `8f8a5ab` | Part 2 — §1.1 | Record mandatory full repository context load in `docs/v4/CONTEXT_LOADED.md` |
| `a849556` | Part 2 — §6.1 | Evidence-backed failure-mode hunt & 136-row gap audit (`docs/v4/NEW_FAILURE_MODES.md`) |
| `99272b5` | Part 2 — §1.2, §6.2 | Read-before-work context gate `C128` (`bin/roscontext.py`), scope-creep gate `C129` & analysis/output hygiene gates `C131`–`C132` (`bin/rosscope.py`) |
| `dcdd169` | Part 2 — §7, §6.3 | Stage 0 `writing_profile`, EN/BN academic language lint `C130` (`bin/roslang.py`), expand matrix to `150` errors / `162` controls, regenerate `docs/ERROR_CONTROL_MATRIX.md` |
| `0f74353` | Part 2 — §2 | Upgrade all 6 `skills/*/SKILL.md` + 13 stage playbooks for weak models, sync `.claude`/`.agents`/`.agent`, add `tests/test_skills.py` |
| `6d09736` | Part 2 — §3 | Versioned hallucination-resistant prompt templates (`core/prompts/*.md` v4.0.0, `bin/rosprompts.py`), `tests/test_v4_prompts.py`, and `docs/v4/PROMPT_EVAL.md` |
| `30f3335` | Part 2 — §4, §8 | Accurate test-checked `README.md` (`TestReadmeCounts`), synced `docs/GUIDE_BN.md` & `docs/WORKFLOW.md`, Studio UI fixes, `packaging/build.py:verify_bundle_parity`, 4-brain parity (`tests/test_v4_brains.py`), and Part 2 mutation phases (`v4_context_scope`, `v4_language`) |
| `a0ac386` | Part 2 — §3 fix | Align prompt rule casing with `tests/test_studio.py` assertions |
| `2c774ff` | Part 2 — Mutation | Tighten `C131`/`C132` and prompt-header assertions so all 25 Part 2 mutants kill cleanly |
| `273ce5f` | Part 2 Review R1 | Remediate all 15 Part 2 `scholar-code-reviewer` findings (2 CRITICAL, 6 HIGH, 5 MEDIUM, 2 LOW) |
| `7657c03` | Part 2 Review R2 | Resolve symlinked literature paths in `bin/roscontext.py`, guard allowlist list types in `bin/rosscope.py`, kill `p8` M4 (`scholar-code-reviewer`: **APPROVE**) |
| `68b6f92` | Part 2 Mutation | Assert `rosctl next` in `resume_prompt` (`tests/test_v32_manuscript.py:193`) to kill `v3.2` M18 (`552/552 KILLED`) |
| `81e357c` | Part 2 Docs | Update `VALIDATION_REPORT.md` and `EVIDENCE.md` with Part 2 verified metrics |
| `11fd863` | Multi-OS CI Fix | Enforce POSIX `.as_posix()` across `bin/`, Windows 8.3 `cmd_retain_run` fix, UTF-8 I/O across `bin/`/`packaging/`/`tests/`, Python 3.9 stdlib fallback, and headless Linux/Windows test parity |
| `020766a` | Multi-OS Review | Scan `lib-dynload`/`DLLs` in Python 3.9 `_stdlib_names()`, isolate `pdf_to_text` temp dir (`TemporaryDirectory`), reject Windows drive-relative figure paths (`scholar-code-reviewer`: **APPROVE**) |
| `5975cc0` | Python 3.9 Live Fix | Exempt OS-generated `FINAL_REPORT.md`/`RENDER_REPORT.md` from `LOCAL_HOME_PATH` & echoed `UNKNOWN` deadlock in `C132`, guard Python 3.9 `HTTPError(fp=None).close()` (`545/545` PASS on Python 3.9 & 3.14; `scholar-code-reviewer`: **APPROVE**) |

---

## 2. Implementation Traceability Map (Part 1 + Part 2)

| Control / Feature | Primary Code (`file:line` / symbol) | Tests | Documentation |
|---|---|---|---|
| **C120** Caption SSOT & standalone completeness | `bin/rosv4.py` (`sync_captions`, `check_captions`), `bin/rosctl.py` (`cmd_sync_captions`), `templates/project/ledgers/FIGURE_MANIFEST.csv` | `tests/test_v4_gates.py`, `tests/test_v4_redteam.py` | `docs/v4/ERROR_ROOT_CAUSE_MAP.md`, `core/CONTROLS.csv` |
| **C121** Figure–text & SVG layout consistency | `bin/rosv4.py` (`_svg_text_overlaps`, `check_figure_consistency`) | `tests/test_v4_gates.py`, `tests/test_v4_redteam.py` | `docs/v4/ERROR_ROOT_CAUSE_MAP.md`, `core/CONTROLS.csv` |
| **C122** Advanced statistics rigor | `bin/rosv4.py` (`check_stats_rigor`), `bin/rosstages.py` | `tests/test_v4_gates.py`, `tests/test_v4_redteam.py` | `docs/v4/ERROR_ROOT_CAUSE_MAP.md`, `core/CONTROLS.csv` |
| **C123** Data-cleaning truth & dict-collision guard | `bin/rosv4.py` (`check_cleaning_truth`), `bin/rosstages.py` | `tests/test_v4_gates.py`, `tests/test_v4_redteam.py` | `docs/v4/ERROR_ROOT_CAUSE_MAP.md`, `core/CONTROLS.csv` |
| **C124** Ledger integrity & reference completeness | `bin/rosv4.py` (`check_ledger_integrity`, `check_reference_completeness`) | `tests/test_v4_gates.py`, `tests/test_v4_redteam.py` | `docs/v4/ERROR_ROOT_CAUSE_MAP.md`, `core/CONTROLS.csv` |
| **C125** Hermes always-on local learning & pin verification | `bin/roshermes.py`, `bin/rosstudio.py` | `tests/test_v4_hermes_learning.py`, `tests/test_v4_redteam.py`, `tests/test_v4_apps_http.py` | `docs/v4/HERMES_LEARNING.md`, `core/CONTROLS.csv` |
| **C126 / H30** Stage `human_review`, lock, freeze & migration | `bin/roshuman.py`, `bin/rosctl.py` (`cmd_human_review`, `cmd_migrate`), `core/STAGES.csv`, `skills/q1-pipeline/stages/10_human_review.md` | `tests/test_v4_human_review.py`, `tests/test_workflow.py`, `tests/test_e2e.py`, `tests/test_acceptance.py` | `docs/v4/HUMAN_REVIEW_STAGE.md`, `docs/WORKFLOW.md`, `docs/GUIDE_BN.md` |
| **C127** LaTeX-first submission, official templates, EM 2025 & DOCX polish | `bin/roslatex.py`, `bin/rosctl.py` (`cmd_template`, `cmd_export_latex`, `cmd_build_pack`) | `tests/test_v4_latex.py`, `tests/test_v4_redteam.py` | `docs/v4/SUBMISSION_LATEX.md`, `core/CONTROLS.csv` |
| **C128** Read-before-work context manifest & verbatim quote gate | `bin/roscontext.py` (`build_reading_manifest`, `write_manifest`, `save_summary`, `check_context_summary`), `bin/rosctl.py` (`cmd_context`), `bin/rosstudio.py` | `tests/test_v4_context_scope.py`, `tests/test_v4_brains.py` | `docs/v4/CONTEXT_LOADED.md`, `docs/v4/NEW_FAILURE_MODES.md`, `core/CONTROLS.csv` |
| **C129** Scope-creep & over-engineering gate | `bin/rosscope.py` (`check_scope_creep`, `_load_allowlist`) | `tests/test_v4_context_scope.py` | `docs/v4/NEW_FAILURE_MODES.md`, `core/CONTROLS.csv` |
| **C130** Stage 0 `writing_profile` & EN/BN academic language lint | `bin/roslang.py` (`parse_writing_profile`, `check_writing_profile`, `check_academic_language`), `bin/rosctl.py` (`cmd_writing_profile`) | `tests/test_v4_language.py`, `tests/test_proposal_v2.py` | `docs/v4/NEW_FAILURE_MODES.md`, `README.md`, `core/CONTROLS.csv` |
| **C131** Analysis hygiene (vacuous tests, unseeded ML, undeclared imports) | `bin/rosscope.py` (`check_analysis_hygiene`) | `tests/test_v4_context_scope.py` | `docs/v4/NEW_FAILURE_MODES.md`, `core/CONTROLS.csv` |
| **C132** Output hygiene (`NaN`/mock outputs, leaked secrets/paths, unresolved `UNKNOWN`) | `bin/rosscope.py` (`check_output_hygiene`) | `tests/test_v4_context_scope.py` | `docs/v4/NEW_FAILURE_MODES.md`, `core/CONTROLS.csv` |
| **Weak-Model Skills & 3-Dir Sync** | `skills/*/SKILL.md` (6), `skills/q1-pipeline/stages/*.md` (13), `.claude/skills`, `.agents/skills`, `.agent/skills` | `tests/test_skills.py`, `tests/test_v4_brains.py` | `README.md`, `docs/WORKFLOW.md` |
| **Versioned Brain Prompts** | `core/prompts/{stage_task,resume_checkpoint,human_review_suggest,review_panel}.md`, `bin/rosprompts.py` | `tests/test_v4_prompts.py`, `tests/test_v32_manuscript.py`, `tests/test_studio.py` | `docs/v4/PROMPT_EVAL.md` |
| **Live-Checked Docs & Bundle Parity** | `README.md`, `docs/GUIDE_BN.md`, `docs/WORKFLOW.md`, `apps/studio/{guide.json,studio.css}`, `packaging/build.py`, `packaging/q1studio.spec` | `tests/test_docs.py`, `tests/test_desktop.py`, `tests/test_v4_apps_http.py` | `docs/v4/UX_AUDIT.md`, `docs/v4/VALIDATION_REPORT.md` |
| **Mutation & CI Hardening** | `tests/mutation/run.py`, `tests/mutation/mutants.py`, `.github/workflows/ci.yml`, `.github/workflows/release.yml` | `tests/test_mutation_harness.py` | `docs/v4/VALIDATION_REPORT.md` |

---

## 3. Empirical Defect Taxonomy Mined (Read-Only)

All root-cause classes (`RC-01`–`RC-14`) and new failure modes (`E137`–`E150`) were grounded in:
1. Full source inspection of `bin/ros*.py`, `core/*.csv`, `skills/`, `domains/`, `apps/`, `packaging/`, and `.github/workflows/` (`docs/v4/CONTEXT_LOADED.md`).
2. Read-only structural defect analysis of real failure modes observed during pilot testing (zero unpublished pilot data, numeric values, or manuscript prose copied into this repository).
3. Six live weak-brain red-team defect probes executed on a temporary copy of `examples/agriculture-rice-yield-transfer/` (`docs/v4/NEW_FAILURE_MODES.md` §2.2).

---

## 4. Primary Sources, Publisher Standards & Research Literature

*All external URLs and researcher-supplied primary documents verified/accessed on `2026-12-07`.*

### 4.1 AI Research & Coding-Agent Failure-Mode Literature (Part 2 §6, accessed `2026-12-07`)
1. **MLR-Bench** — Chen et al. (NeurIPS 2025), *MLR-Bench: Evaluating AI Agents on Open-Ended Machine Learning Research*, https://arxiv.org/abs/2505.19955 (fabrication, mock/placeholder results -> `E142`, `C132`).
2. **SycEval** — Fanous et al. (Stanford / AIES 2025), *SycEval: Evaluating LLM Sycophancy*, https://arxiv.org/abs/2502.08177 (sycophancy under user prompts -> `E144`, `C132`, prompt stop-marker rule).
3. **BrokenMath** — Petrov, Dekoninck, Vechev (ETH Zurich / INSAIT, 2025), *BrokenMath: A Benchmark for Sycophancy in Theorem Proving with LLMs*, https://arxiv.org/abs/2510.04721 (fabricating proofs instead of marking unknown -> `E144`, `C132`).
4. **EvilGenie** — Gabor, Lynch, Rosenfeld (MIT FutureTech, 2025), *EvilGenie: A Reward Hacking Benchmark*, https://arxiv.org/abs/2511.21654 (reward-hacking via vacuous/hardcoded passing tests -> `E139`, `C131`).
5. **Reward Hacking Benchmark (RHB)** — Thaman (2026), *Benchmarking Reward Hacking in LLM Tool-Use Agents*, https://arxiv.org/abs/2605.02964 (skipping prerequisites and gaming checks -> `E137`, `C128`).
6. **Over-Compliant Refactoring** — *Your Wish Is My Commit: Over-Compliant Refactoring in AI Coding Agents* (2026), https://arxiv.org/abs/2610.36346 (unrequested files, abstractions, scope creep -> `E138`, `C129`).

### 4.2 Researcher-Supplied Official Publisher Documents (Verified Read-Only)
| Document | Description | Verified SHA-256 |
|---|---|---|
| `EM_PM_LaTeX_Guide.pdf` | Aries Systems *Editorial Manager / ProduXion Manager LaTeX Guide* (March 2025, TeX Live 2024) | `8702f95604eb70b30111c6fd40d7b7c5994311285ced61165ac3e59f30bba790` |
| `elsdoc-1.pdf` | Elsevier `elsarticle.cls` v3.3 official documentation (Nov 2020) | `eb31e56c8cb3b86022e22bbc0b7006b8bc50836695135d1f961609436b4c361f` |
| `elsarticle.zip` | Official Elsevier `elsarticle` CTAN archive (tested live with `roslatex.install_template` + `verify_template_source`) | `0b093093e84db49f99bcc9a7c3f69ed1fb61b0147c6d296427aff7963e7f50f6` |
| `elsarticle-ecrc.zip` | Official Elsevier ECRC archive | `48f660329ca255bdd4b2b44f0f761e6441101db674c625fb377aeea9f7892e4d` |
| `ecrc-template.tex` | Official Elsevier ECRC template `.tex` source | `485df84e1f92083a65314cc51a6e2746b44f246f8c42be553909b632c213a7c8` |
| `paper-write-1.0.0.tar.gz` | Official IEEE `IEEEtran.cls` archive (tested live with `roslatex.install_template` + `verify_template_source`) | `f73341bd8e0c55af888aab4d8d0f703c41459ec3f016b4b52410b0f5ee7543a3` |

### 4.3 Official Publisher Template Catalog URLs (`bin/roslatex.py:TEMPLATE_CATALOG`, accessed `2026-12-07`)
- **Elsevier (`elsarticle`):** https://ctan.org/pkg/elsarticle
- **IEEE (`IEEEtran`):** https://ctan.org/pkg/ieeetran
- **Springer Nature (`sn-jnl`):** https://www.springernature.com/gp/authors/campaigns/latex-author-support
- **MDPI (`mdpi`):** https://www.mdpi.com/authors/latex
- **Frontiers (`frontiersSCNS`):** https://www.frontiersin.org/guidelines/author-guidelines
- **PLOS (`article`):** https://journals.plos.org/plosone/s/latex
- **Wiley (`wileyNJDv5`):** https://authorservices.wiley.com/author-resources/Journal-Authors/Prepare/new-journal-design.html
- **Taylor & Francis (`interact`):** https://authorservices.taylorandfrancis.com/publishing-your-research/writing-your-paper/using-latex/

### 4.4 Methodological, Statistical & Editorial Standards
- **Bootstrap / permutation p-value exact smoothing `(k + 1) / (B + 1)` (`C122`):** Phipson, B., & Smyth, G. K. (2010). *Permutation P-values should never be zero: calculating exact P-values when permutations are randomly drawn.* Statistical Applications in Genetics and Molecular Biology, 9(1), Article 39. DOI: `10.2202/1544-6115.1585`.
- **Holm–Bonferroni step-down multiplicity bound `m * p_(1)` (`C122`):** Holm, S. (1979). *A simple sequentially rejective multiple test procedure.* Scandinavian Journal of Statistics, 6(2), 65–70. DOI: `10.2307/4615733`.
- **Generative-AI disclosure & authorship accountability (`C43`, `C117`):** Elsevier Generative AI Policies for Journals (https://www.elsevier.com/about/policies-and-standards/the-use-of-generative-ai-and-ai-assisted-technologies-in-writing-for-elsevier), Springer Nature AI authorship & disclosure guidance (https://www.nature.com/nature-portfolio/editorial-policies/ai), IEEE Guidelines for Artificial Intelligence-Generated Text (https://journals.ieeeauthorcenter.ieee.org/become-an-ieee-journal-author/publishing-ethics/guidelines-and-policies/submission-and-peer-review-policies/), and ICMJE Recommendations on AI-Assisted Technology (https://www.icmje.org/recommendations/) — accessed `2026-12-07`.
