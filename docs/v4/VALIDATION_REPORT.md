# Q1 Research OS v4.0 "Ultra" — Validation Report (`docs/v4/VALIDATION_REPORT.md`)

- **Date:** `2026-12-07`
- **Repository:** `q1-research-os` (`Siam-449840/q1-research-os`)
- **Untouched `main` baseline:** `b2e6146ad6244ee337fb6202fb5f418580cb2296` (v3.2.0 + desktop release)
- **Validated implementation commit on `feat/v4-ultra`:** `5975cc0cbb94ed9b4e53c5467cafae760ff27006` (v4.0.0, `STATE_VERSION = 3`, Part 1 + Part 2 + Multi-OS Linux/Windows/Python-3.9 CI hardening)
- **Host environment:** macOS, `Python 3.14.6` & `Python 3.9.25`, `git`, `uv`, `pandoc`, `pdftoppm`, `node v22.23.4`

---

## 1. Executive Summary of Verified Metrics

| Verification Dimension | Baseline (`main` `b2e6146`) | Part 1 (`e13da02`) | Part 2 Final (`68b6f92`) | Outcome |
|---|---:|---:|---:|---|
| **Full `unittest` suite (outside sandbox)** | 464 | 526 | **545** (`Python 3.14`: `134.731s`; `Python 3.9.25`: `137.010s`, exit `0`) | **545/545 PASS on 3.9 & 3.14** (`0 FAIL`, `0 ERROR`, `1 expectedFailure`) |
| **Loopback HTTP app tests** | 6 sandbox-blocked | 40 | **40/40 PASS** (`test_apps`, `test_studio`, `test_v4_apps_http`) | **100% PASS** |
| **Mutation phases / total mutants** | 17 / 477 | 23 / 527 | **25 / 552** (+8 phases, +75 mutants vs `main`) | **552 / 552 KILLED (100.0%)** |
| **Mutation `SURVIVED` / `TIMEOUT` / `SKIPPED` / `ERROR`** | — | 0 / 0 / 0 / 0 | **0 / 0 / 0 / 0** (`TIMEOUT` = failure) | **100% KILLED** |
| **Pipeline stages / human approvals** | 12 / 5 | 13 / 6 | **13 / 6** (+ `proposal` SHA-256 lock) | **Registry & docs verified** |
| **Controls (`auto` + `human`)** | 148 (`119` + `29`) | 157 (`127` + `30`) | **162 (`132` + `30`)** (`C01`–`C132`, `H01`–`H30`) | **100% wired & tested** |
| **Known failure modes (`E1`–`E150`)** | 136 (`30` high) | 136 (`30` high) | **150 (`27` high, `77` medium, `46` low)** (`+14` confirmed, `6` rejected) | **All 14 new modes fail-closed** |
| **Skills & stage playbooks + 3-dir sync** | 6 / 12 | 6 / 13 | **6 / 13** (upgraded for weak models; `.claude`/`.agents`/`.agent` zero drift) | **`test_skills.py` PASS** |
| **Versioned prompt templates (`core/prompts/*.md`)** | 0 (inline strings) | 0 (inline strings) | **4 templates (`v4.0.0`)** (`stage_task`, `resume_checkpoint`, `human_review_suggest`, `review_panel`) | **Strong 0 vs Weak 29 blockers (`PROMPT_EVAL.md`)** |
| **4-brain parity suite (`test_v4_brains.py`)** | — | — | **4 brains** (`claude`, `codex`, `opencode`, `antigravity`, recorded transcripts + live gates) | **PASS** |
| **Weak-brain red-team suite (`test_v4_redteam.py`)** | — | 10/10 | **10/10 PASS** | **100% blocked** |
| **Desktop bundle parity (`packaging/build.py`)** | — | Verified | **`verify_bundle_parity` + `test_desktop.py` PASS** (includes `core/prompts/`, `core/*.csv`, `skills/`) | **Zero missing v4 assets** |
| **Independent `scholar-code-reviewer` audit** | — | Part 1: APPROVE | **Part 1 (3 rounds) + Part 2 (2 rounds) + Multi-OS (`5975cc0`) -> APPROVE** | **0 CRITICAL, 0 HIGH** |
| **`rosctl doctor`** | 10/11 OK | 10/11 OK | **10/11 OK** (`soffice` optional missing) | **Clean** |
| **`rosctl lint-proposal` (worked example)** | 100/100 PASS | 100/100 PASS | **100/100 PASS** (0 blockers, 0 warnings) | **Clean** |
| **`node --check apps/studio/studio.js`** | — | Syntax OK | **Syntax OK** (`node v22.23.4`) | **Clean** |

