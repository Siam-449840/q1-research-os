# সিকিউরিটি, প্রাইভেসি ও সফটওয়্যার সাপ্লাই-চেইন অডিট (SECURITY AUDIT)

- **অডিট তারিখ:** `2026-12-07`
- **স্কোপ:** CLI (`rosctl`), লেজার ও অনুমোদন বাউন্ডারি, নেটওয়ার্ক/PDF/HTML ইনজেশন, Research Studio / Hermes / Maintainer লোকাল HTTP সার্ভার, Windows/macOS/Linux শেল লঞ্চার, Claude Code পারমিশন, প্যাকেজিং ও CI/CD সাপ্লাই চেইন।

---

## ১. থ্রেট মডেল (Threat Model)

| আক্রমণকারী / ঝুঁকির উৎস | সক্ষমতা | রক্ষিতব্য সম্পদ (Assets) |
|---|---|---|
| **T1. বিভ্রান্ত বা গেম-খেলা AI এজেন্ট** | প্রজেক্ট ডিরেক্টরিতে কোড/টেক্সট এডিট ও শেল কমান্ড চালানোর চেষ্টা | `.ros/state.json`, `ledgers/STAGE_MANIFEST.jsonl`, `data/raw/`, মানব অনুমোদন গেট |
| **T2. দূষিত গবেষণা ডকুমেন্ট / ওয়েব পেজ (Indirect Prompt Injection)** | ডাউনলোডকৃত PDF, `submission/guide/*.html`, `exemplars/*.txt`, বা `review/*.md`-এ লুকানো নির্দেশনা বা অদৃশ্য Unicode | AI এজেন্টের আচরণ ও রিভিউ/গেট নিরপেক্ষতা |
| **T3. লোকাল আনট্রাস্টেড ব্রাউজার ট্যাব (CSRF / DNS Rebinding / XSS)** | `127.0.0.1` Studio পোর্টে ক্রস-অরিজিন রিকোয়েস্ট পাঠানো | লোকাল ফাইল সিস্টেম, ব্রেইন লঞ্চার, `rosctl` জব এক্সিকিউশন |
| **T4. দূষিত URL / মেটাডেটা / আর্কাইভ ইনপুট** | অসৎ `--id`, `--domain`, `--out`, `?format=...`, `file://`, শ্যাডো-লাইব্রেরি রিডাইরেক্ট, করাপ্ট ইমেজ/PGM | ফাইল সিস্টেম কনটেইনমেন্ট, সার্ভিস অ্যাভেইলেবিলিটি (DoS), আইনি ওপেন-অ্যাক্সেস নীতি |
| **T5. সফটওয়্যার সাপ্লাই চেইন ও প্যাকেজিং** | ইনস্টলার স্ক্রিপ্ট, PyPI/CRAN টাইপোস্কোয়াটিং, বাইটকোড/আনসাইনড রিলিজ | ডেভেলপার ও গবেষকের ওয়ার্কস্টেশন |

---

## ২. আবিষ্কৃত ও সমাধানকৃত নিরাপত্তা দুর্বলতা

