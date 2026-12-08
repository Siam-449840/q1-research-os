# Competitor Audit: `scholar-tools`

- **Repository URL:** `https://github.com/arsity/scholar-tools`
- **Audited Commit SHA:** `744509fd46a2d0812641cb305fa6022771a2283e`
- **Commit Date:** `2026-04-17`
- **Plugin Version:** `2.0.1` (`.claude-plugin/marketplace.json:9,15`)
- **Primary Licence:** **MIT License** — `Copyright (c) 2026 Luke (Haopeng Chen)` (`LICENSE:1-21`).
- **Vendored Subtree Licence:** `vendor/ai-research-skills/` (vendored from `https://github.com/Orchestra-Research/AI-Research-SKILLs` tag `v1.4.0`, `.tracked-version:1`) is **MIT License** — `Copyright (c) 2025 Claude AI Research Skills Contributors` (`vendor/ai-research-skills/LICENSE:1-21`).
  - **Licence Caveats (Third-Party Assets Inside Repo):**
    1. `vendor/ai-research-skills/20-ml-paper-writing/templates/` bundles LaTeX style/bibliography files (`.sty`, `.bst`, `.tex`, `.pdf`) from AAAI, ACL, COLM, ICLR, ICML, NeurIPS, USENIX (OSDI/NSDI), and ACM (ASPLOS/SOSP); individual conference templates carry upstream publisher/conference terms, not Orchestra's MIT (`vendor/ai-research-skills/README.md:442` notes third-party licences).
    2. `skills/research/data/impact_factor.sqlite3` (19,727 journals with JCR quartiles, Clarivate Impact Factors, and CAS/`zky` quartiles) and `skills/research/data/ccf_2026.sqlite` / `ccf_2026.jsonl` (682 entries scraped from `中国计算机学会推荐国际学术会议和期刊目录-2026.pdf`) carry **no data licence or redistribution provenance** (`skills/research/data/ccf_2026.jsonl:1`, `README.md:206-209`). JCR Impact Factor data is proprietary to Clarivate; redistributing it inside an MIT repo is a legal/compliance risk.

---

## 1. File Audit Inventory

### 1.1 All First-Party Non-Binary Files Read (55 / 55)