---

## 2. Phase A Re-Verification (`main..audit/v3.2-comprehensive-hardening`)

Before building v4.0, all commits on `audit/v3.2-comprehensive-hardening` (`3be5c28`, `f5812d9`, `aa5101c`) were diffed against `main` (`b2e6146`) and re-verified outside the sandbox:
- Full `unittest` suite outside the sandbox: `496/496` PASS (0 failures, 0 errors, including all 6 previously sandbox-blocked loopback socket tests, plus 1 documented `expectedFailure` at `tests/test_adversarial.py:164`).
- Full 17-phase mutation suite outside the sandbox (`python3 tests/mutation/run.py --workers 4`): `477 / 477 KILLED` (`0 SURVIVED`, `0 TIMEOUT`, `0 SKIPPED`, `0 ERROR`).
- `feat/v4-ultra` was branched directly on top of `aa5101c` while keeping `main` untouched at `b2e6146`.

---

## 3. Full `unittest` Suite (Outside Sandbox — Python 3.9 & Python 3.14)

- **Commands:**
  - `cd q1-research-os && python3 -m unittest discover -s tests` (`Python 3.14.6`, `134.731s`, exit `0`)
  - `cd q1-research-os && python3.9 -m unittest discover -s tests` (`Python 3.9.25`, `137.010s`, exit `0`)
