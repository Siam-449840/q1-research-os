# আর্কিটেকচার ও কোড-কোয়ালিটি পর্যালোচনা (ARCHITECTURE REVIEW)

- **অডিট তারিখ:** `2026-12-07`
- **বেসলাইন (`main`):** `b2e6146` → **হার্ডেনড `HEAD`:** `f5812d9`

---

## ১. প্রকৃত সিস্টেম আর্কিটেকচার (সোর্স-কোড যাচাইকৃত)

`q1-research-os` সম্পূর্ণ Python স্ট্যান্ডার্ড লাইব্রেরি-ভিত্তিক (জিরো থার্ড-পার্টি পাইপলাইন ডিপেন্ডেন্সি; ঐচ্ছিক `pandoc`, `pdftoppm`, `soffice`, `pywebview` কেবল এক্সপোর্ট/রেন্ডার/ডেস্কটপ স্তরে)। মোট **২৬টি পাইথন মডিউল (`bin/*.py`, ১১,৭১১ LOC)**, **৮টি ওয়েব অ্যাপ ফাইল (`apps/`, ২,২১৫ LOC)**, এবং **৯টি ডিক্লারেটিভ কোর কনফিগ/রেজিস্ট্রি (`core/`)** মিলে সিস্টেমটি গঠিত।

### মডিউল ডিপেন্ডেন্সি ও এক্সিকিউশন ফ্লো

```mermaid
flowchart TD
    CLI["bin/rosctl.py (48 subcommands, CLI entry)"]
    STAGES["bin/rosstages.py (12 cumulative stage gates)"]
    CHECKS["bin/roschecks.py (numbers, citations, recompute, injection, AI log)"]
    BASE["bin/rosbase.py (constants, CSV/JSON/SHA256 utils, CLAUDE_REQUIRED_DENY)"]
    QA["bin/rosqa.py (language, style, code, schema, injection scanners)"]
    STATS["bin/rosstats.py (p-value recomputation: t, F, chi2, r, z)"]
    REFS["bin/rosrefs.py (BibTeX parser, DOI/Crossref/OpenAlex/PyPI/CRAN)"]
    ACCESS["bin/rosaccess.py (legal OA full-text ladder, shadow-lib blocker)"]
    AUTO["bin/rosauto.py (search, add-ref, fetch, add-data, provenance)"]
    JOURNAL["bin/rosjournal.py (profile, C73 conformance, C93 presentation, pandoc)"]
    REQ["bin/rosreq.py (journal discovery, REQUIREMENTS.csv, CRediT, GUIDELINES)"]
    MANU["bin/rosmanu.py (C109-C119 reader rules, SVG flowchart, AI declaration)"]
    FIG["bin/rosfig.py (PNG/JPG/TIFF/PDF/SVG width, DPI, palette, fonts)"]
    RENDER["bin/rosrender.py (DOCX->PDF->PGM page ink/margin/text check)"]
    PACKET["bin/rospacket.py (review packets, final audit, final report)"]
    LOOP["bin/rosloop.py (Track A/B proposal loop & rounds)"]
    KNOW["bin/rosknow.py (shared pack proposals, accept, rollback)"]
    STUDIO["bin/rosstudio.py (39 actions, 9 human actions, 36 routes, JobManager, 4 brains)"]
    APPS["bin/rosapps.py (127.0.0.1 HTTP server, token/Host/Origin/CSP, Hermes, Maintainer)"]
    DESKTOP["bin/rosdesktop.py (pywebview / browser launcher)"]

    CLI --> STAGES
    CLI --> AUTO
    CLI --> PACKET
    CLI --> KNOW
    CLI --> STUDIO
    CLI --> APPS
    STAGES --> CHECKS
    STAGES --> JOURNAL
    STAGES --> REQ
    STAGES --> MANU
    STAGES --> FIG
    STAGES --> LOOP
    CHECKS --> BASE
    CHECKS --> QA
    CHECKS --> STATS
    CHECKS --> REFS
    AUTO --> ACCESS
    AUTO --> REFS
    JOURNAL --> RENDER
    STUDIO --> APPS
    DESKTOP --> STUDIO
```

---

## ২. ১২-ধাপের কিউমুলেটিভ স্টেট মেশিন ও লেজার প্রোভিন্যান্স

