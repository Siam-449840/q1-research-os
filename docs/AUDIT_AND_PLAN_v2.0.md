# Q1 Research OS v2.0 — Audit ও Plan (অনুমোদনের জন্য খসড়া, 2026-11-28)

> এই document-এ এখনো কিছু বানানো হয়নি। আগে audit, তারপর plan; আপনার অনুমোদনের পর phase ধরে কাজ হবে,
> প্রতিটি phase আলাদা PR, test ও report সহ। চিহ্ন: **VERIFIED** = repo-তে চালিয়ে/পড়ে দেখা;
> **INFERRED** = প্রমাণ থেকে যুক্তিসঙ্গত অনুমান; **UNKNOWN** = যাচাই হয়নি।

## 1. বর্তমান অবস্থা (VERIFIED, main @ 61cd862, v1.6.0)

| উপাদান | পরিমাণ |
|---|---|
| Code | `bin/` 7টি stdlib Python module, 3,827 লাইন; এর মধ্যে `rosctl.py` একাই 2,260 লাইন |
| Stage | S0–S10, cumulative gate; human approval S1, S2, S8, S9 |
| Control | 76 automated + 28 human; 136টি known error-এর প্রতিটির control আছে |
| Test | 135 (CI: Python 3.12, 3.9, 3.13); v1.4–v1.6 rule-এ targeted mutation testing |
| Domain pack | 3টি: agriculture, software-engineering, _template (মোট ~5,200 শব্দ) |
| Skill | 6টি: q1-pipeline (+11 stage playbook), proposal, literature, verify, review, write |
| Installer | `install.sh`: শুধু rosctl link + optional literature tool; preflight বা isolated environment নেই |

## 2. Audit: আপনার ১০টি চাহিদার বিপরীতে

