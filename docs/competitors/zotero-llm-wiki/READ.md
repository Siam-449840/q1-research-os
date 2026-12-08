# Competitor Audit: `zotero-llm-wiki`

- **Repository URL:** `https://github.com/nebula0/zotero-llm-wiki`
- **Audited Commit SHA:** `ffba96bd5471f961a5948bd678427a7bd92da0ac`
- **Commit Date:** `2026-11-01`
- **Exact Licence:** **MIT License** — `Copyright (c) 2026 Nebula0` (`LICENSE:1-21`). Includes a trademark disclaimer noting no affiliation with Zotero / Corporation for Digital Scholarship (`README.md:419`).
- **Audit Scope & Security Posture:** Static inspection via `read_file` only; zero scripts, builds, or tests were executed. All 55 non-binary files were read in full; 9 binary/SVG/lockfile assets were skipped and enumerated below.

---

## 1. File Inventory (Every File Read)

### 1.1 Non-Binary Files Read (55 files)

| path | lines | one-line takeaway |
|---|---:|---|
| `.claude-plugin/marketplace.json` | 14 | Claude Code plugin marketplace catalog registering `zotero-llm-wiki` at `./plugins/zotero-llm-wiki`. |
| `.gitignore` | 4 | Ignores `__pycache__/`, `*.pyc`, `.DS_Store`, `dist/`. |
| `LICENSE` | 21 | MIT License (`Copyright (c) 2026 Nebula0`). |
| `README.md` | 419 | English top-level guide covering all 4 entry points (Paper Chat XPI, `paper-ask`, `paper-search`, full Obsidian wiki). |
| `README.zh-TW.md` | 417 | Traditional Chinese mirror of `README.md` (verified faithful translation; omits the EN language-caveat callout). |
| `docs/paper-chat-install.md` | 155 | Step-by-step EN install & FAQ guide for Paper Chat on Windows/macOS (Claude Code vs API key). |
| `docs/paper-chat-install.zh-TW.md` | 155 | Traditional Chinese mirror of `docs/paper-chat-install.md` (verified 1:1 translation). |
| `docs/zotero-api-key.md` | 85 | Bilingual EN/zh-TW illustrated guide for creating a Zotero API key and saving it via clipboard without pasting into LLM chat. |
| `plugins/zotero-llm-wiki/.claude-plugin/plugin.json` | 19 | Claude Code plugin manifest (`v1.1.1`) for `zotero-llm-wiki`. |
| `plugins/zotero-llm-wiki/agents/lit-search.md` | 64 | `sonnet` subagent spec for bulk citation-tracking/metadata verification, outputting validated JSON batch files (`--check` only). |
| `plugins/zotero-llm-wiki/scripts/litcommon.py` | 61 | Cross-platform shared config (`~/.config/lit-tools/config.json`), read-only Zotero URI (`?immutable=1`), SSL cert fallback, vault discovery. |
| `plugins/zotero-llm-wiki/scripts/litlib.py` | 899 | Core engine: OpenAlex client/cache, Zotero SQLite reader, reading-progress inference, PDF cover cropper, JSONL event-log validator, `--preview` staging, and Obsidian page/task rebuilder. |
| `plugins/zotero-llm-wiki/scripts/zot.py` | 101 | Read-only Zotero PDF CLI (`status`, `find`, `grep`, `page`, `open`, `notes`, `hl` copy-highlight) with JSON text caching via PyMuPDF. |
| `plugins/zotero-llm-wiki/scripts/zotann.py` | 174 | Zotero Web API v3 client for writing/listing/deleting strictly grey (`#aaaaaa`) `AI/*` highlights with hyphenation-aware PDF rect matching and preview-by-default (`--send`). |
| `plugins/zotero-llm-wiki/skills/lit-library/SKILL.md` | 82 | Operational skill for literature search, review-first mechanism mapping, batch preview/import, and JSONL logging via `litlib.py`. |
| `plugins/zotero-llm-wiki/skills/lit-library/規則.md` | 181 | Canonical specification ("source of truth") for event-sourced rebuilds, color coding, AI annotation permissions, reading levels, evidence hierarchy, and JSONL schema rules. |
| `plugins/zotero-llm-wiki/skills/lit-reading/SKILL.md` | 120 | Operational skill for Zotero PDF reading (`zot.py`), evidence/inference separation, automatic grey highlights (`zotann.py`), append-only AI notes, and `AI閱讀` logging. |
| `plugins/zotero-llm-wiki/skills/lit-setup/SKILL.md` | 90 | Interactive step-by-step setup wizard (Python/PyMuPDF, Zotero/BBT, clipboard API key, starter vault copy, tag vocabulary, Obsidian plugins). |
| `plugins/zotero-llm-wiki/starter-vault/.obsidian/appearance.json` | 1 | Enables the `litlib` Obsidian CSS snippet by default. |
| `plugins/zotero-llm-wiki/starter-vault/.obsidian/snippets/litlib.css` | 5 | Hides verbose frontmatter properties and the add-property button on generated `.litlib` paper pages. |
| `plugins/zotero-llm-wiki/starter-vault/2_paper/文獻卡片.base` | 100 | Obsidian Bases views (card wall, by topic, unread, table, single-collection example) for human reading cards in `2_paper/notes`. |
| `plugins/zotero-llm-wiki/starter-vault/2_paper/文獻庫.base` | 205 | Obsidian Bases views (All, Recent, Card wall, By category, Unread-by-AI-depth, Need PDF, Has todos, Candidates & Excluded, Our Lab) for `2_paper/文獻庫`. |
| `plugins/zotero-llm-wiki/starter-vault/2_paper/文獻庫資料/設定.json` | 20 | Starter config template for research topic description, lab members (`本團隊`), and controlled tag vocabulary (`topic/*`, `type/*`). |
| `plugins/zotero-llm-wiki/starter-vault/templates/zotero-card.md` | 124 | Nunjucks template for Obsidian Zotero Integration merging all attachment annotations, separating human colors vs grey AI tags, and preserving `{% persist "obsidian-only" %}`. |
| `plugins/zotero-llm-wiki/zotero-integration-settings.json` | 24 | Preconfigured Obsidian Zotero Integration plugin settings (`文獻卡片` export format + Zotero URI cite format). |
| `standalone/build.py` | 55 | Packages `paper-ask` and `paper-search` into standalone ZIPs in `dist/`, rewriting setup hints, stamping `VERSION`, and asserting zero leaked plugin references. |
| `standalone/paper-ask/SKILL.md` | 102 | Bilingual standalone skill for Zotero-only PDF Q&A with page quotes, optional grey highlights, and optional Markdown notes (strict no-web-search / no-memory rule). |
| `standalone/paper-search/SKILL.md` | 94 | Bilingual standalone skill for OpenAlex-verified literature search, citation tracking, optional CSV logging, and Zotero desktop import. |
| `standalone/paper-search/scripts/papers.py` | 492 | Standalone CLI (`status`, `library`, `search`, `cites`, `fetch`, `save`, `folder`, `add`, `ris`) with local Zotero Connector HTTP ingestion (`127.0.0.1:23119`) and OA PDF attachment. |
| `zotero-addon/.gitignore` | 3 | Ignores `node_modules/`, `build/`, `addon/lib/`. |
| `zotero-addon/CLAUDE.md` | 28 | Maintainer notes on building/testing Paper Chat and Zotero 9.0.6 runtime quirks (omni.ja inspection, compartment JSON bridging, macOS keychain `USER`, Windows `cmd.exe` arg rules). |
| `zotero-addon/README.md` | 104 | English guide for the Paper Chat Zotero plugin covering dual backends, settings, storage, privacy, limitations, and dev commands. |
| `zotero-addon/README.zh-TW.md` | 104 | Traditional Chinese mirror of `zotero-addon/README.md` (verified 1:1 translation). |
| `zotero-addon/addon/bootstrap.js` | 43 | Zotero bootstrap entry point; polyfills web globals (`ReadableStream`, `AbortController`, `Headers`, etc.) from main window and loads plugin scripts. |
| `zotero-addon/addon/content/claude-code.js` | 205 | Subscription backend: locates `claude` binary & `~/.claude*` config dirs, runs sandboxed `claude -p` (`--tools=`, `--strict-mcp-config`, `--setting-sources=`), parses `stream-json`. |
| `zotero-addon/addon/content/claude.js` | 87 | Anthropic SDK backend: builds prompt-cached (`ttl: '1h'`) citable document requests (`citations: { enabled: true }`), streams responses, maps SDK error classes. |
| `zotero-addon/addon/content/core.js` | 430 | Pure Zotero-free engine: `buildDocument` char-to-PDF mapping, `rangeToHighlights`, `findQuote` fuzzy/ellipsis/NFKC matcher for `⟦…⟧`, Markdown parser, comment & note HTML builders, FNV-1a hash. |
| `zotero-addon/addon/content/panel.css` | 173 | Zotero native-variable CSS for the right-pane chat UI, per-question color badges, clickable citation pills, and inline settings drawer. |
| `zotero-addon/addon/content/paperchat.js` | 874 | Main Zotero integration: item-pane section registration, PDF.js iframe `getPageData` extraction, thread/cache management, LoginManager API key storage, Zotero annotation/note creation, jump-to-highlight, text-selection popup. |
| `zotero-addon/addon/locale/en-US/paper-chat.ftl` | 4 | Fluent EN localization for pane header/sidenav ("Ask Claude"). |
| `zotero-addon/addon/locale/zh-TW/paper-chat.ftl` | 4 | Fluent zh-TW localization for pane header/sidenav ("問 Claude"). |
| `zotero-addon/addon/manifest.json` | 20 | Zotero addon manifest (`v0.1.2`, Zotero `7.0`–`9.*`, `update_url` pointing to GitHub latest release). |
| `zotero-addon/addon/prefs.js` | 7 | Default Zotero preferences (`backend: auto`, `model: claude-opus-5-5`, `effort: medium`, `autoNote: true`). |
| `zotero-addon/build.mjs` | 33 | `esbuild` bundler for `@anthropic-ai/sdk` (`firefox128` IIFE) + `zip` packager for `build/paper-chat.xpi` and `paper-chat-updates.json`. |
| `zotero-addon/package.json` | 16 | Package config pinning `@anthropic-ai/sdk@0.131.0` and `esbuild@0.28.2`, exposing `build`, `test`, `e2e` scripts. |
| `zotero-addon/src/anthropic-entry.js` | 4 | Re-exports `@anthropic-ai/sdk` onto `globalThis.Anthropic` for Zotero's subscript loader. |
| `zotero-addon/test/claude-code.test.mjs` | 46 | Unit tests (`node:test`) verifying `claude -p` sandboxing flags, Windows-safe arg invariants, session resume, error mapping, and `</paper>` escaping. |
| `zotero-addon/test/claude.test.mjs` | 54 | Unit tests verifying cached citable document request layout, append-only history preservation, and model-gated `effort`/`fallbacks`. |
| `zotero-addon/test/core.test.mjs` | 177 | Unit tests verifying hyphenation joining, cross-page rect splitting, citation dedup, Markdown/HTML escaping, `findQuote` NFKC/ellipsis/fuzzy matching, and streaming quote hiding. |
| `zotero-addon/test/e2e/make_fake_cc.py` | 34 | Generates a mock `claude` bash executable and `stream-json` fixtures (including an unmatched quote) for isolated Zotero E2E runs. |
| `zotero-addon/test/e2e/make_pdf.py` | 28 | Generates a 2-page synthetic test PDF via PyMuPDF containing a hyphenated line break (`experi-\nmental`). |
| `zotero-addon/test/e2e/plugin/bootstrap.js.in` | 188 | Injected Zotero E2E test harness plugin driving import, PDF extraction, mocked API + fake CLI Q&A, highlight/note verification, turn removal, and window screenshots. |
| `zotero-addon/test/e2e/plugin/manifest.json` | 1 | Manifest for the temporary `paper-chat-e2e@test` harness addon. |
| `zotero-addon/test/e2e/run.sh` | 56 | Launches an isolated macOS Zotero profile/data dir to execute the full E2E suite without touching the user's real library. |
| `zotero-addon/test/e2e/show.py` | 13 | Parses E2E `result.json`, prints pass/fail checklist, exits non-zero on failure. |

