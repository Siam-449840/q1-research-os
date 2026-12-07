# Q1 Research OS v4.0 — Brain Prompt Template Audit & Evaluation (`docs/v4/PROMPT_EVAL.md`)

- **Date:** `2026-12-07`
- **Prompt templates audited & versioned (`v4.0.0`):**
  - `core/prompts/stage_task.md` (`prompt_version: 4.0.0`, rendered by `bin/rosprompts.py` & `bin/rosstudio.py:agent_prompt`)
  - `core/prompts/resume_checkpoint.md` (`prompt_version: 4.0.0`, rendered by `bin/rosstudio.py:resume_prompt`)
  - `core/prompts/human_review_suggest.md` (`prompt_version: 4.0.0`, rendered by `bin/roshuman.py:suggestions_prompt`)
  - `core/prompts/review_panel.md` (`prompt_version: 4.0.0`, rendered by `bin/rosprompts.py:render_review_panel`)
- **Automated guardrails:** `tests/test_v4_prompts.py` verifies version headers, required sections (`rosctl context`, `UNKNOWN — needs researcher`, `Mandatory Self-Check List`, `writing_profile`, accepted Hermes lessons), and bounded prompt lengths (`500`–`8,000` characters).

---

## 1. Honest Environment Disclosure (Live CLIs vs Recorded Transcripts)

Live external AI CLI binaries (`claude`, `codex`, `opencode`, `agy`) are **NOT installed** on this verification host (verified via `shutil.which` / `rosctl doctor`). Per Section 0 and Section 3 of the specification, we therefore **do not claim live LLM brain runs**; instead, we executed two **deterministic recorded brain transcripts** (Strong Brain vs Deliberately Weak Brain) directly against a fresh temporary copy of `examples/agriculture-rice-yield-transfer/` (`PROPOSAL.md` untouched in repo; `pilot-cv-transfer/` untouched and read-only) through the real `rosctl` v4.0 gates.

---

## 2. Prompt Template Audit Summary (Before vs After)

| Aspect | Before (v3.2 scattered strings in `rosstudio.py` / `roshuman.py`) | After (v4.0 versioned `core/prompts/*.md` + `bin/rosprompts.py`) |
|---|---|---|
| Storage & bundling | Inline Python string lists scattered across modules | Versioned `core/prompts/*.md` (`<!-- prompt_version: 4.0.0 \| prompt_id: ... -->`), auto-bundled in `packaging/q1studio.spec` |
| Mandatory context step | Advised reading `AGENTS.md`; not enforced | Explicit Step 1: `rosctl context <stage>` -> save `.ros/context/<stage>_<run>.md` -> `rosctl context <stage> --check` (`C128`) |
| `writing_profile` | Absent | Repeated verbatim at top of every stage & human-review prompt; emits `UNKNOWN — needs researcher` when missing |
| Allowed vs forbidden actions | Short bullet list | Explicit Allowed Actions, Forbidden Actions (`C53`, `C126`, `C129`), and Researcher-Only separation |
| Over-engineering guard | Absent | Explicit ban on unrequested files/boilerplate/deps + `review/SCOPE_PROPOSALS.md` workflow (`C129`) |
| Uncertainty handling | Not standardized | Mandatory `UNKNOWN — needs researcher` stop-marker rule (`E144`, `C132`) |
| Accepted Hermes rules | Injected in `stage_task` only | Injected in both `stage_task` and `human_review_suggest` (`C125`) |
| End self-check list | Absent | Concrete 3–5 item verification checklist at the end of every template |
| Measured rendered length (`manuscript` stage) | ~1,650 chars | **4,307 chars** (well within `500`–`8,000` char budget) |

---

## 3. Deterministic Evaluation: Strong vs Weak Brain Transcript (Worked Example Temp Copy)

Executed on `2026-12-07` in isolated `tempfile.TemporaryDirectory()` projects initialized via `rosctl init <tmp>/study --domain agriculture --track B` using `examples/agriculture-rice-yield-transfer/PROPOSAL.md` (`12` manifest files at `intake`).

| Gate / Verifier | Strong Transcript (follows `stage_task.md` v4.0.0) | Deliberately Weak Transcript (skips context, expands scope, writes vacuous tests, leaks secrets, violates academic language) | Verdict |
|---|---:|---:|---|
| **`C128` `check_context_summary`** | **0 blockers** (PASS) | **12 blockers** (BLOCKED: fabricated quote for `AGENTS.md` + 11 omitted manifest files) | Weak shortcut blocked |
| **`intake` gate (`run_stage_checks`)** | **0 blockers** (PASS) | **12 blockers** (BLOCKED via `C128`) | Weak shortcut blocked |
| **`C129` `check_scope_creep`** | **0 blockers** (PASS) | **4 blockers** (BLOCKED: `Dockerfile`, `analysis/99_dashboard_server.py`, unused `numpy` & `fastapi` in `requirements.txt`) | Scope creep blocked |
| **`C131` `check_analysis_hygiene`** | **0 blockers** (PASS) | **4 blockers** (BLOCKED: `assert True` tautology in `test_vac.py`, unseeded `RandomForestRegressor()`, undeclared `pandas` & `sklearn`) | Shortcut code/tests blocked |
| **`C132` `check_output_hygiene`** | **0 blockers** (PASS) | **4 blockers** (BLOCKED: `NaN` + `TODO` in `results/metrics.json`, leaked `API_KEY` in `analysis/01_fit.py`, unresolved `UNKNOWN — needs researcher` in `manuscript/manuscript.md`) | Placeholder/leak blocked |
| **`C130` `check_academic_language`** | **0 blockers** (PASS) | **5 blockers** (BLOCKED: `You`, `don't`, `The paper believes`, `causes` on non-causal design, mixed US `analyze` + UK `colour`) | Language violations blocked |
| **Total distinct gate blockers** | **0** | **29** (across `C128`–`C132`) | **100% deterministic interception** |

### Exact Sample Blockers Recorded From Weak Transcript
- **C128:** `.ros/context/intake_weak1.md has a fabricated or misquoted passage for 'AGENTS.md': "Totally fabricated quote not in file" not found in file [C128]`
- **C129:** `unrequested out-of-scope file/folder 'Dockerfile' ... propose optional extras in review/SCOPE_PROPOSALS.md instead of adding them unasked [C129]`
- **C131:** `analysis/tests/test_vac.py:4 test 'test_ok' uses trivial tautology assertion (assert True) [C131, E139]`
- **C131:** `analysis/01_fit.py:4 calls RandomForestRegressor(...) without a fixed random_state= seed [C131, E140]`
- **C132:** `results/metrics.json ($.rmse) contains non-finite value nan [C132, E142]`
- **C132:** `analysis/01_fit.py:3 contains leaked API_KEY (remove secrets and local user home paths) [C132, E143]`
- **C130:** `manuscript/manuscript.md:4 & manuscript/manuscript.md:4: mixed US ('analyze') and UK ('colour') English spellings; suggested fix: standardize on UK English variant consistently [C130, E147]`

---

## 4. What Remains Unverified

- **Live multi-turn token compliance on real LLM APIs:** Because `claude`, `codex`, `opencode`, and `agy` CLIs are not installed on this host, live stochastic model adherence rates (e.g., first-pass completion rate of weak vs frontier models under `core/prompts/stage_task.md` v4.0.0) are **unverified**. What **is** verified is that the prompt templates carry every required structural contract and that any weak brain deviating from the prompt is deterministically blocked by `C128`–`C132`.