| # | চাহিদা | বর্তমান অবস্থা | রায় |
|---|---|---|---|
| 1 | Understanding gate ও ultra proposal | Proposal lint কঠোর (C67: ≥5 DOI, effect size, power, null plan …)। কিন্তু **গবেষক বিষয়টা বোঝেন কি না তা কোথাও যাচাই হয় না**। Systematic review proposal-এর *আগে* নয় (S0 proposal → S1 literature)। Ethics, feasibility, timeline section আছে; risk register ও SLR-ভিত্তিক gap নেই। | **অনুপস্থিত / আংশিক** |
| 2 | নিজস্ব methodology ও dataset | **ত্রুটি (VERIFIED):** S3 gate প্রতিটি dataset-এ `source_url` হিসেবে http(s) URL চায় (`stage_s3`)। নিজের সংগ্রহ করা data সৎভাবে pass করতে পারে না; ভুয়া URL লিখতে প্রলুব্ধ করে। **ত্রুটি:** dataset folder হলে sha256 যাচাই হয় না (`path.is_file()` শর্ত), অর্থাৎ folder-এর raw data বদলালেও ধরা পড়ে না। নিজস্ব method lock করার আলাদা path নেই। Consent/privacy-র জন্য শুধু PII scan আছে। | **ভাঙা + অনুপস্থিত** |
| 3 | স্বনির্ভরতা ও নিয়ন্ত্রিত self-update | Model-agnostic: হ্যাঁ (সব state file-এ; AGENTS/CLAUDE/GEMINI.md একই)। Self-update বা যাচাইকৃত knowledge-এর কোনো ব্যবস্থা নেই; domain pack হাতে লেখা ও স্থির। Lesson memory নেই। | **অনুপস্থিত** |
| 4 | Hidden gap hunter | আংশিক: domain PITFALLS, protocol method rules (24টি), S1/S2 pre-review, S8 panel। Confounder, assumption, contradiction, negative result, edge case-এর জন্য কোনো পদ্ধতিগত (taxonomy-ভিত্তিক) ও gate-checked artifact নেই। | **আংশিক** |
| 5 | ~80 discipline coverage | Deep pack মাত্র 2টি। Reporting guideline regex-এ 13টি নাম। পুরো pipeline quantitative/computational ধরে বানানো; qualitative, humanities (History, Law, Literature), systematic review/meta-analysis ও primary data (clinical, animal, survey)-এর জন্য আলাদা gate নেই। | **বড় ঘাটতি** |
| 6 | Presentation ও journal compliance | v1.6: journal profile, limit enforcement, Word export (VERIFIED, test সহ)। **দুর্বলতা (VERIFIED):** figure-এর `colorblind_safe` ও `dpi` শুধু CSV-তে লেখা ঘোষণা, file থেকে মাপা হয় না। DOCX render করে page দেখা হয় না। Table, caption, equation, font size, column width-এর check নেই। Requirement-by-requirement compliance matrix নেই। | **আংশিক** |
| 7 | Workflow, resume, human review, requirement change | Stage, `rosctl status/next`, cumulative gate আছে। কোনো regression হলে **পরবর্তী সব stage**-এর pass মুছে যায় (`cmd_gate`); কোন artifact কোন stage-কে প্রভাবিত করে তার map নেই, তাই শুধু প্রভাবিত অংশ পুনরায় চালানো যায় না। BLOCKED অবস্থা, কারণ ও resume note সংরক্ষণ হয় না। Human review-এর জন্য packet নেই, শুধু checklist প্রশ্ন। Checklist বদলানোর (flexibility) নিয়ন্ত্রিত উপায় নেই। | **আংশিক** |
| 8 | Setup | `rosctl doctor` শুধু তালিকা দেখায়। Preflight (OS, RAM, disk), size/খরচ, একবারে isolated install, version lock ও verify নেই। LibreOffice/poppler (page render) নেই। | **অনুপস্থিত** |
| 9 | Documentation | README বিস্তারিত (487 লাইন), কিন্তু: proposal কোন format-এ দেব (PDF/DOCX import নেই), নিজের dataset কোথায় রাখব, dataset-সহ proposal কীভাবে লিখব, প্রতিটি stage-এর copy-paste prompt ও expected output, human review packet-এর ব্যাখ্যা নেই। **ভুল (VERIFIED):** README-এ "3.14 in CI" লেখা, অথচ CI চালায় 3.12/3.9/3.13। | **আংশিক + ভুল** |
| 10 | OS ব্যবহারের প্রমাণ | `RUN_LOG.csv`, `OUTPUT_MANIFEST.jsonl`, state-এ gate pass আছে। কিন্তু প্রতি stage-এ কোন rule পড়া হলো, কোন command চলল, output hash, gate ফল ও approval এক জায়গায় নেই; tamper-evident নয় (G12: owner-এর shell থেকে `.ros/state.json` জাল করা যায়)। এমন কোনো `verify` command নেই যা অসঙ্গতি পেলে পরের stage আটকায়। | **আংশিক** |

### আগের কাজের অতিরিক্ত ত্রুটি (কঠোর re-audit, VERIFIED)

| ID | সমস্যা | প্রমাণ |
|---|---|---|
| D1 | নিজস্ব data-র জন্য URL বাধ্যতামূলক | `stage_s3`: `source_url must be an http(s) URL` |
| D2 | Folder dataset-এর hash যাচাই হয় না | `stage_s3`: `elif path.is_file() and ...` |
| D3 | Figure dpi ও colour-blind নিরাপত্তা স্ব-ঘোষিত | `stage_s6` শুধু CSV field পড়ে |
| D4 | File handle leak | `rosqa.py:284` `path.open()` বন্ধ হয় না (প্রতিটি test run-এ ResourceWarning) |
| D5 | CI-তে pandoc নেই → Word export test CI-তে skip হয় | `.github/workflows/ci.yml` |
| D6 | README-এ CI version দাবি ভুল | README §14 বনাম ci.yml |
| D7 | `rosctl.py` 2,260 লাইনের এক file (G11); নতুন বড় feature যোগ করার আগে ভাঙা দরকার | `wc -l` |
| D8 | Approval জাল করা যায় (G12) | `test_hardening` expected failure |
| D9 | কথায় লেখা সংখ্যা (“twelve plots”) provenance-এ ধরা পড়ে না (G13) | v1.5 gap register |

## 3. সৎ সীমা (plan-এর আগেই জানিয়ে রাখি)

- কোনো OS কোনো model-কে "super intelligent" বানাতে পারে না। OS যা পারে: model-কে **যাচাইযোগ্য পথে বাধ্য করা**,
  ভুল ধরে আটকানো, এবং প্রতিটি দাবির প্রমাণ রাখা। Plan-এর সব কিছু এই নীতিতে।
