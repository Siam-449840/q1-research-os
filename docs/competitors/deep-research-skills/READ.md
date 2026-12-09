# Competitor Audit: `deep-research-skills`

- **Repository URL:** `https://github.com/Weizhena/deep-research-skills`
- **Audited Commit SHA:** `6ce38f60e3f8b22502c29873f96503a4e0c5addb`
- **Commit Date:** `2026-08-23`
- **Exact Licence:** **MIT License** — `Copyright (c) 2026 Lan Zheng` (`LICENSE:1-21`).
- **Audit Scope & Security Posture:** Static inspection via `read_file` only; zero scripts or tests were executed. All 43 non-binary files were read in full; 1 binary image (`workflow.png`) was skipped and noted below.

---

## 1. File Inventory (Every File Read)

### 1.1 Non-Binary Files Read (43 files)

| path | lines | one-line takeaway |
|---|---:|---|
| `LICENSE` | 21 | MIT License (`Copyright (c) 2026 Lan Zheng`). |
| `README.md` | 170 | English guide explaining the RhinoInsight-inspired 3-phase workflow (`/research`, `/research-deep`, `/research-report`) and install steps for Claude Code, OpenCode, and Codex. |
| `README.zh.md` | 175 | Simplified Chinese mirror of `README.md` (verified faithful translation with minor Codex natural-language example). |
| `agents/web-search-agent.md` | 127 | Claude Code `opus` web-research subagent enforcing `date +%Y-%m-%d`, 5–10 query variations, and mandatory strategy-module loading from `~/.claude/agents/web-search-modules/`. |
| `agents/web-search-opencode.md` | 137 | OpenCode subagent port (`openai/gpt-5.4`, `temperature: 0.4`, `write: false`, `edit: false`, `bash: true`, `web_search: true`, `web_fetch: true`) loading modules from `~/.config/opencode/agents/web-search-modules/`. |
| `agents/web-search-modules/academic-papers.md` | 28 | Prose search strategy module listing 8 academic sites (Google Scholar, arXiv, HF Papers, bioRxiv, ResearchGate, Semantic Scholar, ACM DL, IEEE Xplore) and query tips (mixed ZH/EN). |
| `agents/web-search-modules/chinese-tech.md` | 20 | Prose strategy module for 9 Chinese developer platforms (CSDN, Juejin, SegmentFault, Zhihu, Cnblogs, OSChina, V2EX, Tencent/Alibaba Cloud) with bilingual query rules. |
| `agents/web-search-modules/general-web.md` | 27 | Prose strategy module for Reddit, official docs, blogs, HN, Dev.to, Medium, Discord, and X/Twitter comparative research. |
| `agents/web-search-modules/github-debug.md` | 18 | Prose strategy module for GitHub Issues debugging (exact error strings, open/closed issues, PRs, version specificity). |
| `agents/web-search-modules/stackoverflow.md` | 9 | Minimal prose strategy module naming Stack Overflow, Stack Exchange, and technical forums. |
| `agents-codex/web-researcher.toml` | 130 | Codex subagent config (`gpt-5.4`, `model_reasoning_effort = "high"`, `sandbox_mode = "read-only"`, `web_search = "live"`, `"DONT USE ANY SKILLS"`) loading modules from `~/.codex/agents/web-search-modules/`. |
| `agents-codex/web-search-modules/academic-papers.md` | 28 | Verbatim duplicate of `agents/web-search-modules/academic-papers.md` (no trailing newline). |
| `agents-codex/web-search-modules/chinese-tech.md` | 20 | Verbatim duplicate of `agents/web-search-modules/chinese-tech.md`. |
| `agents-codex/web-search-modules/general-web.md` | 27 | Verbatim duplicate of `agents/web-search-modules/general-web.md`. |
| `agents-codex/web-search-modules/github-debug.md` | 18 | Verbatim duplicate of `agents/web-search-modules/github-debug.md`. |
| `agents-codex/web-search-modules/stackoverflow.md` | 9 | Verbatim duplicate of `agents/web-search-modules/stackoverflow.md`. |
| `scripts/install-codex.sh` | 42 | Bash + embedded Python regex updater that writes `[features]`, `[agents.web_researcher]`, and top-level `suppress_unstable_features_warning = true` to `~/.codex/config.toml`. |
| `skills/research-en/research/SKILL.md` | 145 | Claude/OpenCode EN Phase 1 skill: model-knowledge draft -> user confirm -> time-ranged web search supplement -> merge -> emit `{topic_slug}/outline.yaml` & `fields.yaml`. |
| `skills/research-en/research/validate_json.py` | 198 | Strict single-schema (`fields: {<category>: [{name, ...}]}`) JSON key-coverage validator supporting flat & nested JSON via hardcoded `CATEGORY_MAPPING`. |
| `skills/research-en/research-add-fields/SKILL.md` | 32 | Claude/OpenCode EN skill to append new field definitions (user input or web search) in-place to `*/fields.yaml`. |
| `skills/research-en/research-add-items/SKILL.md` | 30 | Claude/OpenCode EN skill to append deduplicated items (user input and/or web search) in-place to `*/outline.yaml`. |
| `skills/research-en/research-deep/SKILL.md` | 100 | Claude/OpenCode EN Phase 2 skill: resume check, human-gated batched parallel `web-search-agent` dispatch, verbatim prompt template, `[uncertain]` tagging, `validate_json.py` gate. |
| `skills/research-en/research-report/SKILL.md` | 93 | Claude/OpenCode EN Phase 3 skill: scans JSONs for TOC summary metrics, prompts user, generates & executes `{topic}/generate_report.py` to emit `{topic}/report.md` skipping uncertain/empty values. |
| `skills/research-zh/research/SKILL.md` | 145 | Simplified Chinese translation of `skills/research-en/research/SKILL.md` (verified faithful; `detail_level: 极简 → 简要 → 详细`). |
| `skills/research-zh/research/validate_json.py` | 197 | Simplified Chinese localized copy of `validate_json.py` (Chinese `CATEGORY_MAPPING` keys and console messages; identical validation logic). |
| `skills/research-zh/research-add-fields/SKILL.md` | 32 | Simplified Chinese translation of `skills/research-en/research-add-fields/SKILL.md`. |
| `skills/research-zh/research-add-items/SKILL.md` | 30 | Simplified Chinese translation of `skills/research-en/research-add-items/SKILL.md`. |
| `skills/research-zh/research-deep/SKILL.md` | 100 | Simplified Chinese translation of `skills/research-en/research-deep/SKILL.md` (requires Chinese JSON values and `[不确定]` marker). |
| `skills/research-zh/research-report/SKILL.md` | 93 | Simplified Chinese translation of `skills/research-en/research-report/SKILL.md` (skips `[不确定]`, Chinese `CATEGORY_MAPPING`). |
| `skills/research-codex-en/research/SKILL.md` | 143 | Codex EN port of `research/SKILL.md`: strips `user-invocable`/`allowed-tools` frontmatter and replaces `AskUserQuestion` with `request_user_input`. |
| `skills/research-codex-en/research/validate_json.py` | 198 | Verbatim duplicate of `skills/research-en/research/validate_json.py`. |
| `skills/research-codex-en/research-add-fields/SKILL.md` | 30 | Codex EN port of `research-add-fields/SKILL.md` (strips Claude-specific frontmatter). |
| `skills/research-codex-en/research-add-items/SKILL.md` | 28 | Codex EN port of `research-add-items/SKILL.md` (strips Claude-specific frontmatter). |
| `skills/research-codex-en/research-deep/SKILL.md` | 98 | Codex EN port of `research-deep/SKILL.md` (strips frontmatter; updates validator path to `~/.codex/skills/research/validate_json.py`, but still names `web-search-agent`). |
| `skills/research-codex-en/research-report/SKILL.md` | 91 | Codex EN port of `research-report/SKILL.md` (replaces `AskUserQuestion` with `request_user_input`). |
| `skills/research-codex-zh/research/SKILL.md` | 143 | **BUG: Untranslated verbatim English copy** of `skills/research-codex-en/research/SKILL.md` (not Chinese!). |
| `skills/research-codex-zh/research/validate_json.py` | 198 | **BUG: Untranslated verbatim English copy** of `skills/research-codex-en/research/validate_json.py`. |
| `skills/research-codex-zh/research-add-fields/SKILL.md` | 30 | **BUG: Untranslated verbatim English copy** of `skills/research-codex-en/research-add-fields/SKILL.md`. |
| `skills/research-codex-zh/research-add-items/SKILL.md` | 28 | **BUG: Untranslated verbatim English copy** of `skills/research-codex-en/research-add-items/SKILL.md`. |
| `skills/research-codex-zh/research-deep/SKILL.md` | 98 | **BUG: Untranslated verbatim English copy** of `skills/research-codex-en/research-deep/SKILL.md` (demands English values & `[uncertain]`). |
| `skills/research-codex-zh/research-report/SKILL.md` | 91 | **BUG: Untranslated verbatim English copy** of `skills/research-codex-en/research-report/SKILL.md`. |
| `tests/test_install_codex.sh` | 61 | Shell regression test (requires `rg`/ripgrep) verifying `install-codex.sh` idempotency, section uniqueness, and top-level placement of `suppress_unstable_features_warning`. |
| `tests/test_validate_json_schemas.py` | 95 | Python regression test running across all 4 `validate_json.py` copies to verify strict single-schema parsing, unmarked-means-all-required semantics, explicit `required:` opt-in, and rejection of legacy `field_categories:`. |

