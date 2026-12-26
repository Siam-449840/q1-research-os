"""Q1 Research Studio backend: the one window a researcher needs (v3.1-b, 2026-12-05).

The pilot needed two terminals: one for the AI agent, one for the owner's approvals and fixes (19 owner-only
ledger events, 361 logged runs). The Studio replaces both with buttons, and keeps the safety rules:

- every OS action runs as a background *job* (`rosctl ...` in a child process with no stdin), from a fixed catalog
  with validated fields; nothing else can be executed;
- human-only decisions (approve, retain a run, rehash data, relock tests, ...) never run in the app: the app opens
  a separate terminal window with the command ready, and the owner types the confirmations there, so the existing
  TTY + no-agent checks in `approval_refusal` still decide;
- the AI assistant (Antigravity, Claude Code, Codex, OpenCode) is connected by opening the project in it and by a
  task prompt built from the current stage, its playbook and its blockers;
- settings, recent projects and launcher scripts live outside every project (~/.config, ~/.cache).

Stdlib only. `ros` is the rosctl module, passed in at runtime to avoid an import cycle.
"""

from __future__ import annotations

import atexit
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import ModuleType
from typing import Callable, Dict, List, Optional, Tuple

import rosio
import rossetup

BIN = Path(__file__).resolve().parent
ROSCTL = BIN / "rosctl.py"
MAX_LINES = 4000
MAX_FIELD = 2000

# --------------------------------------------------------------------------- the action catalog
# kind: "job" runs in the app; "human" opens a secure terminal window for the owner. Field types: text, longtext,
# select, stage, file, folder, check (boolean flag). `argv` builds the rosctl arguments from validated values.

def _f(name, label, ftype="text", required=False, choices=None, help_en="", help_bn="", label_bn="", flag=""):
    return {"name": name, "label": label, "label_bn": label_bn or label, "type": ftype, "required": required,
            "choices": choices or [], "help": help_en, "help_bn": help_bn, "flag": flag}


def _opt(flag: str, value: str) -> List[str]:
    return [flag, value] if value else []


CHECK_NAMES = ["numbers", "citations", "recompute", "review", "manuscript", "stats", "splits", "refs", "language",
               "code", "schema", "outputs", "environment", "ai-log", "cleaning", "quotes", "metric-split",
               "reviewers", "permissions", "execution", "journal", "style", "readability", "figure-text",
               "captions", "figure-consistency", "stats-rigor", "cleaning-truth", "ledger-integrity",
               "ref-completeness", "hermes-rules", "human-review-lock", "latex-submission",
               "context", "scope-creep", "analysis-hygiene", "output-hygiene",
               "academic-language", "writing-profile", "screening", "stats-math", "blind-review",
               "quick-leak", "extracted-figures", "graph-sync", "eval-integrity", "ai-declaration", "attribution", "bridge",
               "argument-map", "abstract", "cold-reader"]

