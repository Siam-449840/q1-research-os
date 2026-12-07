# Q1 Research OS (v3.2.0) — পূর্ণাঙ্গ ও প্রমাণ-ভিত্তিক অডিট প্রতিবেদন (COMPREHENSIVE AUDIT)

- **অডিট তারিখ:** `2026-12-07`
- **বেসলাইন কমিট (`main`):** `b2e6146` (ট্যাগ `v3.2.0` @ `16a3e48`)
- **হার্ডেনিং ব্রাঞ্চ:** `audit/v3.2-comprehensive-hardening` (কমিট `3be5c28` ও `f5812d9`)
- **লক্ষ্য রিপোজিটরি:** `/Users/ishtiaqueibnmalek/.gemini/antigravity/scratch/scientific-research-workspace/q1-research-os`
- **অডিট পদ্ধতি:** ৮-ধাপের স্বাধীন মাল্টি-ডিসিপ্লিনারি অডিট (সফটওয়্যার আর্কিটেকচার, সিকিউরিটি, বৈজ্ঞানিক সততা, পরিসংখ্যানগত নির্ভুলতা, পাবলিশার কমপ্লায়েন্স, AI এজেন্ট ইন্টিগ্রেশন, UX/Research Studio, ডোমেইন প্যাক, রেড-টিম অ্যাটাক ও স্বাধীন কোড রিভিউ)।

---

## ১. নির্বাহী সারসংক্ষেপ (Executive Summary)

**Q1 Research OS (`v3.2.0`)** একটি শূন্য-নির্ভরতা (Python stdlib-only core), fail-closed, গেট-চালিত ও হ্যাশ-চেইন লেজারভিত্তিক রিসার্চ গভর্ন্যান্স ফ্রেমওয়ার্ক। এর মূল নকশা দর্শন—AI খুঁজবে, বিশ্লেষণ করবে ও খসড়া লিখবে; প্রতিটি সংখ্যা, রেফারেন্স ও দাবি স্বাধীন যান্ত্রিক বা দ্বিতীয় উৎস দিয়ে যাচাই হবে; এবং চূড়ান্ত বৈজ্ঞানিক অনুমোদন কেবল মানুষের হাতে থাকবে—ব্যতিক্রমীভাবে শক্তিশালী এবং বাস্তবসম্মত।

তবে স্বাধীন সোর্স-কোড বিশ্লেষণ, লাইভ রেড-টিম প্রোব (১২/১২ সফল রিপ্রোডাকশন), SciPy ১.১৮.১-এর বিপরীতে ২০৮টি পরিসংখ্যান বেঞ্চমার্ক, ৮টি আন্তর্জাতিক প্রকাশকের ২০২৪–২০২৬ নীতিমালা যাচাই, এবং `scholar-code-reviewer`-এর অ্যাডভার্সারিয়াল রিভিউ (৩১টি অতিরিক্ত ফাইন্ডিং) থেকে আমরা **৫টি মারাত্মক গেট Catch-22 অসঙ্গতি**, **একাধিক সিকিউরিটি ও পাথ/ফ্ল্যাগ/শেল ইনজেকশন ঝুঁকি**, **বৈজ্ঞানিক সততা যাচাইয়ে বাইপাস ও ক্র্যাশ**, **ডোমেইন প্যাকে মেয়াদোত্তীর্ণ ও ভুল তথ্য (যেমন Clarivate-ডিলিস্টেড STOTEN)**, এবং **ডকুমেন্টেশন-কোড গরমিল** চিহ্নিত করেছি।

সব **P0 ও P1 ত্রুটি** স্থানীয় ব্রাঞ্চ `audit/v3.2-comprehensive-hardening`-এ (৫৩টি ফাইল, `+1,363 / -309` লাইন) সমাধান করা হয়েছে। চূড়ান্ত যাচাইয়ে **৪৯৬টি টেস্টের মধ্যে স্যান্ডবক্সে রান-যোগ্য ৪৮৯/৪৮৯টি টেস্ট পাস (০ ব্যর্থতা)**, **১৬৯/১৬৯টি টার্গেটেড মিউট্যান্ট KILLED (১০০%)**, এবং স্বাধীন কোড রিভিউয়ের **১১/১১টি CRITICAL/HIGH ভেক্টর এম্পিরিক্যালি বন্ধ** প্রমাণিত হয়েছে।

---

## ২. রিপোজিটরি ইনভেন্টরি ও ইন্সপেকশন কভারেজ ম্যাট্রিক্স