| ID | তীব্রতা | দুর্বলতা ও এক্সপ্লয়েট ভেক্টর | আক্রান্ত ফাইল | সমাধান (`3be5c28` / `f5812d9`) |
|---|---|---|---|---|
| **SEC-01** | `CRITICAL` | **Windows `.bat` ও PowerShell 5.1 কার্লি-কোট কমান্ড ইনজেকশন + মোজিবাক:** `terminal_script` ও `agent_window`-এ `&`, `\|`, `%PATH%` এবং Unicode কার্লি কোট (`’`, `‘`, `‚`, `‛`) PowerShell স্ট্রিং ভেঙে `calc.exe` চালাতে পারত; BOM-হীন `.ps1` ও `-Encoding UTF8`-হীন `Get-Content` বাংলা/অ-ASCII পাথ ভেঙে দিত। | `bin/rosstudio.py:562-595, 864-876` | `.ps1` ফাইল `utf-8-sig` (BOM) দিয়ে লেখা, `Get-Content -Raw -Encoding UTF8`, `_ps_quote()`-এ সব ৫টি সিঙ্গল-কোট (`'`, `0x2018–0x201B`) নিরাপদে এস্কেপ, `.bat`-এ `%`→`%%` এস্কেপ। |
| **SEC-02** | `CRITICAL` | **Studio ফ্ল্যাগ ইনজেকশন ও পার্সার ডিফারেনশিয়াল:** `validate()` মাল্টি-টোকেন ফিল্ড (`paths`, `dois`, `keys`, `files`) `-flag` চেক করত না; পরে `shlex.split` বনাম `add-ref`/`fetch-text`-এর `str.split()` অমিলের কারণে `"10.1234/a --key evil"` ফ্ল্যাগ ইনজেক্ট করতে পারত। | `bin/rosstudio.py:118, 124, 376-408` | `MULTI_TOKEN_FIELDS` হোয়াইটলিস্ট চেক ও `ACTIONS`-এ অভিন্ন `shlex.split()` ব্যবহার। |
| **SEC-03** | `CRITICAL` | **পাথ ট্রাভার্সাল ও প্রজেক্টের বাইরে ফাইল পড়া/লেখা:** (ক) `download_filename("...?format=../../evil")` ও `download_dataset(--id ../escape)`; (খ) `cmd_flowchart(--spec/--out ../escape.svg)` ও `cmd_hash(/etc/passwd)`; (গ) `cmd_init` ও `Studio.project_create` `--domain ../bin`; (ঘ) `NUMBER_PROVENANCE.csv` ও `DATA_CLEANING_LOG.csv`-এ প্রজেক্টের বাইরের ফাইল পাথ। | `bin/rosauto.py`, `bin/rosctl.py`, `bin/rosstudio.py`, `bin/roschecks.py` | সর্বত্র `root.resolve()` প্যারেন্ট কনটেইনমেন্ট, `dataset_id`/`domain` কঠোর রেজেক্স হোয়াইটলিস্ট, `fmt` আলফানিউমেরিক স্যানিটাইজেশন (সর্বোচ্চ ১২ অক্ষর), `.svg` ও নন-`.ros`/`data/raw` নিষেধাজ্ঞা। |
| **SEC-04** | `HIGH` | **শ্যাডো-লাইব্রেরি HTTP রিডাইরেক্ট ও নন-HTTP স্কিম (`file://`) বাইপাস:** `rosaccess.http_get_bytes` রিডাইরেক্টে `sci-hub.se` ব্লক করত না, `file://` স্কিম আটকায়নি, এবং `HTTPError` স্ট্রিম ক্লোজ না করে রিসোর্স লিক করত। | `bin/rosaccess.py:69-98` | `_is_http()` (`http`/`https` কেবল), `_NoBlockedRedirect` হ্যান্ডলার, প্রি/পোস্ট রিডাইরেক্ট চেক, ও `exc.close()`। |
| **SEC-05** | `HIGH` | **Claude Code `Write(...)` ও ৮টি নতুন ক্রিটিক্যাল রুল অরক্ষিত:** `templates/project/.claude/settings.json`-এ `STAGE_MANIFEST.jsonl`, `RETAINED_RUNS.jsonl`, `OWNER_METHOD.md` ও `retain-run`/`rehash-data`/`track set`/`knowledge accept`/`rollback` ব্লক ছিল না, `Write(...)` টুল খোলা ছিল, এবং `CLAUDE_REQUIRED_DENY` এগুলো যাচাই করত না। | `templates/project/.claude/settings.json`, `bin/rosbase.py:46-60` | ১০টি `Write(...)` + সব ক্রিটিক্যাল `Edit(...)` ও `Bash(...)` রুল `settings.json` ও `CLAUDE_REQUIRED_DENY` উভয় জায়গায় সিঙ্ক করা হয়েছে। |
| **SEC-06** | `HIGH` | **অসম্পূর্ণ Indirect Prompt Injection স্ক্যানিং, সেলফ-ইনফেকশন লুপ ও ক্র্যাশ:** `check_injection` আগে `submission/guide/`, `exemplars/`, ও `review/` স্ক্যান করত না; স্ক্যানিং যোগের পর `review/PACKET_*.md` নিজের ব্লকার পড়ে অনন্ত লুপ তৈরি করত ও Windows-1252 HTML গাইডে `UnicodeDecodeError` দিত। | `bin/roschecks.py:497-516` | ৪টি ডিরেক্টরি স্ক্যান, `review/PACKET_*.md` বাদ, এবং `encoding="utf-8", errors="replace"` দিয়ে নিরাপদ পঠন। |
| **SEC-07** | `HIGH` | **DoS (অনন্ত লুপ / ক্র্যাশ) ও HTTP সার্ভার হার্ডেনিং:** (ক) ট্রাংকেটেড PGM EOF-এ `rosrender.read_pgm` অনন্ত লুপে আটকে যেত; (খ) করাপ্ট TIFF/JPEG-এ `rosfig` ক্র্যাশ করত; (গ) `rosapps.AppHandler` নেগেটিভ/নন-ইন্ট `Content-Length`-এ ক্র্যাশ করত; (ঘ) Studio CSP-তে `'unsafe-inline'` স্ক্রিপ্ট অনুমতি ছিল। | `bin/rosrender.py`, `bin/rosfig.py`, `bin/rosapps.py` | `read_pgm` EOF/কমেন্ট/ডাইমেনশন/পিক্সেল-দৈর্ঘ্য গার্ড (`ValueError`), `rosfig` বাউন্ডস চেক, `Content-Length` ৪০০ রিজেকশন, Studio CSP `script-src 'self'`, অ্যাটমিক টেম্প+রিপ্লেস রাইট ও ত্রুটিতে `.tmp` ক্লিনআপ। |
| **SEC-08** | `MEDIUM` | **রিলিজ বান্ডেলে হোস্ট `__pycache__` / `.pyc` লিক:** PyInstaller `datas` ফিল্টারে বাইটকোড বাদ দেওয়া ছিল না। | `packaging/q1studio.spec:34` | `d[0]` ও `d[1]` উভয় থেকে `__pycache__`, `.pyc`, `.pyo` বাদ দেওয়া হয়েছে। |

