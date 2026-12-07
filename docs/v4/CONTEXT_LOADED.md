# Mandatory Context Loaded — Q1 Research OS v4.0 "Ultra" (Part 2)

- **Loaded before any Part 2 code edit:** `2026-12-07`
- **Repository:** `q1-research-os/` (branch `feat/v4-ultra` @ `9c9bcb7`, `main` untouched @ `b2e6146`)
- **Scope:** Every file required by Part 2 §1.1 (Groups 1–7) was read in full before modifying any code.

---

## Group 1 — Core Constitution, Policy, Changelog & README

| Path | Lines | One-line takeaway |
|---|---:|---|
| `core/CONSTITUTION.md` | 146 | Defines the zero-fabrication rules, human-only approval boundary, and effort contract copied by `rosctl init` into `AGENTS.md`, `CLAUDE.md`, and `GEMINI.md` (none exist at framework repo root). |
| `RELEASE_POLICY.md` | 30 | Requires real tests/mutants and forbids unverified claims (such as "90–95% automation") unless explicitly labelled `"unverified"`. |
| `CHANGELOG.md` | 521 | Full version history from v1.0 through v3.2.0 documenting every gate, phase, and migration contract. |
| `README.md` | 691 | Currently stale on v4 counts ("12 stages", "148 total controls", "496 tests", "477 mutants", "17 phases"); links 4 real screenshots and `releases/latest/download/...` artifacts that must be preserved. |

## Group 2 — Core Registries & Rubric (`core/*`)

| Path | Lines | One-line takeaway |
|---|---:|---|
| `core/STAGES.csv` | 14 | Single source of truth for all 13 stages (positions 0–12, including `human_review`), 6 stage approvals, gate function names, and registered inputs. |
| `core/CONTROLS.csv` | 158 | Registers 157 controls (127 automated `C01–C127` + 30 human `H01–H30`), each mapped to an implementation symbol and verifying test names. |
| `core/ERROR_CONTROLS.csv` | 137 | Baseline 136 AI error rows (`error_id` 1–136) mapping category, failure mode, controls, enforcement level, and residual risk. |
| `core/DISCIPLINES.csv` | 97 | Registry of 96 research disciplines (2 Tier-A deep packs, 94 Tier-B skeletons) with official source URLs and check statuses. |
| `core/GUIDELINES.csv` | 9 | Active vs superseded reporting guideline versions (CONSORT 2025, SPIRIT 2025, TRIPOD+AI, PRISMA 2020, ARRIVE 2.0, STROBE, STARD, REFORMS). |
| `core/SUBMISSION_ELEMENTS.csv` | 36 | 35 journal submission requirement seed elements across format, structure, figures, and required declarations. |
| `core/SETUP_TOOLS.csv` | 16 | 15 core/optional/large external tools and services with cost, login requirements, size basis, and verification commands. |
| `core/Q1_RUBRIC.md` | 45 | 15-dimension Q1 peer-review rubric requiring score >= 4/5 from independent reviewers. |

## Group 3 — Skills, Stage Playbooks & Domain Packs (`skills/`, `domains/`)