| path | lines | one-line takeaway |
|---|---:|---|
| `.claude-plugin/marketplace.json` | 36 | Claude Code plugin manifest (`v2.0.1`) exposing only `./skills/research` with explicit trigger/non-trigger description. |
| `.github/scripts/router-keyword-overrides.yml` | 103 | Manual trigger keyword supplements for categories 1–18 merged on top of upstream vendor frontmatter tags. |
| `.github/scripts/sync-skill-router.py` | 382 | Stdlib Python CI script rebuilding `skill-router.md` rows and `.skill-manifest.json` from vendor `SKILL.md` frontmatter (`--write`, `--check`). |
| `.github/workflows/update-ai-research-skills.yml` | 351 | Weekly Monday GitHub Action that `git subtree pull`s upstream `AI-Research-SKILLs`, strips excluded dirs, checks breaking category changes, runs router sync, and opens/updates a PR or conflict issue. |
| `.gitignore` | 13 | Ignores `.claude/settings*.json`, `docs/superpowers/`, `.DS_Store`, `.research-workspace/`, `__pycache__/`. |
| `CLAUDE.md` | 155 | Repo dev guide documenting architecture, stdlib-only conventions, Iron Rules #1–13, Codex cross-model protocol, and pre-push verification checklist. |
| `CONTRIBUTING.md` | 161 | Bug-driven coding/testing rules: `_common.http_request`, `?`-parameterized SQLite, `format_s2_paper()`, content assertions, mutation-testing ("test the test"). |
| `LICENSE` | 21 | MIT License, Copyright (c) 2026 Luke (Haopeng Chen). |
| `README.md` | 280 | User overview of `/research` subcommands, 21-category Skill Router, S2 + AlphaXiv search, 9-phase discuss, BibTeX chain, Iron Rules, and rate limits. |
| `evals/trigger_evals.json` | 75 | 10 trigger-routing eval cases (5 positive across `discover`/`discuss`/`read`/`cite`/`write`, 5 tricky negatives) with no runner script in repo. |
| `skills/research/SKILL.md` | 507 | Main orchestrator spec: routing table, `.research-workspace/` layout, Paper Cache + OpenReview v2 fetch protocol, checkpoints, unified input parsing, 12 Iron Rules, 8-step Search Escalation Protocol + attempt ledger, 10-point Codex collaboration table, and 6-element Task Brief schema. |
| `skills/research/phases/skill-router.md` | 183 | Central 21-category keyword router with primary/secondary heuristic, `.skill-manifest.json` O(1) lookup, `--domain` / `--domain-only` flags, and phase-specific depth table. |
| `skills/research/phases/discover.md` | 252 | Parallel S2 + 3-tool AlphaXiv MCP search subagents, arXiv ID zero-padding dedup, Step 4.5 `ARXIV:` S2 hydration, CCF/JCR/CAS/IF/citation/year/h-index composite scoring, cache-aware quick-read, and landscape summary. |
| `skills/research/phases/discuss.md` | 347 | 9-sub-phase ideation engine (Setup → Assumption Surfacing → 3-way Discussion Loop → Adversarial Novelty Check → Reviewer Simulation w/ real OpenReview priority → 3-Tier Significance → Cold-Reader Simplicity → Experiment Design → Convergence Decision) emitting `brief.json`. |
| `skills/research/phases/read.md` | 131 | Single-paper deep read: identity resolution, Skill Router, cache-aware AlphaXiv/arXiv/publisher fallback, OpenReview fetch, appendix escalation, GitHub/snippet checks, structured JSON output. |
| `skills/research/phases/cite.md` | 233 | Zero-hallucination BibTeX source chain: CVF (`0a`) → NeurIPS (`0b`) → ICLR (`0c`) with DBLP cross-check/enrichment → DBLP (`1`) → arXiv (`1b`, replacing DBLP CoRR) → CrossRef (`2`) → S2 (`3`) → explicit fail (`4`). |
| `skills/research/phases/write.md` | 198 | Paper section drafting (LaTeX/Markdown/Notion), `ml-paper-writing` + `humanizer`, mandatory cite verification, Triple Review Gate + Codex AC gate (abstract/intro), coverage/fairness check (related-work), and cross-section Consistency Check. |
| `skills/research/data/ccf_2026.jsonl` | 682 | Source JSONL of 682 CCF 2026 venues parsed from `中国计算机学会推荐国际学术会议和期刊目录-2026.pdf` (inspected lines 1–30 and 650–682; contains acronym, rank A/B/C, Chinese field, DBLP URL). |
| `skills/research/scripts/_common.py` | 254 | Shared stdlib helpers: `skill_root()`, non-raising `http_request`/`http_get_json`/`http_post_json`, `/tmp` file rate-limiter, DBLP dual-host fallback with HTML-as-200 detection, and canonical `format_s2_paper()`. |
| `skills/research/scripts/s2_search.py` | 53 | S2 relevance search (`/graph/v1/paper/search`) emitting canonical JSONL with abstracts. |
| `skills/research/scripts/s2_bulk_search.py` | 63 | S2 boolean bulk search (`/graph/v1/paper/search/bulk`) with year-range filtering and stderr total/returned metadata. |
| `skills/research/scripts/s2_batch.py` | 61 | S2 batch metadata POST (`/graph/v1/paper/batch`, 500-ID chunks, argv or newline-delimited stdin, supports `ARXIV:` IDs). |
| `skills/research/scripts/s2_citations.py` | 47 | S2 forward citation graph traversal (`/paper/{paper_id}/citations`) emitting canonical JSONL. |
| `skills/research/scripts/s2_references.py` | 47 | S2 backward reference graph traversal (`/paper/{paper_id}/references`) emitting canonical JSONL. |
| `skills/research/scripts/s2_recommend.py` | 64 | S2 Recommendations API (`/recommendations/v1/papers/`) from positive and negative seed paper ID lists. |
| `skills/research/scripts/s2_snippet.py` | 54 | S2 full-text body snippet search (`/graph/v1/snippet/search`) returning ~500-word passages with `snippet_section` and `corpusId`. |
| `skills/research/scripts/s2_match.py` | 45 | S2 exact title match (`/graph/v1/paper/search/match`) returning single canonical JSONL record. |
| `skills/research/scripts/dblp_search.py` | 82 | DBLP publication search with `dblp.org` → `dblp.uni-trier.de` failover and single-dict vs list normalization for authors/hits. |
| `skills/research/scripts/dblp_bibtex.py` | 38 | DBLP condensed BibTeX (`format=bib0&h=1`) queryable by title + optional `author:` + `year:` filters. |
| `skills/research/scripts/arxiv_bibtex.py` | 37 | Fetches official `@misc` BibTeX directly from `https://arxiv.org/bibtex/{id}` with `arXiv:` prefix stripping and `bad_id` guard. |
| `skills/research/scripts/crossref_search.py` | 76 | CrossRef `/works` fallback search returning DOI, container title, year, citation count, and `et al.`-truncated authors. |
| `skills/research/scripts/doi2bibtex.py` | 49 | DOI content negotiation (`Accept: text/bibliography; style=bibtex`) via `https://doi.org/{doi}` with HTML-response guard. |
| `skills/research/scripts/cvf_bibtex.py` | 263 | Standalone CVF Open Access scraper for CVPR/ICCV/WACV (2013+) handling 4 historical URL schemes, `<div class="bibref">` extraction, and exact normalized title verification. |
| `skills/research/scripts/iclr_bibtex.py` | 619 | Standalone ICLR OpenReview fetcher (v1 for 2021–2023, v2 for 2024+) with triple-layer acceptance gate (exact `venueid`, `Poster/Oral/Spotlight` allowlist, `@misc` rejection), brace-counted title verification, and key sanitization. |
| `skills/research/scripts/neurips_bibtex.py` | 618 | Standalone NeurIPS fetcher (1987+): tries `papers.nips.cc` + 2021 D&B proceedings site first, falls back to OpenReview v2 with exact venueid/allowlist/`@misc` guards and key space sanitization. |
| `skills/research/scripts/venue_info.py` | 72 | Queries both `ccf_2026.sqlite` and `impact_factor.sqlite3` via parameterized `LIKE` and emits combined summary JSON. |
| `skills/research/scripts/ccf_lookup.py` | 48 | Queries `ccf_2026.sqlite` via `LIKE` on `acronym_alnum`/`name` (LIMIT 5), emitting concatenated pretty JSON objects. |
| `skills/research/scripts/if_lookup.py` | 48 | Queries `impact_factor.sqlite3` via `LIKE` on `journal` ordered by `factor DESC` (LIMIT 5), emitting concatenated pretty JSON objects. |
| `skills/research/scripts/author_info.py` | 50 | S2 Author API (`/graph/v1/author/{id}`) returning `hIndex`, citation/paper counts, affiliations, homepage, and URL. |
| `tests/_common.py` | 73 | Test harness helpers: `Results` counter, `run_script()`, `parse_jsonl()`, and `parse_json_stream()`. |
| `tests/_bibtex.py` | 112 | Shared live-API test harness (`run_positive`, `run_negative`, `extract_bibtex_title`) for CVF/ICLR/NeurIPS fetchers; counts network errors as PASS-SKIP. |
| `tests/run_all_tests.py` | 45 | Sequential runner executing all `tests/test_*.py` scripts with a 2s inter-suite sleep. |
| `tests/test_structure.py` | 134 | Offline static validator checking phase files, `scripts/*.py` refs, legacy file removal (`triage`/`trending`/`hf_daily_papers`), 21 router categories, and AlphaXiv label consistency. |
| `tests/test_s2_search.py` | 56 | Live tests for `s2_search.py` and `s2_bulk_search.py` (5 checks; field existence + no-arg error). |
| `tests/test_s2_network.py` | 45 | Live tests for `s2_citations.py` and `s2_references.py` on ResNet S2 ID (3 checks). |
| `tests/test_s2_batch.py` | 43 | Live tests for `s2_batch.py` on ResNet + BERT IDs plus empty-stdin error check (3 checks). |
| `tests/test_s2_snippet.py` | 51 | Live tests for `s2_snippet.py` checking non-null `paper_id`, `title`, `snippet`, `snippet_section`, and `authors` array (6 checks). |
| `tests/test_alphaxiv.py` | 81 | Live HTTP tests against `alphaxiv.org/overview/{id}.md` and `/abs/{id}.md` verifying 301→200 redirect, keywords, and 404 handling (6 checks). |
| `tests/test_cite_chain.py` | 52 | Live integration test exercising DBLP search/BibTeX, `doi2bibtex.py`, and `s2_match.py` on ResNet (4 checks). |
| `tests/test_crossref.py` | 53 | Live tests for `crossref_search.py` and `doi2bibtex.py` including `et al.` formatting and non-null authors (6 checks). |
| `tests/test_cvf_bibtex.py` | 126 | Live regression suite for `cvf_bibtex.py`: 44 positive cases (CVPR 2013–25, ICCV 2013–25, WACV 2020–26, edge titles/surnames) + 10 negative + 4 input checks. |
| `tests/test_dblp.py` | 39 | Live tests for `dblp_search.py` and `dblp_bibtex.py` on ResNet (3 checks). |
| `tests/test_iclr_bibtex.py` | 120 | Live regression suite for `iclr_bibtex.py`: 22 positive (v1 2021–23 + v2 2024–26) + 11 negative (rejected Mamba, withdrawn, workshop, v1 "Submitted to", desk-rejected) + 5 validation checks. |
| `tests/test_neurips_bibtex.py` | 155 | Live regression suite for `neurips_bibtex.py`: 41 positive (NIPS 1987–2017, NeurIPS 2018–24 nips.cc, 2025 OpenReview, D&B 2021–25, Unicode/dash titles) + 10 negative + field/key checks. |
| `tests/test_quality_eval.py` | 39 | Offline SQLite smoke tests for `ccf_lookup.py`, `if_lookup.py`, and `venue_info.py` (3 shallow existence checks). |

