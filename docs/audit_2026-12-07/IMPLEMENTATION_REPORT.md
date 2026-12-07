# বাস্তবায়ন প্রতিবেদন (IMPLEMENTATION REPORT)

- **ব্রাঞ্চ:** `audit/v3.2-comprehensive-hardening` (`main` @ `b2e6146` সম্পূর্ণ অক্ষত)
- **কমিট ১ (`3be5c28`):** `fix(audit): harden gates, security, studio, domain packs, and docs parity` (৫৩ ফাইল, `+1,001 / -255`)
- **কমিট ২ (`f5812d9`):** `fix(review): close all 31 findings from independent adversarial code review` (২২ ফাইল, `+470 / -162`)
- **মোট সমন্বিত ডিফ (`main..f5812d9`):** **৫৩টি ফাইল পরিবর্তিত/যুক্ত (`+1,363` লাইন যোগ, `-309` লাইন বিয়োগ)**; কোনো রিমোট পুশ করা হয়নি এবং `pilot-cv-transfer/` বা প্যারেন্ট ওয়ার্কস্পেসের কোনো ফাইল স্পর্শ করা হয়নি।

---

## ১. কোর গেট, পরিসংখ্যান ও যাচাইকারক মডিউল (`bin/`)

| ফাইল | পরিবর্তনের সারসংক্ষেপ ও কারণ |
|---|---|
| `bin/rosstats.py` | `r, t, f, chi2`-এ `df1 <= 0` এবং `f`-এ `df2 <= 0` হলে `None` রিটার্ন; `ValueError` ক্র্যাশ ও ভুল p-value বন্ধ। |
| `bin/rosrender.py` | `read_pgm` EOF অনন্ত লুপ, ট্রাংকেটেড কমেন্ট/পিক্সেল ও `maxval <= 0` বা `> 255`-এ `ValueError`; `TEXT_PROBLEMS`-এ নতুন সব `DRAFT:` ব্যানার (`final audit`, `exported with --draft`, `not for submission`) যুক্ত। |
| `bin/rosrefs.py` | প্রিকম্পাইল্ড রেজেক্স (`_FIELD_RE`, `_BARE_RE`), ব্রেস-ডেপথ ও ব্যাকস্ল্যাশ-প্যারিটি সচেতন `bib_fields` পার্সার (URL `=` হাইজ্যাক, `\\"` ও `"The {\"Q\"} Study"` ফিক্স); `first_author`-এ কেস-ইনসেন্সিটিভ `\s+and\s+`। |
| `bin/rosfig.py` | JPEG `0xFF` ফিল-বাইট ও সেগমেন্ট-দৈর্ঘ্য যাচাই; `_tiff` স্ট্রাকট বাউন্ডস ও `struct.error` হ্যান্ডলিং। |
| `bin/rosqa.py` | ডুপ্লিকেট `QUOTED` → `LONG_QUOTED` রিনেম (`check_style` পুনরুদ্ধার ও মিউট্যান্ট `v1.6 M27` রক্ষা); একক লিডিং UTF-8 BOM (`\ufeff`) স্ট্রিপ; `WRITES_RESULTS`-এ `Path("results")`; `.py/.r/.jl`-এ `_r_code()` কমেন্ট-স্ট্রিপ; সাইলেন্ট `except` ফাঁকা লাইন/কমেন্ট/সব `return` ভ্যারিয়েন্ট শনাক্তকরণ। |
| `bin/rosbase.py` | `TRAIN_RE` `(?<![a-z])train(ing)?(?![a-z])` (snake_case লোকেটর ফিক্স); `CLAUDE_REQUIRED_DENY` সম্প্রসারিত করে সব ক্রিটিক্যাল `Edit`, `Write` ও `Bash` ডিনাই রুল এনফোর্স। |
| `bin/roschecks.py` | `resolve_locator` JSON `ValueError` গার্ড; `_check_provenance_row` ও `check_cleaning_log`-এ `root.resolve()` কনটেইনমেন্ট; `check_injection` ৪টি ফোল্ডার স্ক্যান + `review/PACKET_*.md` বাদ + `errors="replace"` + `.as_posix()`; `check_recompute` `tol=0` falsy বাগ ফিক্স; `REVIEW_.md` নাল-ম্যাচ গার্ড; `AI_HEADING_RE` + `AI_ACK_BODY_RE` + `strip_code` + `_ai_declaration_body()` (Catch-22 #1, ফলস-নেগেটিভ লুপহোল ছাড়া); `analysis_inputs()`-এ `manuscript/flowchart.json` হ্যাশ যুক্ত। |
| `bin/rosstages.py` | `presentation_fingerprint`-এ `OS_METADATA_FILES`/`.gitkeep` ফিল্টার; `SUPP_NAME_RE` + `main_manuscript_text()` (Catch-22 #4: C73 ও `write_render_report` উভয়ই সাপ্লিমেন্ট বাদ দিয়ে `strip_code(body_without_references(...))` ব্যবহার করে); `_is_rosmanu_flowchart()` দিয়ে কেবল `OUTPUT_MANIFEST`-প্রমাণিত SVG-তেই JSON স্পেক অনুমোদন + SVG রঙ/ফন্ট C92 যাচাই (Catch-22 #2 + CRITICAL-1 ফিক্স); কেস-সেন্সিটিভ শব্দ-সীমাবদ্ধ `GUIDELINE_RE` (Catch-22 #5 + HIGH-6 ফিক্স); `LEADING_DOT_RE` C40 ফিক্স; `_norm_model` ও `_model_keys` (ব্র্যাকেট/ভার্সন/বর্ধিত পারপাস)। |
| `bin/rosjournal.py` | `check_presentation` (C93)-এ ম্যানিফেস্ট-ভিত্তিক ভেক্টর+রাস্টার পেয়ার সাপোর্ট ও ক্রস-প্ল্যাটফর্ম পাথ স্প্লিট (Catch-22 #3 + MEDIUM-12 ফিক্স)। |
| `bin/rosmanu.py` | `flowchart_svg()` Okabe-Ito/Tol রঙ + পিওর গ্রে + কনফিগারেবল `width_mm` (ডিফল্ট ১৯০ মিমি); `load_flow_spec()` লেন/প্রস্থ ভ্যালিডেশন; CLI `draw` ঐচ্ছিক `WIDTH_MM`; `ai_declaration()`-এ `model_version`, ডেড কোড অপসারণ ও Taylor & Francis / MDPI / Elsevier নীতিমালা সতর্কতা। |
| `bin/rosctl.py` | `cmd_init` `--domain` ট্রাভার্সাল ব্লক; `cmd_ack_injection` `root.resolve()` + `.as_posix()`; `cmd_flowchart` পাথ নরমালাইজেশন, `.svg`/নন-`.ros` যাচাই, জার্নাল প্রোফাইল সর্বোচ্চ প্রস্থ অটো-পিক ও `FIGURE_MANIFEST.csv` অটো-নিবন্ধন; `cmd_brain` resume-এ `agent_env()`; `cmd_hash` প্রজেক্ট কনটেইনমেন্ট ও `root.resolve()`; `cmd_export_docx` `supplement_files()` ব্যবহার ও `--draft`/ব্যর্থ `final_audit`-এ সর্বদা মার্কড `manuscript_DRAFT.docx`; `hermes_routes` করাপ্ট JSON স্কিপ। |
| `bin/rosaccess.py` | `_is_http()` (`http`/`https` কেবল), `_NoBlockedRedirect` শ্যাডো-রিডাইরেক্ট ব্লক, `exc.close()` রিসোর্স-লিক ফিক্স; আংশিক `<1500` শব্দের PDF-এ `SOURCE:` অস্তিত্বহীন লোকাল পাথের বদলে `redact(url)`। |
| `bin/rosreq.py` | `credit_problems()` ফাঁকা ও অ-স্ট্রাকচার্ড প্রোজ ব্লক (C108); `save_page()` বিদ্যমান `.txt` সাইডকার ওভাররাইট রোধ। |
| `bin/rosauto.py` | `download_filename` ফরম্যাট স্যানিটাইজেশন; `download_dataset` `dataset_id` হোয়াইটলিস্ট, `root.resolve()` কনটেইনমেন্ট ও `.as_posix()`। |
| `bin/rosknow.py`, `rospacket.py`, `rosloop.py` | অফ-বাই-ওয়ান কন্ট্রোল ট্যাগ (`C88–C90`, `C97`, `C104`) ঠিক করা; `propose_knowledge` `max(nums)+1` আইডি কলিশন ফিক্স। |

---

## ২. Research Studio, লোকাল সার্ভার ও প্যাকেজিং (`bin/rosapps.py`, `bin/rosstudio.py`, `apps/`, `packaging/`)

| ফাইল | পরিবর্তনের সারসংক্ষেপ ও কারণ |
|---|---|
| `bin/rosapps.py` | `save_bundle` ও `write_triage`-এ অ্যাটমিক টেম্প+`os.replace` ও ত্রুটিতে `.tmp` ক্লিনআপ; Studio-তে `script-src 'self'` CSP; নেগেটিভ/অবৈধ `Content-Length`-এ HTTP 400; কেস-ইনসেন্সিটিভ `Content-Type`। |
| `bin/rosstudio.py` | `cite-number` হিন্ট ফিক্স; `domain-init` `no_project` অপসারণ; `MULTI_TOKEN_FIELDS` `-flag` রিজেকশন ও `add-ref`/`fetch-text`-এ `shlex.split()` প্যারিটি; `JobManager` লকড `busy()`, `try...finally` `_pump`, মনোটনিক `offset`/`next_since`, নিরাপদ `stop()`; ইউনিক `.tmp` + ত্রুটিতে ক্লিনআপ; Windows PowerShell `.ps1` `utf-8-sig` + `-Encoding UTF8` + ৫-কোট `_ps_quote()` + `.bat` `%%` এস্কেপ; রুট-কীড `_stale` ক্যাশ; `overview` ও `approvals`-এ `check_proposal_lock`; `--domain` ট্রাভার্সাল ব্লক ও সব ৯৬ ডিসিপ্লিন সাপোর্ট। |
| `apps/studio/studio.js` | `next_since` কার্সর, `DONE` রিপোর্ট বাটন লেবেল, `/api/agents/run`-এ `stageSel.value`, প্রজেক্ট ওপেন/ক্রিয়েটে `refreshOverview(true)`, Hermes Save বাটন `await`-এর আগেই ডিজেবল (ত্রুটিতে পুনরায় সক্রিয়)। |
| `packaging/q1studio.spec` | `a.datas` থেকে `d[0]` ও `d[1]`-এর `__pycache__`, `.pyc`, `.pyo` বাদ। |

---

## ৩. কোর মেটাডেটা, ডোমেইন প্যাক, টেমপ্লেট, স্কিল ও ডকুমেন্টেশন

- **কোর ও পারমিশন:** `core/CONTROLS.csv`, `docs/ERROR_CONTROL_MATRIX.md`, `core/GUIDELINES.csv` (`ARRIVE 2010;ARRIVE 1.0`), `core/CONSTITUTION.md`, `templates/project/.claude/settings.json` (`Write(...)` + ৮টি নতুন ডিনাই রুল)।
- **ডোমেইন প্যাক:** `domains/agriculture/{JOURNALS,DATASETS,REPORTING,METHODS}.md`, `domains/software-engineering/{DATASETS,METHODS}.md`, `domains/_template/DOMAIN.md`।
- **টেমপ্লেট, স্কিল ও ডক্স:** `templates/project/{PROPOSAL.md,manuscript/manuscript.md,protocol/PROTOCOL.md,submission/SUBMISSION_CHECKLIST.md}`, `skills/{q1-literature,q1-verify,q1-review,q1-write}/SKILL.md`, `skills/q1-pipeline/stages/{02_literature,04_data,08_manuscript}.md`, `CITATION.cff`, `README.md`, `docs/{WORKFLOW,GUIDE_BN,PLAYBOOK,PROPOSAL_GUIDE}.md`, `docs/app_blueprint/03_STUDIO_GUIDE.md`।
- **টেস্ট ও মিউটেশন:** নতুন `tests/test_audit_hardening.py` (**৩২টি রিগ্রেশন ও অ্যাডভার্সারিয়াল টেস্ট**, ৫৭৫ লাইন) এবং `tests/mutation/mutants.py`-এ পরিবর্তিত লাইনের সাথে মিউট্যান্ট টার্গেট আপডেট।