| Path | Lines | One-line takeaway |
|---|---:|---|
| `skills/q1-pipeline/SKILL.md` | 120 | Master pipeline router; contains unlabelled `"90-95 %"` autonomy wording and predates `rosctl context`, `writing_profile`, and `C128+`. |
| `skills/q1-proposal/SKILL.md` | 71 | Proposal drafting/interview guide; needs weak-model step structure and new `writing_profile` block instructions. |
| `skills/q1-literature/SKILL.md` | 92 | Systematic search, `add-ref`, `fetch-text`, and citation snowballing guide; needs worked examples and explicit stop-on-failure rules. |
| `skills/q1-literature/scripts/snowball_openalex.py` | 371 | Stdlib-only OpenAlex forward/backward citation snowballer writing CSV logs. |
| `skills/q1-verify/SKILL.md` | 76 | Verification and independent re-computation skill (`RECOMPUTATION_AUDIT.csv` columns fixed in audit). |
| `skills/q1-review/SKILL.md` | 76 | 4-role adversarial review panel instructions (`SCORE|<dim>|<1-5>|<evidence>` format). |
| `skills/q1-write/SKILL.md` | 119 | Manuscript writing skill; omits `writing_profile`, `sync-captions`, `export-latex`, and academic language lint (`C130`). |
| `skills/q1-pipeline/stages/00_intake.md` | 61 | Intake playbook; still carries unlabelled `"90 %"` claim and predates `writing_profile` and `rosctl context`. |
| `skills/q1-pipeline/stages/01_understanding.md` | 50 | Understanding stage playbook (10 cited concepts, 300+ own words, 3 unknowns, independent examiner). |
| `skills/q1-pipeline/stages/02_literature.md` | 157 | Literature & Track A/B proposal suggestion-loop playbook. |
| `skills/q1-pipeline/stages/03_protocol.md` | 90 | Protocol freeze, `A#` analysis IDs, journal guide scraping, and `REQUIREMENTS.csv` verbatim-quote playbook. |
| `skills/q1-pipeline/stages/04_data.md` | 68 | Data provenance, schema, cleaning log, and read-only raw-data playbook (needs `C123` collision & row-count warnings). |
| `skills/q1-pipeline/stages/05_analysis.md` | 75 | Analysis, split manifest, dependency pinning, and `C122` stats-rigor playbook. |
| `skills/q1-pipeline/stages/06_recompute.md` | 26 | Independent re-computation playbook; too brief for weak models, needs explicit step-by-step contract. |
| `skills/q1-pipeline/stages/07_figures.md` | 39 | Figures playbook; omits `error_bars` and `caption` columns from `FIGURE_MANIFEST.csv` and omits `rosctl sync-captions` (`C120`/`C121`). |
| `skills/q1-pipeline/stages/08_manuscript.md` | 132 | Manuscript playbook; needs `writing_profile`, `C120–C125`, `C130` academic language lint, and `sync-captions`. |
| `skills/q1-pipeline/stages/09_review.md` | 48 | Adversarial review playbook; needs worked `SCORE|` example and common failure modes. |
| `skills/q1-pipeline/stages/10_human_review.md` | 34 | Human-only review and `I ACCEPT FINAL MANUSCRIPT` playbook (`C126`/`H30`); needs weak-model forbidden/allowed checklist. |
| `skills/q1-pipeline/stages/11_submission.md` | 63 | Submission playbook; stale header still says `"Stage 10"` and omits LaTeX-first `template`/`export-latex`/`build-pack` (`C127`). |
| `skills/q1-pipeline/stages/12_revision.md` | 41 | Journal revision playbook; stale prose still calls itself `"Stage 11"` and references `"Stage 10"`. |
| `domains/_template/{DOMAIN,DATASETS,METHODS,PITFALLS,REPORTING,JOURNALS}.md` | 54 total (23/7/6/3/8/7) | Blank domain pack template checked by `pack_is_blank()` before `rosctl domain init`. |
| `domains/agriculture/{DOMAIN,DATASETS,METHODS,PITFALLS,REPORTING,JOURNALS}.md` | 372 total (71/106/80/54/31/30) | Tier-A agriculture pack updated in audit (STOTEN delisting warning, GAEZ v5, WaPOR v3, Nadeau–Bengio CV tests, AEA/ARRIVE 2.0). |
| `domains/software-engineering/{DOMAIN,DATASETS,METHODS,PITFALLS,REPORTING,JOURNALS}.md` | 118 total (24/26/18/18/22/10) | Tier-A SE pack updated in audit (Klees et al. >=30 fuzz runs, BigCloneBench/SWE-bench contamination warnings). |

## Group 4 — Core Code (`bin/`), Apps (`apps/`), Packaging (`packaging/`), CI (`.github/workflows/`), & Guarding Tests (`tests/`)