| কম্পোনেন্ট | ফাইল সংখ্যা | কোড/লাইন (পোস্ট-ফিক্স) | পরিদর্শনের গভীরতা | অবস্থা |
|---|---:|---:|---|---|
| `bin/*.py` (কোর CLI, গেট, যাচাইকারক, স্টুডিও ব্যাকএন্ড) | ২৬ | ১১,৭১১ LOC | ১০০% ফাইল লাইন-বাই-লাইন অডিট + লাইভ এক্সিকিউশন | সম্পূর্ণ যাচাইকৃত |
| `core/` (`CONSTITUTION`, `CONTROLS`, `ERROR_CONTROLS`, `STAGES`, `DISCIPLINES`, `GUIDELINES`, `RUBRIC`, `ELEMENTS`, `TOOLS`) | ৯ | ১,০৫০+ সারি/লাইন | ১০০% ফাইল অডিট + প্রোগ্রাম্যাটিক স্কিমা যাচাই | সম্পূর্ণ যাচাইকৃত |
| `apps/` (Research Studio, Hermes, Maintainer UI) | ৮ | ২,২১৫ LOC | ১০০% HTML/JS/CSS অডিট + `AppHandler` ইউনিট টেস্ট | সম্পূর্ণ যাচাইকৃত (লুপব্যাক সকেট বাদে) |
| `domains/` (`agriculture`, `software-engineering`, `_template`) | ১৮ | ৬ ফাইল × ৩ প্যাক | ১০০% ফাইল অডিট + প্রাথমিক উৎস (OpenAlex/FAO/Clarivate/ACM) যাচাই | সম্পূর্ণ যাচাইকৃত |
| `skills/` (`q1-pipeline`, `q1-proposal`, `q1-literature`, `q1-verify`, `q1-review`, `q1-write`) | ১৯ | সব SKILL.md ও ১২টি স্টেজ প্লেবুক | ১০০% অডিট + কোডের সাথে ক্রস-চেক | সম্পূর্ণ যাচাইকৃত |
| `templates/` (প্রজেক্ট স্কেলিটন, লেজার হেডার, `.claude/settings.json`) | ৪৭ | সম্পূর্ণ স্কেলিটন | ১০০% অডিট + C110/C111/permission যাচাই | সম্পূর্ণ যাচাইকৃত |
| `packaging/`, `install.sh`, `install.ps1`, `.github/workflows/` | ১১ | spec, CI, release, installers | ১০০% অডিট (স্ট্যাটিক ও সিনট্যাক্স) | স্ট্যাটিক যাচাইকৃত |
| `docs/` ও `docs/app_blueprint/` | ১৯+ | ম্যানুয়াল, বাংলা গাইড, অডিট, ব্লুপ্রিন্ট | ১০০% অডিট + `test_docs.py` যাচাই | সম্পূর্ণ যাচাইকৃত |
| `tests/` (`test_*.py` + `mutation/`) | ৩১ | ৮,৫৯৯ LOC (৪৯৬ টেস্ট, ৪৭৭ মিউট্যান্ট) | ১০০% অডিট + পূর্ণ স্যুট ও ১৬৯ মিউট্যান্ট রান | সম্পূর্ণ যাচাইকৃত |

### যা সরাসরি এই পরিবেশে এক্সিকিউট করা যায়নি (স্বচ্ছ ঘোষণা)
1. **৬টি লোকাল লুপব্যাক HTTP সকেট টেস্ট (`test_apps.py` ৫টি, `test_studio.py` ১টি):** স্যান্ডবক্স `127.0.0.1` কানেকশনে `PermissionError: [Errno 1] Operation not permitted` দেয়। এর পরিবর্তে `AppHandler` সরাসরি মেমোরিতে ইউনিট-টেস্ট করা হয়েছে; পূর্ণ HTTP সকেট যাচাইয়ের জন্য স্যান্ডবক্সের বাইরে `python3 -m unittest tests.test_apps tests.test_studio` চালাতে হবে।
2. **Windows ও Linux নেটিভ এক্সিকিউশন এবং PyInstaller/pywebview ডেস্কটপ বান্ডল বিল্ড:** হোস্ট মেশিন macOS (`Python 3.14.6`), তাই Windows PowerShell 5.1/7, Linux টার্মিনাল এমুলেটর এবং `.app`/`.exe` বিল্ড কেবল স্ট্যাটিক বিশ্লেষণ ও মক ইউনিট টেস্ট দিয়ে যাচাই করা হয়েছে।
3. **LibreOffice (`soffice`) PDF রেন্ডারিং:** `rosctl doctor`-এ `soffice` অনুপস্থিত (optional); `pdftoppm`/`pandoc` উপস্থিত ও পরীক্ষিত।
4. **লাইভ পেইড/অথেনটিকেটেড AI ব্রেইন (`claude`, `codex`, `opencode`, `agy`) এন্ড-টু-এন্ড সেশন:** কনস্টিটিউশনের zero-cost ও non-external-action নিয়ম মেনে লাইভ LLM API কল চালানো হয়নি।
5. **`scholar-code-reviewer` রাউন্ড-২ LLM পুনঃরিভিউ:** রাউন্ড-১ সম্পূর্ণ হয়েছিল এবং ৩১টি ফাইন্ডিং ধরা পড়েছিল; রাউন্ড-২ পুনঃযাচাইয়ের সময় সাব-এজেন্ট মডেল `RESOURCE_EXHAUSTED (429)` কোটায় থেমে যাওয়ায় সব ৩১টি ফিক্স স্বয়ংক্রিয় রিগ্রেশন টেস্ট (৩২টি টেস্ট), ১৬৯/১৬৯ মিউটেশন কিল ও আলাদা ১১/১১ CRITICAL/HIGH প্রোব স্ক্রিপ্ট দিয়ে এম্পিরিক্যালি প্রমাণ করা হয়েছে।

---

## ৩. বিস্তারিত ফাইন্ডিংস ক্যাটালগ (F-001 থেকে F-040)

প্রতিটি ফাইন্ডিংয়ে রয়েছে: **ID, আক্রান্ত ফাইল/কম্পোনেন্ট, প্রমাণ, রিপ্রোডাকশন, মূল কারণ, প্রভাব, তীব্রতা, সমাধান, প্রত্যাশিত সুফল, জটিলতা/ঝুঁকি, রিগ্রেশন টেস্ট, বাহ্যিক রেফারেন্স ও বর্তমান অবস্থা**।

### ক. CRITICAL ও P0 ফাইন্ডিংস (গেট Catch-22, বৈজ্ঞানিক সততা বাইপাস ও সিকিউরিটি)