### 1.2 Binary Assets Skipped (1 file)

- `workflow.png` (PNG workflow diagram referenced by `README.md:11`).

### 1.3 Duplicate / Translation Matrix (Verified by Reading Every File)

- `agents-codex/web-search-modules/*.md` (5 files) are exact duplicates of `agents/web-search-modules/*.md`.
- `skills/research-zh/*` (6 files) are genuine Simplified Chinese translations of `skills/research-en/*`.
- `skills/research-codex-en/*` (6 files) are Codex ports of `skills/research-en/*` (`AskUserQuestion` -> `request_user_input`, stripped Claude frontmatter, `~/.codex/skills/...` path).
- `skills/research-codex-zh/*` (6 files) are **accidental 100% verbatim English duplicates** of `skills/research-codex-en/*` — never translated into Chinese!

---

## 2. Deep Architecture & Capabilities Breakdown

`deep-research-skills` is a **general-purpose, RhinoInsight-inspired (`arXiv:2511.18743`, `README.md:7`) structured survey & market/tech/academic research workflow** built purely from Markdown skills, a modular web-search subagent, and a 198-line Python JSON field-coverage validator.

### 2.1 Paper Search Sources
- **No programmatic academic APIs.** All searching relies exclusively on the host agent's generic `WebSearch`/`WebFetch` tools (or OpenCode's Exa via `OPENCODE_ENABLE_EXA=1`, `README.md:49,63`, or Codex's `web_search = "live"`, `agents-codex/web-researcher.toml:4`).
- `agents/web-search-modules/academic-papers.md:7-14` lists 8 target venues in prose (Google Scholar, arXiv, Hugging Face Papers, bioRxiv, ResearchGate, Semantic Scholar, ACM Digital Library, IEEE Xplore) and suggests searching by author/title/DOI/year range (`lines 16-28`), but includes zero API clients, zero structured metadata parsers, and zero rate-limit/provenance guarantees.
- Also provides 4 non-academic domain search modules: `general-web.md`, `github-debug.md`, `stackoverflow.md`, and `chinese-tech.md`.

