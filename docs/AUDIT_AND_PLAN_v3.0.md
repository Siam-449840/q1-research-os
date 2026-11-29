# Q1 Research OS v3.0 — Audit ও Plan (owner-এর অনুমোদিত, 2026-11-29)

> Owner এই plan অনুমোদন করেছেন, §6-এর সিদ্ধান্তসহ। প্রতিটি phase-এর জন্য আলাদা PR, test, mutation set আর report থাকবে।
>
> **Open-source নীতি (বাধ্যতামূলক):** Q1 Research OS সারা বিশ্বের গবেষকদের জন্য একটি open-source project।
> - কোনো ব্যক্তির email, প্রতিষ্ঠান, দেশ, proxy বা local path repo-তে থাকবে না।
> - এ ধরনের প্রতিটি মান থাকবে ব্যবহারকারীর নিজস্ব untracked config-এ: `~/.config/q1-research-os/config.json` (`$XDG_CONFIG_HOME` মানা হয়) অথবা environment variable-এ।
> - Config না থাকলে সংশ্লিষ্ট ধাপটি log-এ `skipped` লিখে পরিষ্কারভাবে পরের ধাপে যাবে।
>
> চিহ্নের অর্থ:
> - **VERIFIED**: repo-তে পড়ে বা চালিয়ে দেখা;
> - **INFERRED**: প্রমাণ থেকে যুক্তিসঙ্গত অনুমান;
> - **UNKNOWN**: যাচাই হয়নি।
>
> Baseline: `main` @ `764c327`। 256টি test, 310/310 mutant ধরা পড়ে।

## 0. সংক্ষিপ্ত রায়

আপনার চাওয়া বেশিরভাগ জিনিসের **কাঠামো আগেই আছে**। যা আছে:
- journal guide থেকে profile তৈরি;
- full text-এর access level সৎভাবে ঘোষণা;
- humanizer-ভিত্তিক style check;
- setup preflight;
- human gate।

কিন্তু চারটি বড় জায়গা এখনো অসম্পূর্ণ:

1. **Journal-এর নিয়ম নিজে খুঁজে বের করা।** এখন journal-এর guide ও exemplar paper খুঁজে আনার কাজটা agent করে skill-এর নির্দেশে। Code শুধু যাচাই করে:
   - guide file আছে কি না;
   - profile-এর *সংখ্যাগুলো* guide-এ আছে কি না।

   বাকি নিয়মগুলো (declaration, reporting checklist, article type) guide-এর উদ্ধৃতি দিয়ে প্রমাণিত হয় না।
2. **Paywall।** এখন সংগ্রহের পথ দুটো: owner-এর রাখা PDF, নয়তো OpenAlex abstract। মাঝের বৈধ পথগুলো স্বয়ংক্রিয় নয়।
3. **Proposal optimization loop।** এখন proposal lint হয়, তারপর literature-এ novelty verdict হয়। আপনি যে দুই-ধাপের loop চেয়েছেন (Suggestion Report → আপনার সংশোধন → আবার যাচাই → আপনার স্পষ্ট approval), তা আলাদা artifact হিসেবে নেই।
4. **Web access।** Browser fallback-এর কোনো স্তরভিত্তিক ব্যবস্থা নেই। আজকের যাচাইয়ের সময়েই research4life.org 403 দিয়েছে।

দুটি অনুরোধ আমি **এভাবে করব না**; কারণ ও বিকল্প §2-এ:
- AI-detector score < 20 লক্ষ্য করে লেখা;
- stealth/anti-detect browser দিয়ে block পাশ কাটানো।

## 1. Audit: আপনার চাহিদা বনাম বর্তমান অবস্থা (VERIFIED)

### 1. Journal ও discipline অনুযায়ী লেখা, নিজে খুঁজে

**বর্তমানে যা আছে:**
- `rosjournal.check_profile` চায়:
  - `submission/GUIDE_FOR_AUTHORS.*` file;
  - ≥3টি exemplar DOI;
  - ≥N শব্দের house style;
  - CSL।
- `limits_missing_from_guide` দেখে, profile-এর word limit guide-এ আছে কি না।
- `check_conformance` section, abstract ও list মেলায়।
- `DISCIPLINES.csv`-এ 96টি discipline আছে, কিন্তু tier A মাত্র 2টি, বাকি 94টি tier B।
- Reporting guideline শনাক্ত হয় একটি regex দিয়ে (`rosstages.py:500`), যাতে কোনো version নেই।