#### `F-001` — `rosctl declare-ai` আউটপুট নিজস্ব C43/C44 গেটে ব্লক হয় (Catch-22 #1)
- **আক্রান্ত ফাইল:** `bin/roschecks.py:376-404, 520-529`, `bin/rosmanu.py:318-375`
- **প্রমাণ:** `rosmanu.ai_declaration()` Springer-এর জন্য `## Use of large language models`, IEEE-এর জন্য `## Acknowledgment`, এবং PLOS-এর জন্য `## Use of AI tools` তৈরি করে; কিন্তু `roschecks.py` হার্ডকোড `sec == "generative ai"` খুঁজত।
- **রিপ্রোডাকশন:** `rosctl declare-ai --publisher springer`-এর আউটপুট `manuscript.md`-এ বসিয়ে `rosctl check manuscript` ও `rosctl check ai-log` চালালে উভয়ই FAIL করত।
- **মূল কারণ:** পাবলিশার-নির্দিষ্ট হেডিং (`rosmanu.py`) ও স্ট্রাকচার চেকার (`roschecks.py`)-এর মধ্যে সমন্বয় ছিল না।
- **প্রভাব:** Springer, IEEE, PLOS ও Wiley-র সঠিক পাবলিশার হেডিং ব্যবহারকারী কোনো পেপার Stage 8 পাস করতে পারত না।
- **তীব্রতা:** `CRITICAL` (P0)
- **সমাধান:** শব্দ-সীমাবদ্ধ ও ডিক্লারেশন-স্কোপড `AI_HEADING_RE` + `AI_ACK_BODY_RE` + `_ai_declaration_body()` যোগ করা হয়েছে (কোড-ব্লক/কমেন্ট বাদ দিয়ে এবং সাধারণ `Acknowledgments` বা টপিক্যাল LLM সেকশন রিজেক্ট করে)।
- **সুফল:** সব ৮টি প্রকাশকের অফিশিয়াল AI ডিসক্লোজার হেডিং কাজ করে, কোনো ফলস-নেগেটিভ লুপহোল ছাড়াই।
- **জটিলতা/ঝুঁকি:** কম; ভুল রেজেক্স হলে বাইপাস হতে পারত (রাউন্ড-১ রিভিউয়ে ধরা পড়া `assisted` ও টপিক্যাল হেডিং লুপহোল `f5812d9`-এ বন্ধ করা হয়েছে)।
- **রিগ্রেশন টেস্ট:** `tests/test_audit_hardening.py::test_publisher_ai_headings_pass_c43_and_c44` (পজিটিভ + ৩টি নেগেটিভ অ্যাডভার্সারিয়াল কেস)।
- **বাহ্যিক রেফারেন্স:** Elsevier, Springer Nature, IEEE PSPB, PLOS, Taylor & Francis, Frontiers, MDPI AI Policies (দেখুন `EVIDENCE_AND_REFERENCES.md`)।
- **অবস্থা:** **FIXED** (`3be5c28`, শক্তিশালীকৃত `f5812d9`)।

#### `F-002` — `rosctl flowchart` আউটপুট নিজস্ব C45/C92 গেটে ব্যর্থ হয় (Catch-22 #2) + রিভিউ-ধরা `.json` বাইপাস
- **আক্রান্ত ফাইল:** `bin/rosmanu.py:207-260`, `bin/rosctl.py:1392-1435`, `bin/rosstages.py:607, 635-670`, `bin/roschecks.py:558-563`
- **প্রমাণ:** বেসলাইন `flowchart_svg()` `1182px` (৩১২.৭ মিমি) ও ১২টি নন-সেফ হেক্স রঙ ব্যবহার করত এবং `FIGURE_MANIFEST.csv`-এ নিবন্ধন করত না; ফলে `stage_figures` C45 ও C92-এ ব্লক করত।
- **রিপ্রোডাকশন:** `rosctl flowchart` চালিয়ে `rosctl gate figures` রান করলে ৩১২ মিমি প্রস্থ, আনরেজিস্টার্ড ফাইল ও প্যালেট ত্রুটি দেখাত।
- **মূল কারণ:** `v3.2` ফ্লোচার্ট ফিচার `v1.6`/`p5` ফিগার গেটের সাথে ইন্টিগ্রেট করা হয়নি।
- **প্রভাব:** `C116` (ফ্লোচার্ট বাধ্যতামূলক) মানলে `C45/C92` ব্যর্থ হতো—অচলাবস্থা।
- **তীব্রতা:** `CRITICAL` (P0)
- **সমাধান:** `flowchart_svg()` Okabe-Ito/Tol রঙ + পিওর গ্রে এবং জার্নাল প্রোফাইলের সর্বোচ্চ প্রস্থ (ডিফল্ট ১৯০ মিমি) ব্যবহার করে; `cmd_flowchart` পাথ নরমালাইজ করে `.svg` বাধ্যতামূলক করে ও `FIGURE_MANIFEST.csv`-এ নিবন্ধন করে; `analysis_inputs()` `manuscript/flowchart.json` হ্যাশ করে; `_is_rosmanu_flowchart()` কেবল `OUTPUT_MANIFEST.jsonl`-এ প্রমাণিত `rosmanu.py draw` SVG-কেই JSON-স্পেক হিসেবে অনুমোদন করে এবং তবুও SVG-র রঙ ও ফন্ট-সাইজ C92 দিয়ে যাচাই করে।
- **সুফল:** C116 ও C45/C92 সম্পূর্ণ সামঞ্জস্যপূর্ণ; কোনো নন-ফ্লোচার্ট PNG `.json` দিয়ে C92 বাইপাস করতে পারে না।
- **জটিলতা/ঝুঁকি:** মাঝারি; `f5812d9`-এ `.json` বাইপাস (CRITICAL-1) ও প্রোফাইল-প্রস্থ সমন্বয় নিশ্চিত করা হয়েছে।
- **রিগ্রেশন টেস্ট:** `test_flowchart_svg_complies_with_c92_width_and_palette`, `test_flowchart_cli_registers_manifest_passes_stage_figures_and_blocks_json_bypass`।
- **বাহ্যিক রেফারেন্স:** Okabe & Ito (2008); Tol (2021); Elsevier/IEEE/PLOS figure width specs।
- **অবস্থা:** **FIXED** (`3be5c28`, `f5812d9`)।

