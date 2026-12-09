# Competitor Audit: `literature-review-skill`

- **Repo URL**: `https://github.com/pinshuai/literature-review-skill` (`.git/config:9`)
- **Commit SHA**: `ed62a2899202707b58e87e4cd6ae45792772fe58`
- **Commit Date**: `2026-06-26`
- **Skill Metadata Version**: `1.2` (`SKILL.md:7`, authored by `K-Dense Inc.`, adapted by `pinshuai` to integrate `openags/paper-search-mcp`, `README.md:5`)
- **Licence**: **MIT License** (`LICENSE:1-21`, `Copyright (c) 2024 K-Dense Inc.`; `SKILL.md:5`; `README.md:267`).
- **MIT Compatibility Note**: Top-level repository is MIT — fully compatible with an MIT-licensed Q1 Research OS (retain copyright and permission notice if reusing text or scripts). **Important caveat**: the bundled example stylesheet `examples/wildfire-streamflow/apa.csl` is separately licensed under **Creative Commons Attribution-ShareAlike 3.0 (CC BY-SA 3.0)** (`examples/wildfire-streamflow/apa.csl:32`, authored by Brenton M. Wiernik & Andrew Dunning). Do **not** vendor `apa.csl` directly into an MIT repo without handling CC BY-SA 3.0 ShareAlike terms (fetch CSL stylesheets on demand or keep separate with attribution). Also note the skill depends externally on `openags/paper-search-mcp` (`README.md:5,115`), whose license is outside this repository.

---

## Inventory of All Files Read (16 non-binary files + 2 skipped)

| path | lines | one-line takeaway |
|---|---:|---|
| `.gitignore` | 9 | Ignores `.DS_Store`, Python caches, venvs, LaTeX aux/log/toc, and `.env`. |
| `LICENSE` | 21 | Standard MIT License (`Copyright (c) 2024 K-Dense Inc.`). |
| `README.md` | 267 | Overview, 7-phase summary, cross-OS deps, manual skill install, `paper-search-mcp` setup, and agent auto-install runbook. |
| `SKILL.md` | 752 | Main Claude Code skill spec: `paper-search`-first 7-phase PRISMA-aligned review workflow, 30–50 paper rule, pandoc `[@key]` guide, venue/citation heuristics. |
| `assets/review_template.md` | 420 | Comprehensive fill-in-the-blanks systematic/meta-analysis manuscript template (Abstract through Appendices A–G). |
| `references/citation_styles.md` | 228 | Formatting reference for APA 7, Nature, Chicago, Vancouver, IEEE, journal abbreviations, and Pandoc `[@key]` + `.bib` linking. |
| `references/database_strategies.md` | 459 | Database catalog (14 `paper-search` + 6 WebFetch bio DBs), PICO/Boolean/MeSH strategy, impact-tier guidance, and search documentation template. |
| `requirements.txt` | 1 | Single Python dependency: `requests`. |
| `scripts/generate_pdf.py` | 200 | Pandoc + XeLaTeX PDF builder with auto-detected sibling `.bib`, `--citeproc`, clickable citation/DOI links, and CSL fallback (bug: ignores `--output`). |
| `scripts/search_databases.py` | 303 | Offline JSON post-processor (dedup by DOI/title, rank, year filter, summary stats, JSON/Markdown/BibTeX formatting) — does **not** query databases. |
| `scripts/verify_citations.py` | 235 | Regex DOI extractor (handles nested parens), `doi.org/api/handles` check, CrossRef metadata fetch, APA/Nature formatter, and JSON report writer. |
| `examples/wildfire-streamflow/README.md` | 54 | Explains the 2-round, 55-source worked wildfire-streamflow review example and exact rebuild commands. |
| `examples/wildfire-streamflow/sources/search_log.md` | 163 | Detailed 2-round search log (17 WebSearch + 11 `paper-search` queries, 289 unique Round 2 DOIs, screening notes, 55 retained DOIs). |
| `examples/wildfire-streamflow/wildfire_streamflow_review.bib` | 589 | 55 BibTeX entries for the worked example (contains `meili2023` year=2023 mismatch vs CrossRef 2024). |
| `examples/wildfire-streamflow/wildfire_streamflow_review.md` | 210 | Completed 55-source narrative review organized into 5 themes using pandoc `[@key]` citations and `::: {#refs}` placeholder. |
| `examples/wildfire-streamflow/wildfire_streamflow_review_citation_report.json` | 558 | CrossRef verification JSON produced by `verify_citations.py` on the `.bib` (55/55 verified, 0 failed; reveals `meili2023` year=2024 discrepancy). |