### 1.2 Binary / SVG / Lockfile Assets Skipped (9 files)

- `docs/images/paper-chat/demo.png` (PNG screenshot)
- `docs/images/zotero-api-key/01.png`, `02.png`, `03.png`, `04.png` (4 PNG screenshots)
- `zotero-addon/addon/icons/chat16.svg`, `chat20.svg`, `chat48.svg` (3 SVG icons)
- `zotero-addon/package-lock.json` (npm lockfile)

---

## 2. Deep Architecture & Capabilities Breakdown

`zotero-llm-wiki` is a **three-tier research ecosystem** combining: (1) **Paper Chat**, a native Zotero 7–9 reader plugin (`zotero-addon/`); (2) **Full Obsidian LLM Wiki**, an event-sourced Claude Code plugin (`plugins/zotero-llm-wiki/`); and (3) **Standalone Skills** (`standalone/paper-ask` and `standalone/paper-search`) packaged cleanly via `standalone/build.py:17-55`.

### 2.1 Paper Search Sources
- **Primary & sole programmatic database: OpenAlex** (`plugins/zotero-llm-wiki/scripts/litlib.py:103-156`, `standalone/paper-search/scripts/papers.py:56-116`).
  - Uses stdlib `urllib.request` with selective `select=` projection (`OA_FIELDS`, `litlib.py:103-104`, `papers.py:56-57`) and optional free API key from `~/.config/openalex/api_key` (`litcommon.py:38-40`).
  - Reconstructs abstracts from `abstract_inverted_index` (`litlib.py:112-124`, `papers.py:86-96`).
  - `litlib.py:148-153` adds exact-title fallback search (`filter=title.search:...` + `simple(title)` exact match) when a DOI returns 404 (notably for recent arXiv DOIs).
  - Local per-DOI JSON cache stored in `2_paper/文獻庫資料/openalex/` (full plugin, `litlib.py:27,140-156`) or `~/.cache/lit-tools/openalex/` (standalone, `papers.py:33,104-116`).
