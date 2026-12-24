"""Mandatory read-before-work context manifest and verbatim summary gate [C128, E137].

Produces a deterministic reading manifest for any stage (`rosctl context <stage>`) that a small-context AI can really
read: `files` is the first reading (at most READ_BUDGET tokens, big files as a line range), `later` names what a step or
a blocker opens when it is needed. Copies the research question, hypotheses, analysis IDs, the owner's decisions, open
blockers, `writing_profile` and accepted Hermes lessons from their source files into
`.ros/context/<stage>_brief.md`, and verifies that the brain wrote
`.ros/context/<stage>_<run>.md` covering every manifest file with valid line
references and verbatim quotes found in the actual files before editing.

Stdlib only. Python >= 3.9.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import rosio
from rosbase import (
    FRAMEWORK_ROOT,
    STAGE_ROWS,
    Report,
    load_state,
    now_utc,
    placeholders,
    protocol_core,
    read_csv,
    read_text,
    sha256_file,
    stage_id,
)
import roshermes
import roslang
import rosloop

CONTEXT_DIR = ".ros/context"
BRIEF_SUFFIX = "_brief.md"
MANIFEST_SUFFIX = "_manifest.json"
MAX_LIT_TEXTS = 12
MIN_QUOTE_CHARS = 12
READ_BUDGET = 9260  # tokens of first reading; with the task card and `rosctl next` a stage starts under 12k
MAX_DECISIONS = 8  # the newest ones; the brief names the files with the others
SMALL_FILE = 150  # tokens: such a file is read whole before any big one takes the rest of the budget
MIN_PART = {"csv": 60, "prose": 600}  # a smaller piece of a big file teaches nothing: the file goes to `later`

STAGE_SKILLS: Dict[str, List[str]] = {
    "intake": ["q1-pipeline", "q1-proposal"],
    "understanding": ["q1-pipeline", "q1-literature"],
    "literature": ["q1-pipeline", "q1-literature", "q1-verify"],
    "protocol": ["q1-pipeline", "q1-proposal"],
    "data": ["q1-pipeline", "q1-verify"],
    "analysis": ["q1-pipeline", "q1-verify"],
    "recompute": ["q1-pipeline", "q1-verify"],
    "figures": ["q1-pipeline", "q1-write", "q1-verify"],
    "manuscript": ["q1-pipeline", "q1-write", "q1-verify"],
    "review": ["q1-pipeline", "q1-review", "q1-verify"],
    "human_review": ["q1-pipeline", "q1-write", "q1-verify"],
    "submission": ["q1-pipeline", "q1-write", "q1-verify"],
    "revision": ["q1-pipeline", "q1-review", "q1-write", "q1-verify"],
}

STAGE_LEDGERS: Dict[str, List[str]] = {
    "intake": ["PROPOSAL.md", "proposal/BRIEF.md", "protocol/OWNER_METHOD.md"],
    "understanding": ["PROPOSAL.md", "refs/refs.bib"],
    "literature": ["PROPOSAL.md", "ledgers/SEARCH_LOG.csv", "ledgers/SCREENING_LOG.csv",
                   "ledgers/SNOWBALL_CANDIDATES.csv", "literature/CLOSEST_WORK.csv", "refs/refs.bib"],
    "protocol": [
        "PROPOSAL.md", "literature/NOVELTY_VERDICT.md", "literature/CLOSEST_WORK.csv",
        "proposal/SUGGESTIONS.csv", "submission/JOURNAL_PROFILE.md", "submission/REQUIREMENTS.csv",
    ],
    "data": ["PROPOSAL.md", "protocol/PROTOCOL.md", "ledgers/DATA_PROVENANCE.csv", "data/SCHEMA.csv"],
    "analysis": [
        "PROPOSAL.md", "protocol/PROTOCOL.md", "ledgers/DATA_PROVENANCE.csv",
        "ledgers/DATA_CLEANING_LOG.csv", "ledgers/RUN_LOG.csv", "requirements.txt",
    ],
    "recompute": ["protocol/PROTOCOL.md", "ledgers/RUN_LOG.csv", "ledgers/RECOMPUTATION_AUDIT.csv"],
    "figures": [
        "protocol/PROTOCOL.md", "submission/JOURNAL_PROFILE.md",
        "ledgers/FIGURE_MANIFEST.csv", "ledgers/RUN_LOG.csv",
    ],
    "manuscript": [
        "PROPOSAL.md", "protocol/PROTOCOL.md", "manuscript/ARGUMENT_MAP.md", "submission/JOURNAL_PROFILE.md",
        "submission/REQUIREMENTS.csv", "ledgers/NUMBER_PROVENANCE.csv", "ledgers/CLAIM_SUPPORT.csv", "ledgers/FIGURE_MANIFEST.csv",
        "ledgers/PROTOCOL_EXECUTION.csv", "ledgers/AI_USAGE_LOG.csv", "refs/refs.bib",
    ],
    "review": [  # blind review: never PROPOSAL.md (core/prompts/review_panel.md); the page and the rubric instead
        "manuscript/manuscript.md", ".ros/core/Q1_RUBRIC.md", "protocol/PROTOCOL.md", "submission/JOURNAL_PROFILE.md",
        "ledgers/NUMBER_PROVENANCE.csv", "ledgers/CLAIM_SUPPORT.csv", "ledgers/FIGURE_MANIFEST.csv",
        "review/ISSUES.csv",
    ],
    "human_review": [
        "PROPOSAL.md", "manuscript/manuscript.md", "submission/JOURNAL_PROFILE.md", "review/HUMAN_REVIEW_BRIEF.md",
        "review/HUMAN_REVIEW_ROUNDS.csv", "review/Q1_SCORECARD.csv", "review/ISSUES.csv",
    ],
    "submission": [
        "PROPOSAL.md", "submission/JOURNAL_PROFILE.md", "submission/REQUIREMENTS.csv",
        "submission/TEMPLATE_SOURCE.csv", "submission/JOURNAL_CHECK.csv", "submission/COVER_LETTER.md",
        "manuscript/manuscript.md", "ledgers/FIGURE_MANIFEST.csv", "ledgers/AI_USAGE_LOG.csv", "refs/refs.bib",
    ],
    "revision": [
        "review/DECISION_LETTER.md", "PROPOSAL.md", "protocol/PROTOCOL.md", "review/ISSUES.csv", "review/RESPONSE_TO_REVIEWERS.md",
        "manuscript/manuscript.md", "ledgers/CLAIM_SUPPORT.csv", "ledgers/NUMBER_PROVENANCE.csv",
    ],
}

# Full paper texts (40-80 KB each) only where claims are checked against sources; protocol/human_review/submission
# work from the ledgers, so a small-context brain is not forced to read ~200k tokens it does not need.
LIT_STAGES = {"literature", "manuscript", "review", "revision"}
# Domain-pack files per stage (a custom pack's other files are always included, so nothing is silently dropped).
STAGE_DOMAIN: Dict[str, List[str]] = {
    "intake": ["DOMAIN", "JOURNALS"], "understanding": ["DOMAIN", "METHODS"],
    "literature": ["DOMAIN", "JOURNALS", "PITFALLS"], "protocol": ["METHODS", "PITFALLS", "REPORTING", "DATASETS"],
    "data": ["DATASETS", "PITFALLS"], "analysis": ["METHODS", "PITFALLS"], "recompute": ["METHODS"],
    "figures": ["REPORTING"], "manuscript": ["REPORTING", "PITFALLS", "JOURNALS"], "review": ["REPORTING", "PITFALLS"],
    "human_review": ["REPORTING"], "submission": ["JOURNALS", "REPORTING"], "revision": ["REPORTING", "PITFALLS"],
}
STANDARD_DOMAIN = {"DOMAIN", "JOURNALS", "METHODS", "PITFALLS", "REPORTING", "DATASETS"}
FILE_SECTION_RE = re.compile(r"^(?:#{2,3}\s+(?:File:\s*)?|-\s*\*\*File:\*\*\s*)(.+?)\s*$", re.M)
LINE_REF_RE = re.compile(r"(?:\bL(\d+)\b|\blines?\s+(\d+)\b|:(\d+)\b)", re.I)
QUOTE_RE = re.compile(r'"([^"\n]{12,400})"')
RUN_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,48}$")


PLACE_RE = re.compile(r"(?<![\w/.-])((?:[\w.-]+/)*[\w.-]+\.(?:md|csv|jsonl?|bib|py|R|txt|tex|svg|toml|lock))(?::(\d+)| lines? (\d+))?")
BARE_FILE_RE = re.compile(r"\b([A-Z][A-Z_]{4,})(?:\.(?:md|csv))?(?::(\d+)| line (\d+))?\b")
PROJECT_DIRS = ("ledgers", "literature", "protocol", "proposal", "understanding", "data", "review", "submission", "refs", "manuscript")
# Blockers that name no file: the words that tell which one is meant.
FILE_OF = (("[proposal", "PROPOSAL.md"), ("Metadata must", "PROPOSAL.md"), ("writing_profile", "PROPOSAL.md"), ("dimension '", "review/Q1_SCORECARD.csv"),
           ("SCORE|", "review/Q1_SCORECARD.csv"), ("[execution]", "ledgers/PROTOCOL_EXECUTION.csv"),
           ("in manuscript", "manuscript/manuscript.md"), ("in the manuscript", "manuscript/manuscript.md"), ("Limitations section", "manuscript/manuscript.md"),
           ("Data section", "PROPOSAL.md"), ("hypothes", "protocol/PROTOCOL.md"))


def locate(root: Path, blocker: str) -> Tuple[str, int]:
    """(file, line) a blocker is about: what it names itself, else the file its words point to and the first line that
    holds the text it quotes. ("", 0) when nothing says so: never a guess about the content."""
    text = re.sub(r"\s*\[[CEH]\d+[^\]]*\]\s*$", "", blocker)
    rel, line = "", 0
    for m in PLACE_RE.finditer(text):
        name = m.group(1)
        hit = next((p for p in (name, *(f"{d}/{name}" for d in PROJECT_DIRS)) if (root / p).is_file()), "")
        number = int(m.group(2) or m.group(3) or 0)
        if hit and (not rel or (number and not line)):
            rel, line = hit, number
        elif not rel and "/" in name and re.search(re.escape(name) + r"\S* (?:missing|has)\b|(?:missing|needs) " + re.escape(name), text):
            return name, 0  # the file still has to be written
    if not rel:
        for m in BARE_FILE_RE.finditer(text):
            rel = next((f"{d}/{m.group(1)}{ext}" for d in PROJECT_DIRS for ext in (".csv", ".md")
                        if (root / d / f"{m.group(1)}{ext}").is_file()), "")
            if rel:
                line = int(m.group(2) or m.group(3) or 0)
                break
    rel = rel or next((f for words, f in FILE_OF if words in text and (root / f).is_file()), "")
    if rel and not line:
        line = _line_of(read_text(root / rel).splitlines(), text)
    return rel, line


def _line_of(lines: List[str], text: str) -> int:
    """First line (1-based) of a file that holds what a blocker quotes: a heading for a section, else the words."""
    low = [ln.lower() for ln in lines]
    heads = [(n, re.sub(r"^#+\s*[\d.]*\s*", "", ln)) for n, ln in enumerate(low, 1) if ln.startswith("##")]
    quoted = [q for group in re.findall(r"'([^'\n]{3,})'|\"([^\"\n]{3,})\"|`([^`\n]{3,})`|(@[\w:-]{4,})|\b((?:RQ|H|A)\d+)\b", text)
              for q in group if q]
    for q in (q.lower() for q in quoted):
        if q.startswith("##") or f"section '{q}'" in text.lower():
            hit = next((n for n, title in heads if q.lstrip("# ") in title), 0)
        else:
            hit = next((n for n, ln in enumerate(low, 1) if q[:60] in ln), 0) or next(
                (n for n, ln in enumerate(low, 1) if ":" in q and q.split(":")[0] in ln), 0)
        if hit:
            return hit
    section = re.match(r"(?:\[[^\]]*\]\s*)*(\w+) section\b", text)
    return next((n for n, title in heads if title in text.lower() or (section and section.group(1).lower() in title)), 0)


def playbook_step(root: Path, stage: str, blocker: str, rel: str) -> str:
    """`<playbook> lines a-b`: the numbered step that names the blocker's control code, else its file."""
    tag = re.match(r"\[([a-z_]+)\]", blocker)
    row = next(r for r in STAGE_ROWS if r["id"] == (tag.group(1) if tag and tag.group(1) in STAGE_LEDGERS else stage))
    found = _pick_skill_file(root, f"q1-pipeline/stages/{row['playbook']}")
    if not found:
        return ""
    lines = read_text(found[1]).splitlines()
    starts = [n for n, ln in enumerate(lines) if re.match(r"\d+\. ", ln)]
    ends = starts[1:] + [next((n for n, ln in enumerate(lines) if starts and n > starts[-1] and ln.startswith("## ")), len(lines))]
    codes = [c for tag in re.findall(r"\[([CEH]\d[^\]]*)\]", blocker) for c in re.findall(r"[CEH]\d+", tag)]
    for word in (*codes, rel, rel.rsplit("/", 1)[-1]):
        for a, b in zip(starts, ends):
            if word and re.search(re.escape(word) + r"(?!\w)", "\n".join(lines[a:b])):
                return f"{found[0]} lines {a + 1}-{b}"
    return ""