### Skipped Binary / Stylesheet Body Files (2)

| path | size (bytes) | reason skipped |
|---|---:|---|
| `examples/wildfire-streamflow/wildfire_streamflow_review.pdf` | 114,768 | Binary rendered PDF output (15 pages, generated via pandoc + xelatex). |
| `examples/wildfire-streamflow/apa.csl` | 85,658 | CSL XML stylesheet (2,273 lines); read lines 1–50 only to inspect metadata and CC BY-SA 3.0 license (`:32`), XML formatting rules body skipped. |

---

## Deep Architecture & Capabilities Breakdown

### 1. Paper Search Sources
- **Zero native search code**: Despite its filename and docstring (`scripts/search_databases.py:3-4`, "Searches multiple literature databases and aggregates results"), `search_databases.py` performs **zero network calls** — it only post-processes pre-saved JSON arrays (`:223-301`).
- **External delegation** (`SKILL.md:18-41,374-445`, `README.md:104-145`):
  - **Primary**: External companion repo `openags/paper-search-mcp` invoked via `uv run --directory ... paper-search search "<query>" -n 15 -s <sources> > results.json`, exposing 14+ sources (`arxiv`, `pubmed`, `pmc`, `semantic`, `crossref`, `openalex`, `biorxiv`, `medrxiv`, `europepmc`, `doaj`, `core`, `zenodo`, `dblp`, `hal`) with domain-specific presets (physical/earth, biomedical, CS/ML, `SKILL.md:394-398`).
  - **Fallback**: Claude Code's native `WebSearch` (with `allowed_domains`) and `WebFetch`, plus WebFetch recipes for 6 specialized bio databases (`ChEMBL`, `UniProt`, `KEGG`, `COSMIC`, `AlphaFold`, `PDB`, `references/database_strategies.md:52-84`).

### 2. Citation Snowballing
- **Prompt instructions only** (`SKILL.md:446-458`, `references/database_strategies.md:302-343`):
  - Suggests "forward citations" by running a keyword search (`paper-search search "title of key paper author year" -s semantic,openalex`, `SKILL.md:451` — which is a keyword search, **not** an actual citing-works API lookup) or `WebSearch`.
  - Suggests "backward citations" via `paper-search read <source> <paper_id>` or `WebFetch` on DOI URLs, plus multi-paper reference-overlap snowballing (`references/database_strategies.md:337-343`).
  - **No script or automated citation-graph traversal.**

### 3. PDF / Full-Text Reading
- **No bundled PDF parser or reader.** Delegates full-text access to external `paper-search read <source> <paper_id>` (`SKILL.md:28,123,456`) or `WebFetch` (`SKILL.md:40,134`).
- Real-world limitation exposed directly in the worked example (`examples/wildfire-streamflow/wildfire_streamflow_review.md:55,170,203`, `sources/search_log.md:7-8,88-89`): most publisher landing pages (Wiley, ScienceDirect, IOP, MDPI) returned HTTP 402/403 to `WebFetch`, so the example fell back to snippets/abstracts + CrossRef metadata rather than full-text reading.

### 4. Zotero / Wiki / KB
- **None.** No Zotero, Obsidian, or persistent cross-project knowledge base. Reference managers (`Zotero, Mendeley, EndNote`) appear only as bracketed template placeholders (`assets/review_template.md:78`). Each review produces standalone local files (`*.md`, `*.bib`, `sources/search_log.md`, `*_citation_report.json`, `*.pdf`).

