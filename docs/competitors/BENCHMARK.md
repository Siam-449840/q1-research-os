# Comparative Public Benchmark (Part A.4)

- **Date:** 2026-12-08 (UTC `17:46`–`17:51`)
- **Q1 Research OS version under test:** `v4.0.0` (branch `fix/pilot-reaudit-v4`, commit `a428938`)
- **Environment:** macOS arm64, system Python 3.14 (`python3`), zero third-party packages installed in the base interpreter; every competitor script was executed inside an isolated throwaway `/tmp` sandbox with zero writes to the host environment and zero installs.
- **Public benchmark topic:** `"spatial cross-validation"` with seed paper Roberts et al. (2017), DOI `10.1111/ecog.02881`.

---

## 1. Benchmark Tasks & Methodology

Three reproducible tasks were run without mocking:

1. **Task 1 — Live Multi-Source Search, Snowballing & PRISMA Screening:**
   - Query `"spatial cross-validation"` across free scholarly APIs, run bidirectional citation snowballing from `10.1111/ecog.02881`, deduplicate into a screening ledger, decide candidates, generate `PRISMA_FLOW.md`, and run a deterministic PRISMA arithmetic + tamper check.
2. **Task 2 — Adversarial 6-Entry Reference Verification:**
   - Feed the same 6-entry BibTeX fixture into Q1 OS (`rosctl verify-refs` + `rosctl check refs`) and every competitor that ships a runnable CLI reference verifier:
     1. `roberts2017` — valid DOI `10.1111/ecog.02881`, matching title.
     2. `nash1970` — valid pre-2000 Elsevier parenthesized DOI `10.1016/0022-1694(70)90255-6`, matching title.
     3. `fake2025` — fabricated DOI `10.9999/fake.q1bench.2025.001`.
     4. `swapped2024` — real DOI `10.1111/ecog.02881` paired with a fabricated title (*"Quantum Farming in Martian Regolith"*).
     5. `retracted1998` — real retracted paper (Wakefield et al., 1998, *The Lancet*, DOI `10.1016/s0140-6736(97)11096-0`).
     6. `nodoi2025` — invented citation with neither DOI nor URL.
3. **Task 3 — Number Provenance & Reported-Statistics Math Audit:**
   - Run an analysis script through `rosctl run` writing `results/bench.csv` (`rf,0.8213`), then draft a manuscript containing 1 real rounded metric (`0.821`), 1 fabricated metric (`0.947`), 1 GRIM-impossible integer-scale mean (`M = 3.45`, `N = 10`), and 1 point estimate outside its reported CI (`0.82`, `95% CI [0.10, 0.45]`).

Competitors excluded from headless execution (and why):
- `agent-papers-cli`: Node/TypeScript CLI requiring `npm install` + `S2_API_KEY` + Python `uv` venv for DocLayout-YOLO (not installed into the host environment per untrusted-code policy).
- `gs-skills`, `foundry-research`, `zotero-llm-wiki`: require external binaries/packages (`requests`/Scrapling, `pymupdf4llm`, PyMuPDF, or shadow-library downloads disabled by policy) or live Zotero/Obsidian daemon setups.
- `deep-research-skills`: prompt/skill-pack only (no executable Python/CLI verifier).

---

## 2. Task 1 Results — Search, Snowballing & PRISMA Integrity

### Q1 Research OS (`rosctl`)
| Operation | Exit code | Wall time | Measured output |
|---|---:|---:|---|
| `rosctl search "spatial cross-validation" --source openalex --year-from 2020` | `0` | 1.94 s | `1,364,253` hits logged + raw JSON saved |
| `rosctl search "spatial cross-validation" --source crossref --year-from 2020` | `0` | 3.48 s | `948,954` hits logged + raw JSON saved |
| `rosctl search "spatial cross-validation" --source arxiv --year-from 2020` | `0` | 0.94 s | `16` hits logged + raw JSON saved |
| `rosctl search "spatial cross-validation" --source pubmed` | `0` | 2.55 s | `2,994` hits logged + raw JSON saved |
| `rosctl search "spatial cross-validation" --source semantic_scholar` (no API key) | `1` | 4.07 s | Fail-closed: `HTTP 429; nothing logged` |
| `rosctl search "spatial cross-validation" --source europe_pmc --year-from 2020` | `1` | 42.85 s | Fail-closed: `HTTP 0` (timeout); `nothing logged` |
| `rosctl search "spatial cross-validation" --source dblp --year-from 2020` | `1` | 1.73 s | Fail-closed: `HTTP 202` across both hosts; `nothing logged` |
| `rosctl snowball 10.1111/ecog.02881 --direction both --limit 5` | `0` | 4.96 s | `10` edge hits, `10` unique -> `ledgers/SNOWBALL_CANDIDATES.csv` + raw JSON |
| `rosctl screen import` | `0` | 0.23 s | `+63` unique, `+13` duplicates (`76` total) -> `ledgers/SCREENING_LOG.csv` |
| `rosctl screen prisma` + `rosctl screen check` | `0` | 0.46 s | `identified=76, duplicates=13, screened=63, included=1, pending=0` -> `PASS (0 blockers)` |

