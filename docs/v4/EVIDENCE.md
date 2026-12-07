# Q1 Research OS v4.0 "Ultra" — Evidence & Primary-Source Index (`docs/v4/EVIDENCE.md`)

- **Date:** `2026-12-07`
- **Branch:** `feat/v4-ultra` (branched from `aa5101c`; `main` untouched at `b2e6146`)
- **Rule:** Every claim, gate rule, template standard, and verification figure in v4.0 traces directly to a commit SHA, file:line, executed command output, or primary publisher/standards document with URL/DOI and access date.

---

## 1. Commit Ledger (`main` `b2e6146` -> `feat/v4-ultra`)

| Commit SHA | Phase | Summary |
|---|---|---|
| `3be5c28` | Phase A (prior audit) | Harden gates, security, studio, domain packs, and docs parity |
| `f5812d9` | Phase A (prior audit) | Close all 31 findings from independent adversarial code review |
| `aa5101c` | Phase A (prior audit) | Add 9 comprehensive Bangla audit and validation reports (`docs/audit_2026-12-07/`) |
| `5af1754` | Phase B | Error root-cause map (`docs/v4/ERROR_ROOT_CAUSE_MAP.md`) + fail-closed gates `C120–C124` (`bin/rosv4.py`, `rosctl sync-captions`) |
| `41b78a3` | Phase C | Always-on local Hermes learning agent (`bin/roshermes.py`, `C125`, `docs/v4/HERMES_LEARNING.md`, Studio brain prompt injection) |
| `6982857` | Phase D | Stage `human_review` (position 10 of 13), `C126`, `H30`, `VERSION = "4.0.0"`, `STATE_VERSION = 3`, `rosctl migrate`, `docs/v4/HUMAN_REVIEW_STAGE.md` |
| `5460d99` | Phase E | LaTeX-first submission (`bin/roslatex.py`, `C127`), official templates (`TEMPLATE_SOURCE.csv`), Aries EM 2025 checks, DOCX polish, flat pack, `docs/v4/SUBMISSION_LATEX.md` |
| `35be72a` | Phase F | Honest & safe AI declaration hardening (`C43`, `C117`), false-denial guard, verifiable `https://` `ai_policy_url` |
| `1efd030` | Phase G | Studio / Hermes / Maintainer UX & accessibility upgrades (`docs/v4/UX_AUDIT.md`), real loopback HTTP tests (`tests/test_v4_apps_http.py`), Playwright E2E spec |
| `a9b15f7` | Phase H | Weak-brain red-team suite (`tests/test_v4_redteam.py`), 6 new mutation phases (+50 mutants), `TIMEOUT` = failure, hardened CI/release workflows |
| `6752385` | Phase H | Close 6 surviving mutants across `desktop`, `v4_gates`, and `v1.0_v1.4` |
| `55aff6d` | Code Review Round 1 | Remediate all 20 CRITICAL/HIGH/MEDIUM findings from independent `scholar-code-reviewer` |
| `6855832` | Code Review Round 2 | Close all remaining follow-up findings & 2 regressions (independent reviewer verdict: **APPROVE**, 0 CRITICAL / 0 HIGH) |
| `e13da02` | Mutation Verification | Guard `threading.Event.wait` in `tests/test_desktop.py` so `desktop M3` kills immediately (527/527 KILLED) |

---

## 2. Implementation Traceability Map (Phases B–H)

