"""Hermes v4.0 always-on local learning engine (stdlib only; local-only, privacy-safe).

Separates two distinct capabilities cleanly:
1. Friction outbox (`rosapps.py`): remains strictly opt-in and off by default for sharing bug reports.
2. Local learning (`roshermes.py`): always-on, stored ONLY on the researcher's own machine under
   `~/.local/share/q1-research-os/lessons/` (or `$XDG_DATA_HOME/q1-research-os/lessons/`).
   Never sends anything over the network.

Core invariants:
- Every captured lesson is scrubbed via `rosapps.scrub()` + `rosapps.residual_risks()`, plus path/email/key
  stripping. If any sensitive pattern remains, saving is HARD-REFUSED.
- Repeated lessons (`>= min_repeats`, default 2) cluster into versioned rule proposals
  (`lint` | `gate` | `playbook` | `template`) scoped by context (`stage`, `discipline`, `journal`).
- Accepting or rolling back a rule is human-only; accepted rules are versioned with a full changelog.
- Mid-study stability: projects pin their active rule set in `.ros/hermes_rules_pin.json` so accepting a
  global rule later never mutates an in-progress study unless the researcher explicitly updates the pin.
- Accepted rules are injected into Studio brain prompts (`applicable_lessons_prompt`) and enforced by
  `check_hermes_rules` [C125].
"""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import secrets
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

import rosapps
from rosbase import Report, load_state, read_text, strip_code
from roschecks import manuscript_files

LESSON_SCHEMA = 1
RULE_KINDS = ("lint", "gate", "playbook", "template")
CATEGORIES = ("caption", "figure", "stats", "cleaning", "prose", "latex", "citation", "ai_declaration", "general")
PIN_REL = ".ros/hermes_rules_pin.json"

CATEGORY_HINTS: List[Tuple[str, re.Pattern]] = [
    ("caption", re.compile(r"\b(caption|figure_manifest|panel\s*\([a-z]\)|duplicate caption)\b", re.I)),
    ("figure", re.compile(r"\b(figure|svg|axis|legend|colour|color|dpi|font|width|overlap|heatmap)\b", re.I)),
    ("stats", re.compile(r"\b(p-?value|holm|bonferroni|bootstrap|ci\b|confidence|kurtosis|skew|effect size|cv\b|split)\b", re.I)),
    ("cleaning", re.compile(r"\b(clean|row count|duplicate key|collision|outlier|aggregate|drop|filter)\b", re.I)),
    ("latex", re.compile(r"\b(latex|\.tex|elsarticle|ieeetran|bibtex|biber|overfull|editorial manager|booktabs)\b", re.I)),
    ("citation", re.compile(r"\b(cite|citation|refs\.bib|doi|reference|bibliography|source:)\b", re.I)),
    ("ai_declaration", re.compile(r"\b(ai declaration|ai usage|disclosure|llm|chatgpt|claude)\b", re.I)),
    ("prose", re.compile(r"\b(wording|tone|jargon|repetition|abstract|highlight|hedging|claim|prose)\b", re.I)),
]

WIN_PATH_RE = re.compile(r"[A-Za-z]:\\[^\s'\"]+")
UNIX_ABS_RE = re.compile(r"/(?:Users|home|var|tmp|opt|etc|Volumes)/[^\s'\"]+")
NUM_SEQ_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
SAFE_REGEX_MAX_LEN = 240
NESTED_QUANT_RE = re.compile(r"\([^)]*[+*][^)]*\)[+*?]")


