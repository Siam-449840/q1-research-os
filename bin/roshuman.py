"""Q1 Research OS v4.0 — Stage `human_review` & Deep Revision Loop (stdlib only).

Implements C126 & H30:
- Auto-generates `review/HUMAN_REVIEW_BRIEF.md` (EN + BN) mapping every output folder/file, open review issues,
  what the researcher must check, and which files they edit directly.
- Enforces human-only editing during `human_review` [C126]: blocks AI edit markers, logged direct AI manuscript
  edits during `human_review`, unapproved script overwrites of `manuscript/*.md`, corrupt/missing baseline once
  `review` is approved, hand-forged `HUMAN_REVIEW_ROUNDS.csv`, and post-sign-off tampering of the frozen manuscript.
- `analyse_round()` diffs human edits across rounds (`r1, r2, ...`), records scrubbed structural Hermes local lessons
  (excluding PII-bearing Title Page & Cover Letter), re-runs all manuscript/integrity gates, logs
  `review/HUMAN_REVIEW_ROUNDS.csv`, and writes an AI-suggestions-only workspace `review/HUMAN_REVIEW_SUGGESTIONS_rN.md`.
- Human sign-off (`H30`) requires typing `I ACCEPT FINAL MANUSCRIPT` in a real human terminal and freezes the
  accepted manuscript SHA-256 as the submission candidate (cleared cleanly on `rosctl change` / `rosctl track set`).
"""

from __future__ import annotations

import csv
import difflib
import hashlib
import json
import os
import re
import secrets
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Tuple

import roshermes
from rosbase import (
    OUTPUT_MANIFEST,
    Report,
    now_utc,
    read_csv,
    read_text,
    sha256_file,
    words,
)
from roschecks import manuscript_files

BRIEF_REL = "review/HUMAN_REVIEW_BRIEF.md"
ROUNDS_REL = "review/HUMAN_REVIEW_ROUNDS.csv"
BASELINE_REL = ".ros/human_review_baseline.json"
SIGN_OFF_PHRASE = "I ACCEPT FINAL MANUSCRIPT"
ROUNDS_HEADER = [
    "round", "timestamp_utc", "files_changed", "lines_added", "lines_removed",
    "gate_blockers", "gate_warnings", "lessons_recorded", "suggestions_file", "status",
]

AI_EDIT_MARKER_RE = re.compile(
    r"<!--\s*(?:edited-by-ai|ai-edited|agent-edit)\s*-->|\[AI-EDITED\]|\[AGENT-EDIT\]",
    re.I,
)
DIRECT_AI_EDIT_RE = re.compile(
    r"\b(?:direct(?:ly)?\s+edit(?:ed|ing)?|rewrote|modified|overwrote|auto-?edit(?:ed|ing)?)\b.*\b(?:manuscript|draft|paper)\b"
    r"|\b(?:manuscript|draft)\b.*\b(?:direct(?:ly)?\s+edit(?:ed|ing)?|rewrote|modified)\b",
    re.I,
)
SUGGESTION_ONLY_RE = re.compile(r"\bsuggestions?\s*[- ]?only\b|\breview\s+suggestions\b|\bfeedback\s+only\b", re.I)
ALLOWED_MANUSCRIPT_CMDS = re.compile(r"^(?:python3?\s+\S*rosctl\.py|rosctl)\s+(?:sync-captions|declare-ai)\b")
PII_EXCLUDED_LEARN = {"submission/TITLE_PAGE.md", "submission/COVER_LETTER.md"}