### 1.2 Vendored Tree (`vendor/ai-research-skills/`, 383 files total — 379 non-binary, 4 binary PDFs)

Vendored via `git subtree` from `Orchestra-Research/AI-Research-SKILLs` at tag `v1.4.0` (`.tracked-version:1`). Contains 85 skills across 21 numbered category directories (`01-model-architecture` through `21-research-ideation`), with upstream's `0-autoresearch-skill/`, `demos/`, `dev_data/`, `docs/`, `packages/`, `video-promo/`, and `.claude-plugin/` stripped by `.github/workflows/update-ai-research-skills.yml:100-113`.

**Representative vendor files read (14):**

| path | lines | one-line takeaway |
|---|---:|---|
| `vendor/ai-research-skills/LICENSE` | 21 | MIT License, Copyright (c) 2025 Claude AI Research Skills Contributors. |
| `vendor/ai-research-skills/.tracked-version` | 1 | Pinned upstream tag: `v1.4.0`. |
| `vendor/ai-research-skills/.skill-manifest.json` | 87 | Auto-generated O(1) JSON map of all 85 frontmatter skill names → relative `SKILL.md` paths. |
| `vendor/ai-research-skills/README.md` | 681 | Upstream catalog of 86 skills (85 retained after stripping `0-autoresearch-skill`), noting third-party library licences at line 442. |
| `vendor/ai-research-skills/20-ml-paper-writing/SKILL.md` | 992 | Proactive ML/Systems paper writing guide (NeurIPS/ICML/ICLR/ACL/AAAI/COLM/OSDI/NSDI/ASPLOS/SOSP), narrative/Gopen & Swan/Lipton/Perez principles, format conversion, Exa/S2 citation rules. |
| `vendor/ai-research-skills/20-ml-paper-writing/references/citation-workflow.md` | 562 | Programmatic citation guide (S2, CrossRef, arXiv, OpenAlex; warns Google Scholar scraping violates ToS at line 67) with sample Python `CitationManager`. |
| `vendor/ai-research-skills/20-ml-paper-writing/references/reviewer-guidelines.md` | 462 (read 1–250) | Venue-specific review rubrics and scoring scales for NeurIPS, ICML, ICLR, ACL, OSDI, NSDI, ASPLOS, SOSP. |
| `vendor/ai-research-skills/20-ml-paper-writing/references/checklists.md` | 524 (read 1–200) | Mandatory conference submission checklists (NeurIPS 16-item, ICML, ICLR, ACL, Systems venues). |
| `vendor/ai-research-skills/20-ml-paper-writing/templates/README.md` | 408 | Catalog and LaTeX build instructions for 10 conference templates (6 ML/AI + 4 Systems). |
| `vendor/ai-research-skills/21-research-ideation/brainstorming-research-ideas/SKILL.md` | 384 | 10 structured ideation lenses (problem-first, abstraction ladder, tension hunting, analogy transfer, "what changed?", boundary probing, simplicity, stakeholder rotation, composition/decomposition, 2-sentence test). |
| `vendor/ai-research-skills/21-research-ideation/creative-thinking-for-research/SKILL.md` | 366 | 8 cognitive-science creativity frameworks (bisociation, representational change, Gentner structure-mapping, Boden constraints, TRIZ negation, laddering, adjacent possible, Janusian thinking). |
| `vendor/ai-research-skills/01-model-architecture/mamba/SKILL.md` | 260 | Representative technical domain skill (Mamba-1/2 SSM usage, code snippets, hardware specs); contains broken links to nonexistent `references/*.md` files at lines 229–233. |
| `vendor/ai-research-skills/03-fine-tuning/peft/SKILL.md` | 431 | Representative technical domain skill (LoRA/QLoRA/IA3/Prefix Tuning recipes, rank table, TRL/Axolotl/vLLM integration). |
| `vendor/ai-research-skills/04-mechanistic-interpretability/transformer-lens/SKILL.md` | 346 (read 1–100) | Representative technical domain skill (`HookedTransformer`, activation caching). |

