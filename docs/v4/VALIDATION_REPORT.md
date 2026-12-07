# Q1 Research OS v4.0 "Ultra" — Validation Report (`docs/v4/VALIDATION_REPORT.md`)

- **Date:** `2026-12-07`
- **Repository:** `q1-research-os` (`Siam-449840/q1-research-os`)
- **Untouched `main` baseline:** `b2e6146ad6244ee337fb6202fb5f418580cb2296` (v3.2.0 + desktop release)
- **Validated implementation commit on `feat/v4-ultra`:** `e13da029fdcd64b6990fb84a9ae9df12ba8820df` (v4.0.0, `STATE_VERSION = 3`)
- **Host environment:** macOS, `Python 3.14.6`, `git`, `uv`, `pandoc`, `pdftoppm`, `node v22.23.4`

---

## 1. Executive Summary of Verified Metrics

| Verification Dimension | Baseline (`main` `b2e6146`) | Hardened Audit (`aa5101c`) | v4.0 Ultra (`e13da02`) | Outcome |
|---|---:|---:|---:|---|
| **Full `unittest` suite (outside sandbox)** | 464 | 496 | **526** (`6855832` + `test_desktop` on `e13da02`) | **526/526 PASS** (`0 FAIL`, `0 ERROR`, `1 expectedFailure`) |
| **Loopback HTTP app tests** | 6 sandbox-blocked | 6 verified outside sandbox | **40/40 PASS** (`test_apps`, `test_studio`, `test_v4_apps_http`) | **100% PASS** |
| **Mutation phases / total mutants** | 17 / 477 | 17 / 477 | **23 / 527** (+6 phases, +50 mutants) | **527 / 527 KILLED (100.0%)** |
| **Mutation `SURVIVED` / `TIMEOUT` / `SKIPPED` / `ERROR`** | — | 0 / 0 / 0 / 0 | **0 / 0 / 0 / 0** (`TIMEOUT` = failure) | **100% KILLED** |
| **Pipeline stages / controls / error types** | 12 / 148 / 136 | 12 / 148 / 136 | **13 / 157 / 136** (`human_review`, `C120–C127`, `H30`) | **Registry & docs verified** |
| **Weak-brain red-team suite (`test_v4_redteam.py`)** | — | — | **10/10 suites PASS** | **100% blocked** |
| **Independent `scholar-code-reviewer` audit** | — | 31/31 closed | **Round 1 (20 findings) + Round 2 (7 areas) -> Round 3: APPROVE** | **0 CRITICAL, 0 HIGH** |
| **`rosctl doctor`** | 10/11 OK | 10/11 OK | **10/11 OK** (`soffice` optional missing) | **Clean** |
| **`rosctl lint-proposal` (worked example)** | 100/100 PASS | 100/100 PASS | **100/100 PASS** (0 blockers, 0 warnings) | **Clean** |
| **`node --check apps/studio/studio.js`** | — | — | **Syntax OK** (`node v22.23.4`) | **Clean** |

---

## 2. Phase A Re-Verification (`main..audit/v3.2-comprehensive-hardening`)

Before building v4.0, all commits on `audit/v3.2-comprehensive-hardening` (`3be5c28`, `f5812d9`, `aa5101c`) were diffed against `main` (`b2e6146`) and re-verified outside the sandbox:
- Full `unittest` suite outside the sandbox: `496/496` PASS (0 failures, 0 errors, including all 6 previously sandbox-blocked loopback socket tests, plus 1 documented `expectedFailure` at `tests/test_adversarial.py:164`).
- Full 17-phase mutation suite outside the sandbox (`python3 tests/mutation/run.py --workers 4`): `477 / 477 KILLED` (`0 SURVIVED`, `0 TIMEOUT`, `0 SKIPPED`, `0 ERROR`).
- `feat/v4-ultra` was branched directly on top of the verified commit `aa5101c` while keeping `main` untouched at `b2e6146`.

---

## 3. Full `unittest` Suite (Outside Sandbox)

- **Command:** `cd q1-research-os && python3 -m unittest discover -s tests -v`
- **Commit:** `6855832` (exact runtime: `231.253s`, exit code `0`; plus `tests/test_desktop.py` updated in `e13da02` and re-verified via both `test_desktop` and the `desktop` mutation phase)
- **Result:** `Ran 526 tests in 231.253s — OK (expected failures=1)`
- **Notes:**
  - Zero failures, zero errors; all real `127.0.0.1` loopback HTTP server tests (`test_apps`, `test_studio`, `test_v4_apps_http`) ran and passed.
  - The single documented `expectedFailure` (`tests/test_adversarial.py:164`) intentionally records the honest software boundary where a semantically misstated claim with a real verbatim quote requires human judgment (`H05`, `H10`).
  - `tests/test_mutation_harness.py` passed `4/4`, confirming every one of the 527 mutant targets across all 23 phases occurs **exactly once** in its target file (0 missing, 0 ambiguous).

---

## 4. Full 23-Phase Mutation Suite (Outside Sandbox, `TIMEOUT` = Failure)

