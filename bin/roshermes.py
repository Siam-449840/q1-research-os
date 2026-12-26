"""Hermes v4.0 always-on local learning engine (stdlib only; local-only, privacy-safe).

Separates two distinct capabilities cleanly:
1. Friction outbox (`rosapps.py`): remains strictly opt-in and off by default for sharing bug reports.
2. Local learning (`roshermes.py`): always-on, stored ONLY on the researcher's own machine under
   `~/.local/share/q1-research-os/lessons/` (or `$XDG_DATA_HOME/q1-research-os/lessons/`, mode `0o700`/`0o600`).
   Never sends anything over the network.

Hardened invariants:
- Never persists raw unquoted manuscript/title-page prose into global lessons: diffs store structural stats only.
- Scans all text inputs (`guidance`, `pattern`, `before`, `after`, `journal`) for credentials, secret assignments,
  and high-entropy tokens; hard-refuses if any remain.
- AST-based ReDoS guard via stdlib `re._parser` rejects nested repeats, overlapping quantified alternations, and
  multi-wildcard backtracking patterns; re-validated before compiling even from project pins.
- Pinned project rules are scanned for prompt injection (`rosqa.scan_injection`) before Studio prompt injection.
- Corrupt `rules.json` or `.ros/hermes_rules_pin.json` fails CLOSED (never silently passes).
"""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import secrets
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Tuple

try:
    import re._parser as _re_parser  # Python 3.11+
except ImportError:  # pragma: no cover
    import sre_parse as _re_parser  # type: ignore

import rosapps
import rosio
import rosowner
import rosqa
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
CREDENTIAL_RISK_KINDS = {"PRIVATE_KEY", "API_KEY", "URL_CREDENTIALS", "BEARER", "SECRET_ASSIGNMENT"}


def _chmod_safe(path: Path, mode: int) -> None:
    try:
        os.chmod(path, mode)
    except OSError:
        pass