### Headless Competitor Comparison (DBLP)
- `scholar-tools/skills/research/scripts/dblp_bibtex.py "spatial cross-validation" --limit 5`: exit code `1` in `1.56 s` (`{"error": "DBLP BibTeX unavailable (all hosts failed)"}`), confirming the same live upstream DBLP challenge response that Q1 OS also failed closed on.
- Across all 9 competitors, **0/9** ship a deterministic, tamper-checked PRISMA 2020 ledger generator (`research-agent/template/scripts/generate_prisma.py` synthesizes screening counts using `len(items) // 3`).

---

## 3. Task 2 Results — 6-Entry Adversarial Reference Verification

| System / Command | Exit code | Wall time | `roberts2017` (valid) | `nash1970` (valid parens DOI) | `fake2025` (fake DOI) | `swapped2024` (real DOI, fake title) | `retracted1998` (Wakefield 1998) | `nodoi2025` (no DOI/URL) | Bad refs caught |
|---|---:|---:|---|---|---|---|---|---|---:|
| **Q1 Research OS** (`rosctl verify-refs` + `rosctl check refs`) | **`1` (fail-closed)** | 15.24 s | `verified` (`1.000`) | `verified` (`1.000`) | **BLOCKER** (`not_found`) | **BLOCKER** (`title_mismatch`, `0.242`) | **BLOCKER** (`retracted`, `is_retracted=yes`) | **BLOCKER** (`no_identifier`) | **4 / 4** |
| **`research-agent`** `verify-references.py --no-api` (its Stage 3c default) | `0` (passes!) | 0.10 s | `MISSING_EXTRACT` | `MISSING_EXTRACT` | `MISSING_EXTRACT` | `MISSING_EXTRACT` | `MISSING_EXTRACT` | `MISSING_EXTRACT` | **0 / 4** |
| **`research-agent`** `verify-references.py` (live API, no extracts) | `0` (passes!) | 5.52 s | `api_check.found=true` | `api_check.found=true` | `FABRICATED` (`found=false`) | **MISSED** (`found=true`) | **MISSED** (`found=true`) | **MISSED** (`api_check=None`) | **1 / 4** |
| **`research-agent`** `verify-references.py` (live API + forged local extract files) | `0` (passes!) | 2.29 s | `MISSING_EXTRACT` | `MISSING_EXTRACT` | **BYPASSED -> `VERIFIED`** | **BYPASSED -> `VERIFIED`** | **BYPASSED -> `VERIFIED`** | **BYPASSED -> `VERIFIED`** | **0 / 4** |
| **`literature-review-skill`** `verify_citations.py` | `0` (passes!) | 6.66 s | `Verified` | `Verified` | `Failed` | **MISSED -> `Verified`** | **MISSED -> `Verified`** (even with `"RETRACTED:"` in Crossref title!) | **IGNORED** (only 5 DOIs scanned) | **1 / 4** |
| **`academic-research-skills`** `verify_passport.py` | `1` (crash) | 0.07 s | — | — | — | — | — | — | **Blocked by missing `PyYAML` dependency** |

Key empirical takeaways:
- **Fail-closed exit codes matter:** Both `research-agent` and `literature-review-skill` exited `0` even when fabricated DOIs were detected; neither checks title similarity against Crossref/OpenAlex, neither checks retraction flags, and neither flags identifier-less BibTeX entries.
- **Local-file verification bypass proven live:** Creating minimal markdown files under `research/sources/<key>.md` caused `research-agent/template/scripts/verify-references.py` to skip the Crossref API entirely and emit `"status": "VERIFIED"` for `fake2025`, `swapped2024`, `retracted1998`, and `nodoi2025`.
- **Zero-dependency portability:** Q1 Research OS ran all 3 tasks using Python standard library only, whereas `academic-research-skills/scripts/verify_passport.py` aborted on `ModuleNotFoundError: No module named 'yaml'`.