def _norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def tokens(text: str, name: str = "") -> int:
    """Tokens a small model spends on `text`. Measured with the Claude CLI: 2.0-2.2 characters per token for tables,
    2.4-3.0 for prose; Bangla about one token per character."""
    wide = sum(ord(c) > 0x2FF and not 0x2000 <= ord(c) <= 0x2BFF for c in text)
    return round(wide + (len(text) - wide) / (2.05 if name.endswith((".csv", ".bib", ".json", ".jsonl")) else 2.4))


def _resolve_manifest_path(root: Path, ref: str) -> Optional[Path]:
    """Resolve a manifest file reference to a concrete Path (project-local or framework:...)."""
    if ref.startswith("framework:"):
        p = (FRAMEWORK_ROOT / ref[len("framework:"):]).resolve()
        try:
            p.relative_to(FRAMEWORK_ROOT.resolve())
        except ValueError:
            return None
        return p if p.is_file() else None
    p = (root / ref).resolve()
    try:
        p.relative_to(root.resolve())
    except ValueError:
        return None
    return p if p.is_file() else None


def _pick_skill_file(root: Path, rel_under_skills: str) -> Optional[Tuple[str, Path]]:
    """Prefer project-local installed skill copy; fall back to framework skill file."""
    for base in (".claude/skills", ".agent/skills", ".agents/skills"):
        cand = root / base / rel_under_skills
        if cand.is_file():
            return f"{base}/{rel_under_skills}", cand
    fw = FRAMEWORK_ROOT / "skills" / rel_under_skills
    if fw.is_file():
        return f"framework:skills/{rel_under_skills}", fw
    return None