- **Secondary / manual discovery:** Skills advise using LLM `WebSearch` for niche sub-topic discovery and falling back to arXiv abstract pages, Semantic Scholar, and Crossref when OpenAlex lacks an abstract (`plugins/zotero-llm-wiki/skills/lit-library/SKILL.md:46,51`, `plugins/zotero-llm-wiki/agents/lit-search.md:28,33`), but **every candidate must still be verified via OpenAlex `fetch`**, and no API clients exist for Crossref, PubMed, Semantic Scholar, or arXiv.

### 2.2 Citation Snowballing
- **Bidirectional citation tracking via OpenAlex** in both `litlib.py track <DOI> 往前|往後` (`litlib.py:726-741`) and `papers.py cites <DOI> refs|citedby` (`papers.py:242-254`):
  - **Backward (`refs` / `往前`):** Batches `referenced_works` IDs in chunks of 50 (`filter=openalex:W1|W2|...`), sorts descending by `cited_by_count` (`litlib.py:730-735`, `papers.py:244-249`).
  - **Forward (`citedby` / `往後`):** Queries `filter=cites:{openalex_id}&sort=cited_by_count:desc` (`litlib.py:736-738`, `papers.py:250-252`).
- **In-library citation graph:** `litlib.py:379-385` computes internal `cites` and `cited_by_lib` wikilinks (`[[citekey]]`) across all papers in the vault using OpenAlex `referenced_works`, rendered in each Obsidian paper page (`litlib.py:470,519-522`).
- **Automatic deduplication markers during snowballing:** `show_hits()` annotates every hit with `★` (already in Zotero/library) and `✗` (previously excluded + exclusion reason) (`litlib.py:703-715`, `papers.py:209-232`).