*(Remaining 365 non-binary vendor files consist of the other 80 domain `SKILL.md` files, their `references/*.md`, 2 GRPO Python templates in `06-post-training/grpo-rl-training/`, `.gitkeep` placeholders, and LaTeX `.tex`/`.sty`/`.bst`/`.bib`/`Makefile` conference templates under `20-ml-paper-writing/templates/`.)*

### 1.3 Binary Files Skipped (6 total)

- `skills/research/data/ccf_2026.sqlite` — SQLite DB built from `ccf_2026.jsonl` (682 entries).
- `skills/research/data/impact_factor.sqlite3` — SQLite DB of 19,727 journal impact factors, JCR quartiles, and CAS (`zky`) quartiles.
- `vendor/ai-research-skills/20-ml-paper-writing/templates/colm2025/colm2025_conference.pdf` — Sample compiled COLM 2025 template PDF.
- `vendor/ai-research-skills/20-ml-paper-writing/templates/iclr2026/iclr2026_conference.pdf` — Sample compiled ICLR 2026 template PDF.
- `vendor/ai-research-skills/20-ml-paper-writing/templates/icml2026/example_paper.pdf` — Sample compiled ICML 2026 template PDF.
- `vendor/ai-research-skills/20-ml-paper-writing/templates/icml2026/icml_numpapers.pdf` — ICML template figure PDF asset.

---

## 2. Deep Architecture & Capabilities Breakdown

### 2.1 Overall Architecture & Skill Router
- Single public Claude Code slash command `/research` (`skills/research/SKILL.md:1-4`, `.claude-plugin/marketplace.json:31-33`) dispatching to 5 lifecycle phases (`discover`, `discuss`, `read`, `cite`, `write`) plus a central `skill-router.md` (`SKILL.md:20-28`).
- **Domain Skill Router (`phases/skill-router.md:1-183`):** Maps paper title/abstract/venue or topic description to 21 AI/ML skill categories covering 85 vendored `Orchestra-Research/AI-Research-SKILLs` skills. Rather than polluting the host tool list with 85 standalone skills, the router performs O(1) lookups against `vendor/ai-research-skills/.skill-manifest.json` (`skill-router.md:50-58`) and reads matched `SKILL.md` files into context. Supports `--domain` (additive) and `--domain-only` (exclusive) overrides (`skill-router.md:72-77,150-162`) and classifies categories as **primary** (keywords in title or first 2 abstract sentences) vs **secondary** (`skill-router.md:81-88`).
- **Automated Upstream Maintenance:** `.github/workflows/update-ai-research-skills.yml:1-351` + `.github/scripts/sync-skill-router.py:1-382` + `.github/scripts/router-keyword-overrides.yml:1-103` pull weekly upstream releases via `git subtree`, verify 21 category directories exist, rebuild router keywords from frontmatter `tags` (filtering `NOISE_TAGS`, `sync-skill-router.py:41-45`) + manual overrides, regenerate `.skill-manifest.json`, and open/update a PR (or an issue on subtree conflict).

### 2.2 Paper Search Sources
- **Semantic Scholar (8 dedicated stdlib Python scripts):**
  - Relevance search: `scripts/s2_search.py:26-49` (`/graph/v1/paper/search`, limit default 20, includes abstract + `openAccessPdf`).
  - Boolean bulk search with year filtering: `scripts/s2_bulk_search.py:26-59` (`/graph/v1/paper/search/bulk`, up to 1000/call, 60s timeout).
  - Batch metadata hydration: `scripts/s2_batch.py:23-57` (POST `/graph/v1/paper/batch`, 500-ID chunks, supports `ARXIV:<id>` prefix used in `discover.md:102-117` to hydrate AlphaXiv-only hits).
  - Exact title match: `scripts/s2_match.py:24-41` (`/graph/v1/paper/search/match`).
  - Full-text body snippet search: `scripts/s2_snippet.py:22-50` (`/graph/v1/snippet/search`, ~500-word passages with `snippet_section`).
  - Recommendations: `scripts/s2_recommend.py:24-60` (POST `/recommendations/v1/papers/` with positive + negative paper ID lists).