def _select_literature_texts(root: Path) -> List[Path]:
    lit_dir = root / "literature/text"
    if not lit_dir.is_dir():
        return []
    lit_root = lit_dir.resolve()
    priority: List[str] = []
    for rel in ("literature/CLOSEST_WORK.csv", "ledgers/CLAIM_SUPPORT.csv"):
        for row in read_csv(root / rel):
            k = (row.get("citekey") or "").strip()
            if k and k not in priority:
                priority.append(k)
    chosen: List[Path] = []
    seen = set()
    for k in priority:
        p = (lit_dir / f"{k}.txt").resolve()
        try:
            p.relative_to(lit_root)
        except ValueError:
            continue
        if p.is_file() and p not in seen:
            chosen.append(p)
            seen.add(p)
    for cand in sorted(lit_dir.glob("*.txt")):
        p = cand.resolve()
        try:
            p.relative_to(lit_root)
        except ValueError:
            continue
        if p.is_file() and p not in seen:
            chosen.append(p)
            seen.add(p)
    return chosen[:MAX_LIT_TEXTS]


def _cut(text: str, limit: int) -> str:
    text = _norm_ws(text)
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + " ... (more at that line)"


def _labelled(root: Path, rel: str, prefix: str, defined_only: bool = False) -> Dict[str, str]:
    """{label: "`file:line` own words"} for the first definition of every RQ1/H1/A1 in a file, copied, not summarised."""
    text = protocol_core(root) if rel.startswith("protocol/") else read_text(root / rel)
    # an RQ1 inside the template's <...> is no definition; lines keep their numbers
    text = re.sub(r"<(?=[A-Za-z])[^<>]*>", lambda ph: re.sub(r"[^\n]", " ", ph[0]), text)
    out: Dict[str, str] = {}
    for label in sorted(set(re.findall(rf"\b{prefix}\d+\b", text)), key=lambda x: int(x[len(prefix):])):
        m = re.search(rf"\b{label}\b\**\s*[:|.(]", text) or (None if defined_only else re.search(rf"\b{label}\b", text))
        if not m:
            continue
        rest = text[m.start():]
        end = re.search(rf"\n\s*\n|\n\s*(?:[-*#|]|\d+\.)|(?<=[;.|\s]){prefix}(?!{label[len(prefix):]}\b)\d+\b", rest[len(label):])
        own = rest[:len(label) + end.start()] if end else rest
        if not placeholders(own) and re.search(r"\w{2}", own[len(label):]):  # 'RQ1:' alone is an empty form
            out[label] = f"`{rel}:{text.count(chr(10), 0, m.start()) + 1}` {_cut(own.replace('**', ''), 260)}"
        rule = re.search(r"decision rule:?\**:?\s*([^\n]+)", rest[:2500], re.I) if prefix == "H" else None
        if rule and label in out and "decision rule" not in out[label].lower() and not placeholders(rule.group(1)):
            line = text.count(chr(10), 0, m.start() + rule.start()) + 1
            out[label] += f"\n  - decision rule `{rel}:{line}` {_cut(rule.group(1), 220)}"
    return out