### 5. Lit Review Structure (PRISMA / Screening / Extraction)
This is the repo's **primary value-add** (entirely prompt + template driven):
- **7-phase methodology** (`SKILL.md:68-371`):
  1. Planning & Scoping (PICO framework `:70-71`, inclusion/exclusion criteria `:85-90`, **30–50 retained paper hard gate** `:92-95`).
  2. Multi-Database Systematic Search (minimum 3 databases, query logging to `sources/search_log.md`, JSON aggregation `:97-174`).
  3. Screening & Selection (deduplication → title → abstract → full-text → ASCII PRISMA flow diagram → minimum-corpus-size gate check `:175-219`).
  4. Data Extraction & Quality Assessment (Cochrane RoB 2.0, ROBINS-I, Newcastle-Ottawa Scale, AMSTAR 2, GRADE `:220-241`, `assets/review_template.md:120-133`).
  5. Thematic Synthesis (explicit anti-pattern rule: **organize by 3–5 themes, NOT study-by-study** `:242-279`).
  6. Citation Verification + Pandoc `[@key]` & `.bib` authoring (`:280-331`).
  7. PDF Generation + 12-item quality checklist (`:332-371`).
- **420-line manuscript template** (`assets/review_template.md:1-420`): Structured abstract, PROSPERO/protocol deviations, search strategy, screening/kappa, PRISMA flow, study characteristics table, thematic synthesis, meta-analysis (`I²`, `τ²`, Egger's test, forest/funnel plots), GRADE certainty, CRediT/COI/data availability declarations, and Appendices A–G (Search Strings, PRISMA Checklist, Excluded Studies table, Quality Assessment table, Data Extraction Form, Meta-Analysis Details, Author Contacts).
- **Execution gap**: No structured screening ledger (CSV/JSON) or PRISMA count validator — in the worked example itself, `wildfire_streamflow_review.md:79` states `roughly 60 candidate titles` (`sources/search_log.md:81` also says `~60`) while the PRISMA box 13 lines later (`wildfire_streamflow_review.md:92`) says `~50 candidate titles screened`, and the worked example omitted the study characteristics table, quality assessment, and excluded-study appendix.

### 6. Deep Research Loops / Query Planning
- **Minimum Corpus Size Gate (30–50 retained unique papers)** (`SKILL.md:92-95,210-218,525,568`): Explicitly prevents premature synthesis after a single thin search round (`<30` retained papers), diagnosing it as a coverage failure and requiring additional query rounds, source-set expansion, and citation chaining (unless justified in Methodology for genuinely narrow topics).
- Concrete 2-round execution shown in `examples/wildfire-streamflow/sources/search_log.md:3-163` (Round 1: 17 WebSearch queries → 39 retained; Round 2: 11 `paper-search` queries across CrossRef/OpenAlex/S2 → 289 unique candidate DOIs → 33 on-topic → 16 retained → 55 total).
- Pilot-search → keyword/MeSH refinement → comprehensive-search protocol (`references/database_strategies.md:179-190`).

### 7. Claim-Evidence Tracking
- **None beyond standard bibliography keys.** Pandoc `[@key]` citations link prose claims to `.bib` entries (`SKILL.md:316-318`), which compile into clickable internal PDF links (`scripts/generate_pdf.py:81-88`).
- However, there is **no structured claim-to-quote/page provenance** and no distinction between full-text-verified numbers, abstract/snippet-derived numbers, and model recall. In `examples/wildfire-streamflow/wildfire_streamflow_review.md:30,108,110,118,124`, numerous precise statistics (`1,150%`, `~30%`, `32 locations`, `~19%`, `~36%`/`~23%`, `~18–29%`, `24–38%`) are reported despite the Methodology admitting most full texts returned 402/403 (`:55,170,203`), with no per-claim source trace.

### 8. Citation Verification
- Implemented in `scripts/verify_citations.py:1-235`:
  - **Balanced-parenthesis DOI extractor** (`:21-37`): Uses `10\.\d{4,}/[^\s\]"}]+` and strips only *unmatched* trailing `)` so pre-2000 Elsevier DOIs containing balanced parentheses (e.g., `10.1016/0022-1694(93)90119-t`) are preserved intact.
  - **Two-step lookup** (`:39-80`): Verifies handle existence via `https://doi.org/api/handles/{doi}` (`HTTP 200`), then fetches canonical metadata from CrossRef `https://api.crossref.org/works/{doi}` with a `0.5s` rate-limit sleep (`:148`), writing `<stem>_citation_report.json` (`:228-230`).
- **Severe verification blind spots (code-verified)**:
  1. **Existence-only check, zero field validation**: Never compares CrossRef's title, authors, year, or journal against the `.bib` or `.md` text! **Proven on the repo's own worked example**: `wildfire_streamflow_review.bib:270-279` records `meili2023` with `year = {2023}` for DOI `10.1111/gcb.16995`, whereas `wildfire_streamflow_review_citation_report.json:287-295` retrieved `"year": "2024"` from CrossRef — yet the script reported `55/55 verified, 0 failed`!
  2. **Misses all non-DOI sources & `.md` pandoc keys**: Extracts DOIs only (`:21-37`). When following Phase 6 step 4 (`[@key]` in `.md`, DOIs only in `.bib`, `SKILL.md:316-330`), running `verify_citations.py my_literature_review.md` (`SKILL.md:286,620`) finds **0 DOIs** unless the user manually passes the `.bib` file (as done in `examples/wildfire-streamflow/README.md:50`).
  3. **No `.md` ↔ `.bib` cross-check**: Does not check for undefined `[@key]` citations or uncited `.bib` entries.
  4. **Always exits `0`**: `main()` (`:195-235`) never returns non-zero when `report['failed']` is non-empty, breaking automated gating.
  5. **Other bugs**: No DOI deduplication before querying (`:129-149`); `message.get('title', [''])[0]` and `message.get('container-title', [''])[0]` (`:69,72`) raise `IndexError` when CrossRef returns an empty list `[]`; `verify_url()` (`:109-119`) and `format_citation_nature()` (`:174-193`) are dead code never called; no CrossRef polite-pool `mailto:` header; no retraction check.

### 9. Hallucination Guards
- **Partial safeguards**: Requires DOI resolution verification + `*_citation_report.json` artifact (`SKILL.md:280-301`); requires disclosing tooling substitutions and paywall/abstract-only limits in a Methodology Deviation Note (`examples/wildfire-streamflow/wildfire_streamflow_review.md:55,202-203`); explicitly instructs **not** to hallucinate/call absent `generate_schematic.py` scripts (`README.md:44-47`, `SKILL.md:58-60`).
- **Missing safeguards**: No field-level BibTeX verification (allows wrong year/authors/title attached to a real DOI), no non-DOI citation verification, no claim-level quote verification against full text, no PRISMA arithmetic audit, and **prestige-bias instructions** (`SKILL.md:478-519`, `references/database_strategies.md:253-358` instructing preference for "Harvard, Stanford, MIT, Oxford", `h-index > 40`, and Nature/Science/Cell) that actively conflict with unbiased systematic-review methodology.

### 10. Multi-Agent Roles
- **None.** Single-agent skill (`allowed-tools: Read Write Edit Bash`, `SKILL.md:4`). Mentions dual independent screening only as human-review best practice (`SKILL.md:536`, `assets/review_template.md:100,123`), with no subagent spawning or verifier-role separation.

### 11. Writing / Review / Rebuttal Skills
- **Review writing & publication-grade PDF generation only** (no peer-review or rebuttal workflows):
  - **Standout PDF pipeline** (`scripts/generate_pdf.py:12-122`, `references/citation_styles.md:168-228`):
    - Converts Markdown → PDF via `pandoc` + `--pdf-engine=xelatex` (1in margin, 11pt, blue hyperlinks, optional `--toc` / `--number-sections`).
    - Auto-detects sibling `.bib` file (`Path(markdown_file).with_suffix('.bib')`, `:81-88`) and activates `--citeproc` with `-M link-citations=true` and `-M link-bibliography=true` so every `[@key]` becomes a clickable internal link to its reference entry and every reference links to its DOI.
    - Searches both cwd and markdown parent dir for `<style>.csl` (`:93-97`) and falls back gracefully with a `stderr` warning if the `.csl` is absent (`:98-105`) instead of crashing pandoc.
    - Provides `--check-deps` preflight (`:124-150`) and documents `--no-numbers` to prevent double numbering on hand-numbered headings (`SKILL.md:355-356`).
  - Notes external venue-style guides (`venue-templates`, `brand-guidelines`, `SKILL.md:655-668`), which are **not bundled** in this repo (leftovers from K-Dense's larger skill pack).

### 12. CLI Ergonomics / Install / UX
- **Manual, fragile installation**: Requires manually copying 4 paths into `~/.claude/skills/literature-review/`, separately cloning `openags/paper-search-mcp`, installing `uv`, running `uv sync`, running `sed` to patch `<REPO_PATH>` into a second skill file, `pip install requests`, and installing `pandoc` + `xelatex` (`README.md:91-251`).
- **Hardcoded personal machine paths**: `SKILL.md:24,28,108,113,118,579` hardcode `/Users/shuai/github/paper-search-mcp`; `examples/wildfire-streamflow/sources/search_log.md:96` hardcodes `/Users/a02388352/paper-search-mcp`.
- **Broken/crude script CLIs**: Both `search_databases.py:241-267` and `generate_pdf.py:169-186` hand-parse `sys.argv` without `argparse`/`click`, silently ignoring unknown flags. Specifically, `SKILL.md:338,631` instructs passing `--output my_review.pdf` to `generate_pdf.py`, **which `generate_pdf.py` completely ignores** (it only accepts `output_pdf` as positional `sys.argv[2]`, `:170`!).
- **Unsafe autonomous-install prompt**: `README.md:148` and `SKILL.md:733-737` explicitly tell AI agents *not* to ask the user before installing OS packages (`apt-get install -y`, `winget install -e --accept-source-agreements --accept-package-agreements`).

### 13. Cross-Platform & Cross-Brain Support
- **OS support**: Documentation thoughtfully covers macOS (`brew`), Linux (`apt-get`), and Windows (`py`, `winget`, `choco`, MiKTeX, `README.md:52-80`, `SKILL.md:715-726`). In practice, setup/workflow scripts in `README.md:154-246` and `SKILL.md:162` rely on POSIX shell commands (`sed`, `realpath`, `jq`, `/tmp/...`, `/Users/shuai/...`), and `generate_pdf.py:49,145,147` omits Windows install hints.
- **Cross-brain support**: Mentions `~/.agents/skills/literature-review/` (`README.md:100`) and carries `openclaw` frontmatter metadata (`SKILL.md:6-7`, including unused `OPENROUTER_API_KEY`), but instructions depend on Claude Code's `WebSearch`/`WebFetch` tool names and `/literature-review` slash invocation.

### 14. Tests & CI
- **Zero automated tests and zero CI.** No `tests/` directory, no `pytest`, no GitHub Actions workflows, no `pyproject.toml`, no linting or type checks. Only an ad-hoc 2-command manual smoke test in `README.md:236-249`.

---

## Explicit Weaknesses, Bugs & Missing Safeguards (Code-Grounded)

1. **Silent CLI flag bug (`scripts/generate_pdf.py:169-187`)**: `SKILL.md:338,631` documents `--output <pdf>`, but `generate_pdf.py` only checks positional `sys.argv[2]` and silently drops `--output`. Also `--check-deps` (`:164-166`) always calls `sys.exit(0)` even when `check_dependencies()` returns `False`.
2. **Broken/fragile post-processor (`scripts/search_databases.py`)**:
   - **Null-value crashes**: `result.get('doi', '').lower()` (`:98`) and `result.get('title', '').lower()` (`:99`) raise `AttributeError` whenever JSON has explicit `"doi": null` or `"title": null` (common in academic search APIs). `rank_results` (`:131,133`) crashes with `TypeError` if `citations` is `None` or `year` mixes `int` and fallback string `'0'`.
   - **Order-dependent deduplication bug** (`:102-107`): If a DOI-less record precedes a record with the same title *and* a DOI, `if not doi and title in seen_titles:` evaluates `False` for the second record, keeping both duplicates.
   - **Corrupted stdout**: Progress messages (`:272,276,280`) print to `stdout`, corrupting `--format json` or `--format bibtex` output whenever `--output` is omitted.
   - **Schema mismatch & broken BibTeX export** (`:53-78`): Expects flat `first_author` (rarely present → produces colliding `unknown0000` keys!), string `authors` (whereas `paper-search-mcp` emits author lists), and does zero BibTeX escaping.
   - **Misleading name**: Named `search_databases.py` with docstring claiming to search databases (`:3-4`), when it only transforms existing JSON files.
3. **False-confidence citation verification (`scripts/verify_citations.py`)**:
   - Checks DOI handle resolution only — never validates title, authors, year, or venue against the document/BibTeX (verified bug: missed `meili2023` year=2023 vs CrossRef 2024 in the repo's own example!).
   - Fails to detect non-DOI citations or pandoc `[@key]` citations when run on `.md` instead of `.bib`; fails to deduplicate DOIs; crashes (`IndexError`) on empty CrossRef `title`/`container-title` arrays (`:69,72`); never exits non-zero on failures (`:195-235`).
4. **Hardcoded paths, stale metadata, and broken docs**:
   - Hardcoded `/Users/shuai/github/paper-search-mcp` (`SKILL.md:24,28,108,113,118,579`) and `/Users/a02388352/paper-search-mcp` (`examples/wildfire-streamflow/sources/search_log.md:96`).
   - Unused `OPENROUTER_API_KEY` in `SKILL.md:6-7`; references to unbundled K-Dense skills (`pydeseq2`, `scanpy`, `venue-templates`, `SKILL.md:645-668`); broken anchor link `#the-3050-paper-rule` in `README.md:15`.
   - Internal PRISMA count contradiction inside the worked example (`~60` in `wildfire_streamflow_review.md:79` vs `~50` in `:92`).
5. **Governance / bias issues**:
   - Instructs agents to run package managers (`apt-get -y`, `winget --accept-source-agreements`) without user confirmation (`README.md:148`, `SKILL.md:733-737`).
   - Prescribes prestige-biased selection (preferring Harvard/Stanford/MIT/Oxford authors, `h-index > 40`, Nature/Science/Cell, `SKILL.md:478-519`), undermining unbiased systematic-review standards.
   - Bundles CC BY-SA 3.0 `apa.csl` inside an MIT repo without flagging the mixed license in `README.md`/`LICENSE`.

---

## Standout Ideas Worth Considering for Q1 Research OS

1. **The 30–50 Retained-Paper Minimum Corpus Gate** (`SKILL.md:92-95,210-218,525,568`): A concrete, enforceable anti-shallowness rule that treats `<30` retained papers after Round 1 as a search-coverage bug rather than sparse literature, triggering iterative query expansion + source broadening + citation chaining (or an explicit documented justification for genuinely narrow niches).
2. **Pandoc `[@key]` + sibling `.bib` + `--citeproc` + `link-citations=true` / `link-bibliography=true` PDF Pipeline** (`scripts/generate_pdf.py:81-105`, `SKILL.md:308-330`, `references/citation_styles.md:168-228`): Auto-generating the References section from verified BibTeX with clickable internal PDF hyperlinks from in-text citations to bibliography entries and outward to DOIs — plus graceful CSL fallback and `--no-numbers` awareness.
3. **Balanced-Parenthesis DOI Regex Extraction** (`scripts/verify_citations.py:21-37`): Specifically preserving embedded balanced parentheses in legacy Elsevier/Wiley DOIs (`10.1016/0022-1694(93)90119-t`) while stripping unbalanced surrounding prose punctuation `)` — a subtle real-world bug many naive DOI extractors fail on.
4. **Explicit `sources/search_log.md` + Methodology Deviation Disclosure** (`examples/wildfire-streamflow/sources/search_log.md:1-163`, `wildfire_streamflow_review.md:55,202-203`): Persisting every query, source set, candidate count, exclusion category, and paywall/tooling deviation as a first-class reproducible artifact alongside the manuscript (stronger when upgraded to machine-validated CSV/JSON + automatic PRISMA counts in Q1 Research OS).
5. **Comprehensive PRISMA / Systematic-Review Manuscript Template** (`assets/review_template.md:1-420`): Ready-made scaffolding covering PROSPERO registration, PICO, Cochrane RoB 2.0 / ROBINS-I / NOS / AMSTAR 2, GRADE evidence certainty, CRediT authorship, and Appendices A–G, paired with the strict rule to write **thematic synthesis rather than paper-by-paper summaries** (`SKILL.md:249-266`).
6. **End-to-End Worked Example Bundle as Golden Reference** (`examples/wildfire-streamflow/`): Shipping a complete real-world output bundle (`search_log.md` + `.bib` + `citation_report.json` + `.md` + `.pdf`) clarifies expected artifact quality immediately — in Q1 Research OS, such golden examples should be CI-verified to avoid internal inconsistencies like `meili2023` or `~60` vs `~50`.