**রায়: আংশিক।**
- শুধু সংখ্যাগত limit guide-এর বিপরীতে যাচাই হয়। Declaration, statement, article type ও checklist-এর জন্য কোনো "উৎস-উদ্ধৃতি প্রমাণ" নেই।
- Guideline-এর version নেই। ফলে CONSORT 2010 আর 2025 আলাদা করা যায় না।

### 2. Paywall: বৈধ বিকল্প

**বর্তমানে যা আছে:**
- `rosauto.fetch_text` দুই পথে কাজ করে:
  - `literature/pdfs/<key>.pdf` থেকে pdftotext চালিয়ে full text;
  - তা না থাকলে OpenAlex abstract, header-এ `ACCESS: abstract-only` লিখে।
- Overlap-থাকা closest work-এর জন্য full text বাধ্যতামূলক (C69)। Abstract-only উৎস থেকে citation দিলে warning আসে।

**রায়: আংশিক।**
- নীতি ঠিক আছে: abstract পড়ে "পুরো পড়েছি" দাবি করা যায় না।
- কিন্তু OA version খোঁজা, repository copy, institutional access আর author request স্বয়ংক্রিয় নয়।
- কোন পথ চেষ্টা করা হয়েছিল তার কোনো log নেই।

### 3. দুই-ধাপের LR → Proposal → স্বাধীন দ্বিতীয় LR → Suggestion loop

**বর্তমানে যা আছে:**
- Stage-এর ক্রম: `intake` (proposal lint) → `understanding` (approval) → `literature` (approval, novelty verdict) → `protocol`।
- `q1-proposal` skill-এ interview mode আর critique mode আছে।

**রায়: আংশিক।**
- Proposal ছাড়া "আগে literature, পরে proposal" (track A) পথ নেই।
- Suggestion Report, round ledger এবং "approval proposal-এর ঠিক কোন version-এ দেওয়া হয়েছে" (hash) তার কোনো ব্যবস্থা নেই।
- ফলে approval-এর পর proposal বদলালে কিছুই আটকায় না (INFERRED; protocol freeze শুধু protocol-কে ঢাকে)।

### 4. Dataset আছে কি না যাচাই

**বর্তমানে যা আছে:**
- `rosctl fetch` দিয়ে license-সহ download হয়।
- Provenance রাখা হয়, আর raw data read-only থাকে।

**রায়: অনুপস্থিত।** Dataset *খোঁজার* (DataCite/Zenodo/Dataverse) কোনো command নেই।

### 5. মানুষের অন্ধ জায়গা খোঁজা

**বর্তমানে যা আছে:**
- `GAP_HUNT_analysis.md` এবং `GAP_HUNT_review.md`;
- PITFALLS;
- S8-এর চারজন reviewer।

**রায়: আংশিক।** Contradiction, assumption ও cross-domain transfer খোঁজার কোনো পদ্ধতিগত ধাপ নেই।

### 6. Humanization

**বর্তমানে যা আছে:**
- C74 `check_style`: chatbot residue ও stock LLM phrase প্রতি 1,000 শব্দে 4-এর বেশি হলে block করে। Scientific convention এর আওতার বাইরে।
- `q1-write` স্পষ্ট বলে, detector পার করার প্রতিশ্রুতি দেওয়া যাবে না।

**রায়: আছে।** Detector score মাপা হয় না, আর তা ইচ্ছাকৃত (§2.1)।

### 7. Setup, A-to-Z

**বর্তমানে যা আছে:**
- `rosctl setup`: preflight (OS, RAM, disk), tool plan, একটি অনুমতি, uv-এ isolated install, lock, `--verify`।
- `SETUP_TOOLS.csv`-এ 15টি tool।

**রায়: আংশিক।**
- Browser runtime, Node, R ও MCP server তালিকায় নেই।
- Install-এর পরে প্রতিটি tool-এর আলাদা functional test নেই; আছে শুধু `--version`-জাতীয় check (INFERRED)।

### 8. Quality assurance ও human review

**বর্তমানে যা আছে:**
- 136টি known error-এর control;
- number provenance;
- quote-in-source check;
- independent recompute;
- cumulative gate;
- `rosctl approve`, যা শুধু owner চালান।

