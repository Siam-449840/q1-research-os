# Outbound Network & Local Data-Flow Map (`docs/DATA_FLOWS.md`)

This document is **AST-pinned** by `tests/test_data_flows.py`: every module under `bin/` that imports a Python network library (`urllib`, `http.client`, `http.server`, `socket`, `webbrowser`) MUST be registered below, and zero shadow-library or ToS-violating scraping endpoints are permitted anywhere in `bin/`.

## Hard Privacy & Legality Guarantees
1. **Zero Silent Telemetry:** Q1 Research OS sends zero analytics, crash reports, or usage pings anywhere. Hermes (`bin/rosapps.py`, `bin/roshermes.py`) is 100% local (`~/.local/share/q1-research-os/`).
2. **Never Uploads Unpublished Data or Manuscripts:** Outbound HTTP requests send only scholarly search queries, DOIs/URLs, package names, or public journal/template lookups — never raw datasets (`data/raw/`), unpublished prose (`manuscript/`), or personal config secrets.
3. **Zero Shadow Libraries & Zero Browser Scraping:** `sci-hub`, `libgen`, `annas-archive`, `z-lib`, and Google Scholar DOM scraping are explicitly refused in `bin/rosaccess.py` (`BLOCKED_HOSTS`) and `bin/rossearch.py` (`BLOCKED_SEARCH_SOURCES`).
4. **Secret Redaction:** Configured optional keys (`ROS_UNPAYWALL_EMAIL`, `CORE_API_KEY`, `S2_API_KEY`) are read from `~/.config/q1-research-os/config.json` or env vars and redacted from `literature/ACCESS_LOG.csv` (`bin/rosaccess.py:redact`).

---

## AST-Pinned Network-Capable Modules in `bin/`