def _atomic_write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    tmp = path.with_suffix(f".{os.getpid()}.{secrets.token_hex(4)}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def _append_jsonl(path: Path, entry: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(dict(entry), ensure_ascii=False, sort_keys=True) + "\n")


def lessons_dir(env: Optional[Mapping[str, str]] = None) -> Path:
    """Always-on local lessons root: ~/.local/share/q1-research-os/lessons/ (or $XDG_DATA_HOME/...)."""
    e = os.environ if env is None else env
    base = e.get("XDG_DATA_HOME") or str(Path(e.get("HOME") or Path.home()) / ".local" / "share")
    return Path(base) / "q1-research-os" / "lessons"


def scrub_lesson_text(text: str, keep_regex: bool = False) -> str:
    """Scrub PII, secrets, home paths, and (unless regex) quoted unpublished research strings."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    if keep_regex:
        # Preserve regex syntax while scrubbing obvious PII/secret patterns
        out = raw
        for name, rx in rosapps.SCRUB_RULES:
            if name == "QUOTED_TEXT":
                continue
            out = rx.sub(f"<{name}>", out)
        out = WIN_PATH_RE.sub("<PATH>", out)
        out = UNIX_ABS_RE.sub("<PATH>", out)
        return out[:SAFE_REGEX_MAX_LEN]
    cleaned = UNIX_ABS_RE.sub("<PATH>", WIN_PATH_RE.sub("<PATH>", raw))
    return rosapps.scrub(cleaned)[:1200]


def validate_safe_pattern(pattern: str) -> str:
    """Validate an optional lint/gate regex: rejects invalid regex, oversized patterns, and nested quantifiers."""
    pat = str(pattern or "").strip()
    if not pat:
        return ""
    if len(pat) > SAFE_REGEX_MAX_LEN:
        raise ValueError(f"pattern exceeds {SAFE_REGEX_MAX_LEN} chars")
    if NESTED_QUANT_RE.search(pat):
        raise ValueError("pattern rejected: nested quantifiers risk catastrophic backtracking")
    risks = rosapps.residual_risks(pat)
    if risks:
        raise ValueError(f"pattern still contains sensitive tokens ({', '.join(risks)})")
    try:
        re.compile(pat)
    except re.error as exc:
        raise ValueError(f"invalid regex pattern: {exc}") from exc
    return pat


def infer_category(text: str, file_rel: str = "") -> str:
    blob = f"{file_rel} {text}"
    for cat, rx in CATEGORY_HINTS:
        if rx.search(blob):
            return cat
    return "general"


def _file_area(file_rel: str) -> str:
    """Map a concrete file path to a generic area so filenames never leak project details."""
    low = (file_rel or "").replace("\\", "/").lower()
    for area in ("manuscript", "figures", "analysis", "submission", "ledgers", "review", "protocol", "refs"):
        if area in low:
            return area
    return "project"


def _compact_diff_shape(before: str, after: str) -> Tuple[str, str]:
    """Return (scrubbed_summary, normalized_signature_hint) from a human edit without leaking raw text."""
    b_lines = [ln.strip() for ln in (before or "").splitlines() if ln.strip()]
    a_lines = [ln.strip() for ln in (after or "").splitlines() if ln.strip()]
    removed = [ln for ln in difflib.ndiff(b_lines, a_lines) if ln.startswith("- ")]
    added = [ln for ln in difflib.ndiff(b_lines, a_lines) if ln.startswith("+ ")]
    summary = f"edit: -{len(removed)}/+{len(added)} lines"
    if removed:
        summary += f" | removed: {scrub_lesson_text(removed[0][2:])[:180]}"
    if added:
        summary += f" | added: {scrub_lesson_text(added[0][2:])[:180]}"
    sig_hint = NUM_SEQ_RE.sub("N", summary.lower())
    return summary, sig_hint[:200]


def lesson_signature(category: str, stage: str, guidance: str, pattern: str = "") -> str:
    norm = re.sub(r"\s+", " ", NUM_SEQ_RE.sub("N", (pattern or guidance).lower())).strip()
    key = f"{category}|{stage or '*'}|{norm[:140]}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]


def record_lesson(
    *,
    guidance: str = "",
    before: str = "",
    after: str = "",
    stage: str = "*",
    file_rel: str = "",
    category: str = "",
    discipline: str = "*",
    journal: str = "*",
    pattern: str = "",
    kind: str = "lint",
    evidence_kind: str = "human_edit",
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, object]:
    """Record a scrubbed local lesson from a researcher edit/correction. Refuses if secrets/PII remain."""
    if kind not in RULE_KINDS:
        raise ValueError(f"rule kind must be one of {RULE_KINDS}")
    # Fail closed on raw secret/PII inputs in guidance/pattern BEFORE scrubbing if explicit secret keys detected
    raw_inputs = f"{guidance}\n{pattern}"
    raw_risks = [r for r in rosapps.residual_risks(raw_inputs) if r in {"PRIVATE_KEY", "API_KEY", "URL_CREDENTIALS", "BEARER"}]
    if raw_risks:
        raise ValueError(f"refused to store lesson containing credentials ({', '.join(raw_risks)})")

    diff_summary, diff_sig = _compact_diff_shape(before, after) if (before or after) else ("", "")
    clean_guidance = scrub_lesson_text(guidance or diff_summary)
    if not clean_guidance:
        raise ValueError("lesson requires guidance text or a non-empty before/after edit")
    clean_pattern = validate_safe_pattern(scrub_lesson_text(pattern, keep_regex=True)) if pattern else ""
    cat = category if category in CATEGORIES else infer_category(f"{guidance} {before} {after}", file_rel)
    clean_stage = re.sub(r"[^a-z0-9_* -]", "", (stage or "*").strip().lower()) or "*"
    clean_disc = re.sub(r"[^a-z0-9_* -]", "", (discipline or "*").strip().lower()) or "*"
    clean_journal = scrub_lesson_text(journal or "*")[:80] or "*"
    sig = lesson_signature(cat, clean_stage, clean_guidance if guidance else diff_sig, clean_pattern)

    lesson: Dict[str, object] = {
        "schema": LESSON_SCHEMA,
        "id": f"L-{secrets.token_hex(4)}",
        "created_utc": rosapps.now_utc(),
        "signature": sig,
        "category": cat,
        "kind": kind,
        "stage": clean_stage,
        "discipline": clean_disc,
        "journal": clean_journal,
        "file_area": _file_area(file_rel),
        "evidence_kind": evidence_kind,
        "guidance": clean_guidance,
        "anti_pattern": clean_pattern,
        "diff_summary": scrub_lesson_text(diff_summary),
    }
    serialized = json.dumps(lesson, ensure_ascii=False, sort_keys=True)
    risks = rosapps.residual_risks(serialized)
    if risks:
        raise ValueError(f"lesson still looks sensitive ({', '.join(risks)}); not saved")

    items_dir = lessons_dir(env) / "items"
    stamp = str(lesson["created_utc"]).replace(":", "")
    path = items_dir / f"{stamp}_{lesson['id']}.json"
    _atomic_write_json(path, lesson)
    return lesson


def load_lessons(env: Optional[Mapping[str, str]] = None) -> List[Dict[str, object]]:
    items_dir = lessons_dir(env) / "items"
    if not items_dir.is_dir():
        return []
    out: List[Dict[str, object]] = []
    for p in sorted(items_dir.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get("schema") == LESSON_SCHEMA and d.get("signature"):
            out.append(d)
    return out


def _read_store(path: Path, default: dict) -> dict:
    if not path.is_file():
        return dict(default)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else dict(default)
    except (OSError, ValueError):
        return dict(default)


def load_proposals(env: Optional[Mapping[str, str]] = None) -> Dict[str, Dict[str, object]]:
    data = _read_store(lessons_dir(env) / "proposals.json", {"proposals": {}})
    props = data.get("proposals", {})
    return props if isinstance(props, dict) else {}


def _save_proposals(proposals: Dict[str, Dict[str, object]], env: Optional[Mapping[str, str]] = None) -> None:
    _atomic_write_json(lessons_dir(env) / "proposals.json", {"schema": LESSON_SCHEMA, "proposals": proposals})


def load_rules_store(env: Optional[Mapping[str, str]] = None) -> Dict[str, object]:
    data = _read_store(lessons_dir(env) / "rules.json", {"schema": LESSON_SCHEMA, "version": 0, "rules": {}})
    if not isinstance(data.get("rules"), dict):
        data["rules"] = {}
    if not isinstance(data.get("version"), int):
        data["version"] = 0
    return data


def _save_rules_store(store: Dict[str, object], env: Optional[Mapping[str, str]] = None) -> None:
    _atomic_write_json(lessons_dir(env) / "rules.json", store)


def cluster_lessons(min_repeats: int = 2, env: Optional[Mapping[str, str]] = None) -> List[Dict[str, object]]:
    """Cluster repeated local lessons with count >= min_repeats."""
    if min_repeats < 1:
        raise ValueError("min_repeats must be >= 1")
    groups: Dict[str, List[Dict[str, object]]] = {}
    for item in load_lessons(env):
        groups.setdefault(str(item["signature"]), []).append(item)
    clusters: List[Dict[str, object]] = []
    for sig, items in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        if len(items) < min_repeats:
            continue
        latest = items[-1]
        clusters.append({
            "signature": sig,
            "count": len(items),
            "lesson_ids": [str(x["id"]) for x in items],
            "category": str(latest.get("category", "general")),
            "kind": str(latest.get("kind", "lint")),
            "stage": str(latest.get("stage", "*")),
            "discipline": str(latest.get("discipline", "*")),
            "journal": str(latest.get("journal", "*")),
            "guidance": str(latest.get("guidance", "")),
            "anti_pattern": next((str(x.get("anti_pattern", "")) for x in reversed(items) if x.get("anti_pattern")), ""),
        })
    return clusters


def propose_rules(min_repeats: int = 2, env: Optional[Mapping[str, str]] = None) -> List[Dict[str, object]]:
    """Generate or refresh versioned rule proposals from repeated lessons (`>= min_repeats`)."""
    proposals = load_proposals(env)
    created_or_updated: List[Dict[str, object]] = []
    now = rosapps.now_utc()
    for cl in cluster_lessons(min_repeats=min_repeats, env=env):
        rid = f"HLR-{cl['signature'][:8]}"
        existing = proposals.get(rid)
        if existing:
            # Do not silently resurrect a rejected/rolled_back proposal unless enough new lessons arrived
            if existing.get("status") in {"rejected", "rolled_back"}:
                prev_count = int(existing.get("repeat_count", 0))
                if cl["count"] < prev_count + min_repeats:
                    continue
                existing["status"] = "pending"
                existing["version"] = int(existing.get("version", 1)) + 1
            elif existing.get("status") == "accepted":
                existing["lesson_ids"] = cl["lesson_ids"]
                existing["repeat_count"] = cl["count"]
                existing["updated_utc"] = now
                continue
            existing.update({
                "lesson_ids": cl["lesson_ids"],
                "repeat_count": cl["count"],
                "guidance": cl["guidance"],
                "anti_pattern": cl["anti_pattern"],
                "updated_utc": now,
            })
            created_or_updated.append(existing)
        else:
            prop: Dict[str, object] = {
                "id": rid,
                "version": 1,
                "status": "pending",
                "signature": cl["signature"],
                "kind": cl["kind"],
                "category": cl["category"],
                "stage": cl["stage"],
                "discipline": cl["discipline"],
                "journal": cl["journal"],
                "guidance": cl["guidance"],
                "anti_pattern": cl["anti_pattern"],
                "lesson_ids": cl["lesson_ids"],
                "repeat_count": cl["count"],
                "created_utc": now,
                "updated_utc": now,
            }
            proposals[rid] = prop
            created_or_updated.append(prop)
    _save_proposals(proposals, env)
    return list(proposals.values())


def accept_rule(rule_id: str, note: str = "", env: Optional[Mapping[str, str]] = None) -> Dict[str, object]:
    """Human acceptance of a proposed Hermes rule. Adds to versioned active rules store & changelog."""
    proposals = load_proposals(env)
    prop = proposals.get(rule_id)
    if not prop:
        raise ValueError(f"unknown proposal '{rule_id}'")
    if prop.get("anti_pattern"):
        validate_safe_pattern(str(prop["anti_pattern"]))
    now = rosapps.now_utc()
    store = load_rules_store(env)
    store["version"] = int(store.get("version", 0)) + 1
    rule = {
        **prop,
        "status": "accepted",
        "accepted_utc": now,
        "updated_utc": now,
        "note": scrub_lesson_text(note)[:300],
        "rule_set_version": store["version"],
    }
    proposals[rule_id] = dict(rule)
    store["rules"][rule_id] = dict(rule)
    _save_proposals(proposals, env)
    _save_rules_store(store, env)
    _append_jsonl(
        lessons_dir(env) / "changelog.jsonl",
        {"at": now, "action": "accept", "rule_id": rule_id, "version": rule["version"],
         "rule_set_version": store["version"], "note": rule["note"]},
    )
    return rule


def reject_rule(rule_id: str, reason: str = "", env: Optional[Mapping[str, str]] = None) -> Dict[str, object]:
    """Reject a proposed rule without adding it to active rules."""
    proposals = load_proposals(env)
    prop = proposals.get(rule_id)
    if not prop:
        raise ValueError(f"unknown proposal '{rule_id}'")
    now = rosapps.now_utc()
    prop["status"] = "rejected"
    prop["updated_utc"] = now
    prop["note"] = scrub_lesson_text(reason)[:300]
    _save_proposals(proposals, env)
    _append_jsonl(
        lessons_dir(env) / "changelog.jsonl",
        {"at": now, "action": "reject", "rule_id": rule_id, "version": prop.get("version", 1), "note": prop["note"]},
    )
    return prop


def rollback_rule(rule_id: str, reason: str = "", env: Optional[Mapping[str, str]] = None) -> Dict[str, object]:
    """Roll back an accepted rule: removes it from active rules and records the rollback in changelog."""
    store = load_rules_store(env)
    proposals = load_proposals(env)
    if rule_id not in store["rules"] and rule_id not in proposals:
        raise ValueError(f"unknown rule '{rule_id}'")
    now = rosapps.now_utc()
    removed = store["rules"].pop(rule_id, None)
    store["version"] = int(store.get("version", 0)) + 1
    _save_rules_store(store, env)
    if rule_id in proposals:
        proposals[rule_id]["status"] = "rolled_back"
        proposals[rule_id]["updated_utc"] = now
        proposals[rule_id]["note"] = scrub_lesson_text(reason)[:300]
        _save_proposals(proposals, env)
    _append_jsonl(
        lessons_dir(env) / "changelog.jsonl",
        {"at": now, "action": "rollback", "rule_id": rule_id,
         "version": (removed or proposals.get(rule_id, {})).get("version", 1),
         "rule_set_version": store["version"], "note": scrub_lesson_text(reason)[:300]},
    )
    return proposals.get(rule_id) or {"id": rule_id, "status": "rolled_back"}


def _project_context(root: Optional[Path]) -> Tuple[str, str]:
    """Return (discipline, journal) for a project."""
    if not root:
        return "*", "*"
    discipline = "*"
    try:
        st = load_state(root)
        discipline = str(st.get("domain") or "*").strip().lower()
    except (OSError, ValueError, SystemExit):
        pass
    journal = "*"
    profile = read_text(root / "submission/JOURNAL_PROFILE.md")
    m = re.search(r"^\s*-\s*Journal\s*:\s*(.+)$", profile, re.I | re.M)
    if m and m.group(1).strip() and not m.group(1).strip().startswith("<"):
        journal = m.group(1).strip().lower()
    return discipline, journal


def pin_project_rules(root: Path, env: Optional[Mapping[str, str]] = None) -> Path:
    """Pin currently accepted Hermes rules into `.ros/hermes_rules_pin.json` so core logic never mutates mid-study."""
    store = load_rules_store(env)
    pin = {
        "schema": LESSON_SCHEMA,
        "pinned_utc": rosapps.now_utc(),
        "rule_set_version": store.get("version", 0),
        "rules": list(store.get("rules", {}).values()),
    }
    target = root / PIN_REL
    _atomic_write_json(target, pin)
    return target


def read_project_pin(root: Optional[Path]) -> Optional[Dict[str, object]]:
    if not root:
        return None
    p = root / PIN_REL
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _matches_scope(rule_val: str, target_val: str) -> bool:
    rv = (rule_val or "*").strip().lower()
    tv = (target_val or "*").strip().lower()
    if rv in {"", "*", "all", "any"}:
        return True
    if tv in {"", "*"}:
        return False
    return rv == tv or rv in tv


def active_rules(
    root: Optional[Path] = None,
    *,
    stage: str = "*",
    discipline: str = "",
    journal: str = "",
    env: Optional[Mapping[str, str]] = None,
) -> List[Dict[str, object]]:
    """Return active rules for this project & context. Uses pinned rules if `.ros/hermes_rules_pin.json` exists."""
    proj_disc, proj_journal = _project_context(root)
    disc = discipline or proj_disc
    jour = journal or proj_journal
    pin = read_project_pin(root)
    if pin is not None:
        pool = [r for r in pin.get("rules", []) if isinstance(r, dict)]
    else:
        pool = list(load_rules_store(env).get("rules", {}).values())
    matched: List[Dict[str, object]] = []
    for r in pool:
        if not _matches_scope(str(r.get("stage", "*")), stage):
            continue
        if not _matches_scope(str(r.get("discipline", "*")), disc):
            continue
        if not _matches_scope(str(r.get("journal", "*")), jour):
            continue
        matched.append(r)
    return sorted(matched, key=lambda r: str(r.get("id", "")))


def applicable_lessons_prompt(
    root: Optional[Path],
    stage: str = "*",
    *,
    discipline: str = "",
    journal: str = "",
    env: Optional[Mapping[str, str]] = None,
) -> List[str]:
    """Format accepted, context-matching Hermes lessons for injection into Studio brain prompts."""
    rules = active_rules(root, stage=stage, discipline=discipline, journal=journal, env=env)
    return [f"[{r['id']} / {r.get('category', 'general')} / {r.get('kind', 'lint')}] {r.get('guidance', '')}"
            for r in rules if r.get("guidance")]


def check_hermes_rules(
    root: Path,
    stage: str = "manuscript",
    env: Optional[Mapping[str, str]] = None,
) -> Report:
    """Enforce accepted local Hermes lint/gate rules on the project's matching context. [C125]"""
    rep = Report("hermes learned rules")
    rules = active_rules(root, stage=stage, env=env)
    enforceable = [r for r in rules if r.get("kind") in {"lint", "gate"} and r.get("anti_pattern")]
    if not enforceable:
        return rep

    ms_files = manuscript_files(root)
    code_files = sorted((root / "analysis").glob("*.py")) if (root / "analysis").is_dir() else []
    for rule in enforceable:
        rid = str(rule.get("id", "HLR"))
        cat = str(rule.get("category", "general"))
        kind = str(rule.get("kind", "lint"))
        guidance = str(rule.get("guidance", ""))
        try:
            rx = re.compile(str(rule["anti_pattern"]), re.I)
        except re.error:
            continue
        targets = code_files if cat in {"stats", "cleaning"} and code_files else ms_files
        for p in targets:
            text = strip_code(read_text(p)) if p.suffix == ".md" else read_text(p)
            m = rx.search(text)
            if m:
                msg = (
                    f"{p.relative_to(root).as_posix()}: matches learned Hermes rule {rid} "
                    f"({cat}): {guidance} [C125]"
                )
                if kind == "gate":
                    rep.block(msg)
                else:
                    rep.warn(msg)
    return rep