FOLDER_PURPOSE: List[Tuple[str, str, str]] = [
    ("manuscript", "Main manuscript drafts (editable by you)", "মূল পাণ্ডুলিপির খসড়া (আপনি সরাসরি সম্পাদনা করবেন)"),
    ("manuscript/figures", "Generated publication figures (SVG/PDF/PNG)", "তৈরি করা ছবিসমূহ (SVG/PDF/PNG)"),
    ("manuscript/tables", "Generated tables from logged scripts", "লগ করা স্ক্রিপ্ট থেকে তৈরি টেবিল"),
    ("analysis", "Analysis & figure generation code + tests", "বিশ্লেষণ ও ছবি তৈরির কোড এবং টেস্ট"),
    ("results", "Code-generated numerical outputs (read-only evidence)", "কোড থেকে তৈরি সংখ্যার আউটপুট"),
    ("data", "Data cards, cleaning logs, raw & processed data", "ডেটা কার্ড, ক্লিনিং লগ, মূল ও প্রক্রিয়াজাত ডেটা"),
    ("ledgers", "Provenance, claims, citations, runs & AI usage logs", "সংখ্যা, দাবি, সাইটেশন, রান ও AI ব্যবহারের লগ"),
    ("submission", "Title page, highlights, cover letter, journal rules", "টাইটেল পেজ, হাইলাইটস, কভার লেটার ও জার্নালের নিয়ম"),
    ("review", "Adversarial reviews, issues, scorecard & human review files", "রিভিউ রিপোর্ট, ইস্যু, স্কোরকার্ড ও হিউম্যান রিভিউ ফাইল"),
]


def _atomic_write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{os.getpid()}.{secrets.token_hex(4)}.tmp")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def tracked_editable_files(root: Path) -> List[Path]:
    out: List[Path] = list(manuscript_files(root))
    for rel in ("ledgers/FIGURE_MANIFEST.csv", "submission/TITLE_PAGE.md",
                "submission/HIGHLIGHTS.md", "submission/COVER_LETTER.md"):
        p = root / rel
        if p.is_file():
            out.append(p)
    return out


def manuscript_snapshot(root: Path) -> Dict[str, object]:
    files: Dict[str, str] = {}
    for p in manuscript_files(root):
        files[p.relative_to(root).as_posix()] = sha256_file(p)
    combined = hashlib.sha256(json.dumps(files, sort_keys=True).encode("utf-8")).hexdigest()
    return {"files": files, "bundle_sha256": combined}


def freeze_manuscript(root: Path, state: dict) -> Dict[str, object]:
    snap = manuscript_snapshot(root)
    rounds = read_csv(root / ROUNDS_REL)
    return {
        "at": now_utc(),
        "round": len(rounds),
        "bundle_sha256": snap["bundle_sha256"],
        "files": snap["files"],
        "phrase": SIGN_OFF_PHRASE,
    }


def _output_manifest_count(root: Path) -> int:
    p = root / OUTPUT_MANIFEST
    if not p.is_file():
        return 0
    return len([ln for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()])


def _capture_baseline(root: Path) -> Dict[str, object]:
    snaps: Dict[str, Dict[str, str]] = {}
    for p in tracked_editable_files(root):
        rel = p.relative_to(root).as_posix()
        snaps[rel] = {"sha256": sha256_file(p), "text": read_text(p)}
    return {
        "started_utc": now_utc(),
        "ai_log_rows": len(read_csv(root / "ledgers/AI_USAGE_LOG.csv")),
        "output_manifest_rows": _output_manifest_count(root),
        "files": snaps,
    }