| Path | Lines | One-line takeaway |
|---|---:|---|
| `bin/rosbase.py` | 341 | Shared constants (`VERSION="4.0.0"`, `STATE_VERSION=3`), `Report`, `CLAUDE_REQUIRED_DENY`, stage registry loader, and `load_state`/`save_state`. |
| `bin/rosproposal.py` | 246 | Proposal linter (`lint_proposal`), readiness scoring, Track/Method/Data validation, and Word/PDF proposal import. |
| `bin/roschecks.py` | 820 | Content verifiers: numbers, bibliography, quotes, preprints, stats, splits, code, schema, cleaning, injection, AI log, outputs, env, test lock, recompute, review. |
| `bin/rosstages.py` | 1386 | All 13 cumulative stage gates, `STAGE_MANIFEST.jsonl` hash-chaining, approval integrity, fingerprint cache, and checklist overrides. |
| `bin/rosctl.py` | 2547 | CLI entry point, argument parser, all subcommand handlers, `approval_refusal`, `cmd_migrate`, `cmd_brain`, and Studio/Hermes/Maintainer route binders. |
| `bin/rosv4.py` | 845 | v4 fail-closed gates `C120–C124` (SSOT captions, figure consistency + SVG overlap, bootstrap/Holm/outlier stats rigor, cleaning truth, ledger/reference completeness). |
| `bin/roshermes.py` | 676 | Always-on local Hermes learning store (`~/.local/share/q1-research-os/lessons/`), PII/secret scrub, AST ReDoS guard, hash-chained pin rules, and `C125`. |
| `bin/roshuman.py` | 496 | `human_review` stage (`C126`/`H30`): bilingual brief, baseline snapshot, multi-round edit diffing, suggestions-only workspace, and manuscript freeze. |
| `bin/roslatex.py` | 1093 | LaTeX-first submission (`C127`): official publisher catalog, safe template extraction + SHA-256 provenance, Markdown->LaTeX, Aries EM 2025 checks, compiler/log verifier, DOCX polish, flat pack builder. |
| `bin/rosstudio.py` | 1577 | Research Studio backend: action/human catalogs, 4-brain detection/launch/checkpoint/resume, task prompt builder (needs versioned templates + `context` + `writing_profile`), and routes. |
| `bin/rosapps.py` | 416 | Stdlib loopback HTTP server (`127.0.0.1`), token/Host/Origin/CSP hardening, friction outbox scrubbing, and Maintainer clustering. |
| `bin/rosdesktop.py` | 128 | Frozen desktop app launcher (`pywebview` / browser fallback) and allowlisted script runner (`rosctl.py`, `rosmanu.py`). |
| `bin/rosqa.py` | 660 | Static lint for language, style, readability, workflow leaks, code hygiene, factor formulas, schema, PII, prompt injection, and rebuttal truth. |
| `bin/rosmanu.py` | 449 | v3.2 manuscript rules (`C114–C119`): repetition, ID key, scope consistency, SVG flowchart generator, publisher-aware AI declaration, and separation checks. |
| `bin/rospacket.py` | 281 | Generates bilingual review packets (`review/PACKET_<stage>.md`), final audit, and `submission/FINAL_REPORT.md`. |
| `bin/rosloop.py` | 352 | Track A/B proposal optimisation loop, suggestion verification, and SHA-256 proposal approval lock. |
| `bin/rosjournal.py` | 418 | Journal profile parsing, C73 conformance limits, C93 presentation pairing, Pandoc DOCX builder, and compliance rows. |
| `bin/rosreq.py` | 438 | Journal discovery (OpenAlex), page/exemplar saving, `REQUIREMENTS.csv` verbatim verification, CRediT check, and `GUIDELINES.csv` checks. |
| `bin/rosaccess.py` | 332 | Legal OA full-text access ladder (local PDF, Zotero, OpenAlex, S2, Europe PMC, Unpaywall, CORE) with shadow-library redirect blocker. |
| `bin/rosauto.py` | 380 | Automated ledger writers (`search`, `add-ref`, `fetch-text`, `fetch`, `add-data`, `provenance` candidates) with path containment. |
| `bin/rosconfig.py` | 82 | Per-user untracked secret/key store (`~/.config/q1-research-os/config.json`, `0o600`). |
| `bin/rosdata.py` | 125 | Dataset discovery across DataCite, Zenodo, and Dataverse (`all_terms` AND-join + fallback). |
| `bin/rosfig.py` | 167 | Binary header parsers (PNG/JPEG/TIFF/PDF/EPS/SVG) for physical width, DPI, colorblind-safe palettes, and font sizes. |
| `bin/rosknow.py` | 287 | Discipline registry validator, Tier-B weak-pack generator, controlled knowledge proposals, and project lessons. |
| `bin/rosrefs.py` | 305 | Brace-aware BibTeX field parser, DOI/Crossref/OpenAlex retraction verifier, and PyPI/CRAN >=90-day package verifier. |
| `bin/rosrender.py` | 139 | Poppler PDF rasteriser (`pdftoppm`/`pdftotext`), binary PGM edge/blank detector, and draft/placeholder PDF text checks. |
| `bin/rossetup.py` | 198 | System preflight, tool selection, one-permission installer, lockfile writer, and binary drift checker. |
| `bin/rosstats.py` | 156 | Stdlib statistical p-value recomputer (`t`, `F`, `chi2`, `r`, `z`) with non-positive `df` guards. |
| `bin/gen_matrix_doc.py` | 48 | Generates `docs/ERROR_CONTROL_MATRIX.md` from `core/ERROR_CONTROLS.csv` and `core/CONTROLS.csv` (heading still hardcodes `136` — make dynamic!). |
| `bin/check_discipline_urls.py` | 55 | Maintainer HTTP status checker for `core/DISCIPLINES.csv` and `core/GUIDELINES.csv`. |
| `apps/studio/index.html` | 66 | Research Studio shell HTML loading `studio.css` and `studio.js` (zero inline scripts). |
| `apps/studio/studio.js` | 899 | Studio SPA UI (EN + BN `T` dict parity, DOM `textContent`-only rendering, Human Review & Hermes Local Learning controls). |
| `apps/studio/guide.json` | 835 | Bilingual stage guide, glossary, FAQ, and Step 0 cards (glossary still says `"12 steps"` / `"Six stages"` — update to 13 / 7 and LaTeX-first submission!). |
| `apps/studio/studio.css` | 283 | Studio layout CSS (`.stepper` line 122 still uses `repeat(12, ...)` — update to `repeat(13, ...)`). |
| `apps/common.css` | 56 | Shared stylesheet for Hermes and Maintainer apps. |
| `apps/hermes/index.html` | 129 | Bilingual Hermes UI covering both opt-in friction outbox and always-on local learning panel. |
| `apps/maintainer/index.html` | 102 | Maintainer friction triage and regression-test stub UI with live search filter. |
| `packaging/q1studio.spec` | 43 | PyInstaller bundle spec recursively bundling `bin, core, apps, skills, templates, domains, knowledge, examples` minus `__pycache__`/`.pyc`. |
| `packaging/build.py` | 258 | Cross-platform DMG/Inno/ZIP/DEB/tar.gz packager with version match check, signing/notarization, and `--smoke` check. |
| `packaging/RELEASE_NOTES.md` | 40 | Release download table, unsigned Gatekeeper/SmartScreen first-launch steps, and safety guarantees. |
| `packaging/SIGNING.md` | 43 | Optional macOS notarization and Windows Authenticode signing secrets documentation. |
| `packaging/windows/q1studio.iss` | 53 | Inno Setup installer script for Windows x64 (non-admin user install default). |
| `packaging/linux/control` | 13 | Debian `.deb` package metadata. |
| `packaging/linux/q1-research-studio.desktop` | 8 | Linux `.desktop` launcher entry. |
| `packaging/macos/entitlements.plist` | 11 | macOS hardened-runtime entitlements for bundled Python. |
| `packaging/icons/make_icons.py` | 100 | Procedural vector/raster ROS logo generator for all 3 OS icon formats. |
| `.github/workflows/ci.yml` | 54 | Multi-OS CI (Ubuntu Py 3.9/3.12, macOS, Windows full unittest) + nightly mutation job. |
| `.github/workflows/release.yml` | 126 | Tag-gated (`refs/tags/v*`) pre-release `unittest` gate + macOS/Windows/Linux desktop builds + SHA256SUMS. |
| `tests/test_docs.py` | 115 | Guards README command coverage, non-existent command mentions, WORKFLOW stage/file parity, and Bangla guide completeness (extend for dynamic README counts!). |
| `tests/test_studio.py` | 319 | Guards every `rosctl` subcommand reachability, EN+BN key parity, zero `innerHTML`, zero approval routes, and secure-window separation. |
| `tests/test_desktop.py` | 265 | Guards desktop allowlist, routing, PyInstaller folder spec, shim PATH, UTF-8 pipes, README download links, and signing steps (extend with bundle-completeness parity!). |
| `tests/test_controls.py` | 445 | Guards `ERROR_CONTROLS.csv` <-> `CONTROLS.csv` <-> code/test bidirectional integrity (update hardcoded `range(1, 137)` to dynamic contiguous check!). |
| `tests/test_proposal_v2.py` | 208 | Guards proposal import, 4 method/data paths, owner-method lock, and gap grounding. |
| `tests/test_proposal_loop.py` | 442 | Guards Track A/B proposal approval lock, suggestion verification, and dataset search. |
| `tests/test_journal_style.py` | 244 | Guards journal profile, C73 conformance, style lint, and Pandoc DOCX export. |
| `tests/test_v31_reader.py` | 186 | Guards C109–C113 readability/leak checks, JSON output schema, and hash cache. |
| `tests/test_v32_manuscript.py` | 233 | Guards C114–C119 manuscript rules, flowchart, AI declaration, and 4-brain checkpoint/resume. |
| `tests/test_workflow.py` | 185 | Guards stage registry, understanding gate, primary-data mode, and v1/v2/v3 -> v4 migration. |
| `tests/test_e2e.py` | 455 | Full 13-stage end-to-end offline pipeline (`intake` through `revision`) plus fault injection. |
| `tests/test_mutation_harness.py` | 58 | Ensures every mutant target in `tests/mutation/mutants.py` occurs exactly once and every test module exists. |
| `tests/mutation/run.py` | 130 | Detached-worktree parallel mutation runner treating `SURVIVED`, `TIMEOUT`, `SKIPPED`, and `ERROR` as failures. |
| `tests/mutation/mutants.py` | 1118 | 23 mutation phases (527 mutants, 100% killed in Part 1); add new phases for Part 2 controls. |
| `tests/test_v4_hermes_learning.py` | 171 | Guards Hermes local learning, PII scrub, ReDoS guard, accept/reject/rollback, pin-rules, and `C125`. |
| `tests/test_v4_human_review.py` | 161 | Guards `human_review` brief, AI edit blocking, round analysis, sign-off phrase, freeze, and `rosctl change` unlock. |
| `tests/test_v4_redteam.py` | 318 | Adversarial exploit probes covering C120–C127, human-review bypasses, Hermes ReDoS/tampering, and Aries EM attacks. |