def research_memory(root: Path, stage: str, state: dict) -> List[str]:
    """What a new session must not lose: question, hypotheses, analyses, the owner's decisions. Every line is copied from
    the file it names. The blind review stage sees the protocol only, never the proposal or the owner's reasons."""
    blind = stage == "review"
    lines = ["", "## Question, hypotheses, analyses (copied; the named file is the truth)"]
    found = 0
    for prefix in ("RQ", "H", "A"):
        items = {} if blind or prefix == "A" else _labelled(root, "PROPOSAL.md", prefix)
        frozen = _labelled(root, "protocol/PROTOCOL.md", prefix)
        items.update({k: v for k, v in frozen.items() if k not in items})
        items.update(_labelled(root, "protocol/PROTOCOL.md", prefix, defined_only=True))  # the frozen protocol wins, but 'as in RQ1' defines nothing
        done = {r.get("analysis_id"): r.get("status", "") for r in read_csv(root / "ledgers/PROTOCOL_EXECUTION.csv")}
        for label, text in items.items():
            lines.append(f"- {text}" + (f" [{done[label]}]" if done.get(label) else ""))
            found += 1
    idea = "" if found or blind else rosloop.heading_body(read_text(root / rosloop.BRIEF), "question idea")
    if idea.strip() and not placeholders(idea):  # Track A before the protocol: the researcher's brief is all there is
        lines.append(f"- `{rosloop.BRIEF}` the researcher's question idea: {_cut(idea, 600)}")
    elif not found:
        lines.append("- Not written yet (`PROPOSAL.md` section 4, then `protocol/PROTOCOL.md`).")
    if blind:
        return lines
    decided = [f"- {st} approved {a.get('at', '')[:10]}" + (f": {_cut(a['note'], 120)}" if a.get("note") else "")
               for st, a in [("proposal", state.get("proposal_approval") or {}), *(state.get("approvals") or {}).items()] if a]
    for n, r in enumerate(read_csv(root / "proposal/SUGGESTIONS.csv"), 2):
        if r.get("owner_decision") and r.get("severity") != "MINOR":
            decided.append(f"- `proposal/SUGGESTIONS.csv:{n}` {_cut(r.get('suggestion', ''), 110)} -> {r['owner_decision']}: "
                           f"{_cut(r.get('owner_note', ''), 110)}")
    for n, r in enumerate(read_csv(root / "ledgers/DECISION_LOG.csv"), 2):
        decided.append(f"- `ledgers/DECISION_LOG.csv:{n}` {r.get('stage', '')}: {_cut(r.get('decision', ''), 320)} "
                       f"(by {r.get('decided_by') or 'unknown'})")
    changed = read_text(root / "protocol/PROTOCOL.md")[len(protocol_core(root)):]
    decided += [f"- protocol deviation: {_cut(ln, 160)}" for ln in changed.splitlines()
                if len(ln) > 20 and not ln.lstrip().startswith(("#", "<", "|"))]
    older = len(decided) - MAX_DECISIONS
    if older > 0:
        decided = [f"- ({older} older ones: `proposal/SUGGESTIONS.csv`, `ledgers/DECISION_LOG.csv`, protocol deviations)"] + decided[older:]
    lines += ["", "## Decisions already made (do not reopen; ask the researcher)", *(decided or ["- None yet."])]
    return lines


