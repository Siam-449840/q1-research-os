# Competitor Audit: `gs-skills`

- **Repository URL:** `https://github.com/cookjohn/gs-skills`
- **Audited Commit SHA:** `df03c99f1a741ff816e6f0e12c13308279bcd730`
- **Commit Date:** `2026-03-13`
- **Primary Licence:** **MIT License** — `Copyright (c) 2025` (no copyright holder name stated in `LICENSE:3`).
- **Vendored / Third-Party Code:** None. All 11 non-binary files are first-party (though `skills/gs-export/scripts/push_to_zotero.py` shows clear heritage from an earlier PubMed skill — see §3).

---

## 1. File Audit Inventory

### 1.1 All Non-Binary Files Read (11 / 11)

| path | lines | one-line takeaway |
|---|---:|---|
| `.gitignore` | 15 | Ignores `.claude/`, `captcha_check.png`, OS/editor swap files, and Python bytecode. |
| `LICENSE` | 21 | MIT License (`Copyright (c) 2025`, author name omitted). |
| `README.md` | 212 | Bilingual (English + Chinese) setup and architecture overview for 6 Chrome DevTools MCP Google Scholar skills + `gs-researcher` agent. |
| `agents/gs-researcher.md` | 147 | Claude Code orchestrator agent chaining the 6 skills, listing CSS selectors, CAPTCHA pause rule, and bilingual response/pacing guidelines. |
| `skills/gs-search/SKILL.md` | 113 | Basic Google Scholar keyword search via `navigate_page` + async DOM-scraping `evaluate_script` extracting title, authors, journal/year, citedBy, `data-cid`, full-text URL, snippet, related/versions URLs. |
| `skills/gs-advanced-search/SKILL.md` | 118 | Translates natural-language filters into Google Scholar URL params (`q`, `as_sauthors`, `as_publication`, `as_ylo`, `as_yhi`, `as_epq`, `as_oq`, `as_eq`, `as_occt`, `num`, `hl`) + same DOM scrape. |
| `skills/gs-cited-by/SKILL.md` | 103 | Forward citation tracking via `scholar?cites={DATA_CID}` (or searching title first to resolve `data-cid`) + DOM scrape of citing papers. |
| `skills/gs-fulltext/SKILL.md` | 133 | Extracts direct PDF/HTML link (`.gs_ggs a`), publisher URL, regex-parsed DOI, and constructs **Sci-Hub (`https://sci-hub.ru/...`) fallback URLs**; optionally opens best link in Chrome. |
| `skills/gs-navigate-pages/SKILL.md` | 111 | Pagination skill (`next`, `previous`, `page N`) computing `start` offset (`(N-1)*10`) and re-running DOM extraction; frontmatter sets `user-invokable: false`. |
| `skills/gs-export/SKILL.md` | 153 | Fetches Google Scholar cite dialog (`output=cite`), navigates to `scholar.googleusercontent.com` BibTeX URL to bypass CORS, asks LLM to manually convert BibTeX to `/tmp/gs_papers.json`, and invokes `push_to_zotero.py` via a hardcoded Windows `E:/` path. |
| `skills/gs-export/scripts/push_to_zotero.py` | 392 | Stdlib-only Python 3 client for Zotero 7 desktop local Connector API (`127.0.0.1:23119/connector`): 3-step `saveItems` (deterministic MD5 `sessionID` for 409 idempotency) → `download_pdf` → `saveAttachment` + `--list` collections. |

### 1.2 Binary Files Skipped (3 / 3)

- `0317.jpg` — Binary JPEG image; **orphaned** (not referenced in `README.md` or any skill file).
- `0320.jpg` — Binary JPEG image; WeChat group QR code embedded in `README.md:7,123`.
- `qrcode_for_gh_a1c14419b847_258.jpg` — Binary JPEG image; WeChat official account (`未来论文实验室`) QR code embedded in `README.md:7,123`.

---

## 2. Deep Architecture & Capabilities Breakdown

### 2.1 Overall Architecture
- Ultra-lightweight Claude Code skill bundle (`skills/` + `agents/`, installed manually via `cp -r skills/ agents/ .claude/`, `README.md:53-64`) built exclusively on **Chrome DevTools MCP** (`npx -y chrome-devtools-mcp@latest`, `README.md:47`) attached to a user-launched Chrome instance with `--remote-debugging-port=9222` (`README.md:69-77`).
- **Single-Script DOM Scraping Pattern (`README.md:89-96`, `gs-search/SKILL.md:26-72`):** Replaces slow multi-step accessibility-snapshot → click → wait loops with 2 tool calls per query: `mcp__chrome-devtools__navigate_page` + one async `mcp__chrome-devtools__evaluate_script` that polls up to 10s (`20 × 500ms`) for `#gs_res_ccl` or `#gs_captcha_ccl` and returns structured JSON.