#### `F-003` — C118 (ভেক্টর + PNG জোড়া) এবং C93 (প্রতিটি ম্যানিফেস্ট ফাইল আলাদা এম্বেড)-এর সংঘর্ষ (Catch-22 #3)
- **আক্রান্ত ফাইল:** `bin/rosjournal.py:339-375`
- **প্রমাণ:** C118 প্রতিটি ফিগারের জন্য ভেক্টর (`SVG/PDF`) ও রাস্টার (`PNG/TIFF`) উভয় ফাইল চায়, কিন্তু C93 ম্যানিফেস্টের প্রতিটি ফাইল `manuscript.md`-এ আলাদাভাবে `![](...)` এম্বেড না থাকলে ব্লক করত।
- **রিপ্রোডাকশন:** `Figure_2.svg` ও `Figure_2.png` উভয়ই ম্যানিফেস্টে রেখে শুধু `Figure_2.svg` এম্বেড করলে C93 ব্লক করত।
- **মূল কারণ:** `check_presentation` একই স্টেমের ভেক্টর+রাস্টার যুগলকে আলাদা ফিগার হিসেবে ধরত।
- **প্রভাব:** গবেষককে একই ছবি পাণ্ডুলিপিতে দুইবার এম্বেড করতে বা C118 ভঙ্গ করতে বাধ্য করত।
- **তীব্রতা:** `CRITICAL` (P0)
- **সমাধান:** একই স্টেমে ম্যানিফেস্টে থাকা একটি ভেক্টর (`svg/pdf/eps`) ও একটি রাস্টার (`png/tif/tiff/jpg/jpeg`) যুগলের যেকোনো একটি বৈধ ক্যাপশনসহ এম্বেড থাকলে অপরটি গ্রহণযোগ্য; নন-পেয়ার বা আনম্যানিফেস্টেড ফাইল এখনো ব্লক হয়।
- **রিগ্রেশন টেস্ট:** `test_paired_vector_and_raster_figure_passes_c93_while_unembedded_or_nonpair_blocks`।
- **অবস্থা:** **FIXED** (`3be5c28`, শক্তিশালীকৃত `f5812d9`)।

#### `F-004` — `supplementary_material.md` প্রধান পাণ্ডুলিপির শব্দসীমা (C73), `manuscript.docx` ও `RENDER_REPORT` (C94) দূষিত করে (Catch-22 #4)
- **আক্রান্ত ফাইল:** `bin/rosstages.py:265-325, 405-410`, `bin/rosctl.py:1750-1752`
- **প্রমাণ:** C118 সাপ্লিমেন্টারি ফাইল চায়, কিন্তু `check_journal_conformance`, `write_render_report`, ও `cmd_export_docx` সাপ্লিমেন্টকেও মূল টেক্সটের সাথে মিশিয়ে শব্দ গণনা ও DOCX-এ ঢোকাত (এবং `f5812d9`-এর আগে `write_render_report`-এ সাপ্লিমেন্টের `##` হেডিং PDF-এ না থাকায় C94 স্থায়ীভাবে ব্যর্থ হতো)।
- **রিপ্রোডাকশন:** `manuscript/supplementary_material.md` যোগ করলে ৫০০ অতিরিক্ত শব্দ C73-এ ব্লক করত এবং `manuscript.docx`-এ ঢুকে পড়ত।
- **মূল কারণ:** মূল পাণ্ডুলিপি বনাম সাপ্লিমেন্ট ফাইল আলাদা করার কোনো সাধারণ হেল্পার ছিল না; `supp|appendix` সাবস্ট্রিং `02_supply_methods.md`-কেও ভুল করে ধরত।
- **তীব্রতা:** `CRITICAL` (P0)
- **সমাধান:** শব্দ-সীমাবদ্ধ `SUPP_NAME_RE` + `main_manuscript_text(root)` (যা `strip_code(body_without_references(...))` প্রয়োগ করে) তৈরি করে C73, `write_render_report` ও `cmd_export_docx` তিন জায়গাতেই ব্যবহার করা হয়েছে।
- **রিগ্রেশন টেস্ট:** `test_supplement_excluded_from_c73_and_render_report_while_comments_and_refs_stripped`, `test_export_docx_draft_marks_failed_audit_and_excludes_supplement`।
- **অবস্থা:** **FIXED** (`3be5c28`, সম্পূর্ণকৃত `f5812d9`)।

#### `F-005` — `GUIDELINE_RE` (C70) `STARD 2015` ও ৯৬টি ডিসিপ্লিনের ৫০টিকে ব্লক করত (Catch-22 #5)
- **আক্রান্ত ফাইল:** `bin/rosstages.py:706-713`, `core/GUIDELINES.csv:9`
- **প্রমাণ:** `core/GUIDELINES.csv`-এ থাকা `STARD 2015` এবং `core/DISCIPLINES.csv`-এর ৫০টি ডিসিপ্লিনের গাইডলাইন (`COREQ`, `CLAIM`, `FAIR`, `ACL Responsible NLP`, `AEA`, `no single reporting guideline` ইত্যাদি) `GUIDELINE_RE`-তে ছিল না। এছাড়া `ARRIVE 2.0`-এর `supersedes` কলাম ফাঁকা থাকায় `ARRIVE 2010` ব্লক হতো না।
- **রিপ্রোডাকশন:** `Guideline: STARD 2015` বা `Guideline: FAIR` দিয়ে `check_reporting_checklist` ব্যর্থ হতো।
- **তীব্রতা:** `CRITICAL` (P0)
- **সমাধান:** কেস-সেন্সিটিভ শব্দ-সীমাবদ্ধ অ্যাক্রোনিম (যাতে সাধারণ ইংরেজি শব্দ যেমন `claim`, `record`, `gather`, `fair`, `mustard` ফলস-পজিটিভ না হয়) + স্পষ্ট বহু-শব্দের স্ট্যান্ডার্ড ফ্রেজ যোগ করা হয়েছে, এবং `core/GUIDELINES.csv`-এ `ARRIVE 2010;ARRIVE 1.0` যোগ করা হয়েছে।
- **রিগ্রেশন টেস্ট:** `test_guideline_regex_accepts_stard_and_rejects_common_english_words`, `test_reporting_checklist_accepts_all_discipline_standards_and_blocks_arrive_2010`।
- **অবস্থা:** **FIXED** (`3be5c28`, শক্তিশালীকৃত `f5812d9`)।