| Control / Feature | Primary Code (`file:line` / symbol) | Tests | Documentation |
|---|---|---|---|
| **C120** Caption SSOT & standalone completeness | `bin/rosv4.py` (`sync_captions`, `check_captions`), `bin/rosctl.py` (`cmd_sync_captions`), `templates/project/ledgers/FIGURE_MANIFEST.csv` | `tests/test_v4_gates.py`, `tests/test_v4_redteam.py` | `docs/v4/ERROR_ROOT_CAUSE_MAP.md`, `core/CONTROLS.csv` |
| **C121** Figure–text & SVG layout consistency | `bin/rosv4.py` (`_svg_text_overlaps`, `check_figure_consistency`) | `tests/test_v4_gates.py`, `tests/test_v4_redteam.py` | `docs/v4/ERROR_ROOT_CAUSE_MAP.md`, `core/CONTROLS.csv` |
| **C122** Advanced statistics rigor | `bin/rosv4.py` (`check_stats_rigor`), `bin/rosstages.py` (`stage_analysis`, `stage_manuscript`, `stage_human_review`) | `tests/test_v4_gates.py`, `tests/test_v4_redteam.py` | `docs/v4/ERROR_ROOT_CAUSE_MAP.md`, `core/CONTROLS.csv` |
| **C123** Data-cleaning truth & dict-collision guard | `bin/rosv4.py` (`check_cleaning_truth`), `bin/rosstages.py` (`stage_data`) | `tests/test_v4_gates.py`, `tests/test_v4_redteam.py` | `docs/v4/ERROR_ROOT_CAUSE_MAP.md`, `core/CONTROLS.csv` |
| **C124** Ledger integrity & reference completeness | `bin/rosv4.py` (`check_ledger_integrity`, `check_reference_completeness`) | `tests/test_v4_gates.py`, `tests/test_v4_redteam.py` | `docs/v4/ERROR_ROOT_CAUSE_MAP.md`, `core/CONTROLS.csv` |
| **C125** Hermes always-on local learning & pin verification | `bin/roshermes.py` (`record_lesson`, `propose_rules`, `accept_rule`, `reject_rule`, `rollback_rule`, `pin_project_rules`, `read_project_pin`, `applicable_lessons_prompt`, `check_hermes_rules`), `bin/rosstudio.py` | `tests/test_v4_hermes_learning.py`, `tests/test_v4_redteam.py`, `tests/test_v4_apps_http.py` | `docs/v4/HERMES_LEARNING.md`, `core/CONTROLS.csv` |
| **C126 / H30** Stage `human_review`, lock, freeze & migration | `bin/roshuman.py` (`write_brief`, `check_human_review_lock`, `analyse_round`, `freeze_manuscript`), `bin/rosctl.py` (`cmd_human_review`, `cmd_migrate`, `_snapshot_outputs`), `core/STAGES.csv`, `skills/q1-pipeline/stages/10_human_review.md` | `tests/test_v4_human_review.py`, `tests/test_workflow.py`, `tests/test_e2e.py`, `tests/test_acceptance.py`, `tests/test_v4_redteam.py` | `docs/v4/HUMAN_REVIEW_STAGE.md`, `docs/WORKFLOW.md`, `docs/GUIDE_BN.md` |
| **C127** LaTeX-first submission, official templates, EM 2025 & DOCX polish | `bin/roslatex.py` (`detect_submission_format`, `install_template`, `verify_template_source`, `export_latex`, `check_em_compliance`, `compile_latex`, `parse_latex_log`, `polish_docx`, `build_submission_pack`, `check_latex_submission`) | `tests/test_v4_latex.py`, `tests/test_v4_redteam.py` | `docs/v4/SUBMISSION_LATEX.md`, `core/CONTROLS.csv` |
| **C43 / C117** Honest AI declaration & policy URL | `bin/rosmanu.py` (`check_ai_wording`, `ai_declaration`), `bin/roschecks.py` (`check_ai_log`, `AI_DENIAL_RE`), `bin/rosstages.py` (`check_journal_declarations`) | `tests/test_v4_ai_declaration.py`, `tests/test_v4_redteam.py` | `core/CONTROLS.csv` |
| **UX & Accessibility** Studio / Hermes / Maintainer | `apps/studio/{index.html,studio.js,guide.json}`, `apps/hermes/index.html`, `apps/maintainer/index.html`, `bin/rosstudio.py`, `bin/rosapps.py` | `tests/test_studio.py`, `tests/test_apps.py`, `tests/test_v4_apps_http.py`, `tests/e2e/playwright_studio.spec.mjs` | `docs/v4/UX_AUDIT.md` |
| **Mutation & CI Hardening** | `tests/mutation/run.py`, `tests/mutation/mutants.py`, `.github/workflows/ci.yml`, `.github/workflows/release.yml` | `tests/test_mutation_harness.py`, `tests/test_desktop.py` | `docs/v4/VALIDATION_REPORT.md` |

---

## 3. Empirical Defect Taxonomy Mined (Read-Only)

All root-cause classes `RC-01` through `RC-14` in `docs/v4/ERROR_ROOT_CAUSE_MAP.md` were abstracted from:
1. Full source audit of `bin/ros*.py`, `core/CONTROLS.csv`, and `core/ERROR_CONTROLS.csv` (136 error types).
2. Read-only structural defect analysis of real failure modes observed during pilot testing (dict-key collisions in CSV joins, naive `k/B` bootstrap p-values, Holm multiplicity bound miscalculation for `m = 2`, vacuous size-matched CV caps, unreported high residual skewness/kurtosis, incomplete trailing temporal split coverage, duplicated `number_id` rows, off-by-one `CLAIM_SUPPORT.csv` line bindings, uncited `refs.bib` entries, empty rendered `## References`, and dangling `[Source:]` tags). Zero unpublished pilot data, numeric values, or manuscript prose were copied into this repository.
3. Recurring Q1 figure-presentation failure classes shared by the researcher (dense heat-maps missing colourbar units or overlapping text; multi-panel drift/time-series figures with duplicate or thin captions, raw variable names, and legend–series mismatches).