- **Commit:** `5975cc0cbb94ed9b4e53c5467cafae760ff27006`
- **Result:** `Ran 545 tests — OK (expected failures=1)` on both oldest (`3.9.25`) and newest (`3.14.6`) supported Python versions.
- **Multi-OS CI Hardening Verified (`11fd863`, `020766a`, `5975cc0`):**
  - Diagnosed real GitHub Actions PR failures (`ci / test`, `release / test`, `ci / windows`) from live logs (`run 47868042441` & `47868042435`):
    - Normalized all ledger/manifest/diagnostic relative paths across `bin/` to canonical POSIX (`.as_posix()`), eliminating Windows `\` mismatches (`tracked_outputs`, `analysis_inputs`, `test_files`, `stage_figures`, `readable_texts`, `add_local_dataset`, `locator_candidates`, `relocate_stale_rows`, `cmd_provenance`, `cmd_hash`).
    - Fixed `bin/rosctl.py:cmd_retain_run` to resolve `root.resolve()` before `relative_to`, fixing Windows 8.3 short paths (`RUNNER~1` vs `runneradmin`) and macOS symlinks.
    - Added isolated `tempfile.TemporaryDirectory()` fallback in `bin/rosaccess.py:pdf_to_text` for Windows/MiKTeX `pdftotext` builds failing on binary stdin `"-"` pipes, and guarded `HTTPError.close()` when `fp is None` on Python 3.9.
    - Hardened `bin/roslatex.py:_resolve_project_figure` to reject POSIX-leading `/`, `\`, and Windows drive-relative (`C:foo`) paths across all OSes.
    - Added Python 3.9 `_stdlib_names()` fallback in `bin/rosscope.py` scanning `stdlib`, `platstdlib`, `lib-dynload`, and Windows `DLLs/` (`304`–`305` stdlib modules discovered), and prevented `C132` self-deadlock on OS-generated `submission/FINAL_REPORT.md` / `RENDER_REPORT.md` echoing local `uv`/`venv` interpreter paths.
    - Added explicit `encoding="utf-8", errors="replace"` to text subprocesses in `bin/` and `packaging/build.py`, and explicit `encoding="utf-8"` to all `251` text file I/O calls across `tests/*.py`.
    - Fixed headless Linux terminal pinning in `tests/test_v4_apps_http.py`, deterministic TeX-present/absent testing in `tests/test_v4_latex.py`, Windows hash-cache-off verification in `tests/test_v31_reader.py`, CRLF normalization in `tests/test_disciplines.py`, and POSIX-only `0o600` check in `tests/test_access.py`.
- **Key suites verified:**
  - `tests/test_v4_context_scope.py`: `C128` (`rosctl context`, missing summary, omitted file, fabricated quote, decoupled line ref, manifest deletion/truncation, macOS symlinked literature dedup + `../` traversal block), `C129` (unrequested boilerplate, orphan scripts, unused deps, boundary-matched exemptions, allowlist validation), `C131` (vacuous/tautology/empty/skipped tests, unseeded ML/CV, undeclared third-party imports), `C132` (`NaN`/`Inf`/`TODO`/`MOCK` outputs, leaked secrets & local home paths, unresolved `UNKNOWN — needs researcher` markers).
  - `tests/test_v4_language.py`: Stage 0 `writing_profile` (`PROPOSAL.md` + `rosctl writing-profile`), post-approval human-only lock & manifest hash logging, journal-change re-check trigger, `v3 -> v4` migration backfill, and `C130` EN/BN academic language lint (second-person `"you"`, single-author `"we"`, informal contractions, anthropomorphism, US/UK spelling mixing, causal overclaim on non-causal design, boosted verbs on weak evidence, reporting-verb stance upgrade vs `CLAIM_SUPPORT.csv`, Bangla সাধু/চলিত গুরুচণ্ডালী mixing, personal `"আমি দেখেছি"`, literary/newspaper idioms, non-rewriting `file:line` report).
  - `tests/test_skills.py`: All 6 `skills/*/SKILL.md` + 13 `skills/q1-pipeline/stages/*.md` verified against live `rosctl` parser commands/flags, live CSV columns, live control IDs (`C01`–`C132`, `H01`–`H30`), live stage names, weak-model structure (numbered steps, worked example, done-when, fail-stop), and byte-identical sync across `.claude/skills`, `.agents/skills`, `.agent/skills`.
  - `tests/test_v4_prompts.py` & `tests/test_v4_brains.py`: All 4 versioned `core/prompts/*.md` templates + deterministic 4-brain parity (`claude`, `codex`, `opencode`, `antigravity`).
  - `tests/test_docs.py`: Verifies every `rosctl` command/subcommand/check is documented, zero nonexistent commands appear in docs/skills, Bangla guide covers every stage/approval/human-only command, and every live count in `README.md` (`13` stages, `6` approvals, `150` errors, `162` controls, `132` auto, `30` human, `27` high-risk, `96` disciplines, `6` skills, `4` prompts, `552` mutants / `25` phases, `545` tests) matches live code and CSVs.
  - `tests/test_desktop.py`: Confirms `packaging/q1studio.spec` + `packaging/build.py:verify_bundle_parity` bundle all v4 data trees (`core/prompts/`, `core/*.csv`, `skills/`, `apps/`, `domains/`, `templates/`) and `apps/studio/index.html` / `guide.json` expose all 13 stages and v4 commands.
  - `tests/test_mutation_harness.py`: `4/4` PASS — every one of the 552 mutant targets across all 25 phases occurs **exactly once** in its target file (`0` missing, `0` ambiguous).
  - Real loopback `127.0.0.1` HTTP tests (`test_apps`, `test_studio`, `test_v4_apps_http`): `40/40` PASS.
  - Single documented `expectedFailure` (`tests/test_adversarial.py:164`): intentionally documents the honest boundary where semantic distortion of a real verbatim quote requires human judgment (`H05`, `H10`).

---

## 4. Full 25-Phase Mutation Suite (`TIMEOUT` = Failure)

- **Full 25-phase sweep (`273ce5f`):** `cd q1-research-os && python3 tests/mutation/run.py --workers 4` (`31m48s`) — `550/552 KILLED`, `0 TIMEOUT`, `0 SKIPPED`, `0 ERROR`; caught exactly **2** surviving mutants:
  1. `p8` M4 (`README.md:402` prose word `"removes"` shadowed mutated subcommand `remove -> drop`) — fixed in `7657c03` (`"removes"` -> `"drops"`).
  2. `v3.2` M18 (`core/prompts/resume_checkpoint.md` line 11 deletion shadowed by line 30 mentioning `rosctl gate`) — fixed in `68b6f92` (added `"rosctl next"` assertion in `tests/test_v32_manuscript.py:193`).
- **Targeted re-verification after Multi-OS hardening (`11fd863` + `020766a` + `5975cc0`):**
  - `p0` (`20/20`), `p5` (`35/35`), `p10` (`51/51`, incl. updated `p10 M49`), `p13` (`70/70`) verified `100% KILLED` on `11fd863`; `v4_human_latex` (`10/10`) verified on `020766a`; `p11` (`25/25`) and `v4_context_scope` (`13/13`) verified `38/38 KILLED` on `5975cc0` (`0 SURVIVED`, `0 TIMEOUT`, `0 SKIPPED`, `0 ERROR`).

| Phase | Total | KILLED | SURVIVED | TIMEOUT | SKIPPED | ERROR | Verified Commit |
|---|---:|---:|---:|---:|---:|---:|---|
| `v1.5` | 19 | 19 | 0 | 0 | 0 | 0 | `273ce5f` |
| `v1.6` | 37 | 37 | 0 | 0 | 0 | 0 | `273ce5f` |
| `p0` | 20 | 20 | 0 | 0 | 0 | 0 | `273ce5f` |
| `p1a` | 21 | 21 | 0 | 0 | 0 | 0 | `273ce5f` |
| `p1b` | 21 | 21 | 0 | 0 | 0 | 0 | `273ce5f` |
| `p2` | 21 | 21 | 0 | 0 | 0 | 0 | `273ce5f` |
| `p3` | 24 | 24 | 0 | 0 | 0 | 0 | `273ce5f` |
| `p4` | 16 | 16 | 0 | 0 | 0 | 0 | `273ce5f` |
| `p5` | 35 | 35 | 0 | 0 | 0 | 0 | `273ce5f` |
| `p6` | 31 | 31 | 0 | 0 | 0 | 0 | `273ce5f` |
| `p7` | 24 | 24 | 0 | 0 | 0 | 0 | `273ce5f` |
| `p8` | 18 | 18 | 0 | 0 | 0 | 0 | `68b6f92` |
| `p9` | 23 | 23 | 0 | 0 | 0 | 0 | `273ce5f` |
| `p11` | 25 | 25 | 0 | 0 | 0 | 0 | `273ce5f` |
| `p13` | 70 | 70 | 0 | 0 | 0 | 0 | `273ce5f` |
| `p10` | 51 | 51 | 0 | 0 | 0 | 0 | `273ce5f` |
| `v3.2` | 21 | 21 | 0 | 0 | 0 | 0 | `68b6f92` |
| `v1.0_v1.4` *(v4 Part 1)* | 7 | 7 | 0 | 0 | 0 | 0 | `273ce5f` |
| `studio_apps` *(v4 Part 1)* | 6 | 6 | 0 | 0 | 0 | 0 | `273ce5f` |
| `desktop` *(v4 Part 1)* | 3 | 3 | 0 | 0 | 0 | 0 | `273ce5f` |
| `v4_gates` *(v4 Part 1)* | 18 | 18 | 0 | 0 | 0 | 0 | `273ce5f` |
| `v4_hermes` *(v4 Part 1)* | 6 | 6 | 0 | 0 | 0 | 0 | `273ce5f` |
| `v4_human_latex` *(v4 Part 1)* | 10 | 10 | 0 | 0 | 0 | 0 | `273ce5f` |
| `v4_context_scope` *(v4 Part 2)* | 13 | 13 | 0 | 0 | 0 | 0 | `68b6f92` |
| `v4_language` *(v4 Part 2)* | 12 | 12 | 0 | 0 | 0 | 0 | `68b6f92` |
| **TOTAL (25 phases)** | **552** | **552 (100.0%)** | **0** | **0** | **0** | **0** | **`273ce5f` + `68b6f92`** |

---

## 5. Failure-Mode Expansion Summary (`136 -> 150`) & Prompt Evaluation

- **Before Part 2:** `136` error types (`E1`–`E136`, `35` low / `71` medium / `30` high residual risk), `157` controls (`127` auto + `30` human).
- **After Part 2 (`docs/v4/NEW_FAILURE_MODES.md`):**
  - **`+14` confirmed new failure modes (`E137`–`E150`)** backed by 6 live weak-brain red-team probes + 6 verified primary arXiv papers (accessed `2026-12-07`), all `14` enforced by new fail-closed automated gates **`C128`–`C132`** (`162` controls total: `132` auto + `30` human).
  - **Residual risk distribution (`150` rows):** `46` low, `77` medium, `27` high (3 previously `high` rows strengthened by `C130`/`C132`; `27` semantic/scientific judgment rows honestly remain `high` residual risk and require human review `H01`–`H30`).
  - **`6` candidate failure modes explicitly rejected** (already blocked fail-closed by existing gates `C124`, `C39/C60/C61`, `C49`, `C69`, `C33/C34`, or lacking empirical evidence).
- **Deterministic prompt evaluation (`docs/v4/PROMPT_EVAL.md`):** On a fresh temp copy of `examples/agriculture-rice-yield-transfer/`, the Strong transcript following `core/prompts/stage_task.md` v4.0.0 recorded **0 blockers**, while the Deliberately Weak transcript recorded **29 distinct blockers** across `C128` (12), `C129` (4), `C131` (4), `C132` (4), and `C130` (5).

---

## 6. Real Official Publisher Archive Verification (Temp Workspace)

Tested `roslatex.install_template()` and `roslatex.verify_template_source()` against the researcher's real official publisher archives in an isolated temp directory:
- `elsarticle.zip` (Elsevier CTAN package): extracted 6 assets (`.cls`, `.bst`), logged SHA-256 hashes in `submission/TEMPLATE_SOURCE.csv`.
- `paper-write-1.0.0.tar.gz` (`IEEEtran.cls`): extracted `IEEEtran.cls` (7 registered assets total).
- `verify_template_source(tmp_proj).ok == True` (0 blockers), and tampering any byte immediately triggered `SHA-256 mismatch [C127]`.

---

## 7. Independent Adversarial Code Review Audit Trail (`scholar-code-reviewer`)

1. **Part 1 (3 rounds: `6752385` -> `55aff6d` -> `6855832`):** 20 initial findings + 7 follow-up items closed -> **`APPROVE` (0 CRITICAL, 0 HIGH)**.
2. **Part 2 Round 1 (`9c9bcb7..2c774ff`):** Independent `scholar-code-reviewer` flagged 15 findings (2 CRITICAL, 6 HIGH, 5 MEDIUM, 2 LOW) across `bin/roscontext.py`, `bin/rosscope.py`, `bin/roslang.py`, `bin/rosctl.py`, `bin/rosprompts.py`, `bin/rosstudio.py`, `bin/roshuman.py`, and `packaging/build.py`. All 15 were remediated and regression-tested in commit `273ce5f`.
3. **Part 2 Round 2 (`273ce5f` -> `7657c03`):** Independent reviewer confirmed all 15 original findings FIXED and flagged 1 new HIGH symlink path-resolution regression in `bin/roscontext.py` + 1 LOW allowlist list-type guard in `bin/rosscope.py`. Both were fixed and regression-tested in `7657c03`; reviewer issued final verdict **`APPROVE — ZERO CRITICAL and ZERO HIGH issues remain`**.

---

## 8. Public-Repo Hygiene & Safety Invariants Verified

- `git rev-parse main` remains untouched at `b2e6146ad6244ee337fb6202fb5f418580cb2296`.
- `pilot-cv-transfer/` was inspected strictly read-only and remains completely untouched (`Nov 14 21:38`).
- Automated scan of `git diff main..68b6f92` confirmed **0** personal home directory paths, **0** personal emails, **0** private keys, and **0** real API tokens (only 2 synthetic dummy `1234567890abcdef` test fixtures in `tests/test_v4_context_scope.py` and `tests/test_v4_hermes_learning.py`).
- No branch merge, journal submission, or automated human approval was performed.

---

## 9. Honest List of Unverified Items (Host Environment Limits) & Exact Commands to Run

Every item below could **not** be executed live on this machine because the corresponding third-party runtime or OS is not installed here. None were faked or simulated:

1. **Live external AI brain CLI sessions (`claude`, `codex`, `opencode`, `agy` not installed on this host):**
   - Verified via deterministic recorded transcripts (`docs/v4/PROMPT_EVAL.md`, `tests/test_v4_brains.py`) driving live `rosctl` gates, shim path resolution, and 3-directory skill parity.
   - To verify live multi-turn compliance with any installed brain CLI inside a temp project:
     ```bash
     rosctl context intake
     rosctl studio --project /tmp/test-study
     ```
2. **Live LaTeX compilation (`pdflatex` / `xelatex` / `lualatex` / `latexmk` / `bibtex` / `biber` / `tectonic` not installed on this host):**
   - Verified via unit tests: Markdown->LaTeX conversion, official template SHA-256 verification, Aries EM 2025 compliance checks, strict `.log` parser (`parse_latex_log`), and honest exit-code-`2` refusal when TeX is absent.
   - To verify live PDF compilation after installing TeX Live / MacTeX:
     ```bash
     rosctl template fetch elsarticle --from /path/to/elsarticle.zip
     rosctl export-latex --template elsarticle --compile
     ```
3. **Live Chromium Playwright browser E2E (`playwright` not installed on this host):**
   - Verified via real loopback HTTP requests (`tests/test_v4_apps_http.py`, `40/40` PASS) and `node --check apps/studio/studio.js`.
   - To run locally:
     ```bash
     cd q1-research-os && npx --yes playwright test tests/e2e/playwright_studio.spec.mjs
     ```
4. **Live LibreOffice DOCX->PDF conversion (`soffice` not installed on this host):**
   - Verified via `pandoc` DOCX generation + namespace-preserving `roslatex.polish_docx()` XML checks; `rosctl doctor` reports `soffice missing (optional)`.
5. **Native Windows/Linux runtimes & PyInstaller desktop executables (macOS host only):**
   - Verified locally via `packaging/build.py:verify_bundle_parity` and `tests/test_desktop.py`; multi-OS `unittest` (`ubuntu-latest`, `macos-latest`, `windows-latest`) and desktop installer builds run on GitHub Actions upon PR or release tag (`.github/workflows/ci.yml`, `.github/workflows/release.yml`).
