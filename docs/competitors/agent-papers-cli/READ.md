# Competitor Audit: `agent-papers-cli`

- **Repo URL**: `https://github.com/collaborative-deep-research/agent-papers-cli` (`.git/config:9`, `pyproject.toml:52-53`)
- **Commit SHA**: `23a1941893d035d85735999904f178deb2e25497`
- **Commit Date**: `2026-03-22`
- **Package Version**: `0.2.1` (`pyproject.toml:7`; note stale `__version__ = "0.1.0"` in `src/paper/__init__.py:3`)
- **Licence**: **Apache License 2.0** (`LICENSE:1-190`, `pyproject.toml:11`; `Copyright 2025 Shannon Shen and collaborative-deep-research contributors`).
- **MIT Compatibility Note**: Apache-2.0 is permissive and compatible with combining into an MIT-licensed project **only with compliance obligations** — copied or derivative Apache-2.0 source files cannot simply be relicensed as MIT alone. Any reused Apache-2.0 code must preserve the Apache-2.0 license text (`LICENSE:94-95`), copyright/attribution notices (`LICENSE:100-104`), and prominent modification notices on changed files (`LICENSE:97-98`), and carries an explicit patent grant + patent-litigation termination clause (`LICENSE:73-87`). Clean-room reimplementation of UX patterns (e.g., `[ref=...]` jump tags, header TTL suppression) carries no Apache-2.0 obligation. Additionally, the optional `[layout]` extra depends on `doclayout-yolo>=0.0.4` (`pyproject.toml:45`), whose external license should be audited separately before any bundling.

---

## Inventory of All Files Read (54 non-binary files + 2 skipped)