### 2.3 PDF / Full-Text Reading
Two distinct, remarkably well-crafted pipelines exist:
1. **CLI On-Demand PDF Extraction (`zot.py:20-74`)**:
   - Reads Zotero's `zotero.sqlite` via read-only URI (`?immutable=1`, `litcommon.py:29`) so it works safely while Zotero desktop is open.
   - Extracts per-page text with PyMuPDF (`pymupdf`) and caches per attachment key at `~/.cache/lit-tools/pdftext/{att}.json` (`zot.py:26-35`).
   - Supports locate-before-read workflow: `zot.py grep <key> "regex"` (returns page numbers + ±150-char context, `zot.py:61-67`), `zot.py page <key> <page>` (`zot.py:97`), and `zot.py open <key> <page>` (`zotero://open-pdf/...`, `zot.py:98`).
2. **In-Zotero Character-Exact PDF Extraction (`zotero-addon/addon/content/paperchat.js:267-308` & `core.js:25-108`)**:
   - Extracts per-character geometry directly from Zotero's internal PDF.js reader via `PDFViewerApplication.pdfDocument.getPageData({ pageIndex })` bridged across chrome/content compartments via `iw.JSON` (`paperchat.js:279-303`).
   - `buildDocument()` (`core.js:25-49`) rejoins line-end hyphenations by skipping `ch.ignorable` (`core.js:41-42`), injects `[Page {label}]` markers mapped to `-1` in `Int32Array` index maps (`pageOf`, `charOf`), and enforces a `>= 100` char OCR check and `<= 2,500,000` char size cap (`paperchat.js:304-306`).
   - Maps character spans back to exact per-line PDF rects (`rectsFromChars`, `core.js:52-65`), even splitting citations that cross page boundaries into separate per-page highlights (`rangeToHighlights`, `core.js:75-108`).
- **Text-only limitation:** Neither pipeline processes figures/images or runs OCR (`README.md:57`, `zotero-addon/README.md:77-78`).

### 2.4 Zotero Integration & LLM Wiki / Obsidian KB
- **Zotero Read-Only Local Access:** `litcommon.py:29`, `litlib.py:163-208`, `zot.py:17-59`, `papers.py:119-169` query `zotero.sqlite` using `?immutable=1`, reading items, creators, manual vs auto tags, nested collection paths, PDF attachments, `lastRead` timestamps, annotations (type/color/comment/rects/tags), and non-`paper-chat` notes.
- **Zotero Write Paths (Zero Direct SQLite Mutation):**
  - *Grey AI Annotations (CLI):* `zotann.py:50-165` writes exclusively via **Zotero Web API v3** (`api.zotero.org/users/{uid}/items`) with `If-Unmodified-Since-Version` on deletes (`zotann.py:164`) and strict color RBAC (`AI_COLOR = "#aaaaaa"`, `zotann.py:18,160`).
  - *Direct Local Paper + OA PDF Ingestion (Standalone):* `papers.py:368-452` posts directly to Zotero Desktop's local connector server (`http://127.0.0.1:23119/connector/{getSelectedCollection,saveItems,saveAttachment}`) with **no API key needed**, prioritizing OA repository PDFs (arXiv/institutional repos before publisher sites, `papers.py:74-81`), verifying `%PDF` magic bytes and 60 MB cap (`papers.py:401-402`), with RIS export fallback (`papers.py:339-366`).
  - *Native In-Process Zotero Plugin (Paper Chat):* `paperchat.js:488-582` writes native Zotero annotations via `Zotero.Annotations.saveFromJSON`, manages a tagged `paper-chat` child note via `Zotero.Item('note')`, and jumps to highlights via `Zotero.Reader.open(att.id, { annotationID })`.