### 2.2 Citation Snowballing
- **Prose advice only** (`agents/web-search-modules/academic-papers.md:21,25`: "Look for related papers and citation patterns", "Track citation networks"). No forward/backward citation API calls, no seed-DOI tracking, no deduplication across iterations, and no citation graph construction.

### 2.3 PDF / Full-Text Reading
- **Not supported.** Zero PyMuPDF/pdfplumber/GROBID/PaperQA tooling; only generic web fetch on public HTML pages (`academic-papers.md:23-24` merely tells the web agent to check ResearchGate/author profiles for PDFs).

### 2.4 Zotero Integration & LLM Wiki / Obsidian KB
- **Not supported.** Zero Zotero SQLite/API/Connector integration, zero Better BibTeX/citekey management, zero Obsidian vault/Bases/wikilink structure. Artifacts are flat per-topic directories (`{cwd}/{topic_slug}/{outline.yaml,fields.yaml,results/*.json,generate_report.py,report.md}`, `skills/research-en/research/SKILL.md:136-140`, `research-report/SKILL.md:92-93`).

### 2.5 Structured JSON Research Tables & Validation (`validate_json.py`)
This is the repo's **signature engineering contribution**:
- **Separated Schema & Item Manifest (`skills/research-en/research/SKILL.md:113-129`):**
  - `outline.yaml`: `topic`, `items` list, and `execution` config (`batch_size`, `items_per_agent`, `output_dir`).
  - `fields.yaml`: Categorized field definitions (`fields: {<category>: [{name, description, detail_level}]}` with 3-tier `detail_level: brief -> moderate -> detailed`, plus reserved `uncertain: []`).