- গবেষক সত্যিই বোঝেন কি না code দিয়ে পুরো মাপা যায় না। তাই understanding gate-এ থাকবে লিখিত ব্যাখ্যা, যাচাইকৃত
  glossary, এবং একজন **স্বাধীন examiner**-এর (supervisor বা অন্য model) রায়।
- ~80টি discipline-এর প্রতিটির জন্য গভীর, হাতে-যাচাই করা pack এক ধাপে বানানো সম্ভব নয়, আর না-যাচাই করে লিখলে সেটাই
  fabrication হবে। তাই coverage হবে স্তরভিত্তিক এবং প্রতিটি discipline-এর স্তর খোলাখুলি দেখানো হবে (§4.3)।
- Wet lab, clinical trial বা fieldwork-এর কাজ OS নিজে করে না। এগুলোর পরিকল্পনা, ethics, data audit, analysis ও লেখায় OS কাজ করবে।
- Acceptance-এর নিশ্চয়তা কেউ দিতে পারে না; AI detector পার করারও নিশ্চয়তা নেই।

## 4. Architecture (প্রস্তাবিত)

### 4.1 State machine (v2.0)

```
S0 Intake ─► S1 Understanding ─► S2 Literature (SLR) ─► S3 Proposal + Protocol freeze ─►
S4 Data & Method ─► S5 Experiment/Analysis ─► S6 Re-computation ─► S7 Figures & Tables ─►
S8 Manuscript ─► S9 Review ─► S10 Submission (DOCX) ─► S11 Revision
```

- Literature এখন চূড়ান্ত proposal-এর **আগে**, তাই gap আসে systematic review থেকে, স্মৃতি থেকে নয়।
- প্রতিটি stage-এর spec একটি file-এ: input, output, gate, human checkpoint, resume note। এতে code ও docs আলাদা হয়ে পড়ে না।
- **Research mode** (project শুরুতে বেছে নেওয়া; প্রতিটি stage-এর gate এর ওপর নির্ভর করবে):
  `quantitative` (বর্তমান), `qualitative` (interview, archive, text), `review` (systematic review/meta-analysis, PRISMA),
  `primary-data` (survey, experiment, clinical, animal: ethics ও consent বাধ্যতামূলক)। এক project-এ একাধিক mode চলতে পারে।
- **Blocked state:** gate fail হলে `BLOCKED`, কারণ, সমাধানের command ও resume note state-এ লেখা হবে; স্বাধীন কাজগুলো চলতে পারবে।

### 4.2 Artifact dependency graph ও requirement change

- প্রতিটি artifact-এর জন্য লেখা থাকবে, কোন stage-গুলো তার ওপর নির্ভর করে (যেমন `JOURNAL_PROFILE.md` → S8, S10; `data/raw/*` → S4–S10)।
- `rosctl change "<কী বদলাল>"`: কোন artifact বদলাল তা থেকে impact analysis করবে, **শুধু প্রভাবিত** stage-এর pass ও approval বাতিল করবে,
  `ledgers/CHANGE_LOG.csv`-এ লিখবে এবং কী আবার চালাতে হবে তার তালিকা দেবে।

### 4.3 Discipline coverage: তিন স্তর

| স্তর | কী থাকে | কাদের জন্য |
|---|---|---|
| A: deep pack | হাতে-যাচাই করা methods, datasets, pitfalls, reporting, journals; test সহ | agriculture, software engineering (বিদ্যমান); তারপর আপনার অগ্রাধিকার অনুযায়ী, এক phase-এ ৩–৪টি |
| B: registry | `core/DISCIPLINES.csv`: প্রতিটি discipline-এর reporting guideline (EQUATOR ইত্যাদি), প্রধান database, typical design risk, প্রতিটির source URL HTTP দিয়ে যাচাই করা | তালিকার সব ~80টি discipline |
| C: project-time research | `rosctl domain init <discipline>` registry থেকে pack-এর কাঠামো বানাবে; agent S1-এ সেটি যাচাইকৃত source দিয়ে পূরণ করবে; gate দেখাবে "coverage: weak" | স্তর A নেই এমন সব discipline |