## Group 5 — Prior Audit Reports & Documentation (`docs/`)

| Path | Lines | One-line takeaway |
|---|---:|---|
| `docs/audit_2026-12-07/COMPREHENSIVE_AUDIT.md` | 203 | Catalogs F-001..F-040 across v3.2.0, separating fixed P0/P1 findings from open architectural P2/P3 risks. |
| `docs/audit_2026-12-07/SECURITY_AUDIT.md` | 47 | Details threat model T1–T5 and SEC-01..SEC-08 remediations plus residual local-manifest risk. |
| `docs/audit_2026-12-07/ARCHITECTURE_REVIEW.md` | 101 | Documents module graph, cumulative gate state machine, multi-brain architecture, and star-import coupling debt. |
| `docs/audit_2026-12-07/SCIENTIFIC_INTEGRITY_REVIEW.md` | 74 | Audits 11 scientific risks, 208-case SciPy benchmark of `rosstats.py` (max error `2.11e-13`), and domain pack updates. |
| `docs/audit_2026-12-07/PUBLISHING_COMPLIANCE_REVIEW.md` | 51 | Cross-checks 8 major publishers' AI/submission policies and reporting guideline versions. |
| `docs/audit_2026-12-07/IMPLEMENTATION_REPORT.md` | 48 | Summarizes commits `3be5c28` and `f5812d9` across 53 hardened files. |
| `docs/audit_2026-12-07/IMPROVEMENT_ROADMAP.md` | 58 | Tracks P0/P1 completed items and P2/P3 future milestones. |
| `docs/audit_2026-12-07/FINAL_VALIDATION_REPORT.md` | 74 | Records v3.2 audit verification runs and honest sandbox limits. |
| `docs/audit_2026-12-07/EVIDENCE_AND_REFERENCES.md` | 79 | Verified primary publisher policy URLs, guideline DOIs, and methodological references (accessed 2026-12-07). |
| `docs/v4/ERROR_ROOT_CAUSE_MAP.md` | 45 | Maps real pilot and audit failure modes to Part 1 controls `C120–C124`. |
| `docs/v4/HERMES_LEARNING.md` | 28 | Documents always-on local Hermes learning vs opt-in friction outbox (`C125`). |
| `docs/v4/HUMAN_REVIEW_STAGE.md` | 42 | Documents Stage 10 `human_review`, multi-round diff/suggestion loop, and `I ACCEPT FINAL MANUSCRIPT` (`C126`/`H30`). |
| `docs/v4/SUBMISSION_LATEX.md` | 33 | Documents LaTeX-first submission, official template provenance, Aries EM 2025 checks, and flat pack builder (`C127`). |
| `docs/v4/UX_AUDIT.md` | 27 | Documents Studio/Hermes/Maintainer UX enhancements and real-HTTP verification. |
| `docs/v4/VALIDATION_REPORT.md` | 146 | Part 1 evidence: 526/526 unittest PASS, 527/527 mutants KILLED (100%), 3-round code review APPROVE, honest limits. |
| `docs/v4/EVIDENCE.md` | 84 | Part 1 verified commands, primary URLs/DOIs, and host tool inventory. |
| `docs/GUIDE_BN.md` | 147 | Bangla user guide; still says `"১২টা stage"` in 2 headings and needs `context`, `writing_profile`, academic language, and v4 commands synced with README. |
| `docs/WORKFLOW.md` | 319 | Copy-paste prompts per stage; still says `"12 stages"` on line 3 and needs `rosctl context` and LaTeX-first submission updates. |
| `docs/PILOT_2026-11.md` | 130 | Empirical evidence from the November 2026 pilot showing real defects (omitted analyses, stale provenance rows, abstract-only positioning, crop-mix confounding). |
| `docs/ERROR_CONTROL_MATRIX.md` | 310 | Auto-generated error-control table from `bin/gen_matrix_doc.py` (must be regenerated after adding `E137+` and `C128+`). |