- **Extensible before execution:** `/research-add-items` and `/research-add-fields` modify `outline.yaml` and `fields.yaml` in place with optional web-search augmentation (`skills/research-en/research-add-items/SKILL.md:15-28`, `research-add-fields/SKILL.md:15-29`).
- **Strict Single-Schema Coverage Validator (`skills/research-en/research/validate_json.py:25-198`):**
  - **Anti-vacuous-pass design (`load_fields_yaml`, lines 25-74):** Rejects any `fields.yaml` not matching `fields: {<category>: [{name, ...}]}` with `sys.exit(1)` (specifically rejecting legacy `field_categories:` lists that previously parsed 0 fields and silently passed — documented in `tests/test_validate_json_schemas.py:5-14,76`).
  - **Smart required default (`lines 69-72`):** If no field has an explicit `required:` boolean, **all** defined fields default to required; if any field carries `required:`, opt-in semantics are preserved.
  - **Flat + nested JSON extraction (`extract_json_fields`, lines 77-95):** Uses a stack walker and `CATEGORY_MAPPING` (`lines 11-20`) to unwrap known category keys while collecting leaf field names and skipping `_source_file` and `uncertain`.
  - **Reporting (`lines 98-194`):** Prints per-file `[PASS]`/`[FAIL]`, coverage percentage, missing required fields, missing optional fields grouped by category, and extra fields; exits `1` if any validated JSON fails.
- **Dynamic Report Compilation (`skills/research-en/research-report/SKILL.md:18-93`):**
  - Scans completed JSONs for short numeric/summary metrics (`github_stars`, `google_scholar_cites`, `swe_bench_score`, `valuation`, etc.), prompts the user for TOC columns, then instructs the LLM to synthesize and run `{topic}/generate_report.py` to emit `{topic}/report.md` with TOC anchor links and formatted complex values (lists of dicts, nested dicts, >100-char blockquotes, extra fields).

### 2.6 Lit Review Structure
- Structured as an **entity-by-attribute comparison matrix** (best suited for benchmark tables, product/framework comparisons, or structured paper-extraction tables) rather than a narrative literature review with research gaps, synthesis themes, or citation networks.
- The generated `report.md` consists solely of a metric-annotated Table of Contents + per-item field dumps grouped by category (`research-report/SKILL.md:38-44`), with no cross-item comparative synthesis, contradiction analysis, or methodological critique.

### 2.7 Deep Research Loops / Query Planning
- **3-Phase Human-in-the-Loop Control Loop** (`README.md:122-160`, `research/SKILL.md`, `research-deep/SKILL.md`):
  1. **Phase 1 (Outline):** Model generates initial item/field draft from internal knowledge -> human confirms -> 1 background `web-search-agent` runs with explicit `{time_range}` and `{YYYY-MM-DD}` to find missing/recent items & fields -> optional merge with user's existing fields file -> confirm `batch_size` & `items_per_agent` -> save `outline.yaml` + `fields.yaml`.
  2. **Phase 2 (Batched Parallel Deep Dive):** Resume check scans `output_dir` for existing `*.json` and skips completed items (`research-deep/SKILL.md:18-20`); dispatches `batch_size` background parallel subagents (each handling `items_per_agent` items) with task output disabled to prevent orchestrator context bloat (`lines 22-25,97-99`), pausing for **user approval before each subsequent batch** (`line 23`).
  3. **Phase 3 (Report):** Interactive TOC metric selection -> Python conversion script -> `report.md`.
- **Mandatory Modular Query Routing (`agents/web-search-agent.md:18-56`):**
  - Step 0 executes `date +%Y-%m-%d` for temporal awareness.
  - Step 1 requires generating **5–10 query variations** (novice vs expert terms, error strings, versions) and **mandates loading 1+ domain strategy modules** (`github-debug.md`, `general-web.md`, `academic-papers.md`, `chinese-tech.md`, `stackoverflow.md`) via `Read` before invoking any web search, merging and deduplicating source lists for multi-module tasks.