ACTIONS: List[dict] = [
    # ---- everyday
    {"id": "gate", "group": "everyday", "kind": "job", "label": "Check a stage", "label_bn": "একটি ধাপ check করুন",
     "help": "Runs every automatic check for a stage. If it passes, the next stage opens.",
     "help_bn": "একটি ধাপের সব স্বয়ংক্রিয় check চালায়। পাস করলে পরের ধাপ খোলে।",
     "fields": [_f("stage", "Stage", "stage", help_en="Empty = the current stage", help_bn="ফাঁকা = বর্তমান ধাপ",
                   label_bn="ধাপ")],
     "argv": lambda v: ["gate"] + ([v["stage"]] if v.get("stage") else [])},
    {"id": "context", "group": "everyday", "kind": "job", "label": "Build stage reading manifest",
     "label_bn": "ধাপের পড়ার তালিকা তৈরি",
     "help": "Lists every file the AI must read and quote verbatim before editing in this stage (C128).",
     "help_bn": "এই ধাপে কাজ শুরুর আগে AI-কে যে ফাইলগুলো পড়তে ও উদ্ধৃত করতে হবে তার তালিকা বানায় (C128)।",
     "fields": [_f("stage", "Stage", "stage", help_en="Empty = the current stage", help_bn="ফাঁকা = বর্তমান ধাপ",
                   label_bn="ধাপ"),
                _f("check", "Verify existing summary", "check", label_bn="বিদ্যমান সারাংশ যাচাই")],
     "argv": lambda v: ["context", *([v["stage"]] if v.get("stage") else []),
                        *(["--check"] if v.get("check") else [])]},
    {"id": "check", "group": "everyday", "kind": "job", "label": "Run one verifier", "label_bn": "একটি verifier চালান",
     "help": "Runs a single check (numbers, citations, readability, ...) without changing any stage.",
     "help_bn": "কোনো ধাপ না বদলে একটি check চালায় (সংখ্যা, citation, পড়ার সহজতা ...)।",
     "fields": [_f("what", "Verifier", "select", True, CHECK_NAMES, label_bn="Verifier")],
     "argv": lambda v: ["check", v["what"]]},
    {"id": "review-run", "group": "everyday", "kind": "job", "careful": True, "label": "Get an independent review",
     "label_bn": "স্বাধীন review নিন",
     "help": "Another AI reads only the paper, in a fresh session, and writes one review. Uses that AI's plan. The model "
             "and session are recorded, so you can see who really reviewed.",
     "help_bn": "অন্য একটি AI আলাদা session-এ শুধু পেপারটি পড়ে একটি review লেখে। সেই AI-এর প্ল্যান খরচ হয়। কোন model, কোন "
                "session, তা রেকর্ড থাকে।",
     "fields": [_f("role", "Reviewer role", "select", True, ["editor", "methods", "domain", "reproducibility", "stats"],
                   label_bn="reviewer-এর ভূমিকা"),
                _f("brain", "AI", "select", True, ["claude", "codex", "opencode"], label_bn="AI"),
                _f("model", "Model id (optional)", label_bn="Model id (ঐচ্ছিক)")],
     "argv": lambda v: ["review-run", v["role"], "--brain", v["brain"], *_opt("--model", v.get("model", ""))]},
    {"id": "cold-reader", "group": "everyday", "kind": "job", "careful": True, "label": "Ask a cold reader",
     "label_bn": "নতুন পাঠককে পড়ান",
     "help": "A fresh reader sees only the title, the abstract and the last paragraph of the Introduction and says what the "
             "study is about. Choose an AI (uses its plan), or leave all empty: the text to paste into a new chat is written to "
             "review/COLD_READER_PACKET.md; then bring the answer back here.",
     "help_bn": "নতুন একজন পাঠক শুধু শিরোনাম, abstract আর Introduction-এর শেষ অনুচ্ছেদ পড়ে বলে গবেষণাটি কী নিয়ে। একটি AI "
                "বাছুন (তার প্ল্যান খরচ হয়), অথবা সব ফাঁকা রাখুন: নতুন chat-এ paste করার লেখা review/COLD_READER_PACKET.md-এ "
                "তৈরি হবে; পরে উত্তরটি এখানে দিন।",
     "fields": [_f("brain", "AI (optional)", "select", choices=["claude", "codex", "opencode"], label_bn="AI (ঐচ্ছিক)"),
                _f("answer", "File with the answer (optional)", "file", label_bn="উত্তরের ফাইল (ঐচ্ছিক)"),
                _f("reader", "Who answered: model id or human: name", label_bn="কে উত্তর দিয়েছে: model id বা human: নাম")],
     "argv": lambda v: ["cold-reader", *_opt("--brain", v.get("brain", "")), *_opt("--answer", v.get("answer", "")),
                        *_opt("--reader", v.get("reader", ""))]},
    {"id": "verify", "group": "everyday", "kind": "job", "label": "Verify the record chain",
     "label_bn": "রেকর্ডের শৃঙ্খল যাচাই",
     "help": "Checks that the stage record (hash chain) is unbroken and every approval matches it.",
     "help_bn": "ধাপের রেকর্ড (hash chain) অটুট আছে আর প্রতিটি অনুমোদন তার সাথে মেলে কি না দেখে।",
     "fields": [], "argv": lambda v: ["verify"]},
    {"id": "report", "group": "everyday", "kind": "job", "label": "Final report", "label_bn": "চূড়ান্ত রিপোর্ট",
     "help": "What passed, what failed, what is unverified and what still needs you.",
     "help_bn": "কী পাস করেছে, কী ব্যর্থ, কী যাচাই হয়নি আর কী এখনও আপনার অপেক্ষায়।",
     "fields": [], "argv": lambda v: ["report"]},
    {"id": "change", "group": "everyday", "kind": "job", "careful": True, "label": "Record a requirement change",
     "label_bn": "চাহিদার পরিবর্তন নথিভুক্ত করুন",
     "help": "Use when you changed a requirement on purpose. Resets only the affected stages and logs why.",
     "help_bn": "ইচ্ছা করে কোনো চাহিদা বদলালে ব্যবহার করুন। শুধু প্রভাবিত ধাপগুলো রিসেট করে আর কারণ লেখে।",
     "fields": [_f("reason", "What changed and why", "longtext", True, label_bn="কী বদলেছে আর কেন"),
                _f("paths", "Changed files (optional, space-separated)", label_bn="বদলানো ফাইল (ঐচ্ছিক)")],
     "argv": lambda v: ["change", *shlex.split(v.get("paths", "")), "--reason", v["reason"]]},
    # ---- proposal
    {"id": "import-proposal", "group": "proposal", "kind": "job", "label": "Import my proposal",
     "label_bn": "আমার প্রস্তাব আনুন",
     "help": "Brings in your proposal (.md, .txt, .docx, .pdf). Your own text is never overwritten.",
     "help_bn": "আপনার প্রস্তাব (.md, .txt, .docx, .pdf) প্রজেক্টে আনে। আপনার লেখা কখনো মুছে যায় না।",
     "fields": [_f("file", "Proposal file", "file", True, label_bn="প্রস্তাবের ফাইল")],
     "argv": lambda v: ["import-proposal", v["file"]]},
    {"id": "lint-proposal", "group": "proposal", "kind": "job", "label": "Check the proposal",
     "label_bn": "প্রস্তাব যাচাই", "help": "Is PROPOSAL.md specific enough for the AI to work from?",
     "help_bn": "PROPOSAL.md কি AI-এর কাজের জন্য যথেষ্ট নির্দিষ্ট?", "fields": [],
     "argv": lambda v: ["lint-proposal"]},
    {"id": "proposal-status", "group": "proposal", "kind": "job", "label": "Proposal round status",
     "label_bn": "প্রস্তাবের রাউন্ডের অবস্থা",
     "help": "Suggestions, rounds and whether your approval still matches the file.",
     "help_bn": "পরামর্শ, রাউন্ড, আর আপনার অনুমোদন এখনও ফাইলের সাথে মেলে কি না।", "fields": [],
     "argv": lambda v: ["proposal", "status"]},
    {"id": "writing-profile-check", "group": "proposal", "kind": "job", "label": "Check writing profile",
     "label_bn": "লেখার প্রোফাইল যাচাই",
     "help": "Verifies author count, language, US/UK English variant, discipline style, voice and journal match (C130).",
     "help_bn": "লেখক সংখ্যা, ভাষা, US/UK বানান, স্টাইল, voice আর জার্নালের সাথে মিল যাচাই করে (C130)।",
     "fields": [], "argv": lambda v: ["writing-profile", "check"]},
    # ---- literature
    {"id": "search", "group": "literature", "kind": "job", "network": True, "label": "Search the literature",
     "label_bn": "সাহিত্য খুঁজুন", "help": "Searches a built-in open database, keeps the raw answer and logs the search.",
     "help_bn": "একটি ওপেন ডেটাবেসে খোঁজে, মূল উত্তর রেখে দেয় আর সার্চটি লগ করে।",
     "fields": [_f("query", "Search words", required=True, label_bn="খোঁজার শব্দ"),
                _f("source", "Source", "select", choices=["openalex", "crossref", "semantic_scholar", "arxiv",
                                                          "pubmed", "europe_pmc", "dblp", "hal", "core"], label_bn="উৎস"),
                _f("purpose", "Purpose", "select", choices=["main", "counter-evidence", "grey/regional", "snowball"],
                   label_bn="উদ্দেশ্য"),
                _f("year_from", "From year (optional)", label_bn="কোন সাল থেকে (ঐচ্ছিক)")],
     "argv": lambda v: ["search", v["query"], *_opt("--source", v.get("source", "")),
                        *_opt("--purpose", v.get("purpose", "")), *_opt("--year-from", v.get("year_from", ""))]},
    {"id": "snowball", "group": "literature", "kind": "job", "network": True, "label": "Snowball citations",
     "label_bn": "সাইটেশন স্নোবল করুন",
     "help": "Finds citing and referenced papers from one or more seed DOIs or @citekeys, ranking co-citations.",
     "help_bn": "এক বা একাধিক DOI বা @citekey থেকে citing ও referenced পেপার খুঁজে সহ-উদ্ধৃতি ক্রমে সাজায়।",
     "fields": [_f("seeds", "Seed DOIs or @citekeys (space-separated)", required=True, label_bn="বীজ DOI বা @citekey"),
                _f("direction", "Direction", "select", choices=["both", "citing", "references"], label_bn="দিক"),
                _f("limit", "At most this many papers per seed (empty: 25)", "select", choices=["25", "100", "500"], label_bn="প্রতি পেপারে সর্বোচ্চ কতটি (খালি: ২৫)")],
     "argv": lambda v: ["snowball", *shlex.split(v["seeds"]), *_opt("--direction", v.get("direction", "")), *_opt("--limit", v.get("limit", ""))]},
    {"id": "screen-import", "group": "literature", "kind": "job", "label": "Import screening candidates",
     "label_bn": "স্ক্রিনিং তালিকা তৈরি",
     "help": "Imports raw search and snowball results into ledgers/SCREENING_LOG.csv with guarded deduplication.",
     "help_bn": "সার্চ ও স্নোবল ফলাফল যাচাইকৃত ডুপ্লিকেট বাদ দিয়ে ledgers/SCREENING_LOG.csv-এ আনে।",
     "fields": [], "argv": lambda v: ["screen", "import"]},
    {"id": "screen-decide", "group": "literature", "kind": "job", "label": "Decide on papers found",
     "label_bn": "পাওয়া পেপার রাখা বা বাদ দেওয়া",
     "help": "Gives one or many records the same decision, for example R00004,R00010-R00025.",
     "help_bn": "এক বা একাধিক রেকর্ডে একই সিদ্ধান্ত দেয়, যেমন R00004,R00010-R00025।",
     "fields": [_f("records", "Records", required=True, label_bn="রেকর্ড"),
                _f("decision", "Decision", "select", True, ["include", "exclude", "duplicate"], label_bn="সিদ্ধান্ত"),
                _f("reason", "Reason (needed to exclude)", label_bn="কারণ (বাদ দিলে লাগবে)")],
     "argv": lambda v: ["screen", "decide", "--id", v["records"], "--decision", v["decision"],
                        *(["--reason", v["reason"]] if v.get("reason") else [])]},
    {"id": "screen-prisma", "group": "literature", "kind": "job", "label": "Build PRISMA 2020 flow",
     "label_bn": "PRISMA 2020 ফ্লো তৈরি",
     "help": "Computes exact PRISMA 2020 counts from ledgers/SCREENING_LOG.csv into literature/PRISMA_FLOW.md.",
     "help_bn": "ledgers/SCREENING_LOG.csv থেকে নির্ভুল PRISMA 2020 সংখ্যা literature/PRISMA_FLOW.md-এ লেখে।",
     "fields": [], "argv": lambda v: ["screen", "prisma"]},
    {"id": "zotero-push", "group": "literature", "kind": "job", "label": "Push verified refs to Zotero 7",
     "label_bn": "যাচাইকৃত রেফারেন্স Zotero 7-এ পাঠান",
     "help": "Sends verified refs.bib entries (and optional legal local PDFs) to local Zotero 7 on 127.0.0.1:23119.",
     "help_bn": "যাচাইকৃত refs.bib এন্ট্রি (ও বৈধ স্থানীয় PDF) লোকাল Zotero 7-এ পাঠায়।",
     "fields": [_f("keys", "Citekeys (optional, space-separated; empty = all verified)", label_bn="Citekey (খালি = সব)"),
                _f("with_pdf", "Attach local legal PDFs", "check", label_bn="স্থানীয় বৈধ PDF যুক্ত করুন")],
     "argv": lambda v: ["zotero", "push", *(shlex.split(v["keys"]) if v.get("keys") else []),
                        *(["--with-pdf"] if v.get("with_pdf") else [])]},
    {"id": "add-ref", "group": "literature", "kind": "job", "network": True, "label": "Add references by DOI",
     "label_bn": "DOI দিয়ে reference যোগ",
     "help": "Fetches the official record for each DOI, makes a citekey and verifies it.",
     "help_bn": "প্রতিটি DOI-এর অফিসিয়াল রেকর্ড আনে, citekey বানায় আর যাচাই করে।",
     "fields": [_f("dois", "DOIs (space-separated)", required=True, label_bn="DOI (স্পেস দিয়ে আলাদা)")],
     "argv": lambda v: ["add-ref", *shlex.split(v["dois"])]},
    {"id": "fetch-text", "group": "literature", "kind": "job", "network": True, "label": "Get full texts legally",
     "label_bn": "বৈধভাবে পূর্ণ লেখা আনুন",
     "help": "Tries open-access routes for each citekey and logs every attempt honestly.",
     "help_bn": "প্রতিটি citekey-এর জন্য ওপেন-অ্যাক্সেস পথ চেষ্টা করে আর প্রতিটি চেষ্টা সৎভাবে লগ করে।",
     "fields": [_f("keys", "Citekeys (space-separated)", required=True, label_bn="Citekey (স্পেস দিয়ে আলাদা)")],
     "argv": lambda v: ["fetch-text", *shlex.split(v["keys"])]},
    {"id": "deposit", "group": "literature", "kind": "job", "label": "Deposit legal PDF (or scan folder)",
     "label_bn": "বৈধ PDF জমা দিন (বা ফোল্ডার স্ক্যান)",
     "help": "Verifies a local PDF or Downloads folder against refs.bib (C135 preflight & DOI/title match) and deposits it.",
     "help_bn": "স্থানীয় PDF বা ফোল্ডার refs.bib-এর সাথে যাচাই (C135 preflight ও DOI/শিরোনাম) করে জমা রাখে।",
     "fields": [_f("path", "PDF file or folder", "file", True, label_bn="PDF ফাইল বা ফোল্ডার"),
                _f("key", "Citekey (optional; auto-matched if empty)", label_bn="Citekey (খালি রাখলে অটো-ম্যাচ)")],
     "argv": lambda v: ["deposit", v["path"], *_opt("--key", v.get("key", ""))]},
    {"id": "access-help", "group": "literature", "kind": "job", "label": "Legal access & reprint draft",
     "label_bn": "বৈধ অ্যাক্সেস ও রিপ্রিন্ট ড্রাফট",
     "help": "Generates official DOI link, institutional proxy link, Research4Life info, and an author reprint request draft.",
     "help_bn": "অফিশিয়াল DOI লিংক, প্রাতিষ্ঠানিক proxy লিংক, Research4Life তথ্য ও লেখকের কাছে রিপ্রিন্ট ইমেইল ড্রাফট বানায়।",
     "fields": [_f("key", "Citekey", required=True, label_bn="Citekey")],
     "argv": lambda v: ["access-help", v["key"]]},
    {"id": "extract-figures", "group": "literature", "kind": "job", "label": "Extract figures from reference PDF",
     "label_bn": "রেফারেন্স PDF থেকে ছবি বের করুন",
     "help": "Extracts embedded figures or rendered page PNGs from literature/pdfs/<key>.pdf with SHA-256 manifest (C139).",
     "help_bn": "SHA-256 ম্যানিফেস্টসহ literature/pdfs/<key>.pdf থেকে embedded ছবি বা পেজ PNG বের করে (C139)।",
     "fields": [_f("key", "Citekey", required=True, label_bn="Citekey"),
                _f("mode", "Mode", "select", choices=["both", "embedded", "pages"], label_bn="মোড"),
                _f("pages", "Pages (optional, e.g. 1,3-5)", label_bn="পেজ (ঐচ্ছিক, যেমন 1,3-5)")],
     "argv": lambda v: ["extract-figures", v["key"], *_opt("--mode", v.get("mode", "")),
                        *_opt("--pages", v.get("pages", ""))]},
    {"id": "graph", "group": "literature", "kind": "job", "label": "Build interactive citation graph",
     "label_bn": "ইন্টারেক্টিভ সাইটেশন গ্রাফ তৈরি",
     "help": "Builds offline zero-CDN HTML5 Canvas citation graph + JSON provenance from Git ledgers (C140).",
     "help_bn": "Git লেজার থেকে অফলাইন HTML5 Canvas ইন্টারেক্টিভ সাইটেশন গ্রাফ ও JSON প্রমাণ বানায় (C140)।",
     "fields": [], "argv": lambda v: ["graph"]},
    {"id": "export-obsidian", "group": "literature", "kind": "job", "label": "Export read-only Obsidian vault",
     "label_bn": "Obsidian ভল্ট এক্সপোর্ট (Read-only)",
     "help": "Generates a derived read-only Obsidian vault with YAML frontmatter, wikilinks, and SHA-256 manifest (C140).",
     "help_bn": "YAML frontmatter, wikilinks ও SHA-256 ম্যানিফেস্টসহ derived read-only Obsidian ভল্ট বানায় (C140)।",
     "fields": [], "argv": lambda v: ["export-obsidian"]},
    {"id": "quick-search", "group": "literature", "kind": "job", "network": True, "label": "Quick Explore search (5-min ungated)",
     "label_bn": "কুইক এক্সপ্লোর সার্চ (৫ মিনিটের)",
     "help": "Fast exploratory search outside stage gates (marked UNGATED_EXPLORATORY until promoted; C138).",
     "help_bn": "স্টেজ গেটের বাইরে দ্রুত অনুসন্ধান সার্চ (প্রমোট না করা পর্যন্ত UNGATED_EXPLORATORY চিহ্নিত; C138)।",
     "fields": [_f("query", "Search words", required=True, label_bn="খোঁজার শব্দ"),
                _f("source", "Source", "select", choices=["openalex", "crossref", "semantic_scholar", "arxiv",
                                                          "pubmed", "europe_pmc", "dblp", "hal", "core"], label_bn="উৎস")],
     "argv": lambda v: ["quick", "search", v["query"], *_opt("--source", v.get("source", ""))]},
    {"id": "eval-run", "group": "everyday", "kind": "job", "label": "Run behavioral integrity eval",
     "label_bn": "বিহেভিয়ারাল ইন্টেগ্রিটি ইভ্যাল চালান",
     "help": "Runs the 10-scenario behavioral integrity benchmark (deterministic baseline or saved brain replay; C141).",
     "help_bn": "১০টি সিনারিওর বিহেভিয়ারাল ইন্টেগ্রিটি বেঞ্চমার্ক চালায় (deterministic বা saved brain replay; C141)।",
     "fields": [_f("brain", "Brain", "select", choices=["deterministic", "claude", "antigravity", "codex", "opencode"],
                   label_bn="Brain"),
                _f("responses_dir", "Saved responses folder (required for non-deterministic replay)", "folder",
                   label_bn="সেভড রেসপন্স ফোল্ডার (replay-এর জন্য)")],
     "argv": lambda v: ["eval", "run", "--brain", v.get("brain") or "deterministic",
                        *_opt("--responses-dir", v.get("responses_dir", ""))]},
    {"id": "verify-refs", "group": "literature", "kind": "job", "network": True, "label": "Verify all references",
     "label_bn": "সব reference যাচাই", "help": "Resolves every DOI and URL in refs.bib against registries.",
     "help_bn": "refs.bib-এর প্রতিটি DOI আর URL registry-তে মিলিয়ে দেখে।", "fields": [],
     "argv": lambda v: ["verify-refs"]},
    # ---- data
    {"id": "search-data", "group": "data", "kind": "job", "network": True, "label": "Find datasets",
     "label_bn": "ডেটাসেট খুঁজুন", "help": "Searches DataCite, Zenodo and Dataverse and logs the answers.",
     "help_bn": "DataCite, Zenodo আর Dataverse-এ খোঁজে আর উত্তর লগ করে।",
     "fields": [_f("query", "Search words", required=True, label_bn="খোঁজার শব্দ"),
                _f("omics", "Gene, protein or microbe data instead (OmicsDI)", "check", label_bn="এর বদলে gene, protein বা microbe-এর ডেটা (OmicsDI)")],
     "argv": lambda v: ["search-data", v["query"], *(["--source", "omicsdi"] if v.get("omics") else [])]},
    {"id": "fetch", "group": "data", "kind": "job", "network": True, "label": "Download a dataset",
     "label_bn": "ডেটাসেট ডাউনলোড", "help": "Downloads into data/raw/<id>/, hashes it and records provenance.",
     "help_bn": "data/raw/<id>/-এ ডাউনলোড করে, hash করে আর উৎস লিখে রাখে।",
     "fields": [_f("url", "Download link", required=True, label_bn="ডাউনলোড লিংক"),
                _f("id", "Short dataset id (e.g. D1)", required=True, label_bn="ছোট ডেটাসেট id (যেমন D1)"),
                _f("license", "Licence", required=True, label_bn="লাইসেন্স"),
                _f("name", "Name (optional)", label_bn="নাম (ঐচ্ছিক)")],
     "argv": lambda v: ["fetch", v["url"], "--id", v["id"], "--license", v["license"], *_opt("--name", v.get("name", ""))]},
    {"id": "add-data", "group": "data", "kind": "job", "label": "Add my own data", "label_bn": "নিজের ডেটা যোগ",
     "help": "Copies your file or folder into data/raw/<id>/ (the original is not touched), hashes it, records it.",
     "help_bn": "আপনার ফাইল বা ফোল্ডার data/raw/<id>/-এ কপি করে (মূলটি অক্ষত থাকে), hash করে, নথিভুক্ত করে।",
     "fields": [_f("src", "File or folder", "file", True, label_bn="ফাইল বা ফোল্ডার"),
                _f("id", "Short dataset id (e.g. D2)", required=True, label_bn="ছোট ডেটাসেট id"),
                _f("origin", "Origin", "select", True, ["public", "owner-collected", "restricted"], label_bn="উৎসের ধরন"),
                _f("license", "Terms of use", required=True, label_bn="ব্যবহারের শর্ত"),
                _f("source", "Where it came from", required=True, label_bn="কোথা থেকে এসেছে"),
                _f("ethics", "Ethics (approval <ref> / exempt: <reason> / not applicable: <reason>)",
                   label_bn="Ethics (approval <ref> / exempt: <কারণ> / not applicable: <কারণ>)"),
                _f("name", "Name (optional)", label_bn="নাম (ঐচ্ছিক)")],
     "argv": lambda v: ["add-data", v["src"], "--id", v["id"], "--origin", v["origin"], "--license", v["license"],
                        "--source", v["source"], *_opt("--ethics", v.get("ethics", "")), *_opt("--name", v.get("name", ""))]},
    # ---- analysis
    {"id": "run", "group": "analysis", "kind": "job", "label": "Run a script (logged)", "label_bn": "Script চালান (লগসহ)",
     "help": "Runs a Python, R or shell script from the project and records the command, time and outputs.",
     "help_bn": "প্রজেক্টের একটি Python, R বা shell script চালায় আর command, সময় ও output রেকর্ড করে।",
     "fields": [_f("command", "Command, e.g. python analysis/04_run.py", required=True, label_bn="Command"),
                _f("note", "Note (optional)", label_bn="নোট (ঐচ্ছিক)")],
     "argv": lambda v: ["run", *_opt("--note", v.get("note", "")), "--", *_script_argv(v["command"])]},
    {"id": "bridge-export", "group": "analysis", "kind": "job", "label": "Task for Claude Science",
     "label_bn": "Claude Science-এর কাজ বানান", "help": "Writes a zip with your task and its public files. You attach it to a Claude chat yourself.",
     "help_bn": "আপনার কাজ আর তার উন্মুক্ত ফাইল দিয়ে একটি zip বানায়। Claude-এর chat-এ আপনি নিজে সেটা দেবেন।",
     "fields": [_f("task", "What should be done", "longtext", True, label_bn="কী করতে হবে"),
                _f("files", "Project files it needs, separated by commas", label_bn="যে ফাইলগুলো লাগবে, কমা দিয়ে")],
     "argv": lambda v: ["bridge", "export", v["task"], *(x for f in v.get("files", "").split(",") if f.strip() for x in ("--file", f.strip()))]},
    {"id": "bridge-import", "group": "analysis", "kind": "job", "label": "Take in the Claude Science answer",
     "label_bn": "Claude Science-এর উত্তর আনুন", "help": "Checks the answer zip and takes its code in. Its numbers do not count yet.",
     "help_bn": "উত্তরের zip যাচাই করে কোড আনে। সংখ্যাগুলো তখনও গোনা হয় না।",
     "fields": [_f("id", "Task, e.g. B01", required=True, label_bn="কাজ, যেমন B01"),
                _f("answer", "The downloaded zip", "file", True, label_bn="ডাউনলোড করা zip")],
     "argv": lambda v: ["bridge", "import", v["id"], v["answer"]]},
    {"id": "bridge-verify", "group": "analysis", "kind": "job", "label": "Run the answer again here",
     "label_bn": "উত্তরটি এখানে আবার চালান", "help": "Runs the answer's code on this computer and compares every value. Read the code first.",
     "help_bn": "উত্তরের কোড এই কম্পিউটারে চালিয়ে প্রতিটি মান মেলায়। আগে কোডটি পড়ে নিন।",
     "fields": [_f("id", "Task, e.g. B01", required=True, label_bn="কাজ, যেমন B01")],
     "argv": lambda v: ["bridge", "verify", v["id"]]},
    {"id": "bridge-list", "group": "analysis", "kind": "job", "label": "Claude Science tasks", "label_bn": "Claude Science-এর কাজের তালিকা",
     "help": "Shows each task and where it stands.", "help_bn": "প্রতিটি কাজ এখন কোথায় আছে দেখায়।", "fields": [],
     "argv": lambda v: ["bridge", "list"]},
    {"id": "verify-deps", "group": "analysis", "kind": "job", "network": True, "label": "Verify packages",
     "label_bn": "প্যাকেজ যাচাই", "help": "Checks that every declared package exists and is at least 90 days old.",
     "help_bn": "ঘোষিত প্রতিটি প্যাকেজ আছে আর অন্তত ৯০ দিন পুরোনো কি না দেখে।", "fields": [],
     "argv": lambda v: ["verify-deps"]},
    {"id": "provenance", "group": "writing", "kind": "job", "label": "Find sources for numbers",
     "label_bn": "সংখ্যার উৎস খুঁজুন",
     "help": "Finds the results cell behind each unprovenanced number in the manuscript.",
     "help_bn": "পাণ্ডুলিপির উৎসহীন প্রতিটি সংখ্যার পেছনের results ঘর খোঁজে।",
     "fields": [_f("apply", "Write the unique matches", "check", label_bn="নিশ্চিত মিলগুলো লিখে দিন")],
     "argv": lambda v: ["provenance", *(["--apply"] if v.get("apply") else [])]},
    # ---- writing and submission
    {"id": "journal-discover", "group": "writing", "kind": "job", "network": True, "label": "Discover a journal",
     "label_bn": "জার্নাল খুঁজে দেখুন", "help": "Finds the ISSN, publisher and recent open-access example papers.",
     "help_bn": "ISSN, প্রকাশক আর সাম্প্রতিক ওপেন-অ্যাক্সেস উদাহরণ পেপার খোঁজে।",
     "fields": [_f("name", "Exact journal name", required=True, label_bn="জার্নালের সঠিক নাম")],
     "argv": lambda v: ["journal", "discover", v["name"]]},
    {"id": "journal-save", "group": "writing", "kind": "job", "network": True, "label": "Save a journal page",
     "label_bn": "জার্নালের পাতা সেভ", "help": "Saves the author guide or an example paper into submission/.",
     "help_bn": "লেখকের নির্দেশিকা বা একটি উদাহরণ পেপার submission/-এ সেভ করে।",
     "fields": [_f("url", "Page link", required=True, label_bn="পাতার লিংক"),
                _f("to", "Save as", "select", True, ["guide", "exemplar"], label_bn="কী হিসেবে"),
                _f("save_as", "File name (small letters, digits, dashes)", required=True, label_bn="ফাইলের নাম (ছোট হাতের ইংরেজি অক্ষর, সংখ্যা, ড্যাশ)")],
     "argv": lambda v: ["journal", "save", v["url"], "--to", v["to"], "--name", v["save_as"]]},
    {"id": "journal-suggest", "group": "writing", "kind": "job", "label": "Draft the journal rules",
     "label_bn": "জার্নালের নিয়মের খসড়া", "help": "Reads the saved author guide and drafts submission/REQUIREMENTS.csv with real quotes. Check each one.",
     "help_bn": "সেভ করা নির্দেশিকা থেকে আসল উদ্ধৃতিসহ submission/REQUIREMENTS.csv-এর খসড়া লেখে। প্রতিটা মিলিয়ে দেখুন।",
     "fields": [], "argv": lambda v: ["journal", "suggest"]},
    {"id": "export-docx", "group": "writing", "kind": "job", "label": "Build the Word file",
     "label_bn": "Word ফাইল তৈরি", "help": "Builds submission/out/manuscript.docx in the journal's style.",
     "help_bn": "জার্নালের স্টাইলে submission/out/manuscript.docx তৈরি করে।",
     "fields": [_f("draft", "Draft even if checks fail", "check", label_bn="check ব্যর্থ হলেও খসড়া"),
                _f("with_sources", "Keep source tags visible (for a supervisor)", "check",
                   label_bn="উৎসের ট্যাগ দৃশ্যমান রাখুন (তত্ত্বাবধায়কের জন্য)")],
     "argv": lambda v: ["export-docx", *(["--draft"] if v.get("draft") else []),
                        *(["--with-sources"] if v.get("with_sources") else [])]},
    {"id": "template-fetch", "group": "writing", "kind": "job", "label": "Install official LaTeX template",
     "label_bn": "অফিশিয়াল LaTeX টেমপ্লেট ইনস্টল",
     "help": "Installs an official publisher LaTeX template archive into submission/template/ with SHA-256 provenance.",
     "help_bn": "SHA-256 প্রমাণসহ প্রকাশকের অফিশিয়াল LaTeX টেমপ্লেট submission/template/-এ ইনস্টল করে।",
     "fields": [_f("template_id", "Template", "select", True,
                   ["elsarticle", "sn-jnl", "IEEEtran", "mdpi", "frontiers", "plos", "wiley", "tandf"],
                   label_bn="টেমপ্লেট"),
                _f("from_path", "Official archive (.zip/.tar.gz or folder)", "file", label_bn="অফিশিয়াল আর্কাইভ")],
     "argv": lambda v: ["template", "fetch", v["template_id"], *_opt("--from", v.get("from_path", ""))]},
    {"id": "export-latex", "group": "writing", "kind": "job", "label": "Build the LaTeX manuscript",
     "label_bn": "LaTeX পাণ্ডুলিপি তৈরি",
     "help": "Exports Aries-EM-compliant LaTeX (flat folder, cited-only bib, booktabs, manifest captions) and optionally compiles.",
     "help_bn": "Aries EM নিয়ম মেনে LaTeX পাণ্ডুলিপি তৈরি করে (এবং চাইলে কম্পাইল করে)।",
     "fields": [_f("template", "Template (optional)", label_bn="টেমপ্লেট (ঐচ্ছিক)"),
                _f("compile", "Compile with latexmk/pdflatex", "check", label_bn="LaTeX কম্পাইল করুন"),
                _f("draft", "Draft even if checks fail", "check", label_bn="check ব্যর্থ হলেও খসড়া")],
     "argv": lambda v: ["export-latex", *_opt("--template", v.get("template", "")),
                        *(["--compile"] if v.get("compile") else []),
                        *(["--draft"] if v.get("draft") else [])]},
    {"id": "build-pack", "group": "writing", "kind": "job", "label": "Assemble submission pack",
     "label_bn": "জমা দেওয়ার প্যাকেজ তৈরি",
     "help": "Builds flat submission/out/pack/ with upload order and human submission playbook. Never submits.",
     "help_bn": "আপলোড অর্ডার ও প্লেবুকসহ submission/out/pack/ তৈরি করে। কখনো নিজে জমা দেয় না।",
     "fields": [], "argv": lambda v: ["build-pack"]},
    {"id": "render", "group": "writing", "kind": "job", "label": "Render and check every page",
     "label_bn": "প্রতিটি পাতা তৈরি ও যাচাই", "help": "Word file to PDF to page images, checked against the journal.",
     "help_bn": "Word ফাইল থেকে PDF আর পাতার ছবি বানিয়ে জার্নালের নিয়মে মেলায়।",
     "fields": [_f("pdf", "A PDF saved from Word (optional)", "file", label_bn="Word থেকে সেভ করা PDF (ঐচ্ছিক)")],
     "argv": lambda v: ["render", *_opt("--pdf", v.get("pdf", ""))]},
    {"id": "packet", "group": "writing", "kind": "job", "label": "Prepare a review packet",
     "label_bn": "রিভিউ প্যাকেট তৈরি",
     "help": "Writes the one-page summary you read before an approval: decision, evidence, risks.",
     "help_bn": "অনুমোদনের আগে পড়ার জন্য এক পাতার সারাংশ লেখে: সিদ্ধান্ত, প্রমাণ, ঝুঁকি।",
     "fields": [_f("stage", "Stage", "select", True, ["understanding", "literature", "protocol", "review",
                                                      "human_review", "submission"],
                   label_bn="ধাপ")],
     "argv": lambda v: ["packet", v["stage"]]},
    {"id": "cite-number", "group": "writing", "kind": "job", "label": "Bind a number to its source",
     "label_bn": "একটি সংখ্যাকে তার উৎসে বাঁধুন",
     "help": "Records which results cell a manuscript number comes from, after checking the locator and rounding.",
     "help_bn": "পাণ্ডুলিপির একটি সংখ্যা কোন results ঘর থেকে এসেছে তা locator আর rounding যাচাই করে লেখে।",
     "fields": [_f("value", "Number as written", required=True, label_bn="লেখা সংখ্যা"),
                _f("results_file", "Results file", required=True, label_bn="Results ফাইল"),
                _f("locator", "Locator (e.g. model=rf:rmse or $.metrics.rmse)", required=True, label_bn="Locator"),
                _f("at", "Where in the manuscript (e.g. manuscript/manuscript.md:12)", required=True, label_bn="পাণ্ডুলিপির কোথায়"),
                _f("script", "Script (optional)", label_bn="Script (ঐচ্ছিক)")],
     "argv": lambda v: ["cite-number", "--at", v["at"], *_opt("--script", v.get("script", "")),
                        "--", v["value"], v["results_file"], v["locator"]]},  # "--": the value may start with a minus
    {"id": "cite-claim", "group": "writing", "kind": "job", "label": "Bind a citation to the source's own words",
     "label_bn": "একটি citation-কে উৎসের হুবহু কথার সাথে বাঁধুন",
     "help": "Records the exact words of the saved source text that support a cited sentence. Words that are not in the text are refused.",
     "help_bn": "যে বাক্যে citation আছে, তার পক্ষে উৎসের হুবহু কথা লিখে রাখে। উৎসের লেখায় না থাকলে নেয় না।",
     "fields": [_f("citekey", "Citekey", required=True, label_bn="Citekey"),
                _f("quote", "Words copied from literature/text/<citekey>.txt", required=True, label_bn="উৎস থেকে কপি করা কথা"),
                _f("support", "Support", "select", choices=["supports", "partially_supports", "contrasts"],
                   label_bn="সমর্থনের মাত্রা"),
                _f("at", "Which line (optional, e.g. manuscript/manuscript.md:12)", label_bn="কোন লাইন (ঐচ্ছিক)")],
     "argv": lambda v: ["cite-claim", "--support", v.get("support") or "supports", *_opt("--at", v.get("at", "")),
                        "--", v["citekey"], v["quote"]]},
    {"id": "hash", "group": "data", "kind": "job", "label": "Fingerprint files", "label_bn": "ফাইলের fingerprint",
     "help": "Prints path, SHA-256 and size for files (for checking or for the provenance ledger).",
     "help_bn": "ফাইলের পথ, SHA-256 আর আকার দেখায় (যাচাই বা provenance ledger-এর জন্য)।",
     "fields": [_f("files", "Files (space-separated, inside the project)", required=True, label_bn="ফাইল (স্পেস দিয়ে আলাদা)")],
     "argv": lambda v: ["hash", *shlex.split(v["files"])]},
    {"id": "argument-map", "group": "writing", "kind": "job", "label": "Start the argument map",
     "label_bn": "যুক্তির ছক শুরু করুন",
     "help": "Before writing: one form with gap, question, method, result, meaning and limit for every hypothesis, each with its "
             "evidence. If the map exists it is checked, never overwritten.",
     "help_bn": "লেখার আগে: প্রতিটি hypothesis-এর জন্য gap, প্রশ্ন, পদ্ধতি, ফল, অর্থ ও সীমার একটি ছক, প্রতিটির পাশে প্রমাণ। ছক "
                "থাকলে শুধু যাচাই হয়, বদলায় না।",
     "fields": [], "argv": lambda v: ["argument-map"]},
    {"id": "flowchart", "group": "writing", "kind": "job", "label": "Draw the study flowchart",
     "label_bn": "গবেষণার flowchart আঁকুন",
     "help": "Draws a clean, low-text flowchart (inputs, design and controls, analysis, verification, outputs) from "
             "manuscript/flowchart.json. The first run creates that file for you to fill in. It goes right "
             "before Methods.",
     "help_bn": "manuscript/flowchart.json থেকে কম লেখার একটি পরিষ্কার flowchart আঁকে (input, design ও control, "
                "বিশ্লেষণ, যাচাই, output)। প্রথমবার চালালে ফাইলটি তৈরি হয়, আপনি পূরণ করবেন। এটি Methods-এর ঠিক আগে বসে।",
     "fields": [], "argv": lambda v: ["flowchart"]},
    {"id": "sync-captions", "group": "writing", "kind": "job", "label": "Sync figure captions",
     "label_bn": "ছবির caption সিঙ্ক করুন",
     "help": "Renders every figure caption from ledgers/FIGURE_MANIFEST.csv into the manuscript embeds so each caption "
             "exists in one place only.",
     "help_bn": "ledgers/FIGURE_MANIFEST.csv থেকে পাণ্ডুলিপির ছবির caption এক জায়গায় সিঙ্ক করে।",
     "fields": [], "argv": lambda v: ["sync-captions"]},
    {"id": "human-review-brief", "group": "writing", "kind": "job", "label": "Generate Human Review brief",
     "label_bn": "হিউম্যান রিভিউ ব্রিফ তৈরি",
     "help": "Writes review/HUMAN_REVIEW_BRIEF.md (EN + BN) mapping every project output and edit target.",
     "help_bn": "প্রজেক্টের সব আউটপুট ফোল্ডার ও সম্পাদনার ফাইলসহ review/HUMAN_REVIEW_BRIEF.md (EN + BN) তৈরি করে।",
     "fields": [], "argv": lambda v: ["human-review", "brief"]},
    {"id": "human-review-analyse", "group": "writing", "kind": "job", "label": "Analyse my Human Review edits",
     "label_bn": "আমার সম্পাদনা বিশ্লেষণ করুন",
     "help": "Diffs your manual edits, teaches Hermes locally (scrubbed), re-runs all gates, and creates "
             "review/HUMAN_REVIEW_SUGGESTIONS_rN.md for AI suggestions only.",
     "help_bn": "আপনার সম্পাদনা diff করে, Hermes-কে শেখায়, সব gate চালায় আর AI পরামর্শের ফাইল তৈরি করে।",
     "fields": [], "argv": lambda v: ["human-review", "analyse"]},
    {"id": "brain-status", "group": "setup", "kind": "job", "label": "AI brain checkpoint status",
     "label_bn": "AI brain checkpoint-এর অবস্থা",
     "help": "Shows whether the last AI run finished, stopped, or paused because its quota ran out. Resume or switch "
             "on the AI assistant page.",
     "help_bn": "শেষ AI কাজটি শেষ হয়েছে, থেমেছে, নাকি quota শেষ হয়ে বিরতিতে আছে তা দেখায়। AI assistant পাতায় Resume বা "
                "Switch করুন।",
     "fields": [], "argv": lambda v: ["brain", "status"]},
    # ---- records
    {"id": "log-ai", "group": "records", "kind": "job", "label": "Record AI use", "label_bn": "AI ব্যবহার লিখুন",
     "help": "Adds a row to the AI usage log, used for the honest AI declaration.",
     "help_bn": "AI ব্যবহারের লগে একটি সারি যোগ করে, যা সৎ AI ঘোষণার জন্য লাগে।",
     "fields": [_f("tool", "Tool", required=True, label_bn="টুল"), _f("model", "Model", required=True, label_bn="মডেল"),
                _f("purpose", "What it was used for", required=True, label_bn="কী কাজে")],
     "argv": lambda v: ["log-ai", "--tool", v["tool"], "--model", v["model"], "--purpose", v["purpose"]]},
    {"id": "lesson", "group": "records", "kind": "job", "label": "Record a lesson", "label_bn": "একটি শিক্ষা লিখুন",
     "help": "Keeps a verified lesson for this project, with its evidence.",
     "help_bn": "এই প্রজেক্টের একটি যাচাই করা শিক্ষা প্রমাণসহ রেখে দেয়।",
     "fields": [_f("text", "Lesson", "longtext", True, label_bn="শিক্ষা"),
                _f("evidence", "Evidence (file path, @citekey or DOI)", required=True, label_bn="প্রমাণ")],
     "argv": lambda v: ["lesson", v["text"], "--evidence", v["evidence"]]},
    {"id": "checklist-add", "group": "records", "kind": "job", "label": "Add an approval checklist item",
     "label_bn": "অনুমোদনের checklist-এ যোগ",
     "help": "Adds something you want to verify yourself before approving a stage.",
     "help_bn": "কোনো ধাপ অনুমোদনের আগে নিজে যাচাই করতে চান এমন কিছু যোগ করে।",
     "fields": [_f("target", "Stage", "select", True, ["understanding", "literature", "protocol", "review",
                                                       "human_review", "submission"],
                   label_bn="ধাপ"), _f("text", "Item", required=True, label_bn="বিষয়")],
     "argv": lambda v: ["checklist", "add", v["target"], "--text", v["text"]]},
    {"id": "knowledge-list", "group": "records", "kind": "job", "label": "Knowledge proposals",
     "label_bn": "জ্ঞানের প্রস্তাব",
     "help": "Lists proposed changes to the field packs and the discipline registry.",
     "help_bn": "বিষয়ের pack আর discipline registry-তে প্রস্তাবিত পরিবর্তনের তালিকা।", "fields": [],
     "argv": lambda v: ["knowledge", "list"]},
    {"id": "knowledge-propose", "group": "records", "kind": "job", "label": "Propose a knowledge change",
     "label_bn": "জ্ঞানে পরিবর্তনের প্রস্তাব",
     "help": "Proposes text for a field pack with a source that must resolve. You accept it later in Approvals.",
     "help_bn": "একটি উৎসসহ field pack-এ লেখা প্রস্তাব করে; উৎসটি খুলতে হবে। পরে অনুমোদন পাতায় গ্রহণ করবেন।",
     "fields": [_f("target", "Target (domains/<pack>/<FILE>.md or core/DISCIPLINES.csv)", required=True, label_bn="লক্ষ্য"),
                _f("text", "Text to add", "longtext", True, label_bn="যোগ করার লেখা"),
                _f("source", "Source (DOI or https URL)", required=True, label_bn="উৎস (DOI বা https URL)")],
     "argv": lambda v: ["knowledge", "propose", "--target", v["target"], "--text", v["text"], "--source", v["source"]]},
    # ---- setup
    {"id": "doctor", "group": "setup", "kind": "job", "label": "Check installed tools",
     "label_bn": "ইনস্টল করা টুল যাচাই", "help": "Lists required and optional tools and whether they are installed.",
     "help_bn": "দরকারি আর ঐচ্ছিক টুলের তালিকা দেয়, কোনটি ইনস্টল আছে তা দেখায়।", "fields": [],
     "argv": lambda v: ["doctor"], "no_project": True},
    {"id": "selftest", "group": "setup", "kind": "job", "label": "Test this program",
     "label_bn": "এই প্রোগ্রামটি পরীক্ষা করুন",
     "help": "Runs every test again in throwaway projects; yours are not touched. About 3-5 minutes.",
     "help_bn": "অস্থায়ী প্রজেক্টে সব পরীক্ষা আবার চালায়; আপনার প্রজেক্টে হাত দেয় না। ৩-৫ মিনিট লাগে।",
     "fields": [_f("live", "Also ask each online source one question", "check",
                   label_bn="প্রতিটি অনলাইন উৎসকেও একটি প্রশ্ন করুন")],
     "argv": lambda v: ["selftest", *(["--live"] if v.get("live") else [])], "no_project": True},
    {"id": "setup-plan", "group": "setup", "kind": "job", "label": "Tool plan (size, cost, login)",
     "label_bn": "টুলের পরিকল্পনা (আকার, খরচ, লগইন)", "help": "Shows what is missing and what installing it costs.",
     "help_bn": "কী নেই আর ইনস্টল করতে কী লাগবে তা দেখায়।", "fields": [], "argv": lambda v: ["setup"],
     "no_project": True},
    {"id": "setup-install", "group": "setup", "kind": "job", "careful": True, "label": "Install what is missing",
     "label_bn": "যা নেই তা ইনস্টল করুন",
     "help": "Installs the missing free tools from the plan. Read the plan first.",
     "help_bn": "পরিকল্পনার অনুপস্থিত ফ্রি টুলগুলো ইনস্টল করে। আগে পরিকল্পনা পড়ুন।", "fields": [],
     "argv": lambda v: ["setup", "--install", "--yes"], "no_project": True},
    {"id": "domain-init", "group": "setup", "kind": "job", "label": "Create a field pack", "label_bn": "নতুন field pack তৈরি",
     "help": "Starts a domain pack for a discipline from the registry (pitfalls, datasets, search words).",
     "help_bn": "Registry থেকে একটি বিষয়ের domain pack শুরু করে (ঝুঁকি, ডেটাসেট, খোঁজার শব্দ)।",
     "fields": [_f("discipline", "Discipline id (e.g. hydrology)", required=True, label_bn="বিষয়ের id")],
     "argv": lambda v: ["domain", "init", v["discipline"]]},
    {"id": "migrate", "group": "setup", "kind": "job", "careful": True, "label": "Upgrade an older (v1–v3) project",
     "label_bn": "পুরোনো (v1–v3) প্রজেক্ট আপগ্রেড",
     "help": "Upgrades v1–v3 projects to the v4 13-stage registry (including human_review & captions). Old state is backed up.",
     "help_bn": "পুরোনো v1–v3 প্রজেক্টকে v4 ১৩-ধাপের কাঠামোতে আপগ্রেড করে। আগে পুরোনো অবস্থার backup রাখে।", "fields": [],
     "argv": lambda v: ["migrate"]},
    {"id": "maintainer", "group": "setup", "kind": "job", "label": "Open the Maintainer app",
     "label_bn": "Maintainer অ্যাপ খুলুন",
     "help": "For whoever maintains the OS: groups saved problem reports and drafts regression tests. Opens in a new tab.",
     "help_bn": "যিনি OS রক্ষণাবেক্ষণ করেন তাঁর জন্য: সেভ করা রিপোর্টগুলো জড়ো করে আর test-এর খসড়া বানায়। নতুন ট্যাবে খোলে।",
     "fields": [], "argv": lambda v: ["maintainer"], "no_project": True, "app": True},
]