def _atomic_write_json(path: Path, data: object, private: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if private:
        _chmod_safe(path.parent, 0o700)
    text = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    with rosio.atomic_open(path) as fh:
        if private:
            _chmod_safe(Path(fh.name), 0o600)
            _chmod_safe(path, 0o600)
        fh.write(text)


def _append_jsonl(path: Path, entry: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _chmod_safe(path.parent, 0o700)
    rosio.append_text(path, json.dumps(dict(entry), ensure_ascii=False, sort_keys=True) + "\n")
    _chmod_safe(path, 0o600)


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


def _ast_has_redos(nodes, inside_repeat: bool = False) -> bool:
    """Inspect parsed regex AST for nested repeats or quantified alternations (ReDoS risk)."""
    wildcard_repeats = 0
    prev_body = None  # body of the directly preceding unbounded single-item repeat
    for op, av in nodes:
        op_name = str(op)
        body = None
        if op_name in {"MAX_REPEAT", "MIN_REPEAT"}:
            min_r, max_r, sub = av
            is_unbounded = (max_r == _re_parser.MAXREPEAT) or (max_r > 1 and max_r - min_r > 0)
            if inside_repeat and is_unbounded:
                return True
            # Detect `.*` / `.+` repeated multiple times in one sequence
            if is_unbounded and len(sub) == 1 and str(sub[0][0]) == "ANY":
                wildcard_repeats += 1
                if wildcard_repeats >= 2:
                    return True
            if is_unbounded and len(sub) == 1:
                body = repr(sub[0])
                if body == prev_body:  # `\w+\w+`: adjacent identical repeats split the same run many ways
                    return True
            # a long fixed repeat `{25}` around an alternation backtracks as badly as `*` does
            repeated = is_unbounded or max_r >= 10
            if _ast_has_redos(sub, inside_repeat=inside_repeat or repeated):
                return True
        elif op_name == "SUBPATTERN":
            if _ast_has_redos(av[3], inside_repeat=inside_repeat):
                return True
        elif op_name == "BRANCH":
            branches = av[1]
            if inside_repeat and len(branches) >= 2:
                return True
            if any(_ast_has_redos(b, inside_repeat=inside_repeat) for b in branches):
                return True
        elif op_name in {"ASSERT", "ASSERT_NOT"}:
            if _ast_has_redos(av[1], inside_repeat=inside_repeat):
                return True
        elif op_name in {"GROUPREF", "GROUPREF_EXISTS"}:
            return True
        prev_body = body
    return False


def validate_safe_pattern(pattern: str) -> str:
    """Validate an optional lint/gate regex: rejects invalid regex, ReDoS AST shapes, and secrets."""
    pat = str(pattern or "").strip()
    if not pat:
        return ""
    if len(pat) > SAFE_REGEX_MAX_LEN:
        raise ValueError(f"pattern exceeds {SAFE_REGEX_MAX_LEN} chars")
    risks = rosapps.residual_risks(pat)
    if risks:
        raise ValueError(f"pattern still contains sensitive tokens ({', '.join(risks)})")
    for m in rosapps.ENTROPY_TOKEN.finditer(pat):
        tok = m.group(0)
        if not rosapps.HEX_DIGEST.match(tok) and rosapps._entropy(tok) >= 4.0:
            raise ValueError("pattern rejected: contains high-entropy secret-like token")
    try:
        parsed = _re_parser.parse(pat)
        if _ast_has_redos(parsed):
            raise ValueError("pattern rejected: nested/ambiguous repeat risks catastrophic backtracking")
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
    low = (file_rel or "").replace("\\", "/").lower()
    for area in ("manuscript", "figures", "analysis", "submission", "ledgers", "review", "protocol", "refs"):
        if area in low:
            return area
    return "project"


def _compact_diff_shape(before: str, after: str) -> Tuple[str, str]:
    """Structural diff statistics ONLY — never copies raw unpublished manuscript prose into global lessons."""
    b_lines = [ln.strip() for ln in (before or "").splitlines() if ln.strip()]
    a_lines = [ln.strip() for ln in (after or "").splitlines() if ln.strip()]
    diff = list(difflib.ndiff(b_lines, a_lines))
    removed = sum(1 for ln in diff if ln.startswith("- "))
    added = sum(1 for ln in diff if ln.startswith("+ "))
    summary = f"structural edit: -{removed}/+{added} lines"
    return summary, summary


def lesson_signature(
    category: str,
    stage: str,
    guidance: str,
    pattern: str = "",
    discipline: str = "*",
    journal: str = "*",
    kind: str = "lint",
    project: str = "*",
) -> str:
    norm = re.sub(r"\s+", " ", NUM_SEQ_RE.sub("N", (pattern or guidance).lower())).strip()
    proj = (project or "*").strip().lower()
    proj_part = f"|{proj}" if proj not in {"", "*"} else ""
    key = f"{category}|{kind}|{stage or '*'}|{discipline or '*'}|{journal or '*'}{proj_part}|{norm[:140]}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]


def _clean_scope(val: str) -> str:
    tokens = [re.sub(r"[^a-z0-9_* -]", "", t.strip().lower()).strip() for t in re.split(r"[,;]", val or "*") if t.strip()]
    cleaned = [t for t in tokens if t]
    return ",".join(cleaned) if cleaned else "*"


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
    project: str = "*",
    source: str = "",
    pattern: str = "",
    kind: str = "lint",
    evidence_kind: str = "human_edit",
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, object]:
    """Record a scrubbed local lesson from a researcher edit/correction. Refuses if secrets/PII remain."""
    if kind not in RULE_KINDS:
        raise ValueError(f"rule kind must be one of {RULE_KINDS}")
    raw_inputs = "\n".join(str(x or "") for x in (guidance, pattern, before, after, journal))
    raw_risks = [r for r in rosapps.residual_risks(raw_inputs) if r in CREDENTIAL_RISK_KINDS]
    if raw_risks:
        raise ValueError(f"refused to store lesson containing credentials ({', '.join(sorted(set(raw_risks)))})")

    diff_summary, diff_sig = _compact_diff_shape(before, after) if (before or after) else ("", "")
    clean_guidance = scrub_lesson_text(guidance or diff_summary)
    if not clean_guidance:
        raise ValueError("lesson requires guidance text or a non-empty before/after edit")
    clean_pattern = validate_safe_pattern(scrub_lesson_text(pattern, keep_regex=True)) if pattern else ""
    cat = category if category in CATEGORIES else infer_category(f"{guidance} {file_rel}", file_rel)
    clean_stage = _clean_scope(stage)
    clean_disc = _clean_scope(discipline)
    clean_proj = _clean_scope(project)
    clean_journal = scrub_lesson_text(journal or "*")[:80] or "*"
    clean_source = scrub_lesson_text((source or file_rel or "").replace("\\", "/"))[:160]
    sig = lesson_signature(
        cat, clean_stage, clean_guidance if guidance else diff_sig, clean_pattern,
        discipline=clean_disc, journal=clean_journal, kind=kind, project=clean_proj,
    )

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
        "project": clean_proj,
        "source": clean_source,
        "file_area": _file_area(file_rel),
        "evidence_kind": evidence_kind,
        "guidance": clean_guidance,
        "anti_pattern": clean_pattern,
        "diff_summary": diff_summary,
    }
    serialized = json.dumps(lesson, ensure_ascii=False, sort_keys=True)
    risks = rosapps.residual_risks(serialized)
    if risks:
        raise ValueError(f"lesson still looks sensitive ({', '.join(risks)}); not saved")

    items_dir = lessons_dir(env) / "items"
    stamp = str(lesson["created_utc"]).replace(":", "")
    path = items_dir / f"{stamp}_{lesson['id']}.json"
    _atomic_write_json(path, lesson, private=True)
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