| path | lines | one-line takeaway |
|---|---:|---|
| `.gitignore` | 13 | Standard Python/venv/pytest/mypy ignore rules. |
| `.github/workflows/publish.yml` | 23 | Tag-triggered (`v*`) `uv build` + OIDC PyPI publish workflow. |
| `.github/workflows/test.yml` | 35 | GitHub Actions pytest matrix (Python 3.10, 3.12 on Ubuntu), ignoring `test_integration.py`. |
| `.claude/skills/deep-research/SKILL.md` | 68 | 5-step prompt skill (broad search, narrow, deep read 3–5 papers, citation graph, synthesize). |
| `.claude/skills/fact-check/SKILL.md` | 54 | 5-step claim-verification prompt skill (decompose, search, verify sources, 4-level verdict, report). |
| `.claude/skills/literature-review/SKILL.md` | 78 | 6-step prompt skill (scope, multi-query search, 3-tier triage, deep read, citations, thematic report). |
| `.claude/skills/research-coordinator/SKILL.md` | 95 | Dispatcher skill routing requests to parallel Claude Code `Task` subagents running the 3 worker skills. |
| `CLAUDE.md` | 38 | Compact architectural cheat sheet for Claude Code covering both CLIs, cache layout, and test counts. |
| `LICENSE` | 190 | Full Apache License 2.0 text with copyright attributed to Shannon Shen and contributors (2025). |
| `README.md` | 430 | Full user/developer docs for `paper`, `paper-search`, skills, architecture, limitations, and roadmap. |
| `SKILLS.md` | 78 | Skill catalog, slash-command examples, API key setup, and condensed CLI reference. |
| `pyproject.toml` | 57 | Hatchling package config (`agent-papers-cli` v0.2.1), Click/httpx/PyMuPDF/PySBD/Rich deps, `[layout]`/`[dev]` extras. |
| `src/paper/__init__.py` | 3 | Package docstring and stale `__version__ = "0.1.0"`. |
| `src/paper/api.py` | 30 | Lightweight programmatic exports (`fetch_paper`, `parse_paper`, models, storage helpers) without CLI imports. |
| `src/paper/bibtex.py` | 476 | 3-layer BibTeX enrichment (arXiv Atom → Semantic Scholar → Crossref), entry-type normalization, escaping, and caching. |
| `src/paper/cli.py` | 657 | Click CLI for `paper` (`read`, `outline`, `skim`, `search`, `info`, `bibtex`, `goto`, `detect`, `figures`, `tables`, `equations`, `highlight`). |
| `src/paper/commands/__init__.py` | 0 | Empty placeholder subpackage (all commands remain in `src/paper/cli.py`). |
| `src/paper/fetcher.py` | 126 | Resolves arXiv IDs/URLs or local PDFs (`{stem}-{hash8}`), downloads arXiv PDFs atomically with Rich progress bar. |
| `src/paper/highlighter.py` | 237 | PyMuPDF exact text search, 0–1 `ScaledPosition` JSON conversion, highlight CRUD, and incremental PDF highlight annotation. |
| `src/paper/layout.py` | 349 | Lazy DocLayout-YOLO figure/table/equation detection (CUDA/MPS/CPU), spatial caption extraction, 200-DPI PNG cropping, JSON cache. |
| `src/paper/models.py` | 178 | Flat papermage-inspired dataclasses (`Box`, `Span`, `Link`, `Sentence`, `Section`, `Metadata`, `LayoutElement`, `Highlight`, `Document`) + JSON I/O. |
| `src/paper/parser.py` | 786 | PyMuPDF line extraction, PDF ToC + font-size/bold heading heuristics, fragment merging, PySBD sentence splitting, link & citation extraction. |
| `src/paper/renderer.py` | 942 | Rich output renderer, `[ref=...]` registry, inline citation tagging, 5-min header auto-suppression, `goto` + bibliography resolution. |
| `src/paper/storage.py` | 189 | `~/.papers/` cache path helpers, path-traversal ID sanitization, corrupt-JSON recovery, local mtime staleness, header TTL state. |
| `src/search/__init__.py` | 0 | Empty package init for `search`. |
| `src/search/api.py` | 44 | Programmatic exports of all search backends and result dataclasses without CLI dependencies. |
| `src/search/backends/__init__.py` | 0 | Empty package init for `search.backends`. |
| `src/search/backends/browse.py` | 66 | Webpage extraction wrapper supporting Jina Reader (`r.jina.ai`) and Serper scrape (`scrape.serper.dev`). |
| `src/search/backends/google.py` | 93 | Serper wrappers for Google Web and Google Scholar searches (bug: omits extracted `arxiv_id` in `search_scholar`). |
| `src/search/backends/pubmed.py` | 112 | Free NCBI E-utilities (`esearch` + `efetch` XML) wrapper returning PMIDs, titles, labeled abstracts, authors, year, journal. |
| `src/search/backends/semanticscholar.py` | 231 | Semantic Scholar Graph v1 client (`papers`, `snippets`, `citations`, `references`, `details`) with tenacity 429 retry. |
| `src/search/cli.py` | 314 | Click CLI for `paper-search` (`env`, `google`, `semanticscholar`, `pubmed`, `browse`). |
| `src/search/config.py` | 122 | 3-tier dotenv API-key loading (shell > cwd `.env` > `~/.papers/.env`), `save_key`, and status reporting. |
| `src/search/models.py` | 59 | Result dataclasses (`SearchResult`, `SnippetResult`, `CitationResult`, `BrowseResult`). |
| `src/search/renderer.py` | 212 | Rich output for search/snippets/citations/details/browse with `[rN]`/`[sN]`/`[cN]` IDs and suggestive next-command hints. |
| `tests/README.md` | 73 | Test inventory, real-PDF integration corpus table (`2502.13811`, `2302.13971`, `2505.21451`, `2511.19399`), and known parser edge cases. |
| `tests/__init__.py` | 0 | Empty test package init. |
| `tests/test_api.py` | 23 | Smoke tests verifying public symbols exported by `search.api` and `paper.api`. |
| `tests/test_bibtex.py` | 496 | Unit tests for cite-key generation, entry-type heuristics, BibTeX escaping, formatting, mocked API fetches, and caching. |
| `tests/test_cli.py` | 57 | Click `CliRunner` smoke tests for `--help`, `--no-refs` presence, and invalid reference error exit code. |
| `tests/test_fetcher.py` | 105 | Unit tests for arXiv ID/URL parsing, `{stem}-{hash8}` local IDs, `~` expansion, and local metadata persistence. |
| `tests/test_highlighter.py` | 163 | Unit tests for `ScaledPosition` normalization, app-JSON mapping, highlight CRUD, and corrupt-JSON recovery. |
| `tests/test_integration.py` | 266 | Real-PDF end-to-end parser tests on 4 cached arXiv papers (auto-skipped if not in `~/.papers/`). |
| `tests/test_layout.py` | 351 | Unit tests for `LayoutElement` serialization, caching, sequential labeling, ref registry, and device helper (contains a no-op CUDA test). |
| `tests/test_links.py` | 323 | Unit tests for numeric citation regex, ref registry ordering, `render_goto`, and inline `[ref=cN]` placement heuristics. |
| `tests/test_models.py` | 100 | `Document` JSON save/load roundtrip tests including links and backward compatibility for older schemas. |
| `tests/test_parser.py` | 244 | Unit tests for false-positive heading filters, section-heading classifier, fragment merging, and multi-line title extraction. |
| `tests/test_storage.py` | 136 | Unit tests for paper-ID sanitization, cache helpers, corrupt-JSON recovery, and local-PDF mtime staleness checks. |
| `tests/search/__init__.py` | 0 | Empty search-test package init. |
| `tests/search/test_backends.py` | 391 | Mocked `httpx` unit tests for Google Web/Scholar, Semantic Scholar (all 5 endpoints), PubMed XML, and Jina/Serper browse. |
| `tests/search/test_cli.py` | 142 | Click `CliRunner` help-text, `env set`, and missing-API-key error tests for `paper-search`. |
| `tests/search/test_config.py` | 106 | Unit tests for env-var status checks, key getters, and persistent `save_key` updates. |
| `tests/search/test_models.py` | 83 | Dataclass creation and `has_arxiv()` helper tests. |
| `tests/search/test_renderer.py` | 167 | Captured Rich output tests verifying `[rN]`/`[sN]`/`[cN]` IDs and suggestive next-action prompts. |

