# Competitor Audit: `foundry-research`

## Metadata & Licensing

| Field | Value |
|---|---|
| **Repository URL** | `https://github.com/foundry-works/foundry-research` (`.git/config:7`) |
| **Commit SHA** | `16249598774c2d284ba7725f112326c055b29c0d` |
| **Commit Date** | `2026-04-21` |
| **Plugin Version** | `1.2.1` (`.claude-plugin/plugin.json:4`; `CHANGELOG.md:5` covers up to `1.2.0`) |
| **Author** | Tyler Burleigh (`.claude-plugin/plugin.json:6-9`) |
| **Repository Licence** | **MIT License**, Copyright (c) 2025-2026 Tyler Burleigh (`LICENSE:1-21`) |
| **Vendor / Runtime Dependency Licences** | No vendored third-party source trees. Runtime Python dependencies (`skills/deep-research/requirements.txt:1-5`) are `requests` (Apache-2.0), `beautifulsoup4` (MIT), `pypdf` (BSD-3-Clause), `yfinance` (Apache-2.0), and **`pymupdf4llm`** (AGPL-3.0 / commercial via PyMuPDF/MuPDF). Note: although the plugin repository itself is MIT, executing the default PDF conversion tier imports `pymupdf4llm`/`fitz` (AGPL-3.0) unless omitted in favor of `pypdf`/`pdftotext` (`scripts/_shared/pdf_utils.py:165-256`). |
| **Files Audited** | **102 / 102** non-`.git` files read in full (0 binary/skipped files). |

---

## Complete File Inventory (102 Files Read)