1. **১২টি স্টেজ (`core/STAGES.csv`):** `intake` → `understanding`*(অনুমোদন)* → `literature`*(অনুমোদন)* → *(proposal lock)* → `protocol`*(অনুমোদন)* → `data` → `analysis` → `recompute` → `figures` → `manuscript` → `review`*(অনুমোদন)* → `submission`*(অনুমোদন)* → `revision`।
2. **কিউমুলেটিভ গেট নিয়ম:** `rosctl gate <stage>` কেবল ওই স্টেজ নয়, `intake` থেকে `<stage>` পর্যন্ত সব পূর্ববর্তী স্টেজ পুনঃযাচাই করে। ফলে পরের ধাপে গিয়ে আগের ডেটা, প্রোটোকল বা রেফারেন্স গোপনে বদলানো সম্ভব নয়।
3. **হ্যাশ-চেইনড অডিট লেজার:**
   - `ledgers/STAGE_MANIFEST.jsonl`: প্রতিটি `pass`, `approve`, `proposal-approve`, `change`, `checklist-add/remove`, `retain-run`, `track-set` ইভেন্ট ক্রমিক `seq` + পূর্ববর্তী `prev` হ্যাশ + ইনপুট ফিঙ্গারপ্রিন্টসহ যুক্ত হয়।
   - `ledgers/OUTPUT_MANIFEST.jsonl`: `rosctl run -- <cmd>` দিয়ে তৈরি প্রতিটি ফাইল (`results/`, `manuscript/figures/`, `manuscript/tables/`, `literature/text/`, `ledgers/RECOMPUTATION_AUDIT.csv`) ও তার ইনপুট হ্যাশ (`analysis/*` + আমাদের ফিক্সের পর `manuscript/flowchart.json`) লিপিবদ্ধ করে।
   - `ledgers/RETAINED_RUNS.jsonl`: চূড়ান্ত অনুমোদিত রানগুলোর আলাদা হ্যাশ-চেইন।
4. **স্টেলনেস ও ইমপ্যাক্ট রিসেট:** অনুমোদিত ইনপুট বদলালে `check_approval_integrity` গেট আটকে দেয় এবং `rosctl change <path> --reason "..."` কেবল প্রভাবিত ও পরবর্তী স্টেজগুলো রিসেট করে।

---

## ৩. AI এজেন্ট ইন্টিগ্রেশন ও মাল্টি-ব্রেইন আর্কিটেকচার

- **চারটি সমর্থিত ব্রেইন (`bin/rosstudio.py`):** `claude` (Claude Code), `codex` (Codex CLI), `opencode` (OpenCode), `antigravity` (Antigravity IDE / `agy`)।
- **ইউনিফাইড কনস্টিটিউশন:** `rosctl init` প্রজেক্ট রুটে `AGENTS.md`, `CLAUDE.md`, এবং `GEMINI.md`-এ অভিন্ন `core/CONSTITUTION.md` কপি করে এবং `.claude/skills/`, `.agents/skills/`, `.agent/skills/` তিন জায়গায়ই ৬টি স্কিল (`q1-pipeline`, `q1-proposal`, `q1-literature`, `q1-verify`, `q1-review`, `q1-write`) ইনস্টল করে।
- **কোটা-অবসাদ ও চেকপয়েন্ট রিকভারি:** ব্যাকগ্রাউন্ড CLI রানে (`claude -p`, `codex exec`, `opencode run`) রেট-লিমিট/কোটা এরর ধরলে `.ros/brain_checkpoint.json` অ্যাটমিক রাইটে `paused_quota` হিসেবে সেভ হয় এবং `rosctl brain resume --with <other-brain>` দিয়ে অন্য মডেলের মাধ্যমে কাজ পুনরায় শুরু করা যায়।
- **PATH শিম নিরাপত্তা:** `rosctl_shim_dir()` `~/.cache/q1-research-os/bin/rosctl` তৈরি করে ব্রেইনের PATH-এ আগে বসায় (আমরা `cmd_brain` resume-এও `agent_env()` যোগ করে গ্যাপ বন্ধ করেছি)।
- **মানব অনুমোদন সীমানা (`approval_refusal`):** TTY চেক, এজেন্ট এনভায়রনমেন্ট ভ্যারিয়েবল (`CLAUDECODE`, `AI_AGENT`, `CODEX_SANDBOX`, `GEMINI_CLI`, `ANTIGRAVITY_AGENT`), এবং প্রসেস-ট্রি অ্যানসেস্ট্রি (`claude`, `codex`, `opencode`, `gemini`, `agy`, `antigravity`, `cursor-agent`, `aider`) যাচাই করে AI সেশনে অনুমোদন প্রত্যাখ্যান করে। Studio কখনো সরাসরি অনুমোদন চালায় না—আলাদা ইন্টারঅ্যাক্টিভ টার্মিনাল উইন্ডো খোলে।

