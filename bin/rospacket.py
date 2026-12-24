"""Human review packets (v2 P6): what the owner decides at each approval, the evidence, the open risks, the questions a
journal reviewer is likely to ask with an answer template, and the project's checklist overrides. English and Bangla."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Dict, List, Tuple

import rosio
from rosstages import *  # noqa: F401,F403  (layered: ... <- stages <- packet <- rosctl)

PACKET_FP_RE = re.compile(r"<!-- packet-fingerprint: ([0-9a-f]{64}) -->")
OPEN_LABEL_RE = re.compile(r"\[(HYPOTHESIS|UNKNOWN)\]")

DECISION: Dict[str, Tuple[str, str]] = {
    "understanding": (
        "You confirm that you understand the field well enough to direct this study: its core concepts, main methods "
        "and open debates, explained in your own words and checked by an independent examiner.",
        "আপনি নিশ্চিত করছেন যে এই গবেষণা পরিচালনার মতো করে বিষয়টি আপনি বোঝেন: মূল ধারণা, প্রধান পদ্ধতি আর চলমান "
        "বিতর্ক আপনি নিজের ভাষায় ব্যাখ্যা করেছেন, আর একজন স্বাধীন examiner তা যাচাই করেছেন।"),
    "literature": (
        "You accept the search, the closest work and the novelty verdict. Everything after this builds on the claim "
        "that the gap is real.",
        "আপনি literature search, সবচেয়ে কাছের গবেষণাগুলো আর novelty-র রায় মেনে নিচ্ছেন। এর পরের সব কাজ এই দাবির "
        "ওপর দাঁড়াবে যে gap-টি সত্যিই আছে।"),
    "protocol": (
        "You freeze the protocol: hypotheses, design, data, analysis plan and decision rules. After approval it can "
        "change only under '## Deviations', and every deviation is reported.",
        "আপনি protocol স্থির (freeze) করছেন: hypothesis, design, data, analysis plan আর decision rule। Approval-এর "
        "পর এটি শুধু '## Deviations' অংশে বদলানো যাবে, আর প্রতিটি পরিবর্তন রিপোর্ট করতে হবে।"),
    "review": (
        "You accept that the manuscript survived the adversarial review: every major issue is resolved or justified, "
        "and you checked sampled numbers and claims against their sources yourself.",
        "আপনি মেনে নিচ্ছেন যে manuscript কঠোর review পার হয়েছে: প্রতিটি major issue সমাধান বা যুক্তিসহ ব্যাখ্যা করা "
        "হয়েছে, আর নমুনা হিসেবে বাছাই করা সংখ্যা ও দাবি আপনি নিজে মূল source-এর সাথে মিলিয়ে দেখেছেন।"),
    "human_review": (
        "You personally read and revised the final manuscript, reviewed all figures, captions, tables, and AI "
        "suggestions in your own editor, and freeze this exact manuscript as the submission candidate.",
        "আপনি নিজে চূড়ান্ত পাণ্ডুলিপি পড়ে ও সম্পাদনা করে সব ছবি, ক্যাপশন, টেবিল ও AI পরামর্শ যাচাই করেছেন, "
        "এবং এই হুবহু পাণ্ডুলিপিটি submission-এর জন্য স্থির (freeze) করছেন।"),
    "submission": (
        "You confirm the package can go to the journal under your name: statements are true, the journal is verified, "
        "every rendered page is clean, and the AI declaration is accurate. You submit it yourself.",
        "আপনি নিশ্চিত করছেন যে এই package আপনার নামে journal-এ পাঠানো যায়: সব বিবৃতি সত্য, journal যাচাই করা, "
        "render করা প্রতিটি page পরিষ্কার, আর AI ব্যবহারের ঘোষণা সঠিক। Submit আপনি নিজে করবেন।"),
    "revision": (
        "You sign the revised paper and the response to the reviewers: every change since the journal's letter is yours. "
        "You send them yourself.",
        "আপনি সংশোধিত পেপার ও reviewer-দের উত্তরে স্বাক্ষর করছেন: journal-এর চিঠির পরের প্রতিটি বদল আপনার। পাঠাবেন আপনি নিজে।"),
}

QUESTIONS: Dict[str, List[Tuple[str, str]]] = {
    "understanding": [
        ("What is the central debate in this field, and where does your study stand in it?",
         "এই ক্ষেত্রের মূল বিতর্ক কী, আর আপনার গবেষণা তার কোন দিকে দাঁড়ায়?"),
        ("Why is the method you plan to use the standard (or a justified alternative) for this question?",
         "এই প্রশ্নের জন্য আপনার পরিকল্পিত পদ্ধতি কেন প্রচলিত পদ্ধতি (বা যুক্তিসঙ্গত বিকল্প)?"),
        ("Which key terms could a reader from a neighbouring field misread?",
         "পাশের কোনো ক্ষেত্রের পাঠক কোন মূল শব্দগুলো ভুল বুঝতে পারেন?"),
    ],
    "literature": [
        ("What exactly is new compared with the three closest papers?",
         "সবচেয়ে কাছের তিনটি paper-এর তুলনায় ঠিক কোন জিনিসটি নতুন?"),
        ("Could the gap be an artefact of the search (missing databases, languages, grey literature)?",
         "Gap-টি কি search-এর ঘাটতির ফল হতে পারে (বাদ পড়া database, ভাষা, grey literature)?"),
        ("Which published evidence argues against your idea, and how do you answer it?",
         "প্রকাশিত কোন প্রমাণ আপনার ধারণার বিপক্ষে যায়, আর তার উত্তর কী?"),
    ],
    "protocol": [
        ("Why does this design answer the question, and which confounders remain?",
         "এই design কেন প্রশ্নটির উত্তর দেয়, আর কোন confounder এখনো থেকে যায়?"),
        ("How was the sample size justified, and what is the experimental unit?",
         "Sample size কীভাবে ঠিক করা হলো, আর experimental unit কী?"),
        ("Which result would count as a failure of the main hypothesis?",
         "কোন ফলাফল পেলে মূল hypothesis ব্যর্থ বলে ধরা হবে?"),
    ],
    "review": [
        ("Do the conclusions go beyond what the data and design support?",
         "সিদ্ধান্তগুলো কি data আর design যতটুকু সমর্থন করে তার বাইরে চলে গেছে?"),
        ("Were all analyses, including failed and exploratory ones, disclosed?",
         "ব্যর্থ ও exploratory analysis-সহ সব analysis কি প্রকাশ করা হয়েছে?"),
        ("Can an independent group reproduce every number from the shared code and data?",
         "শেয়ার করা code আর data থেকে একটি স্বাধীন দল কি প্রতিটি সংখ্যা আবার বের করতে পারবে?"),
        ("How do the limitations change the interpretation of the main result?",
         "Limitation-গুলো মূল ফলাফলের ব্যাখ্যাকে কীভাবে বদলায়?"),
    ],
    "human_review": [
        ("Did you personally read every section, figure caption, table, and limitation in the final manuscript?",
         "আপনি কি চূড়ান্ত পাণ্ডুলিপির প্রতিটি অনুচ্ছেদ, ছবির ক্যাপশন, টেবিল ও সীমাবদ্ধতা নিজে পড়ে দেখেছেন?"),
        ("Were all AI suggestions in HUMAN_REVIEW_SUGGESTIONS_rN.md evaluated by you (never auto-applied)?",
         "HUMAN_REVIEW_SUGGESTIONS_rN.md-এর প্রতিটি AI পরামর্শ কি আপনি নিজে যাচাই করে সিদ্ধান্ত নিয়েছেন?"),
        ("Are you ready to freeze this exact manuscript and stand behind every word under your name?",
         "আপনি কি এই হুবহু পাণ্ডুলিপিটি স্থির করে নিজের নামে প্রতিটি শব্দের দায় নিতে প্রস্তুত?"),
    ],
    "submission": [
        ("Why is this journal the right venue, and does the paper meet every author guideline?",
         "এই journal কেন সঠিক জায়গা, আর paper কি প্রতিটি author guideline মানে?"),
        ("Are the ethics, data-availability, funding and AI-use statements complete and true?",
         "Ethics, data availability, funding আর AI ব্যবহারের বিবৃতিগুলো কি সম্পূর্ণ ও সত্য?"),
        ("Is any text, figure or table too close to previously published work?",
         "কোনো লেখা, figure বা table কি আগে প্রকাশিত কাজের খুব কাছাকাছি?"),
    ],
    "revision": [
        ("Does each answer reply to what the reviewer really asked, and does the paper now say what the answer claims?",
         "প্রতিটি উত্তর কি reviewer আসলে যা চেয়েছেন তারই জবাব, আর উত্তরে যা বলা হয়েছে পেপারে কি এখন তা-ই লেখা আছে?"),
        ("Which change alters a result or a conclusion, and do you agree with it?",
         "কোন বদলটি কোনো ফল বা সিদ্ধান্ত পাল্টায়, আর আপনি কি তার সঙ্গে একমত?"),
    ],
}


def packet_rel(stage: str) -> str:
    return f"review/PACKET_{stage}.md"


def packet_fingerprint(root: Path, stage: str) -> str:
    """Changes whenever anything the packet reports on changes: the approved inputs, the checklist, overrides, issues."""
    def sha(rel: str) -> str:
        return sha256_file(root / rel) if (root / rel).is_file() else ""
    body = {"inputs": fingerprint(root, approval_window(stage)), "checklist": effective_checklist(root, stage),
            "overrides": sha(OVERRIDES), "issues": sha("review/ISSUES.csv")}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()


def packet_refusal(root: Path, stage: str) -> str:
    """'' when the packet exists and matches the current project; otherwise why approval must wait. [C97]"""
    m = PACKET_FP_RE.search(read_text(root / packet_rel(stage)))
    if not m:
        return f"{packet_rel(stage)} is missing: run `rosctl packet {stage}` and read it before approving"
    if m.group(1) != packet_fingerprint(root, stage):
        return f"{packet_rel(stage)} is out of date (the project changed since): run `rosctl packet {stage}` again"
    return ""


_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


def _strip_html_comments(text: str) -> str:
    return _HTML_COMMENT_RE.sub("", text)


def _summarize_packet_inputs(fp: Dict[str, str], max_flat: int = 50) -> List[str]:
    """Render fingerprinted files concisely; group large fan-out subtrees instead of dumping 50k+ lines."""
    if len(fp) <= max_flat:
        return [f"- `{rel}` sha256 {h[:12]}" for rel, h in sorted(fp.items())]
    grouped: Dict[str, List[Tuple[str, str]]] = {}
    singles: List[Tuple[str, str]] = []
    for rel, h in sorted(fp.items()):
        if rel.startswith("dir:"):
            singles.append((rel, h))
        elif "/" in rel:
            parts = rel.split("/")
            bucket = "/".join(parts[:2]) + "/" if len(parts) >= 3 else parts[0] + "/"
            grouped.setdefault(bucket, []).append((rel, h))
        else:
            singles.append((rel, h))
    lines: List[str] = [f"- `{rel}` {h[:28]}" if rel.startswith("dir:") else f"- `{rel}` sha256 {h[:12]}"
                        for rel, h in singles]
    for bucket, items in sorted(grouped.items()):
        if len(items) <= 5:
            lines += [f"- `{rel}` sha256 {h[:12]}" for rel, h in items]
        else:
            digest = hashlib.sha256("\n".join(f"{r}:{h}" for r, h in items).encode("utf-8")).hexdigest()[:12]
            lines.append(f"- `{bucket}*` ({len(items)} files, combined sha256 {digest})")
    return lines


def risk_lines(root: Path, stage: str, rep: Report) -> List[str]:
    out = [f"Gate warning: {w}" for w in rep.warnings]
    for st in approval_window(stage):
        rel = f"review/GAP_HUNT_{st}.md"
        clean = _strip_html_comments(read_text(root / rel))
        out += [f"Open gap ({rel}): {line.strip()}" for line in clean.splitlines()
                if OPEN_LABEL_RE.search(line)]
    if stage in {"review", "human_review", "submission"}:
        out += [f"Issue {r.get('issue_id')} ({r.get('severity')}, {r.get('status')}): {r.get('issue', '')[:120]}"
                for r in read_csv(root / "review/ISSUES.csv") if r.get("status", "").lower() != "resolved"]
    return out


def override_lines(root: Path) -> List[str]:
    """Every checklist override of the project, valid or not; packets and the final report show all of them."""
    valid, problems = checklist_overrides(root)
    out = [f"{r['timestamp_utc']} {r['by']} {r['action'].upper()} {r['item_id']} ({r['stage']}): "
           + (f"\"{r['text']}\"" if r["action"] == "add" else f"reason: \"{r['reason']}\"") for r in valid]
    return out + [f"INVALID (ignored, blocks the gate): {p}" for p in problems]


def packet_text(root: Path, state: dict, stage: str) -> Tuple[str, Report]:
    rep = run_stage_checks(root, state, stage)
    en, bn = DECISION[stage]
    fp = fingerprint(root, approval_window(stage))
    lines = [f"# Review packet: {stage} ({STAGE_NAMES[stage]})", "",
             f"<!-- packet-fingerprint: {packet_fingerprint(root, stage)} -->",
             f"Generated {now_utc()} by `rosctl packet {stage}`. Do not edit; re-generate it after any change.", "",
             "## 1. The decision / সিদ্ধান্ত", "", en, "", bn, "",
             "## 2. Evidence / প্রমাণ", "",
             f"Gate `{stage}`: **{'PASS' if rep.ok else 'FAIL: not ready for approval'}** "
             f"({len(rep.blockers)} blockers, {len(rep.warnings)} warnings).", ""]
    lines += [f"- BLOCKER: {b}" for b in rep.blockers]
    lines += ["", f"Files this approval judges ({len(fp)}; stages {', '.join(approval_window(stage))}):", ""]
    lines += _summarize_packet_inputs(fp)
    brief = read_text(root / rosloop.BRIEF) if stage == "understanding" and rosloop.project_track(state) == "A" else ""
    if brief:
        lines += ["", "Is this your own idea, in your own words? If an AI chose it, change it now. / এটি কি আপনার নিজের ভাবনা, "
                  "আপনার নিজের ভাষায়? AI বেছে দিয়ে থাকলে এখনই বদলান।", ""]
        lines += [f"> {x}" for x in brief.split("\n## ", 1)[-1].splitlines() if x.strip()]
    if stage == "literature":
        lines += ["", "The closest work, with the overlap the AI claims (is any of them closer to yours than it says?) / সবচেয়ে কাছের কাজ, "
                  "আর AI যতটা মিল আছে বলছে (কোনোটি কি আসলে আরও কাছের?):", ""]
        for r in read_csv(root / "literature/CLOSEST_WORK.csv"):
            read = re.match(r"ACCESS: ([\w-]+)", read_text(root / f"literature/text/{r.get('citekey')}.txt"))
            lines.append(f"- **{r.get('overlap_with_us')}** | {r.get('citekey')} ({r.get('year')}) {r.get('title')} | read: {read[1] if read else 'NOTHING'} | "
                         f"found: {r.get('key_result')}")
    if stage in {"review", "human_review", "submission"}:
        lines += ["", "Who wrote the reviews (H20) / কে review লিখেছে:", ""]
        lines += [f"- {x}" for x in rosreview.table_lines(rosreview.provenance(root, read_manifest(root)[0]))]
        lines += ["", "What a cold reader understood (C146) / নতুন পাঠক কী বুঝেছে:", ""]
        cold = latest_cold_read(root)[1]
        lines += [f"> {x}" for x in read_text(cold).splitlines() if x.strip()] if cold else ["- Nobody has read it yet."]
        lines += ["", "Is this your study? Where the reader is wrong, the title, abstract or Introduction is unclear. / "
                  "এটি কি আপনারই গবেষণা? পাঠক যেখানে ভুল বুঝেছে, সেখানে লেখা অস্পষ্ট।"]
    if stage in {"human_review", "submission"}:
        lines += ["", "The AI declaration: only you write it / AI declaration: শুধু আপনি লিখবেন", ""]
        lines += [f"- {x}" for x in ai_declaration_brief(root)]
    risks = risk_lines(root, stage, rep)
    lines += ["", "## 3. Risks still open / যে ঝুঁকি এখনো খোলা", ""]
    lines += [f"- {r}" for r in risks] or ["- None recorded. Ask yourself what a hostile reviewer would attack first."]
    lines += ["", "## 4. Questions a reviewer is likely to ask / reviewer-এর সম্ভাব্য প্রশ্ন", "",
              "Answer each for yourself, with the file and line that proves it (nothing you write here is kept). / প্রতিটির উত্তর নিজের ভাষায় "
              "লিখুন, সাথে প্রমাণের file ও line দিন।", ""]
    for n, (q_en, q_bn) in enumerate(QUESTIONS[stage], 1):
        lines += [f"{n}. {q_en}", f"   {q_bn}", "   - Answer / উত্তর:", "   - Evidence (file#line) / প্রমাণ:", ""]
    lines += ["## 5. Checklist you will confirm / যে checklist আপনি নিশ্চিত করবেন", ""]
    lines += [f"- [{cid}] {text}" for cid, text in effective_checklist(root, stage)]
    lines += ["", "## 6. Checklist overrides in this project / এই project-এর checklist পরিবর্তন", ""]
    lines += [f"- {o}" for o in override_lines(root)] or ["- None."]
    return "\n".join(lines) + "\n", rep


def write_packet(root: Path, state: dict, stage: str) -> Report:
    text, rep = packet_text(root, state, stage)
    path = root / packet_rel(stage)
    path.parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_write_text(path, text)
    return rep


FINAL_REPORT = "submission/FINAL_REPORT.md"
OPEN_GAP_RE = re.compile(r"\[(HYPOTHESIS|UNKNOWN)\]")


def ethics_audit(root: Path, state: dict) -> Report:
    """Licence and ethics of every dataset, participant ethics in primary-data mode, and the AI-use disclosure."""
    rep = Report("ethics")
    rows = read_csv(root / "ledgers/DATA_PROVENANCE.csv")
    protocol_words = words(read_text(root / "data/COLLECTION_PROTOCOL.md"))
    for r in rows:
        for msg in rosauto.provenance_problems(r, protocol_words):
            rep.block(msg)
    if "primary-data" in project_modes(state):
        rep.extend(check_participant_ethics(root, rows))
    rep.extend(check_ai_log(root))
    rep.extend(check_ai_declaration(root))
    return rep


def final_audit(root: Path, state: dict) -> List[Tuple[str, Report]]:
    """Before the final Word file: methodology, statistics, ethics, originality and reviewer audit, with the v4.x gates
    (hygiene, cleaning truth, statistical rigour and arithmetic, blind review, academic language, evaluation integrity).
    Inside gate_memo() a check the gate already ran is reused, not re-run. [C99]"""
    with gate_memo():
        parts = {"methodology": [check_execution(root, state), check_splits(root), check_code(root),
                                 check_analysis_hygiene(root), check_output_hygiene(root), check_cleaning_truth(root)],
                 "statistics": [check_stats(root), check_recompute(root), check_stats_rigor(root, strict_ci=True),
                                check_stats_math(root), check_ledger_integrity(root)],
                 "ethics": [ethics_audit(root, state), check_blind_review(root)],
                 "originality": [check_citations(root), check_language(root), check_academic_language(root, state),
                                 check_quick_leak(root)],  # check_citations includes check_bib
                 "reviewer": [check_review(root), check_reviewer_diversity(root), check_eval_integrity(root)]}
    out = []
    for name, reports in parts.items():
        rep = Report(name)
        for r in reports:
            rep.extend(r)
        out.append((name, rep))
    return out


def open_gap_items(root: Path) -> List[str]:
    """Gap-hunt items still labelled HYPOTHESIS or UNKNOWN: nobody has verified them."""
    return [f"{f.name}: {line.strip().lstrip('-').strip()}" for f in sorted((root / "review").glob("GAP_HUNT_*.md"))
            if f.name.upper() != "GAP_HUNT_TEMPLATE.MD"
            for line in _strip_html_comments(read_text(f)).splitlines() if OPEN_GAP_RE.search(line)]


FINDING_PREFIX_RE = re.compile(r"^(?:\[[^\]]+\]\s*)+")


def dedupe_findings(lines: List[str]) -> List[str]:
    """First occurrence of each finding. The gate and the final audit reach the same check through different reports,
    so one finding can differ only in its leading '[report]' tags."""
    seen, out = set(), []
    for line in lines:
        key = FINDING_PREFIX_RE.sub("", line)
        if key not in seen:
            seen.add(key)
            out.append(line)
    return out


def final_report_text(root: Path, state: dict, current: str, stale: List[str]) -> Tuple[str, int]:
    """Passed / failed / unverified / human action, from the gates, the final audit and the evidence chain. [C99]"""
    upto = STAGES[-1] if current == "DONE" else current
    with gate_memo():  # the gate and the final audit share one run of every memoized check
        gate = run_stage_checks(root, state, upto)
        audit = final_audit(root, state)
    render = check_render_report(root)
    entries, chain = read_manifest(root)
    passed, failed, unverified, human = [], [], [], []
    for st in STAGES:
        rec, appr = state.get("passed", {}).get(st), state.get("approvals", {}).get(st)
        if rec and st not in stale:
            passed.append(f"stage `{st}`: gate passed {rec.get('at', '?')}"
                          + (f"; approved by {appr.get('by', '?')} {appr.get('at', '?')}" if appr else ""))
        elif st in stale:
            failed.append(f"stage `{st}`: its inputs changed after it passed; run `rosctl change --reason \"...\"`")
        if st in APPROVAL_STAGES and not appr:
            human.append(f"approve `{st}` after reading `rosctl packet {st}` (`rosctl approve {st}`)")
        elif appr and (st in stale or [c for c in human_controls(root, st) if c not in appr.get("checklist", [])]):
            human.append(f"approve `{st}` again: its inputs or checklist changed since you approved (`rosctl approve {st}`)")
    failed += [f"gate `{upto}`: {b}" for b in gate.blockers]
    for name, rep in audit:
        if rep.ok:
            passed.append(f"final audit `{name}`: no blockers")
        failed += [f"final audit `{name}`: {b}" for b in rep.blockers]
    if render.ok:
        passed.append("render: every page of the final PDF was checked and none is flagged")
    else:
        failed += [f"render: {b}" for b in render.blockers]
    if chain:
        failed += [f"evidence chain: {p}" for p in chain]
    else:
        passed.append(f"evidence chain: intact ({len(entries)} manifest entries; `rosctl verify` for details)")
    warnings = gate.warnings + [w for _, rep in audit for w in rep.warnings] + render.warnings
    unverified += dedupe_findings(warnings)
    unverified += [f"open gap-hunt item: {g}" for g in open_gap_items(root)]
    human += [f"checklist override (your decision, keep it justified): {o}" for o in override_lines(root)]
    human.append("submit the paper yourself after your institution's similarity check; the framework never submits")
    lines = ["# Final report", "", f"Generated {now_utc()} by `rosctl report`. Current stage: {current}. "
             "Do not edit; re-generate it after any change.", ""]
    for title, items, empty in (("Passed", passed, "Nothing has passed yet."), ("Failed", failed, "None."),
                                ("Unverified", unverified, "None recorded."), ("Human action", human, "None.")):
        lines += [f"## {title} ({len(items)})", ""] + [f"- {i}" for i in items or [empty]] + [""]
    return "\n".join(lines), len(failed)
