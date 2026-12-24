"""Who really wrote each review: runs an outside reviewer in a fresh session, records brain, model and session, and
says plainly when independence is only claimed. [C46, C47, H20]"""

from __future__ import annotations

import itertools
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Tuple

from rosbase import read_csv, read_text, sha256_file

EVENT = "review-run"
COLD_READER = "cold-reader"
UNVERIFIED = "independence NOT verified / স্বাধীনতা যাচাই হয়নি"
SIMILAR_WARN, SIMILAR_BLOCK = 0.3, 0.6  # real panels share at most 0.15 of their five-word runs (measured 2026-12-23)
REVIEW_SECONDS = 1200
# What a blind reviewer may see: the paper and the yardstick, never the chat, the proposal or other reviews.
BLIND_FILES = ["manuscript", "refs/refs.bib", ".ros/core/Q1_RUBRIC.md", ".ros/domain/REPORTING.md",
               ".ros/domain/PITFALLS.md", "submission/JOURNAL_PROFILE.md"]
PLANS = {"argument_map.md"}  # what the author means to say; a blind reviewer reads what the paper says
FAMILIES = [("claude", r"claude|anthropic|\b(?:opus|sonnet|haiku|fable)\b"), ("openai", r"gpt|codex|openai|\bo[1-9]\b"),
            ("gemini", r"gemini|gemma|google"), ("llama", r"llama|\bmeta\b"), ("mistral", r"mi[sx]tral"),
            ("deepseek", r"deepseek"), ("qwen", r"qwen|alibaba"), ("grok", r"grok|\bxai\b"), ("kimi", r"kimi|moonshot"),
            ("glm", r"\bglm|zhipu")]
REVIEWER_RE = re.compile(r"^\s*(?:[-*]\s*)?(?:#{1,4}\s*)?\*{0,2}Reviewer\*{0,2}\s*:\*{0,2}\s*(.+)$", re.M | re.I)


def family(name: str) -> str:
    """Model family ('claude-opus-5-6' and 'Claude Haiku' are one: they share training, so they share blind spots)."""
    low = name.lower()
    return next((f for f, pattern in FAMILIES if re.search(pattern, low)), re.sub(r"[\W_]+", "", low))


def is_human(name: str) -> bool:
    return bool(re.match(r"\W*human\b", name, re.I))


def latest_reviews(root: Path) -> Dict[str, Path]:
    """{role: newest REVIEW_<role>[_v<N>].md}"""
    found: Dict[str, Tuple[int, Path]] = {}
    for p in sorted((root / "review").glob("REVIEW_*.md")):
        m = re.match(r"^REVIEW_(.+?)(?:_v(\d+))?\.md$", p.name)
        role, version = m.group(1).lower(), int(m.group(2) or 0)
        if role not in found or version > found[role][0]:
            found[role] = (version, p)
    return {role: p for role, (_, p) in found.items()}


def provenance(root: Path, entries: List[dict]) -> List[Dict[str, str]]:
    """One row per current review: who it names, and what `rosctl` itself recorded about it."""
    runs = {e.get("file"): e for e in entries if e.get("event") == EVENT}
    rows = []
    for role, path in sorted(latest_reviews(root).items()):
        rel = path.relative_to(root).as_posix()
        m = REVIEWER_RE.search(read_text(path))
        name = m.group(1).strip().strip("*").strip() if m else ""
        run = runs.get(rel)
        row = {"role": role, "file": rel, "reviewer": name, "brain": "", "model": "", "session": "", "status": UNVERIFIED}
        if run and run.get("sha256") == sha256_file(path):
            row.update(brain=run["brain"], model=run["model"], session=run["session"], status="recorded")
        elif run:
            row["status"] = f"changed after the recorded run; {UNVERIFIED}"
        elif is_human(name):
            row["status"] = f"said to be a person; {UNVERIFIED}: only you know whether this person wrote it"
        rows.append(row)
    return rows


def table_lines(rows: List[Dict[str, str]]) -> List[str]:
    return [f"{r['role']}: {r['reviewer'] or 'no Reviewer line'}: "
            + (f"run by rosctl, model {r['model']}, session {r['session']}" if r["status"] == "recorded" else r["status"])
            for r in rows]


def _word_runs(text: str, n: int = 5) -> Set[Tuple[str, ...]]:
    body = re.sub(r"(?m)^SCORE\|.*$", "", REVIEWER_RE.sub("", text))
    found = re.findall(r"\w+", body.lower())
    return {tuple(found[i:i + n]) for i in range(len(found) - n + 1)}


def similar_pairs(root: Path) -> List[Tuple[float, str, str]]:
    """Share of the shorter review's five-word runs that the other review also has, highest first."""
    runs = {p.name: _word_runs(read_text(p)) for p in latest_reviews(root).values()}
    pairs = [(len(a & b) / min(len(a), len(b)), x, y) for (x, a), (y, b) in itertools.combinations(sorted(runs.items()), 2)
             if a and b]
    return sorted(pairs, reverse=True)