- **Event-Sourced Obsidian LLM Wiki (`litlib.py`, `規則.md`)**:
  - **Single Source of Truth:** Zotero state + append-only JSONL logs (`2_paper/文獻庫資料/{任務,搜尋,來源,決策,AI閱讀,標籤}.jsonl`) + OpenAlex cache (`openalex/*.json`).
  - **Deterministic Projection (`litlib.py rebuild`):** Regenerates `2_paper/文獻庫/{citekey}.md`, `2_paper/任務/{task}.md`, and PDF cover images `1_attachment/封面/{citekey}.jpg` (priority: user area-selection commented `cover` > first area selection > largest raster image in pages 1–3 > top of page 1, `litlib.py:227-286`). Only rewrites files whose content changed to minimize Git noise (`litlib.py:274,626,638`).
  - **Human Reading Progress Inference (`reading_signals`, `litlib.py:288-323`):** Infers human reading level `0–4` from non-grey, non-`paper-chat` highlights, page-coverage fraction (`<= 0.5` vs `> 0.5`), comments/notes, and `lastRead`, overridable by Zotero `閱讀/*` tags. Tracks `ai_adopted` when a human recolors an `AI/`-tagged grey highlight to their own color (`litlib.py:300-303`)!
  - **Obsidian Bases Integration:** Ships `文獻庫.base` (9 views including "Unread sorted by AI reading depth", "Need PDF", "Has Purple Todos", "Our Lab") and `文獻卡片.base` (5 views), plus `zotero-card.md` Nunjucks template (`starter-vault/templates/zotero-card.md`) and `litlib.css` property filter.

### 2.5 Structured JSON Research Tables & Validation
- **Strict Event-Log Schema Validator (`litlib.py:35-50, 744-791`)**:
  - Enforces 6 JSONL schemas (`任務`, `搜尋`, `來源`, `決策`, `標籤`, `AI閱讀`) with required fields, unknown-field rejection, enum constraints, referential integrity (tasks must exist before searches/sources; search IDs `SYYYYMMDD-n` must exist before search-sourced entries), and controlled tag vocabulary lookup against `設定.json` (`litlib.py:781-785`).
  - Atomic batch validation (`import_batch`, `litlib.py:815-885`): all errors collected across the whole batch; **nothing is written if any entry fails** (`litlib.py:870`). Supports `--check` (dry-run) and `--preview` (renders `2_paper/待匯入/{task}.md` using the exact task-page renderer with `🆕` markers for human review before committing, `litlib.py:873-885`).
- **Standalone CSV Ledger (`papers.py:34-37, 171-207, 265-299`)**:
  - Atomic temp-file write (`utf-8-sig` BOM for Excel compatibility, `papers.py:192-200`), preserving user-added custom columns (`papers.py:187`), rejecting invalid status/basis or exclusions lacking a reason (`papers.py:274-282`), and auto-populating all bibliographic columns exclusively from OpenAlex (`papers.py:285-294`).

### 2.6 Lit Review Structure
- **Review-first "Mechanism Map" (`機制地圖`) methodology** (`plugins/zotero-llm-wiki/skills/lit-library/SKILL.md:41-49`, `standalone/paper-search/SKILL.md:32-36`):
  1. Check existing Zotero library & past search logs first (`L rebuild`, `L find` / `P library`).
  2. For new topics, read 2–4 high-citation review papers in full and synthesize a field/mechanism map note (`筆記/`).
  3. Execute focused **one-subtopic-per-query** iterative searches using domain terminology + backward/forward citation tracking from seed papers.
  4. Record every search query, result count, kept paper (with `為何抓` + `主要貢獻` + `依據`), and **excluded paper with explicit exclusion reason** into a per-task audit trail (`2_paper/任務/{task}.md`, `litlib.py:535-616`).
- Explicitly warns that web-search rankings are opaque and non-reproducible and must **not** be presented as systematic-review evidence (`lit-library/SKILL.md:61`, `paper-search/SKILL.md:45`).

### 2.7 Deep Research Loops / Query Planning
- **Human-in-the-loop iterative discovery** stays in the main conversation rather than autonomous blind loops (`lit-library/SKILL.md:38`: "Do not delegate discovery to a subagent; agents lack research context and drift").
- Only mechanical high-volume citation snowballing across ~10+ seeds is delegated to the `lit-search` subagent (`agents/lit-search.md:3,20`).
- **Pre-import human approval gate:** `--preview` generates a full staging Markdown page (`2_paper/待匯入/{task}.md`) with abstracts, contributions, evidence levels, and exclusion reasons; papers only enter the JSONL ledger after explicit user sign-off (`lit-library/SKILL.md:59`, `litlib.py:873-885`).

### 2.8 Claim-Evidence Tracking
- **Explicit 5-tier Evidence Hierarchy (`EVIDENCE`, `litlib.py:35`, `規則.md:131-137`):** `全文` (full text) > `摘要` (abstract) > `他人描述` (secondary/snippet) > `僅書目` (metadata only) > `AI 記憶` (AI memory).
- **Programmatically enforced invariants (`litlib.py:777-789, 856-857`)**:
  - AI cannot assign `必引度` (must-cite priority 1–3) if evidence is `僅書目` or `AI 記憶` (`litlib.py:777-780`).
  - `AI閱讀` level `3` (full text read) requires `依據 == "全文"`; level `>= 2` requires a linked AI note `[[…]]`; level `0` forbids `全文`/`摘要` (`litlib.py:786-789`).
  - Claiming `依據 == "摘要"` when OpenAlex has no abstract requires an explicit `摘要來源` field (`litlib.py:856-857`).