**রায়: শক্তিশালী।**
- বাকি যা আছে: manuscript-এর প্রতিটি দাবির VERIFIED / UNVERIFIED label এবং একটি "human review queue"।
- Approval জাল করার known limit (W13) এখনো রয়ে গেছে।

### 9. Article type ও study design

**বর্তমানে যা আছে:**
- Mode আছে দুটি: `quantitative` ও `primary-data`।
- `qualitative` আর `review` আছে কেবল ঘোষিত "planned" mode হিসেবে (`rosbase.py:293`)।

**রায়: বড় ঘাটতি।**
- আপনার নমুনার archetype F, G, H (humanities, law, arts) চালানোর কোনো gate নেই।
- একইভাবে Systematic Review, Data paper ও Case report-এর জন্যও gate নেই।

## 2. যা আমি এভাবে করব না, এবং তার বদলে কী (owner অনুমোদন করেছেন)

### 2.1 "AI-detection score < 20"

এটা লক্ষ্য হিসেবে রাখা হবে না। কারণ তিনটি:

1. **Detector নির্ভরযোগ্য নয়।** Humanizer-এর নিজের README-ই বলে, detector তার output-এর বেশিরভাগ ধরে ফেলে। আবার detector মানুষের লেখাকেও ভুল করে flag করে (`docs/GAP_ANALYSIS_v1.6.md` §5)।
2. **Detector-এ manuscript upload করা নিয়মবিরুদ্ধ।** Detector সাধারণত একটি বাইরের সেবা। অপ্রকাশিত manuscript সেখানে upload করা constitution আর প্রকাশকের গোপনীয়তা নিয়মের পরিপন্থী।
3. **এটা ঘোষণার উদ্দেশ্যকে উল্টে দেয়।** প্রকাশকেরা AI ব্যবহারের ঘোষণা চায়। Detector-কে ফাঁকি দেওয়ার জন্য লেখা optimize করা সেই ঘোষণার উদ্দেশ্যের বিপরীত।

**বদলে যা হবে (§P15):**
- C74 আরও কঠোর হবে, প্রতিটি journal-এর exemplar paper-এর ভঙ্গি মিলিয়ে।
- লেখক নিজে শেষ সম্পাদনা করবেন।
- AI disclosure স্বয়ংক্রিয়ভাবে `AI_USAGE_LOG` থেকে তৈরি হবে।

লক্ষ্য তাই "detector পার হওয়া" নয়। লক্ষ্য: "পড়তে মানুষের লেখার মতো, তথ্যে নির্ভুল, এবং AI ব্যবহার সৎভাবে ঘোষিত"।

### 2.2 Stealth/anti-detect browser

camoufox, patchright, nodriver আর zendriver নিজেদের পরিচয় দেয় "anti-detect" বা "undetected/undetectable" হিসেবে। Scrapling-এর README "Cloudflare Turnstile" সমাধানের কথা বলে (VERIFIED, README থেকে)।

এগুলোর মূল কাজ bot-detection ফাঁকি দেওয়া। CAPTCHA বা access restriction জোর করে পাশ কাটানো যাবে না। তাই এগুলো **স্থায়ীভাবে বাদ**।

**বদলে যা হবে:** P12-এর স্তরভিত্তিক access। এর শেষ ধাপ ব্যবহারকারীর নিজের browser, যেখানে তিনি নিজে login বা challenge সম্পন্ন করবেন।

### 2.3 নমুনা document (৭ স্তর, ৩৫ উপাদান, ৭৭ ক্ষেত্র)

এটা **hardcode করা হবে না।** এটা হবে একটি "seed checklist"। প্রতিটি দাবি journal guide বা guideline-এর মূল উৎস থেকে উদ্ধৃতি দিয়ে যাচাই হওয়ার পরেই প্রযোজ্য হবে।

উদাহরণ (UNKNOWN, অর্থাৎ যাচাই দরকার):
- "ICMJE January 2026 AI section";
- "STARD-AI এখনো প্রকাশিত হয়নি"।

এমন প্রতিটি দাবি `core/GUIDELINES.csv`-এ `verified_on` তারিখ আর official URL ছাড়া ঢুকবে না।

## 3. Browser repo মূল্যায়ন

GitHub API থেকে 2026-11-29-এ নেওয়া তথ্য (VERIFIED: star, শেষ push, license)।