def _read_store(path: Path, default: dict, strict: bool = False) -> dict:
    if not path.is_file():
        return dict(default)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"{path.name} root must be a JSON object")
        return data
    except (OSError, ValueError) as exc:
        if strict:
            raise ValueError(f"corrupt Hermes store {path}: {exc}") from exc
        return dict(default)


def load_proposals(env: Optional[Mapping[str, str]] = None) -> Dict[str, Dict[str, object]]:
    data = _read_store(lessons_dir(env) / "proposals.json", {"proposals": {}})
    props = data.get("proposals", {})
    return props if isinstance(props, dict) else {}


def _save_proposals(proposals: Dict[str, Dict[str, object]], env: Optional[Mapping[str, str]] = None) -> None:
    _read_store(lessons_dir(env) / "proposals.json", {}, strict=True)  # a corrupt store is never overwritten
    _atomic_write_json(lessons_dir(env) / "proposals.json", {"schema": LESSON_SCHEMA, "proposals": proposals}, private=True)


def load_rules_store(env: Optional[Mapping[str, str]] = None, strict: bool = False) -> Dict[str, object]:
    data = _read_store(lessons_dir(env) / "rules.json", {"schema": LESSON_SCHEMA, "version": 0, "rules": {}}, strict=strict)
    if not isinstance(data.get("rules"), dict):
        if strict:
            raise ValueError("corrupt Hermes rules.json: 'rules' must be a dict")
        data["rules"] = {}
    if not isinstance(data.get("version"), int):
        data["version"] = 0
    return data


def _save_rules_store(store: Dict[str, object], env: Optional[Mapping[str, str]] = None) -> None:
    load_rules_store(env, strict=True)  # refuse to replace a corrupt rules.json with an empty one (data loss)
    _atomic_write_json(lessons_dir(env) / "rules.json", store, private=True)


def cluster_lessons(min_repeats: int = 2, env: Optional[Mapping[str, str]] = None) -> List[Dict[str, object]]:
    """Cluster repeated local lessons with count >= min_repeats (skips boilerplate human_review_edit counts)."""
    if min_repeats < 1:
        raise ValueError("min_repeats must be >= 1")
    groups: Dict[str, List[Dict[str, object]]] = {}
    for item in load_lessons(env):
        if item.get("evidence_kind") == "human_review_edit" and not item.get("anti_pattern"):
            continue  # structural edit telemetry never auto-generates noisy boilerplate rule proposals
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
            "project": str(latest.get("project", "*")),
            "source": str(latest.get("source", "") or latest.get("file_area", "")),
            "guidance": str(latest.get("guidance", "")),
            "anti_pattern": next((str(x.get("anti_pattern", "")) for x in reversed(items) if x.get("anti_pattern")), ""),
        })
    return clusters