| Module | Network / Local I/O Imports | Destination(s) | Purpose & Trigger | Sent Data |
|---|---|---|---|---|
| `bin/rosaccess.py` | `urllib.request`, `urllib.error`, `urllib.parse`, `http.client` | `api.openalex.org`, `api.semanticscholar.org`, `www.ebi.ac.uk/europepmc`, `api.archives-ouvertes.fr` (HAL), `zenodo.org`, `api.unpaywall.org` (opt-in email), `api.core.ac.uk` (opt-in key), OA PDF hosts (excluding `BLOCKED_HOSTS`) | Legal full-text ladder (`rosctl fetch-text`), legal deposit (`rosctl deposit`), and institutional/reprint access helper (`rosctl access-help`) | DOI only (+ optional email/key header, redacted from logs) |
| `bin/rosapps.py` | `http.server`, `socket`, `webbrowser`, `urllib.parse` | **`127.0.0.1` loopback only** | Local Studio, Hermes, and Maintainer web UIs (`rosctl studio|hermes ui|maintainer`) | Loopback HTTP JSON/HTML on local machine only |
| `bin/rosauto.py` | `urllib.parse` | Delegates HTTP to `rosrefs.http_fetch`, `rossearch`, and `rosaccess` | `rosctl search`, `rosctl add-ref`, `rosctl fetch-text`, `rosctl fetch` | Query string, DOI, or explicit user-supplied dataset URL |
| `bin/rosconfig.py` | `urllib.parse` (offline URL parsing only — zero network I/O) | **None (local validation only)** | Validate `institution_proxy_prefix` URL hostname, credentials, and shadow-host blocklist (`rosctl config set`) | Zero outbound data |
| `bin/rosctl.py` | `urllib.request` (`_fetch_bytes`) | Explicit user-supplied dataset URL (`rosctl fetch`), official CSL repo (`raw.githubusercontent.com/citation-style-language/styles`, `rosctl export-docx`) | Dataset download & on-demand CSL stylesheet fetch | User-requested URL or CSL style id only |
| `bin/rosdata.py` | `urllib.parse` | `api.datacite.org`, `zenodo.org`, `dataverse.harvard.edu` (or configured `dataverse_url`) via `rosrefs.http_fetch` | Legal dataset discovery (`rosctl search-data`) | Dataset search query string |
| `bin/rosdesktop.py` | `socket`, `urllib.request` | **`127.0.0.1` loopback only** | Native desktop window launcher polling local Studio server | Loopback health check only |
| `bin/rosknow.py` | `urllib.parse` (delegates to `rosrefs.http_fetch`) | User-supplied `https://` or DOI source (`rosctl knowledge propose`) | Verify supporting source resolves before queuing knowledge proposal | Supporting URL/DOI only |
| `bin/roslatex.py` | `urllib.parse`, `urllib.request` | Official publisher template URLs in `TEMPLATE_CATALOG` (`ctan.org`, `springernature.com`, `mdpi.com`, etc.) | Explicit `rosctl template fetch` | Official template archive URL only |
| `bin/rosrefs.py` | `urllib.request`, `urllib.error`, `urllib.parse` | `doi.org`, `api.openalex.org`, `api.semanticscholar.org`, `api2.openreview.net`, `api.openreview.net`, `pypi.org`, `crandb.r-pkg.org`, BibTeX `url` targets | Reference verification (`rosctl verify-refs`) & dependency age check (`rosctl verify-deps`) | DOIs, OpenReview note IDs, BibTeX URLs, declared package names |
| `bin/rosreq.py` | `urllib.parse` (delegates to `rosrefs.http_fetch` & `rosaccess.http_get_bytes`) | `api.openalex.org`, user-supplied official journal guide / OA exemplar URLs | Journal discovery & guide capture (`rosctl journal discover|save`) | Journal name or explicit user-supplied guide URL |
| `bin/rossearch.py` | `urllib.parse` (delegates to `rosrefs.http_fetch`) | `api.crossref.org`, `api.semanticscholar.org`, `export.arxiv.org`, `eutils.ncbi.nlm.nih.gov`, `www.ebi.ac.uk/europepmc`, `dblp.org`, `dblp.uni-trier.de`, `api.archives-ouvertes.fr` (HAL), `api.core.ac.uk` (opt-in key) | Built-in stdlib multi-source search (`rosctl search`, `rosctl quick search`) | Literature search query string (+ optional `S2_API_KEY`/`CORE_API_KEY` header) |
| `bin/rossnowball.py` | `urllib.parse` (delegates to `rosrefs.http_fetch`) | `api.openalex.org`, `api.semanticscholar.org` | Forward/backward citation snowballing (`rosctl snowball`) | Seed DOI(s) (+ optional `S2_API_KEY` header) |
| `bin/rosstudio.py` | `urllib.parse` | Delegates to `rosctl` subprocesses on local machine (`127.0.0.1` server) | Studio UI route handlers | Local project UI state only |
| `bin/roszotero.py` | `urllib.request`, `urllib.error`, `urllib.parse` | **`http://127.0.0.1:23119/connector/*` loopback only** | Push verified references (+ optional local legal PDFs) to local Zotero 7 (`rosctl zotero`) | Verified BibTeX metadata & local PDFs to local Zotero desktop only |
| `bin/rosquick.py` | Delegates HTTP to `rosauto`, `rossearch`, `rossnowball`, `rosrefs` | Same legal open scholarly APIs as `rossearch`/`rossnowball`/`rosrefs` (zero shadow libraries) | 5-minute lightweight exploratory mode (`rosctl quick search\|snowball\|verify`) | Query string or seed DOIs only (never unpublished project data) |
| `bin/roseval.py` | `subprocess` (opt-in `--live` only; offline default) | Local user-installed headless brain CLI (`claude`, `codex`, `opencode`) only when explicitly passed `--live` | Multi-LLM behavioral integrity eval (`rosctl eval run`) | Synthetic public adversarial prompts only inside an empty temp CWD (never project data) |
| `bin/check_discipline_urls.py` | `urllib.request`, `urllib.error` | Official registry URLs in `core/DISCIPLINES.csv` / `core/GUIDELINES.csv` | Maintainer URL liveness check | Public registry URLs only |
