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

### 5. ক্রম (owner-এর অনুমোদিত)

**v3.0-Core (মাত্র ৩টি phase), তারপর বাধ্যতামূলক আসল pilot:**

1. **P11** Legal full-text access ladder। প্রথমে, যাতে P13-এর দ্বিতীয় LR শুরু থেকেই আসল full text-এ চলে।
2. **P13** Proposal-এর দুই track + optimization loop + `rosctl search-data` + SHA-256 approval lock।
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