| path | lines | one-line takeaway |
|---|---:|---|
| `.claude-plugin/marketplace.json` | 16 | Claude Code marketplace catalog manifest pointing to plugin root (`foundry-works`, MIT, v1.0.0). |
| `.claude-plugin/plugin.json` | 18 | Claude Code plugin metadata (`foundry-research` v1.2.1, MIT); auto-discovers agents, skills, and hooks. |
| `.env.example` | 37 | Environment template for 5 web search keys, 8 academic keys/emails, `ANNAS_SECRET_KEY`, and `DEEP_RESEARCH_DISABLED_SOURCES`. |
| `.gitignore` | 47 | Ignores venvs, `deep-research-*/` session dirs, `.deep-research-session`, `.env`, `PLAN*.md`, and local settings. |
| `CHANGELOG.md` | 45 | Release history v1.0.0–v1.2.0 detailing structured evidence layer, split claim-extractor/verifier, 1-claim shards, and 15KB handoff. |
| `CLAUDE.md` | 21 | Contributor notes plus Claude Code plugin gotchas (nested `hooks.json`, unsupported agent frontmatter fields, version cache). |
| `LICENSE` | 21 | MIT License text (Copyright 2025-2026 Tyler Burleigh). |
| `PRINCIPLES.md` | 61 | Ten architectural design principles ("Build capabilities, not factories", "Teach why, not what", "Right-sized structure"). |
| `README.md` | 197 | User overview of 5-phase research pipeline, 10 subagents, 19+ providers, grey-source opt-out, and GLM-5.1 compatibility. |
| `agents/brief-writer.md` | 87 | Opus subagent generating `brief.json` with 3–7 questions requiring at least one tradeoffs and one adversarial question. |
| `agents/claim-extractor.md` | 100 | Sonnet subagent extracting 5–10 load-bearing claims (numbers > conclusions > absence) and matching against `evidence_units`. |
| `agents/claim-verifier.md` | 74 | Sonnet notes/evidence-only 1-claim-per-shard verifier (no web search, no report read) returning 4-level groundedness verdicts. |
| `agents/findings-logger.md` | 80 | Haiku per-question parallel extractor querying `evidence_units`, reading `notes/`, and logging linked findings without duplication. |
| `agents/report-reviser.md` | 164 | Opus `Edit`-only reviser (no `Write`, no full `sources/*.md`) handling `co_located_with` atomic edits with 80-char snippet proofs. |
| `agents/research-reader.md` | 176 | Haiku 1-source-per-agent deep reader emitting `evidence/src-NNN.json` (3–8 units w/ line spans) + `notes/src-NNN.md` + JSON manifest. |
| `agents/source-acquisition.md` | 562 | Opus search/download orchestrator absorbing ~120K tokens of raw search JSON, running bidirectional citation chasing, triage, and recovery. |
| `agents/style-reviewer.md` | 152 | Sonnet plain-language editor auditing 5 judgment + 2 mechanical dimensions while preserving scientific hedging and citations. |
| `agents/synthesis-reviewer.md` | 121 | Sonnet integrity auditor checking 5 dimensions (contradictions, unsupported claims, secondary-only, context, citations) with strict high-severity calibration. |
| `agents/synthesis-writer.md` | 139 | Opus theme-based writer reading `synthesis-handoff.json` + `notes/` + metadata, running `dedup-references`, writing `draft.md`. |
| `docs/architecture.md` | 157 | High-level system architecture: orchestrator-subagent context isolation, SQLite state, and artifact flow. |
| `docs/configuration.md` | 105 | Configuration reference for `.env` keys, rate limits, web-provider probe order, and `DEEP_RESEARCH_DISABLED_SOURCES`. |
| `docs/examples/README.md` | 27 | Index and description of the two bundled example deep-research synthesis reports. |
| `docs/examples/llm-confidence.md` | 326 | Example synthesis report on LLM confidence calibration (23 deep reads, 76 findings; notably skips ref `[8]` in References). |
| `docs/examples/uncanny-valley.md` | 393 | Example synthesis report on the uncanny valley (21 deep reads, 143 abstract-only separated into `Further Reading`). |
| `docs/grey-sources.md` | 108 | Documentation of Anna's Archive and Sci-Hub fallback channels, dynamic mirror discovery, and opt-out mechanism. |
| `docs/potential-providers.md` | 101 | Backlog of candidate search providers (Google Scholar, IEEE, Springer, ERIC, Patents, etc.) not yet implemented. |
| `docs/providers.md` | 66 | Reference matrix of the 19 implemented academic, web, community, and financial search providers. |
| `docs/structured-evidence-layer.md` | 482 | Design spec for `evidence_units` + `finding_evidence`, reader dual output, 15KB handoff compaction, and 1-claim verification. |
| `docs/vision-cumulative.md` | 533 | Unimplemented roadmap for persistent cross-session cumulative knowledge bases and entity graphs. |
| `docs/web-research-intelligence.md` | 224 | Unimplemented roadmap for intelligent web research routing, query planning, and link traversal. |
| `hooks/bootstrap-venv.sh` | 15 | SessionStart hook wrapper that invokes `skills/deep-research/bootstrap-venv.sh` silently. |
| `hooks/hooks.json` | 14 | Claude Code SessionStart hook definition bootstrapping the plugin Python virtualenv. |
| `pyproject.toml` | 19 | Minimal Python project config (pytest testpaths, python >=3.10). |
| `pyrightconfig.json` | 9 | Pyright basic type-check configuration targeting `scripts/`. |
| `ruff.toml` | 23 | Ruff linter rules (E, F, W, I, UP; line-length 120). |
| `scripts/_shared/__init__.py` | 0 | Empty package marker for `scripts/_shared`. |
| `scripts/_shared/config.py` | 170 | `.env` loader (repo/home/cwd precedence), API key getters, disabled-source parser, and cross-platform polite User-Agent. |
| `scripts/_shared/doi_utils.py` | 138 | DOI normalization, URL-prefix stripping, arXiv-DOI detection, and regex extraction from strings/text. |
| `scripts/_shared/evidence_helpers.py` | 47 | Shared canonical enums (`CLAIM_TYPES`, `RELATIONS`, `EVIDENCE_STRENGTHS`, `PROVENANCE_TYPES`) and ID validation helpers. |
| `scripts/_shared/html_extract.py` | 107 | BeautifulSoup HTML-to-Markdown extractor stripping nav/script/footer boilerplate and normalizing headings/paragraphs. |
| `scripts/_shared/http_client.py` | 140 | Rate-limited `requests.Session` wrapper with exponential backoff, Retry-After handling, jitter, and per-host bucket calls. |
| `scripts/_shared/metadata.py` | 490 | Canonical source metadata normalizer, author formatting, DOI/arXiv/title-fingerprint dedup keys, and JSON-sidecar I/O. |
| `scripts/_shared/mirrors.py` | 346 | Dynamic Anna's Archive and Sci-Hub mirror discovery via live Wikipedia scraping + shared `/tmp` JSON cache + health probe. |
| `scripts/_shared/output.py` | 111 | Standardized JSON stdout envelope (`status`/`error`/`results`) that always exits `0` to prevent parallel tool cancellation. |
| `scripts/_shared/pdf_utils.py` | 456 | Subprocess-isolated 3-tier PDF→MD converter (`pymupdf4llm` → `pypdf` → `pdftotext`) with 2GB `RLIMIT_AS`, 60s timeout, TOC/heading synthesis. |
| `scripts/_shared/quality.py` | 370 | Extraction quality analyzer: paywall/stub signatures, garbled-char/ligature scoring, and 5-signal weighted `check_content_mismatch`. |
| `scripts/_shared/rate_limiter.py` | 173 | Cross-process SQLite WAL token-bucket rate limiter (`BEGIN IMMEDIATE`, glob domain matching, jittered retry wait). |
| `scripts/_shared/state_client.py` | 84 | Lightweight subprocess bridge (`call_state`) allowing `search.py`/`download.py`/`enrich.py` to invoke `state.py` without circular imports. |
| `scripts/download.py` | 1728 | Multi-channel source acquisition engine (7-tier OA+grey cascade, early page-1 mismatch abort, HTML/PDF extract, local ingest, batch sync). |
| `scripts/enrich.py` | 442 | Batch metadata & citation enrichment via Crossref, OpenAlex, Semantic Scholar, and Unpaywall for existing session sources. |
| `scripts/providers/__init__.py` | 42 | Registry mapping 19 provider slugs to provider modules and categories (academic, web, community, financial). |
| `scripts/providers/arxiv.py` | 437 | arXiv Atom API + OAI-PMH category search provider with date/sort filtering and PDF/abstract normalization. |
| `scripts/providers/biorxiv.py` | 283 | bioRxiv/medRxiv API provider (date-window fetch + client-side keyword/DOI lookup; supports `--server medrxiv`). |
| `scripts/providers/core.py` | 258 | CORE open-access repository search API provider (keyword, DOI, full-text URLs; unused `--open-access-only` flag). |
| `scripts/providers/crossref.py` | 238 | Crossref Works API provider (keyword, DOI lookup, author/date filters; bug in `--subject` mapping to `has-abstract:true`). |
| `scripts/providers/dblp.py` | 249 | DBLP CS bibliography search (publication/author/venue modes) with automatic primary-to-Trier mirror failover. |
| `scripts/providers/edgar.py` | 385 | SEC EDGAR full-text EFTS search, company filings lookup, and XBRL financial facts extraction. |
| `scripts/providers/exa.py` | 152 | Exa neural/keyword web search + optional content highlights provider. |
| `scripts/providers/gensee.py` | 95 | GenSee web search API provider returning snippets and URLs. |
| `scripts/providers/github.py` | 288 | GitHub REST API search across repositories, code, issues, and README retrieval. |
| `scripts/providers/hn.py` | 175 | Hacker News Algolia search + item comment-tree flattening and outbound link extraction. |
| `scripts/providers/linkup.py` | 171 | Linkup web search + URL fetch provider with depth control (`standard`/`deep`). |
| `scripts/providers/openalex.py` | 332 | OpenAlex works search, abstract inverted-index reconstruction, and citation traversal (`cited_by`/`references` filters). |
| `scripts/providers/opencitations.py` | 270 | OpenCitations Index + Meta API forward/backward citation traversal with `timespan` and journal/author self-citation flags. |
| `scripts/providers/perplexity.py` | 151 | Perplexity Search API provider returning structured web search results and snippets. |
| `scripts/providers/pubmed.py` | 530 | NCBI Entrez PubMed provider (ESearch/ESummary/EFetch XML, MeSH terms, PMC IDs, ELink citing/related papers). |
| `scripts/providers/reddit.py` | 251 | Reddit public JSON search, subreddit browsing, and nested comment tree extraction. |
| `scripts/providers/semantic_scholar.py` | 250 | Semantic Scholar Graph API search, paper details, references, citations, and OpenAccess PDF URLs (rate limit hardcoded to 1.0 req/s). |
| `scripts/providers/tavily.py` | 191 | Tavily web search + batch URL content extraction (`--extract-urls`). |
| `scripts/providers/yfinance_provider.py` | 283 | Yahoo Finance market/financials/news/analyst-recommendation provider via `yfinance`. |
| `scripts/search.py` | 432 | Unified CLI dispatcher across 19 providers with `--probe-web`, `--compact`, `--brief-keywords`, and automatic SQLite state ingestion. |
| `scripts/state.py` | 4710 | Monolithic SQLite WAL session state engine: schema, dedup, evidence units, 15KB handoff, `recover-failed`, `validate-content`, `validate-edits`, `dedup-issues`, `dedup-references`, `convert-pdfs`, `enrich-metadata`. |
| `scripts/triage-relevance` | 268 | Headless batch relevance scorer invoking `claude -p --model haiku` on untriaged abstracts and writing triage scores back to SQLite. |
| `skills/deep-research-revision/SKILL.md` | 363 | Phase 5 multi-reviewer + split claim-verification + mechanical edit-validation revision orchestrator (max 2 iterations). |
| `skills/deep-research/REFERENCE.md` | 127 | Compact CLI syntax and report formatting reference loaded by orchestrator and subagents. |
| `skills/deep-research/SKILL.md` | 386 | Main 5-phase deep-research orchestrator skill (Brief → Acquisition → Reading/Gap → Synthesis → Revision) with strict context-hygiene rules. |
| `skills/deep-research/bootstrap-venv.sh` | 26 | Creates `.venv` inside plugin dir and installs `requirements.txt` idempotently. |
| `skills/deep-research/download` | 9 | Thin bash shim forwarding to plugin `.venv` `scripts/download.py`. |
| `skills/deep-research/enrich` | 9 | Thin bash shim forwarding to plugin `.venv` `scripts/enrich.py`. |
| `skills/deep-research/requirements.txt` | 5 | Five pip dependencies: `requests`, `beautifulsoup4`, `pymupdf4llm`, `pypdf`, `yfinance`. |
| `skills/deep-research/search` | 9 | Thin bash shim forwarding to plugin `.venv` `scripts/search.py`. |
| `skills/deep-research/setup.sh` | 9 | Manual setup wrapper invoking `bootstrap-venv.sh`. |
| `skills/deep-research/state` | 8 | Thin bash shim forwarding to plugin `.venv` `scripts/state.py`. |
| `skills/deep-research/triage-relevance` | 9 | Thin bash shim forwarding to plugin `.venv` `scripts/triage-relevance`. |
| `skills/improve/SKILL.md` | 191 | Cross-session pattern-mining skill turning `reflection.json` archives into `PLAN.md` + `PLAN-CHECKLIST.md` architectural upgrades. |
| `skills/reflect/SKILL.md` | 533 | 3-layer session evaluation skill (deterministic metrics → contextual audit → 6-dimension weighted scoring) writing `reflection.json`. |
| `skills/reflect/scripts/metrics.py` | 476 | Deterministic Layer 1 session metrics calculator reading SQLite DB, brief, report, and revision artifacts. |
| `tests/__init__.py` | 0 | Empty package marker for `tests/`. |
| `tests/conftest.py` | 10 | Pytest path bootstrap adding `scripts/` to `sys.path`. |
| `tests/helpers.py` | 33 | Shared test helpers for capturing JSON stdout output from exit-0 CLI functions. |
| `tests/test_dedup.py` | 312 | Unit tests for source deduplication (DOI, arXiv ID, normalized title+year, fuzzy matching, metadata merge). |
| `tests/test_deduplicate_findings.py` | 162 | Unit tests for Jaccard finding deduplication and cross-question evidence merging in `state.py`. |
| `tests/test_financial.py` | 791 | Mocked unit tests for SEC EDGAR (`edgar.py`) and Yahoo Finance (`yfinance_provider.py`) providers. |
| `tests/test_http.py` | 221 | Unit tests for `HttpClient` retries, 429 `Retry-After`, timeout handling, and rate-limiter integration. |
| `tests/test_metadata.py` | 392 | Unit tests for metadata normalization, author parsing, identifier extraction, and sidecar serialization. |
| `tests/test_metrics.py` | 220 | Unit tests for `skills/reflect/scripts/metrics.py` deterministic report/DB metrics extraction. |
| `tests/test_provider_format.py` | 177 | Schema-consistency tests verifying normalized output fields across providers. |
| `tests/test_providers.py` | 1446 | Mocked unit tests covering 14+ academic/web/community providers (incl. DBLP failover, OpenCitations self-citation flags). |
| `tests/test_quality.py` | 226 | Unit tests for paywall detection, PDF garble metrics, and 5-signal content mismatch scoring. |
| `tests/test_rate_limiter.py` | 217 | Unit tests for SQLite WAL token bucket, glob domain matching, concurrency safety, and refill timing. |
| `tests/test_shared.py` | 241 | Unit tests for `config.py`, `doi_utils.py`, `html_extract.py`, `output.py`, and `pdf_utils.py` helpers. |
| `tests/test_state.py` | 852 | End-to-end subprocess tests for `state.py`: init, add-source, evidence ingestion, 15KB handoff compaction, and audit warnings. |