## Group 6 — User-Supplied LaTeX Guides, Templates & Reference Writing Skill

| Supplied Material | Size / Pages | One-line takeaway |
|---|---:|---|
| `EM_PM_LaTeX_Guide.pdf` (Aries Editorial Manager / Production Manager, March 2025) | 16 pages | Mandates flat folder, safe single-dot filenames, no reserved DOS names, no duplicate basenames, no `.tif` in `\includegraphics`, no shell-escape/minted/latexmkrc, explicit `%!TEX`/`%!BIB` directives, and exact 7-step upload order. |
| `elsdoc-1.pdf` (`elsarticle.cls` documentation) | 17 pages | Official Elsevier class options (`preprint`, `review`, `1p`, `3p`, `5p`), `frontmatter`, `highlights`, and `elsarticle-num`/`elsarticle-harv` BibTeX styles. |
| `elsarticle.zip` | 26 files | Official Elsevier `elsarticle` source archive (`elsarticle.dtx`, `elsarticle.ins`, `elsarticle-num.bst`, `elsarticle-harv.bst`, templates, docs). |
| `elsarticle-ecrc.zip` | 10 files | Official Elsevier ECRC package (`elsarticle.cls`, `ecrc.sty`, `elsarticle-num.bst`, `ecrc-template.tex`, logos). |
| `ecrc-template.tex` | 220 lines | Official PDFLaTeX-only Elsevier CRC template demonstrating `frontmatter`, `\linenumbers`, `natbib` `\biboptions`, and `elsarticle-num`. |
| `paper-write-1.0.0.tar.gz` (`SKILL.md` + 8 templates) | 380 lines (`SKILL.md`) + `IEEEtran.cls`/`.bst`, ICLR/ICML/NeurIPS/IEEE `.tex` | Demonstrates concrete section-by-section LaTeX drafting, DBLP/CrossRef BibTeX fetch, reverse-outline checking, anti-AI-ism watch-word lists, venue citation discipline (`natbib` vs IEEE `cite`), and filtered cited-only `references.bib`. |

