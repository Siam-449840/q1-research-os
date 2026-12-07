# চূড়ান্ত যাচাইকরণ প্রতিবেদন (FINAL VALIDATION REPORT)

- **যাচাইয়ের তারিখ:** `2026-12-07`
- **বেসলাইন (`main`):** `b2e6146`
- **চূড়ান্ত যাচাইকৃত কমিট (`audit/v3.2-comprehensive-hardening`):** `f5812d9` (`f5812d9407c602809820ca7f7b90c3162fbca68a`)
- **পরিবেশ:** macOS, `Python 3.14.6`, `git`, `uv`, `pandoc`, `pdftoppm`, `SciPy 1.18.1` (স্বাধীন বেঞ্চমার্ক ভেনভ)।

---

## ১. বেসলাইন বনাম হার্ডেনড ফলাফল তুলনা

| যাচাইয়ের ক্ষেত্র | বেসলাইন (`b2e6146`) | হার্ডেনড (`f5812d9`) | পরিবর্তন / ফলাফল |
|---|---|---|---|
| **মোট ডিসকভার্ড `unittest`** | ৪৬৪ | **৪৯৬** (+৩২ নতুন অডিট-হার্ডেনিং টেস্ট) | +৩২ টেস্ট |
| **রান-যোগ্য টেস্ট পাস** | ৪৫৭ / ৪৫৭ | **৪৮৯ / ৪৮৯ (১০০%)** | ০ ব্যর্থতা |
| **অপ্রত্যাশিত ব্যর্থতা (`FAIL`)** | ০ | **০** | ক্লিন |
| **ডকুমেন্টেড `expectedFailure`** | ১ (`test_adversarial.py:164`) | **১ (`test_adversarial.py:164`)** | অপরিবর্তিত (সৎ সীমা) |
| **স্যান্ডবক্স-ব্লকড লুপব্যাক সকেট `ERROR`** | ৬ (`127.0.0.1` `PermissionError`) | **৬ (একই ৬টি স্যান্ডবক্স সকেট টেস্ট)** | পরিবেশগত সীমা (কোড ত্রুটি নয়) |
| **`test_mutation_harness.py`** | ৪/৪ PASS (৪৭৭ মিউট্যান্ট লোকেটেবল) | **৪/৪ PASS (৪৭৭/৪৭৭ মিউট্যান্ট লোকেটেবল)** | ০ skipped / ০ ambiguous |
| **টার্গেটেড মিউটেশন রান (`v1.6, p5, p10, p11, v3.2`)** | — | **১৬৯ / ১৬৯ KILLED (১০০.০%)** | ০ survived, ০ timeout, ০ skipped, ০ error |
| **`rosctl doctor`** | ১০/১১ OK (`soffice` optional missing) | **১০/১১ OK (`soffice` optional missing)** | ক্লিন |
| **`rosctl lint-proposal` (worked example)** | `100/100 PASS (0 blockers, 0 warnings)` | **`100/100 PASS (0 blockers, 0 warnings)`** | ক্লিন |
| **১২টি রেড-টিম অ্যাটাক প্রোব** | ১২/১২ দুর্বলতা রিপ্রোডিউসড | **০/১২ সফল (১২/১২ ব্লকড)** | ১০০% প্রশমিত |
| **স্বাধীন `scholar-code-reviewer` রিভিউ (৩১ ফাইন্ডিং)** | ৩১টি ফাইন্ডিং (`3be5c28`-এ BLOCK) | **৩১/৩১ ফিক্সড (`f5812d9`), ১১/১১ CRITICAL/HIGH প্রোব বন্ধ** | সব ব্লকার বন্ধ |

---

## ২. এক্সিকিউট করা কমান্ড ও সরাসরি আউটপুট প্রমাণ

### ক. সম্পূর্ণ ইউনিট টেস্ট স্যুট
- **কমান্ড:** `cd q1-research-os && python3 -m unittest discover -s tests -v`
- **ফলাফল (কমিট `f5812d9`):** `Ran 496 tests in 218.322s — FAILED (errors=6, expected failures=1)`
- **৬টি স্যান্ডবক্স লুপব্যাক সকেট ত্রুটির তালিকা (সবগুলোই `socket.connect` → `PermissionError: [Errno 1] Operation not permitted`):**
  1. `test_apps.TestMaintainerServer.test_clusters_stub_and_triage_endpoints`
  2. `test_apps.TestStudioServer.test_hermes_save_from_studio_needs_enable_and_rebuilds_the_bundle`
  3. `test_apps.TestStudioServer.test_next_and_reader_views_return_plain_reports`
  4. `test_apps.TestStudioServer.test_no_route_can_approve_freeze_or_submit`
  5. `test_apps.TestStudioServer.test_server_binds_locally_and_checks_token_and_host`
  6. `test_studio.TestServerSafety.test_origin_check_and_static_files`
- **বিকল্প যাচাই:** `tests/test_audit_hardening.py` সকেট ছাড়াই `rosapps.AppHandler` ও `rosstudio.Studio` সরাসরি মেমোরিতে টেস্ট করে **৩২/৩২ PASS** (`Ran 36 tests in 7.280s — OK` সাথে `test_mutation_harness`) প্রমাণ করেছে।