### গ্রহণ করা হবে

| Repo | ★ / শেষ push / license | কী করে | কোথায় ব্যবহার |
|---|---|---|---|
| ChromeDevTools/chrome-devtools-mcp | 59.8k / 2026-11-29 / Apache-2.0 | DevTools দিয়ে navigate, DOM ও network দেখা; চালু থাকা Chrome-এ connect করা যায় (Advanced guide) | ব্যবহারকারীর browser session (Brave বা Chrome), JS-ভারী page, debugging |
| vercel-labs/agent-browser | 54.5k / 2026-11-27 / Apache-2.0 | Rust CLI; `snapshot` page-কে compact accessibility tree-তে `@e1` ref-সহ দেয় | হালকা, কম token-এর headless পড়া; প্রথম browser স্তর |
| microsoft/playwright-mcp | 40.3k / 2026-11-27 / Apache-2.0 | Playwright MCP | শুধু benchmark প্রমাণ করলে তবেই (P16 দেখুন) |

### বাদ

Owner-এর সিদ্ধান্ত (2026-11-29): BrowserMCP আর Scrapling সম্পূর্ণ বাদ। Stealth browser-গুলো স্থায়ীভাবে বাদ।

| Repo | ★ / শেষ push / license | কী করে | কেন বাদ |
|---|---|---|---|
| BrowserMCP/mcp | 7.4k / 2026-11-12 / Apache-2.0 | Extension দিয়ে চালু থাকা browser-এর tab চালায় | chrome-devtools-mcp একই কাজ করে; একটি বাড়তি extension ও server-এর দরকার নেই |
| D4Vinci/Scrapling | 106.9k / 2026-11-28 / BSD-3 | দ্রুত HTTP, parsing, crawl, **এবং** stealth fetcher | stealth অংশ নিষিদ্ধ; বাকিটা stdlib HTTP দিয়েই হয় |
| daijro/camoufox | 13.9k / 2026-11-29 / MPL-2.0 | "Anti-detect browser" | Fingerprint spoofing (§2.2) |
| Kaliiiiiiiiii-Vinyzu/patchright | 5.3k / 2026-11-13 / Apache-2.0 | "Undetected" Playwright | §2.2 |
| ultrafunkamsterdam/nodriver | 5.0k / 2026-10-26 / AGPL-3.0 | "Undetected" CDP driver | §2.2; AGPL হওয়ায় বিতরণে শর্তও আসে |
| cdpdriver/zendriver | 1.5k / 2026-11-21 / AGPL-3.0 | "undetectable" nodriver fork | §2.2; AGPL |

Benchmark (গতি, RAM, ব্যর্থতার হার) এখনো চালানো হয়নি। P12-এ ২০টি আসল research URL-এর একটি ফিক্সড set দিয়ে মাপা হবে। **UNKNOWN:** Brave-এ chrome-devtools-mcp-এর `--executablePath`/connect চলে কি না।

## 4. Plan (phase ধরে; প্রতিটি phase আলাদা PR)

### P10. Journal requirement discovery (v3.0-Core, তৃতীয়)

- `journal discover "<journal>"` (planned command):
  1. OpenAlex থেকে ISSN ও publisher বের করবে;
  2. Guide-এর URL খুঁজে P11-এর মতো বৈধ পথে সংরক্ষণ করবে;
  3. একই article type-এর সাম্প্রতিক ≥3টি OA exemplar paper খুঁজবে।
- Guide একাধিক page হতে পারে: Author Guidelines, Editorial Policies, AI Policy, Artwork আলাদা page-এ থাকে। তাই সংরক্ষিত page-গুলো থাকবে `submission/guide/*` folder-এ। পুরোনো single file `submission/GUIDE_FOR_AUTHORS.*`-ও চলবে।
- নতুন ledger `submission/REQUIREMENTS.csv`। Columns:
  - `rule_id`, `element` (৩৫-উপাদানের seed থেকে);
  - `status`: required / optional / prohibited / not-applicable;
  - `source` (guide page বা exemplar);
  - `quote` অথবা `evidence`, `checked_by`।