#### `F-006` — `TRAIN_RE` snake_case লোকেটরে কাজ না করায় C40 (ট্রেনিং মেট্রিক লিক) বাইপাস হতো
- **আক্রান্ত ফাইল:** `bin/rosbase.py:45`, `bin/rosstages.py` (`check_metric_split`)
- **প্রমাণ:** `r"\btrain(ing)?\b(?!ed)"` রেজেক্সে `_` একটি word character হওয়ায় `$.train_r2` বা `training_rmse`-এ `\b` মিলত না; তাছাড়া `.99` (লিডিং ডট) সংখ্যাও `check_metric_split` ধরত না।
- **রিপ্রোডাকশন:** `NUMBER_PROVENANCE.csv`-এ `locator=$.train_r2`, `value=.99` দিয়ে `check_metric_split` PASS দেখাত!
- **তীব্রতা:** `CRITICAL` (P0)
- **সমাধান:** `TRAIN_RE = re.compile(r"(?<![a-z])train(ing)?(?![a-z])", re.I)` এবং `LEADING_DOT_RE` যোগ করা হয়েছে।
- **রিগ্রেশন টেস্ট:** `test_metric_split_catches_leading_dot_training_metric`।
- **অবস্থা:** **FIXED** (`3be5c28`)।

#### `F-007` — `roschecks.check_recompute` (`tol=0` falsy বাগ) ও `q1-verify/SKILL.md` কলাম গরমিল
- **আক্রান্ত ফাইল:** `bin/roschecks.py:708-711`, `skills/q1-verify/SKILL.md:40-41`
- **প্রমাণ:** `to_float(r.get("abs_tolerance")) or 1e-6` কোডে `0.0` falsy হওয়ায় শূন্য টলারেন্স নীরবে `1e-6`/`1e-3`-এ বদলে যেত; এবং `q1-verify/SKILL.md` টেমপ্লেটে `"atol","rtol"` লেখা থাকায় `RECOMPUTATION_AUDIT.csv` ওভাররাইট হলে কাস্টম টলারেন্স অকার্যকর হয়ে যেত।
- **রিপ্রোডাকশন:** `primary=1.0, independent=1.0005, abs_tolerance=0, rel_tolerance=0` দিলে `check_recompute().ok == True` আসত!
- **তীব্রতা:** `CRITICAL` (P0)
- **সমাধান:** `is None` চেক ব্যবহার করা হয়েছে এবং `skills/q1-verify/SKILL.md` টেমপ্লেটে সঠিক `abs_tolerance`, `rel_tolerance` কলাম নাম দেওয়া হয়েছে।
- **রিগ্রেশন টেস্ট:** `test_recompute_zero_tolerance_is_strictly_enforced`।
- **অবস্থা:** **FIXED** (`3be5c28`, `f5812d9`)।

#### `F-008` — `rosqa.py` ডুপ্লিকেট `QUOTED` ভ্যারিয়েবল ওভাররাইট + BOM ফলস ইনজেকশন + `Path("results")` ও সাইলেন্ট `except` বাইপাস
- **আক্রান্ত ফাইল:** `bin/rosqa.py:296-323, 568-595`
- **প্রমাণ:** লাইন ৫৬৮-এ `QUOTED` (২০+ অক্ষর) দ্বিতীয়বার সংজ্ঞায়িত হওয়ায় `check_style`-এর শর্ট-কোট স্ট্রিপিং ভেঙে যেত; UTF-8 BOM (`\ufeff`) বৈধ ফাইলকে prompt injection হিসেবে ব্লক করত; `Path("results") / "m.json"` C64 এড়িয়ে যেত; `except:\n\n # comment\n pass` ও `pass # ignore` E101 এড়িয়ে যেত।
- **তীব্রতা:** `CRITICAL` (P0)
- **সমাধান:** দ্বিতীয়টি `LONG_QUOTED` নামে রিনেম, লিডিং একক BOM স্ট্রিপ, `WRITES_RESULTS`-এ `Path("results")` যোগ, `_r_code()` দিয়ে কমেন্ট বাদ দিয়ে `nxt_stmt` ও বর্ধিত `return` ভ্যারিয়েন্ট যাচাই।
- **রিগ্রেশন টেস্ট:** `test_quoted_stock_words_do_not_trigger_style_block_and_participant_quotes_still_work`, `test_leading_utf8_bom_not_flagged_but_midtext_zw_blocked`, `test_check_code_catches_pathlib_results_hex_comment_and_blank_except`।
- **অবস্থা:** **FIXED** (`3be5c28`, `f5812d9`)।

#### `F-009` — `rosrefs.bib_fields` URL-এ `=` থাকলে BibTeX ফিল্ড হাইজ্যাক + ব্যাকস্ল্যাশ/ব্রেস বাগ
- **আক্রান্ত ফাইল:** `bin/rosrefs.py:61-106`
- **প্রমাণ:** পুরোনো রেজেক্স পার্সার `url = {https://example.com?doi=10.9999/fake}`-এর ভেতরের `doi=`-কে আসল DOI হিসেবে ধরত; পরবর্তীতে ট্রেইলিং `\\"` এবং `"The {"Q"} Study"` পরবর্তী `doi` ফিল্ড গিলে ফেলত।
- **তীব্রতা:** `CRITICAL` (P0)
- **সমাধান:** ব্রেস-ডেপথ ও ব্যাকস্ল্যাশ-প্যারিটি সচেতন প্রিকম্পাইল্ড স্ক্যানার (`_FIELD_RE`, `_BARE_RE`) এবং কেস-ইনসেন্সিটিভ `first_author` (`\s+and\s+`)।
- **রিগ্রেশন টেস্ট:** `test_bib_fields_ignores_equals_inside_urls_and_parses_uppercase_and`।
- **অবস্থা:** **FIXED** (`3be5c28`, `f5812d9`)।