---

## Deep Architecture & Capabilities Breakdown

### 1. System Architecture & Context-Hygiene Engineering
- **Five-phase orchestrated pipeline** (`skills/deep-research/SKILL.md:20-340`, `docs/architecture.md:1-157`):
  1. **Phase 1 — Research Brief**: `brief-writer` (Opus) creates `brief.json` with 3–7 focused questions and explicitly mandates at least one **tradeoffs/alternatives** question and one **adversarial/skeptical** question (`agents/brief-writer.md:48-71`).
  2. **Phase 2 — Source Acquisition**: Single `source-acquisition` (Opus) subagent executes all searches, citation chases, triage, downloads, recovery, and content validation, absorbing ~120K tokens of raw JSON search output so the orchestrator never sees raw results (`agents/source-acquisition.md:1-45`, `docs/architecture.md:38-55`).
  3. **Phase 3 — Reading, Evidence Extraction & Gap Analysis**: Parallel 1-source-per-agent `research-reader` (Haiku) subagents produce both structured JSON evidence units (`evidence/src-NNN.json`) and concise Markdown notes (`notes/src-NNN.md`), returning JSON-only manifests (`agents/research-reader.md:10-25,146-176`). Parallel per-question `findings-logger` (Haiku) agents map evidence to questions (`agents/findings-logger.md:1-80`). A hard-gated gap check determines whether to launch a gap-mode acquisition pass: gap mode can only be skipped if every question has `>= 2` deep reads AND `0` unread papers with `> 100` citations (`skills/deep-research/SKILL.md:159-165`).
  4. **Phase 4 — Synthesis**: `state summary --write-handoff` exports a **15KB-bounded** `synthesis-handoff.json` (`scripts/state.py:351-404,1939-2035`), which `synthesis-writer` (Opus) combines with `notes/`, `sources/metadata/`, and `journal.md` to write `draft.md` (not `report.md`, working around a Claude Code restriction on subagent writes to `report.md`, `agents/synthesis-writer.md:64`).
  5. **Phase 5 — Multi-Reviewer Revision & Claim Verification**: Delegated to `skills/deep-research-revision/SKILL.md:1-363` (max 2 iterations, `SKILL.md:17-22`), coordinating `synthesis-reviewer`, `style-reviewer`, `claim-extractor`, sharded `claim-verifier`, and `Edit`-only `report-reviser`.