def _write_stage_brief(root: Path, stage: str, state: dict, env: Optional[dict] = None) -> Tuple[str, Path, List[dict]]:
    """Snapshot blockers, writing_profile and accepted Hermes lessons into a stable manifest file."""
    rel = f"{CONTEXT_DIR}/{stage}{BRIEF_SUFFIX}"
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    row = next(r for r in STAGE_ROWS if r["id"] == stage)
    wp = roslang.effective_writing_profile(root, state)  # PROPOSAL.md + saved profile, as the gates see it
    blocked = state.get("blocked") or {}
    active = roshermes.active_rules(root, stage=stage, env=env)
    rules = roshermes.applicable_lessons_prompt(root, stage=stage, env=env)
    lesson_summaries = [
        {
            "id": str(r.get("id", "")),
            "category": str(r.get("category", "general")),
            "kind": str(r.get("kind", "lint")),
            "stage": str(r.get("stage", "*")),
            "guidance": str(r.get("guidance", "")),
        }
        for r in active
        if str(r.get("guidance", "")).strip() and not roshermes.rosqa.scan_injection(str(r.get("guidance", "")))
    ]
    lines = [
        f"# Context Brief: {stage} ({row['label']})",
        f"- Stage: {stage}",
        f"- Generated UTC: {now_utc()}",
        f"- Project track: {rosloop.project_track(state)}",
        "",
        "## Writing Profile",
    ]
    if wp:
        for k in ("author_count", "manuscript_language", "english_variant", "discipline_style", "voice_preference"):
            lines.append(f"- {k}: {wp.get(k) or 'UNKNOWN — needs researcher'}")
        if wp.get("guide_url"):
            lines.append(f"- guide_url: {wp['guide_url']}")
    else:
        lines.append("- Status: UNKNOWN — needs researcher (fill writing_profile in PROPOSAL.md before writing)")
    lines += research_memory(root, stage, state)
    lines += ["", f"## Current Blockers ({blocked.get('at') or 'no gate yet'}; the live list is `rosctl next`)"]
    blockers = blocked.get("blockers") or []
    if blockers and blocked.get("stage") == stage:
        for b in blockers[:10]:
            lines.append(f"- {_cut(b, 200)}")
    else:
        lines.append("- No saved blockers for this stage.")
    lines += ["", "## Accepted Hermes Lessons"]
    if rules:
        for r in rules:
            lines.append(f"- {r}")
    else:
        lines.append("- No accepted Hermes lessons active for this stage.")
    text = "\n".join(lines) + "\n"
    rosio.atomic_write_text(path, text)
    return rel, path, lesson_summaries


def build_reading_manifest(root: Path, stage: str, state: Optional[dict] = None, env: Optional[dict] = None) -> dict:
    """Build deterministic reading manifest for `stage` and write its context brief snapshot. [C128]"""
    stage = stage_id(stage)
    state = load_state(root) if state is None else state
    row = next(r for r in STAGE_ROWS if r["id"] == stage)
    entries: List[dict] = []
    seen: Dict[str, Path] = {}

    def add(ref: str, path: Path, role: str) -> None:
        if ref in seen or not path.is_file():
            return
        seen[ref] = path
        line_count = len(read_text(path).splitlines())
        entries.append({"path": ref, "role": role, "lines": line_count, "sha256": sha256_file(path)})

    # 1. Constitution / project instructions
    for cand in ("AGENTS.md", "CLAUDE.md", ".ros/core/CONSTITUTION.md"):
        if (root / cand).is_file():
            add(cand, root / cand, "constitution")
            break
    else:
        fw_const = FRAMEWORK_ROOT / "core/CONSTITUTION.md"
        if fw_const.is_file():
            add("framework:core/CONSTITUTION.md", fw_const, "constitution")

    # 2. Stage playbook
    pb = _pick_skill_file(root, f"q1-pipeline/stages/{row['playbook']}")
    if pb:
        add(pb[0], pb[1], "stage_playbook")

    # 3. Relevant skills
    for sk in STAGE_SKILLS.get(stage, ["q1-pipeline"]):
        found = _pick_skill_file(root, f"{sk}/SKILL.md")
        if found:
            add(found[0], found[1], "skill")

    # 4. Domain pack files
    dom_dir = root / ".ros/domain"
    if dom_dir.is_dir():
        wanted = set(STAGE_DOMAIN.get(stage, STANDARD_DOMAIN))
        for p in sorted(dom_dir.glob("*.md")):
            if p.stem.upper() in wanted or p.stem.upper() not in STANDARD_DOMAIN:
                add(p.relative_to(root).as_posix(), p, "domain_pack")

    # 5. Snapshot brief (blockers, writing_profile, accepted Hermes lessons)
    brief_rel, brief_path, hermes_lessons = _write_stage_brief(root, stage, state, env=env)
    add(brief_rel, brief_path, "context_brief")

    # 6. Stage-relevant project files & ledgers (upstream / existing)
    early = rosloop.project_track(state) == "A" and stage in {"understanding", "literature"}  # PROPOSAL.md is still the template
    for rel in STAGE_LEDGERS.get(stage, []):
        if early and rel == "PROPOSAL.md":
            rel = rosloop.BRIEF
        p = root / rel
        if p.is_file() and p.stat().st_size > 0:
            add(rel, p, "project_file")

    # 7. Relevant literature texts
    if stage in LIT_STAGES:
        root_resolved = root.resolve()
        for p in _select_literature_texts(root):
            try:
                rel = p.resolve().relative_to(root_resolved).as_posix()
            except ValueError:
                continue
            add(rel, p, "literature_text")

    first, later = _within_budget(entries, seen)
    return {
        "stage": stage,
        "label": row["label"],
        "created_utc": now_utc(),
        "run_id_hint": now_utc().replace("-", "").replace(":", ""),
        "writing_profile": roslang.effective_writing_profile(root, state),
        "hermes_rules_count": len(hermes_lessons),
        "hermes_lessons": hermes_lessons,
        "tokens": sum(e["tokens"] for e in first),
        "files": first,
        "later": later,
    }