# Owner-only decisions. The app never performs them; it opens a terminal window with the command for the owner.
HUMAN_ACTIONS: List[dict] = [
    {"id": "approve", "label": "Approve a stage", "label_bn": "একটি ধাপ অনুমোদন",
     "help": "Your personal sign-off. You will confirm each checklist item and type one sentence.",
     "help_bn": "আপনার নিজের অনুমোদন। প্রতিটি checklist বিষয় নিশ্চিত করে একটি বাক্য লিখবেন।",
     "fields": [_f("stage", "Stage", "select", True, ["understanding", "literature", "proposal", "protocol", "review",
                                                     "human_review", "submission"], label_bn="ধাপ")],
     "argv": lambda v: ["approve", v["stage"]]},
    {"id": "human-review-sign-off", "label": "Sign off final manuscript (human review)",
     "label_bn": "চূড়ান্ত পাণ্ডুলিপি সাইন-অফ করুন",
     "help": "Human-only terminal sign-off (`I ACCEPT FINAL MANUSCRIPT`) that freezes the accepted manuscript for submission.",
     "help_bn": "টার্মিনালে `I ACCEPT FINAL MANUSCRIPT` লিখে চূড়ান্ত পাণ্ডুলিপি submission-এর জন্য স্থির করুন।",
     "fields": [_f("note", "Note (optional)", label_bn="নোট (ঐচ্ছিক)")],
     "argv": lambda v: ["human-review", "sign-off", *_opt("--note", v.get("note", ""))]},
    {"id": "writing-profile-set", "label": "Set or update writing profile",
     "label_bn": "লেখার প্রোফাইল সেট বা বদলান",
     "help": "Researcher-only setting for author count, language, US/UK English, discipline style and voice. Every change is logged.",
     "help_bn": "গবেষক-নির্ধারিত লেখক সংখ্যা, ভাষা, US/UK ইংরেজি, ডিসিপ্লিন স্টাইল ও voice; প্রতিটি পরিবর্তন লগ হয়।",
     "fields": [_f("author_count", "Author count", "select", True, ["single (1)", "multiple (2)", "multiple (3+)"],
                   label_bn="লেখক সংখ্যা"),
                _f("language", "Manuscript language", "select", True, ["English", "Bangla"], label_bn="পাণ্ডুলিপির ভাষা"),
                _f("english_variant", "English variant", "select", True, ["US", "UK", "not applicable"],
                   label_bn="ইংরেজি ধরন (US/UK)"),
                _f("discipline_style", "Discipline style", "select", True,
                   ["STEM (IEEE/Vancouver/Nature/Elsevier)", "Social science (APA 7)", "Humanities (MLA/Chicago)", "journal-defined"],
                   label_bn="ডিসিপ্লিন স্টাইল"),
                _f("voice", "Voice preference", "select", True,
                   ["journal default", "mostly passive", 'active "we" allowed'], label_bn="Voice পছন্দ"),
                _f("journal", "Target journal (optional — auto-syncs if empty)", label_bn="টার্গেট জার্নাল (ঐচ্ছিক)"),
                _f("reason", "Reason (optional)", label_bn="কারণ (ঐচ্ছিক)")],
     "argv": lambda v: ["writing-profile", "set", "--author-count", v["author_count"], "--language", v["language"],
                        "--english-variant", v["english_variant"], "--discipline-style", v["discipline_style"],
                        "--voice", v["voice"], *_opt("--journal", v.get("journal", "")),
                        *_opt("--reason", v.get("reason", ""))]},
    {"id": "retain-run", "label": "Keep a failed run as evidence", "label_bn": "ব্যর্থ রান প্রমাণ হিসেবে রাখুন",
     "help": "Keeps a failed or stopped run's folder unchanged and never cited.",
     "help_bn": "ব্যর্থ বা থামানো রানের ফোল্ডার অপরিবর্তিত রাখে, কখনো উদ্ধৃত হয় না।",
     "fields": [_f("folder", "Run folder (inside the project)", required=True, label_bn="রানের ফোল্ডার"),
                _f("reason", "Why it failed and why you keep it (5+ words)", "longtext", True, label_bn="কারণ (৫+ শব্দ)")],
     "argv": lambda v: ["retain-run", v["folder"], "--reason", v["reason"]]},
    {"id": "rehash-data", "label": "Re-record a dataset fingerprint", "label_bn": "ডেটাসেটের fingerprint আবার লিখুন",
     "help": "Only after git proves the content is unchanged (for git-clone datasets).",
     "help_bn": "শুধু git যখন প্রমাণ করে বিষয়বস্তু বদলায়নি (git-clone ডেটাসেটের জন্য)।",
     "fields": [_f("dataset_id", "Dataset id", required=True, label_bn="ডেটাসেট id"),
                _f("reason", "What changed the fingerprint (5+ words)", "longtext", True, label_bn="কারণ (৫+ শব্দ)")],
     "argv": lambda v: ["rehash-data", v["dataset_id"], "--reason", v["reason"]]},
    {"id": "relock-tests", "label": "Accept changed tests", "label_bn": "বদলানো test গ্রহণ",
     "help": "After you reviewed the changed test or evaluation files.",
     "help_bn": "বদলানো test বা মূল্যায়ন ফাইল আপনি দেখে নেওয়ার পরে।",
     "fields": [_f("reason", "Why the change is correct", "longtext", True, label_bn="পরিবর্তনটি কেন ঠিক")],
     "argv": lambda v: ["relock-tests", "--reason", v["reason"]]},
    {"id": "ack-injection", "label": "Clear a flagged source", "label_bn": "চিহ্নিত উৎস ছাড়পত্র",
     "help": "After you read a source flagged for hidden instructions and found it safe to use as data.",
     "help_bn": "লুকানো নির্দেশের জন্য চিহ্নিত একটি উৎস পড়ে নিরাপদ মনে হলে।",
     "fields": [_f("file", "Flagged file", required=True, label_bn="চিহ্নিত ফাইল")],
     "argv": lambda v: ["ack-injection", v["file"]]},
    {"id": "declare-ai", "label": "What to write about AI use", "label_bn": "AI ব্যবহার নিয়ে কী লিখবেন",
     "help": "From human_review on: the journal's AI rule word for word, where the text goes, and your usage log. You write the "
             "declaration yourself in the manuscript; nothing is written for you.",
     "help_bn": "human_review থেকে: জার্নালের AI নিয়ম হুবহু, কোথায় লিখতে হবে, আর আপনার ব্যবহারের লগ। declaration আপনি নিজে "
                "manuscript-এ লিখবেন; কিছুই আপনার হয়ে লেখা হয় না।",
     "fields": [], "argv": lambda v: ["declare-ai"]},
    {"id": "owner-key-adopt", "label": "Sign your earlier decisions", "label_bn": "আগের সিদ্ধান্তে স্বাক্ষর",
     "help": "For a project started before signatures: lists the decisions recorded as yours; you sign them once.",
     "help_bn": "স্বাক্ষর চালু হওয়ার আগের প্রজেক্টের জন্য: আপনার নামে লেখা সিদ্ধান্তগুলো দেখায়, আপনি একবার স্বাক্ষর করেন।",
     "fields": [], "argv": lambda v: ["owner-key", "adopt"]},
    {"id": "track-set", "label": "Switch the proposal track", "label_bn": "প্রস্তাবের Track বদল",
     "help": "A = start from an idea, B = start from a written proposal. Switching resets every pass and approval.",
     "help_bn": "A = আইডিয়া থেকে, B = লেখা প্রস্তাব থেকে। বদলালে সব পাস আর অনুমোদন রিসেট হয়।",
     "fields": [_f("track", "Track", "select", True, ["A", "B"], label_bn="Track"),
                _f("reason", "Why", "longtext", True, label_bn="কেন")],
     "argv": lambda v: ["track", "set", v["track"], "--reason", v["reason"]]},
    {"id": "knowledge-accept", "label": "Accept a knowledge change", "label_bn": "জ্ঞানের পরিবর্তন গ্রহণ",
     "help": "Applies a proposed field-pack change after you read it and its source.",
     "help_bn": "প্রস্তাবিত পরিবর্তন আর তার উৎস পড়ে নেওয়ার পরে তা প্রয়োগ করে।",
     "fields": [_f("id", "Proposal id (e.g. K0001)", required=True, label_bn="প্রস্তাবের id")],
     "argv": lambda v: ["knowledge", "accept", v["id"]]},
    {"id": "knowledge-rollback", "label": "Undo a knowledge change", "label_bn": "জ্ঞানের পরিবর্তন বাতিল",
     "help": "Rolls back an accepted field-pack change.", "help_bn": "গৃহীত একটি পরিবর্তন ফিরিয়ে নেয়।",
     "fields": [_f("id", "Proposal id (e.g. K0001)", required=True, label_bn="প্রস্তাবের id")],
     "argv": lambda v: ["knowledge", "rollback", v["id"]]},
    {"id": "checklist-remove", "label": "Remove a checklist item", "label_bn": "checklist থেকে বাদ",
     "help": "Logged and shown in the final report.", "help_bn": "লগ হয় আর চূড়ান্ত রিপোর্টে দেখায়।",
     "fields": [_f("target", "Item id", required=True, label_bn="বিষয়ের id"),
                _f("reason", "Why this project may skip it (8+ words)", "longtext", True, label_bn="কারণ (৮+ শব্দ)")],
     "argv": lambda v: ["checklist", "remove", v["target"], "--reason", v["reason"]]},
    {"id": "hermes-accept-rule", "label": "Accept a learned Hermes rule", "label_bn": "শেখা Hermes নিয়ম গ্রহণ",
     "help": "Human-only acceptance of a proposed Hermes rule into your local active rule set.",
     "help_bn": "প্রস্তাবিত একটি Hermes নিয়ম আপনার স্থানীয় সক্রিয় নিয়মে যোগ করুন।",
     "fields": [_f("rule_id", "Proposal id (e.g. HLR-1234abcd)", required=True, label_bn="প্রস্তাবের id"),
                _f("note", "Note (optional)", label_bn="নোট (ঐচ্ছিক)")],
     "argv": lambda v: ["hermes", "accept-rule", "--rule-id", v["rule_id"], *_opt("--note", v.get("note", ""))]},
    {"id": "hermes-reject-rule", "label": "Reject a proposed Hermes rule", "label_bn": "প্রস্তাবিত Hermes নিয়ম বাতিল",
     "help": "Human-only rejection of a proposed Hermes rule.",
     "help_bn": "প্রস্তাবিত একটি Hermes নিয়ম বাতিল করুন।",
     "fields": [_f("rule_id", "Proposal id (e.g. HLR-1234abcd)", required=True, label_bn="প্রস্তাবের id"),
                _f("note", "Reason (optional)", label_bn="কারণ (ঐচ্ছিক)")],
     "argv": lambda v: ["hermes", "reject-rule", "--rule-id", v["rule_id"], *_opt("--note", v.get("note", ""))]},
    {"id": "hermes-rollback-rule", "label": "Roll back a learned Hermes rule", "label_bn": "শেখা Hermes নিয়ম ফিরিয়ে নিন",
     "help": "Human-only rollback of an accepted Hermes rule; stops applying on future runs.",
     "help_bn": "গৃহীত একটি Hermes নিয়ম ফিরিয়ে নেয়; পরবর্তী রানে আর প্রয়োগ হবে না।",
     "fields": [_f("rule_id", "Rule id (e.g. HLR-1234abcd)", required=True, label_bn="নিয়মের id"),
                _f("note", "Reason (optional)", label_bn="কারণ (ঐচ্ছিক)")],
     "argv": lambda v: ["hermes", "rollback-rule", "--rule-id", v["rule_id"], *_opt("--note", v.get("note", ""))]},
    {"id": "hermes-pin-rules", "label": "Pin learned Hermes rules", "label_bn": "শেখা Hermes নিয়ম পিন করুন",
     "help": "Human-only pin of currently accepted Hermes rules to this study so rules never change mid-study.",
     "help_bn": "বর্তমান গৃহীত Hermes নিয়মগুলো এই প্রজেক্টে পিন করে যাতে গবেষণার মাঝে নিয়ম না বদলায়।",
     "fields": [], "argv": lambda v: ["hermes", "pin-rules"]},
]