- **Strict Verbatim Prompt Contracts (`research/SKILL.md:33-108`, `research-deep/SKILL.md:35-84`):** Marks subagent prompt templates as `**Hard Constraint**` (only substitute `{variables}`, no rewording) paired with concrete one-shot examples to prevent prompt drift across orchestrator runs.

### 2.8 Claim-Evidence Tracking
- **Weak / Prose-only:** `web-search-agent.md:71,95-96` mandates a `## Sources and References` section when replying in standard prose format, and `research/SKILL.md:63-65` asks for `### Sources` in Phase 1.
- **Absent in Phase 2 JSON outputs:** `research-deep/SKILL.md:39-58` does **not** require source URLs, quotes, timestamps, or provenance metadata inside the per-item JSON files, nor does `validate_json.py` or `research-report/SKILL.md` expect or preserve per-claim citations! As a result, `report.md` can be completely devoid of source links.

### 2.9 Citation Verification
- **None.** No DOI resolution, no BibTeX parsing, no URL liveness checks, and no cross-checking against authoritative registries (OpenAlex/Crossref/Semantic Scholar/PubMed).

### 2.10 Hallucination Guards
- **Uncertainty marking convention (`research-deep/SKILL.md:47-48`):** Instructs agents to annotate uncertain field values with `[uncertain]` (or `[不确定]` in `research-zh`) and enumerate all uncertain field names in a top-level `uncertain` array.
- **Report-time omission (`research-report/SKILL.md:36-37,82-86`):** Instructs `generate_report.py` to skip fields containing `[uncertain]`, listed in `uncertain`, or `None`/empty.
- **Prose QA checklist (`web-search-agent.md:78-87`):** Advises multi-source verification, date-stamping, distinguishing official docs vs community workarounds, and admitting insufficient info—but none of this is programmatically verified.
- **No guard against Phase 1 anchoring bias:** Phase 1 starts directly from LLM parametric memory before doing any search (`research/SKILL.md:15-18`).

### 2.11 Multi-Agent Roles
- **Two-role orchestrator/worker topology:**
  - *Orchestrator (main conversation running `/research*` skills):* Owns outline/schema state, human checkpoints, batch scheduling, resume checks, and report generation.
  - *Single specialized worker (`web-search-agent` / `web-search` / `web_researcher`):* Runs in parallel background batches (`batch_size`) with task output suppressed (`research-deep/SKILL.md:25,99`), dynamically specializing itself by loading 1–5 domain strategy modules (`web-search-modules/*.md`).
- No dedicated verification, fact-checking, critic, or synthesis subagents.

### 2.12 Writing / Review / Rebuttal
- **Not supported.** Only outputs a structured data-dump Markdown report (`report.md`). No academic prose drafting, LaTeX templates, statistical analysis, self-review, peer review, or rebuttal workflows.

### 2.13 CLI Ergonomics
- Lightweight setup: only external Python dependency is `pyyaml` (`README.md:40`).
- Clean interactive human checkpoints (`AskUserQuestion` in Claude/OpenCode; `request_user_input` in Codex) for outline review, time range, existing field import, `batch_size`, `items_per_agent`, batch continuation, and TOC summary fields.
- Resume support (`research-deep/SKILL.md:18-20`) avoids wasting tokens/time on already-generated item JSONs after interruptions.
- One-command Codex config installer (`scripts/install-codex.sh`) — though flawed (see §3).

### 2.14 Cross-Platform & Cross-Brain Support
- **Claude Code:** Full support (`skills/research-en`, `skills/research-zh`, `agents/web-search-agent.md` defaulting to `model: opus`).
- **OpenCode:** Explicit support (`agents/web-search-opencode.md` targeting `openai/gpt-5.4`, reusing Claude skills, documenting mandatory `export OPENCODE_ENABLE_EXA=1` for web search, `README.md:43-63`).
- **OpenAI Codex:** Explicit support (`skills/research-codex-en`, `agents-codex/web-researcher.toml` targeting `gpt-5.4` + `model_reasoning_effort = "high"`, `scripts/install-codex.sh`, `README.md:65-105`), though broken in two key places (see §3).
- **Antigravity / Gemini:** **Not supported.**
- **OS Support:** Unix/macOS/Linux-centric shell commands (`date +%Y-%m-%d`, `cp -r`, `~/.bashrc`, `bash scripts/install-codex.sh`, `tests/test_install_codex.sh` using `rg`); no Windows PowerShell installer or path handling.