def propose_rules(
    min_repeats: int = 2,
    env: Optional[Mapping[str, str]] = None,
    signatures: Optional[set] = None,
) -> List[Dict[str, object]]:
    """Generate or refresh versioned rule proposals from repeated lessons (`>= min_repeats`)."""
    proposals = load_proposals(env)
    now = rosapps.now_utc()
    for cl in cluster_lessons(min_repeats=min_repeats, env=env):
        if signatures is not None and cl["signature"] not in signatures:
            continue
        rid = f"HLR-{cl['signature'][:8]}"
        existing = proposals.get(rid)
        if existing:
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
        else:
            proposals[rid] = {
                "id": rid,
                "version": 1,
                "status": "pending",
                "signature": cl["signature"],
                "kind": cl["kind"],
                "category": cl["category"],
                "stage": cl["stage"],
                "discipline": cl["discipline"],
                "journal": cl["journal"],
                "project": cl.get("project", "*"),
                "source": cl.get("source", ""),
                "guidance": cl["guidance"],
                "anti_pattern": cl["anti_pattern"],
                "lesson_ids": cl["lesson_ids"],
                "repeat_count": cl["count"],
                "created_utc": now,
                "updated_utc": now,
            }
    _save_proposals(proposals, env)
    return list(proposals.values())


def _rule_text(rule: Mapping[str, object]) -> str:
    return "hermes-rule " + json.dumps({k: v for k, v in rule.items() if k != "sig"}, sort_keys=True, ensure_ascii=False)


def signed_rules(env: Optional[Mapping[str, str]] = None, strict: bool = False) -> Tuple[List[Dict[str, object]], List[str]]:
    """(accepted rules that carry the researcher's signature, ids of the others). The list lies outside every project,
    where any program can write, and every project's AI reads it: a rule without the signature is never used. [C125]"""
    good, bad = [], []
    for rid, r in load_rules_store(env, strict=strict).get("rules", {}).items():
        ok = isinstance(r, dict) and r.get("id") == rid and r.get("sig") and rosowner.verify(
            rosowner.public_key(env), _rule_text(r), str(r["sig"]))
        good.append(r) if ok else bad.append(str(rid))
    return good, bad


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
    rule.pop("sig", None)
    rule["sig"] = rosowner.sign(_rule_text(rule))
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
    """Human rejection of a proposed rule; one that was accepted before goes out of use."""
    proposals = load_proposals(env)
    prop = proposals.get(rule_id)
    if not prop:
        raise ValueError(f"unknown proposal '{rule_id}'")
    now = rosapps.now_utc()
    prop["status"] = "rejected"
    prop["updated_utc"] = now
    prop["note"] = scrub_lesson_text(reason)[:300]
    _save_proposals(proposals, env)
    store = load_rules_store(env)
    if store["rules"].pop(rule_id, None):
        store["version"] = int(store.get("version", 0)) + 1
        _save_rules_store(store, env)
    _append_jsonl(
        lessons_dir(env) / "changelog.jsonl",
        {"at": now, "action": "reject", "rule_id": rule_id, "version": prop.get("version", 1), "note": prop["note"]},
    )
    return prop


def rollback_rule(rule_id: str, reason: str = "", env: Optional[Mapping[str, str]] = None) -> Dict[str, object]:
    """Human rollback of an accepted rule: removes it from active rules and logs in changelog."""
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


_CAUSAL_REMOVE_RE = re.compile(
    r"\b(proves|proved|causes|caused|drives|drove|determines|determined|guarantees|guaranteed)\b",
    re.I,
)
_HEDGE_ADD_RE = re.compile(
    r"\b(associated with|correlates? with|correlated with|suggests?|indicates?|appears? to|tends? to|"
    r"co-occurs? with|may reflect|linked to|consistent with)\b",
    re.I,
)
_CAP_FIG_NUM_RE = re.compile(r"\bFig(?:ure)?\.?\s*(\d+)\b", re.I)
_PLURAL_VOICE_RE = re.compile(r"\b(?:we|our)\b")
_SINGULAR_VOICE_RE = re.compile(r"\b(?:I|my|this study|this paper|this work)\b")