- **Tripartite reading discipline** (`lit-reading/SKILL.md:33-34`, `paper-ask/SKILL.md:35-36`): every answer separates **what the paper says** (with `p.N` + verbatim quote), **inference** (explicitly labeled), and **what the paper does not say**.
- **PDF-anchored clickable citations (Paper Chat):**
  - API mode uses Anthropic's native `citations: { enabled: true }` returning `char_location` spans (`claude.js:21`, `core.js:227-230`).
  - Claude Code mode instructs verbatim quotes inside `⟦…⟧` (`claude-code.js:8`), matched back to PDF characters via `findQuote()` (`core.js:119-175`: NFKC + lowercase + punctuation/ligature/hyphen stripping, ellipsis bridging, and 20-char head/tail fuzzy anchoring within ±30% length). Unmatched quotes degrade visibly to `[n]` with a warning tooltip (`paperchat.js:788-794`) instead of silently fabricating a highlight!
- **Hyphenation-tolerant CLI PDF highlighting (`zotann.py:66-95`):** Exact `pg.search_for(text)` first, falling back to NFKC word-by-word matching that merges line-end hyphenated tokens (`experimen-` + `tally`) and thin-space splits, then converts MuPDF coordinates to PDF bottom-left coordinates (`~pg.transformation_matrix`, `zotann.py:110-115`).

### 2.9 Citation Verification
- **Discovery-time bibliographic grounding:** All DOIs/titles/venues/years are fetched from OpenAlex (`litlib.py:841-845`, `papers.py:110-112,285`). Unresolvable DOIs cause batch import or `papers.py save` to abort.
- **No manuscript/BibTeX verification:** There is **no** `.bib` parser, no `bibvet`/`refchecker` integration, and no verification of citations inside a LaTeX/Word draft.

### 2.10 Hallucination Guards
- **Hard-coded refusal of ungrounded metadata:** `litlib.py:841-845` rejects non-`10.` DOIs and any DOI absent from OpenAlex; `papers.py:112` exits with `"Don't fill in its details from memory"`.
- **Strict no-web / no-memory rule in `paper-ask`** (`standalone/paper-ask/SKILL.md:8,24`): if a paper isn't in local Zotero, stop immediately—never search the web or answer from memory even with a disclaimer.
- **Tool-locked Paper Chat CLI (`claude-code.js:85-89`):** Spawns `claude -p` with `--tools=`, `--strict-mcp-config`, `--setting-sources=`, and `--disable-slash-commands`, preventing the model from accessing web search, local files, or MCP servers; escapes `</paper>` inside PDF text (`claude-code.js:101`) to mitigate prompt-boundary breakouts.
- **Visible unverified quote fallback:** Unmatched `⟦…⟧` quotes cannot become PDF highlights and render distinctly as muted `[n]` pills (`core.js:194,231-234`, `panel.css:116`).
- **Preview-before-write gates:** `zotann.py add/delete` preview by default and require `--send` (`zotann.py:136,165`); `litlib.py import-batch` offers `--check` and `--preview` (`litlib.py:873-881`).

### 2.11 Multi-Agent Roles
- Minimal multi-agent surface: only **one** subagent definition (`plugins/zotero-llm-wiki/agents/lit-search.md`, `model: sonnet`) restricted to mechanical batch snowballing and `--check` dry-run validation; it is explicitly forbidden from writing to the JSONL logs (`lit-search.md:58`). All discovery, synthesis, and PDF reading happen in the main agent.

### 2.12 Writing / Review / Rebuttal
- **Not covered.** Only tracks per-task citation roles (`論點`/`實驗`/`理論`/`綜述`) and citation priority (`必引度` 1–3) in `決策.jsonl` (`litlib.py:43-45`) and generates an Obsidian Zotero cite format (`zotero-integration-settings.json:21`). Zero manuscript drafting, LaTeX formatting, statistical analysis, peer review, or rebuttal workflows.

### 2.13 CLI Ergonomics
- Pure Python stdlib (`litcommon.py`, `litlib.py`, `papers.py`, `standalone/build.py`) except optional `pymupdf` for PDF reading/covers/annotations (`zot.py`, `zotann.py`, `litlib.py:216,239`) — zero heavy dependency tree!
- Explicit UTF-8 stdout/stderr reconfiguration for Windows CJK consoles (`litcommon.py:11-13`) and macOS python.org SSL cert fallback (`/etc/ssl/cert.pem`, `litcommon.py:43`).
- Clear, human-actionable error messages (e.g., Excel file lock detection in `papers.py:198-200`, OpenAlex 401/403/429 quota hint in `papers.py:66-70`, Zotero unsynced attachment warning in `zotann.py:133`).
- **Exemplary secret hygiene:** Never asks users to paste API keys into chat; uses clipboard-to-file one-liners (`pbpaste` + `chmod 600` on macOS, `Get-Clipboard` on PowerShell, `docs/zotero-api-key.md:66-73`), and stores Anthropic keys in Firefox/Zotero `Services.logins` Password Manager rather than plaintext prefs (`paperchat.js:175-200`).
- **Paper Chat prompt-cache awareness:** Keeps `thread.messages` strictly append-only (even when a user "removes" a turn, it only sets `turn.hidden = true` and deletes its highlights/note entry, `paperchat.js:530-531`) and freezes `thread.title` (`paperchat.js:377`) so Anthropic's 1-hour ephemeral document cache stays byte-identical (`claude.js:22,27-43`).