- **Mandatory 30-line pre-read check**: Orchestrator and subagents are explicitly instructed to inspect the first 30 lines of large files before full reads (`skills/deep-research/SKILL.md:96-101`).
- **Parallel-safe exit-0 CLI contract**: `scripts/_shared/output.py:50-87` returns structured `{"status": "ok"|"error", ...}` JSON on stdout and **always exits `0`** (`sys.exit(0)` at `output.py:86`) because a non-zero exit code in Claude Code cancels sibling parallel Bash tool calls (`output.py:56-62`).

### 2. Paper Search & Multi-Provider Acquisition / Mirrors / Rate Limiting
- **19 search providers** registered in `scripts/providers/__init__.py:6-26` and dispatched via `scripts/search.py:44-432`:
  - **Academic (9)**: Semantic Scholar (`semantic_scholar.py`), OpenAlex (`openalex.py`), arXiv (`arxiv.py`, Atom + OAI-PMH categories), PubMed (`pubmed.py`, ESearch/EFetch XML + MeSH + PMC + ELink), bioRxiv/medRxiv (`biorxiv.py`), Crossref (`crossref.py`), CORE (`core.py`), DBLP (`dblp.py`, with automatic failover from `dblp.org` to Trier mirror `dblp.uni-trier.de` at `dblp.py:19-45`), OpenCitations (`opencitations.py`).
  - **Web (5)**: Tavily (`tavily.py`, includes `--extract-urls`), Perplexity (`perplexity.py`), Linkup (`linkup.py`, includes URL fetch), Exa (`exa.py`), GenSee (`gensee.py`). `search.py --probe-web` tests configured web providers in priority order (`search.py:211-249`).
  - **Community (3)**: GitHub (`github.py`), Reddit (`reddit.py`), Hacker News (`hn.py`, Algolia + recursive comment tree flattening & outbound URL extraction at `hn.py:88-145`).
  - **Financial (2)**: SEC EDGAR (`edgar.py`, EFTS search + XBRL facts), Yahoo Finance (`yfinance_provider.py`).