ALWAYS = ("constitution", "stage_playbook", "context_brief")
ROLE_ORDER = (*ALWAYS, "project_file", "domain_pack", "skill", "literature_text")


def _within_budget(entries: List[dict], paths: Dict[str, Path]) -> Tuple[List[dict], List[dict]]:
    """Split every relevant file into the first reading (READ_BUDGET tokens) and what is opened later. The rules, the
    playbook and the brief are always whole. Small files come next, then the project's own files share what is left, big
    ones as their first lines; then the field's rules, the skills and the papers, whole or later. Nothing is dropped."""
    first, later, left = [], [], READ_BUDGET
    sized = [(e, read_text(paths[e["path"]]).splitlines(True)) for e in entries]
    sized = [({**e, "tokens": tokens("".join(lines), e["path"])}, lines) for e, lines in sized]
    def small(x: tuple) -> bool:
        return x[0]["role"] not in ALWAYS and x[0]["tokens"] <= SMALL_FILE

    groups = [[x for x in sized if x[0]["role"] == role and not small(x)] for role in ROLE_ORDER]
    groups.insert(len(ALWAYS), [x for x in sized if small(x)])
    for group in groups:
        group.sort(key=lambda x: x[0]["tokens"])
        for n, (e, lines) in enumerate(group):
            role = e["role"]
            share = max(0, left) // (len(group) - n) if role == "project_file" else left
            if role in ALWAYS or e["tokens"] <= share:
                first.append(e)
                left -= e["tokens"]
                continue
            used = stop = 0
            for ln in lines if role == "project_file" else []:
                cost = tokens(ln, e["path"])
                if used + cost > share:
                    break
                used, stop = used + cost, stop + 1
            if stop and used >= MIN_PART["csv" if e["path"].endswith(".csv") else "prose"]:
                first.append({**e, "read": [1, stop], "tokens": used})
                left -= used
                later.append({"path": e["path"], "role": role, "lines": e["lines"], "from_line": stop + 1})
            else:
                later.append({"path": e["path"], "role": role, "lines": e["lines"], "from_line": 1})
    return first, later


def manifest_path(root: Path, stage: str) -> Path:
    return root / CONTEXT_DIR / f"{stage_id(stage)}{MANIFEST_SUFFIX}"


def write_manifest(root: Path, stage: str, state: Optional[dict] = None) -> Tuple[Path, dict]:
    stage = stage_id(stage)
    st = load_state(root) if state is None else state
    data = build_reading_manifest(root, stage, st)
    path = manifest_path(root, stage)
    path.parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_write_text(path, json.dumps(data, indent=2, sort_keys=True) + "\n")
    req = list(st.get("context_required_stages") or [])
    if stage not in req and (root / ".ros/state.json").is_file():
        req.append(stage)
        st["context_required_stages"] = req
        from rosbase import save_state
        save_state(root, st)
    return path, data


def save_context_summary(root: Path, stage: str, content: str, run_id: str = "") -> Path:
    """Save a brain's context reading summary to `.ros/context/<stage>_<run>.md`. [C128]"""
    stage = stage_id(stage)
    rid = (run_id or now_utc().replace("-", "").replace(":", "")).strip()
    if not RUN_ID_RE.fullmatch(rid):
        raise ValueError(f"invalid run id '{rid}' (allowed: letters, digits, ., _, -; max 48 chars)")
    if rid in {"brief", "manifest", "hermes_lessons"}:
        raise ValueError(f"reserved run id '{rid}'")
    out = root / CONTEXT_DIR / f"{stage}_{rid}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_write_text(out, content)
    return out


LATER_WHY = {
    "project_file": "the lines a step or a blocker names (search them, do not read a whole ledger)",
    "domain_pack": "when you choose or check a method, dataset, journal or reporting standard of this field",
    "skill": "when a playbook step is not clear enough",
    "literature_text": "the passage you cite, before you cite it",
}