## Group 7 — Worked Example, Project Templates & Local Environment Check

| Path / Asset | Lines / Details | One-line takeaway |
|---|---:|---|
| `examples/agriculture-rice-yield-transfer/PROPOSAL.md` | 169 | Complete worked example passing `rosctl lint-proposal` (100/100); requires adding the new `Writing profile` block (Part 2 §7.1) and using a temp copy for weak-brain evaluation. |
| `templates/project/PROPOSAL.md` | 171 | New-project proposal template (Sections 0–14); requires adding the `Writing profile` fields and journal-guide recording block. |
| `templates/project/.claude/settings.json` | 55 | Claude Code permission deny/ask rules; must stay synced with `CLAUDE_REQUIRED_DENY` in `bin/rosbase.py` (add `writing-profile` human-only command deny rule when added). |
| `docs/screenshots/*.jpg` | 4 files (`01`–`04`, Dec 5) | Real Studio screenshots already checked into the repo and referenced by `README.md`. |
| Pilot study (`pilot-cv-transfer/`) | Read-only (untouched) | Kept strictly read-only; previously audited defects are captured in `docs/v4/ERROR_ROOT_CAUSE_MAP.md` and `docs/PILOT_2026-11.md`. |
| Host CLI check (`which claude codex opencode agy gh`) | `gh` present; 4 brain CLIs absent | Live brain CLIs (`claude`, `codex`, `opencode`, `agy`) are not installed in this environment; §3 and §8 evaluations will honestly report this and test with deterministic recorded transcripts. |