def infer_edit_lessons(before: str, after: str, file_rel: str) -> List[Dict[str, str]]:
    """Infer scrubbed, actionable researcher correction lessons from a before/after diff without copying prose."""
    if not before or not after or before == after:
        return []
    b_lines = before.splitlines()
    a_lines = after.splitlines()
    removed_lines: List[str] = []
    added_lines: List[str] = []
    for ln in difflib.unified_diff(b_lines, a_lines, n=0, lineterm=""):
        if ln.startswith("-") and not ln.startswith("---"):
            removed_lines.append(ln[1:])
        elif ln.startswith("+") and not ln.startswith("+++"):
            added_lines.append(ln[1:])
    if not removed_lines or not added_lines:
        return []
    removed_blob = "\n".join(removed_lines)
    added_blob = "\n".join(added_lines)
    out: List[Dict[str, str]] = []
    low_rel = (file_rel or "").replace("\\", "/").lower()

    # 1) Causal verb -> hedged observational phrasing
    if low_rel.endswith(".md"):
        rem_verbs = sorted({m.group(1).lower() for m in _CAUSAL_REMOVE_RE.finditer(removed_blob)})
        add_verbs = {m.group(1).lower() for m in _CAUSAL_REMOVE_RE.finditer(added_blob)}
        dropped_causal = [v for v in rem_verbs if v not in add_verbs]
        if dropped_causal and _HEDGE_ADD_RE.search(added_blob):
            pat = r"\b(?:" + "|".join(re.escape(v) for v in dropped_causal[:6]) + r")\b"
            out.append({
                "category": "prose",
                "stage": "manuscript",
                "kind": "gate",
                "pattern": pat,
                "guidance": "Use hedged observational verbs (e.g. associated with, suggests) instead of causal verbs in non-causal results",
            })

        # 2) US <-> UK spelling consistency edit
        import roslang
        rem_words = set(re.findall(r"\b[a-z]+\b", removed_blob.lower()))
        add_words = set(re.findall(r"\b[a-z]+\b", added_blob.lower()))
        uk_to_us = sorted({uk for us, uk in roslang.US_UK_PAIRS if uk in rem_words and us in add_words and uk not in add_words})
        us_to_uk = sorted({us for us, uk in roslang.US_UK_PAIRS if us in rem_words and uk in add_words and us not in add_words})
        if uk_to_us and not us_to_uk:
            pat = r"\b(?:" + "|".join(re.escape(w) for w in uk_to_us[:10]) + r")\b"
            out.append({
                "category": "prose",
                "stage": "manuscript",
                "kind": "gate",
                "pattern": pat,
                "guidance": "Enforce US English spelling consistently across the manuscript (avoid UK variants)",
            })
        elif us_to_uk and not uk_to_us:
            pat = r"\b(?:" + "|".join(re.escape(w) for w in us_to_uk[:10]) + r")\b"
            out.append({
                "category": "prose",
                "stage": "manuscript",
                "kind": "gate",
                "pattern": pat,
                "guidance": "Enforce UK English spelling consistently across the manuscript (avoid US variants)",
            })

        # 3) Single-author voice correction (we/our -> I/this study)
        if _PLURAL_VOICE_RE.search(removed_blob) and not _PLURAL_VOICE_RE.search(added_blob) and _SINGULAR_VOICE_RE.search(added_blob):
            out.append({
                "category": "prose",
                "stage": "manuscript",
                "kind": "gate",
                "pattern": r"\b(?:we|our)\b",
                "guidance": "Use singular author voice rather than first-person plural in a single-author paper",
            })

    # 4) Figure caption alignment correction (FIGURE_MANIFEST.csv or markdown image caption line)
    is_caption_edit = low_rel.endswith("figure_manifest.csv") or any(
        "![" in ln for ln in removed_lines + added_lines
    )
    if is_caption_edit:
        pat = ""
        # Only emit a regex anti-pattern for explicit placeholder/stale tokens (never block legitimate 'Fig. 1')
        rem_low = removed_blob.lower()
        add_low = added_blob.lower()
        for bad_tok, bad_rx in (
            ("stale label", r"\bstale\s+label\b"),
            ("placeholder", r"\bplaceholder\b"),
            ("draft caption", r"\bdraft\s+caption\b"),
            ("reused caption", r"\breused\s+caption\b"),
            ("todo caption", r"\btodo\s+caption\b"),
        ):
            if bad_tok in rem_low and bad_tok not in add_low:
                pat = bad_rx
                break
        out.append({
            "category": "caption",
            "stage": "figures,manuscript",
            "kind": "gate" if pat else "playbook",
            "pattern": pat,
            "guidance": "Verify every figure caption in FIGURE_MANIFEST.csv matches the plotted figure number, panel labels, and axis labels exactly",
        })
    return out