def first_reading(root: Path, manifest: dict) -> str:
    """The first reading itself, with line numbers, so that one command replaces ten file reads."""
    out = []
    for item in manifest["files"]:
        lines = read_text(_resolve_manifest_path(root, item["path"])).splitlines()
        stop = item["read"][1] if item.get("read") else len(lines)
        out.append(f"## File: {item['path']}")  # the exact header the summary needs: agents copy it
        out += [f"(lines 1-{stop} of {len(lines)}; the rest is for later)"] if stop < len(lines) else []
        out += [f"L{n}: {ln}" for n, ln in enumerate(lines[:stop], 1) if ln.strip()]
    return "\n".join(out)


def format_manifest_text(manifest: dict) -> str:
    stage = manifest["stage"]
    run_hint = manifest["run_id_hint"]
    lines = [
        f"Reading manifest for stage '{stage}' ({manifest['label']}):",
        f"Files to read now ({len(manifest['files'])}, about {manifest['tokens']} tokens):",
    ]
    for i, item in enumerate(manifest["files"], 1):
        part = f"lines 1-{item['read'][1]} of {item['lines']}" if item.get("read") else f"{item['lines']} lines"
        lines.append(f"  {i}. [{item['role']}] {item['path']} ({part})")
    lines += [f"Read them all with one command: `rosctl context {stage} --read`"]
    for role, why in LATER_WHY.items():
        names = [f"{x['path']}" + (f" from line {x['from_line']}" if x["from_line"] > 1 else "")
                 for x in manifest.get("later", []) if x["role"] == role]
        if names:
            lines.append(f"Later, {why}: {', '.join(names)}")
    wp = manifest.get("writing_profile") or {}
    lines.append("")
    if wp:
        lines.append(
            f"Writing profile: author_count={wp.get('author_count', 'UNKNOWN')}, "
            f"language={wp.get('manuscript_language', 'English')}, "
            f"variant={wp.get('english_variant', 'UNKNOWN')}, "
            f"style={wp.get('discipline_style', 'UNKNOWN')}, "
            f"voice={wp.get('voice_preference', 'UNKNOWN')}"
        )
    else:
        lines.append("Writing profile: UNKNOWN — needs researcher")
    lines += [
        "",
        f"BEFORE editing any project file, read every file above and save your summary to:",
        f"  {CONTEXT_DIR}/{stage}_{run_hint}.md  with `rosctl context {stage} --save-from <file>` (`--save-from -` reads the text from a pipe)",
        "Required format per file (every file in the manifest MUST appear with a valid line ref and >= 1 verbatim quote >= 12 chars):",
        "  ## File: <exact path from manifest>",
        "  - L<line>: \"<exact verbatim quote from that file>\" — key takeaway",
        f"Verify with: `rosctl context {stage} --check`",
    ]
    return "\n".join(lines)


def _latest_summary(root: Path, stage: str) -> Optional[Path]:
    cdir = root / CONTEXT_DIR
    if not cdir.is_dir():
        return None
    prefix = f"{stage}_"
    cands = [
        p for p in cdir.glob(f"{prefix}*.md")
        if p.name != f"{stage}{BRIEF_SUFFIX}" and not p.name.endswith("_hermes_lessons.md")
    ]
    if not cands:
        return None
    # The time in the file name decides: a copied, synced or cloned project has the same modified time everywhere.
    def saved_at(p: Path) -> Tuple[str, int, str]:
        stamp = re.search(r"_(\d{8}T\d{6}Z)\.md$", p.name)
        when = stamp.group(1) if stamp else time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(p.stat().st_mtime))
        return when, p.stat().st_mtime_ns, p.name
    return max(cands, key=saved_at)


def _parse_summary_sections(text: str) -> Dict[str, str]:
    matches = list(FILE_SECTION_RE.finditer(text))
    sections: Dict[str, str] = {}
    for idx, m in enumerate(matches):
        key = m.group(1).strip().strip("`").strip()
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        sections[key] = (sections.get(key, "") + "\n" + body).strip() if key in sections else body
    return sections


def _quote_near_line(target_lines: List[str], quote: str, lrefs: List[int], window: int = 3) -> bool:
    """Return True if normalized `quote` appears within +/- `window` lines of at least one cited line ref."""
    nq = _norm_ws(quote)
    for ln in lrefs:
        lo = max(0, ln - 1 - window)
        hi = min(len(target_lines), ln + window)
        if nq in _norm_ws(" ".join(target_lines[lo:hi])):
            return True
    return False


def _expected_core_paths(root: Path, stage: str) -> List[str]:
    """Mandatory core manifest files that cannot be deleted/truncated from `<stage>_manifest.json`."""
    row = next(r for r in STAGE_ROWS if r["id"] == stage)
    must: List[str] = []
    for cand in ("AGENTS.md", "CLAUDE.md", ".ros/core/CONSTITUTION.md"):
        if (root / cand).is_file():
            must.append(cand)
            break
    pb = _pick_skill_file(root, f"q1-pipeline/stages/{row['playbook']}")
    if pb:
        must.append(pb[0])
    brief_rel = f"{CONTEXT_DIR}/{stage}{BRIEF_SUFFIX}"
    if (root / brief_rel).is_file():
        must.append(brief_rel)
    return must