### Skipped Binary / Lock Files (2)

| path | size (bytes) | reason skipped |
|---|---:|---|
| `.github/demo.mp4` | 7,379,331 | Binary demo video (Remotion render referenced in `README.md:20-21`). |
| `uv.lock` | 524,838 | Auto-generated `uv` dependency lockfile. |

---

## Deep Architecture & Capabilities Breakdown

### 1. Paper Search Sources
- **4 backends implemented in `src/search/backends/`** (thin synchronous `httpx` wrappers; no caching, no cross-source federation):
  - **Google Web & Google Scholar** (`src/search/backends/google.py:15-93`): Uses paid **Serper.dev** API (`SERPER_API_KEY` required; `google.serper.dev/search` and `google.serper.dev/scholar`). Extracts `arxiv_id` from arXiv URLs in `search_web` (`:37-40`), but has a bug in `search_scholar` (`:72-74,83-91`) where `arxiv_id` is parsed and never passed into `SearchResult(...)`.
  - **Semantic Scholar Graph v1** (`src/search/backends/semanticscholar.py:16-231`): Supports paper keyword search (`/paper/search` with `year`, `minCitationCount`, `venue`, `sort`, `limit<=100`, `offset`, `:75-110`), **full-text passage snippet search** (`/snippet/search` filtered by `year`, `paperIds`, `venue`, `:113-153`), citations/references (`:156-219`), and paper details (`:222-231`). Optional `S2_API_KEY`; uses `tenacity` exponential backoff (3 attempts, 1–8s) on HTTP 429 (`:34-40`).
  - **PubMed** (`src/search/backends/pubmed.py:20-112`): Free NCBI E-utilities two-step `esearch.fcgi` + `efetch.fcgi` XML parser (no API key or email param). Extracts PMID, title, labeled abstract (`:75-80`), first 3 authors + `et al.`, year, and journal title.
  - **Webpage Browse** (`src/search/backends/browse.py:13-66`): Extracts markdown/text via **Jina Reader** (`https://r.jina.ai/{url}`, requires `JINA_API_KEY`) or **Serper scrape** (`https://scrape.serper.dev`, requires `SERPER_API_KEY`).
- **Notable absences**: No OpenAlex, no arXiv search API (arXiv is only used for PDF download in `fetcher.py` and single-ID metadata in `bibtex.py:105-158`), no CrossRef search, no bioRxiv/medRxiv, no EuropePMC/CORE/DOAJ/DBLP/Unpaywall, and no multi-source deduplication.

