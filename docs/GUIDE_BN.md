# Q1 Research OS: বাংলা গাইড

এই গাইড একদম শুরু থেকে: install, প্রথম project, proposal ও `writing_profile`, dataset, ১৩টা stage,
`rosctl context`, `human_review`, LaTeX-প্রথম submission, approval, review আর সমস্যা হলে কী করবেন।
প্রতিটা stage-এ AI agent-কে যে prompt দেবেন, সেটা ইংরেজিতে
[WORKFLOW.md](WORKFLOW.md)-তে আছে। ওখান থেকে হুবহু copy করে বসিয়ে দিন। সব command-এর পূর্ণ তালিকা
[README section 10](../README.md#10-every-command-explained)-এ।
মোট **১৫০টি error type** ও **১৬২টি control** (১৩২টি স্বয়ংক্রিয় গেট + ৩০টি মানব যাচাই)।

## ১. এটা কী, আর আপনার কাজ কী

- **AI খুঁজবে, বিশ্লেষণ করবে আর খসড়া লিখবে।** প্রতিটা সংখ্যা, reference আর দাবি `rosctl` আলাদা করে
  যাচাই করে। চূড়ান্ত সিদ্ধান্ত সবসময় আপনার।
- **কোনো অনুমান চলে না।** script fail করলে agent থেমে ভুলটা জানাবে, ফলাফল বানিয়ে দেবে না।
- **কিছু কাজ শুধু আপনার।** approval, checklist থেকে item বাদ দেওয়া, test আবার lock করা আর journal-এ
  জমা দেওয়া। agent এগুলো চালাতে গেলে `rosctl` তাকে আটকে দেয়।

## ২. Install আর setup

```bash
./install.sh
rosctl setup            # কম্পিউটার যাচাই আর tool-এর তালিকা; কিছুই install করে না
rosctl setup --install  # আপনি একবার রাজি হলে যা নেই তা install করে, lock করে, যাচাই করে
```

`rosctl setup` প্রতিটা tool-এর size (মাপা নাকি আনুমানিক), খরচ আর login লাগে কিনা দেখায়। যেগুলোতে
account, API key বা টাকা লাগে, সেগুলো আলাদা তালিকায় থাকে। ওগুলো আপনি নিজে করবেন।

## ৩. প্রথম project

```bash
rosctl init ~/research/my-paper --domain agriculture   # discipline-এর তালিকা: rosctl domain list
cd ~/research/my-paper
```

প্রতিটা paper-এর জন্য আলাদা folder। তিনটা নিয়ম শুরু থেকেই মানবেন:

- `data/raw/` শুধু পড়ার জন্য। নিজে হাতে এখানে ফাইল রাখবেন না; `rosctl fetch` বা `rosctl add-data` ব্যবহার করুন।
- `.ros/` আর `rosctl`-এর লেখা ledger হাতে edit করবেন না।
- `results/`-এ থাকবে শুধু `rosctl run` দিয়ে চালানো script-এর output।

Agent চালু করবেন project folder-এর ভেতর থেকেই: Claude Code (`claude`), Codex (`codex`) বা
Antigravity (folder-টা workspace হিসেবে খুলুন)। প্রথম prompt WORKFLOW.md-এর section 0-তে আছে।

## ৪. Proposal লেখা ও Stage 0 `writing_profile`

`PROPOSAL.md`-এ ১৫টা অংশ (০–১৪) এবং `## 0. Metadata`-এর ভেতর বাধ্যতামূলক `### Writing Profile` অংশ আছে।
প্রতিটা `<placeholder>` বদলে দিন, তারপর যাচাই করুন:

```bash
rosctl lint-proposal          # লক্ষ্য: কোনো blocker নেই, score 90+
rosctl writing-profile check  # লেখক সংখ্যা, ভাষা, US/UK বানান, স্টাইল ও voice যাচাই (C130)
```

মূল নিয়মগুলো:
- **Writing profile (গবেষক-নির্ধারিত):** `author_count` (`single` হলে `"we"` নিষিদ্ধ, `multiple` হলে অনুমোদিত),
  `manuscript_language` (ডিফল্ট `English`; জার্নাল চাইলে `Bangla` — বাংলায় সাধু/চলিত গুরুচণ্ডালী মিশ্রণ, `"আমি দেখেছি"`
  ও পত্রিকার বাগধারা ব্লক হয়), `english_variant` (`US` বা `UK`, মিশ্রণ ব্লক হয়), `discipline_style`, `voice_preference`,
  এবং টার্গেট জার্নালের author guide-এর URL ও উদ্ধৃতি। Proposal অনুমোদনের পর শুধু আপনিই
  `rosctl writing-profile set ...` দিয়ে এটি বদলাতে পারবেন।
- **কাজ শুরুর আগে পড়া বাধ্যতামূলক (`rosctl context <stage>`):** প্রতিটি ধাপে AI-কে আগে `rosctl context <stage>`
  চালিয়ে সব দরকারি ফাইল পড়ে `.ros/context/<stage>_<run>.md`-এ লাইন নম্বরসহ হুবহু উদ্ধৃতি সংরক্ষণ করতে হয় (`C128`)।
- এক বাক্যে অবদান: "We show that ___, which matters because ___."
- প্রশ্ন নিরপেক্ষ হবে, উত্তর আগে থেকে ধরে নেওয়া চলবে না।
- প্রতিটা hypothesis-এ থাকবে decision rule (কোন ফলাফলকে সমর্থন ধরা হবে) আর গুরুত্বপূর্ণ সবচেয়ে ছোট effect size।

Word বা PDF-এ proposal আগে থেকেই থাকলে: `rosctl import-proposal FILE`। আসল ফাইল read-only থাকে,
আর কোন অংশ পাওয়া গেল ও কোনটা নেই তার একটা report তৈরি হয়। আপনার `PROPOSAL.md` এতে কখনো মুছে যায় না।
বিস্তারিত: [PROPOSAL_GUIDE.md](PROPOSAL_GUIDE.md)।

## ৫. Dataset কোথায় রাখবেন

| আপনার data | Command |
|---|---|
| Public, download করা যায় | `rosctl fetch <URL> --id D1 --license "..."` |
| নিজের সংগ্রহ বা restricted | `rosctl add-data <path> --id D1 --origin owner-collected --license "..." --source "..." --ethics "..."` |

দুটো command-ই hash রাখে, উৎস লিখে রাখে আর ফাইল read-only করে দেয়। licence বা ethics-এর তথ্য না
থাকলে কাজটা করতে অস্বীকার করে। মানুষ বা প্রাণী থেকে data সংগ্রহ করলে project তৈরি করবেন
`--mode primary-data` দিয়ে। তখন ethics approval আর consent বাধ্যতামূলক হয়ে যায়।

**Dataset হাতে থাকলে proposal:** proposal-এ শুধু সেটুকুই লিখবেন যা আপনি খুলে দেখেছেন: URL বা উৎস,
version, licence, coverage, unit, access। WORKFLOW.md-এর section 0-তে একটা prompt আছে, যেটা দিয়ে agent
আপনার dataset খুলে proposal-এর data অংশের খসড়া করে, কোনো field বানিয়ে না লিখে।

## ৬. ১৩টা stage

প্রতিটা stage শেষ হয় `rosctl gate <stage>` দিয়ে। এর ফল তিন রকম হতে পারে:
- **PASS:** agent পরের stage-এ যেতে পারে।
- **NEEDS APPROVAL:** check পাস করেছে, এবার আপনার সিদ্ধান্ত।
- **FAIL:** ঠিক করে আবার চালাতে হবে। `rosctl next` দেখায় কোন command কোন সমস্যা ঠিক করে।

| Stage | Agent যা করে | আপনি যা করবেন | Gate |
|---|---|---|---|
| `intake` | proposal-এর সমালোচনা করে, ভালো প্রশ্ন প্রস্তাব করে | প্রতিটা পরিবর্তন মানবেন কিনা ঠিক করবেন | PASS |
| `understanding` | যাচাইকৃত উৎস থেকে মূল ধারণাগুলো শেখায়, প্রশ্ন করে | নিজের ভাষায় 300+ শব্দ লিখবেন, তারপর `rosctl approve understanding` | NEEDS APPROVAL |
| `literature` | খোঁজে, reference যাচাই করে, সবচেয়ে কাছের কাজগুলো তুলনা করে, novelty-র রায় দেয় | সবচেয়ে কাছের ৩টা paper নিজে পড়বেন, তারপর `rosctl approve literature` | NEEDS APPROVAL |
| `protocol` | আগাম নিবন্ধিত বিশ্লেষণ পরিকল্পনা লেখে, journal-এর নিয়ম সংগ্রহ করে | পরিকল্পনা ঠিক আছে কিনা দেখবেন, তারপর `rosctl approve protocol` (এরপর plan বদলানো যায় না) | NEEDS APPROVAL |
| `data` | download করে, hash রাখে, data card লেখে, cleaning-এর হিসাব রাখে | licence আর বড় download নিশ্চিত করবেন | PASS |
| `analysis` | test-সহ, leakage ছাড়া code লেখে, `rosctl run` দিয়ে চালায় | ফলাফল যুক্তিসঙ্গত কিনা দেখবেন | PASS |
| `recompute` | মূল সংখ্যাগুলো দ্বিতীয় একটা স্বাধীন পদ্ধতিতে আবার হিসাব করে | মিল না হলে সিদ্ধান্ত নেবেন | PASS |
| `figures` | প্রতিটা figure-এর জন্য আলাদা script, colour-blind safe, 300 dpi | প্রতিটা figure-এর বার্তা পরিষ্কার কিনা দেখবেন | PASS |
| `manuscript` | journal-এর ক্রমে খসড়া লেখে, প্রতিটা সংখ্যার উৎস দেখায় | ভাষা আর ব্যাখ্যা নিজের মতো করে লিখবেন | PASS |
| `review` | স্বাধীন চার reviewer-এর panel চালায়, ধরা পড়া সমস্যা ঠিক করে | review পড়বেন, spot-check করবেন, তারপর `rosctl approve review` | NEEDS APPROVAL |
| `human_review` | `HUMAN_REVIEW_BRIEF.md` তৈরি করে, আপনার সম্পাদনা `rosctl human-review analyse` দিয়ে diff ও যাচাই করে, আর শুধু পরামর্শ লেখে | নিজে পাণ্ডুলিপি পড়ে ও সম্পাদনা করে টার্মিনালে `rosctl approve human_review` (`I ACCEPT FINAL MANUSCRIPT`) দিয়ে স্থির করবেন | NEEDS APPROVAL |
| `submission` | প্রকাশকের অফিশিয়াল LaTeX টেমপ্লেট (`rosctl template`, `rosctl export-latex`, `rosctl build-pack`) বা Word-only হলে `rosctl export-docx` ও `rosctl render` চালায় | journal আর similarity check নিজে যাচাই করবেন, তারপর `rosctl approve submission`, তারপর নিজে জমা দেবেন | NEEDS APPROVAL |
| `revision` | reviewer-এর প্রতিটা মন্তব্যের উত্তর দেয়, পরিবর্তনগুলো করে | যেখানে দ্বিমত, সেখানে আপনি সিদ্ধান্ত নেবেন; সব বদল পড়ে `rosctl approve revision`, তারপর নিজে পাঠাবেন | NEEDS APPROVAL |

প্রতিটা stage-এর prompt আর কোন কোন ফাইল তৈরি হওয়ার কথা, তা আছে [WORKFLOW.md](WORKFLOW.md)-তে।

## ৭. Approval: শুধু আপনি

Approval দেবেন নিজের terminal-এ, agent-এর ভেতর থেকে নয়:

```bash
rosctl packet literature       # review/PACKET_literature.md: সিদ্ধান্ত, প্রমাণ, ঝুঁকি, সম্ভাব্য প্রশ্ন (বাংলাসহ)
rosctl approve literature
```

প্রথমবার `rosctl` আপনাকে একটা গোপন বাক্য (passphrase) ঠিক করতে বলবে। এরপর প্রতিটা সিদ্ধান্তে সেটা একবার লিখবেন; এটাই
আপনার স্বাক্ষর। কোনো AI-কে এটা দেবেন না, চ্যাটেও লিখবেন না। স্বাক্ষর ছাড়া কোনো অনুমোদন gate মানে না, AI নিজে লিখে
দিলেও না। চাবির fingerprint-টা লিখে রাখুন: `rosctl owner-key show`। পুরোনো প্রজেক্টে আগের সিদ্ধান্তগুলো একবারে স্বাক্ষর করতে:
`rosctl owner-key adopt`। একটা সীমা জেনে রাখুন: AI একই user account-এ চললে সে তাত্ত্বিকভাবে এই software-টাই বদলে দিতে
পারে। সেটাও আটকাতে চাইলে AI-কে আলাদা user account-এ চালান।

Approval-এর আগে সবসময় packet পড়ে নিন। প্রকল্পে খাটে না এমন checklist item বাদ দিতে পারেন শুধু আপনি,
৮ বা তার বেশি শব্দের কারণ লিখে: `rosctl checklist remove <id> --reason "..."`। এটা log হয়, আর পরের
প্রতিটা packet-এ দেখানো হয়।

## ৮. Review সামলানো

- **ভেতরের review:** `review` stage-এ চার reviewer লেখে। কোনো বড় সমস্যা খোলা থাকলে gate আটকে যায়।
- **Journal-এর review:** editor-এর চিঠি `review/DECISION_LETTER.md`-এ রাখুন, তারপর WORKFLOW.md-এর
  revision prompt দিন। reviewer নতুন বিশ্লেষণ চাইলে সেটা লিখতে হবে `protocol/PROTOCOL.md`-এর
  "Deviations" অংশে। জমাট বাঁধা মূল plan কখনো বদলানো যাবে না। চিঠিটা রাখার আগে আপনার স্বাক্ষর করা লেখা কেউ বদলালে gate
  আটকে দেয়; বদলানো লেখায় শেষে আবার আপনার স্বাক্ষর লাগে: `rosctl approve revision`।
- **চাহিদা বদলালে** (নতুন journal, নতুন data, প্রশ্ন সরু করা): `rosctl change <file> --reason "..."`।
  এটা শুধু প্রভাবিত stage আর তার পরের stage-গুলো আবার শুরু করায়।

## ৯. শেষ report

```bash
rosctl report   # submission/FINAL_REPORT.md: কী পাস করেছে, কী fail, কী যাচাই হয়নি, কী শুধু আপনার কাজ
```

জমা দেওয়ার আগে এই report পড়ুন। এর সঙ্গে চলে একটা শেষ audit: পদ্ধতি, পরিসংখ্যান, নৈতিকতা, মৌলিকতা আর
reviewer। এই audit পরিষ্কার না হলে `rosctl export-docx` চূড়ান্ত Word ফাইল বানায় না (`--draft` ছাড়া)।
আপনার প্রতিটা checklist override-ও এই report-এ দেখানো হয়।

## ১০. সমস্যা হলে

```bash
rosctl status   # কোথায় আছি, কেন আটকে আছি, কীভাবে আবার শুরু করব
rosctl next     # কী আটকে আছে, আর কোন command সেটা ঠিক করে
rosctl verify   # এই OS আসলে ব্যবহার হয়েছে তার প্রমাণ (hash chain)
```

Agent কোনো ফলাফল অনুমান করলে বা ledger হাতে edit করলে gate সেটা ধরে ফেলে। তবুও agent-এর checkpoint-এর
"Not verified" অংশটা সবার আগে পড়বেন।

## ১১. সৎ সীমাবদ্ধতা

- এই tool লেখা, যাচাই আর হিসাব রাখায় সাহায্য করে। গবেষণার মান আর বৈজ্ঞানিক বিচারের দায় আপনার।
- `rosctl setup --install` খালি Linux, macOS ও Windows কম্পিউটারে (GitHub-এর যন্ত্রে) পুরোটা চালানো হয়েছে: সব tool বসে, আর সেগুলো দিয়ে Word ও PDF তৈরি হয়। কোনো মানুষের নিজের Windows বা Linux কম্পিউটারে এখনো দেখা হয়নি।
- PaperQA2-এর মতো কিছু tool-এ টাকা লাগে এমন API key দরকার। setup-এর আলাদা তালিকায় এগুলো দেখানো হয়।