---

## ৩. প্রাইভেসি, সিক্রেট ও ডেটা আইসোলেশন মূল্যায়ন

- **API কী ও ইউজার কনফিগ:** `~/.config/q1-research-os/config.json` ও `studio.json` প্রজেক্ট ফোল্ডারের বাইরে সংরক্ষিত হয় (`0o600` পারমিশন টেস্টে যাচাইকৃত); Unpaywall ইমেইল ও API কী লগ থেকে রিড্যাক্ট হয় (`test_access.py`)।
- **Hermes প্রাইভেসি:** ডিফল্ট অফ; প্রিভিউয়ে হোম-ডিরেক্টরি পাথ, ইমেইল, টোকেন ও সংবেদনশীল স্ট্রিং স্ক্রাব করা হয় এবং `residual_risks()` ঝুঁকি পেলে সেভ প্রত্যাখ্যান করে।
- **রেপোজিটরি সিক্রেট স্ক্যান:** কোনো হার্ডকোডেড API কী, পাসওয়ার্ড বা ব্যক্তিগত ইমেইল রিপোজিটরিতে নেই (`test_no_secret_or_address_is_shipped_in_the_repository` পাস)।

---

## ৪. অবশিষ্ট নিরাপত্তা ঝুঁকি (সৎ ঘোষণা ও রোডম্যাপ)

1. **স্থানীয় আনকীড হ্যাশ-চেইন (`STAGE_MANIFEST.jsonl`):** অপারেটিং সিস্টেম স্তরে মালিকের একই ইউজার অ্যাকাউন্টে পূর্ণ শেল অ্যাক্সেস পাওয়া কোনো ম্যালিশিয়াস প্রসেস `.ros/state.json` ও `STAGE_MANIFEST.jsonl` উভয়ই নতুন করে হ্যাশ করে লিখতে পারে (`tests/test_adversarial.py:164` `@unittest.expectedFailure`)। বর্তমান প্রতিরক্ষা হলো প্রসেস-অ্যানসেস্ট্রি গার্ড + Claude Code `deny` রুল + গিট হিস্টরি; ক্রিপ্টোগ্রাফিক অ-প্রত্যাখ্যানের (non-repudiation) জন্য ঐচ্ছিক **GPG/SSH সাইনড গিট ট্যাগ বা RFC-3161 টাইমস্ট্যাম্প** রোডম্যাপে (P2) প্রস্তাবিত।
2. **ইনস্টলার সাপ্লাই-চেইন যাচাই (`install.sh` / `install.ps1`):** রিলিজ বাইনারি ও ইনস্টলারের জন্য SHA-256 চেকসাম যাচাই ও Sigstore/Cosign সিগনেচার যুক্ত করা (P2)।
3. **নির্ভরতা বয়স যাচাই (`rosrefs.verify_deps`):** PyPI/CRAN-এ `≥90` দিন বয়স যাচাই টাইপোস্কোয়াটিং ও সদ্য-প্রকাশিত ম্যালওয়্যার রোধে দারুণ কার্যকর; তবে `pip`/`uv` ইনস্টলেশনে `--require-hashes` পিনিং বাধ্যতামূলক করা ভবিষ্যতে আরও শক্তিশালী নিরাপত্তা দেবে (P3)।