### 2. Citation Snowballing
- **1-hop forward & backward traversal via Semantic Scholar** (`src/search/backends/semanticscholar.py:156-219`, `src/search/cli.py:203-241`):
  - `paper-search semanticscholar citations <paper_id>` and `references <paper_id>` return `CitationResult` with `is_influential` boolean and `contexts` (verbatim citing sentences, `:182-183,215-216`).
  - Renderer flags influential citations with `*`, displays up to 200 chars of `contexts[0]`, and prints a follow-up `paper-search semanticscholar details <paper_id>` suggestion (`src/search/renderer.py:137-161`).
- **Gaps**: Although `CITATION_FIELDS` requests `intents` (`semanticscholar.py:22`), `intents` is never parsed or stored. Snowballing is strictly manual/1-hop (no recursive multi-hop runner, no co-citation overlap counter, no dedup across hops, no OpenAlex fallback, no CSV/JSON export). Also unguarded against S2 returning `null` for `data`, `citingPaper`, `citedPaper`, or `contexts` (`:173-186,206-218`).

### 3. PDF / Full-Text Reading
This is the repo's **core technical strength** (`src/paper/`):
- **Fetching & local PDFs** (`src/paper/fetcher.py:20-126`, `src/paper/storage.py:83-107`):
  - Accepts bare arXiv IDs (`2302.13971`, `2302.13971v2`), arXiv abs/pdf URLs (including legacy `cs/0123456` format, `fetcher.py:20-27`), and local `.pdf` files (`:66-71`).
  - Downloads arXiv PDFs via `httpx.stream` into a temp file + atomic rename (`:87-117`). Local PDFs are read in place and keyed by `{stem}-{sha256(abs_path)[:8]}` (`:30-38`), with automatic cache invalidation when file `mtime` changes (`storage.py:94-107`, `parser.py:41`).
- **Structure parsing** (`src/paper/parser.py:65-623`):
  - Extracts merged visual lines with weighted dominant font size, font name, bold flag, bbox, and `raw_text` character offsets (`:127-203`).
  - **Two-path heading extraction**: prefers PDF built-in outline (`doc_fitz.get_toc()` if `>=3` entries, `:206-219`) with per-page line matching to resolve character offsets (`:222-273`); otherwise uses font-size (`>1.15x` body size) + bold body-size heuristics filtered by false-positive regexes (arXiv banners, figure/table captions, `>80` chars, colon body text, numeric table rows, author affiliation symbols `∗†♣♢♠`, hyphen breaks, `:276-417`).
  - Merges split headings (`"1"` + `"Introduction"`, trailing conjunctions `"Detection and"` + `"Reframing"`, `:423-500`) and multi-line titles within `0.5pt` tolerance (`:27,592-610`).
  - Segments into `Section`s and splits sentences with **PySBD** (`:503-580`).
- **Links, citations, & `[ref=...]` jump navigation** (`src/paper/parser.py:627-786`, `src/paper/renderer.py:32-302,648-888`):
  - Extracts `LINK_URI` (external), `LINK_GOTO` (internal), `LINK_NAMED` (grouping consecutive same-`nameddest` rectangles on the same page so split LaTeX author-year citations like `(Kingma & Ba,` + `2015)` merge into one `Link` with `dest.startswith("cite.")`, `parser.py:682-748`), and regex numeric citations `\[(\d+...)\]` (`:33,765-786`).
  - Builds a deterministic ref registry (`s1..sN`, `f1..fN`, `t1..tN`, `eq1..eqN`, `e1..eN`, `c1..cN`, `renderer.py:32-91`) and inserts `[ref=cN]` tags **inline right after each citation** using character-offset overlap + word-boundary surname/year search (`renderer.py:163-302`).
  - `paper goto <ref> cN` resolves bibliography entries either by opening the PDF at `target_page` and spatially cropping the matching two-column entry (`renderer.py:690-774`) or via regex over the References section (`:666-686`).
- **Visual layout detection** (`src/paper/layout.py:1-349`):
  - Optional `[layout]` extra runs **DocLayout-YOLO** (`collab-dr/DocLayout-YOLO-DocStructBench` `:48-49`) at 150 DPI on CUDA/MPS/CPU (`:45,64-74,132-178`), assigns sequential `Figure N` / `Table N` / `Eq. N` labels, extracts nearby captions spatially (`50pt` below figures / above tables, `:214-245`), crops 200-DPI PNGs (`:252,264-295`), and caches to `layout.json`.
  - Runs lazily on first `paper figures`/`tables`/`equations`/`goto fN|tN|eqN` (`cli.py:295-296,313-326`).