- **AlphaXiv MCP (`phases/discover.md:49-74`):** Second parallel search subagent issuing 3 claude.ai-bound MCP tools concurrently in one batch: `agentic_paper_retrieval`, `full_text_papers_search`, and `embedding_similarity_search`. Parses plain-text numbered bullets, zero-pads arXiv IDs (`^(\d{4})\.(\d{1,5})$` → 5-digit decimal) to fix observed AlphaXiv dedup hazard (`2504.7810` vs `2504.07810`, `discover.md:68`), records multi-tool overlap provenance in `alphaxiv_tool[]`, and hydrates missing S2 fields (authors/venue/citations/DOI) in Step 4.5 (`discover.md:102-117`).
- **DBLP (`scripts/dblp_search.py:62-78`, `scripts/dblp_bibtex.py:29-34`, `_common.py:169-190`):** Automatic host failover from `dblp.org` to `dblp.uni-trier.de` on transport error, 5xx, 429, or HTML-masquerading-as-200 (`_looks_like_html`), while preserving definitive 404s.
- **CrossRef (`scripts/crossref_search.py:12-72`, `scripts/doi2bibtex.py:25-45`):** `/works` metadata search + `https://doi.org/{doi}` BibTeX content negotiation (`Accept: text/bibliography; style=bibtex`).
- **arXiv (`scripts/arxiv_bibtex.py:24-33`):** Official `@misc` BibTeX from `https://arxiv.org/bibtex/{id}`.
- **Golden Venue Proceedings Fetchers:**
  - **CVF Open Access (`scripts/cvf_bibtex.py:108-259`):** Deterministic URL generation for CVPR/ICCV/WACV (2013+) across 4 URL eras, `<div class="bibref">` parsing, normalized title verification.
  - **NeurIPS (`scripts/neurips_bibtex.py:206-535`):** Scrapes `papers.nips.cc` (1987–2024) + `datasets-benchmarks-proceedings.neurips.cc` (2021 D&B) for `{hash}-Bibtex.bib`, falling back to OpenReview v2 (2023+) with strict venueid/venue-string/`@misc` guards.
  - **ICLR (`scripts/iclr_bibtex.py:199-548`):** OpenReview v1 (2021–2023) and v2 (2024+) with triple-layer acceptance gate excluding rejected, withdrawn, desk-rejected, workshop, and v1 `"Submitted to"` papers.
- **Not supported:** No OpenAlex, PubMed, PMC, Europe PMC, bioRxiv/medRxiv, CORE, DOAJ, ACL Anthology, PMLR, or Google Scholar integration (strictly AI/CS/ML-focused).

### 2.3 Citation Snowballing
- Forward citations (`scripts/s2_citations.py:26-43`) and backward references (`scripts/s2_references.py:26-43`) plus positive/negative recommendations (`scripts/s2_recommend.py:43-60`) via Semantic Scholar.
- Offered post-discover (`discover.md:246-252`), post-read (`read.md:129`), inside Step 6 of the Search Escalation Protocol (`SKILL.md:266`), and in `discuss` Phase 3 knowledge-gap filling (`discuss.md:343-344`).
- No automated multi-hop snowballing loop, co-citation clustering, or snowball CSV provenance log.

### 2.4 Venue / CCF / Impact Factor Lookup & Quality Scoring
- Local SQLite databases (`skills/research/data/ccf_2026.sqlite`, `impact_factor.sqlite3`) queried via `ccf_lookup.py`, `if_lookup.py`, and combined `venue_info.py` (`venue_info.py:33-68`), plus `author_info.py:30-46` for first-author S2 h-index.
- Explicit composite ranking formula (`discover.md:141-158`):
  - `base_score = max(CCF [A=100, B=70, C=40], JCR [Q1=80..Q4=20], CAS [1=90..4=30])`
  - `weighted = min(IF*5, 50)*0.3 + min(log10(cites+1)*10, 50)*0.2 + clamp((year-2015)*2, 0, 30)*0.1 + min(h_index*2, 30)*0.1`
  - `penalty = -20` if arXiv-only with `< 100` citations (`ARXIV_CITATION_THRESHOLD` in `_common.py:35`).
- Note: Scoring is performed by the LLM following prose instructions in `discover.md:141-158`, NOT by a deterministic Python scorer script!

### 2.5 PDF / Full-Text Reading, Paper Cache & OpenReview
- **Per-session Paper Cache (`SKILL.md:54-101`):** `.research-workspace/sessions/{slug}/cache/{paper_id}/` stores `overview.md`, `fulltext.md`, `paper.pdf`, `supplementary.pdf`, `openreview/{reviews,rebuttal,meta_review,decision,discussion}.json`, and `cache_meta.json` tracking `cached|404|not_attempted` (caches 404s for 7 days to avoid redundant fetches).
- **Content Fallback Chain (`read.md:27-45`, `discover.md:166-180`):** AlphaXiv structured markdown (`alphaxiv.org/overview/{id}.md`) → AlphaXiv full text (`alphaxiv.org/abs/{id}.md`) → arXiv PDF → S2 `openAccessPdf` / CVF / ACM / IEEE publisher pages. Explicitly bans AlphaXiv's `answer_pdf_queries` AI summaries (Iron Rule #6, `SKILL.md:232`, `read.md:45`).
- **OpenReview Peer-Review Extraction (`SKILL.md:103-130`, `read.md:47-51`):** Best-effort authenticated API v2 fetch (`OPENREVIEW_USER`/`OPENREVIEW_PASS` via `.claude/settings.json` env, MFA-aware skip) classifying notes via dual-signal (`invitations[]` + `signatures`/content-key fallback) into official reviews, meta-reviews, decisions, author rebuttals, and threaded discussions. Real OpenReview concerns take priority over simulated reviewer objections in `discuss` Phase 5 (`discuss.md:121-126`).

### 2.6 Zotero Integration
- **None.** No Zotero MCP, Connector API, BibTeX sync, or reference manager integration anywhere in the repo. Citations are saved only as session-local `.bib` files + `cite-log.json` (`cite.md:204-221`).