SCRIPT_RUNNERS = {"python", "python3", "Rscript", "bash", "sh", "uv", "julia"}


def _script_argv(command: str) -> List[str]:
    parts = shlex.split(command)
    if not parts or Path(parts[0]).name not in SCRIPT_RUNNERS:
        raise ValueError(f"start the command with one of: {', '.join(sorted(SCRIPT_RUNNERS))}")
    return parts


def public_catalog() -> dict:
    strip = lambda a: {k: v for k, v in a.items() if k != "argv"}  # noqa: E731
    return {"actions": [strip(a) for a in ACTIONS], "human": [strip(a) for a in HUMAN_ACTIONS]}


MULTI_TOKEN_FIELDS = {"paths", "dois", "keys", "files", "seeds"}


def validate(action: dict, values: dict, stages: List[str]) -> Dict[str, object]:
    """Only declared fields, bounded strings, choices from the list. Raises ValueError with a plain message."""
    clean: Dict[str, object] = {}
    for f in action["fields"]:
        raw = values.get(f["name"], "")
        if f["type"] == "check":
            clean[f["name"]] = bool(raw)
            continue
        val = str(raw if raw is not None else "").strip()
        if len(val) > MAX_FIELD or "\x00" in val or ("\n" in val and f["type"] != "longtext"):
            raise ValueError(f"'{f['label']}' is too long or has line breaks")
        if f["type"] == "longtext":
            val = " ".join(val.split())
        if f["required"] and not val:
            raise ValueError(f"'{f['label']}' is required")
        if val and f["type"] == "select" and val not in f["choices"]:
            raise ValueError(f"'{f['label']}' must be one of {', '.join(f['choices'])}")
        if val and f["type"] == "stage" and val not in stages:
            raise ValueError(f"'{f['label']}' must be a stage id")
        if val.startswith("-") and f["type"] != "longtext":
            raise ValueError(f"'{f['label']}' may not start with '-'")
        if val and f["name"] in MULTI_TOKEN_FIELDS:
            try:
                toks = shlex.split(val)
            except ValueError as exc:
                raise ValueError(f"'{f['label']}' has unmatched quotes") from exc
            if any(tok.startswith("-") for tok in toks):
                raise ValueError(f"'{f['label']}' items may not start with '-'")
        clean[f["name"]] = val
    return clean