---

## 4. Primary Sources, Publisher Standards & Literature References

*All external URLs and researcher-supplied primary documents verified/accessed on `2026-12-07`.*

### 4.1 Researcher-Supplied Official Publisher Documents (Verified Read-Only)
| Document | Description | Verified SHA-256 |
|---|---|---|
| `EM_PM_LaTeX_Guide.pdf` | Aries Systems *Editorial Manager / ProduXion Manager LaTeX Guide* (March 2025, TeX Live 2024): flat folder rule, Windows reserved names, single-dot alphanumeric filenames, unique basenames, `.tif`/`.tiff` block, shell-escape restrictions, `%!TEX TS-program` / `% !BIB TS-program` directives, 7-step EM upload order | `8702f95604eb70b30111c6fd40d7b7c5994311285ced61165ac3e59f30bba790` |
| `elsdoc-1.pdf` | Elsevier `elsarticle.cls` v3.3 official documentation (Nov 2020): `frontmatter`, `highlights`, `affiliation`, `preprint`/`review`/`3p`/`5p`, bibliography styles | `eb31e56c8cb3b86022e22bbc0b7006b8bc50836695135d1f961609436b4c361f` |
| `elsarticle.zip` | Official Elsevier `elsarticle` CTAN archive (tested live with `roslatex.install_template` + `verify_template_source`) | `0b093093e84db49f99bcc9a7c3f69ed1fb61b0147c6d296427aff7963e7f50f6` |
| `elsarticle-ecrc.zip` | Official Elsevier ECRC archive | `48f660329ca255bdd4b2b44f0f761e6441101db674c625fb377aeea9f7892e4d` |
| `ecrc-template.tex` | Official Elsevier ECRC template `.tex` source | `485df84e1f92083a65314cc51a6e2746b44f246f8c42be553909b632c213a7c8` |
| `paper-write-1.0.0.tar.gz` | Official IEEE `IEEEtran.cls` archive (tested live with `roslatex.install_template` + `verify_template_source`) | `f73341bd8e0c55af888aab4d8d0f703c41459ec3f016b4b52410b0f5ee7543a3` |

### 4.2 Official Publisher Template Catalog URLs (`bin/roslatex.py:TEMPLATE_CATALOG`, accessed `2026-12-07`)
- **Elsevier (`elsarticle`):** https://ctan.org/pkg/elsarticle
- **IEEE (`IEEEtran`):** https://ctan.org/pkg/ieeetran
- **Springer Nature (`sn-jnl`):** https://www.springernature.com/gp/authors/campaigns/latex-author-support
- **MDPI (`mdpi`):** https://www.mdpi.com/authors/latex
- **Frontiers (`frontiersSCNS`):** https://www.frontiersin.org/guidelines/author-guidelines
- **PLOS (`article`):** https://journals.plos.org/plosone/s/latex
- **Wiley (`wileyNJDv5`):** https://authorservices.wiley.com/author-resources/Journal-Authors/Prepare/new-journal-design.html
- **Taylor & Francis (`interact`):** https://authorservices.taylorandfrancis.com/publishing-your-research/writing-your-paper/using-latex/

### 4.3 Methodological & Statistical Standards
- **Bootstrap / permutation p-value exact smoothing `(k + 1) / (B + 1)` (`C122`):** Phipson, B., & Smyth, G. K. (2010). *Permutation P-values should never be zero: calculating exact P-values when permutations are randomly drawn.* Statistical Applications in Genetics and Molecular Biology, 9(1), Article 39. DOI: `10.2202/1544-6115.1585`.
- **Holm–Bonferroni step-down multiplicity bound `m * p_(1)` (`C122`):** Holm, S. (1979). *A simple sequentially rejective multiple test procedure.* Scandinavian Journal of Statistics, 6(2), 65–70. DOI: `10.2307/4615733`.
- **Generative-AI disclosure & authorship accountability (`C43`, `C117`):** Elsevier Generative AI Policies for Journals (https://www.elsevier.com/about/policies-and-standards/the-use-of-generative-ai-and-ai-assisted-technologies-in-writing-for-elsevier), Springer Nature AI authorship & disclosure guidance (https://www.nature.com/nature-portfolio/editorial-policies/ai), IEEE Guidelines for Artificial Intelligence-Generated Text (https://journals.ieeeauthorcenter.ieee.org/become-an-ieee-journal-author/publishing-ethics/guidelines-and-policies/submission-and-peer-review-policies/), and ICMJE Recommendations on AI-Assisted Technology (https://www.icmje.org/recommendations/) — accessed `2026-12-07`.