#### `F-010` — পাথ ট্রাভার্সাল ও স্কিম বাইপাস (`download_filename`, `download_dataset`, `cmd_flowchart`, `cmd_hash`, `cmd_init --domain`, `provenance`/`cleaning`, `rosaccess`)
- **আক্রান্ত ফাইল:** `bin/rosauto.py:300-329`, `bin/rosctl.py:90-97, 1392-1435, 1499-1508`, `bin/rosstudio.py:1265`, `bin/roschecks.py`, `bin/rosaccess.py:69-98`
- **প্রমাণ:** `?format=../../evil` বা `--id ../escape` বা `--domain ../bin` বা `--out ../escape.svg` বা প্রজেক্টের বাইরের CSV ফাইল (প্রভিন্যান্সে) বা `file://` URL এবং শ্যাডো-লাইব্রেরি রিডাইরেক্ট (`sci-hub.se`) অনুমোদিত হচ্ছিল।
- **তীব্রতা:** `CRITICAL` (P0 Security)
- **সমাধান:** সর্বত্র `root.resolve()` কনটেইনমেন্ট চেক, `dataset_id`/`domain` কঠোর হোয়াইটলিস্ট, `fmt` স্যানিটাইজেশন, `_NoBlockedRedirect` + কেবল `http/https` স্কিম অনুমোদন + `exc.close()`।
- **রিগ্রেশন টেস্ট:** `test_download_filename_and_dataset_block_path_traversal`, `test_flowchart_and_hash_enforce_project_containment`, `test_provenance_and_cleaning_refuse_paths_outside_project`, `test_rosaccess_blocks_shadow_redirects_and_partial_pdf_source`, `test_studio_tier_b_create_stale_cache_isolation_and_voided_proposal_status`।
- **অবস্থা:** **FIXED** (`3be5c28`, `f5812d9`)।

#### `F-011` — Windows `.bat`/PowerShell কমান্ড ইনজেকশন + Studio মাল্টি-টোকেন ফ্ল্যাগ ইনজেকশন (`shlex.split` পার্সার ডিফারেনশিয়াল)
- **আক্রান্ত ফাইল:** `bin/rosstudio.py:118, 124, 376-408, 562-595, 864-876`
- **প্রমাণ:** (১) Windows `.bat`-এ `&`, `|`, `%PATH%` এবং PowerShell 5.1-এ Unicode কার্লি কোট (`’`, `‘`) কমান্ড ইনজেকশন ও BOM-ছাড়া UTF-8 মোজিবাক ঘটাত; (২) `validate()` `shlex.split` করলেও `add-ref`/`fetch-text` `str.split()` করায় `"10.1234/a --key evil"` ফ্ল্যাগ ইনজেক্ট করতে পারত।
- **তীব্রতা:** `CRITICAL` (P0 Security)
- **সমাধান:** UTF-8 BOM (`utf-8-sig`) `.ps1` স্ক্রিপ্ট, `-Encoding UTF8`, `_ps_quote()`-এ সব ৫টি PowerShell সিঙ্গল-কোট (`'`, `‘`, `’`, `‚`, `‛`) এস্কেপ, `.bat`-এ `%%` এস্কেপ, এবং `ACTIONS`-এ `shlex.split()` প্যারিটি।
- **রিগ্রেশন টেস্ট:** `test_validate_rejects_multitoken_flag_injection`, `test_windows_terminal_and_agent_scripts_quote_metacharacters_and_curly_quotes_safely`।
- **অবস্থা:** **FIXED** (`3be5c28`, `f5812d9`)।

---

### খ. HIGH ও P1 ফাইন্ডিংস (সংক্ষিপ্তসার টেবিল; বিস্তারিত ডোমেইন/সিকিউরিটি/সততা রিপোর্টে)

