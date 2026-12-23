"""Mandatory read-before-work context manifest and verbatim summary gate [C128, E137].

Produces a deterministic reading manifest for any stage (`rosctl context <stage>`),
snapshots current blockers, `writing_profile`, and accepted Hermes lessons into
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
        "PROPOSAL.md", "protocol/PROTOCOL.md", "submission/JOURNAL_PROFILE.md", "submission/REQUIREMENTS.csv",
        "ledgers/NUMBER_PROVENANCE.csv", "ledgers/CLAIM_SUPPORT.csv", "ledgers/FIGURE_MANIFEST.csv",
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
        "PROPOSAL.md", "protocol/PROTOCOL.md", "review/ISSUES.csv", "review/RESPONSE_TO_REVIEWERS.md",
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


def _norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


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
    lines += ["", "## Current Blockers"]
    blockers = blocked.get("blockers") or []
    if blockers and blocked.get("stage") == stage:
        for b in blockers[:15]:
            lines.append(f"- {b}")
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
    seen = set()

    def add(ref: str, path: Path, role: str) -> None:
        if ref in seen or not path.is_file():
            return
        seen.add(ref)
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
    for rel in STAGE_LEDGERS.get(stage, []):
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

    return {
        "stage": stage,
        "label": row["label"],
        "created_utc": now_utc(),
        "run_id_hint": now_utc().replace("-", "").replace(":", ""),
        "writing_profile": roslang.effective_writing_profile(root, state),
        "hermes_rules_count": len(hermes_lessons),
        "hermes_lessons": hermes_lessons,
        "files": entries,
    }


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


def format_manifest_text(manifest: dict) -> str:
    stage = manifest["stage"]
    run_hint = manifest["run_id_hint"]
    lines = [
        f"Reading manifest for stage '{stage}' ({manifest['label']}):",
        f"Files to read ({len(manifest['files'])}):",
    ]
    for i, item in enumerate(manifest["files"], 1):
        lines.append(f"  {i}. [{item['role']}] {item['path']} ({item['lines']} lines)")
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
        f"  {CONTEXT_DIR}/{stage}_{run_hint}.md  (or run `rosctl context {stage} --save-from <file>`)",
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
    core = set(_expected_core_paths(root, stage))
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