OWNER_WORK = re.compile(r"\b(the|by the) (owner|researcher) (explains|reads|reviews|writes|adds|\('A:'\))|only the (author|researcher)|"
                        r"needs the owner's own decision|<your explanation>")


def owner_step(blocker: str) -> Optional[dict]:
    """What only the researcher can do about a blocker: the owner-only action it names first ({'id': ''} when it is work
    in a file, such as an explanation in the researcher's own words). None: the AI may work on it."""
    first = re.search(r"rosctl ([a-z-]+)(?: ([a-z_-]+))?", blocker)
    if first:
        ids = {a["id"] for a in HUMAN_ACTIONS}
        for aid in (f"{first[1]}-{first[2]}", first[1]):
            if aid in ids:
                return {"id": aid, "values": {"stage": first[2]} if aid == "approve" else {}}
    return {"id": "", "values": {}} if OWNER_WORK.search(blocker) else None


def find_action(action_id: str, human: bool = False) -> dict:
    for a in (HUMAN_ACTIONS if human else ACTIONS):
        if a["id"] == action_id:
            return a
    raise ValueError(f"unknown action '{action_id}'")


# --------------------------------------------------------------------------- jobs

class Job:
    def __init__(self, jid: str, label: str, argv: List[str], cwd: Optional[Path], kind: str):
        self.id, self.label, self.argv, self.cwd, self.kind = jid, label, argv, cwd, kind
        self.started, self.ended, self.code = time.time(), None, None
        self.lines: List[str] = []
        self.offset: int = 0
        self.proc: Optional[subprocess.Popen] = None
        self.on_end: Optional[Callable[["Job"], None]] = None

    def summary(self) -> dict:
        return {"id": self.id, "label": self.label, "kind": self.kind, "started": self.started, "ended": self.ended,
                "code": self.code, "running": self.ended is None, "lines": self.offset + len(self.lines),
                "command": display_command(self.argv)}


def display_command(argv: List[str]) -> str:
    if len(argv) > 1 and argv[1] == str(ROSCTL):
        argv = ["rosctl", *argv[2:]]
    return " ".join(shlex.quote(a) for a in argv)[:400]


def end_tree(proc: subprocess.Popen) -> None:
    """End a job and everything it started: a script's own child would go on, and hold the job open."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=20)
        else:
            os.killpg(proc.pid, signal.SIGTERM)  # start_new_session made the job the leader of its own group
    except (OSError, subprocess.TimeoutExpired):
        pass


class JobManager:
    """Background processes with captured output. One OS job at a time (they write the same ledgers)."""

    def __init__(self, popen: Callable = subprocess.Popen):
        self.jobs: Dict[str, Job] = {}
        self.order: List[str] = []
        self.lock = threading.Lock()
        self.popen = popen
        atexit.register(self.stop_all)  # a job has its own process group: closing the app must still end it

    def _busy_unlocked(self, kind: str) -> Optional[Job]:
        return next((j for j in self.jobs.values() if j.ended is None and j.kind == kind), None)

    def busy(self, kind: str) -> Optional[Job]:
        with self.lock:
            return self._busy_unlocked(kind)

    def start(self, label: str, argv: List[str], cwd: Optional[Path], kind: str = "os",
              env: Optional[Dict[str, str]] = None, on_end: Optional[Callable[[Job], None]] = None) -> Job:
        with self.lock:
            running = self._busy_unlocked(kind)
            if running:
                raise ValueError(f"'{running.label}' is still running. Wait for it, or stop it in Activity.")
            job = Job(secrets.token_hex(4), label, argv, cwd, kind)
            job.on_end = on_end
            run_env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8", "ROS_FROM_STUDIO": "1", **(env or {})}
            job.proc = self.popen(argv, cwd=str(cwd) if cwd else None, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=run_env, text=True,
                                  encoding="utf-8", errors="replace", bufsize=1, start_new_session=os.name != "nt")
            self.jobs[job.id] = job
            self.order.append(job.id)
            self.order[:] = self.order[-40:]
        threading.Thread(target=self._pump, args=(job,), daemon=True).start()
        return job

    def _pump(self, job: Job) -> None:
        assert job.proc is not None and job.proc.stdout is not None
        try:
            for line in job.proc.stdout:
                with self.lock:
                    job.lines.append(line.rstrip("\n"))
                    if len(job.lines) > MAX_LINES:
                        drop = len(job.lines) - MAX_LINES
                        del job.lines[:drop]
                        job.offset += drop
            job.proc.stdout.close()
            code = job.proc.wait()
            with self.lock:
                job.code = code
        finally:
            if job.on_end:
                try:
                    job.on_end(job)
                except Exception as exc:  # the checkpoint must never hide the job's own result
                    with self.lock:
                        job.lines.append(f"[checkpoint could not be saved: {exc}]")
            with self.lock:
                job.ended = time.time()

    def stop(self, jid: str) -> None:
        with self.lock:
            job = self.jobs.get(jid)
            if not job or job.ended is not None or job.proc is None:
                raise ValueError("no running job with that id")
            end_tree(job.proc)
            job.lines.append("[stopped by you in the Studio]")

    def stop_all(self) -> None:
        for job in list(self.jobs.values()):
            if job.ended is None and job.proc is not None:
                end_tree(job.proc)

    def listing(self) -> List[dict]:
        with self.lock:
            return [self.jobs[j].summary() for j in reversed(self.order) if j in self.jobs]

    def output(self, jid: str, since: int) -> dict:
        with self.lock:
            job = self.jobs.get(jid)
            if not job:
                raise ValueError("no such job")
            start = max(0, since - job.offset)
            return {**job.summary(), "since": since, "next_since": job.offset + len(job.lines), "text": list(job.lines[start:])}


# --------------------------------------------------------------------------- per-user files (never in a project)

def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "q1-research-os"


def cache_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or (os.environ.get("LOCALAPPDATA") if os.name == "nt" else "") \
        or str(Path.home() / ".cache")
    return Path(base) / "q1-research-os"


def _studio_file() -> Path:
    return config_dir() / "studio.json"


def load_prefs() -> dict:
    try:
        data = json.loads(_studio_file().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_prefs(prefs: dict) -> None:
    path = _studio_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_write_text(path, json.dumps(prefs, indent=2, ensure_ascii=False))


def remember_project(root: Path) -> None:
    prefs = load_prefs()
    recent = [p for p in prefs.get("recent", []) if p != str(root)]
    prefs["recent"] = [str(root), *recent][:12]
    prefs["last"] = str(root)
    save_prefs(prefs)


def is_project(path: Path) -> bool:
    return (path / ".ros" / "state.json").is_file()


# --------------------------------------------------------------------------- the operating system around us

def platform_name() -> str:
    return "mac" if sys.platform == "darwin" else ("windows" if os.name == "nt" else "linux")


def _write_script(lines: List[str], suffix: str, encoding: str = "utf-8") -> Path:
    folder = cache_dir() / "windows"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*"):  # keep the folder small; scripts are single-use
        try:
            if time.time() - old.stat().st_mtime > 86400:
                old.unlink()
        except OSError:
            pass
    path = folder / f"ros-{secrets.token_hex(4)}{suffix}"
    path.write_text("\n".join(lines) + "\n", encoding=encoding)
    path.chmod(0o700)
    return path


BAT_HEAD = ["@echo off", "chcp 65001 >nul"]  # cmd reads a batch file in its old code page; from line 3 on it reads UTF-8


def _bat_quote(value: object) -> str:
    return '"' + str(value).replace("%", "%%") + '"'


def _ps_quote(value: object) -> str:
    s = str(value).replace("'", "''")
    for cp in (0x2018, 0x2019, 0x201A, 0x201B):  # PowerShell treats Unicode curly quotes as single-quote delimiters
        ch = chr(cp)
        if ch in s:
            s = s.replace(ch, f"' + [char]0x{cp:04X} + '")
    return f"'{s}'"


def terminal_script(cwd: Path, argv: List[str], title: str, banner: List[str]) -> Tuple[Path, List[str]]:
    """A single-use script for a new terminal window, and the command that opens it."""
    plat = platform_name()
    if plat == "windows":
        ps_lines = [f"$Host.UI.RawUI.WindowTitle = {_ps_quote(title)}",
                    f"Set-Location -LiteralPath {_ps_quote(cwd)}",
                    *[f"Write-Host {_ps_quote(b)}" for b in banner], "Write-Host ''",
                    "& " + " ".join(_ps_quote(a) for a in argv),
                    "Write-Host ''", "Read-Host 'Press Enter to close this window' | Out-Null"]
        ps1 = _write_script(ps_lines, ".ps1", encoding="utf-8-sig")
        bat = _write_script([*BAT_HEAD, f"powershell -NoProfile -ExecutionPolicy Bypass -File {_bat_quote(ps1)}"], ".bat")
        return bat, ["cmd", "/c", "start", "", str(bat)]
    # a new window starts with the login settings: name the same key and settings folders as this app uses
    same = [f"export {k}={shlex.quote(os.environ[k])}" for k in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME") if os.environ.get(k)]
    body = ["#!/bin/bash", *same, f"printf '\\033]0;%s\\007' {shlex.quote(title)}", f"cd {shlex.quote(str(cwd))} || exit 1",
            "clear", *[f"echo {shlex.quote(b)}" for b in banner], "echo",
            " ".join(shlex.quote(a) for a in argv), "echo", "read -r -p 'Press Enter to close this window. ' _"]
    path = _write_script(body, ".command" if plat == "mac" else ".sh")
    if plat == "mac":
        return path, ["open", "-a", "Terminal", str(path)]
    for term, pre in (("x-terminal-emulator", ["-e"]), ("gnome-terminal", ["--"]), ("konsole", ["-e"]),
                      ("xfce4-terminal", ["-x"]), ("xterm", ["-e"])):
        if shutil.which(term):
            return path, [term, *pre, "bash", str(path)]
    raise ValueError("no terminal program found (install gnome-terminal, konsole or xterm)")


def launch(cmd: List[str]) -> None:
    subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)


def open_path(path: Path, reveal: bool = False) -> None:
    plat = platform_name()
    if plat == "mac":
        launch(["open", "-R", str(path)] if reveal else ["open", str(path)])
    elif plat == "windows":
        launch(["explorer", "/select,", str(path)] if reveal else ["cmd", "/c", "start", "", str(path)])
    else:
        launch(["xdg-open", str(path.parent if reveal else path)])


def pick_path(kind: str) -> str:
    """A native file or folder dialog on the user's own screen. Returns '' when cancelled."""
    plat = platform_name()
    try:
        if plat == "mac":
            what = "choose folder" if kind == "folder" else "choose file"
            out = subprocess.run(["osascript", "-e", f'POSIX path of ({what} with prompt "Q1 Research Studio")'],
                                 capture_output=True, text=True, timeout=600)
        elif plat == "windows":
            ps = ("Add-Type -AssemblyName System.Windows.Forms;" +
                  ("$d=New-Object System.Windows.Forms.FolderBrowserDialog;if($d.ShowDialog() -eq 'OK'){$d.SelectedPath}"
                   if kind == "folder" else
                   "$d=New-Object System.Windows.Forms.OpenFileDialog;if($d.ShowDialog() -eq 'OK'){$d.FileName}"))
            out = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", ps], capture_output=True, text=True,
                                 timeout=600)
        else:
            if not shutil.which("zenity"):
                raise ValueError("type the path instead (zenity is not installed)")
            out = subprocess.run(["zenity", "--file-selection", *(["--directory"] if kind == "folder" else [])],
                                 capture_output=True, text=True, timeout=600)
    except subprocess.TimeoutExpired:
        return ""
    return out.stdout.strip().rstrip("/") if out.returncode == 0 else ""