### 4.4 নিয়ন্ত্রিত self-update ও memory

- `rosctl knowledge propose`: নতুন method, standard বা guideline-এর source সহ প্রস্তাব (`knowledge/proposals/`)।
- যাচাই: source resolve হয় কি না, test চলে কি না। তারপর **human approve** → version + CHANGELOG → git-এ rollback সম্ভব।
- Core rule (constitution, gate) কখনো স্বয়ংক্রিয়ভাবে বদলাবে না।
- Project memory: `ledgers/LESSONS.csv`-এ শুধু যাচাইকৃত শিক্ষা (source বা run সহ)। পরের project-এ registry/pack-এ যায় শুধু approve হলে।

### 4.5 OS ব্যবহারের প্রমাণ

- `ledgers/STAGE_MANIFEST.jsonl`: প্রতি gate-এ পড়া rule ও playbook-এর hash, চালানো command (RUN_LOG থেকে), source, output hash, gate ফল, approval।
- প্রতিটি entry আগের entry-র hash ধরে রাখবে (hash chain), এবং approval-এর সময় git commit হবে। ফলে জাল approval বা পরে বদলানো output ধরা পড়বে (D8 আংশিক সমাধান)।
- `rosctl verify`: chain, hash ও gate ধারাবাহিকতা মিলিয়ে দেখবে; অসঙ্গতি পেলে পরের stage আটকাবে। Agent-এর মুখের দাবি প্রমাণ নয়; `verify`-এর output প্রমাণ।

## 5. Phase plan ও acceptance criteria

প্রতিটি phase = আলাদা branch ও PR, পুরো test suite সবুজ, নতুন rule-এর mutation test, report।