def project_slug(root: Optional[Path]) -> str:
    if not root:
        return "*"
    slug = ""
    try:
        st = load_state(root)
        slug = str(st.get("project_id") or st.get("project") or "").strip().lower()
    except (OSError, ValueError, SystemExit):
        slug = ""
    if not slug:
        slug = root.resolve().name.strip().lower()
    return re.sub(r"[^a-z0-9_-]", "-", slug).strip("-") or "*"


def _project_context(root: Optional[Path]) -> Tuple[str, str, str]:
    if not root:
        return "*", "*", "*"
    discipline = "*"
    try:
        st = load_state(root)
        discipline = str(st.get("domain") or "*").strip().lower()
    except (OSError, ValueError, SystemExit):
        pass
    journal = "*"
    profile = read_text(root / "submission/JOURNAL_PROFILE.md")
    m = re.search(r"^\s*-\s*\*{0,2}Journal\*{0,2}\s*:\s*(.+)$", profile, re.I | re.M)
    if m:
        j = m.group(1).strip().strip("*").strip()
        if j and not j.startswith("<"):
            journal = j.lower()
    return discipline, journal, project_slug(root)


def pin_project_rules(root: Path, env: Optional[Mapping[str, str]] = None) -> Path:
    """Pin currently accepted Hermes rules into `.ros/hermes_rules_pin.json` and chain SHA-256 into STAGE_MANIFEST."""
    import rosstages
    from rosbase import STAGES, load_state, sha256_file

    store = load_rules_store(env, strict=True)
    pin = {
        "schema": LESSON_SCHEMA,
        "pinned_utc": rosapps.now_utc(),
        "rule_set_version": store.get("version", 0),
        "rules": signed_rules(env, strict=True)[0],
    }
    target = root / PIN_REL
    before = target.read_bytes() if target.is_file() else None
    _atomic_write_json(target, pin, private=False)
    stage_name = STAGES[0]
    if (root / ".ros/state.json").is_file():
        st = load_state(root)
        passed = st.get("passed", {}) if isinstance(st.get("passed"), dict) else {}
        stage_name = next((s for s in STAGES if s not in passed), STAGES[-1])
    try:
        rosstages.append_manifest(root, "hermes-pin", stage_name, pin_sha=sha256_file(target))
    except SystemExit:  # not signed by the researcher: the earlier pin stays
        target.unlink() if before is None else rosio.atomic_write_bytes(target, before)
        raise
    return target


def read_project_pin(root: Optional[Path], strict: bool = False) -> Optional[Dict[str, object]]:
    if not root:
        return None
    p = root / PIN_REL
    if not p.is_file():
        return None
    try:
        import rosstages
        from rosbase import sha256_file

        entries, problems = rosstages.read_manifest(root)
        if problems:
            raise ValueError(f"STAGE_MANIFEST hash chain broken ({problems[0]})")
        expected_sha = ""
        for e in entries:
            if e.get("event") == "hermes-pin" and e.get("pin_sha"):
                expected_sha = str(e["pin_sha"])
        actual_sha = sha256_file(p)
        if not expected_sha or expected_sha != actual_sha:
            raise ValueError(
                f"{PIN_REL} is unverified or tampered (missing/mismatched hermes-pin sha256 in STAGE_MANIFEST.jsonl); "
                f"re-run `rosctl hermes pin-rules`"
            )
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("rules", []), list):
            raise ValueError("malformed hermes_rules_pin.json")
        return data
    except (OSError, ValueError) as exc:
        if strict:
            raise ValueError(f"untrusted/corrupt {PIN_REL}: {exc}") from exc
        return None