### 2.15 Tests & CI
- **2 local regression test scripts:**
  1. `tests/test_validate_json_schemas.py` (95 lines): Dynamically imports and tests all 4 copies of `validate_json.py` (schema parsing, unmarked-all-required, explicit `required:` opt-in, valid/invalid JSON, subprocess non-zero exit on `field_categories:`).
  2. `tests/test_install_codex.sh` (61 lines): Runs `install-codex.sh` twice against a temp `HOME` to test idempotency, section uniqueness, and top-level `suppress_unstable_features_warning` placement (requires `rg`/ripgrep).
- **CI:** **None** (no `.github/workflows/`).

---

## 3. Explicit Weaknesses & Missing Safeguards

1. **CRITICAL BUG — `skills/research-codex-zh/` Is Completely Untranslated (100% English):** All 6 files under `skills/research-codex-zh/` are verbatim copies of `skills/research-codex-en/` (demanding `"All field values must be in English"` and `[uncertain]` instead of `[不确定]`, `skills/research-codex-zh/research-deep/SKILL.md:45,47`).
2. **CRITICAL RUNTIME CONTRADICTION — Read-Only Worker Told to Write Files + Wrong Agent Name:**
   - **Codex:** `agents-codex/web-researcher.toml:3` sets `sandbox_mode = "read-only"` and `install-codex.sh:23` registers the agent as `web_researcher`, yet `skills/research-codex-en/research-deep/SKILL.md:23,38,54` tells the orchestrator to launch `web-search-agent` and instructs it to write `{output_path}` and run `validate_json.py`!
   - **OpenCode:** `agents/web-search-opencode.md:8-9` disables `write: false` and `edit: false` (leaving only `bash: true`), conflicting with `research-deep`'s direct JSON file output requirement.
   - **Claude Code:** `skills/research-en/research-deep/SKILL.md:5` omits `AskUserQuestion` from `allowed-tools` despite Step 3 (`line 23`) requiring user approval between batches.
3. **Validator Blind Spots (`validate_json.py`):**
   - **Key-presence only:** Checks only that keys exist (`validate_json.py:101-105`). Empty strings `""`, `null`, `[]`, or 100% `"[uncertain]"` placeholder values all pass with `100.0%` coverage and exit `0`!
   - **Hardcoded 8-category `CATEGORY_MAPPING` breaks custom domains (`validate_json.py:11-20, 77-95`):** If an academic survey defines custom categories in `fields.yaml` (e.g., `methodology`, `datasets`, `statistical_analysis`) and an agent outputs nested JSON using those categories, `extract_json_fields()` does **not** descend into unknown category keys and falsely flags all nested fields as missing!
   - **List-of-dict false positives (`validate_json.py:93-94`):** Walking into dicts inside lists adds sub-object keys (e.g., `date` or `name` inside `funding_history`) to the global `fields` set, masking genuinely missing top-level fields of the same name.
   - **Silent pass on empty directory (`validate_json.py:174-176`):** Prints `[WARN] No JSON files found` and exits `0` instead of non-zero.
   - **No JSON syntax error handling:** Malformed JSON crashes `json.load(f)` (`line 100`) with an unhandled traceback instead of a structured failure.
4. **Zero Evidence Binding & Silent Gap Hiding in Reports:**
   - Phase 2 JSON templates do not require per-field source URLs or direct quotes (`research-deep/SKILL.md:39-58`).
   - Phase 3 silently **drops** all `[uncertain]` / `uncertain` / empty fields from `report.md` (`research-report/SKILL.md:36-37,82-86`), masking low coverage instead of surfacing an explicit coverage/uncertainty audit table (dangerous in Q1 academic surveys).
   - Phase 3 asks the LLM to regenerate `generate_report.py` from scratch on every run (`research-report/SKILL.md:31-39`) instead of shipping a tested reusable renderer—introducing unnecessary failure modes.