- **PDF highlighting & annotation** (`src/paper/highlighter.py:1-237`, `src/paper/cli.py:461-657`):
  - Searches exact PDF text via `page.search_for(query)` (`highlighter.py:17-48`), converts absolute rects to normalized 0–1 `ScaledPosition` JSON (`react-pdf-highlighter-extended` format, `:96-164`), persists highlights to `highlights.json`, and writes incremental PyMuPDF highlight annotations to `paper_annotated.pdf` (`:209-237`).

### 4. Zotero / Wiki / KB
- **None.** No Zotero integration, no Obsidian/wiki/knowledge-graph storage, no cross-paper search or tag/collection management.
- Only a local per-paper cache under `~/.papers/<paper_id>/` (`paper.pdf`, `parsed.json`, `metadata.json`, `highlights.json`, `layout.json`, `layout/*.png`, `bibtex.bib`, `paper_annotated.pdf`) and a flat `index.json` mapping `paper_id -> title` (`src/paper/storage.py:41-162`). Even `storage.list_papers()` is not exposed as a CLI command.

### 5. Lit Review Structure (PRISMA / Screening / Extraction)
- Prompt-only workflow in `.claude/skills/literature-review/SKILL.md:1-78`: 6 informal steps (Define Scope → Multi-Query Search → 3-tier Triage → Deep Analysis of intro/method/results/conclusion → Citation Graph Exploration → Thematic Report).
- **Missing**: No PRISMA flow diagram or checklist, no PICO framework, no inclusion/exclusion logging, no study-quality/risk-of-bias scoring, no structured data-extraction schema (CSV/JSON), no deduplication script, and no minimum-corpus gate.

### 6. Deep Research Loops / Query Planning
- Prompt-only workflow in `.claude/skills/deep-research/SKILL.md:1-68`: broad web + S2 search → narrowed filtered search + snippet search → deep read 3–5 primary arXiv papers → citation graph → thematic synthesis.
- **Missing**: No programmatic query planner, no state persistence/resumption, no search log, no iteration budget or coverage rubric, and no automated tracking of already-searched queries/papers beyond prompt advice (`:67`).

### 7. Claim-Evidence Tracking
- **No structured claim-evidence ledger or automated provenance binding.**
- Useful primitives exist in isolation: `paper-search semanticscholar snippets` (`semanticscholar.py:113-153`) fetches scored passages with section labels; `paper highlight add --note` (`highlighter.py:167-193`) persists page + PDF bounding rects + note; `.claude/skills/fact-check/SKILL.md:10-48` instructs manual sub-claim decomposition with 4 verdicts (`Supported`, `Partially supported`, `Unsupported`, `Uncertain`). None of these are connected into a machine-verifiable claim-to-quote graph.

### 8. Citation Verification
- **BibTeX metadata enrichment only** (`src/paper/bibtex.py:1-476`):
  - Layered enrichment: parsed PDF metadata → arXiv Atom API (`:105-158`) → Semantic Scholar `/paper/ArXiv:{id}` (`:183-220`) → CrossRef `/works/{doi}` (`:226-291`), upgrading arXiv preprints to published `@inproceedings`/`@article` entries with venue/volume/pages/publisher (rebiber-like, `:297-371`), escaping BibTeX special chars (`:377-389`), and caching in `~/.papers/<id>/bibtex.bib` (`:459-476`).
- **Missing**: No citation verification/auditing of manuscripts or `.bib` files (no DOI resolution audit, no cross-check of title/authors/year against registries, no retraction checks, no detection of hallucinated references).

### 9. Hallucination Guards
- **Prompt-level guidance only**: Skills advise reading primary papers directly (`deep-research/SKILL.md:64,68`, `fact-check/SKILL.md:31,54`), never stating verdicts without sources (`fact-check/SKILL.md:51`), distinguishing "no evidence found" vs "contradicts" (`fact-check/SKILL.md:52`), and generating BibTeX via `paper bibtex` (`deep-research/SKILL.md:59`, `literature-review/SKILL.md:71`).
- **No mechanical guardrails**: No verifier script, no hard-stop enforcement on API/parser failures, no number/quote traceability check.