def _matches_scope(rule_val: str, target_val: str) -> bool:
    """Exact token matching on comma/semicolon-separated scopes (never substring matching, preventing leaks). [E157]"""
    rv = (rule_val or "*").strip().lower()
    tv = (target_val or "*").strip().lower()
    if rv in {"", "*", "all", "any"}:
        return True
    if tv in {"", "*"}:
        return False
    tokens = [t.strip() for t in re.split(r"[,;]", rv) if t.strip()]
    return tv in tokens


_RULE_US_SPELLING_RE = re.compile(r"\b(?:us|american)\s+(?:english\s+)?spelling\b|\bavoid\s+uk\b", re.I)
_RULE_UK_SPELLING_RE = re.compile(r"\b(?:uk|british)\s+(?:english\s+)?spelling\b|\bavoid\s+us\b", re.I)
_RULE_PLURAL_VOICE_RE = re.compile(r"\b(?:use|prefer|enforce)\s+(?:first-person\s+plural|plural\s+voice|['\"]?we['\"]?)\b", re.I)
_RULE_SINGULAR_VOICE_RE = re.compile(r"\b(?:singular\s+author\s+voice|avoid\s+['\"]?we['\"]?|single-author)\b", re.I)


def _conflicts_with_project_guide(rule: Mapping[str, object], root: Optional[Path]) -> str:
    """Return a non-empty reason if an accepted Hermes rule conflicts with this project's journal guide or writing_profile. [E157]"""
    if not root:
        return ""
    import roslang
    try:
        st = load_state(root) if (root / ".ros/state.json").is_file() else {}
    except (OSError, ValueError, SystemExit):
        st = {}
    wp = roslang.effective_writing_profile(root, st)
    if not wp:
        return ""
    # Shared normalisers: "US English" -> US, "multiple (2)" -> multiple (raw string compares let rules leak). [E157]
    variant = roslang.norm_english_variant(wp)
    authors = roslang.author_mode(wp)
    lang = str(wp.get("manuscript_language") or "English").strip().lower()
    guidance = str(rule.get("guidance") or "")
    pattern = str(rule.get("anti_pattern") or "")

    # 1) Spelling-variant conflict against journal guide / writing_profile
    cat = str(rule.get("category") or "general").lower()
    uk_words = {uk for _, uk in roslang.US_UK_PAIRS}
    us_words = {us for us, _ in roslang.US_UK_PAIRS}
    pat_toks = set(re.findall(r"[a-z]{4,}", pattern.lower()))
    spelling_only_pat = bool(pat_toks) and cat == "prose" and (
        bool(re.search(r"\b(?:spell\w*|variant|british|american|us\s+english|uk\s+english)\b", guidance, re.I))
        or pat_toks.issubset(uk_words | us_words)
    )
    enforces_us = bool(_RULE_US_SPELLING_RE.search(guidance)) or (spelling_only_pat and bool(pat_toks & uk_words) and not (pat_toks & us_words))
    enforces_uk = bool(_RULE_UK_SPELLING_RE.search(guidance)) or (spelling_only_pat and bool(pat_toks & us_words) and not (pat_toks & uk_words))
    if variant == "UK" and enforces_us:
        return "conflicts with project writing_profile english_variant=UK"
    if variant == "US" and enforces_uk:
        return "conflicts with project writing_profile english_variant=US"
    if not roslang.is_english_manuscript(wp) and (enforces_us or enforces_uk):
        return f"English spelling rule skipped for manuscript_language={lang}"

    # 2) Author-count voice conflict
    if authors == "single" and _RULE_PLURAL_VOICE_RE.search(guidance):
        return "conflicts with project writing_profile author_count=single"
    if authors == "multiple" and _RULE_SINGULAR_VOICE_RE.search(guidance):
        return "conflicts with project writing_profile author_count=multiple"
    return ""