5. **Destructive Config Overwrite in `scripts/install-codex.sh`:**
   - `install-codex.sh:29-32` replaces the entire `[features]` TOML section via regex `(?ms)^\[features\]\n.*?(?=^\[|\Z)`, **silently deleting any pre-existing Codex feature flags** the user had configured!
6. **Zero Scientific Infrastructure:** No academic database APIs (OpenAlex/Crossref/PubMed/arXiv/Semantic Scholar), no DOI/citation verification, no PDF text extraction, no Zotero/Obsidian integration, no statistical checks, and no academic writing/review/rebuttal support.
7. **Copy-Paste Maintenance Debt:** `validate_json.py` is duplicated 4× and `web-search-modules/*.md` (written with Chinese headers even in English setups) are duplicated 2× without a build/sync script, directly causing the `research-codex-zh` bug.
8. **High Default Cost & Lack of CI:** `agents/web-search-agent.md:4` hardcodes `model: opus` for every parallel search worker; no `.github/workflows/` CI runs the two local test scripts.

---

## 4. Standout Ideas Worth Considering for Q1 Research OS

1. **Separated `outline.yaml` + `fields.yaml` Schema Contract with Pre-Execution Extensibility (`skills/research-en/research/SKILL.md:113-129`, `research-add-{items,fields}`):**
   - Decoupling the entity list + batch config (`outline.yaml`) from the typed extraction schema (`fields.yaml` with 3-tier `detail_level: brief | moderate | detailed`) and letting the researcher iteratively expand either file before spending tokens on parallel extraction is an excellent blueprint for Q1 systematic-review data extraction tables!
2. **Anti-Vacuous-Pass Schema Validation Semantics (`validate_json.py:25-74`, `tests/test_validate_json_schemas.py`):**
   - Explicitly rejecting unrecognized schema shapes (`sys.exit(1)` instead of parsing 0 fields and passing) and defaulting unmarked fields to **required** prevents "lying validators" — worth adopting and extending in Q1 Research OS (fixing its hardcoded `CATEGORY_MAPPING` by reading category names directly from `fields.yaml`, plus checking non-emptiness, evidence URLs/quotes, and uncertainty ratio thresholds!).
3. **Dynamic On-Demand Search Strategy Module Routing (`agents/web-search-agent.md:28-56`, `web-search-modules/*.md`):**
   - Keeping the base research agent lean while mandating `Read`-on-demand loading of 1+ domain strategy modules (single- or multi-module routing, merging source lists) keeps context focused and is easy to upgrade into API-backed scientific retrieval modules (OpenAlex, PubMed, arXiv, clinical trials, code repos).
4. **Human-Gated Batched Parallel Execution + Resume + Output Suppression (`research-deep/SKILL.md:18-25, 97-100`):**
   - Checking `output_dir/*.json` to skip already-completed items, capping concurrency via user-confirmed `batch_size` / `items_per_agent`, pausing for user approval between batches, and suppressing verbose worker output in favor of validated disk artifacts solves both cost control and orchestrator context blowup.
5. **Verbatim Subagent Prompt Contracts + One-Shot Examples (`research/SKILL.md:33-108`, `research-deep/SKILL.md:35-84`):**
   - Pairing a `**Hard Constraint**` variable-substitution template with a concrete one-shot example meaningfully reduces subagent prompt drift across multi-agent runs.
6. **First-Class Multi-Brain Packaging Patterns (`agents/`, `agents-codex/`, `README.md:27-105`):**
   - Clean reference patterns for adapting one research workflow across Claude Code (`AskUserQuestion`, `.md` agents), OpenCode (`mode: subagent`, explicit tool booleans, `OPENCODE_ENABLE_EXA=1`), and Codex (`request_user_input`, `.toml` agent configs with `model_reasoning_effort` and `web_search = "live"`) — though Q1 Research OS should generate platform variants from a single canonical source (like `zotero-llm-wiki`'s `standalone/build.py`) rather than hand-copying!
7. **Interactive TOC Summary Metric Selection (`research-report/SKILL.md:18-44`):**
   - Scanning extracted JSONs for candidate quantitative columns (citations, sample size, benchmark score, year) and letting the researcher pick which columns appear in the summary index is a great UX touch (best implemented as a tested deterministic CLI script rather than LLM-regenerated Python).