def load_baseline(root: Path) -> Optional[Dict[str, object]]:
    p = root / BASELINE_REL
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def write_brief(root: Path, state: dict, reset_baseline: bool = False) -> Path:
    """Generate `review/HUMAN_REVIEW_BRIEF.md` (EN + BN) and initialize `.ros/human_review_baseline.json`."""
    base_path = root / BASELINE_REL
    if reset_baseline or not base_path.is_file():
        _atomic_write_json(base_path, _capture_baseline(root))

    issues = read_csv(root / "review/ISSUES.csv")
    open_issues = [r for r in issues if r.get("status", "").strip().lower() != "resolved"]
    scores = read_csv(root / "review/Q1_SCORECARD.csv")
    editable = [p.relative_to(root).as_posix() for p in tracked_editable_files(root)]

    lines: List[str] = [
        "# Human Review Brief / হিউম্যান রিভিউ ব্রিফ",
        "",
        f"Generated: {now_utc()} (stage `human_review`).",
        "",
        "## 1. Your Role Now (Human-Only Editing) / এখন আপনার ভূমিকা (শুধু মানুষের সম্পাদনা)",
        "",
        "- **English:** Internal AI review is complete. From this point until you sign off, **only you** edit the manuscript "
        "and submission prose directly in your own editor. AI agents are restricted to suggestions-only in "
        "`review/HUMAN_REVIEW_SUGGESTIONS_rN.md` and cannot edit `manuscript/*.md` or sign off for you.",
        "- **বাংলা:** অভ্যন্তরীণ AI রিভিউ শেষ হয়েছে। এখন থেকে চূড়ান্ত সাইন-অফ পর্যন্ত **শুধু আপনি** আপনার এডিটরে পাণ্ডুলিপি "
        "সরাসরি সম্পাদনা করবেন। AI এজেন্ট কেবল `review/HUMAN_REVIEW_SUGGESTIONS_rN.md` ফাইলে পরামর্শ লিখতে পারবে, সরাসরি "
        "পাণ্ডুলিপি বদলাতে বা আপনার হয়ে অনুমোদন করতে পারবে না।",
        "",
        "## 2. What to Check Personally / নিজে যা যা যাচাই করবেন",
        "",
        "1. **Scientific claim accuracy & tone** — Do Conclusions stay strictly within the verified data and design?",
        "   *(বৈজ্ঞানিক দাবি ও ভাষা — সিদ্ধান্তগুলো কি যাচাইকৃত ডেটা ও ডিজাইনের সীমার মধ্যেই আছে?)*",
        "2. **Figures, tables & single-source captions** — Check every panel, axis unit, legend, colour palette, and `ledgers/FIGURE_MANIFEST.csv` caption.",
        "   *(ছবি, টেবিল ও ক্যাপশন — প্রতিটি প্যানেল, একক, লিজেন্ড এবং ক্যাপশন মিলিয়ে দেখুন।)*",
        "3. **Numbers, citations & limitations** — Spot-check headline numbers against `results/` and verify limitations are candid.",
        "   *(সংখ্যা, সাইটেশন ও সীমাবদ্ধতা — মূল সংখ্যাগুলো results/ ফোল্ডারের সাথে মিলিয়ে দেখুন।)*",
        "4. **AI declaration & ethics** — Verify `ledgers/AI_USAGE_LOG.csv` and the manuscript AI disclosure are truthful and accurate.",
        "   *(AI ঘোষণা ও এথিক্স — AI ব্যবহারের বিবৃতি সত্য ও নির্ভুল কি না দেখুন।)*",
        "",
        "## 3. Complete Map of Project Outputs / প্রজেক্টের সব আউটপুট ফোল্ডারের মানচিত্র",
        "",
        "| Folder | Files | Purpose (EN) | উদ্দেশ্য (বাংলা) |",
        "|---|---:|---|---|",
    ]
    for folder, en_desc, bn_desc in FOLDER_PURPOSE:
        d = root / folder
        count = sum(1 for f in d.rglob("*") if f.is_file()) if d.is_dir() else 0
        lines.append(f"| `{folder}/` | {count} | {en_desc} | {bn_desc} |")

    lines += ["", "### Key Files Produced / তৈরি করা প্রধান ফাইলসমূহ", ""]
    shown = 0
    for folder, _, _ in FOLDER_PURPOSE:
        d = root / folder
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*")):
            if p.is_file() and not p.name.startswith("."):
                rel = p.relative_to(root).as_posix()
                lines.append(f"- `{rel}` ({p.stat().st_size} bytes, sha256 `{sha256_file(p)[:12]}`)")
                shown += 1
                if shown >= 60:
                    break
        if shown >= 60:
            break

    lines += [
        "",
        "## 4. Review Summary / রিভিউ সারাংশ",
        "",
        f"- Total review issues logged: **{len(issues)}** (open: **{len(open_issues)}**).",
        f"- Q1 scorecard dimensions recorded: **{len(scores)}**.",
    ]
    for r in open_issues[:15]:
        lines.append(f"  - Open `{r.get('issue_id', '?')}` ({r.get('severity', '?')}): {r.get('issue', '')[:140]}")

    lines += [
        "",
        "## 5. Exact Files You Edit Directly / সরাসরি সম্পাদনার ফাইলসমূহ",
        "",
        *(f"- `{rel}`" for rel in (editable or ["manuscript/manuscript.md"])),
        "",
        "## 6. Multi-Round Workflow & Final Sign-Off / একাধিক রাউন্ড ও চূড়ান্ত সাইন-অফ",
        "",
        "1. Edit any file above in your own editor.",
        "2. Run `rosctl human-review analyse` — diffs your edits, teaches Hermes locally (scrubbed), re-runs all gates, "
        "and generates `review/HUMAN_REVIEW_SUGGESTIONS_rN.md` for AI suggestions-only.",
        "3. Review suggestions in `review/HUMAN_REVIEW_SUGGESTIONS_rN.md` (accept or reject each yourself) and repeat as many rounds as needed.",
        "4. Run `rosctl packet human_review` and read `review/PACKET_human_review.md`.",
        f"5. In your own terminal, run `rosctl approve human_review` (or `rosctl human-review sign-off`) and type exactly: **`{SIGN_OFF_PHRASE}`**.",
        "",
    ]
    target = root / BRIEF_REL
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines), encoding="utf-8")
    return target


