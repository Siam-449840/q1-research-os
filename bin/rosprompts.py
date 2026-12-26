"""Versioned hallucination-resistant brain prompt loader & renderer (v4.0).

All brain prompts live as versioned Markdown templates under `core/prompts/*.md`
(automatically bundled by packaging/q1studio.spec) instead of scattered strings.

Stdlib only. Python >= 3.9.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from rosbase import FRAMEWORK_ROOT

PROMPTS_DIR = FRAMEWORK_ROOT / "core/prompts"
VERSION_RE = re.compile(r"^<!--\s*prompt_version:\s*([0-9]+\.[0-9]+\.[0-9]+)\s*\|\s*prompt_id:\s*([a-z0-9_-]+)\s*-->")
PLACEHOLDER_RE = re.compile(r"\{\{([a-z0-9_]+)\}\}")

ROLE_INSTRUCTIONS: Dict[str, str] = {
    "editor": (
        "Act as the handling editor (5-minute desk-reject simulation). Inspect title, abstract, first figure, "
        "cover letter, and reference list; answer all 6 desk-reject questions in Q1_RUBRIC.md with yes/no + one-line "
        "reasons, decide desk reject vs send to review, list top 3 rejection risks, and score all 15 rubric dimensions."
    ),
    "methods": (
        "Act as a senior methodologist. Audit validation design against .ros/domain/PITFALLS.md, data leakage, "
        "baseline strength and tuning parity, uncertainty intervals, multiple-comparison bounds, statistical "
        "assumptions, and whether conclusions stay strictly within the computed numbers."
    ),
    "domain": (
        "Act as a leading domain specialist. Judge scientific significance, real novelty against established literature, "
        "physical/biological plausibility of results, practical limitations, and whether key prior work is missing "
        "(describe missing work without inventing DOIs)."
    ),
    "reproducibility": (
        "Act as a reproducibility auditor. Check environment lockfile pins, deterministic seeds, run logs, "
        "independent recomputation audit, data/code availability statements vs licences, retracted or unlabelled preprint "
        "sources, claims stronger than their evidence, and any trace of the authors' identity. Verify `rosctl check numbers` "
        "and `rosctl check citations`."
    ),
    "stats": (
        "Act as a statistical auditor. Recompute what the paper itself allows: means against sample sizes (GRIM), p-values "
        "against test statistics, intervals against estimates, degrees of freedom against N, percentages against counts. "
        "Check effect sizes, uncertainty intervals, multiplicity, the unit of analysis, and that text, tables and figures "
        "give the same number; name each number that no table or result supports."
    ),
}


def load_template(name: str) -> Tuple[str, str]:
    """Return (version, raw_template_text) for `core/prompts/<name>.md`."""
    if not re.fullmatch(r"[a-z0-9_-]+", name or ""):
        raise ValueError(f"invalid prompt template name: {name!r}")
    path = PROMPTS_DIR / f"{name}.md"
    if not path.is_file():
        raise FileNotFoundError(f"prompt template missing: {path}")
    text = path.read_text(encoding="utf-8")
    first = text.splitlines()[0] if text.splitlines() else ""
    m = VERSION_RE.match(first)
    if not m or m.group(2) != name:
        raise ValueError(f"prompt template {path.name} missing valid version header")
    return m.group(1), text


def render_template(name: str, values: Dict[str, str]) -> str:
    """Safe literal `{{key}}` substitution (never interprets user braces like str.format)."""
    _, raw = load_template(name)

    def repl(match: re.Match) -> str:
        key = match.group(1)
        if key not in values:
            raise KeyError(f"missing template variable '{key}' for prompt '{name}'")
        return str(values[key])

    return PLACEHOLDER_RE.sub(repl, raw)


def format_writing_profile(profile: Optional[Dict[str, str]]) -> str:
    """Format writing_profile for brain prompts; emit 'UNKNOWN — needs researcher' if missing."""
    if not profile:
        return (
            "- Status: UNKNOWN — needs researcher\n"
            "- STOP before drafting prose and ask the researcher to fill writing_profile in PROPOSAL.md or via "
            "`rosctl writing-profile set ...`."
        )
    keys = (
        "author_count", "manuscript_language", "english_variant",
        "discipline_style", "voice_preference", "journal", "guide_url",
    )
    lines = [f"- {k}: {profile.get(k) or 'UNKNOWN — needs researcher'}" for k in keys if k in profile or k in keys[:5]]
    return "\n".join(lines)


def render_stage_task(
    root: Path,
    stage: str,
    stage_name: str,
    guide: dict,
    playbook: str,
    blockers: List[str],
    *,
    extra: str = "",
    learned_lessons: Optional[List[str]] = None,
    writing_profile: Optional[Dict[str, str]] = None,
    shim_cmd: str = "rosctl",
) -> str:
    goal = (guide or {}).get("plain") or f"Complete stage '{stage}' ({stage_name}) cleanly and pass its gate."
    done_when = (guide or {}).get("done") or f"`rosctl gate {stage}` exits 0 with 0 blockers."
    ai_items = (guide or {}).get("ai") or [f"Follow every numbered step in `{playbook}`."]
    you_items = (guide or {}).get("you") or ["Human approvals and researcher-only decisions."]
    allowed_block = "\n".join(f"- {x}" for x in ai_items)
    researcher_block = "\n".join(f"- {x}" for x in you_items)
    hermes_block = (
        "\n".join(f"- {x}" for x in (learned_lessons or [])[:20])
        if learned_lessons
        else "- None active for this stage."
    )
    if blockers:
        shown = [f"- {b}" for b in blockers[:25]]
        if len(blockers) > 25:
            shown.append(f"- ... and {len(blockers) - 25} more: run `rosctl next` to see all.")
        blockers_block = f"Found {len(blockers)} blocker(s) — fix these first:\n" + "\n".join(shown)
    else:
        blockers_block = "- No saved blockers; run `rosctl next` to confirm."
    extra_section = f"\n## Additional Note From the Researcher\n{extra.strip()}\n" if extra and extra.strip() else ""
    return render_template(
        "stage_task",
        {
            "project_root": str(root),
            "stage": stage,
            "stage_name": stage_name,
            "goal": goal,
            "done_when": done_when,
            "writing_profile": format_writing_profile(writing_profile),
            "playbook": playbook,
            "allowed_actions": allowed_block,
            "researcher_part": researcher_block,
            "hermes_lessons": hermes_block,
            "blockers": blockers_block,
            "shim_command": shim_cmd,
            "extra_section": extra_section,
        },
    )


def render_resume_prompt(cp: dict, task: str) -> str:
    # the CLI's start-up notes about deny rules are no work of the session, and long lines would eat a small context
    said = [ln[:200] for ln in cp.get("tail", []) if not ln.startswith("Permission deny rule ")]
    tail = "\n".join(said[-25:]) or "(none captured)"
    why = {
        "paused_quota": "it ran out of quota or hit a rate limit",
        "stopped_error": "it stopped with an error",
        "finished": "it finished",
        "running": "it was interrupted",
    }.get(cp.get("status", ""), "it stopped")
    reason_suffix = f" ({cp['reason']})." if cp.get("reason") else "."
    return render_template(
        "resume_checkpoint",
        {
            "agent_name": cp.get("agent_name", "another assistant"),
            "stage": cp.get("stage", "?"),
            "why": why,
            "reason_suffix": reason_suffix,
            "tail": tail,
            "original_task": task,
        },
    )


def render_human_review_suggest(
    root: Path,
    round_id: str,
    suggestions_file: str,
    *,
    extra: str = "",
    writing_profile: Optional[Dict[str, str]] = None,
    learned_lessons: Optional[List[str]] = None,
) -> str:
    hermes_block = (
        "\n".join(f"- {x}" for x in (learned_lessons or [])[:20])
        if learned_lessons
        else "- None active for this stage."
    )
    return render_template(
        "human_review_suggest",
        {
            "project_root": str(root),
            "round_id": round_id,
            "suggestions_file": suggestions_file,
            "extra_section": f"\n## Additional Note From the Researcher\n{extra.strip()}\n" if extra.strip() else "",
            "writing_profile": format_writing_profile(writing_profile),
            "hermes_lessons": hermes_block,
        },
    )


def render_review_panel(
    root: Path,
    role: str,
    journal: str,
    output_file: str,
    reviewer_id: str = "<independent-model-or-human>",
) -> str:
    if role not in ROLE_INSTRUCTIONS:
        raise ValueError(f"unknown reviewer role '{role}' (valid: {', '.join(sorted(ROLE_INSTRUCTIONS))})")
    return render_template(
        "review_panel",
        {
            "project_root": str(root),
            "role": role,
            "journal": journal or "UNKNOWN — needs researcher",
            "output_file": output_file,
            "reviewer_id": reviewer_id,
            "role_instructions": ROLE_INSTRUCTIONS[role],
        },
    )