def active_rules(
    root: Optional[Path] = None,
    *,
    stage: str = "*",
    discipline: str = "",
    journal: str = "",
    project: str = "",
    env: Optional[Mapping[str, str]] = None,
    strict: bool = False,
) -> List[Dict[str, object]]:
    """Return active rules for this project & context. Uses pinned rules if `.ros/hermes_rules_pin.json` exists."""
    proj_disc, proj_journal, proj_id = _project_context(root)
    disc = discipline or proj_disc
    jour = journal or proj_journal
    proj = project or proj_id
    pin = read_project_pin(root, strict=strict)
    if pin is None and root and (root / PIN_REL).exists():
        return []  # pinned but untrusted: no lessons rather than the unpinned global set (the gate reports it)
    if pin is not None:
        pool = [r for r in pin.get("rules", []) if isinstance(r, dict)]
    else:
        pool = signed_rules(env, strict=strict)[0]
    matched: List[Dict[str, object]] = []
    for r in pool:
        if not _matches_scope(str(r.get("stage", "*")), stage):
            continue
        if not _matches_scope(str(r.get("discipline", "*")), disc):
            continue
        if not _matches_scope(str(r.get("journal", "*")), jour):
            continue
        if not _matches_scope(str(r.get("project", "*")), proj):
            continue
        if _conflicts_with_project_guide(r, root):
            continue
        matched.append(r)
    return sorted(matched, key=lambda r: str(r.get("id", "")))


def applicable_lessons_prompt(
    root: Optional[Path],
    stage: str = "*",
    *,
    discipline: str = "",
    journal: str = "",
    project: str = "",
    env: Optional[Mapping[str, str]] = None,
) -> List[str]:
    """Format accepted, context-matching Hermes lessons for Studio brain prompts (rejects prompt injection)."""
    rules = active_rules(root, stage=stage, discipline=discipline, journal=journal, project=project, env=env)
    out: List[str] = []
    for r in rules:
        g = str(r.get("guidance", "")).strip()
        if not g:
            continue
        if rosqa.scan_injection(g):
            continue  # refuse injecting untrusted prompt-injection text from a tampered pin file
        out.append(f"[{r['id']} / {r.get('category', 'general')} / {r.get('kind', 'lint')}] {g}")
    return out


def check_hermes_rules(
    root: Path,
    stage: str = "manuscript",
    env: Optional[Mapping[str, str]] = None,
) -> Report:
    """Enforce accepted local Hermes lint/gate rules on the project's matching context (fail-closed). [C125]"""
    rep = Report("hermes learned rules")
    try:
        rules = active_rules(root, stage=stage, env=env, strict=True)
        unsigned = [] if (root / PIN_REL).is_file() else signed_rules(env, strict=True)[1]
    except ValueError as exc:
        rep.block(f"{exc} [C125]")
        return rep
    for rid in unsigned:
        rep.block(f"learned rule {rid} is in the list but not signed by you, so no AI is given it: accept it yourself "
                  f"(`rosctl hermes accept-rule --rule-id {rid}`) or remove it (`rosctl hermes rollback-rule --rule-id {rid}`) [C125]")

    enforceable = [r for r in rules if r.get("kind") in {"lint", "gate"} and r.get("anti_pattern")]
    if not enforceable:
        return rep

    ms_files = manuscript_files(root)
    fig_manifest = root / "ledgers/FIGURE_MANIFEST.csv"
    caption_files = list(ms_files) + ([fig_manifest] if fig_manifest.is_file() else [])
    code_files = (
        sorted(p for p in (root / "analysis").rglob("*")
               if p.is_file() and p.suffix.lower() in {".py", ".r", ".jl"} and "tests" not in p.parts)
        if (root / "analysis").is_dir() else []
    )
    for rule in enforceable:
        rid = str(rule.get("id", "HLR"))
        cat = str(rule.get("category", "general"))
        kind = str(rule.get("kind", "lint"))
        guidance = str(rule.get("guidance", ""))
        if rosqa.scan_injection(guidance):
            rep.block(f"Hermes rule {rid} contains prompt-injection text and is rejected [C125]")
            continue
        try:
            safe_pat = validate_safe_pattern(str(rule["anti_pattern"]))
            rx = re.compile(safe_pat, re.I)
        except (ValueError, re.error) as exc:
            rep.block(f"Hermes rule {rid} has invalid/unsafe anti_pattern ({exc}) [C125]")
            continue
        if cat in {"stats", "cleaning"} and code_files:
            targets = code_files
        elif cat in {"caption", "figure"}:
            targets = caption_files
        else:
            targets = ms_files
        for p in targets:
            text = strip_code(read_text(p)) if p.suffix == ".md" else read_text(p)
            m = None
            for line in text.splitlines():
                m = rx.search(line[:4000])
                if m:
                    break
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