def _verified_manifest(root: Path) -> Tuple[List[dict], List[str]]:
    """Read and hash-chain-verify ledgers/STAGE_MANIFEST.jsonl via rosstages.read_manifest."""
    import rosstages
    return rosstages.read_manifest(root)


def _latest_manifest_field(entries: List[dict], event: str, field: str) -> str:
    found = ""
    for e in entries:
        if e.get("event") == event and e.get(field):
            found = str(e[field])
    return found


def check_human_review_lock(root: Path, state: dict) -> Report:
    """Enforce human-only edits during human_review and manuscript freeze integrity after sign-off. [C126]"""
    rep = Report("human review lock")
    brief_text = read_text(root / BRIEF_REL)
    if words(brief_text) < 80:
        rep.block(
            f"{BRIEF_REL} missing or incomplete (< 80 words): run `rosctl human-review brief` before editing [C126]"
        )

    # 1) Block AI edit markers inside manuscript files
    for p in manuscript_files(root):
        txt = read_text(p)
        if AI_EDIT_MARKER_RE.search(txt):
            rep.block(
                f"{p.relative_to(root).as_posix()}: contains an AI-edit marker during human_review; "
                f"only the human researcher may edit manuscript files in this stage [C126]"
            )

    # 2) Fail-closed baseline check once `review` is approved or baseline exists
    base = load_baseline(root)
    if base is None:
        if "review" in state.get("approvals", {}) or (root / BASELINE_REL).exists():
            rep.block(f"{BASELINE_REL} is missing or corrupt: run `rosctl human-review brief` [C126]")
    else:
        ai_rows = read_csv(root / "ledgers/AI_USAGE_LOG.csv")
        prev_ai = int(base.get("ai_log_rows", 0))
        for idx, row in enumerate(ai_rows[prev_ai:], prev_ai + 1):
            purpose = str(row.get("purpose", ""))
            if DIRECT_AI_EDIT_RE.search(purpose) and not SUGGESTION_ONLY_RE.search(purpose):
                rep.block(
                    f"ledgers/AI_USAGE_LOG.csv row {idx}: logs direct AI manuscript edit ('{purpose[:80]}') "
                    f"during human_review; AI may only write suggestions to review/HUMAN_REVIEW_SUGGESTIONS_rN.md [C126]"
                )
        prev_out = int(base.get("output_manifest_rows", 0))
        om_path = root / OUTPUT_MANIFEST
        if om_path.is_file():
            om_lines = [ln for ln in om_path.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()]
            for ln in om_lines[prev_out:]:
                try:
                    entry = json.loads(ln)
                except ValueError:
                    continue
                cmd = str(entry.get("command", "")).strip()
                if ALLOWED_MANUSCRIPT_CMDS.match(cmd):
                    continue
                outputs = entry.get("outputs", {})
                if isinstance(outputs, dict):
                    touched_ms = [
                        k.replace("\\", "/") for k in outputs
                        if k.replace("\\", "/").startswith("manuscript/") and k.lower().endswith(".md")
                    ]
                    if touched_ms:
                        rep.block(
                            f"logged command '{cmd[:60]}' modified {', '.join(touched_ms)} during human_review; "
                            f"only the human researcher may edit manuscript prose in this stage [C126]"
                        )

    # 3) Verify STAGE_MANIFEST hash chain and HUMAN_REVIEW_ROUNDS.csv integrity (refuse forged rounds logs)
    entries, chain_problems = _verified_manifest(root)
    if chain_problems:
        rep.block(f"ledgers/STAGE_MANIFEST.jsonl hash chain broken ({chain_problems[0]}) [C126]")
    rounds_path = root / ROUNDS_REL
    rounds_rows = read_csv(rounds_path) if rounds_path.is_file() else []
    logged_rounds_sha = _latest_manifest_field(entries, "human-review-analyse", "rounds_sha")
    if rounds_rows:
        if not logged_rounds_sha:
            rep.block(
                f"{ROUNDS_REL} has recorded round(s) without a matching `human-review-analyse` entry in "
                f"ledgers/STAGE_MANIFEST.jsonl (hand-written/forged rounds log refused) [C126]"
            )
        elif sha256_file(rounds_path) != logged_rounds_sha:
            rep.block(
                f"{ROUNDS_REL} was hand-edited outside `rosctl human-review analyse` (sha256 mismatch vs STAGE_MANIFEST) [C126]"
            )

    # 4) Enforce the manuscript freeze from human_review sign-off until the submission is approved (avoids a permanent
    # deadlock after `rosctl change`). Once the owner approved the submission, the paper went to the journal: edits that
    # answer the journal's reviewers belong to stage `revision`, which re-checks the whole manuscript, needs a fresh
    # render and quotes every change in RESPONSE_TO_REVIEWERS.md against the decision letter.
    freeze = state.get("human_review_freeze")
    approvals = state.get("approvals", {})
    enforce_freeze = isinstance(freeze, dict) and freeze.get("bundle_sha256") and (
        "human_review" in approvals or not approvals
    ) and "submission" not in approvals
    if enforce_freeze:
        cur = manuscript_snapshot(root)
        expected = str(freeze["bundle_sha256"])
        manifest_sha = _latest_manifest_field(entries, "approve", "freeze_sha") if "human_review" in approvals else ""
        if manifest_sha and manifest_sha != expected:
            rep.block("state.json human_review_freeze does not match ledgers/STAGE_MANIFEST.jsonl freeze_sha [C126]")
        if cur["bundle_sha256"] != expected:
            rep.block(
                "manuscript/*.md changed after human_review sign-off (`I ACCEPT FINAL MANUSCRIPT`): "
                "run `rosctl change --reason \"...\"`, re-run `rosctl human-review analyse`, and re-approve `human_review` [C126]"
            )
    return rep