### খ. টার্গেটেড মিউটেশন টেস্টিং (ডিট্যাচড গিট ওয়ার্কট্রি, কমিট `f5812d9`)
- **কমান্ড:** `cd q1-research-os && python3 tests/mutation/run.py v1.6 p5 p11 p10 v3.2 --workers 2`
- **সরাসরি আউটপুট (`Duration: 3m24s`, exit code `0`):**
```text
HEAD f5812d9407c602809820ca7f7b90c3162fbca68a
phase  total   KILLED SURVIVED  TIMEOUT  SKIPPED    ERROR
v1.6      37       37        0        0        0        0
p5        35       35        0        0        0        0
p11       25       25        0        0        0        0
p10       51       51        0        0        0        0
v3.2      21       21        0        0        0        0
```

### গ. স্বাধীন পরিসংখ্যানগত বেঞ্চমার্ক (`rosstats.py` বনাম `SciPy 1.18.1`)
- **স্কোপ:** ২০৮টি বৈধ টেস্ট কেস (`t`, `F`, `χ²`, `r`, `z`) + অ-ধনাত্মক `df` এজ-কেস।
- **ফলাফল:** বৈধ ২০৮টি কেসে সর্বোচ্চ পরম ত্রুটি **`2.11e-13`** (`F(1, 1000) = 0.01`); এবং `df <= 0` এজ-কেসগুলো `test_rosstats_nonpositive_df_returns_none_without_crash`-এ নিরাপদ `None` রিটার্ন যাচাইকৃত।

### ঘ. স্বাধীন কোড রিভিউ (`scholar-code-reviewer`) ও অ্যাডভার্সারিয়াল পুনঃযাচাই
- **রাউন্ড-১ (`3be5c28` বনাম `b2e6146`):** `scholar-code-reviewer` সাব-এজেন্ট পূর্ণ অ্যাডভার্সারিয়াল রিভিউ চালিয়ে **৪টি CRITICAL, ৭টি HIGH, ১০টি MEDIUM, ৭টি LOW এবং ৩টি NIT (মোট ৩১টি)** ফাইন্ডিং চিহ্নিত করে `BLOCK` রায় দেয়।
- **সংশোধন (`f5812d9`):** ৩১টির সবগুলোই সমাধান করা হয় এবং ৩২টি হার্ডেনিং টেস্টে প্রতিটি বাইপাসের বিপরীতে নেগেটিভ টেস্ট যুক্ত হয়।
- **রাউন্ড-২ যাচাই:** `scholar-code-reviewer` সাব-এজেন্টকে রাউন্ড-২ পুনঃরিভিউয়ের বার্তা পাঠালে সাব-এজেন্ট মডেল `RESOURCE_EXHAUSTED (code 429)` কোটা সীমায় থেমে যায়। এর পরিবর্তে `f5812d9`-এর বিরুদ্ধে সরাসরি ১১/১১টি CRITICAL/HIGH এক্সপ্লয়েট ভেক্টর চালিয়ে **`ALL 11 CRITICAL/HIGH REVIEW REPRODUCTION VECTORS VERIFIED CLOSED ON HEAD!`** প্রমাণ করা হয়েছে এবং ১৬৯/১৬৯ মিউট্যান্ট কিল ও ৪৮৯/৪৮৯ রান-যোগ্য টেস্ট পাস নিশ্চিত করা হয়েছে।

---

## ৩. অযাচাইকৃত ক্ষেত্র ও ব্যবহারকারীর করণীয় (সৎ সীমা)

1. **স্যান্ডবক্সের বাইরে ৬টি লুপব্যাক HTTP সকেট টেস্ট চালানো:**
   ```bash
   cd q1-research-os && python3 -m unittest tests.test_apps tests.test_studio -v
   ```
2. **বাকি ১২টি মিউটেশন ফেজ (`v1.5`, `p0`, `p1a`, `p1b`, `p2`, `p3`, `p4`, `p6`, `p7`, `p8`, `p9`, `p13`) পূর্ণ রান (৪৭৭ মিউট্যান্ট):** স্যান্ডবক্সের বাইরে লুপব্যাক সকেট চালু রেখে `python3 tests/mutation/run.py --workers 2` চালিয়ে পূর্ণ ৪৭৭/৪৭৭ যাচাই করা যাবে।
3. **Windows ও Linux নেটিভ টেস্ট এবং PyInstaller ডেস্কটপ বান্ডল বিল্ড:** Windows PowerShell 5.1/7-এ UTF-8 বাংলা পাথ ও কার্লি-কোট লঞ্চার এবং Linux টার্মিনাল এমুলেটর বাস্তব OS-এ যাচাই করতে হবে।
4. **রিসোর্স-সিম্বল যাচাই ও `main`-এ মার্জ:** এই অডিটের সব কাজ লোকাল ব্রাঞ্চ `audit/v3.2-comprehensive-hardening`-এ আছে; `main` (`b2e6146`) অক্ষত। আপনি `git -C q1-research-os diff main..audit/v3.2-comprehensive-hardening` দেখে সন্তুষ্ট হলে নিজে মার্জ ও পুশ করতে পারবেন।