- **7-tier download cascade** (`scripts/download.py:46,987-1086`):
  1. `openalex` (OA PDF URL via OpenAlex API)
  2. `unpaywall` (OA PDF location via Unpaywall API)
  3. `arxiv` (direct arXiv PDF)
  4. `pmc` (PubMed Central / Europe PMC PDF)
  5. `osf` (OSF / PsyArXiv preprint resolution)
  6. `annas` (Anna's Archive fast-download API if `ANNAS_SECRET_KEY` set, else HTML scrape via discovered mirror)
  7. `scihub` (Sci-Hub PDF scrape via discovered mirror)
  - Followed by DOI landing-page HTML extraction fallback (`download.py:1076-1086`).
- **Dynamic mirror discovery for shadow libraries** (`scripts/_shared/mirrors.py:15-346`): Scrapes live Wikipedia infoboxes/pages (`mirrors.py:34-42,75-93`) for current Anna's Archive and Sci-Hub domains, probes them, and caches working URLs in `/tmp/deep-research-mirror-cache.json` (`mirrors.py:52`) with TTL expiry.
- **Cross-process SQLite WAL token-bucket rate limiter** (`scripts/_shared/rate_limiter.py:76-168`): Uses a shared SQLite database in WAL mode with atomic `BEGIN IMMEDIATE` and single-statement token debit (`UPDATE buckets SET tokens = ... WHERE tokens >= 1.0`), supporting wildcard/glob domains like `sci-hub.*` (`rate_limiter.py:50-75`), plus exponential backoff (`2s` → `30s`) with full `[50%, 150%]` jitter (`http_client.py:67-115`).
- **Provider failure adaptation & channel circuit breakers**:
  - `source-acquisition.md:130-145` stops querying a provider after 2 consecutive zero-result searches.
  - `state recover-failed` (`scripts/state.py:2983-3278`) tracks per-channel outcomes and auto-skips any recovery channel that records `0` successes after `5` attempts (`state.py:3097-3102`).
- **Headless LLM relevance triage** (`scripts/triage-relevance:1-268`): Queries untriaged sources in SQLite, batches titles/abstracts against `brief.json`, invokes `claude -p --model haiku` (`triage-relevance:117-120`), and records numeric relevance scores & exclusion flags back to the DB before downloading PDFs.

### 3. Citation Snowballing & Metadata Enrichment
- **Mandatory bidirectional citation chasing** (`agents/source-acquisition.md:148-205`): After initial sweeps, `source-acquisition` identifies high-impact seed papers and runs both backward (`--references`) and forward (`--cited-by`) traversals across Semantic Scholar (`semantic_scholar.py:155-205`), OpenAlex (`openalex.py:240-275`), OpenCitations (`opencitations.py:105-215`, uniquely surfacing `timespan`, `self_citation_journal`, and `self_citation_author`), and PubMed ELink (`pubmed.py:350-420`). Enforces a **25% citation-chasing ratio gate** (`source-acquisition.md:196-205`, also audited in `skills/reflect/scripts/metrics.py:124-135`).
- **Batch enrichment (`scripts/enrich.py:1-442`)**: Enriches stored sources with DOIs, abstracts, citation counts, venues, and OA URLs by querying Crossref, OpenAlex, Semantic Scholar, and Unpaywall, then updating SQLite + JSON sidecars.
- **Deduplication**: Multi-key deduplication across normalized DOI, arXiv ID, and normalized `(title, year)` / fuzzy title matching (`scripts/_shared/metadata.py:220-340`, `scripts/state.py:720-835`, verified in `tests/test_dedup.py:1-312`).

### 4. PDF / Full-Text Reading & Extraction Quality Scoring
- **Subprocess-isolated 3-tier PDF converter** (`scripts/_shared/pdf_utils.py:51-60,165-256,328-455`):
  - Runs each conversion inside an isolated child subprocess with **2GB `RLIMIT_AS`** memory limit (`pdf_utils.py:51-60`), **60s timeout**, and **50MB stdout cap** (`pdf_utils.py:182-210`) so corrupt PDFs cannot OOM or hang the pipeline.
  - Fallback cascade: `pymupdf4llm` → `pypdf` → `pdftotext`.
  - Automatically injects a generated Markdown Table of Contents and repairs missing academic headings via font/pattern heuristics (`pdf_utils.py:328-455`).
  - `state convert-pdfs` (`scripts/state.py:3524-3637`) scans `sources/*.md` for raw `%PDF` magic bytes accidentally saved as Markdown and re-converts them cleanly.
- **Paywall, garble & 5-signal content-mismatch detection** (`scripts/_shared/quality.py:14-370`):
  - Detects paywall pages and short `paywall_stub` captures (`quality.py:14-38,131-161`), plus ligature/garbled-unicode/word-length degradation metrics (`quality.py:60-130`).
  - `check_content_mismatch` (`quality.py:202-370`) combines **5 weighted signals**: (1) expected title token overlap, (2) author surname match (with a `0.3x` penalty weight if missing from page 1), (3) abstract token overlap, (4) brief-keyword alignment, and (5) title-to-extracted-title overlap — plus a hard-fail gate when title + author both fail.
  - **Early page-1 mismatch abort** (`scripts/download.py:994-1059`): During the 7-tier cascade, `download.py` extracts page 1 of a candidate PDF and checks mismatch *before* full conversion; if a mirror/shadow source returns the wrong paper, it immediately discards it and tries the next cascade channel.
  - **Title divergence tracking**: `download.py:57-87` extracts `title_from_content` from the converted document so `synthesis-writer` can prefer the real title over stale API metadata (`agents/synthesis-writer.md:52`).
  - Post-download `state validate-content` (`scripts/state.py:3920-4039`) re-runs mismatch/quality checks across all downloaded sources in batch.

### 5. Structured Evidence Layer, Claim-Evidence Tracking & Hallucination Guards
This is `foundry-research`'s most sophisticated subsystem (`docs/structured-evidence-layer.md:1-482`, `CHANGELOG.md:5-22`):
- **Reader-emitted evidence manifests** (`agents/research-reader.md:69-145`, `scripts/_shared/evidence_helpers.py:1-47`):
  - Every `research-reader` (1 source per Haiku subagent) emits `evidence/src-NNN.json` containing 3–8 atomic units with strict fields: `claim_text`, `claim_type` (`result`, `method`, `limitation`, `definition`, `context`, `contradiction`), `relation` (`supports`, `contradicts`, `qualifies`, `contextualizes`), `evidence_strength` (`direct_empirical`, `meta_analysis`, `theoretical`, `expert_opinion`, `anecdotal`), `provenance_type` (`content_span`, `abstract_only`, `metadata_only`), `provenance_path`, `line_start`, `line_end`, `quote`, `structured_data`, and `primary_question_id`.
  - Readers are explicitly instructed to **cross-check Methods sections** for quantitative red flags (sample sizes, simulation-only results, confounds, non-human/WEIRD samples; `agents/research-reader.md:45-68`).
- **Relational SQLite storage & referential integrity** (`scripts/state.py:122-155,1431-1620`):
  - Tables `evidence_units` and `finding_evidence` link normalized findings (`findings`) directly to atomic evidence IDs (`ev-NNNN`).
  - `state audit` flags `findings_without_evidence` (`scripts/state.py:2870-2910`, tested in `tests/test_state.py:816-852`).
- **15KB-bounded zero-dangling-reference handoff compaction** (`scripts/state.py:351-404`):
  - `_compact_linked_evidence_for_handoff` packs linked evidence into `synthesis-handoff.json` under a strict `15,360`-byte budget, prioritizing the highest-strength evidence per finding and stripping any finding's `evidence_ids` that were truncated out so **zero dangling IDs** ever appear in the handoff (verified in `tests/test_state.py:775-814`).
- **Two-phase Claim Extraction + 1-Claim-Per-Shard Verification** (`agents/claim-extractor.md:1-100`, `agents/claim-verifier.md:1-74`, `skills/deep-research-revision/SKILL.md:106-175`):
  - `claim-extractor` (Sonnet) reads the draft report, selects 5–10 load-bearing claims (prioritizing specific numbers > causal/comparative conclusions > absence claims), classifies source backing (`primary`/`secondary`/`none`), and queries `state evidence --source-id` to attach `matched_evidence_ids`.
  - `claim-verifier` (Sonnet) runs **one claim per isolated subagent shard**, strictly forbidden from using web search or reading the draft report (`agents/claim-verifier.md:12-20`). It inspects matched `evidence_units` and performs targeted `Read(provenance_path, offset=line_start, limit=...)` reads on the source Markdown, falling back to `notes/src-NNN.md`, returning `confirmed`, `contradicted`, `partially_supported`, or `unverifiable`.
- **Verifier Gating & Anti-No-Op Revision Loop** (`skills/deep-research-revision/SKILL.md:145-310`):
  - Orchestrator computes a gating decision (`full` / `targeted` / `skip`) based on reviewer findings to avoid wasteful revision rounds (`SKILL.md:145-169`).
  - `state dedup-issues` (`scripts/state.py:4045-4222`) merges overlapping issues across `synthesis-reviewer`, `style-reviewer`, and `claim-verifier` via normalized section location + token overlap, while tagging distinct issues in the same paragraph with `co_located_with` so `report-reviser` edits them atomically without clobbering line offsets.
  - `report-reviser` (Opus) has tools restricted to `Read, Glob, Edit` (no `Write` tool; forbidden from reading full `sources/*.md`) and must report 80-character `old_text_snippet` and `new_text_snippet` proofs (`agents/report-reviser.md:5,41,84-99`).
  - `state validate-edits` (`scripts/state.py:3826-3914`) mechanically verifies every reported edit against `draft.md` (`confirmed` / `failed` / `inconclusive`), triggering at most **1 targeted retry** for failed edits (`skills/deep-research-revision/SKILL.md:275-305`).

### 6. Multi-Agent Roles & Self-Improving Meta-Loop
- **10 specialized subagents** with explicit model tiering (`agents/*.md`):
  - **Opus (3)**: `brief-writer`, `source-acquisition`, `synthesis-writer`, `report-reviser` (actually 4 Opus agents!).
  - **Sonnet (4)**: `synthesis-reviewer`, `style-reviewer`, `claim-extractor`, `claim-verifier`.
  - **Haiku (2)**: `research-reader`, `findings-logger` (plus headless `claude -p --model haiku` in `scripts/triage-relevance:117-120`).
- **Self-evaluating hill-climbing loop (`/reflect` + `/improve`)**:
  - `skills/reflect/scripts/metrics.py:1-476` computes deterministic Layer 1 KPIs from SQLite + report (provider diversity, citation-chase ratio, download success rate, mismatch rate, deep-read coverage per question, citation density, uncited paragraphs).
  - `skills/reflect/SKILL.md:1-533` layers contextual diagnostics (Layer 2) and weighted 6-dimension rubric scoring (Layer 3) into persistent `reflection.json`.
  - `skills/improve/SKILL.md:1-191` mines recurring defects across multiple `reflection.json` archives to generate concrete `PLAN.md` and `PLAN-CHECKLIST.md` architectural improvement proposals.

### 7. Literature Review Structure, Zotero / Knowledge Graph, Writing / Review / Rebuttal
- **Literature review structure**: Produces thematic Markdown synthesis reports with Executive Summary, themed analytical sections (with inline `[N]` citations and explicit `Evidence strength` callouts), Adversarial/Limitations sections, Methodology transparency block, References, and optional `Further Reading` separating abstract-only sources (`docs/examples/llm-confidence.md:1-326`, `docs/examples/uncanny-valley.md:1-393`, `skills/deep-research/REFERENCE.md:70-105`).
- **Zotero / BibTeX / Knowledge Graph**: **Not implemented.** `docs/vision-cumulative.md:1-533` outlines a future cross-session cumulative knowledge graph, but the implemented codebase is strictly per-session SQLite (`state.db`), has **zero Zotero integration**, emits **no `.bib`/BibTeX/CSL-JSON**, and supports **no LaTeX/venue templates**.
- **Writing / Peer-Review / Rebuttal**: Strong internal **synthesis-review + plain-language style-review** (`agents/synthesis-reviewer.md`, `agents/style-reviewer.md`, with `prior_resolved` & `skip_locations` anti-churn state across iterations), but **no academic manuscript writing pipeline**, **no conference/journal peer-review simulation**, **no rebuttal writer**, and **no statistical computation / code execution / PRISMA formal screening**.

### 8. CLI/GUI Ergonomics, Cross-Platform & Cross-Brain Support, Tests & CI
- **CLI/GUI/TUI**: Pure CLI + Claude Code plugin slash skills (`/deep-research`, `/reflect`, `/improve`); thin bash shims in `skills/deep-research/{search,download,state,enrich,triage-relevance}`; **no GUI, TUI, or web viewer**.
- **Cross-platform & cross-brain**:
  - **Tightly coupled to Claude Code**: Relies on `${CLAUDE_PLUGIN_ROOT}`, Claude Code `hooks.json` (`SessionStart`), Claude Code `Agent` tool & `subagent_type` routing, Claude Code subagent `report.md` write-block workaround (`agents/synthesis-writer.md:64`), and direct `claude -p --model haiku` subprocess invocation (`scripts/triage-relevance:117-120`). README notes compatibility with GLM-5.1 via Claude Code API routing (`README.md:170-185`), but there is **no Codex, Gemini CLI, or generic MCP/CLI-agnostic runner**.
  - **POSIX-centric**: Bash shims, `resource.RLIMIT_AS` (silently skipped on Windows, `pdf_utils.py:51-60`), `/tmp/deep-research-mirror-cache.json` hardcoded POSIX temp path (`mirrors.py:52`).
- **Tests & CI**:
  - **15 test files** (~5,254 lines of pytest suites) with strong mocked coverage of providers (`test_providers.py`, `test_financial.py`, `test_provider_format.py`), HTTP/rate-limiter (`test_http.py`, `test_rate_limiter.py`), dedup/metadata/quality (`test_dedup.py`, `test_metadata.py`, `test_quality.py`, `test_deduplicate_findings.py`), metrics (`test_metrics.py`), and core SQLite state + evidence handoff (`test_state.py`).
  - **Zero CI/CD**: No `.github/workflows/` directory.
  - **Major untested surfaces**: No unit tests for `download.py` (1,728 lines), `enrich.py` (442 lines), `search.py` (432 lines), `mirrors.py` (346 lines), `triage-relevance` (268 lines), or critical `state.py` commands (`recover-failed`, `validate-content`, `validate-edits`, `dedup-issues`, `dedup-references`, `enrich-metadata`, `convert-pdfs`).

---

## Verified Bugs, Weaknesses & Missing Safeguards

### Verified Code Bugs
1. **`gap_search` search type rejected by `state.py` (`scripts/search.py:55-57,279` vs `scripts/state.py:4365-4367`)**: `search.py` accepts `--search-type gap_search` and forwards it to `state.py log-search`, whose argparse choices are strictly `["manual", "recovery", "citation"]`. Every gap-mode search silently fails state logging via `call_state` warning.
2. **`state enrich-metadata` silently enriches zero sources (`scripts/state.py:3736-3752`)**: Queries Crossref with `select=DOI,author,container-title,published-print,published-online` (omitting `title`), then checks `cr_title = item.get("title", [""])[0]` and skips when empty — causing 100% of Crossref responses to be skipped. Also bypasses `HttpClient`/`RateLimiter` using raw `urllib.request` with hardcoded `research@example.com` (`state.py:3737-3741`).
3. **`download --retry-sync` unreachable as documented (`scripts/download.py:441-452` vs `agents/source-acquisition.md:213,390`)**: Line 441 validates that one of `--url/--pdf-url/--doi/--arxiv/--local-dir/--from-json` is provided *before* line 452 checks `if args.retry_sync:`, so standalone `download --retry-sync` exits with `missing_input`.
4. **OSF title fallback always receives empty string (`scripts/download.py:1011`)**: Passes `result.get("title", "")` instead of `result.get("_expected_title", "")` to `_resolve_osf`, disabling title-based OSF/PsyArXiv resolution.
5. **OpenAlex backward-citation filter bug (`scripts/providers/openalex.py:249`)**: Uses `cited_by:W...` filter syntax, which OpenAlex does not support for backward references (OpenAlex uses `cites:W...` for forward citations and `referenced_works` / `cited_by` field on the work object for backward references). Also uses inline `__import__("tempfile")` (`openalex.py:204`).
6. **Crossref `--subject` filter bug (`scripts/providers/crossref.py:185-187`)**: Maps `--subject <value>` to `has-abstract:true` instead of filtering by subject.
7. **Unused/mismatched provider flags & limits**: `scripts/providers/core.py:27-31` declares `--open-access-only` but never reads it in `_keyword_search`; `scripts/providers/semantic_scholar.py:71` hardcodes rate limit `1.0` req/s even when `semantic_scholar_api_key` is present (contradicting `docs/configuration.md:55` claiming 10 req/s).
8. **State ID race, `LIKE` JSON query, and `IntegrityError` loop risk**: `state.py:234-236` generates IDs via `COUNT(*) + 1` (collides after deletions or concurrent writes) while `download.py:1426-1475` derives IDs from filesystem scans + `.pending` files; `state.py:1612-1613` filters JSON arrays with `LIKE '%"Q1"%'`; `state.py:1553` retries `IntegrityError` in `_ingest_evidence_manifest` without distinguishing PK collisions from FK constraint failures; `state.py:2630,2820` `quality_flag` omits `"paywall_page"`/`"paywall_stub"` emitted by `download.py:715`.
9. **Metrics References-header regex mismatch (`skills/reflect/scripts/metrics.py:229` vs `skills/deep-research/REFERENCE.md:88`)**: `metrics.py` matches `^#{1,2}\s+References\s*$`, which fails on `## References (Sources Read)` recommended in `REFERENCE.md:88`.
10. **Unchecked reference numbering gap in official showcase (`docs/examples/llm-confidence.md:290-292`)**: The References list jumps directly from `[7]` to `[9]`, illustrating the absence of deterministic citation-index / reference-list cross-verification.

### Security, Legal & Verification Weaknesses
1. **Grey / shadow libraries enabled by default (`scripts/download.py:46`, `docs/grey-sources.md:49`)**: Anna's Archive and Sci-Hub run automatically unless explicitly opted out via `DEEP_RESEARCH_DISABLED_SOURCES`. This violates strict legal/institutional OA policies and scrapes Wikipedia dynamically at runtime (`_shared/mirrors.py:34-42,75-93`).
2. **World-writable `/tmp` cache poisoning / symlink risk (`scripts/_shared/mirrors.py:52`)**: Mirror URLs are cached at fixed path `/tmp/deep-research-mirror-cache.json` without `O_NOFOLLOW` or per-user directory isolation, allowing local cache poisoning or symlink attacks on shared machines.
3. **AGPL-3.0 runtime copyleft mismatch**: Repo is licensed MIT (`LICENSE:1-21`), but `skills/deep-research/requirements.txt:3` pulls `pymupdf4llm` (PyMuPDF = AGPL-3.0).
4. **Prompt injection surface on untrusted corpus**: Downloaded web pages, PDFs, Reddit posts, and HN threads are fed directly to LLM readers without content-boundary sanitization; `scripts/triage-relevance:86-111` interpolates raw titles and abstracts directly into the `claude -p` prompt string.
5. **Bounded verification coverage & no external bibliography verification**:
   - `claim-extractor` caps verification at **5–10 claims** per report (`agents/claim-extractor.md:23,97`), leaving the majority of report claims unverified.
   - `claim-verifier` is strictly local/notes-only — if a Haiku `research-reader` misreads a table or omits `line_start`/`line_end`, errors can propagate when falling back to `notes/src-NNN.md`.
   - Zero external bibliographic verification (`bibvet`, `refchecker`, Crossref/OpenAlex DOI-title-author audit) on final rendered references (`state dedup-references` only checks local `sources/metadata/`).
6. **Zero statistical / data-analysis traceability**: Pure literature synthesis tool — no code-traceable numerical computation, pre-registration lock, or independent recomputation.

---

## Standout Ideas Worth Considering for Q1 Research OS

1. **Structured Evidence Layer + 15KB Zero-Dangling-Reference Handoff** (`scripts/state.py:122-155,351-404`, `agents/research-reader.md:69-145`, `docs/structured-evidence-layer.md`): Separating atomic, line-span-anchored JSON `evidence_units` (with `claim_type`, `relation`, `evidence_strength`, `provenance_path`, `line_start..line_end`, `quote`, `structured_data`) from prose `notes/`, storing them in SQLite, and compacting them under a hard byte budget with **zero dangling IDs** is directly applicable to Q1 Research OS's evidence-bound claim architecture.
2. **Two-Phase Claim Extractor + 1-Claim-Per-Shard Isolated Verifier** (`agents/claim-extractor.md`, `agents/claim-verifier.md`, `skills/deep-research-revision/SKILL.md:106-175`): Decoupling claim selection from isolated single-claim verification (no web search, no full report context, targeted line-range reads on source provenance) prevents confirmation bias and context rot. (Q1 Research OS should lift the 5–10 claim ceiling and pair it with external BibTeX/DOI verification.)
3. **`Edit`-Only Reviser + Mechanical Post-Edit Validation + `co_located_with` Issue Dedup** (`agents/report-reviser.md:41,84-99`, `scripts/state.py:3826-3914,4045-4222`): Forbidding wholesale `Write` rewrites during revision, deduplicating cross-reviewer issues while grouping same-paragraph edits atomically (`co_located_with`), and mechanically asserting 80-char old/new snippets landed on disk eliminates silent reviewer regressions and edit drift.
4. **Subprocess-Isolated 3-Tier PDF→MD + Early Page-1 Content Mismatch Abort** (`scripts/_shared/pdf_utils.py:51-60,165-256`, `scripts/_shared/quality.py:202-370`, `scripts/download.py:994-1059`): Running PDF parsers in `RLIMIT_AS`/timeout-bounded subprocesses and running a 5-signal page-1 mismatch check *mid-cascade* before full extraction prevents corrupted or wrong-paper PDFs from ever entering the corpus.
5. **Cross-Process SQLite WAL Token-Bucket Rate Limiter + Channel Circuit Breaker** (`scripts/_shared/rate_limiter.py:76-168`, `scripts/state.py:3097-3102`): Clean, stdlib-only multi-process API rate coordination with atomic `BEGIN IMMEDIATE` debits, glob domain matching, and automatic channel skipping after repeated zero-success attempts.
6. **Exit-0 Structured CLI Envelope + Context-Absorbing Acquisition Subagent** (`scripts/_shared/output.py:50-87`, `agents/source-acquisition.md:1-45`): Preventing parallel tool-call cascades from aborting on single-provider failures, and confining ~120K tokens of raw search output inside a dedicated acquisition subagent, are high-leverage ergonomics for multi-agent orchestrators.
7. **Adversarial & Tradeoffs Question Mandate + Methods Red-Flag Checklist + `Further Reading` Separation** (`agents/brief-writer.md:48-71`, `agents/research-reader.md:45-68`, `docs/examples/uncanny-valley.md:385-393`): Structurally forcing adversarial counter-evidence questions at Phase 1, instructing readers to audit Methods sections for quantitative red flags, and segregating abstract-only papers from deep-read primary citations are strong epistemic hygiene patterns.
8. **3-Layer Deterministic-to-Rubric `/reflect` + Cross-Session `/improve` Meta-Loop** (`skills/reflect/scripts/metrics.py`, `skills/reflect/SKILL.md`, `skills/improve/SKILL.md`): Combining zero-LLM deterministic DB/report telemetry with structured post-mortems creates a reproducible quality-improvement loop across research runs.