def problems(root: Path, entries: List[dict], drafting_models: List[str]) -> Tuple[List[str], List[str]]:
    """(blockers, warnings) about the independence of the current reviews."""
    blockers, warnings = [], []
    rows = provenance(root, entries)
    drafting = {family(m) for m in drafting_models if m}
    known = {f for f, _ in FAMILIES}
    who = [(is_human(r["reviewer"]), family(r["model"] or r["reviewer"])) for r in rows if r["reviewer"]]
    if who and not any(human or (fam in known and fam not in drafting) for human, fam in who):
        blockers.append("no review comes from a person or another model family than the one that drafted the paper; at "
                        "least one must. Write 'Reviewer: human: <name>' for a person, or the exact model id [E89,E135]")
    for share, x, y in similar_pairs(root):
        if share >= SIMILAR_WARN:
            text = f"{x} and {y} share {share:.0%} of their wording: two reviewers do not write the same text [E135]"
            (blockers if share >= SIMILAR_BLOCK else warnings).append(text)
    sessions: Dict[str, str] = {}
    for r in rows:
        if r["session"] and r["session"] in sessions:
            blockers.append(f"{r['role']} and {sessions[r['session']]} were written in one session: a second opinion "
                            f"needs a fresh one [E135]")
        sessions[r["session"]] = r["role"]
    loose = [f"{r['role']} ({r['reviewer'] or 'nobody named'})" for r in rows if r["status"] != "recorded"]
    if loose:
        warnings.append(f"{UNVERIFIED}: {', '.join(loose)}. `rosctl review-run <role> --brain <claude|codex|opencode>` "
                        f"records who reviewed; for a person or a pasted web chat, the owner confirms it at H20")
    return blockers, warnings


# ---- running a reviewer

COMMANDS: Dict[str, List[str]] = {  # fresh session, read-only, machine-readable; {model} pair dropped when not given
    "claude": ["claude", "-p", "--safe-mode", "--tools", "Read,Glob,Grep", "--output-format", "json"],
    "codex": ["codex", "exec", "--sandbox", "read-only", "--skip-git-repo-check", "--json"],
    "opencode": ["opencode", "run", "--format", "json"],
}


def parse_output(brain: str, out: str) -> Tuple[str, str, str]:
    """(review text, model, session id) from the brain's own JSON; '' for what it does not report."""
    if brain == "claude":
        d = json.loads(out)
        if d.get("is_error"):
            raise ValueError(str(d.get("result", ""))[:300])
        used = d.get("modelUsage") or {}
        model = max(used, key=lambda m: used[m].get("outputTokens", 0)) if used else ""
        return d.get("result", ""), model, d.get("session_id", "")
    text, model, session = [], "", ""
    for line in out.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        session = session or e.get("thread_id") or e.get("sessionID") or ""
        item, part = e.get("item") or {}, e.get("part") or {}
        model = model or e.get("model") or part.get("modelID") or ""
        if item.get("type") == "agent_message":
            text = [item.get("text", "")]  # the last message is the answer
        elif part.get("type") == "text":
            text.append(part.get("text", ""))
    return "\n".join(text), model, session


def run_review(root: Path, role: str, brain: str, model: str, prompt: str, which: Callable[[str], Optional[str]],
               runner: Callable = subprocess.run) -> Dict[str, str]:
    """Run the reviewer on a copy of the blind files only. Raises ValueError with the reason when there is no review."""
    exe = which(COMMANDS[brain][0])
    if not exe:
        raise ValueError(f"`{COMMANDS[brain][0]}` is not installed on this computer")
    argv = [exe, *COMMANDS[brain][1:], *(["--model", model] if model else [])]
    with tempfile.TemporaryDirectory(prefix="ros-review-") as tmp:
        for rel in [] if role == COLD_READER else BLIND_FILES:  # the cold reader's text stands in the prompt
            src, dst = root / rel, Path(tmp) / rel
            if src.is_dir():
                shutil.copytree(src, dst, ignore=lambda _, names: [n for n in names if n.lower() in PLANS])
            elif src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
        try:
            proc = runner([*argv, prompt], cwd=tmp, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=REVIEW_SECONDS, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            raise ValueError(f"no answer within {REVIEW_SECONDS // 60} minutes")
    try:
        text, used, session = parse_output(brain, proc.stdout or "")
    except ValueError as exc:
        raise ValueError(f"{brain} gave no review (exit {proc.returncode}): {str(exc)[:300]}")
    if proc.returncode != 0 or not text.strip():
        raise ValueError(f"{brain} gave no review (exit {proc.returncode}): {(proc.stderr or proc.stdout or '').strip()[:300]}")
    return {"text": text.strip(), "model": used or (f"{model} (asked for, not confirmed by {brain})" if model else "unknown"),
            "session": session, "command": " ".join([COMMANDS[brain][0], *argv[1:]])}


def drafting_models(root: Path) -> List[str]:
    return [r.get("model", "") for r in read_csv(root / "ledgers/AI_USAGE_LOG.csv")
            if re.search(r"draft|writ|manuscript|paper|prose|section", r.get("purpose", ""), re.I)
            and not re.search(r"independent\s+review", r.get("purpose", ""), re.I)]