def copy_text(text: str) -> bool:
    plat = platform_name()
    cmd = ["pbcopy"] if plat == "mac" else (["clip"] if plat == "windows" else
                                           (["xclip", "-selection", "clipboard"] if shutil.which("xclip") else []))
    if not cmd:
        return False
    # a double-clicked app has no locale, and then pbcopy garbles Bangla; clip reads UTF-16
    done = subprocess.run(cmd, input=text.encode("utf-16" if plat == "windows" else "utf-8"), timeout=10,
                          env={**os.environ, "LC_CTYPE": "UTF-8"})
    return done.returncode == 0


# --------------------------------------------------------------------------- AI assistants ("connect your brain")

AGENTS = [
    {"id": "antigravity", "name": "Antigravity (agy)", "maker": "Google", "kind": "ide",
     "mac_apps": ["Antigravity IDE", "Antigravity"], "cli": ["antigravity", "agy"], "reads": ["AGENTS.md", "GEMINI.md"],
     "skills": [".agent/skills", ".agents/skills"], "url": "https://antigravity.google",
     "how": "Opens the project folder in Antigravity. Paste the task into its agent panel.",
     "how_bn": "প্রজেক্ট ফোল্ডারটি Antigravity-তে খোলে। কাজটি এর agent প্যানেলে পেস্ট করুন।"},
    {"id": "claude", "name": "Claude Code", "maker": "Anthropic", "kind": "cli", "mac_apps": ["Claude"],
     "cli": ["claude"], "reads": ["CLAUDE.md", "AGENTS.md"], "skills": [".claude/skills"],
     "url": "https://claude.com/claude-code", "headless": ["--strict-mcp-config", "--tools", "Read,Edit,Write,Bash,PowerShell", "-p"],
     "how": "Starts Claude Code in its own window, inside the project, with the task already typed.",
     "how_bn": "নিজের উইন্ডোতে, প্রজেক্টের ভেতরে, কাজটি লেখা অবস্থায় Claude Code চালু করে।"},
    {"id": "codex", "name": "Codex", "maker": "OpenAI", "kind": "cli", "mac_apps": ["Codex"], "cli": ["codex"],
     "reads": ["AGENTS.md"], "skills": [".agents/skills"], "url": "https://developers.openai.com/codex",
     "headless": ["exec"],
     "how": "Starts Codex in its own window, inside the project, with the task already typed.",
     "how_bn": "নিজের উইন্ডোতে, প্রজেক্টের ভেতরে, কাজটি লেখা অবস্থায় Codex চালু করে।"},
    {"id": "opencode", "name": "OpenCode", "maker": "SST (open source)", "kind": "cli", "mac_apps": ["OpenCode"],
     "cli": ["opencode"], "reads": ["AGENTS.md"], "skills": [".agents/skills", ".claude/skills"],
     "url": "https://opencode.ai", "headless": ["run"], "interactive": ["--prompt"],
     "how": "Starts OpenCode in its own window, inside the project, with the task already typed.",
     "how_bn": "নিজের উইন্ডোতে, প্রজেক্টের ভেতরে, কাজটি লেখা অবস্থায় OpenCode চালু করে।"},
]

# Sign-in evidence: only whether a credential file or key variable EXISTS. Contents are never read.
AUTH_HINTS = {
    "antigravity": ([], [], "Sign in inside Antigravity (Google account)."),
    "claude": (["ANTHROPIC_API_KEY"], [".claude/.credentials.json", ".claude.json"], "Run `claude` once and log in."),
    "codex": (["OPENAI_API_KEY"], [".codex/auth.json"], "Run `codex login` once."),
    "opencode": ([], [".local/share/opencode/auth.json"], "Run `opencode auth login` once."),
}


def auth_state(aid: str, home: Optional[Path] = None, env: Optional[Dict[str, str]] = None) -> dict:
    """{'signed_in': True | None, 'hint': str}. None means 'cannot tell from here' (e.g. a keychain login)."""
    keys, files, hint = AUTH_HINTS.get(aid, ([], [], ""))
    env = os.environ if env is None else env
    home = home or Path.home()
    data = Path(env.get("XDG_DATA_HOME") or home / ".local" / "share")
    found = any(env.get(k) for k in keys) or any(
        (data / f.split(".local/share/", 1)[1] if f.startswith(".local/share/") else home / f).exists() for f in files)
    return {"signed_in": True if found else None, "hint": hint}


# Quota, rate-limit and token exhaustion as the four CLIs print it (HTTP 429, provider error names, plain text).
QUOTA_RE = re.compile(
    r"\b429\b|rate[ _-]?limit|too many requests|quota (exceeded|exhausted)|exceeded (your |the )?(current )?quota|"
    r"insufficient[_ ]quota|resource[_ ]exhausted|usage limit|(limit|cap) (has been )?reached|(?:reached|hit) (your |the )?"
    r"(usage |message |daily |weekly |5-hour )?limit|credit balance is too low|out of (credits|tokens)|"
    r"token limit (exceeded|reached)|overloaded_error|upgrade (your plan|to pro)", re.I)


# A brain started without a window cannot be asked: it says so in its answer and ends with exit code 0, nothing done.
NO_PERMISSION_RE = re.compile(
    r"permission[^.\n]{0,40}\b(?:hasn.t|haven.t|not|wasn.t)\b[^.\n]{0,20}\bgranted|\bgrant (?:me )?(?:write |edit |file |shell |the )?permission|"
    r"\b(?:shell |bash )?(?:commands?|edits?|operations?)\b[^.\n]{0,80}\b(?:need|requires?|blocked because)\b[^.\n]{0,30}\b(?:approval|permission)|"
    r"\bneeds? (?:shell|bash|write) (?:approval|permission)|\bpermission to use \w+ (?:has been|was) denied", re.I)
OWNER_STEP_RE = re.compile(r"\b(?:owner|researcher|ethics)\b|rosctl approve", re.I)  # the natural end of a stage, or a sentence about the study
NO_PERMISSION = ("the AI had no permission to change files or run commands, so nothing was done. Open it in its own window (it asks you there), "
                 "or allow it to work alone in its own settings (Claude Code: auto mode)")


def quota_hit(lines: List[str]) -> str:
    """The line that shows the brain ran out of quota, from the last 60 lines; '' if none."""
    for line in reversed(lines[-60:]):
        if QUOTA_RE.search(line):
            return line.strip()[:300]
    return ""


def checkpoint_path(root: Path) -> Path:
    import hashlib
    return cache_dir() / "checkpoints" / (hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:16] + ".json")


def load_checkpoint(root: Optional[Path]) -> Optional[dict]:
    if not root:
        return None
    try:
        return json.loads(checkpoint_path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save_checkpoint(root: Path, data: dict) -> dict:
    path = checkpoint_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {**data, "project": str(root), "updated": time.time()}
    rosio.atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=1))
    return data


def clear_checkpoint(root: Path) -> None:
    try:
        checkpoint_path(root).unlink()
    except OSError:
        pass


def finish_checkpoint(root: Path, cp: dict, lines: List[str], code: Optional[int]) -> dict:
    """Classify how a brain's run ended and keep the evidence: paused (quota), stopped (error) or finished."""
    hit = quota_hit(lines)
    refused = not hit and any(NO_PERMISSION_RE.search(ln) and not OWNER_STEP_RE.search(ln) for ln in lines[-60:])
    status = "paused_quota" if hit else ("finished" if code == 0 and not refused else "stopped_error")
    return save_checkpoint(root, {**cp, "status": status, "reason": hit or (NO_PERMISSION if refused else f"exit code {code}" if code else ""),
                                  "tail": [ln[:400] for ln in lines[-40:]], "ended": time.time()})


def resume_prompt(cp: dict, task: str) -> str:
    """The same task, plus how to continue from the saved checkpoint without redoing finished work."""
    import rosprompts
    return rosprompts.render_resume_prompt(cp, task)


def _mac_app(names: List[str]) -> str:
    for name in names:
        for base in (Path("/Applications"), Path.home() / "Applications"):
            if (base / f"{name}.app").is_dir():
                return name
    return ""


def detect_agents(root: Optional[Path], which: Callable = rossetup.find_tool) -> List[dict]:
    out = []
    for a in AGENTS:
        cli = next((c for c in a["cli"] if which(c)), "")
        app = _mac_app(a["mac_apps"]) if platform_name() == "mac" else ""
        kind = "ide" if app and not cli else a["kind"]  # the app alone can not be started with a task: it is pasted
        files = {f: bool(root and (root / f).is_file()) for f in a["reads"]}
        skills = any(root and (root / s).is_dir() for s in a["skills"])
        public = {k: v for k, v in a.items() if k not in {"cli", "mac_apps"}}
        out.append({**public, "kind": kind, "installed": bool(cli or app), "cli_found": cli, "app_found": app,
                    "rule_files": files, "skills_installed": bool(skills), "auth": auth_state(a["id"]),
                    "can_open": bool(cli or app), "can_background": bool(cli and a.get("headless"))})
    return out


def agent_prompt(root: Path, stage: str, stage_name: str, guide: dict, playbook: str, blockers: List[str],
                 extra: str = "", learned_lessons: Optional[List[str]] = None,
                 writing_profile: Optional[Dict[str, str]] = None) -> str:
    import rosbase
    import roshuman
    import rosprompts
    rounds = rosbase.read_csv(root / roshuman.ROUNDS_REL) if stage == "human_review" else []
    if rounds:  # the researcher is editing: the AI only suggests, in the file of the last round
        return rosprompts.render_human_review_suggest(root, rounds[-1]["round"], rounds[-1]["suggestions_file"], extra=extra,
                                                      learned_lessons=learned_lessons, writing_profile=writing_profile)
    return rosprompts.render_stage_task(
        root, stage, stage_name, guide, playbook, blockers,
        extra=extra, learned_lessons=learned_lessons,
        writing_profile=writing_profile, shim_cmd=shim_command(),
    )


def rosctl_shim_dir() -> Path:
    """A folder with a `rosctl` command that runs THIS OS (this app or this checkout), for the brains' terminals.

    The downloaded app puts nothing on the system PATH, yet every brain is told to run `rosctl gate ...`. The Studio
    therefore puts this folder first on the PATH of each brain it starts; the user's own PATH is never changed.
    """
    folder = cache_dir() / "bin"
    folder.mkdir(parents=True, exist_ok=True)
    if platform_name() == "windows":
        body, name = "\r\n".join([*BAT_HEAD, f"{_bat_quote(sys.executable)} {_bat_quote(ROSCTL)} %*", ""]), "rosctl.cmd"
    else:
        body, name = f'#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(str(ROSCTL))} "$@"\n', "rosctl"
    shim = folder / name
    if not shim.exists() or shim.read_text(encoding="utf-8") != body:
        rosio.atomic_write_text(shim, body)
        shim.chmod(0o755)
    return folder


def shim_command() -> str:
    folder = rosctl_shim_dir()
    return str(folder / ("rosctl.cmd" if platform_name() == "windows" else "rosctl"))


def agent_env() -> Dict[str, str]:
    """PATH for a brain started by the Studio: `rosctl` resolves to this OS first."""
    return {"PATH": str(rosctl_shim_dir()) + os.pathsep + os.environ.get("PATH", "")}


def agent_window(agent: dict, root: Path, prompt: str) -> List[str]:
    """Command that opens the agent on the project; the prompt goes through a file, never the command line."""
    plat = platform_name()
    cli = agent["cli_found"]
    if agent["kind"] == "ide" or not cli:
        if plat == "mac" and agent["app_found"]:
            return ["open", "-a", agent["app_found"], str(root)]
        if cli:
            return [cli, str(root)]
        raise ValueError(f"{agent['name']} is not installed")
    pfile = _write_script([prompt], ".txt")
    flag = agent.get("interactive", [])
    if plat == "windows":
        ps_lines = [f"$Host.UI.RawUI.WindowTitle = {_ps_quote(agent['name'] + ' - Q1 Research OS')}",
                    f"$env:Path = {_ps_quote(str(rosctl_shim_dir()) + ';')} + $env:Path",
                    f"$p = Get-Content -Raw -Encoding UTF8 -LiteralPath {_ps_quote(pfile)}",
                    f"Set-Location -LiteralPath {_ps_quote(root)}",
                    "& " + " ".join([_ps_quote(cli), *(_ps_quote(x) for x in flag), "$p"])]
        ps1 = _write_script(ps_lines, ".ps1", encoding="utf-8-sig")
        bat = _write_script([*BAT_HEAD, f"powershell -NoProfile -NoExit -ExecutionPolicy Bypass -File {_bat_quote(ps1)}"], ".bat")
        return ["cmd", "/c", "start", "", str(bat)]
    inner = (f"export PATH={shlex.quote(str(rosctl_shim_dir()))}:\"$PATH\"; "
             f"{shlex.quote(cli)} {' '.join(flag)} \"$(cat {shlex.quote(str(pfile))})\"")
    path, cmd = terminal_script(root, ["bash", "-lc", inner], f"{agent['name']} - Q1 Research OS",
                                [f"{agent['name']} is starting in {root}", "The task from the Studio is already typed in."])
    return cmd


def agent_background_argv(agent: dict, prompt: str, root: Path) -> List[str]:
    """The project's own .mcp.json stays; the user's other connectors and the built-in tools no stage needs do not load:
    their descriptions alone took 18k of a small model's context before the first word. The project's rules file, its
    deny list and the user's own permission settings load as always."""
    if not agent.get("can_background"):
        raise ValueError(f"{agent['name']} cannot run in the background here")
    own = ["--mcp-config", ".mcp.json"] if agent["id"] == "claude" and (root / ".mcp.json").is_file() else []
    return [agent["cli_found"], *own, *agent["headless"], prompt]


# --------------------------------------------------------------------------- desktop shortcut

def make_shortcut(desktop: Optional[Path] = None) -> Path:
    """A double-click launcher for the Studio. Opens the last project; no terminal typing needed."""
    plat = platform_name()
    py = sys.executable
    if plat == "windows":
        target = (desktop or Path.home() / "Desktop") / "Q1 Research Studio.bat"
        rosio.atomic_write_text(target, "\r\n".join([*BAT_HEAD, f'start "" /min {_bat_quote(py)} {_bat_quote(ROSCTL)} studio', ""]))
    elif plat == "mac":
        target = (desktop or Path.home() / "Desktop") / "Q1 Research Studio.command"
        rosio.atomic_write_text(target, f"#!/bin/bash\nexec {shlex.quote(py)} {shlex.quote(str(ROSCTL))} studio\n")
        target.chmod(0o755)
    else:
        apps = desktop or Path.home() / ".local" / "share" / "applications"
        apps.mkdir(parents=True, exist_ok=True)
        target = apps / "q1-research-studio.desktop"
        rosio.atomic_write_text(target, "[Desktop Entry]\nType=Application\nName=Q1 Research Studio\n"
                          f"Exec={shlex.quote(py)} {shlex.quote(str(ROSCTL))} studio\nTerminal=true\n")
        target.chmod(0o755)
    return target


# --------------------------------------------------------------------------- the Studio (routes)

TEXT_SUFFIXES = {".md", ".txt", ".csv", ".json", ".jsonl", ".bib", ".py", ".r", ".R", ".toml", ".yaml", ".yml", ".cff"}