### 10. Multi-Agent Roles
- **Hub-and-spoke dispatcher** in `.claude/skills/research-coordinator/SKILL.md:1-95`: classifies user requests into Deep Research, Literature Review, Fact Check, or parallel decomposed sub-tasks (`:14-22,45-52`), instructs reading the worker `SKILL.md` and passing it into Claude Code's `Task` tool (`subagent_type: "general-purpose"`, `:26-35`), then synthesizes returned outputs (`:54-60`).
- **Limitations**: All subagents share the exact same unrestricted tool profile; no dedicated skeptic/reviewer/verifier agent; no structured handoff artifact or shared deduplication state across parallel workers.

### 11. Writing / Review / Rebuttal Skills
- **None.** No manuscript drafting skills, no venue templates, no peer-review/self-review/rebuttal workflows, and no Pandoc/LaTeX/PDF export pipeline.

### 12. CLI Ergonomics / Install / UX
- **Install**: Clean PyPI packaging (`pip install agent-papers-cli`, optional `[layout]`, Python 3.10+, Hatchling, `pyproject.toml:1-50`), two Click entry points (`paper`, `paper-search`), plus clean programmatic APIs (`paper.api`, `search.api`) that avoid importing Click/Rich.
- **Standout agent-oriented CLI ergonomics**:
  1. **Compact `[ref=...]` jump tags + summary footer** (`src/paper/renderer.py:94-144`) — directly inspired by `agent-browser` (`README.md:27`), allowing an agent to follow sections, figures, tables, equations, links, and citations with minimal token overhead.
  2. **Suggestive next-action CLI prompts** (`src/search/renderer.py:21-30,151-155,189-203`) — e.g., `> Use 'paper read 2302.13971' to read this paper`, bridging `paper-search` output straight into `paper` commands.
  3. **5-minute header auto-suppression** (`src/paper/storage.py:166-189`, `src/paper/renderer.py:305-320`) — suppresses repeated title panels across consecutive commands on the same paper to preserve agent context budget, with `--include-header` / `--no-header` overrides (`cli.py:90-93`).
  4. **Context-budget truncation defaults** — `paper read <ref> <section>` defaults to 50 sentences (`cli.py:106,138-143`, `--max-lines 0` for unlimited); `paper goto <ref> sN` previews 10 sentences (`renderer.py:793,828-830`).
  5. **Non-interactive-by-default disambiguation** — `paper highlight add` lists paginated matches (`--range START:END`) and exits cleanly telling the agent to pass `--pick N`, requiring explicit `--interactive` for prompts (`cli.py:550-575`). `_find_section` also checks `sys.stdin.isatty()` to avoid hanging headless agents (`cli.py:62-64`).
  6. **Unified 3-tier env config** (`src/search/config.py:3-66`, `src/search/cli.py:25-75`) — `paper-search env` / `env set` persists keys to `~/.papers/.env` with precedence `shell > cwd .env > ~/.papers/.env`.
- **Ergonomic gaps**: No `--json` output on any `paper` or `paper-search` command (except `paper highlight add --return-json`, `cli.py:519`), forcing agents to parse Rich-formatted prose; no `paper list` / `paper cache clean` commands; stale `paper-cli[layout]` package name in `src/paper/layout.py:88` and `README.md:57,248,380`.

### 13. Cross-Platform & Cross-Brain Support
- **OS support**: Pure Python 3.10+ + PyMuPDF runs across macOS, Linux, and Windows; PyTorch layout inference auto-selects CUDA → MPS (Apple Silicon) → CPU (`src/paper/layout.py:64-74`). **Windows bug**: atomic writes use `Path.rename()` (`storage.py:124,161,189`, `fetcher.py:113`, `layout.py:113,125,308`) instead of `Path.replace()`, which raises `FileExistsError` on Windows whenever overwriting an existing target file.
- **Cross-brain support**: The `paper` and `paper-search` CLIs work with any bash-capable agent. Skills use Agent Skills frontmatter (`.claude/skills/*/SKILL.md`, installable via `npx skills add`, `README.md:403`), but `research-coordinator/SKILL.md:5,26-35` hardcodes Claude Code's `Task` tool (`subagent_type: "general-purpose"`) and `$ARGUMENTS` substitution.