### 2.14 Cross-Platform & Cross-Brain Support
- **OS Support:**
  - Python scripts handle Windows/macOS/Linux (`litcommon.py:10-13,43,56-61`).
  - Paper Chat XPI is **tested on macOS only**; Windows support (`claude.exe`/`claude.cmd`, single-line unquoted `--flag=` args, `--system-prompt-file`) was coded defensively from Firefox source inspection and unit-tested, but explicitly **untested on real Windows** (`README.md:58`, `zotero-addon/CLAUDE.md:28`, `claude-code.js:76-95`).
- **AI Brain / IDE Support:**
  - **Claude Code:** First-class (`.claude-plugin/marketplace.json`, `plugin.json`, standalone ZIP skills, `claude -p` backend in Paper Chat, Claudian Obsidian panel).
  - **Anthropic API:** Supported in Paper Chat only (`claude.js`).
  - **Codex / OpenCode / Antigravity (Gemini):** **Zero support.** Hard-coupled to Claude Code & Anthropic SDK; even default models in Paper Chat hardcode speculative/future Anthropic model IDs (`claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5`, `claude-fable-5-1` in `prefs.js:5`, `claude.js:12-14`, `paperchat.js:833`).

### 2.15 Tests & CI
- **Zotero Addon Unit Tests:** 18 tests across 3 `node:test` files (`test/core.test.mjs`, `test/claude.test.mjs`, `test/claude-code.test.mjs`) using `node:vm` to test Zotero-free modules directly. High quality, testing edge cases like hyphenation, cross-page splits, NFKC ligatures, `</paper>` escaping, and Windows `cmd.exe` argument safety.
- **Zotero Addon E2E Suite (`zotero-addon/test/e2e/`):** Sophisticated isolated-profile Zotero harness (`run.sh`, `make_pdf.py`, `make_fake_cc.py`, `plugin/bootstrap.js.in`) that launches a real macOS Zotero instance with a temp data dir, imports a PDF, tests extraction, mocked API streaming, fake Claude Code CLI + session resume, annotation/note creation, turn deletion, and captures UI screenshots via `drawSnapshot`. Optional live Claude Code test via `PAPERCHAT_E2E_CC_CONFIG`.
- **Python Script Tests:** **Zero** automated tests for `litlib.py` (899 lines), `papers.py` (492 lines), `zotann.py` (174 lines), `zot.py` (101 lines), or `litcommon.py` (61 lines).
- **CI:** **None** (no `.github/workflows/`).

---

## 3. Explicit Weaknesses & Missing Safeguards

1. **Single-API Fragility (OpenAlex Only):** No Crossref, PubMed, Semantic Scholar, arXiv, DBLP, or Unpaywall API fallbacks in Python. Papers not yet indexed in OpenAlex are rejected by `import-batch` (`litlib.py:845`) and `papers.py save` (`papers.py:112,285`).
2. **Untested Core Python Engine & No CI:** Over 1,700 lines of mission-critical Python (`litlib.py`, `papers.py`, `zotann.py`, `zot.py`) have zero unit tests and zero CI checks.
3. **Full-Version Language Lock-In:** All schema keys, folder paths, generated Markdown, and Bases views in `plugins/zotero-llm-wiki/` are hardcoded in Traditional Chinese (`litlib.py:24-53`, `README.md:140`), limiting English/multilingual adoption despite EN standalone skills.
4. **Anthropic / Claude Lock-In & Hardcoded Model Strings:** No provider abstraction for Gemini, OpenAI, Codex, OpenCode, or local models; hardcodes `claude-opus-5-5` / `claude-fable-5-1` (`prefs.js:5`, `paperchat.js:833`) and requires paid Claude Pro/Max or Anthropic API billing (`README.md:28,183`).
5. **CLI Prompt-Injection Surface:** While Paper Chat sandboxes `claude -p` cleanly (`--tools=`, `</paper>` escaping), `zot.py page` / `zot.py grep` dump raw untrusted PDF text directly into a full-permission Claude Code session (with Bash/Write tools) with no untrusted-data delimiters or injection warnings (`lit-reading/SKILL.md:27`, `paper-ask/SKILL.md:29`).
6. **Whole-PDF Context Transmission & Privacy/Quota Cost:** Paper Chat sends the entire PDF text to Anthropic on every new conversation (no local RAG/chunking, no figure/table vision, fails above 2.5M chars, `paperchat.js:306,383,404`, `README.md:56-57,405`).
7. **Fragile Zotero Internals & Untested Windows Addon:** `paperchat.js:274` accesses private Zotero internals (`_internalReader._primaryView._iframeWindow.PDFViewerApplication`); Windows Paper Chat is untested on real hardware (`README.md:58`).
8. **Minor Code Bugs & Doc Drift Found During Audit:**
   - **Doc/Code Drift on Paper Chat highlight comments:** `README.md:402` and `docs/paper-chat-install.md:101` state comments start with `"Q1: your question"`, whereas `core.js:374` (`buildComment`) actually writes `"Q1\n<answer>"` (confirmed by E2E check `bootstrap.js.in:63`).
   - **PDF Text Cache Staleness:** `zot.py:29-34` caches extracted PDF text by `att` key alone without checking file `mtime`/`size`; replacing a PDF in-place (e.g., after OCR) serves stale cached text.
   - **Inaccurate `sortIndex` offset on exact match:** `zotann.py:71` uses `pg.get_text().find(text.split()[0])`, which matches the *first* occurrence of the first word on the page rather than the matched passage's actual offset.
   - **Unclosed PyMuPDF/file handles:** `litlib.py:218,240,803`, `zot.py:33,79`, and `zotann.py:99,134` open files/PDFs without `with` context managers.
   - **O(N²) citation reverse-lookup & 26-collision ceiling:** `litlib.py:383-385` linearly scans `papers.values()` per citation edge; `provisional_citekey()` (`litlib.py:341-342`) throws `IndexError` past 26 colliding keys (`a`–`z`).
   - **Windows key file permissions:** `docs/zotero-api-key.md:66` writes `~/.config/zotero/api_key` in PowerShell without tightening NTFS ACLs (unlike `chmod 600` on macOS, line 72).