### 2.7 Literature Review Structure & Deep Research / Ideation Loops
- **Discovery / Lit Scan (`discover.md:1-252`):** Query diversification via `brainstorming-research-ideas` → parallel S2 + AlphaXiv retrieval → dedup (arXiv ID / DOI / >85% title overlap) → S2 hydration → quality scoring → quick-read with 4-tier verdicts (`Must read` / `Worth reading` / `Skim` / `Skip`) → 1-paragraph landscape summary saved to `discover.json`.
- **9-Sub-Phase Ideation Engine (`discuss.md:10-334`):**
  1. Setup (load `discover.json` + `read/*.json` + domain skills + `brainstorming-research-ideas` + `creative-thinking-for-research`)
  2. Assumption Surfacing (Claude + Codex merged, tagged `[Claude]`/`[Codex]`/`[Both]`, checkpointed)
  3. Iterative 3-Way Discussion Loop (user + Claude + Codex complementary angles, automatic knowledge-gap search/quick-read, out-of-domain abstracted search)
  4. **Non-skippable** Adversarial Novelty Check (`s2_search` + `s2_snippet` + `s2_recommend` + top-5 side-by-side + Codex skeptical reviewer + concurrent arXiv 6-month >70% overlap check, checkpointed)
  5. Reviewer Simulation (real OpenReview reviews first, then merged Claude + Codex objections with severity + preemptive response)
  6. 3-Tier Significance Test (Real-world concrete failure mode, Community paradigm shift, Improvement magnitude vs SOTA — reconciled between Claude & Codex)
  7. Simplicity Test (2-sentence undergrad pitch sent to Codex as a **context-free cold reader** to verify standalone comprehension, `discuss.md:183-191`)
  8. Experiment Design (baselines, datasets, ablations, expected results table, compute budget + Codex blind-spot review)
  9. **Non-skippable** Convergence Decision (evidence-backed comparison matrix + Codex final sanity check + commitment category → `discuss/brief.json`)
- **Search Escalation Protocol (`SKILL.md:240-302`):** Classifies 8 retrieval failure modes (`zero_results`, `exact_match_miss`, `metadata_mismatch`, `indexing_lag`, `query_drift`, `version_drift`, `timeout_or_rate_limit`, `source_outage`), works through an 8-rung cost-ordered strategy ladder, records an explicit JSON `attempt ledger`, and treats `not_found_after_exhaustive_search` as an honest valid outcome.

### 2.8 Claim-Evidence Tracking, Citation Verification & Hallucination Guards
- **Citation Verification Chain (`cite.md:25-185`):** Strict priority `CVF/NeurIPS/ICLR golden proceedings (+ parallel DBLP content cross-check & pages/volume/DOI enrichment) → DBLP (>90% Jaccard title overlap; skips CoRR) → arXiv → CrossRef → S2 (tagged "verify manually") → explicit unverified failure`. Every `.bib` entry is tagged with `source_tag` and logged in `cite/cite-log.json` (`cite.md:208-221`).
- **Hallucination Guards:**
  - Iron Rules #1, #2, #5, #6, #7 (`SKILL.md:227-233`): zero citations from memory, no filling metadata from model knowledge, no trusting AlphaXiv AI summaries, domain skills cannot invent factual claims without paper/API backing.
  - Programmatic acceptance filtering in `iclr_bibtex.py:244-348` and `neurips_bibtex.py:455-528` prevents the notorious failure mode of citing rejected/withdrawn OpenReview submissions as accepted conference proceedings.
  - `write.md:65-75,150-151` mandates every `\cite{key}` cross-checks against `cite-log` and no quantitative claim lacks a traceable paper ID or API response.
- **Limitation on Claim-Evidence Tracking:** Enforcement during `read`, `discuss`, and `write` is purely prompt-level (`SKILL.md`, `write.md`, `discuss.md` `findings[].evidence: "paper_id"`) — there is **no automated code verifier** (no `bibvet`/`refchecker` runner, no regex/AST LaTeX citation cross-checker, no page/quote-span anchoring, and no data/code-traceable statistical recomputation).

### 2.9 Multi-Agent Roles & Cross-Model Collaboration
- **Parallel Search Subagents (`discover.md:26-74`):** Dispatched via external `superpowers:dispatching-parallel-agents` skill (Agent 1: S2 scripts; Agent 2: AlphaXiv 3-tool MCP batch), each bounded by a **6-element Task Brief** (`GOAL`, `DELIVERABLE`, `EVIDENCE`, `CONSTRAINTS`, `DONE WHEN`, `EXCLUSIONS`, `SKILL.md:357-417`).
- **Cross-Model Collaboration via Codex MCP (`SKILL.md:304-356`):** Uses `mcp__codex__codex` at **10 explicit lifecycle checkpoints** in three distinct modes: **Co-thinker** (divergent assumption surfacing & turn-level discussion forks), **Adversarial reviewer** (novelty check, reviewer simulation, significance, experiment design, convergence, abstract/intro AC desk-reject check, related-work coverage/fairness), and **Cold reader** (zero-context 2-sentence simplicity test). Explicitly rejects score-chasing loops (`SKILL.md:353`) and degrades gracefully to Claude-only if Codex MCP is unavailable (`SKILL.md:355`).