---

## 4. Task 3 Results — Number Provenance & Statistical Math Verification

| Check | Q1 Research OS (`rosctl`) | All 9 Competitors |
|---|---|---|
| Trace `0.821` -> `results/bench.csv [r2]` | **PASS** (`applied 1` in `0.22 s`) | Not implemented (0 / 9) |
| Refuse ambiguous low-sig-digit matches (`10`, `0.82`) | **PASS** (`CHOOSE` — human decision required) | Not implemented (0 / 9) |
| Block untraced / fabricated `0.947` (`rosctl check numbers`) | **FAIL-CLOSED** (`rc=1`, 7 blockers) | Not implemented (0 / 9) |
| Block GRIM impossibility `M = 3.45` from `N = 10` (`rosctl check stats-math`) | **FAIL-CLOSED** (`rc=1`, `[C136, E154]`) | Not implemented (0 / 9) |
| Block point estimate `0.82` outside `95% CI [0.10, 0.45]` (`rosctl check stats-math`) | **FAIL-CLOSED** (`rc=1`, `[C136, E154]`) | Not implemented (0 / 9) |

---

## 5. Measured Advantages vs. Honest Limitations (Where Competitors Remain Stronger)

### Measured Advantages of Q1 Research OS (Evidence-Backed)
1. **Reference integrity (4/4 caught vs. 0/4–1/4 in tested competitors):** Q1 OS catches fake DOIs, swapped titles, retracted papers (Crossref + OpenAlex), and missing identifiers, handles pre-2000 parenthesized DOIs (`10.1016/0022-1694(70)90255-6`), and exits non-zero.
2. **End-to-end empirical provenance (unique among all 10 systems):** Raw data SHA-256 hashing, `rosctl run` execution manifests, `NUMBER_PROVENANCE.csv` enforcement, independent dual-library recomputation checks, and exact-rational GRIM/CI/df checks (`C136`/`E154`).
3. **Deterministic PRISMA 2020 screening ledger:** Import + DOI/title-guarded dedup + mandatory exclusion reasons + SHA-256 tamper-checked `PRISMA_FLOW.md` (`C133`/`E151`).
4. **Zero-dependency stdlib core & explicit legal-OA boundaries:** Runs without `pip`/`npm` install friction, refuses Sci-Hub/LibGen/Anna's Archive/Google Scholar scraping, and AST-tests its outbound network map (`docs/DATA_FLOWS.md`).

### Where Competitors Are Still Stronger (Honest Assessment)
1. **Visual PDF figure/table/formula extraction (`agent-papers-cli`):** Uses `DocLayout-YOLO` to crop figures, tables, and equations into PNGs for multimodal inspection. Q1 OS uses pure-stdlib PDF text extraction (`pdftotext`/`pypdf`/stdlib fallback) plus page-count & garbage preflight (`C135`), which catches broken extraction fail-closed but does **not** crop visual figures or equations.
2. **Interactive literature graph & RAG synthesis (`research-agent`, `zotero-llm-wiki`):** `research-agent` ships a Tauri + D3 interactive citation graph and optional LightRAG semantic search over extracted papers; `zotero-llm-wiki` builds bidirectional Obsidian concept wikis with incremental hash-based sync. Q1 OS intentionally keeps literature artifacts as auditable flat CSVs/Markdown ledgers without a vector/graph database or Obsidian wiki compiler.
3. **Multi-model behavioral eval harness & blinded adversarial review (`academic-research-skills`):** Ships a structured benchmark rubric comparing LLM runs across models and a 5-seat Sprint Contract blinding architecture for peer review. Q1 OS has a 574-mutant deterministic code/gate test suite (stronger for deterministic enforcement) but does not yet run automated multi-LLM behavioral regression suites.
4. **Full-text HTML scraping / browser fallback (`gs-skills`, `foundry-research`):** Competitors with Playwright/Scrapling or shadow-library hooks can retrieve more paywalled PDFs automatically; Q1 OS deliberately refuses ToS-violating scraping and shadow libraries, requiring manual institutional PDF deposit via `rosctl deposit` when legal OA endpoints fail.
5. **Unauthenticated live rate limits:** As observed in Task 1, free public endpoints (`semantic_scholar` HTTP 429 without API key, `dblp` HTTP 202 anti-bot challenge, `europe_pmc` timeout) can still fail transiently; Q1 OS fails closed rather than hallucinating, which preserves integrity at the cost of requiring retry or alternate sources.