def analyse_round(
    root: Path,
    state: dict,
    run_checks: Callable[[Path, dict], Report],
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, object]:
    """Diff human edits, record scrubbed structural Hermes lessons, re-run gates, and write AI suggestions workspace."""
    if not (root / BRIEF_REL).is_file() or not load_baseline(root):
        write_brief(root, state, reset_baseline=not bool(load_baseline(root)))

    base = load_baseline(root) or _capture_baseline(root)
    prev_files = base.get("files", {}) if isinstance(base.get("files"), dict) else {}

    changed_files: List[str] = []
    total_added = 0
    total_removed = 0
    diff_blocks: List[str] = []
    lessons_recorded = 0
    discipline = str(state.get("domain") or "*")
    proj_slug = roshermes.project_slug(root)
    profile = read_text(root / "submission/JOURNAL_PROFILE.md")
    jm = re.search(r"^\s*-\s*\*{0,2}Journal\*{0,2}\s*:\s*(.+)$", profile, re.I | re.M)
    jraw = jm.group(1).strip().strip("*").strip() if jm else ""
    journal = jraw if jraw and not jraw.startswith("<") else "*"
    inferred_sigs: set = set()

    new_snaps: Dict[str, Dict[str, str]] = {}
    for p in tracked_editable_files(root):
        rel = p.relative_to(root).as_posix()
        cur_text = read_text(p)
        cur_sha = sha256_file(p)
        new_snaps[rel] = {"sha256": cur_sha, "text": cur_text}
        prev_rec = prev_files.get(rel, {})
        prev_text = str(prev_rec.get("text", "")) if isinstance(prev_rec, dict) else ""
        prev_sha = str(prev_rec.get("sha256", "")) if isinstance(prev_rec, dict) else ""
        if cur_sha != prev_sha:
            changed_files.append(rel)
            udiff = list(difflib.unified_diff(
                prev_text.splitlines(), cur_text.splitlines(),
                fromfile=f"before/{rel}", tofile=f"after/{rel}", n=1, lineterm="",
            ))
            added = sum(1 for ln in udiff if ln.startswith("+") and not ln.startswith("+++"))
            removed = sum(1 for ln in udiff if ln.startswith("-") and not ln.startswith("---"))
            total_added += added
            total_removed += removed
            diff_blocks.append(f"### `{rel}` (+{added}/-{removed} lines)\n```diff\n" + "\n".join(udiff[:80]) + "\n```")
            # Never auto-learn from PII-bearing title pages or cover letters
            if rel not in PII_EXCLUDED_LEARN:
                inferred = roshermes.infer_edit_lessons(prev_text, cur_text, rel)
                if inferred:
                    for item in inferred:
                        try:
                            rec = roshermes.record_lesson(
                                guidance=item["guidance"],
                                before=prev_text,
                                after=cur_text,
                                stage=item["stage"],
                                file_rel=rel,
                                category=item["category"],
                                discipline=discipline,
                                journal=journal,
                                project=proj_slug,
                                source=rel,
                                pattern=item.get("pattern", ""),
                                kind=item.get("kind", "gate"),
                                evidence_kind="human_review_correction",
                                env=env,
                            )
                            lessons_recorded += 1
                            inferred_sigs.add(str(rec["signature"]))
                        except ValueError:
                            pass
                else:
                    try:
                        roshermes.record_lesson(
                            guidance=f"Human researcher revised {roshermes._file_area(rel)} during human_review (+{added}/-{removed} lines)",
                            before=prev_text,
                            after=cur_text,
                            stage="human_review",
                            file_rel=rel,
                            discipline=discipline,
                            journal=journal,
                            project=proj_slug,
                            source=rel,
                            evidence_kind="human_review_edit",
                            env=env,
                        )
                        lessons_recorded += 1
                    except ValueError:
                        pass

    if inferred_sigs:
        roshermes.propose_rules(min_repeats=1, env=env, signatures=inferred_sigs)

    gate_rep = run_checks(root, state)

    rounds_path = root / ROUNDS_REL
    existing = read_csv(rounds_path)
    round_num = len(existing) + 1
    sug_rel = f"review/HUMAN_REVIEW_SUGGESTIONS_r{round_num}.md"

    sug_lines = [
        f"# Human Review Suggestions — Round {round_num} (AI Suggestions ONLY)",
        "",
        "> **RULE [C126]:** AI assistants may write **suggestions ONLY** in this file. "
        "**NEVER** directly edit `manuscript/*.md`, `ledgers/FIGURE_MANIFEST.csv`, or sign off on behalf of the researcher.",
        "",
        f"- Analysed: {now_utc()}",
        f"- Human-edited files this round ({len(changed_files)}): {', '.join(f'`{f}`' for f in changed_files) or 'none (verification pass)'}",
        f"- Diff totals: +{total_added} / -{total_removed} lines",
        f"- Scrubbed Hermes local lessons recorded: {lessons_recorded}",
        f"- Re-run gate status: **{'PASS' if gate_rep.ok else 'FAIL'}** ({len(gate_rep.blockers)} blockers, {len(gate_rep.warnings)} warnings)",
        "",
        "## 1. Automated Gate Findings After Your Edits",
        "",
        *(f"- **BLOCKER:** {b}" for b in gate_rep.blockers),
        *(f"- Warning: {w}" for w in gate_rep.warnings),
        *([] if (gate_rep.blockers or gate_rep.warnings) else ["- All automated manuscript and integrity checks passed."]),
        "",
        "## 2. Diff Summary of Your Edits",
        "",
        *(diff_blocks or ["- No edits since the previous snapshot."]),
        "",
        "## 3. AI Suggestions (Optional — Researcher Accepts or Rejects Each)",
        "",
        "| ID | Location | Proposed Improvement | Why | Researcher Decision (accept / reject) |",
        "|---|---|---|---|---|",
        "| S1 | (AI fills if asked) | (suggestion only; never auto-applied) | (reason) | pending |",
        "",
        "## 4. Next Step",
        "",
        "- To do another revision round: edit `manuscript/*.md` yourself, then re-run `rosctl human-review analyse`.",
        f"- When fully satisfied and blockers = 0: run `rosctl packet human_review`, then in your own terminal run "
        f"`rosctl approve human_review` and type **`{SIGN_OFF_PHRASE}`**.",
        "",
    ]
    sug_path = root / sug_rel
    sug_path.parent.mkdir(parents=True, exist_ok=True)
    sug_path.write_text("\n".join(sug_lines), encoding="utf-8")

    new_file = not rounds_path.exists() or rounds_path.stat().st_size == 0
    rounds_path.parent.mkdir(parents=True, exist_ok=True)
    with rounds_path.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=ROUNDS_HEADER, lineterminator="\n")
        if new_file:
            w.writeheader()
        w.writerow({
            "round": f"r{round_num}",
            "timestamp_utc": now_utc(),
            "files_changed": ";".join(changed_files),
            "lines_added": str(total_added),
            "lines_removed": str(total_removed),
            "gate_blockers": str(len(gate_rep.blockers)),
            "gate_warnings": str(len(gate_rep.warnings)),
            "lessons_recorded": str(lessons_recorded),
            "suggestions_file": sug_rel,
            "status": "clean" if gate_rep.ok else "needs_fixes",
        })

    base["files"] = new_snaps
    _atomic_write_json(root / BASELINE_REL, base)
    rounds_sha = sha256_file(rounds_path)
    import rosstages
    rosstages.append_manifest(
        root, "human-review-analyse", "human_review",
        round=f"r{round_num}", rounds_sha=rounds_sha, blockers=len(gate_rep.blockers),
    )

    return {
        "round": f"r{round_num}",
        "files_changed": changed_files,
        "lines_added": total_added,
        "lines_removed": total_removed,
        "lessons_recorded": lessons_recorded,
        "gate_ok": gate_rep.ok,
        "blockers": gate_rep.blockers,
        "warnings": gate_rep.warnings,
        "suggestions_file": sug_rel,
        "rounds_sha": rounds_sha,
    }


def suggestions_prompt(root: Path, state: dict, round_id: str, sug_rel: str) -> str:
    """Render the versioned human_review_suggest prompt template for advisory AI feedback. [C126]"""
    import roslang
    import rosprompts
    learned = roshermes.applicable_lessons_prompt(root, stage="human_review")
    wp = roslang.effective_writing_profile(root, state)
    return rosprompts.render_human_review_suggest(
        root, round_id, sug_rel, writing_profile=wp, learned_lessons=learned
    )