### 2.10 Writing, Review & Rebuttal
- **Section Writing (`write.md:1-198`):** Supports `abstract`, `introduction`, `related-work`, `method`, `experiments`, `conclusion`, `discussion`, and custom sections in LaTeX (auto-detected if `*.tex`/`*.bib` exist), Markdown, or Notion (via Notion MCP). Injects `ml-paper-writing` + domain skills + `humanizer` style pass (`write.md:50-81`).
- **Triple Review Gate (`write.md:83-114`):** Abstract/intro reviewed from 3 personas (Reviewer: technical rigor; AC/SAC: novelty/significance/concurrent work; Senior Researcher: impact/elegance) + Codex AC desk-reject check.
- **Related-Work Coverage & Fairness Check (`write.md:116-133`):** Claude + Codex audit missing landscape papers, characterization accuracy, and positioning honesty.
- **Cross-Section Consistency Check (`write.md:135-145`):** Scans `method`/`experiments`/`conclusion`/`discussion` against intro contributions, abstract SOTA claims, and method/dataset assumptions.
- **Rebuttal:** No dedicated rebuttal-writing phase (only OpenReview rebuttal *reading* for surveyed papers, `SKILL.md:68,120`, plus brief reviewer-response advice inside vendored `20-ml-paper-writing/references/reviewer-guidelines.md`).

### 2.11 CLI Ergonomics, Workspace & Cross-Platform / Cross-Brain Support
- **Zero-Dependency Runtime Scripts:** All 21 Python 3.9+ scripts under `skills/research/scripts/` use stdlib only (`urllib`, `json`, `sqlite3`, `re`, `pathlib`, `unicodedata`, `html`) — no `pip`/`uv` install required (`README.md:144`, `CLAUDE.md:29`).
- **Workspace & Crash/Compaction Recovery (`SKILL.md:34-53,142-191`):** Persists structured JSON artifacts and phase checkpoints (`checkpoints/{phase}_{timestamp}.json`, including mid-discussion checkpoints after Phases 2 and 4) in `.research-workspace/sessions/{slug}/` to survive context compaction.
- **Cross-Platform / Cross-Brain Limitations:**
  - **Claude Code–locked:** Packaged strictly as a Claude Code plugin (`.claude-plugin/marketplace.json`), reads secrets from `.claude/settings.json`, relies on Claude-specific `mcp__claude_ai_alphaXiv__*` and `mcp__codex__codex` tool names, and invokes unbundled Claude Code skills (`superpowers:dispatching-parallel-agents`, `superpowers:verification-before-completion`, `superpowers:systematic-debugging`, `humanizer`, `SKILL.md:237-238,467-469`).
  - **POSIX-biased rate limiter:** `_common.py:31-32` hardcodes `/tmp/.s2_rate_limit` and `/tmp/.dblp_rate_limit` (breaks on Windows unless `/tmp` exists).

### 2.12 Tests, Evals & CI
- **14 test suites (`tests/test_*.py`):** 1 static structure check (`test_structure.py`), 1 offline SQLite smoke check (`test_quality_eval.py`), and 12 live-API integration/regression suites. The 3 venue BibTeX suites (`test_cvf_bibtex.py`, `test_iclr_bibtex.py`, `test_neurips_bibtex.py`) are notably thorough (107 positive + 31 negative cases across decades and OpenReview rejection edge cases).
- **Trigger Evals (`evals/trigger_evals.json:1-75`):** 10 well-crafted positive/negative routing cases, but no automated harness executes them.
- **CI Gap:** `.github/workflows/` ONLY runs the weekly vendor subtree updater (`update-ai-research-skills.yml`) — there is **no CI workflow running `test_structure.py`, `sync-skill-router.py --check`, or unit tests on push/PR**.

---

## 3. Weaknesses, Bugs & Missing Safeguards

1. **No Mechanical Verification of Prose, Citations, or Experiments:** Despite strong "Zero Hallucination" Iron Rules, there is zero programmatic verification of final `.tex`/`.bib` drafts (no BibTeX parser/linter, no `bibvet`/`refchecker`, no automated check that every `\cite{}` exists in `cite-log.json`, no code-traceable numerical verification for experimental claims). Composite ranking in `discover.md:141-158` is also done mentally by the LLM rather than in Python!
2. **Venue Substring-Match Collisions & Broken JSON Formatting:**
   - `venue_info.py:31-56`, `ccf_lookup.py:23-35`, and `if_lookup.py:30-34` use raw `LIKE '%name%'` with no exact-match priority and no SQL wildcard escaping (`%`/`_`). `venue_info.py` picks `ccf[0]` (arbitrary order) and `impact[0]` (highest IF of any substring match) — short queries like `"AI"` or `"Nature"` can match unrelated higher-IF journals (`"Brain"`, `"Nature Reviews..."`).
   - `ccf_lookup.py:43-44` and `if_lookup.py:43-44` print multiple consecutive pretty-printed JSON objects (invalid single JSON document, not JSONL).
3. **Proprietary Data Licensing & Provenance Risk:** `skills/research/data/impact_factor.sqlite3` bundles 19,727 JCR/CAS records with zero source/licence attribution inside an MIT repository.
4. **Code Standard Drift & Unchecked Script Bugs:**
   - `cvf_bibtex.py`, `iclr_bibtex.py`, and `neurips_bibtex.py` (~1,500 lines combined) bypass `_common.py` completely (violating `CONTRIBUTING.md:123-124`), duplicate helpers, and spoof Chrome 131 UA strings (`iclr_bibtex.py:46-49`, `neurips_bibtex.py:43-46`) to evade OpenReview's bot filter.
   - `_common.py:67-82` uses an unlocked `/tmp` file with integer-second timestamps (racy under parallel subagents, no 429 retry/backoff, `/tmp` symlink risk, non-Windows path).
   - `s2_citations.py:33`, `s2_references.py:33`, and `author_info.py:30` interpolate IDs into URL paths without `urlencode()` (breaks on DOI IDs containing `/`).
   - `s2_citations.py:37-43`, `s2_references.py:37-43`, `s2_recommend.py:58-60`, `s2_snippet.py:48-50`, and `s2_match.py:39-40` exit 0 with empty stdout on empty responses (violating `CONTRIBUTING.md:47`).
   - `s2_snippet.py:29` emits raw `corpusId` under `"paper_id"` without the `CorpusId:` prefix required by S2 Graph endpoints.
   - `cvf_bibtex.py:44` hardcodes `ICCV_YEARS = set(range(2013, 2030, 2))` (will silently break after 2029) and uses a 1-level-nested regex for BibTeX titles (`cvf_bibtex.py:68`).