### 14. Tests & CI
- **Tests**: 18 test files (`tests/` + `tests/search/`), covering models, parser heuristics, links/inline refs, fetcher/local IDs, highlighter, layout models/caching, BibTeX enrichment, storage/corrupt JSON, mocked search backends, config, search renderer, and CLI `--help`. Real-PDF integration tests (`tests/test_integration.py`) validate 4 diverse arXiv PDFs when cached locally.
- **CI**: `.github/workflows/test.yml` runs `pytest tests/ -v --ignore=tests/test_integration.py` on `ubuntu-latest` for Python 3.10 and 3.12; `.github/workflows/publish.yml` handles PyPI OIDC publishing on `v*` tags.
- **Gaps**: No linting (`ruff`), no static type checking (`mypy`), no coverage threshold, no macOS/Windows CI runners, one completely empty no-op test (`tests/test_layout.py:227-236` `test_prefers_cuda` has only `pass`), and `tests/test_cli.py` only tests `--help` on a subset of commands (missing `bibtex`, `detect`, `figures`, `tables`, `equations`, `highlight`).

---

## Explicit Weaknesses, Bugs & Missing Safeguards (Code-Grounded)

1. **Local PDF leaks across 4 subsystems** (because `parser.py:621` stores local cache ID `{stem}-{hash8}` inside `doc.metadata.arxiv_id`):
   - **BibTeX corruption** (`src/paper/bibtex.py:304,315,333,418-419,439-441`): `enrich_metadata` checks `if arxiv_id:` (truthy for `{stem}-{hash8}`), firing bogus HTTP calls to `export.arxiv.org` and `api.semanticscholar.org/graph/v1/paper/ArXiv:<stem>-<hash8>`, and outputting fabricated `journal = {arXiv preprint arXiv:<stem>-<hash8>}` and `eprint = {<stem>-<hash8>}` fields. Masked in `tests/test_bibtex.py:451-459` because the test passed `arxiv_id=""`.
   - **Layout crop directory pollution** (`src/paper/layout.py:274-276`): `_save_element_images` writes PNGs to `pdf_path.parent / "layout"` instead of `storage.paper_dir(paper_id) / "layout"` (importing `storage` unused on `:271`). For local PDFs, this pollutes the user's working directory with `./layout/f1.png`.
   - **Broken citation lookup on local PDFs** (`src/paper/renderer.py:660-661`): `_resolve_citation_text` checks `storage.pdf_path(doc.metadata.arxiv_id)`, which does not exist for local PDFs since they are never copied into `~/.papers/<id>/paper.pdf`.
   - **Fake arXiv URL in header** (`src/paper/renderer.py:326-327`): unconditionally prints `arxiv.org/abs/{meta.arxiv_id}` for local PDFs.
2. **Search backend defects**:
   - `src/search/backends/google.py:72-74,83-91`: `search_scholar` parses `arxiv_id` into a local variable and forgets to pass it to `SearchResult(...)`.
   - `src/search/backends/semanticscholar.py:149`: `search_snippets` populates `SnippetResult.paper_id` with raw `corpusId` (unprefixed, potentially integer), not usable directly with `details`/`citations`/`references` without `CorpusId:` prefix.
   - `src/search/backends/semanticscholar.py:110,140,173-185,206-218`: `data.get("data", [])` and `item.get("citingPaper", {})` / `item.get("contexts", [])` fail when S2 returns explicit JSON `null` values.
   - `src/search/backends/pubmed.py:94-95`: only reads `PubDate/Year` (misses `MedlineDate` entries) and uses no NCBI `tool`/`email` parameters or rate-limit retry.
3. **Security / reliability hygiene**:
   - `src/search/config.py:61`: writes API keys to `~/.papers/.env` with default umask (no `0o600` permission restriction) and lacks `from pathlib import Path` import for its `-> Path` return annotation (`:43`, surviving only via `from __future__ import annotations`).
   - `src/paper/storage.py:166` & `src/search/config.py:28`: cache/env paths are bound at import time (`_LAST_HEADER_PATH`, `PERSISTENT_ENV`), making runtime `PAPERS_CACHE_DIR` overrides inconsistent.
   - Windows overwrite crashes from `Path.rename()` instead of `Path.replace()` (`storage.py:124,161,189`, `fetcher.py:113`, `layout.py:113,125,308`).