### 2.2 Paper Search Sources
- **Google Scholar ONLY** (`scholar.google.com`) via browser DOM scraping (`agents/gs-researcher.md:26-37`):
  - Basic search: `gs-search/SKILL.md:20` (`?q=...&hl=en&num=10`).
  - Filtered search: `gs-advanced-search/SKILL.md:22-35` (author `as_sauthors`, venue `as_publication`, year bounds `as_ylo`/`as_yhi`, exact phrase `as_epq`, OR terms `as_oq`, exclusion `as_eq`, title-only `as_occt=title`, `num=10|20`, `hl`).
  - Pagination: `gs-navigate-pages/SKILL.md:29-39` (`start` offset in increments of 10, checks `#gs_n a.gs_ico_nav_next, #gs_nm a:last-child`).
- **No API sources:** Zero integration with Semantic Scholar, OpenAlex, CrossRef, DBLP, arXiv, PubMed, or OpenReview.

### 2.3 Citation Snowballing
- **Forward citations only (`gs-cited-by/SKILL.md:1-103`):** Navigates to `https://scholar.google.com/scholar?cites={DATA_CID}&hl=en&num=10` (`gs-cited-by/SKILL.md:31`), supports pagination (`gs-cited-by/SKILL.md:94`) and recursive invocation (`gs-cited-by/SKILL.md:96`).
- **Backward references:** Not supported (Google Scholar does not expose structured reference lists).
- **Related articles / versions:** `gs-search/SKILL.md:48-49,62-64` extracts `relatedUrl`, `versionsUrl`, and `versions` count, but no skill consumes them.

### 2.4 Venue / CCF / Impact Factor Lookup
- **None.** Explicitly notes in `gs-advanced-search/SKILL.md:117`: *"Impact factor is not available in Google Scholar — use citation count as a proxy."*

### 2.5 PDF / Full-Text Reading
- **Link discovery only — does NOT read or analyze paper text.**
- `gs-fulltext/SKILL.md:49-84` scrapes Google Scholar's right-hand full-text link (`.gs_ggs a` / `.gs_or_ggsm a`), publisher link (`.gs_rt a`), attempts a naive `doi.org/` prefix regex on the publisher URL (`gs-fulltext/SKILL.md:60-63`), constructs a `https://sci-hub.ru/{doi|paperUrl}` fallback (`gs-fulltext/SKILL.md:79-83`), and optionally opens the preferred link in a new Chrome tab via `mcp__chrome-devtools__new_page` (`gs-fulltext/SKILL.md:121-125`).
- `push_to_zotero.py:239-264` downloads the raw PDF binary via Python `urllib` (with a spoofed Chrome 131 Windows `User-Agent`, minimum 1024-byte size check, and `%PDF-` magic-byte / `application/pdf` Content-Type check) purely to attach it to Zotero.

### 2.6 Zotero Integration (Standout Subsystem)
- **BibTeX Extraction (`gs-export/SKILL.md:23-68`):**
  1. In-page `fetch('https://scholar.google.com/scholar?q=info:{cid}:scholar.google.com/&output=cite', {credentials: 'include'})` parses `#gs_citi a` for the `BibTeX` link and `#gs_citt tr` for formatted citation strings.
  2. Navigates the browser tab directly to the `scholar.googleusercontent.com` BibTeX URL (`gs-export/SKILL.md:57-60`) to bypass cross-origin `fetch()` CORS restrictions, reads `document.body.innerText`, and navigates `back` afterward (`gs-export/SKILL.md:153`).
- **Zotero 7 Local Connector Push (`skills/gs-export/scripts/push_to_zotero.py:1-392`):**
  - Zero-dependency Python 3 stdlib client talking directly to Zotero desktop's built-in local Connector server at `http://127.0.0.1:23119/connector` with `X-Zotero-Connector-API-Version: 3` (`push_to_zotero.py:26,37`). No Zotero API key, no plugin, and no Zotero MCP needed.
  - **Solves Zotero 7.x attachment quirk (`push_to_zotero.py:4-7,187-298`):** Because Zotero 7 ignores `attachments` inside `saveItems`, the script executes a 3-step pipeline:
    1. `POST /connector/saveItems` with a deterministic `sessionID = md5(sorted titles)[:12]` (`push_to_zotero.py:55-58,194-205`), treating HTTP `409 SESSION_EXISTS` as idempotent success (`push_to_zotero.py:209-210`).
    2. Downloads PDF bytes locally via `download_pdf()` (`push_to_zotero.py:239-264`).
    3. Uploads raw PDF binary via `POST /connector/saveAttachment?sessionID={session_id}` with JSON parent linkage in `X-Metadata` (`push_to_zotero.py:267-298`).
  - Supports `--list` via `POST /connector/getSelectedCollection` to inspect the active library and collection tree (`push_to_zotero.py:61-82,303-305`), plus `ping` health check (`push_to_zotero.py:308-311`).