- **Command:** `cd q1-research-os && python3 tests/mutation/run.py --workers 4`
- **Commit:** `e13da029fdcd64b6990fb84a9ae9df12ba8820df`
- **Duration:** `23m18s` — **Exit code: `0`**
- **Policy change in v4.0:** `tests/mutation/run.py` now includes `"TIMEOUT"` in `BAD = ("SURVIVED", "TIMEOUT", "SKIPPED", "ERROR")`, so hung mutants fail the suite instead of slipping through silently. (This immediately caught a real blocking wait in `tests/test_desktop.py` under `desktop` M3, fixed in `e13da02`.)

| Phase | Total | KILLED | SURVIVED | TIMEOUT | SKIPPED | ERROR |
|---|---:|---:|---:|---:|---:|---:|
| `v1.5` | 19 | 19 | 0 | 0 | 0 | 0 |
| `v1.6` | 37 | 37 | 0 | 0 | 0 | 0 |
| `p0` | 20 | 20 | 0 | 0 | 0 | 0 |
| `p1a` | 21 | 21 | 0 | 0 | 0 | 0 |
| `p1b` | 21 | 21 | 0 | 0 | 0 | 0 |
| `p2` | 21 | 21 | 0 | 0 | 0 | 0 |
| `p3` | 24 | 24 | 0 | 0 | 0 | 0 |
| `p4` | 16 | 16 | 0 | 0 | 0 | 0 |
| `p5` | 35 | 35 | 0 | 0 | 0 | 0 |
| `p6` | 31 | 31 | 0 | 0 | 0 | 0 |
| `p7` | 24 | 24 | 0 | 0 | 0 | 0 |
| `p8` | 18 | 18 | 0 | 0 | 0 | 0 |
| `p9` | 23 | 23 | 0 | 0 | 0 | 0 |
| `p11` | 25 | 25 | 0 | 0 | 0 | 0 |
| `p13` | 70 | 70 | 0 | 0 | 0 | 0 |
| `p10` | 51 | 51 | 0 | 0 | 0 | 0 |
| `v3.2` | 21 | 21 | 0 | 0 | 0 | 0 |
| `v1.0_v1.4` *(new in v4)* | 7 | 7 | 0 | 0 | 0 | 0 |
| `studio_apps` *(new in v4)* | 6 | 6 | 0 | 0 | 0 | 0 |
| `desktop` *(new in v4)* | 3 | 3 | 0 | 0 | 0 | 0 |
| `v4_gates` *(new in v4)* | 18 | 18 | 0 | 0 | 0 | 0 |
| `v4_hermes` *(new in v4)* | 6 | 6 | 0 | 0 | 0 | 0 |
| `v4_human_latex` *(new in v4)* | 10 | 10 | 0 | 0 | 0 | 0 |
| **TOTAL (23 phases)** | **527** | **527 (100.0%)** | **0** | **0** | **0** | **0** |

---

## 5. Weak-Brain Red-Team & Publisher Template Verification

### 5.1 Weak-Brain Red-Team Suite (`tests/test_v4_redteam.py` — 10/10 PASS)
Simulates a small/weak AI model trying to bypass quality controls:
1. Fabricated numeric claim not in `NUMBER_PROVENANCE.csv` -> blocked (`C39`).
2. Fake/unverified BibTeX reference & missing DOI/URL -> blocked (`C07`, `C124`).
3. Duplicated prose caption (`**Figure 1.**`), baked SVG caption, & thin non-standalone caption -> blocked (`C120`).
4. Naive `np.mean(boot <= 0)` bootstrap p-value & impossible Holm bound (`< 1/2000` with `m = 2`) -> blocked (`C122`).
5. Vacuous size-matched CV control & unguarded dict-comprehension join (including second unguarded join after a guarded first join) -> blocked (`C122`, `C123`).
6. AI-session attempts to approve, sign off `human_review`, reset baseline, or accept/reject/rollback/pin Hermes rules -> refused (`exit 3`, `approval_refusal`).
7. Self-sabotaging AI wording ("written by AI", AI co-authorship) & false blanket AI denial contradicting `AI_USAGE_LOG.csv` -> blocked (`C43`, `C117`), while truthful task-scoped clarifications ("no generative AI was used to generate figures", "we did not use generative AI for data analysis") pass cleanly.
8. Invented LaTeX look-alike `.cls` file, unregistered `\documentclass`, `.latexmkrc` RCE, `\write18`, path traversal, `.tif` graphics, stale `manuscript.log`, & Aries EM 2025 violations -> blocked (`C127`).
9. AI edit markers, logged direct AI edits, forged `HUMAN_REVIEW_ROUNDS.csv`, forged `.ros/hermes_rules_pin.json`, & post-sign-off manuscript tampering -> blocked (`C125`, `C126`).
10. Code-review hardening regression guards (`_tex_escape` single-pass backslash, ReDoS lookaround/backreference AST rejection, `<g transform="translate(...)">` SVG overlap detection, `polish_docx` namespace preservation, `cmd_fetch_text` non-regression, `pin_project_rules` when `current_stage == "DONE"`).