4. **CLI / parser defects**:
   - `src/paper/cli.py:470-488`: `highlight search --context` option is accepted and completely ignored.
   - `src/paper/cli.py:349-359`: `detect` does not catch `ImportError` cleanly (unlike `figures`/`tables`/`equations`/`goto`) and hardcodes `~/.papers/{arxiv_id}/layout.json` in output even if `PAPERS_CACHE_DIR` is overridden.
   - `src/paper/parser.py:776-783`: `_detect_citations` hardcodes `page=0` for every numeric citation; non-hyperlinked author-year citations are missed (`README.md:420`); small-caps headings are missed (`tests/README.md:70-73`).
   - `src/paper/bibtex.py:234`: placeholder Crossref `User-Agent` (`mailto:papers-cli@example.com`); no retry on 429/5xx in `bibtex.py`.
5. **Missing scientific safeguards**:
   - Paid API keys (`SERPER_API_KEY`, `JINA_API_KEY`) required for Google/Scholar/Browse — no free OpenAlex/arXiv/CrossRef/Unpaywall search stack.
   - Zero citation verification, zero retraction checks, zero PRISMA/screening rigor, zero claim-evidence provenance binding, zero structured JSON CLI mode.

---

## Standout Ideas Worth Considering for Q1 Research OS

1. **Unified `[ref=sN/fN/tN/eqN/eN/cN]` jump-navigation protocol** (`src/paper/renderer.py:32-144,777-888`): Giving every parsed section, figure, table, equation, URL, and inline citation a short stable ref ID with a 2-line footer (`Refs: s1..s12 · f1..f5 · c1..c24 / Use: paper goto <id> <ref>`) enables progressive, low-token PDF exploration by any agent.
2. **Inline `[ref=cN]` tagging + PDF-level `goto cN` bibliography resolution** (`src/paper/parser.py:682-748`, `src/paper/renderer.py:163-302,648-774`): Merging split `LINK_NAMED` (`cite.*`) PDF rects to capture LaTeX author-year citations and resolving them directly to the target reference column is genuinely clever and pairs well with citation-verification tools.
3. **Lazy DocLayout-YOLO cropping to PNG per figure/table/equation** (`src/paper/layout.py:132-295`): Keeping text parsing instant while lazily detecting and cropping visual elements (`f1.png`, `t2.png`, `eq3.png`) so multimodal agents can inspect specific plots/tables on demand without rendering every page.
4. **5-minute TTL header auto-suppression & default sentence truncation** (`src/paper/storage.py:166-189`, `src/paper/renderer.py:305-320`, `src/paper/cli.py:106,138-143`): Simple, high-leverage context-window hygiene for iterative CLI tool calls.
5. **Suggestive next-action CLI footers** (`src/search/renderer.py:21-30,151-155,189-203`): Embedding exact follow-up commands (`paper read <arxiv_id>`, `citations <id>`) in CLI output steers agents reliably across tool boundaries without bloating system prompts.
6. **Non-interactive-by-default `--pick N` / `--range START:END` disambiguation + `ScaledPosition` PDF highlights** (`src/paper/cli.py:494-576`, `src/paper/highlighter.py:96-164,209-237`): Clean pattern for deterministic agent-driven PDF annotation that never blocks on stdin and exports browser-viewer-ready coordinates (ideal for Q1 Research OS claim-to-PDF-rect evidence binding).
7. **Rebiber-style 3-layer BibTeX upgrade (arXiv → S2 → CrossRef)** (`src/paper/bibtex.py:297-371`): Automatically normalizing arXiv preprints to published conference/journal records (once fixed for local PDFs and paired with OpenAlex + `bibvet`/RefChecker verification).
8. **Semantic Scholar `/snippet/search` + citing `contexts` + `isInfluential`** (`src/search/backends/semanticscholar.py:113-219`): Passage-level search and citing-sentence contexts are high-signal primitives for fact-checking, related-work positioning, and gap discovery.