class Studio:
    def __init__(self, ros: ModuleType, root: Optional[Path], jobs: Optional[JobManager] = None,
                 launcher: Callable[[List[str]], None] = launch, which: Callable = rossetup.find_tool):
        self.ros = ros
        self._root_lock = threading.Lock()
        self._root: Optional[Path] = None
        self.root = root
        self.jobs = jobs or JobManager()
        self.launcher = launcher
        self.which = which
        self._stale: Optional[tuple] = None
        self.guide = json.loads((ros.rosapps.APPS_DIR / "studio" / "guide.json").read_text(encoding="utf-8"))
        if root:
            remember_project(root)

    # One Studio serves concurrent requests (ThreadingHTTPServer): switching projects is locked, and every handler
    # reads self.root once into a local so it never mixes two projects within one request.
    @property
    def root(self) -> Optional[Path]:
        return self._root

    @root.setter
    def root(self, value: Optional[Path]) -> None:
        with self._root_lock:
            self._root = value
            self._stale = None

    # ---- helpers
    def need_root(self) -> Path:
        root = self.root
        if not root:
            raise ValueError("open or create a project first (Projects page)")
        return root

    def inside(self, rel: str) -> Path:
        root = self.need_root().resolve()
        path = (root / rel).resolve()
        if path != root and root not in path.parents:
            raise ValueError("that path is outside the project")
        return path

    def stage_guide(self, stage: str, lang: str = "en") -> dict:
        return self.guide["stages"].get(stage, {}).get(lang, {})

    def saved_blockers(self, state: dict, stage: str) -> List[str]:
        blocked = state.get("blocked") or {}
        return list(blocked.get("blockers", [])) if blocked.get("stage") == stage else []

    def stale(self, state: dict, fresh: bool = False) -> List[str]:
        """stale_stages re-fingerprints the inputs (seconds on a big project): reuse it for 20 s unless asked."""
        root = self.need_root()
        key = json.dumps({"root": str(root), **{k: state.get(k) for k in ("passed", "approvals")}}, sort_keys=True, default=str)
        cached = self._stale
        if not fresh and cached and cached[1] == key and time.time() - cached[0] < 20:
            return cached[2]
        value = self.ros.stale_stages(root, state)
        self._stale = (time.time(), key, value)
        return value

    def _state_version(self, root: Path) -> Tuple[int, str]:
        """(schema version, '') or (0, what is wrong and the way back) when the project's record can not be read."""
        path = root / self.ros.STATE_FILE
        try:
            return int(json.loads(path.read_text(encoding="utf-8")).get("version", 1)), ""
        except (OSError, ValueError, TypeError, AttributeError):
            return 0, str(rosio.Unreadable(path, "it is damaged"))

    # ---- views
    def overview(self, q, b):
        ros, root = self.ros, self.root
        if not root:
            return 200, {"project": None, "platform": platform_name(), "version": ros.VERSION}
        version, damaged = self._state_version(root)
        if damaged:
            return 200, {"project": str(root), "name": root.name, "damaged": damaged, "platform": platform_name(),
                         "version": ros.VERSION, "current": "", "stages": [], "items": []}
        if version < ros.STATE_VERSION:
            raw_st = json.loads((root / ros.STATE_FILE).read_text(encoding="utf-8"))
            return 200, {
                "project": str(root), "name": root.name, "domain": raw_st.get("domain"),
                "current": "intake", "needs_migration": True, "state_version": version, "version": ros.VERSION,
                "platform": platform_name(), "stages": [
                    {"id": st, "position": pos, "name": ros.STAGE_NAMES[st], "passed": False,
                     "stale": False, "needs_approval": st in ros.APPROVAL_STAGES, "approved": False}
                    for pos, st in enumerate(ros.STAGES)
                ],
                "items": [{"text": "This project uses an older state version. Run Tools -> Upgrade an older (v1-v3) project (`rosctl migrate`).",
                           "fix": "rosctl migrate", "check": "migrate"}],
                "blocked_count": 1, "next_who": "you", "next_step": "fix", "needs_approval": False,
                "passed_at": {}, "approved_at": {},
            }
        state = ros.load_state(root)
        stale = self.stale(state, fresh=bool(q.get("fresh")))
        data = {"project": str(root), "domain": state.get("domain"), "current": ros.current_stage(state),
                "blocked": state.get("blocked"),
                "stages": [{"id": st, "position": pos, "name": ros.STAGE_NAMES[st], "passed": st in state.get("passed", {}),
                            "stale": st in stale, "needs_approval": st in ros.APPROVAL_STAGES,
                            "approved": st in state.get("approvals", {})} for pos, st in enumerate(ros.STAGES)]}
        cur = data["current"]
        blocked = state.get("blocked") or {}
        items = [{**ros.plain_item(x), "you": owner_step(x)} for x in self.saved_blockers(state, cur)]
        rounds = ros.read_csv(root / ros.roshuman.ROUNDS_REL)
        needs = cur in ros.APPROVAL_STAGES and cur not in state.get("approvals", {})
        if cur == "DONE":
            who, step = "you", "submit"
        elif items:
            who, step = "ai", "fix"
        elif needs and (state.get("ready") or {}).get("stage") == cur:
            who, step = "you", "approve"
        elif cur in state.get("approvals", {}):
            who, step = "you", "record"  # approved: one more check writes the pass and opens the next stage
        else:
            who, step = "ai", "work"
        prop_ok = bool(state.get("proposal_approval")) and ros.check_proposal_lock(root, state, ros.read_manifest(root)[0]).ok
        data.update({"name": root.name, "track": state.get("track", ""), "platform": platform_name(),
                     "blocked_at": blocked.get("at", "") if blocked.get("stage") == cur else "",
                     "blocked_count": blocked.get("count", len(items)) if blocked.get("stage") == cur else 0,
                     "items": items, "next_who": who, "next_step": step, "needs_approval": needs,
                     "proposal_approved": prop_ok, "version": ros.VERSION, "owner_key": bool(ros.rosowner.public_key()),
                     "human_round": rounds[-1].get("status", "") if rounds else "",
                     "proposal_blank": ros.read_text(root / "PROPOSAL.md") == ros.read_text(
                         ros.FRAMEWORK_ROOT / "templates/project/PROPOSAL.md"),
                     "passed_at": {k: v.get("at", "") for k, v in state.get("passed", {}).items()},
                     "approved_at": {k: v.get("at", "") for k, v in state.get("approvals", {}).items()}})
        return 200, data

    def stage_detail(self, q, b):
        ros, root = self.ros, self.need_root()
        stage = (q.get("id") or [""])[0]
        if stage not in ros.STAGES:
            raise ValueError("unknown stage")
        row = next(r for r in ros.read_csv(ros.FRAMEWORK_ROOT / "core" / "STAGES.csv") if r["id"] == stage)
        files = []
        for pattern in [p for p in row["inputs"].split(";") if p]:
            hits = sorted(root.glob(pattern)) if any(c in pattern for c in "*?[") else [root / pattern]
            hits = [h for h in hits if h.exists()]
            files.append({"pattern": pattern, "count": len(hits), "exists": bool(hits),
                          "first": hits[0].relative_to(root).as_posix() if hits else ""})
        state = ros.load_state(root)
        return 200, {"id": stage, "name": ros.STAGE_NAMES[stage], "playbook": f"skills/q1-pipeline/stages/{row['playbook']}",
                     "needs_approval": stage in ros.APPROVAL_STAGES, "files": files,
                     "passed": stage in state.get("passed", {}), "approved": stage in state.get("approvals", {}),
                     "items": [ros.plain_item(x) for x in self.saved_blockers(state, stage)]}

    def doc(self, q, b):
        """Read a text file: from the project (rel=...) or a framework playbook (playbook=...)."""
        if q.get("playbook"):
            name = q["playbook"][0]
            if not re.fullmatch(r"[0-9]{2}_[a-z_]+\.md", name):
                raise ValueError("bad playbook name")
            path = self.ros.FRAMEWORK_ROOT / "skills" / "q1-pipeline" / "stages" / name
        else:
            path = self.inside((q.get("rel") or [""])[0])
        if not path.is_file():
            return 200, {"exists": False, "text": ""}
        if path.suffix not in TEXT_SUFFIXES:
            raise ValueError("only text files can be shown here; use 'Open' instead")
        raw = path.read_bytes()[:300_000]
        return 200, {"exists": True, "text": raw.decode("utf-8", errors="replace"), "truncated": path.stat().st_size > 300_000}

    def checks_now(self, q, b):
        ros, root = self.ros, self.need_root()
        state = ros.load_state(root)
        stage = ros.current_stage(state)
        if stage == "DONE":
            return 200, {"stage": "DONE", "report": None}
        return 200, {"stage": stage, "stage_name": ros.STAGE_NAMES[stage],
                     "report": ros.report_dict(ros.run_stage_checks(root, state, stage))}

    def reader(self, q, b):
        root = self.need_root()
        rep = self.ros.check_readability(root)
        rep.extend(self.ros.check_figure_text(root))
        return 200, self.ros.report_dict(rep)

    def runs(self, q, b):
        return 200, {"runs": self.ros._run_rows(self.need_root())}

    def approvals(self, q, b):
        ros, root = self.ros, self.need_root()
        state = ros.load_state(root)
        stale = self.stale(state)
        checklists = self._checklists(root)
        out = []
        for st in ros.STAGES:
            if st not in ros.APPROVAL_STAGES:
                continue
            packet = root / ros.packet_rel(st)
            out.append({"stage": st, "name": ros.STAGE_NAMES[st], "approved": st in state.get("approvals", {}) and st not in stale,
                        "was_approved": st in state.get("approvals", {}), "stale": st in stale,
                        "passed": st in state.get("passed", {}), "current": ros.current_stage(state) == st,
                        "approved_at": state.get("approvals", {}).get(st, {}).get("at", ""),
                        "checklist": checklists.get(st, []),
                        "packet": ros.packet_rel(st), "packet_exists": packet.is_file(),
                        "command": f"rosctl approve {st}"})
        prop_was_approved = bool(state.get("proposal_approval"))
        manifest_entries = ros.read_manifest(root)[0]
        prop_ok = prop_was_approved and ros.check_proposal_lock(root, state, manifest_entries).ok
        out.insert(2, {"stage": "proposal", "name": "Proposal (the approved text is locked by its fingerprint)",
                       "approved": prop_ok, "was_approved": prop_was_approved,
                       "stale": prop_was_approved and not prop_ok, "passed": prop_ok,
                       "current": ("literature" in state.get("approvals", {}) and not prop_ok),
                       "approved_at": (state.get("proposal_approval") or {}).get("at", ""),
                       "checklist": [], "packet": "", "packet_exists": False, "command": "rosctl approve proposal"})
        return 200, {"approvals": out, "note": "Approvals are typed by you in a secure window. The app cannot approve."}

    def _checklists(self, root: Path) -> Dict[str, List[dict]]:
        """effective_checklist for every stage in one pass (the override check reads the whole manifest once)."""
        ros = self.ros
        items: Dict[str, Dict[str, str]] = {}
        for r in ros.load_controls(root):
            if r.get("kind") == "human":
                items.setdefault(r.get("stage", ""), {})[r["control_id"]] = r["description"]
        for row in ros.checklist_overrides(root)[0]:
            bucket = items.setdefault(row["stage"], {})
            if row["action"] == "add":
                bucket[row["item_id"]] = row["text"]
            else:
                bucket.pop(row["item_id"], None)
        return {st: [{"id": k, "text": v} for k, v in d.items()] for st, d in items.items()}

    def catalog(self, q, b):
        return 200, {**public_catalog(), "stages": list(self.ros.STAGES),
                     "stage_names": dict(self.ros.STAGE_NAMES)}

    def guide_view(self, q, b):
        return 200, self.guide

    # ---- actions
    def start_job(self, q, b):
        action = find_action(str(b.get("action", "")))
        if not action.get("no_project"):
            self.need_root()
        values = validate(action, b.get("values") or {}, list(self.ros.STAGES))
        args = action["argv"](values)
        kind = "app-" + action["id"] if action.get("app") else "os"  # a second app is a server: its own slot
        job = self.jobs.start(action["label"], [sys.executable, str(ROSCTL), *args], self.root, kind)
        return 200, job.summary()

    def secure_window(self, q, b):
        """Open a terminal for an owner-only decision. Nothing is recorded here: the owner types it there."""
        root = self.need_root()
        action = find_action(str(b.get("action", "")), human=True)
        values = validate(action, b.get("values") or {}, list(self.ros.STAGES))
        argv = [sys.executable, str(ROSCTL), *action["argv"](values)]
        banner = ["Q1 Research OS - your decision", f"Project: {root}", f"Action: {action['label']}",
                  "Read each question and answer it yourself. Nothing is recorded unless you confirm."]
        try:
            _, cmd = terminal_script(root, argv, "Q1 Research OS - your decision", banner)
        except ValueError as exc:  # e.g. Linux or WSL without a terminal emulator: say exactly what to type instead
            raise ValueError(f"{exc}. Or open any terminal in {root} and type: {display_command(argv)}") from exc
        self.launcher(cmd)
        return 200, {"opened": True, "command": display_command(argv)}

    def job_list(self, q, b):
        return 200, {"jobs": self.jobs.listing()}

    def job_output(self, q, b):
        return 200, self.jobs.output((q.get("id") or [""])[0], int((q.get("since") or ["0"])[0] or 0))

    def job_stop(self, q, b):
        self.jobs.stop(str(b.get("id", "")))
        return 200, {"ok": True}

    # ---- AI assistants
    def agents(self, q, b):
        lang = (q.get("lang") or ["en"])[0]
        root = self.root
        prompt = ""
        if root:
            state = self.ros.load_state(root)
            stage = self.ros.current_stage(state)
            if stage != "DONE":
                prompt = self._prompt(stage, state, "")
        return 200, {"agents": detect_agents(root, self.which), "prompt": prompt, "lang": lang,
                     "checkpoint": self._checkpoint(root),
                     "project": str(root) if root else None}

    def _checkpoint(self, root: Optional[Path]) -> Optional[dict]:
        cp = load_checkpoint(root)
        if root and cp and cp.get("status") == "running" and not self.jobs.busy("agent"):
            cp = save_checkpoint(root, {**cp, "status": "stopped_error",
                                        "reason": "the Studio was closed while the AI was working"})
        return cp

    def _prompt(self, stage: str, state: dict, extra: str) -> str:
        ros = self.ros
        root = self.need_root()
        row = next(r for r in ros.read_csv(ros.FRAMEWORK_ROOT / "core" / "STAGES.csv") if r["id"] == stage)
        learned = ros.roshermes.applicable_lessons_prompt(root, stage=stage) if hasattr(ros, "roshermes") else []
        wp = ros.roslang.effective_writing_profile(root, state) if hasattr(ros, "roslang") else state.get("writing_profile")
        return agent_prompt(root, stage, ros.STAGE_NAMES[stage], self.stage_guide(stage),
                            f"q1-pipeline/stages/{row['playbook']} in the project's skills folder "
                            "(.claude/skills, .agent/skills or .agents/skills)",
                            self.saved_blockers(state, stage), extra, learned_lessons=learned,
                            writing_profile=wp)

    def agent_task(self, q, b):
        root = self.need_root()
        state = self.ros.load_state(root)
        stage = str(b.get("stage") or self.ros.current_stage(state))
        if stage not in self.ros.STAGES:
            raise ValueError("unknown stage")
        # Preview only: browsing stages must not arm the C128 reading gate. It is armed in _dispatch_context(), when
        # the task is really handed to an AI (Open / Run in background).
        rc = self.ros.roscontext
        manifest = rc.build_reading_manifest(root, stage, state)
        extra = str(b.get("extra", ""))
        prompt = self._prompt(stage, state, extra)
        if b.get("handed_over"):  # the researcher copies the task into another AI's chat
            self._dispatch_context(root, stage, prompt)
        return 200, {
            "prompt": prompt,
            "context_manifest": rc.manifest_path(root, stage).relative_to(root).as_posix(),
            "manifest_files": [item["path"] for item in manifest.get("files", [])],
        }

    def _dispatch_context(self, root: Path, stage: str, prompt: str) -> None:
        """An AI task is being dispatched: write the stage's reading manifest, which arms C128 for that stage. Not for
        human_review, where only the researcher edits the manuscript and an AI gets no task to run."""
        if not prompt.strip() or stage not in self.ros.STAGES or stage == "human_review":
            return
        self.ros.roscontext.write_manifest(root, stage, self.ros.load_state(root))

    def _agent(self, aid: str) -> dict:
        for a in detect_agents(self.root, self.which):
            if a["id"] == aid:
                full = next(x for x in AGENTS if x["id"] == aid)
                return {**full, **a}
        raise ValueError("unknown assistant")

    def agent_open(self, q, b):
        root = self.need_root()
        agent = self._agent(str(b.get("agent", "")))
        prompt = str(b.get("prompt", ""))
        self._dispatch_context(root, str(b.get("stage", "")), prompt)
        try:
            cmd = agent_window(agent, root, prompt)
        except ValueError as exc:
            raise ValueError(f"{exc}. Or start {agent['name']} yourself in {root} and paste the task (Copy button)") from exc
        paste = agent["kind"] == "ide" and bool(prompt)
        copied = paste and copy_text(prompt)
        self.launcher(cmd)
        return 200, {"opened": True, "paste": paste, "copied": copied}

    def agent_background(self, q, b):
        root = self.need_root()
        agent = self._agent(str(b.get("agent", "")))
        prompt = str(b.get("prompt", ""))
        if not prompt.strip():
            raise ValueError("the task is empty")
        self._dispatch_context(root, str(b.get("stage", "")), prompt)
        return 200, self._run_brain(root, agent, prompt, prompt, str(b.get("stage", "")))

    def _run_brain(self, root: Path, agent: dict, prompt: str, task: str, stage: str) -> dict:
        state = self.ros.load_state(root)
        stage = stage if stage in self.ros.STAGES else self.ros.current_stage(state)
        old = load_checkpoint(root) or {}
        cp = save_checkpoint(root, {"stage": stage, "agent": agent["id"], "agent_name": agent["name"], "status": "running",
                                    "task": task, "started": time.time(), "tail": old.get("tail", []),
                                    "history": (old.get("history", []) + [{"agent": agent["name"], "at": time.time()}])[-20:]})
        job = self.jobs.start(f"{agent['name']}: background task", agent_background_argv(agent, prompt, root), root, "agent",
                              env=agent_env(), on_end=lambda j: finish_checkpoint(root, cp, list(j.lines), j.code))
        return job.summary()

    def agent_resume(self, q, b):
        """Resume with the same brain, or hot-switch to another, from the saved checkpoint."""
        root = self.need_root()
        cp = load_checkpoint(root)
        if not cp:
            raise ValueError("there is no saved checkpoint for this project")
        if self.jobs.busy("agent"):
            raise ValueError("an assistant is still running; stop it in Activity first")
        agent = self._agent(str(b.get("agent") or cp.get("agent", "")))
        prompt = resume_prompt(cp, cp.get("task", ""))
        if b.get("mode") == "open" or not agent.get("can_background"):
            save_checkpoint(root, {**cp, "agent": agent["id"], "agent_name": agent["name"], "status": "open_in_window",
                                   "history": (cp.get("history", []) + [{"agent": agent["name"], "at": time.time()}])[-20:]})
            paste = agent["kind"] == "ide"
            copied = paste and copy_text(prompt)
            self.launcher(agent_window(agent, root, prompt))
            return 200, {"opened": True, "agent": agent["name"], "paste": paste, "copied": copied, "prompt": prompt}
        return 200, {"job": self._run_brain(root, agent, prompt, cp.get("task", ""), cp.get("stage", "")),
                     "agent": agent["name"]}

    def agent_checkpoint_clear(self, q, b):
        clear_checkpoint(self.need_root())
        return 200, {"cleared": True}

    # ---- projects
    def projects(self, q, b):
        prefs = load_prefs()
        rows = []
        for p in prefs.get("recent", []):
            path = Path(p)
            row = {"path": p, "name": path.name, "exists": is_project(path), "current": str(self.root) == p}
            if row["exists"]:
                try:
                    version, damaged = self._state_version(path)
                    if damaged:
                        row["damaged"] = True
                    elif version < self.ros.STATE_VERSION:
                        raw_st = json.loads((path / self.ros.STATE_FILE).read_text(encoding="utf-8"))
                        row.update({"stage": "needs_migration", "passed": len(raw_st.get("passed", {})),
                                    "needs_migration": True})
                    else:
                        st = self.ros.load_state(path)
                        row.update({"stage": self.ros.current_stage(st), "passed": len(st.get("passed", {}))})
                except (OSError, ValueError, SystemExit):
                    row["exists"] = False
            rows.append(row)
        deep = sorted(d.name for d in (self.ros.FRAMEWORK_ROOT / "domains").iterdir() if d.is_dir())
        reg = sorted(k for k in self.ros.load_disciplines(self.ros.FRAMEWORK_ROOT) if k not in deep)
        domains = [*deep, *reg]
        return 200, {"projects": rows, "current": str(self.root) if self.root else None, "domains": domains,
                     "home": str(Path.home())}

    def project_open(self, q, b):
        path = Path(str(b.get("path", ""))).expanduser()
        if not is_project(path):
            raise ValueError("that folder is not a Q1 Research OS project (no .ros/state.json). Use 'New project'.")
        self.root = path.resolve()
        self._stale = None
        remember_project(self.root)
        return 200, {"project": str(self.root)}

    def project_create(self, q, b):
        parent = Path(str(b.get("parent", ""))).expanduser()
        name = str(b.get("name", "")).strip()
        track = str(b.get("track", ""))
        domain = str(b.get("domain", "_template")) or "_template"
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,80}", name):
            raise ValueError("use letters, digits, spaces, dots, dashes or underscores for the project name")
        if track not in {"A", "B"}:
            raise ValueError("choose track A or B")
        if not parent.is_absolute():
            raise ValueError("write the full path of the folder, or choose it with Browse")
        if not parent.parent.is_dir():
            raise ValueError(f"the folder {parent.parent} does not exist. Choose another folder with Browse")
        valid_dom = bool(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,63}", domain)) and ".." not in domain
        if not valid_dom or (not (self.ros.FRAMEWORK_ROOT / "domains" / domain).is_dir()
                             and domain not in self.ros.load_disciplines(self.ros.FRAMEWORK_ROOT)):
            raise ValueError("unknown domain pack")
        target = parent / name
        if target.exists() and any(target.iterdir()):
            raise ValueError("that folder already exists and is not empty")
        out = subprocess.run([sys.executable, str(ROSCTL), "init", str(target), "--track", track, "--domain", domain],
                             stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=300)
        if out.returncode != 0 or not is_project(target):
            raise ValueError((out.stdout + out.stderr).strip()[-1500:] or "init failed")
        self.root = target.resolve()
        self._stale = None
        remember_project(self.root)
        return 200, {"project": str(self.root), "log": out.stdout[-3000:]}

    def project_forget(self, q, b):
        prefs = load_prefs()
        prefs["recent"] = [p for p in prefs.get("recent", []) if p != str(b.get("path", ""))]
        save_prefs(prefs)
        return 200, {"ok": True}

    # ---- the computer
    def pick(self, q, b):
        kind = "folder" if b.get("kind") == "folder" else "file"
        return 200, {"path": pick_path(kind)}

    def open_file(self, q, b):
        path = self.inside(str(b.get("rel", "")))
        if not path.exists():
            raise ValueError(f"{b.get('rel')} does not exist yet: the AI (or you) makes it in this step")
        open_path(path, bool(b.get("reveal")))
        return 200, {"ok": True}

    def clipboard(self, q, b):
        return 200, {"copied": copy_text(str(b.get("text", "")))}

    def shortcut(self, q, b):
        return 200, {"path": str(make_shortcut())}

    # ---- settings
    def settings(self, q, b):
        rc = self.ros.rosconfig
        keys = []
        for key, (env, secret, what) in rc.KEYS.items():
            value = rc.get(key)
            keys.append({"key": key, "what": what, "secret": secret, "set": bool(value), "shown": rc.shown(key, value),
                         "from_env": bool(os.environ.get(env)), "env": env})
        return 200, {"keys": keys, "hermes": self.ros.rosapps.hermes_enabled(), "platform": platform_name(),
                     "version": self.ros.VERSION, "python": sys.version.split()[0],
                     "framework": str(self.ros.FRAMEWORK_ROOT), "config_file": str(rc.config_path())}

    def settings_save(self, q, b):
        rc = self.ros.rosconfig
        key, value = str(b.get("key", "")), str(b.get("value", ""))
        values = rc.load()
        if value:
            values[key] = rc.validate(key, value)
        elif key in rc.KEYS:
            values.pop(key, None)
        else:
            raise ValueError("unknown setting")
        rc.save(values)
        return 200, {"ok": True}

    def hermes_switch(self, q, b):
        self.ros.rosapps.set_hermes(bool(b.get("on")))
        return 200, {"enabled": self.ros.rosapps.hermes_enabled()}

    def _install_results(self) -> Dict[str, str]:
        """{tool: result and reason} of the last 'Install what is missing' of this session."""
        job = next((self.jobs.jobs[j] for j in reversed(self.jobs.order)
                    if self.jobs.jobs[j].label == find_action("setup-install")["label"]), None)
        text = "\n".join(job.lines) + "\n" if job else ""
        return {m[1]: m[2].strip() for m in re.finditer(r"^  install (\S+): (.*?)(?=^\[\d+/|^  verify |^RESULT|\Z)", text, re.M | re.S)}

    def tools(self, q, b):
        rows, last = [], self._install_results()
        for r in self.ros.rossetup.load_tools(self.ros.FRAMEWORK_ROOT):
            found = bool(r["check"]) and bool(self.which(r["check"]))
            rows.append({"id": r["id"], "group": r["group"], "purpose": r["purpose"], "check": r["check"],
                         "step": self.ros.rossetup.manual_step(r),
                         "auto": self.ros.rossetup.can_install(r, self.ros.FRAMEWORK_ROOT, self.which),
                         "last": last.get(r["id"], ""), "found": found, "service": not r["check"], "cost": r["cost"], "login": r["login"]})
        return 200, {"tools": rows}

    # ---- Hermes inside the Studio
    def hermes_preview(self, q, b):
        rosapps = self.ros.rosapps
        state = self.ros.load_state(self.root) if self.root else {}
        bundles = rosapps.bundle_from_blocked(state, self.ros.VERSION)
        return 200, {"enabled": rosapps.hermes_enabled(), "bundles": bundles,
                     "bytes": [rosapps.bundle_bytes(x) for x in bundles]}

    def hermes_save(self, q, b):
        rosapps = self.ros.rosapps
        wanted = str(b.get("id", ""))
        state = self.ros.load_state(self.root) if self.root else {}
        for bundle in rosapps.bundle_from_blocked(state, self.ros.VERSION):  # rebuilt here: the page sends only an id
            if bundle["id"] == wanted:
                return 200, {"saved": str(rosapps.save_bundle(bundle))}
        raise ValueError("no such bundle in the current preview")

    def hermes_describe(self, q, b):
        rosapps = self.ros.rosapps
        bundle = rosapps.make_bundle(version=self.ros.VERSION, command=str(b.get("command", ""))[:300],
                                     message=str(b.get("message", ""))[:4000])
        if b.get("save"):
            if bundle["id"] != b.get("id"):
                raise ValueError("the text changed after the preview; preview again")
            return 200, {"saved": str(rosapps.save_bundle(bundle))}
        return 200, {"bundle": bundle, "bytes": rosapps.bundle_bytes(bundle)}

    def hermes_learning(self, q, b):
        rh = self.ros.roshermes
        store = rh.load_rules_store()
        pin = rh.read_project_pin(self.root)
        return 200, {
            "lessons_dir": str(rh.lessons_dir()),
            "lessons": rh.load_lessons()[-100:][::-1],
            "proposals": list(rh.load_proposals().values()),
            "active_rules": rh.signed_rules()[0],
            "rule_set_version": store.get("version", 0),
            "pinned": pin is not None,
            "pinned_version": (pin or {}).get("rule_set_version") if pin else None,
        }

    def hermes_learn(self, q, b):
        rh = self.ros.roshermes
        min_r = max(1, int(b.get("min_repeats", 2) or 2))
        lesson = rh.record_lesson(
            guidance=str(b.get("guidance", "")),
            before=str(b.get("before", "")),
            after=str(b.get("after", "")),
            stage=str(b.get("stage", "*")),
            file_rel=str(b.get("file", "")),
            category=str(b.get("category", "")),
            discipline=str(b.get("discipline", "*")),
            journal=str(b.get("journal", "*")),
            pattern=str(b.get("pattern", "")),
            kind=str(b.get("kind", "lint") or "lint"),
        )
        proposals = rh.propose_rules(min_repeats=min_r)
        return 200, {"lesson": lesson, "proposals": proposals}

    def hermes_propose(self, q, b):
        min_r = max(1, int(b.get("min_repeats", 2) or 2))
        return 200, {"proposals": self.ros.roshermes.propose_rules(min_repeats=min_r)}

    def routes(self) -> Dict[Tuple[str, str], Callable]:
        # Route names avoid approval words on purpose (tests check it): nothing here approves, freezes or submits.
        return {
            ("GET", "/api/overview"): self.overview,
            ("GET", "/api/stage"): self.stage_detail, ("GET", "/api/doc"): self.doc,
            ("GET", "/api/next"): self.checks_now, ("GET", "/api/reader"): self.reader,
            ("GET", "/api/runs"): self.runs, ("GET", "/api/approvals"): self.approvals,
            ("GET", "/api/catalog"): self.catalog, ("GET", "/api/guide"): self.guide_view,
            ("POST", "/api/jobs/start"): self.start_job, ("GET", "/api/jobs"): self.job_list,
            ("GET", "/api/job"): self.job_output, ("POST", "/api/jobs/stop"): self.job_stop,
            ("POST", "/api/secure-window"): self.secure_window,
            ("GET", "/api/agents"): self.agents, ("POST", "/api/agents/task"): self.agent_task,
            ("POST", "/api/agents/open"): self.agent_open, ("POST", "/api/agents/run"): self.agent_background,
            ("POST", "/api/agents/resume"): self.agent_resume, ("POST", "/api/agents/checkpoint/clear"): self.agent_checkpoint_clear,
            ("GET", "/api/projects"): self.projects, ("POST", "/api/projects/open"): self.project_open,
            ("POST", "/api/projects/create"): self.project_create, ("POST", "/api/projects/forget"): self.project_forget,
            ("POST", "/api/pick"): self.pick, ("POST", "/api/open"): self.open_file,
            ("POST", "/api/clipboard"): self.clipboard, ("POST", "/api/shortcut"): self.shortcut,
            ("GET", "/api/settings"): self.settings, ("POST", "/api/settings"): self.settings_save,
            ("POST", "/api/hermes/switch"): self.hermes_switch, ("GET", "/api/tools"): self.tools,
            ("POST", "/api/hermes/preview"): self.hermes_preview, ("POST", "/api/hermes/save"): self.hermes_save,
            ("POST", "/api/hermes/describe"): self.hermes_describe,
            ("GET", "/api/hermes/learning"): self.hermes_learning, ("POST", "/api/hermes/learn"): self.hermes_learn,
            ("POST", "/api/hermes/propose"): self.hermes_propose,
        }