def _proof_path(root: Path, stage: str) -> Path:
    return root / CONTEXT_DIR / f"{stage}_verified.json"


def _verified_files(root: Path, stage: str, summary: Path) -> List[str]:
    """Files whose quotes were found word for word when this exact summary was checked before the work began."""
    try:
        proof = json.loads(read_text(_proof_path(root, stage)) or "{}")
    except ValueError:
        return []
    return list(proof.get("files") or []) if proof.get("summary_sha256") == sha256_file(summary) else []


def check_context_summary(root: Path, stage: str, *, require_if_no_manifest: bool = False) -> Report:
    """Fail-closed verifier that a brain read every manifest file and quoted facts verbatim. [C128, E137]"""
    stage = stage_id(stage)
    rep = Report(f"context ({stage})")
    mpath = manifest_path(root, stage)
    state = load_state(root) if (root / ".ros/state.json").is_file() else {}
    stage_required = stage in (state.get("context_required_stages") or [])
    if not mpath.is_file():
        if require_if_no_manifest or state.get("require_context") or stage_required:
            rep.block(f"no reading manifest for stage '{stage}': run `rosctl context {stage}` before editing [C128]")
        return rep
    try:
        manifest = json.loads(read_text(mpath))
    except ValueError:
        rep.block(f"{mpath.relative_to(root).as_posix()} is corrupted JSON: regenerate with `rosctl context {stage}` [C128]")
        return rep
    files = manifest.get("files") or []
    if not isinstance(files, list) or not files:
        rep.block(f"reading manifest for '{stage}' has no files; regenerate with `rosctl context {stage}` [C128]")
        return rep
    listed_paths = {item.get("path", "") for item in files if isinstance(item, dict)}
    for core_ref in _expected_core_paths(root, stage):
        if core_ref not in listed_paths:
            rep.block(
                f"{mpath.relative_to(root).as_posix()} is missing mandatory core file '{core_ref}' "
                f"(manifest tampered or stale; regenerate with `rosctl context {stage}`) [C128]"
            )
    summary_path = _latest_summary(root, stage)
    if summary_path is None:
        rep.block(
            f"missing context summary {CONTEXT_DIR}/{stage}_<run>.md: read every file in "
            f"{mpath.relative_to(root).as_posix()} and save your summary before editing [C128]"
        )
        return rep
    sections = _parse_summary_sections(read_text(summary_path))
    summary_rel = summary_path.relative_to(root).as_posix()
    # The stage's own work rewrites the files it read (ledgers, templates). A quote that was found word for word before
    # the work stays proof of reading; the rules themselves must match as they are now.
    core = set(_expected_core_paths(root, stage)) - {f"{CONTEXT_DIR}/{stage}{BRIEF_SUFFIX}"}  # the brief is rewritten each time
    proven = set(_verified_files(root, stage, summary_path)) - core
    for item in files:
        ref = item.get("path", "")
        if ref in proven:
            continue
        body = sections.get(ref)
        if not body:
            rep.block(f"{summary_rel} omits manifest file '{ref}' (add '## File: {ref}' with line ref and verbatim quote) [C128]")
            continue
        target = _resolve_manifest_path(root, ref)
        if target is None:
            rep.block(f"manifest file '{ref}' no longer exists; regenerate manifest with `rosctl context {stage}` [C128]")
            continue
        target_text = read_text(target)
        target_lines = target_text.splitlines()
        actual_lines = max(1, len(target_lines))
        lrefs = [int(next(g for g in m.groups() if g is not None)) for m in LINE_REF_RE.finditer(QUOTE_RE.sub('""', body))]
        if not lrefs:
            rep.block(f"{summary_rel} for '{ref}' has no line reference (add L<n> or line <n>) [C128]")
        elif any(n < 1 or n > actual_lines for n in lrefs):
            bad = [n for n in lrefs if n < 1 or n > actual_lines][0]
            rep.block(f"{summary_rel} for '{ref}' cites out-of-range line {bad} (file has {actual_lines} lines) [C128]")
        quotes = QUOTE_RE.findall(body)
        if not quotes:
            rep.block(
                f"{summary_rel} for '{ref}' needs at least one verbatim quote (>= {MIN_QUOTE_CHARS} chars in double quotes) [C128]"
            )
            continue
        norm_target = _norm_ws(target_text)
        any_near = False
        for q in quotes:
            if _norm_ws(q) not in norm_target:
                snippet = q[:80] + ("..." if len(q) > 80 else "")
                rep.block(f"{summary_rel} has a fabricated or misquoted passage for '{ref}': \"{snippet}\" not found in file [C128]")
                any_near = True
                break
            if lrefs and _quote_near_line(target_lines, q, lrefs):
                any_near = True
        if lrefs and not any_near:
            rep.block(
                f"{summary_rel} for '{ref}': cited line reference(s) {lrefs[:3]} do not match the location of any quoted passage [C128]"
            )
    if rep.ok and not listed_paths <= proven | core:
        rosio.atomic_write_text(_proof_path(root, stage), json.dumps(
            {"summary_sha256": sha256_file(summary_path), "files": sorted(listed_paths)}, indent=1))
    return rep