9. **No Post-Literature Research Lifecycle:** No statistical analysis, independent re-computation, BibTeX/manuscript citation verification, manuscript drafting, peer review, or rebuttal tooling.

---

## 4. Standout Ideas Worth Considering for Q1 Research OS

1. **Event-Sourced Append-Only JSONL Ledger + Deterministic Markdown Projection (`litlib.py:35-50, 618-654`, `規則.md:8-32`):**
   - *"Rules in the skill, guarantees in the code"* (`規則.md:32`): never let an LLM hand-edit generated Obsidian/KB paper pages; funnel all state mutations through validated JSONL logs (`validate()` / `import_batch()`) and deterministically regenerate views.
2. **Programmatically Enforced Evidence-Hierarchy Gates (`litlib.py:35, 777-789, 856-857`):**
   - Machine-enforced rules blocking `must-cite` assignment when evidence is only `metadata_only` or `ai_memory`, requiring an explicit `abstract_source` whenever OpenAlex lacks an abstract, and requiring a linked note file before marking deep reading (`level >= 2`). Directly reinforces Q1 Research OS's Evidence-Bound Constitution!
3. **Staging Preview (`--preview`) Before Corpus Mutation (`litlib.py:873-885`):**
   - Rendering a human-readable Markdown staging page (`2_paper/待匯入/{task}.md`) with `🆕` markers, abstracts, contributions, and exclusion reasons—and deleting it automatically upon commit—is an outstanding human-in-the-loop gate.
4. **Color-Based Human/AI Annotation RBAC + Adoption Telemetry (`zotann.py:18,156-165`, `litlib.py:288-323`):**
   - Reserving grey (`#aaaaaa`) + `AI/*` tags strictly for AI highlights (preventing AI from ever deleting/modifying human colored highlights), while automatically counting human recoloring of an `AI/*` highlight as `ai_adopted` and inferring human reading progress from non-AI highlights.
5. **Zero-API-Key Local Zotero Connector Ingestion + Repository-First OA PDF Priority (`papers.py:74-81, 368-452`):**
   - Posting validated items and `%PDF`-checked OA attachments directly to `http://127.0.0.1:23119/connector/*` (preferring arXiv/institutional repositories over bot-blocking publisher sites), with RIS fallback when Zotero is closed.
6. **Clipboard-Only Secret Onboarding (`docs/zotero-api-key.md:47-74`):**
   - Instructing users to paste the shell command first, copy the key second, then press Enter—keeping API keys completely out of LLM chat transcripts and history!
7. **Tool-Locked Subprocess Mode & Inline `⟦quote⟧` NFKC/Hyphenation Grounding (`claude-code.js:80-103`, `core.js:112-210`):**
   - Running an LLM reader with all tools/MCP/skills disabled, `</paper>` delimiter escaping, NFKC/hyphenation/ellipsis quote-to-PDF-rect verification, and visible degradation (`[n]` unhighlighted) for any unmatched quote.
8. **Read-Only Zotero SQLite (`?immutable=1`) + Live-Lock-Safe Access (`litcommon.py:29`):**
   - Safely inspecting an actively open Zotero desktop library without database lock errors or corruption risk.
9. **Automated Skill Packaging Leak-Check (`standalone/build.py:45-46`):**
   - Regex-asserting at build time that standalone skill bundles contain zero dangling references to monorepo-only sibling skills.