---

## ৪. Research Studio, Hermes ও Maintainer আর্কিটেকচার

- **লোকাল সার্ভার (`bin/rosapps.py`):** শুধুমাত্র `127.0.0.1`-এ বাইন্ড করে, প্রতি লঞ্চে র‍্যান্ডম `X-Ros-Token`, `Host` ও `Origin` যাচাই, এবং কঠোর `Content-Security-Policy` (আমাদের হার্ডেনিংয়ে Studio-তে `script-src 'self'` করে `'unsafe-inline'` বাদ দেওয়া হয়েছে)।
- **ডেস্কটপ প্যাকেজিং (`bin/rosdesktop.py` + `packaging/q1studio.spec`):** PyInstaller ও `pywebview` ব্যবহার করে `bin/`-কে ফ্রোজেন বাইটকোড নয় বরং সোর্স হিসেবে বান্ডল করে (আমরা `__pycache__`, `.pyc`, `.pyo` বাদ দিয়েছি)।
- **Hermes ফ্রিকশন ক্যাপচার:** ডিফল্ট অফ (opt-in); লোকাল আউটবক্সে প্রাইভেসি-স্ক্রাবড বান্ডল রাখে, কোনো টেলিমেট্রি বাইরে পাঠায় না।

---

## ৫. চিহ্নিত আর্কিটেকচারাল দুর্বলতা ও আমাদের সংশোধন

| দুর্বলতা | প্রভাব | আমাদের পদক্ষেপ / ভবিষ্যৎ রোডম্যাপ |
|---|---|---|
| **স্টার-ইমপোর্ট কাপলিং (`from rosstages import *`, `from roschecks import *`)** | নেমস্পেস কলিশন ঝুঁকি ও ডিবাগিং জটিলতা (যেমন `_check_figure_script` ইমপোর্ট না হওয়া) | চিহ্নিত ও নথিভুক্ত; ধাপে ধাপে স্পষ্ট ইমপোর্টে রূপান্তর (P3 রোডম্যাপ) |
| **মনোলিথিক মডিউল (`rosctl.py` ২,১৭০+ LOC, `rosstudio.py` ১,৪২০+ LOC, `rosstages.py` ১,৩৩০+ LOC)** | মেন্টেইনেবিলিটি হ্রাস ও পার্শ্বপ্রতিক্রিয়ার ঝুঁকি | নতুন কোড ছোট হেল্পারে রাখা হয়েছে (`main_manuscript_text`, `_is_rosmanu_flowchart`); দীর্ঘমেয়াদি মডুলার স্প্লিট (P3) |
| **সাপ্লিমেন্ট বনাম মূল পাণ্ডুলিপির দ্বৈত লজিক** | C73, C94 (`write_render_report`) ও `export-docx`-এ অসঙ্গতি ও Catch-22 | **FIXED:** একক `supplement_files()` + `main_manuscript_text()` হেল্পারে কেন্দ্রীভূত (`f5812d9`) |
| **রিসোর্স ও থ্রেড কনকারেন্সি (`JobManager`, অ্যাটমিক ফাইল রাইট, `_stale` ক্যাশ)** | লক ছাড়া `busy()` রেস, ৪০০০ লাইনের পর লগ কার্সর বিকৃতি, প্রজেক্ট বদলে পুরোনো `_stale` ডেটা | **FIXED:** `self.lock` + `try...finally` + মনোটনিক `offset`/`next_since` + ইউনিক `.tmp` + রুট-কীড `_stale` ক্যাশ (`3be5c28`, `f5812d9`) |
| **macOS `/var` → `/private/var` সিমলিঙ্ক অসঙ্গতি** | `target.relative_to(root)` ক্র্যাশ (`rosauto.py`, `rosctl.py`) | **FIXED:** সর্বত্র `root.resolve()` ও `.as_posix()` ব্যবহার (`f5812d9`) |
| **বড় প্রজেক্টে স্টেলনেস ফিঙ্গারপ্রিন্টিং লেটেন্সি (~৪ সেকেন্ড / ৩.৭ জিবি)** | Studio UI লোডে বিলম্ব (বর্তমানে ২০ সেকেন্ড ক্যাশে প্রশমিত) | `(mtime_ns, size)` ফাস্ট-পাথ ক্যাশ রোডম্যাপে প্রস্তাবিত (P2) |