| ID | কম্পোনেন্ট | সমস্যা ও প্রমাণ | তীব্রতা | অবস্থা |
|---|---|---|---|---|
| `F-012` | `bin/rosstats.py` | `df1 <= 0` বা `df2 <= 0`-এ ক্র্যাশ (`ValueError`) বা ভুল p-value (`chi2(-1)=0.05025`, `F(0,10)=1.0`) | `HIGH` | **FIXED** (`3be5c28`) |
| `F-013` | `bin/rosrender.py` | ট্রাংকেটেড PGM EOF-এ অনন্ত লুপ (`read_pgm`), `maxval<=0` গ্রহণ, নতুন `DRAFT:` ব্যানার মিস | `HIGH` | **FIXED** (`3be5c28`, `f5812d9`) |
| `F-014` | `bin/rosfig.py` | JPEG `0xFF` ফিল-বাইট ও করাপ্ট TIFF হেডারে ক্র্যাশ (`struct.error`) | `HIGH` | **FIXED** (`3be5c28`) |
| `F-015` | `bin/roschecks.py` | `check_injection` কেবল `literature/` স্ক্যান করত; `submission/guide/`, `exemplars/`, `review/` বাদ ছিল (এবং পরে `PACKET_*.md` সেলফ-লুপ ও Windows-1252 ক্র্যাশ ফিক্স) | `HIGH` | **FIXED** (`3be5c28`, `f5812d9`) |
| `F-016` | `bin/rosstages.py` | রিভিউয়ার স্বাধীনতা চেক (C47/C68) `claude-3.5-sonnet` বনাম `claude-3-5-sonnet` বা ভার্সন/ব্র্যাকেট দিলে বাইপাস হতো; `purpose` শুধু `draft|writ` খুঁজত | `HIGH` | **FIXED** (`3be5c28`, `f5812d9`) |
| `F-017` | `bin/rosctl.py` | `export-docx --draft` ব্যর্থ `final_audit`-এ আনমার্কড `manuscript.docx` লিখত | `HIGH` | **FIXED** (`3be5c28`) |
| `F-018` | `bin/rosreq.py` | `credit_problems()` ফাঁকা বা নন-CRediT প্রোজ সেকশন পাস করত; `save_page()` বিদ্যমান `.txt` সাইডকার ওভাররাইট করত | `HIGH` | **FIXED** (`3be5c28`, `f5812d9`) |
| `F-019` | `templates/project/.claude/settings.json` + `bin/rosbase.py` | ৮টি নতুন ক্রিটিক্যাল ফাইল/কমান্ড deny লিস্টে ছিল না, `Write(...)` টুল ব্লক ছিল না, এবং `CLAUDE_REQUIRED_DENY` সিঙ্ক ছিল না | `HIGH` | **FIXED** (`3be5c28`, `f5812d9`) |
| `F-020` | `bin/rosapps.py` + `bin/rosstudio.py` + `studio.js` | `JobManager` লক রেস ও ৪০০০ লাইনের পর কার্সর হারানো, `Studio._stale` প্রজেক্ট-বদলে না মোছা, `overview`/`approvals`-এ বাতিল `proposal_approval` ভুলভাবে `approved=True`, Tier B ডিসিপ্লিন Studio থেকে তৈরি না হওয়া, নন-অ্যাটমিক ফাইল রাইট, `Content-Length` নেগেটিভ/নন-ইন্ট ক্র্যাশ, Studio CSP-তে `'unsafe-inline'` | `HIGH` | **FIXED** (`3be5c28`, `f5812d9`) |
| `F-021` | `domains/agriculture/*` | Clarivate ১৮ নভেম্বর ২০২৫-এ WoS থেকে ডিলিস্টেড *STOTEN* তালিকায় ছিল; GAEZ v4/WaPOR v2/MODIS Data Pool মেয়াদোত্তীর্ণ; স্বাস্থ্য-ভিত্তিক CHEERS 2022 ভুলভাবে কৃষিতে; ফোল্ড-ভিত্তিক Wilcoxon পরিসংখ্যানগতভাবে ত্রুটিপূর্ণ (Nadeau–Bengio লঙ্ঘন); OpenAlex জার্নাল নাম অমিল | `HIGH` | **FIXED** (`3be5c28`, `f5812d9`) |
| `F-022` | `domains/software-engineering/*` | ফাজিং ট্রায়াল নির্দেশনা Klees et al. (2018 ACM CCS)-এর `≥30` রান মানদণ্ডের অভাব; BigCloneBench/Stack Exchange Jul-2024/SWE-bench কনট্যামিনেশন সতর্কতা অনুপস্থিত | `HIGH` | **FIXED** (`3be5c28`) |
| `F-023` | `bin/rosmanu.py` | `ai_declaration()` `model_version` বাদ দিত, Taylor & Francis প্রথম-খসড়া নিষেধাজ্ঞা ও MDPI দ্বৈত-ডিসক্লোজার সতর্কতা ছিল না | `HIGH` | **FIXED** (`3be5c28`) |
| `F-024` | `templates/` ও `skills/` ও `docs/` | টেমপ্লেট `manuscript.md`-এ `'the owner'` (নিজেই C111 ব্লক করে), `PROTOCOL.md`-এ `Pre-registered` (C110 ট্র্যাপ), `skills/q1-literature` ও `02_literature.md` C63 বিরোধী নির্দেশনা, `08_manuscript.md` ও `q1-write` ভুল ফ্ল্যাগ/পাথ, `CITATION.cff` ও `README.md` পুরোনো ভার্সন/সংখ্যা | `HIGH` | **FIXED** (`3be5c28`, `f5812d9`) |
| `F-025` | `packaging/q1studio.spec` | `__pycache__` ও `.pyc`/`.pyo` ফাইল রিলিজ বান্ডেলে ঢুকে পড়ত | `MEDIUM` | **FIXED** (`3be5c28`, `f5812d9`) |
| `F-026` | `bin/rosknow.py`, `rospacket.py`, `rosloop.py`, `core/CONTROLS.csv` | অফ-বাই-ওয়ান কন্ট্রোল ট্যাগ (`C88/C89/C90`, `C97`, `C104`), ডিলিটের পর প্রপোজাল আইডি কলিশন (`K0002`), এবং `CONTROLS.csv`/`ERROR_CONTROL_MATRIX.md` অমিল | `MEDIUM` | **FIXED** (`3be5c28`) |

### গ. OPEN / ARCHITECTURAL ফাইন্ডিংস (P2/P3 রোডম্যাপভুক্ত — সচেতনভাবে কোড না বদলে নথিভুক্ত)