- Gate:
  - `required`, `optional` আর `prohibited` সারির `quote` সংরক্ষিত guide page-গুলোর কোনো একটিতে হুবহু থাকতে হবে। এটা আজকের `limits_missing_from_guide`-কে সব নিয়মে বাড়ানো, তাই স্মৃতি থেকে লেখা নিয়ম pass করবে না।
  - `not-applicable` সারিতে quote বাধ্যতামূলক নয়, কারণ guide কী চায় না তা সাধারণত লেখে না। এর বদলে `evidence` হবে `absent_in_guide_and_exemplars`। Code যাচাই করবে, উপাদানটির নাম guide page আর exemplar text-এ সত্যিই নেই। Guide-এ স্পষ্ট বাদ দেওয়ার কথা থাকলে সেই quote দেওয়া যাবে।
- `core/GUIDELINES.csv`:
  - reporting guideline-এর registry: name, version, `supersedes`, scope, official URL, `verified_on`;
  - কেবল মূল উৎস যাচাইয়ের পরে কোনো row ঢুকবে;
  - URL সচল কি না তা একটি script দেখবে;
  - পুরোনো version ব্যবহার করা হলে block করবে।
- Declaration check (প্রতিটি journal-এর REQUIREMENTS অনুযায়ী):
  - CRediT-এর ১৪টি role-এর নির্দিষ্ট নাম;
  - AI disclosure (`AI_USAGE_LOG` থেকে);
  - DAS, Code availability, COI, Funding, Ethics।
- Article type হবে data, code নয়। প্রথমে Original Research ও Review।

### P11. বৈধ full-text access ladder (v3.0-Core, প্রথম)

`rosctl fetch-text`-এর ক্রম। প্রতিটি চেষ্টা `literature/ACCESS_LOG.csv`-এ লেখা হবে (route, URL, HTTP code, ফল); email ও key redacted থাকবে।

0. `literature/pdfs/<key>.pdf` (আগের মতোই), তারপর **ঐচ্ছিক local Zotero lookup**।
   - Config-এ `zotero_data_dir` দেওয়া থাকলে, `zotero.sqlite` read-only খুলে DOI-র সঙ্গে মেলানো PDF attachment খোঁজা হবে।
   - পাওয়া গেলে তার copy `literature/pdfs/<key>.pdf`-এ রাখা হবে।
   - Config না থাকলে log হবে `skipped (no zotero_data_dir configured)`।
1. OpenAlex `best_oa_location` / `locations`।
   - VERIFIED: একটি DOI-তে `pdf_url` ফেরত দিল।
2. Semantic Scholar `openAccessPdf`।
   - VERIFIED: url, status ও license ফেরত দিল।
3. Europe PMC / PMC full-text XML।
   - VERIFIED: REST API HTTP 200 দিল।
4. Preprint ও repository version (arXiv, bioRxiv/medRxiv, SSRN), OpenAlex locations থেকে। Version (preprint বনাম published) header-এ লেখা থাকবে।
5. Unpaywall।
   - VERIFIED: email ছাড়া call করলে 422 দেয়।
   - Email আসবে `ROS_UNPAYWALL_EMAIL` অথবা config-এর `unpaywall_email` থেকে। সেট করার উপায়: `rosctl config set unpaywall_email …`।
   - না থাকলে log হবে `skipped (no unpaywall email configured)`।
6. CORE API। Key আসবে `CORE_API_KEY` অথবা config থেকে; না থাকলে skipped। Key log-এ লেখা হবে না।
7. **Institutional / Research4Life access (প্রতিষ্ঠান-নিরপেক্ষ human handoff)।**
   - EZproxy, OpenAthens, MyLOFT/RemoteXS, university portal বা Research4Life: ব্যবহারকারী নিজের browser-এ নিজে login করবেন।
   - PDF রাখা হবে `literature/pdfs/<key>.pdf`-এ।
   - কোনো দেশ বা প্রতিষ্ঠান code-এ নেই।
8. Publisher TDM API (Elsevier, Springer Nature, Wiley)।
   - Token-এর config key আগে থেকে রাখা হবে।
   - Route-টি v3.1-এ, যখন কোনো ব্যবহারকারীর আসল token দিয়ে পরীক্ষা করা যাবে। Token ছাড়া এটা যাচাই করা অসম্ভব।
9. **Author request।** খসড়া agent করবে; পাঠাবেন ব্যবহারকারী নিজে। Interlibrary loan-এর অনুরোধ তালিকাও তৈরি হবে।