| Phase | কাজ | Acceptance criteria (মাপযোগ্য) |
|---|---|---|
| **P0 Hardening** | D1–D7 ঠিক করা; `rosctl.py`-কে আচরণ না বদলে module-এ ভাগ করা; CI-তে pandoc ও 3.14 | নিজস্ব data URL ছাড়া, কিন্তু collection protocol ও ethics reference সহ pass করে; folder dataset-এর একটি file বদলালে gate fail; dpi file থেকে মাপা হয়; ResourceWarning 0; CI-তে export test চলে; সব পুরোনো test সবুজ |
| **P1 Workflow engine v2** | §4.1–4.2, §4.5: state machine, research mode, BLOCKED/resume, dependency graph, `rosctl change`, stage manifest, `rosctl verify`, v1 project-এর জন্য `rosctl migrate` | মাঝপথে run বন্ধ করে resume করলে কিছু skip হয় না; journal বদলালে শুধু S8/S10 বাতিল হয়; manifest-এর একটি byte বদলালে `verify` fail; v1.6 project migrate হয়ে gate চলে |
| **P2 Intake, understanding, ultra proposal** | `rosctl import-proposal` (md/docx/pdf → Markdown, পরিবর্তনের diff report); understanding gate (যাচাইকৃত glossary, গবেষকের নিজের ভাষায় লেখা ব্যাখ্যা, স্বাধীন examiner-এর রায়); proposal v2 template (SLR-ভিত্তিক gap, risk register, feasibility, timeline, ethics); method/data-এর চারটি path (নিজের method, নিজের data, দুটোই, কোনোটিই না) | DOCX/PDF proposal import হয়ে lint চলে; examiner-এর রায় ছাড়া S1 pass করে না; নিজের method lock থাকলে agent সেটা বদলালে gate fail; প্রতিটি path-এর জন্য e2e test |
| **P3 Discipline registry ও knowledge** | `core/DISCIPLINES.csv` (~80টি, প্রতিটি URL যাচাই); `rosctl domain init`; `knowledge propose/accept/rollback`; LESSONS | registry-র প্রতিটি URL HTTP দিয়ে resolve হয় (যেগুলো হয় না সেগুলো চিহ্নিত); coverage স্তর gate output-এ দেখায়; rollback test |
| **P4 Hidden gap hunter** | `review/GAP_HUNT.md`: confounder, assumption, contradiction, negative result, edge case, statistical risk, unexplored connection; S2, S5 ও S9-এ; প্রতিটি item-এ প্রমাণ অথবা HYPOTHESIS/UNKNOWN চিহ্ন | প্রতিটি category-তে item বা "none found + কীভাবে খোঁজা হলো" না থাকলে gate fail; প্রমাণ বা চিহ্নহীন দাবি fail |
| **P5 Presentation** | Requirement-ধরে compliance matrix; figure: file থেকে মাপা dpi ও আকার বনাম journal column width, script-এ colour-blind-safe palette, ন্যূনতম font size; table, caption, equation check; DOCX → PDF → page image render, প্রতিটি page-এর check report | কম dpi বা ভুল width-এর figure fail; caption ছাড়া figure fail; render report-এ প্রতিটি page আছে; সমস্যাযুক্ত page চিহ্নিত |
| **P6 Human review ও flexibility** | `rosctl packet <stage>`: সিদ্ধান্ত, প্রমাণ, ঝুঁকি, reviewer-এর সম্ভাব্য প্রশ্ন, উত্তরের template, বাংলা/ইংরেজি ব্যাখ্যা; অস্পষ্ট comment-এর জন্য clarification protocol; project-level checklist override (item যোগ করা যায়; core item সরাতে কারণ লাগে, যা log হয় এবং final report-এ দেখায়) | প্রতিটি approval stage-এর packet তৈরি হয়; override কারণ ছাড়া refused; final report-এ সব override |
| **P7 Setup** | `rosctl setup`: preflight (OS, RAM, disk, existing tool), core ও discipline dependency-র তালিকা, size, খরচ ও login প্রয়োজন; একবার অনুমতি নিয়ে isolated environment-এ install, lock, verify | নতুন machine-এ একটি command-এ setup; প্রতিটি tool-এর verify output; paid/login প্রয়োজন আলাদা তালিকায় |
| **P8 Documentation** | README পুনর্গঠন (শূন্য → advanced); `docs/WORKFLOW.md`: প্রতিটি stage-এর copy-paste prompt ও expected output, Claude Code, Codex ও Antigravity-র জন্য; folder, proposal format, dataset রাখা, dataset-সহ proposal লেখা, review সামলানো; বাংলা guide | প্রতিটি stage-এর prompt আছে; প্রতিটি command-এর doc আছে (test দিয়ে মেলানো); বাংলা guide |
| **P9 Final acceptance** | Sample project-এ e2e: interruption, ভুল data, ভুয়া citation, requirement change; final DOCX-এর আগে methodology, statistics, ethics, originality ও reviewer audit; আপনার P1–P3-এর একটিতে বাস্তব pilot | প্রতিটি fault নির্দিষ্ট gate-এ ধরা পড়ে; final DOCX render report পরিষ্কার; passed / failed / unverified / human action তালিকা |

## 6. আপনার সিদ্ধান্ত লাগবে

1. **v2.0 breaking change:** stage পুনর্বিন্যাস (literature proposal-এর আগে, understanding stage নতুন), সঙ্গে `rosctl migrate`। প্রস্তাব: হ্যাঁ।
2. **Discipline coverage:** তিন-স্তর পদ্ধতি (§4.3)। স্তর A-তে প্রথমে কোন ৩–৪টি discipline? প্রস্তাব: আপনার P1–P3 software engineering-এ, তাই AI/ML, Data Science/Statistics, Epidemiology/Public Health, আর একটি qualitative discipline (যেমন Sociology), যাতে নতুন mode test হয়।
3. **বড় install:** page render-এর জন্য LibreOffice (~700 MB) ও poppler (INFERRED size; preflight-এ সঠিক মাপ দেখাবে)। প্রস্তাব: হ্যাঁ, কারণ DOCX-এর প্রতিটি page পরীক্ষা এগুলো ছাড়া হয় না।
4. **Self-update:** শুধু প্রস্তাব → human approve মডেল (§4.4); স্বয়ংক্রিয় rule বদল নয়। প্রস্তাব: হ্যাঁ।

## 7. ক্রম ও আকার

P0 → P1 আগে, কারণ বাকি সব এদের ওপর দাঁড়াবে। এরপর P2, P5, P6, P7, P8 স্বাধীন অংশ। P3–P4 যেকোনো সময়। P9 শেষে।
প্রতিটি phase এক বা একাধিক session-এর কাজ (INFERRED)। প্রতিটি PR merge আপনার অনুমোদনে।