5. **Ad-Hoc Credentialed OpenReview One-Liners (`SKILL.md:107-124`):** Rather than a vetted Python script, OpenReview authentication/fetching tells Claude to run ad-hoc `python3 -c "..."` snippets using plaintext `OPENREVIEW_USER`/`OPENREVIEW_PASS` stored in `.claude/settings.json`.
6. **External Unbundled Dependencies & Documentation Drift:**
   - Relies on external skills (`humanizer`, `superpowers:*`) not bundled in the repo (`SKILL.md:237-238,467-469`).
   - `SKILL.md:461` references nonexistent `init.py` (missed by `test_structure.py:18` because it lacks the `scripts/` prefix); `SKILL.md:433-448` omits `cvf/iclr/neurips_bibtex.py`; `SKILL.md:489` still asks users to separately install `AI-Research-SKILLs`; `skill-router.md:129-133` uses wrong directory basenames instead of manifest keys.
   - Hardcodes author's personal bilingual quirk ("For uncommon vocabulary (GRE-level), add Chinese translation in parentheses", `SKILL.md:427`, `read.md:98`, `write.md:198`).
7. **Test Suite Gaps:** Zero mocked unit tests; no CI test runner; `author_info.py`, `arxiv_bibtex.py`, and `s2_recommend.py` have **no tests at all**; `test_quality_eval.py` and `test_s2_batch.py` lack content assertions; `tests/_bibtex.py:63-65` counts network failures as `PASS` (`r.ok(... SKIP)`), masking live outages.
8. **AI/ML Monoculture:** All 21 skill categories, venue BibTeX fetchers (CVF/NeurIPS/ICLR), and AlphaXiv/OpenReview integrations assume ML/CS conference papers — weak for biomedical, clinical, physics, social science, or journal-centric Q1 research.

---

## 4. Standout Ideas Worth Considering for Q1 Research OS

1. **Triple-Layer OpenReview Acceptance Gate (`scripts/iclr_bibtex.py:244-348`, `scripts/neurips_bibtex.py:455-528`):** Requiring exact `venueid`, positive venue-string allowlist (`Poster|Oral|Spotlight`), AND rejecting `@misc` BibTeX entries before accepting an OpenReview citation is a surgical, production-tested defense against citing rejected/withdrawn preprints as published proceedings.
2. **Golden Proceedings + Parallel DBLP Content Cross-Check & Enrichment (`phases/cite.md:113-153`):** Separating *format authority* (official venue proceedings BibTeX: CVF, NeurIPS, ICLR) from *metadata integrity & enrichment* (DBLP cross-check for title/author/year/venue mismatch + supplementing missing pages/volume/DOI, while replacing DBLP `CoRR` entries with official `arxiv.org/bibtex/{id}`).
3. **DBLP Dual-Host Failover with HTML-as-200 Detection (`scripts/_common.py:169-190`):** Checking `_looks_like_html()` on HTTP 200 responses and falling back from `dblp.org` to `dblp.uni-trier.de` (while treating 404 as definitive) cleanly handles DBLP's frequent soft outages.
4. **AlphaXiv arXiv-ID Normalization + Batch S2 Hydration (`phases/discover.md:68,102-117`):** Catching zero-stripped vs zero-padded arXiv IDs before deduplication and batch-hydrating non-S2 hits via `ARXIV:<id>` prevents secondary sources from being unfairly penalized for missing citation/venue metadata.
5. **Real OpenReview Reviews Over Simulated Objections (`SKILL.md:103-130`, `phases/discuss.md:121-126`):** Caching real peer reviews, meta-reviews, decisions, and rebuttals for closely related papers and grounding reviewer simulation in *actual historical objections* (should be implemented as a dedicated script rather than ad-hoc `python3 -c`).
6. **Zero-Context Cold-Reader Simplicity Test & Non-Score-Chasing Cross-Model Protocol (`SKILL.md:304-356`, `phases/discuss.md:183-191`):** Sending only the 2-sentence pitch with zero conversation history to a second model/agent to verify standalone clarity, and explicitly rejecting "iterate until LLM score ≥ N" loops.
7. **Structured 8-Rung Search Escalation Protocol & Attempt Ledger (`SKILL.md:240-302`):** Classifying retrieval failures (`indexing_lag`, `version_drift`, `query_drift`, etc.), escalating from cheapest to widest strategies, logging every attempt as structured JSON, and formalizing `not_found_after_exhaustive_search` as a legitimate outcome.
8. **6-Element Task Brief for Subagent Delegation (`SKILL.md:357-417`):** Enforcing `GOAL / DELIVERABLE / EVIDENCE / CONSTRAINTS / DONE WHEN / EXCLUSIONS` keeps subagent context tight and prevents scope drift.
9. **O(1) Manifest-Driven Internal Skill Routing + Automated Upstream Subtree Sync (`phases/skill-router.md:48-65`, `.github/scripts/sync-skill-router.py`):** Exposing a clean single entry point while loading specialized domain skills on demand via a generated JSON manifest keeps agent tool/context overhead low.
10. **Session Paper Cache with 404 Caching & Mid-Phase Checkpoints (`SKILL.md:54-101,142-191`):** Caching raw paper artifacts (and negative 404 results with TTL) plus incremental checkpoints protects long research sessions against context compaction and rate limits.