**নিষিদ্ধ, এবং code-এ blocklist থাকবে:** Sci-Hub, LibGen ও অনুরূপ।

**Gate:** overlap-থাকা closest work-এর জন্য full text বাধ্যতামূলক (C69, আগের মতো)। Waiver আর abstract-only উৎসে "method/result" দাবির block: pilot-এ দেখে তারপর ঠিক হবে।

### P12. স্তরভিত্তিক web access (pilot-এর পরে)

ক্রম:
1. Official API / structured data;
2. সরল HTTP:
   - সৎ User-Agent;
   - robots.txt মানা;
   - rate limit;
   - 429/5xx হলে backoff;
3. agent-browser (headless, accessibility snapshot);
4. ব্যবহারকারীর চালু browser (chrome-devtools-mcp);
5. human handoff।

- 403 বা CAPTCHA এলে: কারণ classify করা হবে, log-এ লেখা হবে, এবং বৈধ বিকল্প উৎস চেষ্টা হবে। Challenge নিজে সমাধান করা হবে না।
- প্রতিটি tool-এর সাফল্য, সময় ও RAM লেখা হবে `ledgers/WEB_ACCESS_LOG.csv`-এ।
- আলাদা Playwright Chromium download বাধ্যতামূলক হবে না, যদি না ২০-URL benchmark দেখায় যে Brave/Chrome (chrome-devtools-mcp) আর agent-browser যথেষ্ট নয়।

### P13. Proposal দুই track + optimization loop (v3.0-Core, দ্বিতীয়)

**Track A (proposal নেই):**
- `literature` আগে চলবে, systematic search protocol সহ। Gap map থেকে proposal-এর খসড়া হবে।
- খসড়ার প্রতিটি gap দাবিতে `[@citekey]` আর quote থাকতে হবে।

**Track B (গবেষকের proposal):** একটি স্বাধীন দ্বিতীয় LR, নতুন search সহ। এখানে গবেষকের দেওয়া reference বাদ দিয়ে counter-evidence-ও খোঁজা হবে।

**Track B-এর output `proposal/SUGGESTION_REPORT_rN.md`, সঙ্গে `proposal/SUGGESTIONS.csv`।** Columns:
- `id`;
- `severity`: BLOCKER / MAJOR / MINOR;
- `area`: gap / RQ / method / variable / dataset / novelty / impact / journal-fit;
- `suggestion`, `why`;
- `evidence_citekey`, `quote`;
- `label`: VERIFIED / INFERRED / HYPOTHESIS;
- `owner_decision`: accept / reject / modify, সঙ্গে owner-এর note।

**Report-এ থাকবে:**
- কোন অংশে ইতিমধ্যে অনেক কাজ হয়েছে;
- gap সত্যিই আছে কি না (closest work full-text থেকে);
- বিকল্প RQ বা hypothesis;
- dataset availability: `search-data` (planned command; DataCite, Zenodo, Dataverse API)। না পাওয়া গেলে data সংগ্রহের পরিকল্পনা।

**Gate:**
- Quote ছাড়া কোনো VERIFIED suggestion থাকবে না।
- BLOCKER আর MAJOR row-এ owner-এর আলাদা সিদ্ধান্ত ও note বাধ্যতামূলক।
- MINOR row-গুলো একসঙ্গে acknowledge করা যাবে। এতে ৪০টি row-এর ক্লান্তি এড়ানো যায়।
- `rosctl approve` দিয়ে proposal approval proposal-এর SHA-256-এ বাঁধা থাকবে। পরে এক অক্ষর বদলালেও approval বাতিল হবে, আর round আবার খুলবে।
- Approval ছাড়া `protocol` শুরু হবে না।
- Round-এর সংখ্যার কোনো সীমা নেই। প্রতি round `PROPOSAL_ROUNDS.csv`-এ লেখা হবে।

### P14. Hidden-gap পদ্ধতি (pilot-এর পরে)

চারটি কাঠামোবদ্ধ খোঁজ:
1. **Contradiction mining:** একই প্রশ্নে বিপরীত ফল;
2. **Assumption audit:** closest work-এর অনুমান, যা কেউ পরীক্ষা করেনি;
3. **Cross-domain transfer:** অন্য ক্ষেত্রের একই সমস্যার পদ্ধতি;
4. **Under-studied population / region / scale।**