| ID | কম্পোনেন্ট | সমস্যা ও প্রমাণ | তীব্রতা | সুপারিশ ও রোডম্যাপ |
|---|---|---|---|---|
| `F-027` | `ledgers/STAGE_MANIFEST.jsonl` | আনকীড (unkeyed) স্থানীয় SHA-256 চেইন; মালিকের শেল অ্যাক্সেস পাওয়া ম্যালিশিয়াস প্রসেস স্টেট ও ম্যানিফেস্ট উভয়ই পুনর্লিখন করতে পারে (`test_adversarial.py:164` `@expectedFailure`) | `HIGH (Structural)` | ঐচ্ছিক গিট-সাইনড ট্যাগ বা এক্সটার্নাল HMAC/RFC-3161 টাইমস্ট্যাম্প অ্যাঙ্কর (P2) |
| `F-028` | `core/DISCIPLINES.csv` | ৯৬টির মধ্যে ২৪টি সোর্স URL HTTP 403 দেয় (Tier-A `software-engineering`-এর `dl.acm.org` সহ); বন্ধ ডেটাবেস (`Current Index to Statistics`, `CAB Direct`, `Open Power System Data`) এবং বিবলিওগ্রাফিক ডেটাবেসে ডেটা-পোর্টাল মিশ্রিত | `MEDIUM` | URL/ডেটাবেস কিউরেশন অডিট ও `databases` বনাম `data_portals` কলাম বিভাজন (P2) |
| `F-029` | `core/GUIDELINES.csv:6` | `STROBE 2004;STROBE 2005` ঐতিহাসিকভাবে অশুদ্ধ (STROBE মূলত অক্টোবর ২০০৭-এ প্রকাশিত); তবে `test_journal_requirements.py:216` এটি অ্যাসার্ট করায় সরাসরি মুছে না দিয়ে রোডম্যাপে রাখা হয়েছে | `LOW` | টেস্টসহ `STROBE 2007` সঠিক তথ্য আপডেট (P3) |
| `F-030` | `.github/workflows/ci.yml` ও `release.yml` | Windows-এ পূর্ণ `unittest` রান হয় না; `release.yml` টেস্ট ছাড়াই আর্টিফ্যাক্ট পাবলিশ করে এবং `apps/**`/`bin/rosstudio.py` পরিবর্তনে ট্রিগার হয় না; মিউটেশন টেস্টিং CI-তে নেই | `HIGH (Release Eng)` | CI ম্যাট্রিক্সে Windows ফুল টেস্ট, `release.yml`-এ প্রি-রিলিজ গেট ও নাইটলি মিউটেশন রান (P2) |
| `F-031` | `tests/mutation/mutants.py` | ৪৭৭ মিউট্যান্ট ১৭টি ফেজে থাকলেও `v1.0–v1.4`, `p14`, `v3.1-a`, `v3.1-b`, ও `v3.2 desktop` (`rosdesktop.py`) কভারেজ ০ | `MEDIUM` | মিসিং ফেজগুলোতে মিউট্যান্ট ও নতুন ৩২টি হার্ডেনিং টেস্টে মিউট্যান্ট যোগ (P2) |
| `F-032` | `apps/studio/studio.js` + `rosstudio.py` | ব্রাউজার-ভিত্তিক E2E UI টেস্ট (Playwright) ও macOS/Windows/Linux ডেস্কটপ স্মোক টেস্ট অনুপস্থিত; ৩.৭ জিবি প্রজেক্টে `stale_stages()` ~৪ সেকেন্ড নেয় | `MEDIUM` | ইনক্রিমেন্টাল mtime+size ক্যাশিং ও CI Playwright স্মোক টেস্ট (P2/P3) |
| `F-033` | `bin/rosctl.py` (২,১৭০+ LOC) ও `bin/rosstages.py` (১,৩২০+ LOC) | মনোলিথিক ফাইল সাইজ ও স্টার-ইমপোর্ট (`from rosstages import *`) নেমস্পেস কাপলিং বাড়ায় | `MEDIUM` | ধাপে ধাপে সাবমডিউল বিভাজন ও স্পষ্ট ইমপোর্ট (P3) |
| `F-034` | `install.sh` / `install.ps1` | পিনড চেকসাম/রিলিজ সিগনেচার ভেরিফিকেশন ছাড়া `curl \| bash` বা `git clone` প্যাটার্ন | `MEDIUM` | SHA-256 রিলিজ ম্যানিফেস্ট ও Cosign/Sigstore যাচাই (P2) |
| `F-035` | `rosaccess.py` ও `rosrefs.py` | পেপার রেট্রাকশন চেক কেবল OpenAlex-এর ওপর নির্ভরশীল; Retraction Watch (Crossref Labs) ডেটাসেট ও PubPeer/PubMed XML ইন্টিগ্রেশন নেই | `MEDIUM` | Crossref `update-to` / Retraction Watch ওপেন CSV যোগ করা (P2) |
| `F-036` | স্ট্যাটিস্টিক্যাল ভ্যালিডেশন (`roschecks.py`, `rosstats.py`) | স্ট্যাট-চেকার শুধু APA ফরম্যাট (`t(df)=..., p=...`) পড়ে; নন-প্যারামেট্রিক টেস্ট (`U`, `W`, `H`), বেইজিয়ান ফ্যাক্টর (`BF`), বা কোড-স্তরের কনফাউন্ডার/মডেল অ্যাসাম্পশন যাচাই সীমিত | `MEDIUM` | `U`/`H`/`chi2` বর্ধিত পার্সার + ডায়াগনস্টিক রিপোর্ট স্কিমা (P3) |
| `F-037` | `domains/` কভারেজ | ৯৬টি ডিসিপ্লিনের মধ্যে কেবল ২টি Tier A (ডিপ প্যাক); বাকি ৯৪টি Tier B স্কেলিটন | `LOW/Strategic` | কমিউনিটি-ভেরিফায়েড Tier-A প্রমোশন রুব্রিক ও CI সোর্স-DOI গেট (P3) |
| `F-038` | ল্যাঙ্গুয়েজ ও কনটেন্ট চেক (`rosqa.py`) | বাংলা/অ-ইংরেজি অঙ্ক বা শব্দে লেখা সংখ্যা ("twenty percent") প্যাটার্ন-বেজড `check_numbers` এড়িয়ে যেতে পারে (সৎভাবে README-তে উল্লিখিত) | `LOW (Inherent)` | মানব রিভিউ (`H10`, `H28`) বাধ্যতামূলক রাখা |
| `F-039` | `tests/test_e2e.py` | ৬টি ইনহেরিটেড `TestEndToEnd` স্টাব একাধিক টেস্ট মডিউলে পুনরায় রান হয় (মোট টেস্ট সংখ্যা ৬ বেশি দেখায়) | `LOW` | মিক্সিন বেস ক্লাসে রূপান্তর যাতে ডুপ্লিকেট ডিসকভারি না হয় (P3) |
| `F-040` | `bin/roschecks.py` (`check_manuscript_structure`) | লাইন ৪১২ এখনো `"pre-registered hypothesis"` বার্তা প্রিন্ট করে (যদিও C110 প্রজেক্ট-ফ্রোজেন প্রোটোকলকে `specified and frozen` বলতে বলে) | `LOW` | বার্তাটি `"protocol hypothesis"`-এ হালনাগাদ (P3; একটি বিদ্যমান টেস্ট অ্যাসার্শন মিলিয়ে) |

---

## ৪. সার্বিক মূল্যায়ন

এই হার্ডেনিংয়ের পর **Q1 Research OS** বাস্তব গবেষণায় ব্যবহারের ক্ষেত্রে পূর্বের তুলনায় বহুগুণ নির্ভরযোগ্য: ৫টি মূল অচলাবস্থা (Catch-22) সম্পূর্ণ দূর হয়েছে, পাথ/শেল/ফ্ল্যাগ/প্রম্পট ইনজেকশনের কার্যকর পথগুলো বন্ধ হয়েছে, পরিসংখ্যান ও BibTeX পার্সিং গাণিতিক ও ব্যাকরণগতভাবে শক্তিশালী হয়েছে, এবং কোনো মানব অনুমোদন বা বৈজ্ঞানিক সততা কন্ট্রোল দুর্বল করা হয়নি।