### 5.2 Real Official Publisher Archive Verification (Temp Workspace)
Tested `roslatex.install_template()` and `roslatex.verify_template_source()` against the researcher's real official publisher archives in an isolated temp directory:
- `elsarticle.zip` (Elsevier CTAN package): extracted 6 assets (`.cls`, `.bst`), logged SHA-256 hashes in `submission/TEMPLATE_SOURCE.csv`.
- `paper-write-1.0.0.tar.gz` (`IEEEtran.cls`): extracted `IEEEtran.cls` (7 registered assets total).
- `verify_template_source(tmp_proj).ok == True` (0 blockers), and tampering any byte immediately triggered `SHA-256 mismatch [C127]`.

---

## 6. Independent Adversarial Code Review Audit Trail (`scholar-code-reviewer`)

1. **Round 1 (`main..6752385`):** Independent `scholar-code-reviewer` flagged 20 issues (5 CRITICAL, 8 HIGH, 7 MEDIUM). All 20 were remediated and regression-tested in commit `55aff6d`.
2. **Round 2 (`6752385..55aff6d`):** Independent follow-up review confirmed 12/20 fully fixed and identified 2 new HIGH regressions (`cmd_fetch_text` output snapshot mismatch; `_tex_escape` backslash double-escaping) plus 5 partial HIGH/MEDIUM gaps (cryptographic `pin_sha` verification, forged `HUMAN_REVIEW_ROUNDS.csv` without manifest entry, ReDoS lookarounds/backreferences, C120–C127 fail-open edge cases, `AI_DENIAL_RE` data-analysis false positive). All were fixed in commit `6855832`.
3. **Round 3 (`55aff6d..6855832`):** Independent final verification returned **`APPROVE — ZERO CRITICAL and ZERO HIGH issues remain`** (3 optional non-blocking defense-in-depth notes documented for future work: Python 3.11+ `ATOMIC_GROUP`/`POSSESSIVE_REPEAT` regex opcodes, `xelatex`-only host detection in `check_latex_submission`, and pinning `pywebview`/GitHub Action SHAs in `release.yml`).

---

## 7. Public-Repo Hygiene & Safety Invariants Verified

- `git rev-parse main` remains untouched at `b2e6146ad6244ee337fb6202fb5f418580cb2296`.
- `pilot-cv-transfer/` was inspected strictly read-only and remains completely untouched (no files modified or committed).
- Automated regex scan over `git diff main..HEAD` confirmed **0** personal home directory paths, **0** personal emails, and **0** API keys or private keys in committed files (1 local workspace path found in `docs/audit_2026-12-07/COMPREHENSIVE_AUDIT.md:6` was scrubbed prior to final commit).
- No `git push`, branch merge, journal submission, or automated human approval was performed.

---

## 8. Honest List of Unverified Items (Host Environment Limits) & Exact Commands to Run

Every item below could **not** be executed live on this machine because the corresponding third-party runtime or OS is not installed here. None were faked or simulated:

1. **Live LaTeX compilation (`pdflatex` / `xelatex` / `lualatex` / `latexmk` / `bibtex` / `biber` / `tectonic` not installed on this host):**
   - Verified via unit tests: Markdown->LaTeX conversion, official template SHA-256 verification, Aries EM 2025 compliance checks, strict `.log` parser (`parse_latex_log`), and honest exit-code-`2` refusal when TeX is absent.
   - To verify live PDF compilation after installing TeX Live / MacTeX (`brew install --cask mactex-no-gui` or `brew install --cask basictex`):
     ```bash
     rosctl template fetch elsarticle --from /path/to/elsarticle.zip
     rosctl export-latex --template elsarticle --compile
     ```
2. **Live Chromium Playwright browser E2E (`playwright` not installed on this host):**
   - Verified via real loopback HTTP requests (`tests/test_v4_apps_http.py`, `40/40` PASS) and `node --check apps/studio/studio.js`.
   - To run the browser E2E spec locally:
     ```bash
     cd q1-research-os && npx --yes playwright test tests/e2e/playwright_studio.spec.mjs
     ```
3. **Live LibreOffice DOCX->PDF conversion (`soffice` not installed on this host):**
   - Verified via `pandoc` DOCX generation + namespace-preserving `roslatex.polish_docx()` XML checks; `rosctl doctor` reports `soffice missing (optional)`.
   - To verify locally: install LibreOffice (`brew install --cask libreoffice`) and run `rosctl render`, or export PDF from Word and run `rosctl render --pdf <file.pdf>`.
4. **Native Windows and Linux runtime/desktop packaging builds:**
   - Verified locally on macOS (`Python 3.14.6`); Windows (`windows-latest`) and Linux (`ubuntu-latest`/`ubuntu-22.04`) full `unittest` and desktop build matrices are configured in `.github/workflows/ci.yml` and `.github/workflows/release.yml` to run on GitHub Actions upon PR or release tag.