### 2.7 Lit Review, Deep Research, Claim-Evidence, Verification, Writing/Review/Rebuttal
- **Literature review structure:** None (returns flat numbered search/cited-by lists).
- **Deep research / ideation loops:** None.
- **Claim-evidence tracking:** None.
- **Citation verification & hallucination guards:** None beyond scraping Google Scholar directly. Google Scholar BibTeX is notoriously messy/incomplete (and `gs-export/SKILL.md:152` admits it lacks abstracts and DOIs), yet no CrossRef/DBLP/S2 verification or deterministic BibTeX parsing is performed — in fact, `gs-export/SKILL.md:78` explicitly tells the LLM *"Parse the BibTeX yourself and create the JSON array"*, introducing LLM transcription risk!
- **Multi-agent roles:** Single orchestrator agent (`agents/gs-researcher.md`) wrapping 6 skills; no parallel agents, no reviewer/critic roles, no cross-model checking.
- **Writing / review / rebuttal:** None.

### 2.8 CLI Ergonomics, Cross-Platform & Cross-Brain Support
- **Install ergonomics:** Manual `git clone` + `cp -r` (`README.md:53-64`); no Claude plugin marketplace manifest, no package installer.
- **Cross-brain support:** Claude Code–specific YAML frontmatter (`agents/gs-researcher.md:1-12`, `skills/*/SKILL.md:1-5`) and `mcp__chrome-devtools__*` tool names.
- **Cross-platform:** README documents Chrome launch flags for Windows/macOS/Linux (`README.md:69-77`), and `push_to_zotero.py:23-24` explicitly wraps `stdout`/`stderr` in UTF-8 `TextIOWrapper` (helpful for Windows GBK consoles). However, `gs-export/SKILL.md:75` breaks cross-platform portability with a hardcoded Windows path (`E:/gscholar-skills/...`) combined with a POSIX `/tmp/gs_papers.json` path!

### 2.9 Tests & CI
- **None.** Zero test files, zero evals, zero GitHub Actions workflows, zero linters.

---

## 3. Weaknesses, Bugs & Missing Safeguards

1. **Google Scholar Terms of Service & Anti-Bot / CAPTCHA Fragility:**
   - Automated DOM scraping violates Google Scholar's ToS (even `scholar-tools`'s vendored `citation-workflow.md:67` explicitly warns against it).
   - CAPTCHA detection (`gs-search/SKILL.md:35`) only checks `#gs_captcha_ccl` or `'unusual traffic'` in English; fails to detect Google's `/sorry/index` reCAPTCHA redirect page reliably or localized Chinese CAPTCHA text, and has no programmatic rate limiter/backoff (only prose advice *"Pace operations"*, `gs-researcher.md:145`).
   - All extraction relies on brittle undocumented Google Scholar CSS selectors (`#gs_res_ccl .gs_r.gs_or.gs_scl`, `.gs_rt a`, `.gs_a`, `.gs_rs`, `.gs_fl`, `.gs_ggs`, `#gs_citi`, `#gs_citt`).