প্রতিটি ফল HYPOTHESIS হিসেবে, evidence-সহ, Suggestion Report-এ যাবে। সিদ্ধান্ত গবেষকের। এটা "মানুষের চেয়ে বেশি বুদ্ধিমান" হওয়ার দাবি নয়; এটা একটি পদ্ধতিগত checklist, যাতে চোখ এড়ানো জায়গাগুলো বাদ না পড়ে।

### P15. লেখার মান, detector-এর বদলে (pilot-এর পরে)

- C74 আর `CLAIM_SUPPORT.csv` hard blocker হিসেবেই থাকবে।
- নতুন: exemplar paper-এর সঙ্গে style মেলানো (বাক্য-দৈর্ঘ্যের বণ্টন, voice, hedging)। এগুলো review packet-এ **শুধু advisory warning** হিসেবে থাকবে, blocker নয়, যাতে ভুল gate failure না ঘটে।
- "Human review queue": যেসব অংশ যাচাই হয়নি, একটি তালিকায় গবেষকের কাছে আসবে।

### P16. Setup সম্প্রসারণ (pilot-এর পরে)

`SETUP_TOOLS.csv`-এ যোগ হবে:
- Node, agent-browser;
- Playwright Chromium কেবল তখনই, যদি benchmark প্রমাণ করে যে ব্যবহারকারীর Brave বা Chrome আর agent-browser যথেষ্ট নয়;
- R (ঐচ্ছিক);
- chrome-devtools-mcp config;
- setup চলার সময় ঐচ্ছিক prompt: `rosctl config set …` দিয়ে Unpaywall email বা Zotero folder।

প্রতিটি tool-এর install-এর পর একটি functional smoke test চলবে। ব্যর্থ হলে log থাকবে, retry একবার, তারপর BLOCKED। আগে থেকে ঠিকভাবে ইনস্টল করা tool আবার ইনস্টল হবে না।

### P17. নতুন article type ও mode (v4.0 / community roadmap)

Mode-গুলো:
- `review`: PRISMA 2020 flow, screening ledger, dual screening, risk of bias, GRADE;
- `qualitative`: coding frame, reflexivity, COREQ/SRQR;
- humanities ও law (archetype F, G): thesis-argument structure, footnote/primary-source ledger।

প্রতিটির জন্য আলাদা gate ও test থাকবে।

## 5. ক্রম (owner-এর অনুমোদিত)

**v3.0-Core (মাত্র ৩টি phase), তারপর বাধ্যতামূলক আসল pilot:**

1. **P11** Legal full-text access ladder। প্রথমে, যাতে P13-এর দ্বিতীয় LR শুরু থেকেই আসল full text-এ চলে।
2. **P13** Proposal-এর দুই track + optimization loop + `search-data` (planned command) + SHA-256 approval lock।
3. **P10** Journal requirement discovery + `core/GUIDELINES.csv`।

এরপর একটি **আসল pilot** চলবে। v3.1-এ কী হবে, তা ঠিক হবে pilot-এ পাওয়া আসল বাধা দেখে।

- **Pilot-এর পরে:** P12, P14, P15, P16।
- **আলাদা ভবিষ্যৎ milestone (v4.0 / community roadmap):** P17 (humanities, law, arts, qualitative, review mode)।

## 6. Owner-এর সিদ্ধান্ত (2026-11-29)

1. §2.1 আর §2.2 অনুমোদিত:
   - AI-detector score কোনো লক্ষ্য নয়;
   - camoufox, patchright, nodriver আর zendriver স্থায়ীভাবে বাদ।
2. ৭৭-ক্ষেত্রের document শুধু seed checklist। কোনো নিয়ম `core/GUIDELINES.csv`-এ ঢুকবে কেবল মূল উৎস থেকে যাচাইয়ের পর, official URL আর `verified_on` তারিখসহ।
3. Unpaywall email, CORE key আর TDM token থাকবে শুধু ব্যবহারকারীর config বা env-এ। না থাকলে `skipped` হিসেবে log হবে।
4. Institutional access আর Research4Life হবে প্রতিষ্ঠান-নিরপেক্ষ human handoff, ব্যবহারকারীর নিজের logged-in browser দিয়ে।
5. Phase-এর ক্রম §5 অনুযায়ী। BrowserMCP আর Scrapling বাদ।