2. **Sci-Hub Integration (`gs-fulltext/SKILL.md:79-83,115-116,124`):**
   - Automatically constructs and prioritizes `https://sci-hub.ru/{doi}` and `https://sci-hub.ru/{paperUrl}` links (and instructs the agent to open Sci-Hub in the user's browser tab as fallback #3). Incompatible with legal Open Access policies and institutional compliance (explicitly forbidden in Q1 Research OS / our constitution).
3. **`gs-cited-by` Likely Cluster-ID Bug (`gs-cited-by/SKILL.md:21,31` vs `gs-search/SKILL.md:58-59`):**
   - `gs-search/SKILL.md:58-59` extracts both `citedByUrl` (`.gs_fl a[href*="cites"]`, whose `cites=` parameter in Google Scholar is a large numeric cluster ID) and `dataCid` (the 12-char alphanumeric `data-cid` attribute like `0qfs6zbVakoJ`, used in `q=info:{cid}:scholar.google.com/&output=cite`).
   - Yet `gs-cited-by/SKILL.md:21,31` ignores `citedByUrl` and substitutes the alphanumeric `data-cid` directly into `scholar?cites={DATA_CID}`, which mismatches Google Scholar's numeric `cites=` cluster identifier format.
4. **Severe Bugs & PubMed Copy-Paste Artifacts in `gs-export` + `push_to_zotero.py`:**
   - **Hardcoded developer path:** `gs-export/SKILL.md:75` hardcodes `python "E:/gscholar-skills/.claude/skills/gs-export/scripts/push_to_zotero.py" /tmp/gs_papers.json` (fails on macOS/Linux and any other Windows path; fixed `/tmp` path is race-prone).
   - **LLM-parsed BibTeX:** `gs-export/SKILL.md:78` relies on the LLM to hand-convert raw BibTeX into JSON instead of parsing BibTeX deterministically in Python.
   - **Wrong item types & catalog metadata:** `push_to_zotero.py:148-166` is visibly lifted from a PubMed tool: `build_zotero_item()` hardcodes `'itemType': 'journalArticle'` (line 149) and `'libraryCatalog': paper.get('libraryCatalog', 'PubMed')` (line 154), ignores `publisher` (despite `gs-export/SKILL.md:117`), and sets `'url'` only when `pmid` is present (line 162). Because the JSON template in `gs-export/SKILL.md:80-101` omits `itemType` and `libraryCatalog`, every conference paper (`@inproceedings`) and book (`@book`) exported from Google Scholar gets saved to Zotero as a `journalArticle` from `PubMed` with an empty URL!
   - **Early-return bug on pre-built `items`:** `push_to_zotero.py:328-335` exits before PDF download/attachment whenever input JSON has an `'items'` wrapper.
   - **Header encoding & security issues:** `save_attachment()` (`push_to_zotero.py:275-288`) injects `ensure_ascii=False` JSON into the HTTP `X-Metadata` header (non-ASCII titles can raise `UnicodeEncodeError` under `http.client`'s `latin-1` header encoding); `download_pdf()` (`push_to_zotero.py:239-256`) performs no URL scheme validation (`urllib.request.urlopen` accepts `file://` if passed malicious input) and has no max-bytes download cap (memory exhaustion risk).
   - **No collection targeting:** `--list` reads collections via `getSelectedCollection`, but `push_to_zotero.py` never calls `/connector/updateSession` to select a target collection — items always land in whichever folder happens to be clicked in Zotero GUI.
   - **409 + attachment mismatch:** When `save_items()` gets HTTP `409 SESSION_EXISTS`, it still returns `201` (`push_to_zotero.py:209-210,223`), causing `main()` to re-download and re-upload PDFs for already-saved items.
5. **Security Risk of Chrome Remote Debugging (`README.md:69-77`):** Instructs users to run their primary Chrome browser with `--remote-debugging-port=9222`, exposing full authenticated browser sessions/cookies on localhost to any local process.
6. **Frontmatter Typo & Metadata Gaps:** `gs-navigate-pages/SKILL.md:5` spells `user-invokable: false` (Claude Code's key is `user-invocable`). `gs-export/SKILL.md:152` admits DOI and abstract are always empty on export; `gs-fulltext/SKILL.md:60-63` only detects DOIs when the publisher URL literally contains `doi.org/` (missing ScienceDirect, Nature, Springer, IEEE, ACM, Wiley, arXiv URLs).

---

## 4. Standout Ideas Worth Considering for Q1 Research OS

1. **Zero-Dependency Zotero 7 Local Connector API Client (`skills/gs-export/scripts/push_to_zotero.py:26-298`):**
   - Talking directly to Zotero desktop's built-in `http://127.0.0.1:23119/connector` (`X-Zotero-Connector-API-Version: 3`) requires zero API keys, zero Zotero plugins, and zero third-party Python packages.
   - The 3-step `saveItems` → `download_pdf` (with `%PDF-` magic-byte check) → `saveAttachment` flow explicitly solves Zotero 7's breaking change where `saveItems` ignores embedded attachments.
   - Using a deterministic content-hash `sessionID` (`push_to_zotero.py:55-58`) for idempotent HTTP `409` handling is clean and worth adapting — **if hardened** with: ASCII-escaped `X-Metadata` (`ensure_ascii=True`), `http`/`https`-only URL validation + streaming size cap, proper BibTeX/CSL item-type mapping (`conferencePaper`/`book`/`preprint`/`journalArticle`), collection targeting via `/connector/updateSession`, and skipping PDF re-upload on `409`.
2. **Minimal-Turn Single-Script Browser Pattern (for Legal/Authorized Web Flows Only):**
   - Where browser automation is genuinely needed (e.g., authorized institutional portals or interactive UI verification — *never* ToS-violating Scholar scraping or CAPTCHA circumvention), collapsing multi-step snapshot/click chains into a single bounded `evaluate_script` call (`README.md:89-95`) drastically cuts latency and token overhead.
3. **Graceful CAPTCHA Hard-Stop Policy (`agents/gs-researcher.md:129-136`):**
   - Explicitly forbidding automatic retries on CAPTCHA and halting immediately to let the human resolve it in the visible browser aligns cleanly with anti-bot safety boundaries (though for Q1 Research OS, legal open APIs like OpenAlex, Semantic Scholar, CrossRef, PubMed, Europe PMC, and DBLP should remain primary so Google Scholar scraping is avoided altogether).
