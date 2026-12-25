#!/usr/bin/env python3
"""rosctl - the gatekeeper of Q1 Research OS.

Turns research-quality rules into machine-checked gates so an AI agent
(Antigravity, Claude Code, Codex, OpenCode, ...) cannot silently skip them.

Stdlib only. Python >= 3.9.  Run `rosctl --help`.
"""

from __future__ import annotations

import argparse
import csv
import io
import getpass
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import struct
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))  # siblings load even when started through a symlink

import rosio  # noqa: E402
from rosbase import *  # noqa: E402,F401,F403  (layered: base <- proposal <- checks <- stages <- rosctl)
from rosproposal import *  # noqa: E402,F401,F403
from roschecks import *  # noqa: E402,F401,F403
from rosknow import *  # noqa: E402,F401,F403
from rosstages import *  # noqa: E402,F401,F403
from rosstages import _check_search_log  # noqa: E402,F401  (used by tests through rosctl)
from rospacket import *  # noqa: E402,F401,F403
import rosselftest  # noqa: E402
import rossetup  # noqa: E402
import rosattrib  # noqa: E402
import rosapps  # noqa: E402
import roshermes  # noqa: E402
import roshuman  # noqa: E402
import roslatex  # noqa: E402
import roscontext  # noqa: E402
import rosscope  # noqa: E402
import roslang  # noqa: E402
import rosprompts  # noqa: E402
import rosstudio  # noqa: E402
import rosmanu  # noqa: E402
import rossearch  # noqa: E402
import rossnowball  # noqa: E402
import rosscreen  # noqa: E402
import roszotero  # noqa: E402
import rosquick  # noqa: E402
import rospdfimg  # noqa: E402
import rosgraph  # noqa: E402
import roseval  # noqa: E402
import rosbridge  # noqa: E402
from rosbridge import check_bridge  # noqa: E402,F401  (named in core/CONTROLS.csv)


# --------------------------------------------------------------------------- commands
SUBMIT_YOURSELF = ("Package ready. You submit it yourself, in your own browser. The agent will not submit. "
                   "Stage 12 (revision) starts only when a decision letter arrives (owner decision 2026-12-05).")


def find_root(start: Path) -> Path:
    for p in [start, *start.parents]:
        if (p / STATE_FILE).exists():
            return p
    nearby = sorted(p.parent.parent for p in start.glob("*/.ros/state.json"))
    hint = "".join(f"\n  cd {p} && rosctl <command>" for p in nearby[:5])
    raise SystemExit("error: not inside a Q1 Research OS project (no .ros/state.json)."
                     + (f" Projects found below this folder:{hint}" if nearby else " Use `rosctl init <dir>`."))


def init_collisions(target: Path) -> List[str]:
    """Files that `init` would overwrite - init must never destroy existing work. What an `init` that was cut short left
    (the same bytes, or the first part of them) holds no work, so running it again finishes the project."""
    dests = {Path(n): FRAMEWORK_ROOT / "core/CONSTITUTION.md" for n in ("AGENTS.md", "CLAUDE.md", "GEMINI.md")}
    tpl = FRAMEWORK_ROOT / "templates/project"
    dests.update({p.relative_to(tpl): p for p in tpl.rglob("*") if p.is_file()})
    skills = FRAMEWORK_ROOT / "skills"
    for d in (".claude/skills", ".agents/skills", ".agent/skills"):
        dests.update({Path(d) / p.relative_to(skills): p for p in skills.rglob("*") if p.is_file()})
    return [str(d) for d, src in dests.items() if (target / d).exists()
            and not ((target / d).is_file() and src.read_bytes().startswith((target / d).read_bytes()))]


def copy_extra_skills(source: str, dest: Path) -> None:
    """Copy third-party skill folders (each with SKILL.md); framework skills win on name clashes."""
    if not source:
        return
    src = Path(source).expanduser()
    if not src.is_dir():
        print(f"warning: extra skills dir {src} not found; skipped")
        return
    for skill in sorted(p for p in src.iterdir() if (p / "SKILL.md").is_file()):
        if (dest / skill.name).exists():
            continue
        rosio.copy_tree(skill, dest / skill.name)


def cmd_init(args: argparse.Namespace) -> int:
    target = Path(args.dir).resolve()
    valid_dom = bool(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,63}", args.domain)) and ".." not in args.domain
    domain_src = (FRAMEWORK_ROOT / "domains" / args.domain) if valid_dom else Path("/nonexistent")
    registry = load_disciplines(FRAMEWORK_ROOT)
    if not valid_dom or (not domain_src.is_dir() and args.domain not in registry):
        print(unknown_discipline(FRAMEWORK_ROOT, args.domain))
        return 2
    if (target / STATE_FILE).exists():
        print(f"error: {target} is already a project")
        return 2
    modes = [m.strip() for m in args.mode.split(",") if m.strip()]
    for m in modes:
        if m in PLANNED_MODES:
            print(f"error: mode '{m}' is not supported yet: {PLANNED_MODES[m]}. Using the quantitative gates for it "
                  f"would block or pass the wrong things, so rosctl refuses instead.")
            return 2
        if m not in MODES:
            print(f"error: unknown mode '{m}'. Modes: {', '.join(MODES)} (planned: {', '.join(PLANNED_MODES)})")
            return 2
    clashes = init_collisions(target)
    if clashes:
        print("error: refusing to overwrite existing files (move or rename them first):")
        for c in clashes[:20]:
            print(f"  {c}")
        return 2
    rosio.copy_tree(FRAMEWORK_ROOT / "templates/project", target)
    constitution = read_text(FRAMEWORK_ROOT / "core/CONSTITUTION.md")
    for name in ("AGENTS.md", "CLAUDE.md", "GEMINI.md"):
        rosio.atomic_write_text(target / name, constitution)
    if domain_src.is_dir():
        rosio.copy_tree(domain_src, target / ".ros/domain")
    else:
        write_weak_pack(registry[args.domain], target / ".ros/domain")
    rosio.copy_tree(FRAMEWORK_ROOT / "core", target / ".ros/core")
    for skills_dir in (".claude/skills", ".agents/skills", ".agent/skills"):
        rosio.copy_tree(FRAMEWORK_ROOT / "skills", target / skills_dir)
        copy_extra_skills(args.extra_skills, target / skills_dir)
    state = {"version": STATE_VERSION, "framework_version": VERSION, "domain": args.domain,
             "modes": modes, "created": now_utc(), "passed": {}, "approvals": {}}
    if args.track:
        state["track"] = args.track
    save_state(target, state)
    if not git(["rev-parse", "--git-dir"], target):
        git(["init", "-q"], target)
    commit_hook(target)
    if args.track:
        append_manifest(target, rosloop.TRACK_EVENT, "intake", track=args.track, reason="chosen at rosctl init")
    seal(target, core_files(target))
    if args.track == "A":
        (target / rosloop.BRIEF).parent.mkdir(parents=True, exist_ok=True)
        rosio.atomic_copy(FRAMEWORK_ROOT / rosloop.BRIEF_TEMPLATE, target / rosloop.BRIEF)
    print(f"Created project at {target} (domain: {args.domain}; modes: {', '.join(modes)}; "
          f"proposal track: {args.track or 'not chosen'}).")
    print(f"Domain coverage: {COVERAGE_TEXT[domain_coverage(FRAMEWORK_ROOT, {'domain': args.domain})]}")
    print({"A": f"Next: fill {rosloop.BRIEF}, then `rosctl gate intake`; the literature stage comes before the proposal.",
           "B": "Next: write PROPOSAL.md (see docs/PROPOSAL_GUIDE.md), then `rosctl lint-proposal`."}.get(
        args.track, "Next: choose the proposal track (owner: `rosctl track set A|B --reason \"...\"`): A = no proposal "
                    "yet, B = you have one."))
    return 0


def cmd_domain(args: argparse.Namespace) -> int:
    """`domain list` shows the registry; `domain init <id>` installs a discipline pack into this project. [C88]"""
    registry = load_disciplines(FRAMEWORK_ROOT)
    if args.action == "list":
        for row in registry.values():
            flag = "" if url_resolved(row) else f"  [source URL: HTTP {row['url_status'] or 'not checked'}]"
            print(f"  {row['tier']}  {row['id']:<26} {row['name']}{flag}")
        print(f"{len(registry)} disciplines; tier A = deep pack, B = registry only (coverage: weak).")
        return 0
    if not args.discipline:
        print("error: `rosctl domain init <discipline>` needs a discipline id")
        return 2
    if args.discipline not in registry:
        print(unknown_discipline(FRAMEWORK_ROOT, args.discipline))
        return 2
    root = find_root(Path.cwd())
    state = load_state(root)
    pack = root / ".ros/domain"
    if not pack_is_blank(FRAMEWORK_ROOT, pack):
        print(f"error: .ros/domain is not the blank template (domain: {state.get('domain')}); refusing to overwrite it. "
              f"Move it away first if you really want to replace it.")
        return 2
    install_pack(FRAMEWORK_ROOT, registry[args.discipline], pack)
    state["domain"] = args.discipline
    save_state(root, state)
    print(f"Installed domain pack '{args.discipline}'. Coverage: {COVERAGE_TEXT[domain_coverage(FRAMEWORK_ROOT, state)]}")
    return 0


def cmd_knowledge(args: argparse.Namespace) -> int:
    """Propose (agent or human), then accept or roll back (human only) a change to a pack or the registry. [C89]"""
    if args.action == "list":
        props = list_proposals(FRAMEWORK_ROOT)
        if not props:
            print("No knowledge proposals yet. Add one with `rosctl knowledge propose`.")
        for p in props:
            print(f"  {p['id']}  {p['status']:<11} {p['target']}  (source {p['source']})")
        return 0
    if args.action == "propose":
        if not (args.target and args.text and args.source):
            print("error: propose needs --target, --text and --source")
            return 2
        prop = propose_knowledge(FRAMEWORK_ROOT, args.target, args.text, args.source)
        print(f"Recorded {prop['id']} (source HTTP {prop['source_status']}). Nothing changed yet: the owner reviews it "
              f"and runs `rosctl knowledge accept {prop['id']}`.")
        return 0
    if not args.id:
        print(f"error: `rosctl knowledge {args.action}` needs a proposal id (K0001)")
        return 2
    if _human_guard("AI agents: STOP here, show the proposal to the owner, and ask them to run this command.",
                    prove=f"knowledge {args.action} {args.id}"):
        return 3
    fn = accept_knowledge if args.action == "accept" else rollback_knowledge
    version = fn(FRAMEWORK_ROOT, args.id)
    print(f"{args.action} {args.id}: knowledge version {version} (see knowledge/CHANGELOG.md; commit it with git).")
    return 0


def cmd_lesson(args: argparse.Namespace) -> int:
    """Keep a project lesson only with checkable evidence. [C90]"""
    root = find_root(Path.cwd())
    if len(args.text.split()) < MIN_LESSON_WORDS:
        print(f"error: a lesson needs >= {MIN_LESSON_WORDS} words")
        return 2
    err = lesson_evidence_error(root, args.evidence)
    if err:
        print(f"error: {err}")
        return 2
    lid = f"L{len(read_csv(root / LESSONS)) + 1}"
    rosauto.append_row(root / LESSONS, LESSON_HEADER, {"id": lid, "date_utc": now_utc(), "lesson": args.text.strip(),
                                                       "evidence": args.evidence})
    print(f"Recorded lesson {lid}. To carry it into a domain pack for future projects, use `rosctl knowledge propose`.")
    return 0


MIN_CHANGE_REASON_WORDS = 3
MAX_SAVED_BLOCKERS = 10


def project_path(root: Path, path: str) -> str:
    """A user-typed path as a project-relative posix path; paths outside the project are refused."""
    full = (Path.cwd() / path).resolve()
    try:
        return full.relative_to(root.resolve()).as_posix()
    except ValueError:
        raise SystemExit(f"error: {path} is outside the project {root}")


PRE_REVIEW_RENAMES = {"PRE_REVIEW_S1.md": "PRE_REVIEW_literature.md", "PRE_REVIEW_S2.md": "PRE_REVIEW_protocol.md"}


def migrate_state(state: dict) -> dict:
    """v1 (S0-S10) or v2/v3.x (12 stages) -> v4 (13 named stages incl. human_review). Passes and approvals keep
    their records under canonical names; any new stage starts open."""
    new = dict(state)
    for key in ("passed", "approvals"):
        new[key] = {LEGACY_STAGE_IDS.get(k, k): v for k, v in state.get(key, {}).items()}
        unknown = [k for k in new[key] if k not in STAGES]
        if unknown:
            raise SystemExit(f"error: cannot migrate unknown stage keys {unknown}; fix .ros/state.json by hand")
    if isinstance(new.get("blocked"), dict) and new["blocked"].get("stage"):
        old_b = str(new["blocked"]["stage"])
        new["blocked"] = {**new["blocked"], "stage": LEGACY_STAGE_IDS.get(old_b, old_b)}
    new.update(version=STATE_VERSION, framework_version=VERSION, modes=state.get("modes") or ["quantitative"],
               migrated_from=state.get("framework_version", "1.x"), migrated_at=now_utc())
    return new


def _upgrade_figure_manifest_caption(root: Path) -> bool:
    """Atomically add `caption` column to ledgers/FIGURE_MANIFEST.csv and backfill from existing manuscript embeds."""
    path = root / "ledgers/FIGURE_MANIFEST.csv"
    if not path.is_file():
        return False
    rows = read_csv(path)
    with rosio.open_csv(path) as fh:
        header = [c.strip() for c in next(csv.reader(fh), []) if c.strip()]
    if not header or "caption" in header:
        return False
    # Backfill captions from existing ![caption](...) embeds so existing v1-v3 projects don't break on C120
    embed_caps: Dict[str, str] = {}
    for mf in manuscript_files(root):
        for m in rosjournal.CAPTIONED_IMAGE_RE.finditer(read_text(mf)):
            embed_caps[Path(m.group(2)).name] = " ".join(m.group(1).split())
    new_header = [*header, "caption"]
    with atomic_open(path) as fh:
        w = csv.DictWriter(fh, fieldnames=new_header, lineterminator="\n")
        w.writeheader()
        for r in rows:
            row_out = {k: r.get(k, "") for k in new_header}
            fname = Path(row_out.get("figure_file", "")).name
            if fname and fname in embed_caps:
                row_out["caption"] = embed_caps[fname]
            w.writerow(row_out)
    return True


NO_ATTRIBUTION = {"commit": "", "pr": "", "sessionUrl": False}  # Claude Code adds no credit line; the hook checks it


def _upgrade_claude_settings_deny(root: Path) -> bool:
    """Non-destructively append newly required v4 deny rules to .claude/settings.json."""
    path = root / ".claude/settings.json"
    if not path.is_file():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    deny = data.setdefault("permissions", {}).setdefault("deny", [])
    added = [r for r in CLAUDE_REQUIRED_DENY if r not in deny]
    if not added and data.get("attribution") == NO_ATTRIBUTION:
        return False
    data["attribution"] = NO_ATTRIBUTION
    deny.extend(added)
    rosio.atomic_write_text(path, json.dumps(data, indent=2) + "\n")
    return True


def commit_hook(root: Path) -> None:
    """Every commit of the project, by whichever agent, passes the no-AI-credit check. [C142]"""
    top = git(["rev-parse", "--show-toplevel"], root)
    if top and Path(top).resolve() == root.resolve():  # a surrounding repository belongs to somebody else
        note = rosattrib.install_hook(root)
        if note:
            print(f"note: {note}")


def _upgrade_reference_ledger(root: Path) -> bool:
    """Append columns added by later versions (published_doi, venue_status) without touching existing values."""
    path = root / rosrefs.LEDGER
    if not path.is_file():
        return False
    with rosio.open_csv(path) as fh:
        reader = csv.DictReader(fh)
        header = [h.strip() for h in reader.fieldnames or []]
        rows = list(reader)
    missing = [c for c in rosrefs.COLUMNS if c not in header]
    if not header or not missing:
        return False
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=header + missing, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({**{k.strip(): v for k, v in r.items() if k}, **{c: "" for c in missing}})
    with sealed(root, rosrefs.LEDGER.as_posix()):
        atomic_write_text(path, out.getvalue())
    return True


def _refresh_framework_files(root: Path, state: dict) -> List[str]:
    """Refresh every rosctl-managed copy in the project (never the owner's files). Returns what changed."""
    changes: List[str] = []
    if _upgrade_claude_settings_deny(root):
        changes.append("upgraded .claude/settings.json (current deny rules, no AI credit in commits)")
    if _upgrade_reference_ledger(root):
        changes.append(f"added missing columns to {rosrefs.LEDGER}")
    for sdir in (".claude/skills", ".agent/skills", ".agents/skills"):
        if (root / sdir).is_dir():
            rosio.copy_tree(FRAMEWORK_ROOT / "skills", root / sdir)
    rosio.copy_tree(FRAMEWORK_ROOT / "core", root / ".ros/core")  # rosctl-managed copy
    seal(root, core_files(root))
    changes.append("refreshed skills and .ros/core")
    commit_hook(root)
    dom = str(state.get("domain") or "").strip()
    domains_root = (FRAMEWORK_ROOT / "domains").resolve()
    if dom and dom != "_template" and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,60}", dom):
        cand_dom = (domains_root / dom).resolve()
        if domains_root in cand_dom.parents and cand_dom.is_dir() and (root / ".ros/domain").is_dir():
            rosio.copy_tree(cand_dom, root / ".ros/domain")
            changes.append(f"refreshed Tier-A domain pack '.ros/domain' ({dom})")
    return changes


def cmd_migrate(args: argparse.Namespace) -> int:
    root = find_root(Path.cwd())
    path = root / STATE_FILE
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        raise rosio.Unreadable(path, "it is damaged") from None
    raw_ver = state.get("version", 1)
    try:
        old_ver = int(raw_ver)
    except (TypeError, ValueError):
        raise SystemExit(f"error: malformed state version {raw_ver!r} in {STATE_FILE}")
    if old_ver >= STATE_VERSION:
        # Same state schema, older framework (e.g. v4.0 -> v4.1): still refresh rosctl-managed copies, or the
        # project keeps old skills, core CSVs and deny rules and silently diverges from the gates that run.
        changes = _refresh_framework_files(root, state)
        if state.get("framework_version") != VERSION:
            changes.append(f"framework_version {state.get('framework_version')} -> {VERSION}")
            state["framework_version"] = VERSION
            save_state(root, state)
        print(f"Already on the latest v4 stage registry (state v{STATE_VERSION}); " + "; ".join(changes) + ".")
        return 0
    new = migrate_state(state)
    backup = path.with_name(f"state.v{old_ver}.json")
    if not backup.exists():
        rosio.atomic_write_text(backup, path.read_text(encoding="utf-8"))
    for old, newname in PRE_REVIEW_RENAMES.items():
        src, dst = root / "review" / old, root / "review" / newname
        if src.exists() and not dst.exists():
            src.rename(dst)
            print(f"renamed review/{old} -> review/{newname}")
    if _upgrade_figure_manifest_caption(root):
        print("upgraded ledgers/FIGURE_MANIFEST.csv header with 'caption' column")
        new_fm_sha = sha256_file(root / "ledgers/FIGURE_MANIFEST.csv")
        for rec in new.get("passed", {}).values():
            if isinstance(rec, dict) and isinstance(rec.get("inputs"), dict) and "ledgers/FIGURE_MANIFEST.csv" in rec["inputs"]:
                rec["inputs"]["ledgers/FIGURE_MANIFEST.csv"] = new_fm_sha
    for change in _refresh_framework_files(root, new):
        print(change)
    if not new.get("writing_profile"):
        parsed_wp = roslang.parse_writing_profile(read_text(root / "PROPOSAL.md"))
        if parsed_wp:
            new["writing_profile"] = parsed_wp
            missing_wp = [k for k in roslang.REQUIRED_PROFILE_FIELDS if not parsed_wp.get(k)]
            if missing_wp:
                print(f"partially backfilled writing_profile from PROPOSAL.md (still missing: {', '.join(missing_wp)}; "
                      f"set them via `rosctl writing-profile set ...`)")
            else:
                print("backfilled writing_profile from PROPOSAL.md")
    save_state(root, new)
    print(f"Migrated to v4 (state v{STATE_VERSION}; backup: {backup.relative_to(root)}). Stage names: {', '.join(STAGES)}.")
    if old_ver == 1:
        print("New stage 'understanding' is open: every later gate waits for it (see the 01_understanding playbook).")
        if new.get("approvals"):
            print(f"Approvals from v1 ({', '.join(new['approvals'])}) have no STAGE_MANIFEST entry: the owner re-runs "
                  "`rosctl approve` for each once.")
    if ("submission" in new.get("passed", {}) or "submission" in new.get("approvals", {})) and "human_review" not in new.get("approvals", {}):
        print("Note: pre-v4 'submission' state was grandfathered; run `rosctl human-review brief` before any new submission.")
    print("New stage 'human_review' sits between 'review' and 'submission' (see the 10_human_review playbook).")
    print("Skills, .ros/core, and Tier-A .ros/domain were updated. To refresh your copy of CONSTITUTION.md:")
    const_q = shlex.quote(str(FRAMEWORK_ROOT / "core/CONSTITUTION.md"))
    print(f"  cp {const_q} AGENTS.md && cp {const_q} CLAUDE.md && cp {const_q} GEMINI.md")
    return 0


def cmd_import_proposal(args: argparse.Namespace) -> int:
    """Bring an existing proposal (md/txt/docx/pdf) into the project without overwriting the owner's work. [C86]"""
    root = find_root(Path.cwd())
    src = Path(args.file).expanduser().resolve()
    if not src.is_file():
        print(f"error: {args.file} is not a file")
        return 2
    text, tool = convert_proposal(src)
    sha = sha256_file(src)
    kept = root / "proposal/source" / f"{sha[:12]}_{src.name}"
    if not kept.exists():
        kept.parent.mkdir(parents=True, exist_ok=True)
        rosio.atomic_copy(src, kept)
        kept.chmod(0o444)
    current = read_text(root / "PROPOSAL.md")
    template = read_text(FRAMEWORK_ROOT / "templates/project/PROPOSAL.md")
    untouched = not current.strip() or current == template
    target = "PROPOSAL.md" if untouched else "proposal/PROPOSAL.imported.md"
    (root / target).parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_write_text(root / target, text if text.endswith("\n") else text + "\n")
    rep = lint_proposal(root / target)
    lines = import_report(src, sha, tool, target, text, "" if untouched else current)
    lines += ["", f"## Lint: score {proposal_score(rep)}/100, {len(rep.blockers)} blocker(s)", ""]
    lines += [f"- {b}" for b in rep.blockers]
    rosio.atomic_write_text(root / "proposal/IMPORT_REPORT.md", "\n".join(lines) + "\n")
    print(f"Imported {src.name} with {tool} -> {target} (original kept read-only at {kept.relative_to(root)}).")
    print(f"Lint: score {proposal_score(rep)}/100, {len(rep.blockers)} blocker(s). Report: proposal/IMPORT_REPORT.md")
    if not untouched:
        print("PROPOSAL.md already had your text, so it was left unchanged; merge from proposal/PROPOSAL.imported.md.")
    if untouched and not rep.blockers:
        print("Next: rosctl gate intake")
    else:
        print("Next: ask the agent to work in the blockers of that report with the q1-proposal skill (it must not invent content), then: "
              "rosctl lint-proposal")
    return 0


def cmd_lint_proposal(args: argparse.Namespace) -> int:
    rep = lint_proposal(Path(args.file))
    rep.print()
    print(f"Proposal readiness score: {proposal_score(rep)}/100 (pass = no blockers)")
    return 0 if rep.ok else 1


CODE_TAG = re.compile(r"\s*\[((?:[CEH]\d+[a-z]?)(?:\s*,\s*[CEH]\d+[a-z]?)*)\]\s*$")


def plain_item(text: str, root: Optional[Path] = None) -> dict:
    """A blocker or warning split into the reader's sentence, its control codes, the place (`file:line`, needs the
    project) and the command that fixes it."""
    rel, line = roscontext.locate(root, text) if root else ("", 0)
    pre = re.match(r"^(?:\s*\[(?![CEH]\d)[^\]]+\])*\s*", text)  # '[report] [sub-report] ' tags
    text = text[:pre.end()] + canonical_tags(text[pre.end():])  # a leading '[C139, E159]' tag moves to the end
    m = CODE_TAG.search(text)
    codes = [c.strip() for c in m.group(1).split(",")] if m else []
    body = CODE_TAG.sub("", text)
    prefix = re.match(r"^(\s*\[[^\]]+\])+\s*", body)
    where = re.findall(r"\[([^\]]+)\]", prefix.group(0)) if prefix else []
    checks = [w for w in where if "/" not in w and "." not in w]  # drop file-name tags
    return {"text": body[prefix.end():] if prefix else body, "codes": codes, "check": (checks or [""])[-1],
            "where": f"{rel}:{line}" if line else rel, "fix": next((h for needle, h in NEXT_HINTS if needle in text), "")}


def report_dict(rep: Report, root: Optional[Path] = None) -> dict:
    return {"title": rep.title, "ok": rep.ok, "blockers": [plain_item(b, root) for b in rep.blockers],
            "warnings": [plain_item(w, root) for w in rep.warnings]}


def emit_json(obj: dict) -> None:
    """One JSON document on stdout (schema 1): the desktop apps read this instead of scraping text."""
    print(json.dumps({"schema": 1, "rosctl": VERSION, **obj}, ensure_ascii=False, indent=1))


def status_dict(root: Path, state: dict) -> dict:
    stale = stale_stages(root, state)
    stages = []
    for pos, st in enumerate(STAGES):
        stages.append({"id": st, "position": pos, "name": STAGE_NAMES[st], "passed": st in state.get("passed", {}),
                       "stale": st in stale, "needs_approval": st in APPROVAL_STAGES,
                       "approved": st in state.get("approvals", {})})
    return {"project": str(root), "domain": state.get("domain"), "current": current_stage(state), "stages": stages,
            "blocked": state.get("blocked"), "overrides": override_lines(root)}


MAX_STATUS_BLOCKERS = 5


def last_work(root: Path) -> List[str]:
    """Where the previous session stopped: the last logged run and the files written last (a half-written one is there)."""
    out = []
    runs = read_csv(root / "ledgers/RUN_LOG.csv")
    if runs:
        r = runs[-1]
        failed = "" if r.get("exit_code") == "0" else " <- FAILED: look at this first"
        out.append(f"Last run: {r.get('timestamp_utc')} `{r.get('command', '')[:120]}` exit code {r.get('exit_code')}{failed}")
    found = [p for d in roscontext.PROJECT_DIRS + ("analysis", "results", "notes") for p in (root / d).glob("*")]
    found += [p for d in ("analysis", "results", "manuscript", "literature") for p in (root / d).glob("*/*")] + [root / "PROPOSAL.md"]
    files = [p for p in found if p.is_file() and p.suffix not in {".pyc", ".lock"}
             and p.name not in {"STAGE_MANIFEST.jsonl", "OUTPUT_MANIFEST.jsonl", "RUN_LOG.csv"}]
    for p in sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)[:3]:
        when = datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        out.append(f"Last changed: {when} {p.relative_to(root).as_posix()}")
    return out


def cmd_status(args: argparse.Namespace) -> int:
    root = find_root(Path.cwd())
    state = load_state(root)
    if getattr(args, "json", False):
        emit_json({"command": "status", **status_dict(root, state)})
        return 0
    print(f"Project: {root}  domain={state.get('domain')}  modes={','.join(project_modes(state))}  "
          f"framework={state.get('framework_version')}")
    print(f"Domain coverage: {COVERAGE_TEXT[domain_coverage(FRAMEWORK_ROOT, state)]}")
    stale = stale_stages(root, state)
    for pos, st in enumerate(STAGES):
        mark = ("STALE" if st in stale else "PASS ") if st in state.get("passed", {}) else "....."
        appr = ""
        if st in APPROVAL_STAGES:
            appr = "  [approved]" if st in state.get("approvals", {}) else "  [needs owner approval]"
            appr = "  [approval stale]" if st in stale and st in state.get("approvals", {}) else appr
        print(f"  {mark}  {pos:>2}. {st:<13} {STAGE_NAMES[st]}{appr}")
    print(f"Current stage: {current_stage(state)}")
    blocked = state.get("blocked")
    if blocked:
        print(f"BLOCKED at {blocked['stage']} since {blocked['at']} ({blocked['count']} blocker(s)):")
        for b in blocked["blockers"][:MAX_STATUS_BLOCKERS]:
            print(f"  - {b[:200]}")
        print(f"Resume: fix these, then `rosctl gate {blocked['stage']}` (`rosctl next` shows which one to do now, and how).")
    for line in last_work(root):
        print(line)
    if current_stage(state) != "DONE":
        print("Continue here: rosctl next   (it prints ONE next action first)")
    if stale:
        signed = [st for st in stale if st in state.get("approvals", {})]
        if signed:
            print(f"Inputs changed since pass/approval: {', '.join(stale)}. Run `rosctl change --reason \"<why>\"`.")
        else:
            print(f"Files of {', '.join(stale)} were edited after the stage passed. The next gate that passes checks them again "
                  f"and clears this. Only if the study itself changed: `rosctl change --reason \"<why>\"`.")
    overrides = override_lines(root)
    if overrides:
        print(f"Checklist overrides ({len(overrides)}, see {OVERRIDES}):")
        for line in overrides:
            print(f"  - {line}")
    return 0


def stale_stages(root: Path, state: dict) -> List[str]:
    """Passed or approved stages whose recorded input fingerprint no longer matches the files."""
    entries, _ = read_manifest(root)
    cache: Dict[str, str] = {}
    out = []
    for st in STAGES:
        passed = state.get("passed", {}).get(st, {})
        entry = approval_entry(entries, st, state.get("approvals", {}).get(st, {}))
        if ("inputs" in passed and unowned_changes(root, state, st, pass_changes(passed["inputs"], fingerprint(root, [st], cache)))) or (
                entry and unowned_changes(root, state, st, changed_inputs(entry.get("inputs", {}),
                                                                     fingerprint(root, approval_window(st), cache)))):
            out.append(st)
    return out


def cmd_change(args: argparse.Namespace) -> int:
    """Requirement change: find what changed, reset only the affected stages and every later one, log why. [C83]"""
    root = find_root(Path.cwd())
    with file_lock(root / STATE_FILE):  # a gate running now must not write the old approvals back
        return _change(root, args)


def log_change(root: Path, e: dict) -> None:
    rosauto.append_row(root / CHANGE_LOG, CHANGE_HEADER, dict(zip(CHANGE_HEADER, [
        e["at"], "rosctl change", e["reason"], *(";".join(e[k]) for k in ("changed", "passes_reset", "approvals_reset")), e["hash"]])))


def _change(root: Path, args: argparse.Namespace) -> int:
    state = load_state(root)
    reason = args.reason.strip()
    if len(reason.split()) < MIN_CHANGE_REASON_WORDS:
        print(f"error: --reason needs at least {MIN_CHANGE_REASON_WORDS} words saying what changed and why")
        return 2
    entries, problems = read_manifest(root)
    if problems:
        print(f"error: {problems[0]}. Restore it from git first.")
        return 1
    drop_taken_back(state, entries)
    logged = {r.get("manifest") for r in read_csv(root / CHANGE_LOG)}
    for e in entries:  # a row lost by a kill or a deletion comes back from the manifest
        if e.get("event") == "change" and e["hash"] not in logged:
            log_change(root, e)
            print(f"Written back to {CHANGE_LOG}: the change of {e['at']}.")
    save_state(root, state)
    reopened = rosloop.reopen_if_changed(root, state, f"rosctl change: {reason}")
    if reopened:
        save_state(root, state)
        print(f"Proposal approval voided: round {reopened} is open (logged in {rosloop.ROUNDS}); the owner re-runs "
              f"`rosctl approve proposal` before protocol.")
    cache: Dict[str, str] = {}
    changed = {project_path(root, p) for p in args.paths}
    for st, rec in state.get("passed", {}).items():
        changed.update(unowned_changes(root, state, st, pass_changes(rec["inputs"], fingerprint(root, [st], cache)))
                       if "inputs" in rec else [])
    for st, appr in state.get("approvals", {}).items():
        entry = approval_entry(entries, st, appr)
        changed.update(unowned_changes(root, state, st, changed_inputs(entry.get("inputs", {}),
                                                                  fingerprint(root, approval_window(st), cache)))
                       if entry else [])
    excluded = rosloop.excluded_inputs(root)
    for rel in sorted(changed):  # a deleted input is still a known one; a typing error is not
        if not (root / rel).exists() and not stages_reading(rel, excluded):
            print(f"error: {rel} is read by no stage, and no such file exists: check the name. Nothing was recorded.")
            return 2
    affected = sorted({st for rel in changed for st in stages_reading(rel, excluded)}, key=STAGES.index)
    if not affected:
        print("No registered stage input changed" + (f" ({', '.join(sorted(changed))} is read by no stage)" if changed
                                                       else "") + "; nothing to reset.")
        return 0
    later = STAGES[STAGES.index(affected[0]):]
    passes = [s for s in later if s in state.get("passed", {})]
    approvals = [s for s in later if s in state.get("approvals", {})]
    for s in passes:
        state["passed"].pop(s)
    for s in approvals:
        state["approvals"].pop(s)  # the protocol freeze (protocol_hash) stays: core edits still go under Deviations
    if state.get("blocked", {}).get("stage") in later:
        state.pop("blocked")  # that list was about files as they were before the change
    state.pop("ready", None)
    if "human_review" in passes or "human_review" in approvals:
        state.pop("human_review_freeze", None)  # unfreeze manuscript so the researcher can revise & re-sign off
    files = sorted(changed)
    append_manifest(root, "change", affected[0], reason=reason, changed=files, passes_reset=passes,
                    approvals_reset=approvals)
    log_change(root, read_manifest(root)[0][-1])
    save_state(root, state)
    print(f"Changed: {', '.join(files)}")
    print(f"Directly affected stages: {', '.join(affected)}")
    print(f"Reset passes: {', '.join(passes) or 'none'};  reset approvals: {', '.join(approvals) or 'none'}")
    if "protocol" in approvals:
        print("The protocol stays frozen: record any consequence for the analysis under '## Deviations'.")
    print(f"Redo from: {affected[0]}  ->  `rosctl gate {affected[0]}`. Logged in {CHANGE_LOG}.")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    """Evidence that the OS was used: the manifest chain is intact and every approval matches it. [C82]"""
    root = find_root(Path.cwd())
    state = load_state(root)
    entries, problems = read_manifest(root)
    rep = Report("verify")
    for p in problems:
        rep.block(p)
    upto = next((s for s in reversed(STAGES) if s in state.get("approvals", {})), STAGES[0])
    rep.extend(check_approval_integrity(root, state, upto, entries, {}))
    stale = [s for s in stale_stages(root, state) if s in state.get("passed", {}) and s not in state.get("approvals", {})]
    for st in stale:
        rep.warn(f"{st} pass is stale: its inputs changed since it passed")
    print(f"{MANIFEST}: {len(entries)} entries, chain {'BROKEN' if problems else 'intact'}; "
          f"head {entries[-1]['hash'][:16] if entries else '-'}")
    rep.print()
    return 0 if rep.ok else 1


def report_done(root: Path, state: dict) -> int:
    """Every stage has a pass: say so, unless files changed after the pass that proves them."""
    stale = stale_stages(root, state)
    if not stale:
        print("All stages passed.")
        return 0
    print(f"Every stage passed once, but files of {', '.join(stale)} changed after that. Changed on purpose: "
          f"`rosctl change --reason \"<why>\"` reopens the affected stages. Not on purpose: restore the files.")
    return 1


def cmd_gate(args: argparse.Namespace) -> int:
    root = find_root(Path.cwd())
    state = load_state(root)
    if not args.stage and current_stage(state) == "DONE":
        return report_done(root, state)
    stage = stage_id(args.stage or current_stage(state))
    before = json.dumps(state, sort_keys=True)
    drop_taken_back(state, read_manifest(root)[0])
    rep = run_stage_checks(root, state, stage)
    with file_lock(root / STATE_FILE):
        if json.dumps(load_state(root), sort_keys=True) != before:  # saving now would undo what the other command did
            print(f"NOT RECORDED: another command changed this project while the gate ran. Run `rosctl gate {stage}` again.", file=sys.stderr)
            return 1
        return _record_gate(args, root, state, stage, rep)


def _record_gate(args: argparse.Namespace, root: Path, state: dict, stage: str, rep: Report) -> int:
    if rep.ok and stage in APPROVAL_STAGES and stage not in state.get("approvals", {}):
        rep.block(f"checks pass; waiting for owner: `rosctl approve {stage}` (must be typed by a human)")
    as_json = getattr(args, "json", False)
    if as_json:
        emit_json({"command": "gate", "stage": stage, "report": report_dict(rep, root)})
    else:
        print(f"Domain coverage: {COVERAGE_TEXT[domain_coverage(FRAMEWORK_ROOT, state)]}")
        rep.print()
    if rep.ok:
        inputs = fingerprint(root, [stage])
        for earlier in STAGES[:STAGES.index(stage)]:  # this gate just re-checked them on today's files
            if "inputs" in state.get("passed", {}).get(earlier, {}) and earlier not in APPROVAL_STAGES:
                state["passed"][earlier]["inputs"] = fingerprint(root, [earlier])
        locking = stage == "analysis" and not state.get("tests_lock")
        if locking:
            state["tests_lock"] = test_files(root)
        lock = {"tests_lock": tests_lock_digest(state["tests_lock"])} if locking and state["tests_lock"] else {}
        state.setdefault("passed", {})[stage] = {"at": now_utc(), "commit": git_commit(root), "inputs": inputs,
                                                 "manifest": append_manifest(root, "pass", stage, inputs=inputs, **lock)}
        if state.get("blocked", {}).get("stage") == stage:
            state.pop("blocked")
        state.pop("ready", None)
        if locking and not as_json:
            print(f"Locked {len(state['tests_lock'])} test/evaluation files (changes now need the owner).")
        save_state(root, state)
        if not as_json:
            print(f"{stage} PASSED. Next stage: {current_stage(state)}")
            if stage == "intake":
                print("Checked: the form of the idea. Not checked yet: DOIs, quotes from the author guide, and whether the idea is new, sound and possible "
                      "(the next three stages).")
            if stage == "submission":
                print(SUBMIT_YOURSELF)
        return 0
    for later in STAGES[STAGES.index(stage):]:  # a regression invalidates every later pass too
        state.get("passed", {}).pop(later, None)
    state.pop("ready", None)
    if any("waiting for owner" in b for b in rep.blockers):  # a pending approval is not a block: the work itself is done
        state["ready"] = {"stage": stage, "at": now_utc()}
        if state.get("blocked", {}).get("stage") == stage:
            state.pop("blocked")
    else:
        state["blocked"] = {"stage": stage, "at": now_utc(), "blockers": rep.blockers[:MAX_SAVED_BLOCKERS],
                            "count": len(rep.blockers)}
    save_state(root, state)
    return 1


def cmd_approve(args: argparse.Namespace) -> int:
    if args.stage.strip().lower() == "proposal":
        return approve_proposal(args)
    root = find_root(Path.cwd())
    state = load_state(root)
    stage = stage_id(args.stage)
    if stage not in APPROVAL_STAGES:
        print(f"error: only {', '.join(s for s in STAGES if s in APPROVAL_STAGES)} need approval")
        return 2
    drop_taken_back(state, read_manifest(root)[0])
    if _human_guard("AI agents: STOP here, summarise the evidence, and ask the owner to run this command."):
        return 3
    rep = run_stage_checks(root, state, stage)
    rep.print()
    if not rep.ok:
        print("Cannot approve: stage checks fail.")
        send_back(root, stage, "checks")
        return 1
    stale = packet_refusal(root, stage)
    if stale:
        print(f"Cannot approve: {stale}.")
        return 1
    print(f"Review packet: {packet_rel(stage)} (decision, evidence, risks, likely reviewer questions).")
    checklist = confirm_checklist(root, stage)
    if checklist is None:
        print("Not approved: every checklist item must be confirmed.")
        return 1
    spots = spot_check_sample(root) if stage == "review" else []
    for item in spots:
        print(f"  SPOT-CHECK: {item}")
        if input("    Open the source yourself. Type 'checked' if it is correct: ").strip().lower() != "checked":
            print("Not approved: spot-check failed or skipped. Fix the item and re-run.")
            return 1
    phrase = roshuman.SIGN_OFF_PHRASE if stage == "human_review" else f"I APPROVE {stage}"
    if input(f"You are the accountable researcher. Type exactly '{phrase}': ").strip() != phrase:
        print(f"Not approved: the final confirmation must be the exact sentence '{phrase}'. Nothing was recorded.")
        return 1
    record_approval(root, state, stage, args.note or "", checklist, spots)
    print(f"{stage} approved. Now run `rosctl gate {stage}`.")
    return 0


def approve_proposal(args: argparse.Namespace) -> int:
    """Owner approval of PROPOSAL.md, bound to its SHA-256 and to SUGGESTIONS.csv; logged as a round. [C101, C102]"""
    root = find_root(Path.cwd())
    state = load_state(root)
    if _human_guard("AI agents: STOP here, summarise the suggestion report, and ask the owner to run this command."):
        return 3
    if "literature" not in state.get("approvals", {}):
        print("Cannot approve the proposal before the literature stage is approved: the suggestions rest on it.")
        return 1
    rep, pending = rosloop.proposal_findings(root, state, read_manifest(root)[0])
    rep.extend(check_writing_profile(root, state))
    rep.print()
    if not rep.ok:
        print("Cannot approve: fix the blockers (`rosctl proposal status`).")
        return 1
    if state.get("proposal_approval") and not rosloop.approval_problems(root, state, read_manifest(root)[0]):
        print("PROPOSAL.md is already approved and unchanged; nothing to do.")
        return 0
    if pending:
        print(f"{len(pending)} MINOR suggestion(s) have no decision: {', '.join(pending[:10])}"
              + (" ..." if len(pending) > 10 else ""))
        if input("Type 'ack' to acknowledge them all as read (BLOCKER/MAJOR rows are never bulk-acknowledged): "
                 ).strip().lower() != "ack":
            print("Not approved: decide or acknowledge the MINOR rows. Nothing was recorded.")
            return 1
    todo = rosloop.to_work_in(root) if rosloop.project_track(state) == "B" else []
    if todo:
        print("You accepted these. Each must now stand in PROPOSAL.md; after the lock they are too late:")
        for r in todo:
            print(f"  {r.get('id', '')} {r['severity']}: {r.get('suggestion', '')[:160]}")
        if input("Look in PROPOSAL.md. Type 'all in' if every one is there: ").strip().lower() != "all in":
            print("Not approved: the AI works them in first. Nothing was recorded.")
            return 1
    sha = rosloop.lock_shas(root)[0]
    track = rosloop.project_track(state)
    print(f"Proposal track {track}: {rosloop.TRACKS.get(track, '?')}.")
    phrase = f"I APPROVE proposal {sha[:12]}"
    print(f"PROPOSAL.md sha256 {sha}. One changed byte after this voids the approval and re-opens the round.")
    if input(f"You are the accountable researcher. Type exactly '{phrase}': ").strip() != phrase:
        print(f"Not approved: the confirmation must be the exact sentence '{phrase}'. Nothing was recorded.")
        return 1
    rnd = record_proposal_approval(root, state, args.note or "", pending)
    print(f"Proposal approved (round {rnd}); logged in {rosloop.ROUNDS}. Protocol may start: `rosctl gate protocol`.")
    return 0


def record_proposal_approval(root: Path, state: dict, note: str, minor_ids: List[str]) -> int:
    """Acknowledge MINOR rows, log the round, and chain the approval into STAGE_MANIFEST. Returns the round."""
    rnd = rosloop.next_round(root)
    before = (root / rosloop.SUGGESTIONS).read_bytes() if minor_ids else b""
    if minor_ids:
        rosloop.acknowledge_minor(root, minor_ids, rnd)
    proposal, suggestions = rosloop.lock_shas(root)
    report = rosloop.latest_report(root)
    report_rel = report.relative_to(root).as_posix() if report else ""
    wp = roslang.effective_writing_profile(root, state)
    try:
        h = append_manifest(root, "approve-proposal", "intake", proposal_sha256=proposal, suggestions_sha256=suggestions,
                            round=rnd, report=report_rel, minor_acknowledged=minor_ids,
                            **({"writing_profile": wp} if wp else {}))
    except SystemExit:  # not signed: the rows acknowledged a moment ago go back as they were
        if minor_ids:
            rosio.atomic_write_bytes(root / rosloop.SUGGESTIONS, before)
        raise
    rosloop.append_round(root, rnd, "approve", note, report_rel)
    state["proposal_approval"] = {"at": now_utc(), "by": "researcher", "round": rnd, "sha256": proposal,
                                  "suggestions_sha256": suggestions, "note": note, "manifest": h}
    if wp:
        state["writing_profile"] = wp
    save_state(root, state)
    return rnd


def _windows_ancestry(table_csv: str, pid: int, limit: int = 15) -> List[str]:
    """Walk a Win32_Process CSV table (ProcessId, ParentProcessId, Name) up from `pid`; names lower-case, no .exe."""
    rows = {}
    for r in csv.DictReader(io.StringIO(table_csv)):
        try:
            rows[int(r.get("ProcessId") or -1)] = (int(r.get("ParentProcessId") or 0), r.get("Name") or "")
        except ValueError:
            continue
    names: List[str] = []
    for _ in range(limit):
        if pid not in rows:
            break
        ppid, name = rows[pid]
        names.append(re.sub(r"\.exe$", "", name.strip().lower()))
        if ppid <= 0 or ppid == pid:
            break
        pid = ppid
    return names


def process_ancestry(limit: int = 15) -> List[str]:
    """Executable basenames of this process's ancestors (best effort; empty if no process table is available)."""
    if os.name == "nt":  # no `ps` on Windows: one CIM query, then walk the table (an agent's claude.exe is caught too)
        cmd = ["powershell", "-NoProfile", "-NonInteractive", "-Command",
               "Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,Name | "
               "ConvertTo-Csv -NoTypeInformation"]
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=15).stdout
        except (OSError, subprocess.TimeoutExpired):
            return []
        return _windows_ancestry(out, os.getppid(), limit)
    names, pid = [], os.getppid()
    for _ in range(limit):
        try:
            out = subprocess.run(["ps", "-o", "ppid=,comm=", "-p", str(pid)], capture_output=True, text=True, timeout=5).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            break
        if not out:
            break
        ppid, _, comm = out.partition(" ")
        names.append(Path(comm.strip()).name)
        if not ppid.strip().isdigit() or int(ppid) <= 1:
            break
        pid = int(ppid)
    return names


def approval_refusal(env: Dict[str, str], ancestry: List[str], is_tty: bool) -> str:
    """Why an approval must be refused, or '' if it may proceed. Defence in depth, not a proof of humanity."""
    if not is_tty or env.get("CI"):
        return "approvals must be typed by the human owner in an interactive terminal."
    marker = next((m for m in AGENT_ENV_MARKERS if env.get(m)), "")
    if marker:
        return f"running inside an AI agent session (environment marker {marker})."
    # the first word, lower case: the desktop apps run as "Claude", "Claude Helper", "Codex", ...
    agent = next((a for a in ancestry if a and (a.lower().split()[0] in AGENT_PROCESS_NAMES
                                                or a.lower().startswith("language_server"))), "")
    if agent:
        return f"launched from an AI agent process ({agent}). Use your own terminal."
    if not ancestry:  # an agent's sandbox can forbid reading it
        return ("the list of running programs cannot be read here, so it is not clear who started this. Use your own terminal; "
                "on a small Linux system install `ps` (package procps) first.")
    return ""


RETURNED = "review/RETURNED.md"


MAX_RETURN_POINTS = 30


def send_back(root: Path, stage: str, cid: str) -> None:
    """A 'no' may carry its reason to the AI: `rosctl next` shows it until the stage is approved."""
    print(f"  Not approved. What must change first? One point per line, in at least three words; an empty line ends.\n"
          f"  What you type here is for the AI and is saved as plain text in {RETURNED}: never your passphrase.")
    points: List[str] = []
    for _ in range(MAX_RETURN_POINTS):  # a refused line counts too: an input that never changes must not ask for ever
        why = input("  > ").strip()
        if not why:
            break
        if re.match(r"I (?:APPROVE|ACCEPT)\b", why):
            print("  This is not the approval: nothing was approved and nothing was saved. Run the command again.")
            return
        if len(why.split()) < 3:
            print("  Not taken: say it in at least three words.")
            continue
        points.append(why)
    if points and input(f"  Save these {len(points)} line(s) for the AI, readable by everyone who opens the project? If one of them is your passphrase, "
                        f"type no. (type yes or no): ").strip().lower() == "yes":
        for why in points:
            rosio.append_text(root / RETURNED, f"- {now_utc()} | {stage} | [{cid}] {why} (files {packet_fingerprint(root, stage)[:12]})\n")
        print(f"  Written to {RETURNED}; `rosctl next` shows it to the AI.")
    elif points:
        print("  Not saved: the answer was not 'yes'. To give your reasons again, run the same command.")


def sent_back(root: Path, state: dict, stage: str) -> List[str]:
    """The researcher's reasons for a stage that is not approved yet, newest last."""
    if stage in state.get("approvals", {}):
        return []
    return [ln.split("|", 2)[2].strip() for ln in read_text(root / RETURNED).splitlines()
            if ln.count("|") >= 2 and ln.split("|")[1].strip() == stage]


def confirm_checklist(root: Path, stage: str) -> Optional[List[str]]:
    """Mandatory human-review items for this stage (core human controls plus project overrides). Confirmed ids or None."""
    rows = effective_checklist(root, stage)
    if stage == "review":
        print("Who wrote the reviews (for H20):")
        for line in rosreview.table_lines(rosreview.provenance(root, read_manifest(root)[0])):
            print(f"  {line}")
    if stage in PRE_REVIEW_FOCUS:
        who = re.search(r"^\W*Reviewer\W+(.+)$", read_text(root / f"review/PRE_REVIEW_{stage}.md"), re.M | re.I)
        print(f"Review before this approval: signed '{who[1].strip() if who else 'nobody'}'. rosctl cannot check who really wrote it; "
              f"do you know?  (review/PRE_REVIEW_{stage}.md)")
    print(f"Human checklist for {stage} ({len(rows)} items). Type the full word 'yes' only if you personally verified it.")
    for cid, text in rows:
        answer = input(f"  [{cid}] {text} (type yes or no): ").strip().lower()
        if answer != "yes":
            hint = " (type the full word 'yes' to confirm)" if answer in {"y", "ye", "ok"} else ""
            print(f"  [{cid}] not confirmed{hint}. No approval was recorded; do the check, then run approve again.")
            if not hint:
                send_back(root, stage, cid)
            return None
    return [cid for cid, _ in rows]


def record_approval(root: Path, state: dict, stage: str, note: str,
                    checklist: Optional[List[str]] = None, spots: Optional[List[str]] = None) -> None:
    # Re-read: the owner may have typed for minutes while a brain's `rosctl run` saved state; never overwrite that.
    fresh = load_state(root)
    state.clear()
    state.update(fresh)
    record = {"at": now_utc(), "by": "researcher", "commit": git_commit(root), "note": note,
              "ancestry": process_ancestry()[:6], "checklist": checklist or [], "spot_checks": spots or []}
    extra_manifest: Dict[str, object] = {}
    if stage == "human_review":
        freeze = roshuman.freeze_manuscript(root, state)
        state["human_review_freeze"] = freeze
        extra_manifest["freeze_sha"] = freeze["bundle_sha256"]
        print(f"Manuscript frozen as submission candidate (sha256 {str(freeze['bundle_sha256'])[:16]}).")
    record["manifest"] = append_manifest(root, "approve", stage, inputs=fingerprint(root, approval_window(stage)),
                                         checklist=record["checklist"], spot_checks=record["spot_checks"],
                                         **extra_manifest)
    state.setdefault("approvals", {})[stage] = record
    if isinstance(state.get("blocked"), dict) and state["blocked"].get("stage") == stage:
        state.pop("blocked", None)
    if stage == "protocol":
        state["protocol_hash"] = protocol_hash(root)
        state["protocol_frozen_at"] = now_utc()
        print("Protocol frozen. Future changes go ONLY under '## Deviations'.")
    elif stage == "review":
        brief = roshuman.write_brief(root, state)
        print(f"Human review brief ready: {brief.relative_to(root)} (stage `human_review` starts now; only you edit manuscript files).")
    save_state(root, state)


def cmd_packet(args: argparse.Namespace) -> int:
    root = find_root(Path.cwd())
    stage = stage_id(args.stage)
    if stage not in APPROVAL_STAGES:
        print(f"error: packets are for approval stages: {', '.join(s for s in STAGES if s in APPROVAL_STAGES)}")
        return 2
    rep = write_packet(root, load_state(root), stage)
    print(f"Wrote {packet_rel(stage)}: gate {'PASS' if rep.ok else 'FAIL'} ({len(rep.blockers)} blockers). "
          + ("Show it to the owner; they read it, then run `rosctl approve " + stage + "`." if rep.ok
             else "Fix these first, then run the same command again:"))
    if not rep.ok:
        rep.print()
    return 0 if rep.ok else 1


def cmd_checklist(args: argparse.Namespace) -> int:
    """List, add to (anyone) or remove from (owner only, with a reason) the human approval checklist. [C95]"""
    root = find_root(Path.cwd())
    stages = [s for s in STAGES if s in APPROVAL_STAGES]
    if args.action == "list":
        for st in [stage_id(args.target)] if args.target else stages:
            for cid, text in effective_checklist(root, st):
                print(f"  {st:<13} [{cid}] {text}")
        for line in override_lines(root):
            print(f"  override: {line}")
        return 0
    if not args.target:
        print(f"error: `rosctl checklist {args.action}` needs a {'stage' if args.action == 'add' else 'item id'}")
        return 2
    with file_lock(root / OVERRIDES):  # two at once would take the same number, and one item would be lost
        return _change_checklist(root, args, stages)


def _log_override(root: Path, action: str, at: str, row: Dict[str, str]) -> None:
    rosauto.append_row(root / OVERRIDES, OVERRIDE_HEADER, {**row, "action": action, "timestamp_utc": at, "by": "rosctl" if action == "add" else "researcher"})


def _change_checklist(root: Path, args: argparse.Namespace, stages: List[str]) -> int:
    listed = {r.get("manifest") for r in read_csv(root / OVERRIDES)}
    for e in read_manifest(root)[0]:  # a row lost by a kill or a deletion comes back from the manifest, as in the change log
        if e.get("event") in {"checklist-add", "checklist-remove"} and e["hash"] not in listed:
            _log_override(root, e["event"].split("-")[1], e["at"], {**{k: e.get(k, "") for k in ("stage", "item_id", "text", "reason")}, "manifest": e["hash"]})
            print(f"Written back to {OVERRIDES}: {e['event']} {e.get('item_id')} of {e['at']}.")
    problems = checklist_overrides(root)[1]
    if problems:
        print(f"error: {problems[0]}. Restore {OVERRIDES} from git first.")
        return 2
    if args.action == "add":
        stage = stage_id(args.target)
        if stage not in stages or words(args.text or "") < MIN_ITEM_WORDS:
            print(f"error: add needs an approval stage ({', '.join(stages)}) and --text of >= {MIN_ITEM_WORDS} words")
            return 2
        same = next((i for i, text in effective_checklist(root, stage) if text == args.text.strip()), "")
        if same:  # typed twice, or stopped half-way the first time
            print(f"This item is already on the {stage} checklist as {same}; nothing was added.")
            return 0
        n = 1 + sum(r["action"] == "add" for r in read_csv(root / OVERRIDES))
        row = {"action": "add", "stage": stage, "item_id": f"P{n:02d}", "text": args.text.strip(), "reason": ""}
    else:
        stage = next((s for s in stages if args.target in human_controls(root, s)), "")
        if not stage:
            print(f"error: {args.target} is not on any current checklist (`rosctl checklist list`)")
            return 2
        if words(args.reason or "") < MIN_OVERRIDE_REASON_WORDS:
            print(f"REFUSED: removing a checklist item needs --reason of >= {MIN_OVERRIDE_REASON_WORDS} words; it is "
                  f"logged and shown in every review packet and the final report.")
            return 2
        if _human_guard("AI agents: STOP here; only the owner may remove a checklist item."):
            return 3
        row = {"action": "remove", "stage": stage, "item_id": args.target, "text": "", "reason": args.reason.strip()}
    row["manifest"] = append_manifest(root, f"checklist-{row['action']}", stage, item_id=row["item_id"],
                                      text=row["text"], reason=row["reason"])
    _log_override(root, row["action"], now_utc(), row)
    print(f"{row['action']} {row['item_id']} ({stage}) recorded in {OVERRIDES}."
          + (f" An approval of {stage} must now confirm the new checklist; regenerate its packet." if row["action"] == "add"
             else " It is not asked any more; every packet and the final report show that you took it off."))
    return 0


def core_files(root: Path) -> List[str]:
    """The project's copy of the rules it is judged by: controls, rubric, stages, constitution."""
    return [p.relative_to(root).as_posix() for p in sorted((root / ".ros/core").rglob("*"))
            if p.is_file() and p.name not in OS_METADATA_FILES]


def _snapshot_outputs(root: Path) -> Dict[str, str]:
    """Snapshot tracked analysis/figure outputs PLUS manuscript/*.md so C126 catches scripted prose edits."""
    snap = tracked_outputs(root)
    for mf in manuscript_files(root):
        snap[mf.relative_to(root).as_posix()] = sha256_file(mf)
    return snap


def log_run(root: Path, command: str, code: int, start: float, note: str) -> None:
    with sealed(root, "ledgers/RUN_LOG.csv"):
        rosauto.append_row(root / "ledgers/RUN_LOG.csv",
                           ["timestamp_utc", "command", "git_commit", "exit_code", "duration_s", "notes"],
                           {"timestamp_utc": now_utc(), "command": command, "git_commit": git_commit(root),
                            "exit_code": str(code), "duration_s": f"{time.time() - start:.1f}", "notes": note})


def cmd_run(args: argparse.Namespace) -> int:
    root = find_root(Path.cwd())
    cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not cmd:
        print("usage: rosctl run -- <command> [args...]")
        return 2
    start = time.time()
    before = _snapshot_outputs(root)
    started_ns = time.time_ns()
    try:
        code = subprocess.run(cmd, cwd=root).returncode
    except OSError as exc:
        print(f"error: cannot execute {cmd[0]}: {exc}")
        code = 127
    if code == 0:
        record_outputs(root, cmd, before, started_ns)
    else:
        # Even if a script fails, still record any manuscript/*.md mutations so C126 cannot be bypassed
        record_outputs(root, cmd, before, started_ns, manuscript_only=True)
    log_run(root, " ".join(cmd), code, start, args.note or "")
    if code != 0:
        print(f"RUN FAILED (exit {code}). Rule: STOP, report the error, never invent results.")
    return code


def record_outputs(root: Path, cmd: List[str], before: Dict[str, str], started_ns: int = 0,
                   manuscript_only: bool = False) -> None:
    """Append the files this run created, changed or rewrote, with the analysis code they came from. [E31,E49,E102]"""
    after = _snapshot_outputs(root)
    # a deterministic re-run after a code edit rewrites identical bytes; it must still refresh the record
    changed = {p.replace("\\", "/"): sha for p, sha in after.items()
               if before.get(p) != sha or (started_ns and (root / p).stat().st_mtime_ns >= started_ns)}
    if manuscript_only:
        changed = {p: sha for p, sha in changed.items() if p.startswith("manuscript/") and p.lower().endswith(".md")}
    if not changed:
        return
    entry = {"at": now_utc(), "command": " ".join(cmd), "commit": git_commit(root), "outputs": changed,
             "inputs": analysis_inputs(root)}
    path = root / OUTPUT_MANIFEST
    path.parent.mkdir(parents=True, exist_ok=True)
    with sealed(root, OUTPUT_MANIFEST.as_posix()):
        rosio.append_text(path, json.dumps(entry, sort_keys=True) + "\n")


def _human_guard(agents: str = "AI agents: STOP here; only the researcher may do this.", prove: str = "") -> int:
    """3 when a human-only command must stop here. `prove`: also ask for the owner's signature now, for a decision that
    is not written to a project's STAGE_MANIFEST (those are signed as they are recorded)."""
    refusal = approval_refusal(os.environ, process_ancestry(), sys.stdin.isatty())
    if refusal:
        print(f"REFUSED: {refusal}")
        print(agents)
        return 3
    if not rosowner.public_key() and not rosowner.create_key():
        return 3
    if prove:
        rosowner.sign(f"{prove} {now_utc()}")
    return 0


def cmd_owner_key(args: argparse.Namespace) -> int:
    """HUMAN ONLY (except `show`): the key that signs the researcher's decisions. [C53, C82]"""
    if args.action == "show":
        pub = rosowner.public_key()
        print(f"Owner key: {rosowner.fingerprint(pub)} ({rosowner.key_path().with_suffix('.pub')})" if pub
              else "No owner key yet: the researcher runs `rosctl owner-key setup` in a real terminal.")
        return 0
    had = bool(rosowner.public_key())
    if _human_guard():
        return 3
    if args.action == "setup":
        if had:
            print(f"You already have an owner key: {rosowner.fingerprint(rosowner.public_key())}.")
        return 0
    root = find_root(Path.cwd())
    state = load_state(root)
    entries, problems = read_manifest(root)
    if problems:
        print(f"error: {problems[0]}. Restore that file from git, then run this again.")
        return 1
    if check_owner_decisions(root, state, entries).ok:
        print("Every human decision in this project is already signed; nothing to do.")
        return 0
    unsigned = rosowner.unsigned_decisions(entries)[0]
    lock, acks = state.get("tests_lock") or {}, state.get("injection_acks", {})
    print("These decisions are recorded as yours but carry no signature of your key:")
    for e in unsigned:
        print(f"  {e['at']}  {e['event']:<18} {e['stage']:<13} by {e.get('by', '')}")
    print(f"  test lock: {len(lock)} file(s); sources marked safe: {', '.join(acks) or 'none'}")
    seals = {r: sha256_file(root / r) for r in [*recorded_seals(entries), *SEALED_LEDGERS, rosscope.SCOPE_ALLOWLIST]
             if (root / r).is_file()}
    for b in check_seals(root, entries).blockers:
        print(f"  {b}")
    if input(f"If you did not take every one of them, type no. Otherwise type exactly '{ADOPT_PHRASE}': ").strip() != ADOPT_PHRASE:
        print("Nothing was recorded.")
        return 1
    append_manifest(root, rosowner.ADOPT, stage_now(root), covers=[e["hash"] for e in unsigned],
                    tests_lock=tests_lock_digest(lock) if lock else "", injection_acks=acks, seals=seals)
    print(f"Signed {len(unsigned)} earlier decision(s). Next: `rosctl verify`.")
    return 0


ADOPT_PHRASE = "THESE DECISIONS ARE MINE"


def cmd_relock_tests(args: argparse.Namespace) -> int:
    """HUMAN ONLY: accept changed tests/evaluation code after reviewing the diff."""
    root = find_root(Path.cwd())
    if _human_guard():
        return 3
    state = load_state(root)
    if len(args.reason.split()) < 5:
        print("error: --reason must explain the change in >= 5 words")
        return 2
    lock = test_files(root)
    append_manifest(root, "relock-tests", "analysis", tests_lock=tests_lock_digest(lock), reason=args.reason)
    state["tests_lock"] = lock
    state.setdefault("relocks", []).append({"at": now_utc(), "by": "researcher", "reason": args.reason})
    save_state(root, state)
    print(f"Relocked {len(state['tests_lock'])} files.")
    return 0


def cmd_ack_injection(args: argparse.Namespace) -> int:
    """HUMAN ONLY: record that a flagged source file was inspected and its text treated as data only."""
    root = find_root(Path.cwd())
    if _human_guard():
        return 3
    f = (Path.cwd() / args.file).resolve()
    if root.resolve() not in f.parents or not f.is_file():
        print(f"REFUSED: {args.file} is not a file inside the project")
        return 2
    rel = f.relative_to(root.resolve()).as_posix()
    state = load_state(root)
    found = rosqa.scan_injection(f.read_text(encoding="utf-8", errors="replace"))
    if not found:
        print(f"Nothing to acknowledge: {rel} holds no text that looks like an instruction to an AI.")
        return 2
    print(f"Found in {rel}:")
    for x in found:
        print(f"  - {x}")
    print("Your signature says: I looked at these places in the file, and the text there is only data, no instruction to obey.")
    sha = sha256_file(f)
    append_manifest(root, "ack-injection", stage_now(root), file=rel, sha256=sha)
    state.setdefault("injection_acks", {})[rel] = sha
    save_state(root, state)
    print(f"Acknowledged {rel} (re-flagged automatically if the file changes).")
    return 0


RUN_STAMP_RE = re.compile(r"(\d{8}T\d{6}Z)$")
RUN_MATCH_SECONDS = 10  # a run folder is stamped within seconds of its process start


def _run_log_reference(root: Path, folder: str, explicit: str) -> Optional[dict]:
    """The RUN_LOG row of the run that wrote `folder`: the row whose timestamp is `explicit`, or else the row whose start
    (end time minus duration) is closest to the folder's UTC stamp, within RUN_MATCH_SECONDS."""
    rows = read_csv(root / "ledgers/RUN_LOG.csv")
    pick = lambda r, how: {"timestamp_utc": r.get("timestamp_utc", ""), "exit_code": r.get("exit_code", ""),  # noqa: E731
                           "command": r.get("command", ""), "match": how}
    if explicit:
        row = next((r for r in rows if r.get("timestamp_utc") == explicit), None)
        return pick(row, "explicit") if row else None
    m = RUN_STAMP_RE.search(Path(folder).name)
    if not m:
        return None
    stamp = datetime.strptime(m.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    best, gap = None, None
    for r in rows:
        try:
            end = datetime.strptime(r.get("timestamp_utc", ""), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            start = end.timestamp() - float(r.get("duration_s") or 0)
        except ValueError:
            continue
        d = abs(start - stamp.timestamp())
        if d <= RUN_MATCH_SECONDS and (gap is None or d < gap):
            best, gap = r, d
    return pick(best, f"start time within {gap:.1f} s of the folder stamp") if best else None


def _decision_reference(root: Path, folder: str, timestamp: str) -> Optional[dict]:
    """The DECISION_LOG row with this timestamp, accepted only if its text names the folder."""
    for r in read_csv(root / "ledgers/DECISION_LOG.csv"):
        if r.get("timestamp_utc") == timestamp:
            text = " ".join(v or "" for v in r.values())
            return {"timestamp_utc": timestamp, "excerpt": text[:300]} if folder in text else None
    return None


def cmd_retain_run(args: argparse.Namespace) -> int:
    """HUMAN ONLY: keep a failed or aborted run's folder unchanged (Rule 8) as a recorded, never-cited artefact. [E31]

    Writes every file's SHA-256, the RUN_LOG row (exit code) and/or the DECISION_LOG entry that explains the run, and
    the reason to the hash-chained ledgers/RETAINED_RUNS.jsonl, chained into STAGE_MANIFEST. check_outputs then
    reports those files as a warning while every byte matches, and blocks if one changes, disappears or is cited."""
    root = find_root(Path.cwd())
    if _human_guard():
        return 3
    if len(args.reason.split()) < 5:
        print("error: --reason must explain in >= 5 words why the run failed or was aborted and why it is kept")
        return 2
    folder_path = (Path.cwd() / args.folder).resolve()
    try:
        folder = folder_path.relative_to(root.resolve()).as_posix()
    except ValueError:
        print(f"error: {args.folder} is outside the project")
        return 2
    if not folder_path.is_dir() or not any(folder.startswith(d + "/") for d in OUTPUT_DIRS):
        print(f"error: {folder} must be an existing run folder inside {', '.join(OUTPUT_DIRS)}")
        return 2
    entries, problems = read_retained(root)
    if problems:
        print(f"error: {problems[0]}")
        return 2
    if any(e["folder"] == folder or folder.startswith(e["folder"] + "/") or e["folder"].startswith(folder + "/")
           for e in entries):
        print(f"error: {folder} (or a folder inside or around it) is already retained")
        return 2
    files = {k: v for k, v in tracked_outputs(root).items() if k.startswith(folder + "/")}
    if not files:
        print(f"error: {folder} has no output files")
        return 2
    cited = {r.get("results_file") for r in read_csv(root / "ledgers/NUMBER_PROVENANCE.csv")}
    cited |= {r.get("figure_file") for r in read_csv(root / "ledgers/FIGURE_MANIFEST.csv")}
    if set(files) & cited:
        print(f"error: {sorted(set(files) & cited)[0]} is cited as evidence; a retained run can never be cited")
        return 2
    run = _run_log_reference(root, folder, args.run_log)
    if args.run_log and run is None:
        print(f"error: no RUN_LOG row has timestamp_utc {args.run_log}")
        return 2
    decision = _decision_reference(root, folder, args.decision) if args.decision else None
    if args.decision and decision is None:
        print(f"error: no DECISION_LOG row at {args.decision} names {folder}")
        return 2
    if run is None and decision is None:
        print(f"error: no RUN_LOG row starts within {RUN_MATCH_SECONDS} s of the folder stamp; give --run-log "
              f"<timestamp_utc> or --decision <DECISION_LOG timestamp_utc that names {folder}>")
        return 2
    entry = {"seq": len(entries) + 1, "at": now_utc(), "by": "rosctl", "folder": folder,
             "reason": args.reason, "run_log": run, "decision": decision, "files": files,
             "prev": entries[-1]["hash"] if entries else ""}
    entry["hash"] = retained_entry_hash(entry)
    append_manifest(root, "retain-run", "analysis", folder=folder, retained=entry["hash"], n_files=len(files))
    rosio.append_text(root / RETAINED_RUNS, json.dumps(entry, sort_keys=True) + "\n")
    ref = f"RUN_LOG {run['timestamp_utc']} (exit {run['exit_code']})" if run else "no RUN_LOG row"
    ref += f"; DECISION_LOG {decision['timestamp_utc']}" if decision else ""
    print(f"Retained {folder}: {len(files)} files hashed; {ref}. Any change to these files blocks again.")
    return 0


def _git(path: Path, *cmd: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}  # never rewrite .git/index while checking
    return subprocess.run(["git", "-C", str(path), *cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=600)


def cmd_rehash_data(args: argparse.Namespace) -> int:
    """HUMAN ONLY: re-record the hash of a git-clone dataset after git bookkeeping changed it, once git proves the
    content is untouched: HEAD equals the HEAD recorded in DATA_PROVENANCE notes (if any), no tracked, untracked or
    ignored file differs from HEAD, and the object store is connected. Old and new hashes go to DATA_PROVENANCE
    notes and STAGE_MANIFEST. Other datasets are never rehashed: changed raw data is added as a new version. [E104]"""
    root = find_root(Path.cwd())
    if _human_guard():
        return 3
    if len(args.reason.split()) < 5:
        print("error: --reason must explain in >= 5 words what changed the hash")
        return 2
    prov = root / "ledgers/DATA_PROVENANCE.csv"
    with rosio.open_csv(prov) as fh:
        reader = csv.DictReader(fh)
        header, rows = list(reader.fieldnames or []), list(reader)
    row = next((r for r in rows if r.get("dataset_id") == args.dataset_id), None)
    if row is None:
        print(f"error: no dataset {args.dataset_id} in ledgers/DATA_PROVENANCE.csv")
        return 2
    path = root / row.get("path", "")
    if not (path / ".git").is_dir():
        print(f"error: {args.dataset_id} is not a git clone ({row.get('path')}/.git missing); raw data that changed is "
              f"added again as a new dataset version, never rehashed")
        return 2
    head = _git(path, "rev-parse", "HEAD")
    if head.returncode != 0:
        print(f"error: git cannot read HEAD of {row.get('path')}: {head.stderr.strip()}")
        return 2
    head_sha = head.stdout.strip()
    recorded = re.search(r"\bHEAD ([0-9a-f]{40})\b", row.get("notes", "") + " " + row.get("source_url", ""))
    if recorded and recorded.group(1) != head_sha:
        print(f"error: HEAD is {head_sha}, but DATA_PROVENANCE records {recorded.group(1)}")
        return 2
    status = _git(path, "-c", "core.fileMode=false", "status", "--porcelain", "--untracked-files=all", "--ignored")
    if status.returncode != 0 or status.stdout.strip():
        print(f"error: {row.get('path')} differs from HEAD (tracked, untracked or ignored files):\n"
              f"{(status.stdout or status.stderr).strip()[:2000]}")
        return 2
    fsck = _git(path, "fsck", "--connectivity-only", "--no-dangling")
    if fsck.returncode != 0:
        print(f"error: git fsck failed for {row.get('path')}: {fsck.stderr.strip()[:2000]}")
        return 2
    old, new = row.get("sha256", ""), rosauto.dataset_hash(path, sha256_file)
    if old == new:
        print(f"{args.dataset_id}: recorded hash already matches; nothing to do.")
        return 0
    note = (f"rehash {now_utc()} (rosctl rehash-data): sha256 {old} -> {new}; git HEAD "
            f"{head_sha} verified, no file differs from HEAD (file modes ignored), fsck connected; reason: {args.reason}")
    row["notes"] = (row.get("notes", "") + " | " + note).strip(" |")
    row["sha256"] = new
    append_manifest(root, "rehash-data", "data", dataset=args.dataset_id, old_sha256=old, new_sha256=new,
                    git_head=head_sha, reason=args.reason)
    with atomic_open(prov) as fh:
        w = csv.DictWriter(fh, fieldnames=header, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"{args.dataset_id}: sha256 {old[:16]}... -> {new[:16]}... (HEAD {head_sha[:12]} verified). "
          f"Next: rosctl change --reason \"...\" and rosctl gate data.")
    return 0


def _no_answer(rows: List[Dict[str, str]], kept: List[Dict[str, str]]) -> str:
    silent = sum(bool(rosrefs.NO_ANSWER_RE.match(r["status"])) for r in rows)
    if not silent:
        return ""
    same = sum(a is not b for a, b in zip(rows, kept))
    return f" now; no answer for {silent} (network?): {same} keep their last good result and its date. Run it again online"


def cmd_verify_deps(args: argparse.Namespace) -> int:
    """Network step: check declared packages exist on PyPI/CRAN and are not brand new. [E105]"""
    root = find_root(Path.cwd())
    rows = rosrefs.verify_dependencies(root)
    if not rows:
        print("no declared dependencies found (requirements*.txt, pyproject.toml, DESCRIPTION)")
        return 0
    kept = rosrefs.keep_known(sealed_rows(root, rosrefs.DEP_LEDGER.as_posix()), rows, ("package", "ecosystem"))
    with sealed(root, rosrefs.DEP_LEDGER.as_posix(), rewrite=True):
        path = rosrefs.write_dep_ledger(root, kept)
    bad = [r for r in rows if r["status"] != "verified"]
    for r in rows:
        print(f"  {r['status']:<12} {r['ecosystem']:<5} {r['package']:<30} first release {r['first_release'] or '-'}")
    print(f"wrote {path.relative_to(root)}: {len(rows) - len(bad)}/{len(rows)} verified{_no_answer(rows, kept)}")
    return 1 if bad else 0


NEXT_HINTS = [
    # who has to act comes first: a missing researcher input or an independent reviewer is never the agent's to invent
    ("writing_profile missing", "RESEARCHER input: ask for these values, never guess; write their answer under '### Writing Profile' in "
                                "PROPOSAL.md, then: rosctl writing-profile check"),
    ("(got revise)", "read the reviewer's points in that file and work in what is yours, then ask for a new review by the same outside reader"),
    ("'## In my own words'", "RESEARCHER only: they write this section themselves (you may teach and ask questions), then: rosctl next"),
    ("'## What I do not know yet'", "RESEARCHER input: ask what they cannot explain yet, write their own answers there (>= 3), then: rosctl next"),
    ("'## Core concepts'", "add one bullet per concept with its [@citekey] (a new source first: rosctl add-ref <DOI>), then: rosctl next"),
    ("ISSUES.csv is empty", "one row per point the reviewers raised: issue_id,reviewer,severity,location,issue,action,status,resolution_note, then: rosctl check review"),
    ("HUMAN_REVIEW_BRIEF.md missing", "rosctl human-review brief"),
    ("no analysed round yet", "RESEARCHER first reads the brief and edits the manuscript in their own editor; after that: rosctl human-review analyse"),
    ("is not in PROPOSAL.md; choosing the journal", "RESEARCHER input: ask which journal, then correct the name in submission/JOURNAL_PROFILE.md or PROPOSAL.md"),
    ("PRE_REVIEW_", "an INDEPENDENT reviewer writes this file, not you: ask the researcher for a person or another AI model in a new session. "
                    "First lines 'Reviewer: <name or model>' and 'Verdict: proceed | revise', at least 150 words"),
    ("missing review/REVIEW_", "rosctl review-run editor|methods|domain|reproducibility|stats --brain claude|codex|opencode   (one role per run; at least one reviewer of another model family, or a person)"),
    ("no reviewer wrote 'SCORE|", "rosctl review-run editor --brain claude|codex|opencode   (scores come only from the reviewers' files; then copy them to review/Q1_SCORECARD.csv)"),
    ("dimension '", "copy score, evidence and reviewer from the 'SCORE|dimension|score|evidence' lines in review/REVIEW_*.md to "
                    "review/Q1_SCORECARD.csv, never higher, then: rosctl check review"),
    ("GAP_HUNT_", "copy review/GAP_HUNT_TEMPLATE.md to the file the blocker names, fill all 7 categories with a label per finding, then: rosctl next"),
    ("GUIDE_FOR_AUTHORS", "rosctl journal save <guide_url> --to guide --name author-guidelines   (refused or login: the researcher saves the page from the browser)"),
    ("SEARCH_LOG needs >= 10", "rosctl search \"<query>\" --source openalex --purpose main   (at least 10 queries over 3 sources)"),
    ("CLOSEST_WORK.csv needs", "add one row per closest paper to literature/CLOSEST_WORK.csv (columns: playbook step), after rosctl fetch-text <citekey>"),
    ("SCHEMA.csv", "write data/SCHEMA.csv: one row per analysed column (file,column,type,unit,min,max,date_format,coded_numeric,notes), then: rosctl check schema"),
    ("no successful `rosctl run`", "write the analysis script the protocol plans, then: rosctl run -- python3 analysis/<script>.py"),
    ("no passing test run", "rosctl run -- python3 -m unittest discover -s analysis/tests"),
    ("has no test_* files", "write analysis/tests/test_<name>.py with real assertions about your own functions, then: rosctl run -- python3 -m unittest discover -s analysis/tests"),
    ("results/ is empty", "the analysis script must write its results there: rosctl run -- python3 analysis/<script>.py"),
    ("no split manifest", "let the analysis script write results/splits/<name>.csv (fold,split,group), then: rosctl run -- python3 analysis/<script>.py"),
    ("no environment lock", "write requirements.txt with exact pins (package==version, 'pip freeze' shows them), then: rosctl check environment"),
    ("RECOMPUTATION_AUDIT.csv has no rows", "write analysis/recompute/recompute_all.py (other library, writes the audit file), then: rosctl run -- python3 analysis/recompute/recompute_all.py"),
    ("has no re-computed statistic", "add this hypothesis to the re-computation script, then: rosctl run -- python3 analysis/recompute/recompute_all.py"),
    ("manuscript/figures/ has no", "write one script per figure, then: rosctl run -- python3 analysis/<figure_script>.py"),
    ("study_flowchart", "rosctl flowchart   (writes the study flowchart the manuscript shows)"),
    ("is never reported in the manuscript", "report this hypothesis in Results with its number, uncertainty and [Source: results/<file>], also when it was not supported"),
    ("SUBMISSION_CHECKLIST.md has unchecked", "check each open item yourself against the files; tick '- [x]' only what you verified, ask the researcher for the rest"),
    ("owner_verified=yes", "RESEARCHER only: they check the journal's quartile and write the row in submission/JOURNAL_CHECK.csv"),
    ("C144", "rosctl argument-map   (writes the form when it is missing; fill every <part> from the protocol and results), then: rosctl check argument-map"),
    ("C145", "correct the abstract or the last paragraph of the Introduction in manuscript/manuscript.md, then: rosctl check abstract"),
    ("C146", "rosctl cold-reader --brain claude|codex|opencode   (a fresh session; or without --brain: writes the text for a new chat or a person)"),
    ("[test lock]", "put the locked test back as it was (git or a backup) and correct the CODE, then: rosctl next   (if the test itself was "
                    "wrong, stop and tell the researcher: only the owner relocks tests)"),
    ("DECISION_LETTER.md", "RESEARCHER only: they paste the journal's decision letter there word for word"),
    ("claimed change not found", "make the change in manuscript/manuscript.md first, then copy the exact new words into the '**Change**' line"),
    ("[C105]", "rosctl journal discover \"<journal>\"; rosctl journal save <url> --to guide|exemplar --name <name>; then "
               "fill submission/REQUIREMENTS.csv with verbatim guide quotes (stage playbook 03_protocol.md)"),
    ("[C106]", "use the current guideline version listed in core/GUIDELINES.csv in submission/REPORTING_CHECKLIST.md"),
    ("[C108]", "add the statement sections the journal requires (submission/REQUIREMENTS.csv); CRediT roles verbatim"),
    ("rosctl search-data", "rosctl search-data \"<dataset query>\"   (no suitable data: plan collection, see the fallback it prints)"),
    ("rosctl approve proposal", "OWNER, in your own terminal: rosctl approve proposal   (after deciding every BLOCKER/MAJOR row)"),
    ("[suggestion", "write or fix proposal/SUGGESTION_REPORT_rN.md and proposal/SUGGESTIONS.csv (stage playbook 02_literature.md)"),
    ("[proposal track A]", "quote the source next to every [@citekey] in the gap section (\"verbatim text\")"),
    ("[proposal]", "fill PROPOSAL.md with the researcher's own facts (how: the q1-proposal skill or docs/PROPOSAL_GUIDE.md; ask for what is "
                   "not known, never invent), then: rosctl lint-proposal"),
    ("[neutral questions]", "rephrase the research question neutrally in PROPOSAL.md"),
    ("run `rosctl verify-refs`", "rosctl verify-refs"),
    ("failed registry verification", "fix or remove the entry, then rosctl verify-refs (or rosctl add-ref <DOI> for a correct one)"),
    ("no saved source text", "rosctl fetch-text <citekey>   (put a legal PDF at literature/pdfs/<citekey>.pdf for full text)"),
    ("raw_output file missing", "re-run searches with: rosctl search \"<query>\" --source openalex --purpose main"),
    ("counter-evidence", "rosctl search \"<query against your hypothesis>\" --purpose counter-evidence"),
    ("grey/regional", "rosctl search \"<regional/grey query>\" --purpose grey/regional"),
    ("has no row in ledgers/NUMBER_PROVENANCE", "rosctl provenance --apply   (it prints a ready command for each number that needs a choice)"),
    ("(off-by-one or stale line)", "rosctl provenance --apply   (each row follows its own sentence)"),
    ("without a CLAIM_SUPPORT", "rosctl cite-claim <citekey> \"<exact words from literature/text/<citekey>.txt>\""),
    ("[C70]", "write submission/REPORTING_CHECKLIST.md: one row per guideline item with the place in the manuscript (playbook 08_manuscript.md)"),
    ("PROTOCOL_EXECUTION", "add one row per planned analysis A1, A2 ... to ledgers/PROTOCOL_EXECUTION.csv (playbook 08_manuscript.md)"),
    ("not in refs/refs.bib", "rosctl add-ref <DOI>   (or remove the citation)"),
    ("not produced by a logged", "regenerate the file: rosctl run -- <script>"),
    ("STALE", "re-run the producing script: rosctl run -- <script>"),
    ("rosctl verify-deps", "rosctl verify-deps"),
    ("AI_USAGE_LOG", "rosctl log-ai --tool <tool> --model <model> --purpose <what it did>"),
    ("DATA_PROVENANCE.csv has no rows", "rosctl fetch <URL> --id D1 --license \"<license from source page>\"  (your own "
                                         "data: rosctl add-data <path> --id D1 --origin owner-collected --license <license> --source <where it came from>)"),
    # one exact recovery command for every v4.x control, so a small brain never falls through to "manual fix"
    ("C94", "rosctl render   (or save the PDF from Word and run: rosctl render --pdf <file.pdf>)"),
    ("C97", "write the requested file yourself first; the review packet is refused until it exists (rosctl packet <stage>)"),
    ("C116", "rosctl flowchart   (writes the PRISMA/data flow figure from manuscript/flowchart.json)"),
    ("the AI declaration is not written yet", "RESEARCHER only: rosctl declare-ai   (shows the journal's words and the place), then write it in your own editor"),
    ("C117", "RESEARCHER only: rosctl declare-ai   (before human_review: remove every line about AI help from the manuscript)"),
    ("C142", "remove the line, metadata or file the blocker names, rebuild, then: rosctl check attribution"),
    ("C120", "rosctl sync-captions   (captions come only from ledgers/FIGURE_MANIFEST.csv), then rosctl check captions"),
    ("C121", "fix the figure or the text so panels/axes/units agree, then: rosctl check figure-consistency"),
    ("C122", "fix the statistic or its reporting as the blocker says, then: rosctl check stats-rigor"),
    ("C123", "re-run the cleaning script with rosctl run -- <script> so the log matches the data, then: rosctl check cleaning-truth"),
    ("C124", "restore the ledger row from git (never hand-edit ledgers), then: rosctl check ledger-integrity"),
    ("C125", "apply the accepted lesson the blocker names, then: rosctl check hermes-rules"),
    ("C126", "only the OWNER edits manuscript files in human_review; revert the AI edit, then: rosctl check human-review-lock"),
    ("C127", "rosctl template list; rosctl export-latex; rosctl build-pack   (then rosctl check latex-submission)"),
    ("C128", "write the summary to a temp file and run: rosctl context <stage> --save-from <tmp_file>; then rosctl context <stage> --check"),
    ("C129", "remove the out-of-scope change or list it for the researcher, then: rosctl check scope-creep"),
    ("C130", "apply the suggested wording fix at the file:line shown, then: rosctl check academic-language"),
    ("C131", "seed the estimator / add the real assertion / declare the import, then: rosctl check analysis-hygiene"),
    ("C132", "remove the placeholder, secret or stop marker at the file:line shown, then: rosctl check output-hygiene"),
    ("C133", "rosctl screen decide --id <record_id> --decision include|exclude|duplicate --reason \"<reason>\"; then rosctl check screening"),
    ("C134", "rosctl verify-refs   (fix the DOI with rosctl add-ref <DOI> if it is wrong)"),
    ("C135", "put the correct legal PDF at literature/pdfs/<citekey>.pdf and run: rosctl deposit <file> --key <citekey>   (help: rosctl access-help <citekey>)"),
    ("C136", "fix the impossible statistic in the manuscript (recompute it with rosctl run), then: rosctl check stats-math"),
    ("C137", "remove author-identifying text/metadata from the blinded files, then: rosctl check blind-review"),
    ("C138", "rosctl quick promote <quick_dir> --to <project>   (or delete the quick-mode note from the project), then: rosctl check quick-leak"),
    ("C139", "rosctl extract-figures <citekey>   (regenerates traced figure images), then: rosctl check extracted-figures"),
    ("C140", "rosctl graph; rosctl export-obsidian   (never edit the derived vault), then: rosctl check graph-sync"),
    ("C141", "rosctl eval run --brain deterministic   (re-run; never edit scorecards), then: rosctl check eval-integrity"),
    ("C143", "read the code in analysis/<task>/, then: rosctl bridge verify <task>; then rosctl check bridge"),
    ("proposal/BRIEF.md", "ask the RESEARCHER these questions and write down their answers in their words; never choose the idea for them. "
                          "Then: rosctl gate intake"),
    # generic, last: the file still has to be written
    *((words, "write this file with real content: replace each <...>, concrete facts from the project's files, no filler (unknown: ask "
              "the researcher), then: rosctl next") for words in ("placeholder", "be specific", " words (<")),
    ("has an unreadable value", "correct that value in submission/JOURNAL_PROFILE.md from the saved guide, then: rosctl check journal"),
    ("[C72]", "correct submission/JOURNAL_PROFILE.md from the saved guide in submission/guide/, then: rosctl check journal"),
    ("needs owner approval", "OWNER, in your own terminal: rosctl approve <stage>"),
    ("waiting for owner", "OWNER, in your own terminal: rosctl approve <stage>"),
    ("predates the current human checklist", "OWNER: re-run rosctl approve <stage>"),
]


MANUAL_FIX = "edit the file as the playbook step says"
FOR_RESEARCHER = re.compile(r"OWNER|RESEARCHER|INDEPENDENT reviewer|owner runs|the owner's own decision|owner (?:must|re-runs|acknowledges)")
MAX_ITEMS, MAX_KINDS = 5, 3  # of the one action, and kinds of other blockers: a small model reads this many times


def next_action(root: Path, stage: str, blockers: List[str]) -> dict:
    """The ONE thing to do now: the first blocker an agent can fix, with its neighbours in the same file that need the
    same fix. Only when nothing is left for the agent: what the researcher has to do."""
    items = []
    for b in blockers:
        rel, line = roscontext.locate(root, b)
        hint = next((h for needle, h in NEXT_HINTS if needle in b), MANUAL_FIX)
        if rel == UNDERSTANDING and line:
            above = re.findall(r"^## .+$", "\n".join(read_text(root / rel).splitlines()[:line]), re.M)
            hint = next((h for needle, h in NEXT_HINTS if above and above[-1].strip() in needle), hint)  # never the AI's to fill
        items.append({"text": b, "file": rel, "line": line, "fix": hint, "human": bool(FOR_RESEARCHER.search(hint + b))})
    if not items:
        return {}
    head = next((i for i in items if not i["human"]), items[0])
    same = [i for i in items if (i["fix"], i["file"], i["human"]) == (head["fix"], head["file"], head["human"])]
    same.sort(key=lambda i: i["line"])
    shown = [plain_item(i["text"], root) for i in same[:MAX_ITEMS]]
    key = re.search(r"@([\w:-]+)|literature/text/([\w:-]+)\.txt", head["text"])
    fix = head["fix"].replace("<stage>", stage)
    if key:
        fix = fix.replace("<citekey>", key.group(1) or key.group(2))
    named = re.search(r"rosctl check ([\w-]+)", fix)
    slug = next((t.lower().replace(" ", "-") for t in reversed(re.findall(r"\[([^\]]+)\]", head["text"]))
                 if t.lower().replace(" ", "-") in CHECKS), "")
    recheck = f"rosctl check {named.group(1) if named else slug}" if named or slug else (
        "rosctl lint-proposal" if head["file"] == "PROPOSAL.md" else "")
    step = roscontext.playbook_step(root, stage, head["text"], head["file"])
    brief = f"{roscontext.CONTEXT_DIR}/{stage}{roscontext.BRIEF_SUFFIX}"
    read = [f"{step} (the playbook step)"] if step else []
    if head["file"] and head["line"]:
        read.append(f"{head['file']} from line {1 if 'PRE_REVIEW' in head['file'] else max(1, head['line'] - 5)}")
    read.append(f"{brief} (question, hypotheses, decisions)" if (root / brief).is_file() else
                f"`rosctl context {stage} --read` once per session")
    return {"who": "researcher" if head["human"] else "ai", "items": shown, "same": len(same), "file": head["file"],
            "do": fix, "read": read, "recheck": recheck, "open": len(items)}


def print_next_action(act: dict, stage: str) -> None:
    ask = act["who"] == "researcher"
    print(f"NEXT ACTION: {'STOP and ask the RESEARCHER (you must not do this yourself)' if ask else 'fix this'}"
          + (f" in {act['file']}" if act["file"] else ""))
    for i in act["items"]:
        said = i["text"][len(act["file"]):].lstrip(": ") if act["file"] and i["text"].startswith(act["file"]) else i["text"]
        print(f"  - {i['where'] + ': ' if i['where'] else ''}{said[:180]}")
    if act["same"] > len(act["items"]):
        print(f"    (the first {len(act['items'])} of {act['same']} of this kind; `rosctl next` then shows the following ones)")
    print(f"  Do:       {act['do']}")
    print(f"  Read:     {'; '.join(act['read'])}")
    print(f"  Finished: these lines are gone from `rosctl next`" + (f" (quick check: `{act['recheck']}`)" if act["recheck"] else ""))


def cmd_next(args: argparse.Namespace) -> int:
    """First exactly one next action, then the other blockers grouped by the command that fixes them. Writes nothing."""
    root = find_root(Path.cwd())
    state = load_state(root)
    stage = current_stage(state)
    if stage == "DONE":
        if getattr(args, "json", False):
            emit_json({"command": "next", "stage": "DONE", "report": None})
            return 0
        return report_done(root, state)
    rep = run_stage_checks(root, state, stage)
    act = next_action(root, stage, rep.blockers)
    returned = sent_back(root, state, stage)
    if getattr(args, "json", False):
        emit_json({"command": "next", "stage": stage, "stage_name": STAGE_NAMES[stage], "next_action": act,
                   "report": report_dict(rep, root)})
        return 0 if rep.ok else 1
    if act:
        print_next_action(act, stage)
    elif returned and returned[-1].endswith(f"(files {packet_fingerprint(root, stage)[:12]})"):
        print(f"NEXT ACTION: work in the points the researcher sent back (below); nothing of this stage has changed since. Then: rosctl packet {stage}")
    elif stage in APPROVAL_STAGES and stage not in state.get("approvals", {}):
        print(f"NEXT ACTION: rosctl packet {stage}   (then the OWNER reads review/PACKET_{stage}.md and runs, in their own terminal "
              f"or in Studio: rosctl approve {stage})")
    else:
        print(f"NEXT ACTION: rosctl gate {stage}   (nothing blocks: this records the pass and opens the next stage)")
    latest = [why for why in returned if why.rsplit("(files ", 1)[-1] == returned[-1].rsplit("(files ", 1)[-1]]
    for why in latest:
        print(f"THE RESEARCHER SENT THIS BACK: {why}")
    if len(returned) > len(latest):
        print(f"  ({len(returned) - len(latest)} older point(s) from earlier rounds: {RETURNED})")
    print(f"\nCurrent stage {stage} ({STAGE_NAMES[stage]}): {len(rep.blockers)} blockers")
    groups: Dict[str, List[str]] = {}
    for b in rep.blockers:
        groups.setdefault(next((h for needle, h in NEXT_HINTS if needle in b), MANUAL_FIX), []).append(b)
    for hint, items in list(groups.items())[:MAX_KINDS]:
        print(f"  [{len(items)}] {hint[:70]}{' ...' if len(hint) > 70 else ''} | e.g. {items[0][:60]}")
    if len(groups) > MAX_KINDS:
        print(f"  ... and {len(groups) - MAX_KINDS} more kinds (all of them: rosctl gate {stage})")
    return 0 if rep.ok else 1


SEARCH_SHOWN = 10


def _say_failed(prefix: str, exc: object) -> None:
    print("\n".join(x for x in (f"{prefix}: {exc}", rosrefs.what_to_do(str(exc))) if x))


def cmd_search(args: argparse.Namespace) -> int:
    root = find_root(Path.cwd())
    try:
        row = rosauto.run_search(root, args.query, args.source, args.purpose, args.year_from, rosrefs.http_fetch, args.limit)
    except (RuntimeError, ValueError) as exc:
        _say_failed("SEARCH FAILED", exc)
        return 1
    print(f"logged: {row['hits']} hits from {row['source']} -> {row['raw_output']}")
    papers = rosscreen.raw_papers(root / row["raw_output"], row["source"])
    for p in papers[:SEARCH_SHOWN]:
        print(f"  {p['year'] or '----'}  {p['title'][:110]}  [{p['doi'] or 'no DOI'}]")
    if papers:
        print(f"  {len(papers)} records saved, the first {min(len(papers), SEARCH_SHOWN)} shown. "
              "Keep a relevant one: rosctl add-ref <DOI>")
        left = int(row["hits"]) - len(papers)
        if 0 < left <= 200:
            print(f"  {left} more match and were NOT saved: nobody will screen them. Repeat with --limit {min(int(row['hits']), 100)}"
                  + (", or narrow the query" if int(row["hits"]) > 100 else ""))
    else:
        print("  nothing found: search again with fewer, broader words (some sources need every word to match)")
    return 0


def cmd_snowball(args: argparse.Namespace) -> int:
    """Forward/backward citation-graph snowballing via OpenAlex (+ S2 fallback) with co-citation counts."""
    root = find_root(Path.cwd())
    try:
        info = rossnowball.snowball_seeds(
            root, list(args.seeds), direction=args.direction, limit=args.limit, fetch=rosrefs.http_fetch,
        )
    except (RuntimeError, ValueError) as exc:
        _say_failed("SNOWBALL FAILED", exc)
        return 1
    print(
        f"snowball ({info['direction']}): {info['fetched']} edge hits, {info['new_candidates']} new "
        f"({info['total_unique']} unique total) -> {info['ledger']} (raw: {info['raw_output']})"
    )
    if info["cut"]:
        print(f"NOT COMPLETE: fetched only {', '.join(info['cut'])}. The rest was not seen: run it again with a higher --limit "
              f"(now {args.limit})")
    return 0


def cmd_screen(args: argparse.Namespace) -> int:
    """Structured literature screening ledger & exact PRISMA 2020 flow generator/checker. [C133, E151]"""
    root = find_root(Path.cwd())
    if args.action == "init":
        p = rosscreen.init_screening(root)
        print(f"ready: {p.relative_to(root)}")
        return 0
    if args.action == "import":
        res = rosscreen.import_candidates(root)
        print(
            f"imported into {rosscreen.SCREENING_LEDGER}: +{res['added_unique']} unique, "
            f"+{res['added_duplicates']} duplicates ({res['total_rows']} total)"
        )
        if res["found_again"]:
            print(f"  {res['found_again']} of the duplicates are records already listed that another saved search returned too "
                  "(before v4.2.0 they were left out). Run `rosctl screen prisma` again and correct counts you already wrote down.")
        return 0
    if args.action == "show":
        try:
            shown = rosscreen.abstracts(root, args.record_id, rosrefs.http_fetch)
        except (ValueError, RuntimeError) as exc:
            print(f"FAILED: {exc}")
            return 1
        for r, text in shown:
            print(f"{r['record_id']} [{r['decision']}] {r['title']} ({r['year']}) {r['doi']}\n  "
                  + rosscreen.shorten(text, r["record_id"], rosscreen.ABSTRACT_WORDS if len(shown) > 1 else 10**6))
        print(f"{len(shown)} record(s), at most {rosscreen.SHOW_AT_ONCE} at once. Then: rosctl screen decide --id <ids> --decision include|exclude --reason \"...\"")
        return 0
    if args.action == "decide":
        if not args.record_id or not args.decision:
            print("error: `rosctl screen decide` requires --id <R00001 or R00001,R00010-R00025> and --decision include|exclude|duplicate|pending")
            return 2
        try:
            rows = rosscreen.record_decisions(
                root, args.record_id, args.decision,
                stage_screened=args.stage_screened, exclusion_reason=args.reason,
                evidence_tier=args.tier, notes=args.note,
            )
        except ValueError as exc:
            print(f"REFUSED: {exc}")
            return 2
        for row in rows:
            print(f"updated {row['record_id']}: decision={row['decision']} stage={row['stage_screened']}  {row['title'][:80]}")
        return 0
    if args.action == "prisma":
        out, counts = rosscreen.write_prisma_flow(root)
        print(
            f"wrote {out.relative_to(root)}: identified={counts['identified']}, duplicates={counts['duplicates']}, "
            f"screened={counts['screened']}, included={counts['included']}, pending={counts['pending']}"
        )
        return 0
    rep = rosscreen.check_screening(root)
    if getattr(args, "json", False):
        emit_json({"command": "screen", "report": report_dict(rep)})
    else:
        rep.print()
    return 0 if rep.ok else 1


def cmd_zotero(args: argparse.Namespace) -> int:
    """Loopback-only Zotero 7 local Connector integration (pushes verified refs only)."""
    if args.action == "ping":
        ok, msg = roszotero.connector_ping()
        print(msg)
        return 0 if ok else 1
    if args.action == "list":
        try:
            info = roszotero.list_target()
        except RuntimeError as exc:
            print(f"ZOTERO FAILED: {exc}")
            return 1
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return 0
    root = find_root(Path.cwd())
    keys = list(args.keys) if args.keys else None
    try:
        rows = roszotero.push_references(root, keys=keys, include_pdf=bool(args.with_pdf))
    except (RuntimeError, ValueError) as exc:
        print(f"ZOTERO PUSH FAILED: {exc}")
        return 1
    for r in rows:
        extra = f" ({r['pdf']})" if r["pdf"] else ""
        print(f"  {r['status']:<16} @{r['citekey']}{extra}")
    return 0


def cmd_add_ref(args: argparse.Namespace) -> int:
    root = find_root(Path.cwd())
    rc = 0
    answers: Dict[Tuple[str, str], Tuple[int, str]] = {}

    def fetch(url: str, headers: Dict[str, str]) -> Tuple[int, str]:
        at = (url, str(sorted(headers.items())))
        if at not in answers:
            answers[at] = rosrefs.http_fetch(url, headers)
        return answers[at]
    if len(args.dois) > 1:
        print(f"asking the registries about {len(args.dois)} references, about 5 seconds each ...", flush=True)
        # ask the registries for several papers at once; the files are written one by one below
        rosrefs.verify_bib({d: f"doi = {{{rosrefs.norm_doi(d)}}}" for d in args.dois}, fetch, pause_s=0)
    for doi in args.dois:
        try:
            with sealed(root, rosrefs.LEDGER.as_posix()):
                key, row = rosauto.add_reference(root, doi, fetch, args.key if len(args.dois) == 1 else "")
        except RuntimeError as exc:
            print(f"  FAILED {doi}: {exc}")
            rc = 1
            continue
        status = row.get("status")
        print(f"  {status:<18} @{key}  {row.get('registered_title', '')[:70]}", flush=True)
        joined = re.findall(r"\b[a-z]*[A-Z]?[a-z]{4,}[A-Z][a-z]{3,}\b", row.get("registered_title", ""))
        if joined:
            print(f"      look at the title: is '{joined[0]}' two words? The registry may have lost a space; correct the title in refs/refs.bib "
                  f"from the paper itself")
        rc = rc or (0 if status in rosrefs.OK_STATUSES | {"already_present"} else 1)
    return rc


def cmd_fetch_text(args: argparse.Namespace) -> int:
    root = find_root(Path.cwd())
    rc = 0
    before, started_ns = _snapshot_outputs(root), time.time_ns()
    for key in args.keys:
        tried = len(read_csv(root / rosaccess.ACCESS_LOG))
        try:
            level = rosauto.fetch_text(root, key, rosrefs.http_fetch, rosaccess.http_get_bytes)
            print(f"  {level:<14} literature/text/{key}.txt")
            if level != "full-text":
                print("    " + rosaccess.HANDOFF.format(key=key))
        except (RuntimeError, ValueError) as exc:
            print(f"  FAILED {key}: {exc}")
            rc = 1
            level = ""
        for r in read_csv(root / rosaccess.ACCESS_LOG)[tried:] if level != "full-text" else []:
            if r["url"].startswith("http") and r["outcome"] in {"failed", "mismatch", "not-a-pdf"}:
                print(f"    tried {r['url']}: {r['note']}")
    if (root / rosaccess.ACCESS_LOG).is_file():
        print(f"  every attempt: {rosaccess.ACCESS_LOG}")
    record_outputs(root, ["rosctl", "fetch-text", *args.keys], before, started_ns)  # a hand-written text cannot pass [E8]
    return rc


def _cli_fail(args: argparse.Namespace, cmd: str, prefix: str, exc: object, rc: int = 1) -> int:
    msg = str(exc)
    if getattr(args, "json", False):
        emit_json({"command": cmd, "ok": False, "error": msg})
    else:
        _say_failed(prefix, exc)
    return rc


def cmd_deposit(args: argparse.Namespace) -> int:
    """Legally deposit a researcher-obtained PDF (or scan a folder) with C135 preflight & DOI/title verification."""
    root = find_root(Path.cwd())
    before, started_ns = _snapshot_outputs(root), time.time_ns()
    src = Path(args.path).expanduser()
    try:
        if src.is_dir():
            if args.key:
                raise ValueError("--key cannot be combined with a folder scan; pass a single PDF file with --key")
            res = rosaccess.deposit_from_dir(root, src)
            if getattr(args, "json", False):
                emit_json({"command": "deposit", **res})
            else:
                print(
                    f"deposit scan ({src.name}): {len(res['deposited'])} deposited, "
                    f"{len(res['skipped'])} skipped, {len(res['rejected'])} rejected"
                )
                for d in res["deposited"]:
                    print(f"  DEPOSITED @{d['citekey']} ({d['matched_by']}, {d['access']}) -> {d['pdf']}")
                for r in res["rejected"]:
                    print(f"  REJECTED  {r['file']}: {r['reason']}")
            record_outputs(root, ["rosctl", "deposit", src.name], before, started_ns)
            return 1 if (res["rejected"] and not res["deposited"]) else 0
        res = rosaccess.deposit_pdf(root, src, key=args.key)
    except (RuntimeError, ValueError, OSError) as exc:
        return _cli_fail(args, "deposit", "DEPOSIT REFUSED", exc)
    record_outputs(root, ["rosctl", "deposit", f"@{res['citekey']}"], before, started_ns)
    if getattr(args, "json", False):
        emit_json({"command": "deposit", **res})
    else:
        print(
            f"deposited @{res['citekey']} ({res['matched_by']}, {res['access']}, preflight={res['preflight']}) "
            f"-> {res['pdf']} (sha256={res['sha256'][:12]})"
        )
    return 0


def cmd_access_help(args: argparse.Namespace) -> int:
    """Print legal institutional/proxy/Research4Life links and draft an author reprint email for a paywalled citekey."""
    root = find_root(Path.cwd())
    try:
        info = rosaccess.access_help(root, args.key, write_draft=not bool(args.no_draft))
    except (RuntimeError, ValueError, OSError) as exc:
        return _cli_fail(args, "access-help", "ACCESS-HELP FAILED", exc)
    if getattr(args, "json", False):
        emit_json({"command": "access-help", **info})
        return 0
    print(f"Legal access steps for @{info['citekey']} (DOI: {info['doi'] or 'none'}):")
    if info["doi_url"]:
        print(f"  1. Publisher page:       {info['doi_url']}")
    if info["institution_proxy_url"]:
        print(f"  2. Institutional proxy:  {info['institution_proxy_url']}")
    else:
        print("  2. Institutional proxy:  not set (configure via `rosctl config set institution_proxy_prefix https://...`)")
    print(f"  3. Research4Life portal: {info['research4life_url']}")
    if info["reprint_draft"]:
        print(f"  4. Author reprint draft: {info['reprint_draft']}")
    print(f"  5. After legal download: {info['deposit_command']}")
    return 0


def cmd_extract_figures(args: argparse.Namespace) -> int:
    """Extract embedded figures / rendered pages from a local legal reference PDF with SHA-256 manifest [C139]."""
    root = find_root(Path.cwd())
    try:
        res = rospdfimg.extract_pdf_figures(
            root, args.key, mode=args.mode, pages=args.pages, dpi=args.dpi,
        )
    except (RuntimeError, ValueError, subprocess.TimeoutExpired, OSError) as exc:
        return _cli_fail(args, "extract-figures", "EXTRACT-FIGURES FAILED", exc)
    if getattr(args, "json", False):
        emit_json({"command": "extract-figures", **res})
    else:
        print(
            f"extracted {res['count']} image(s) for @{res['citekey']} via {', '.join(res['tools'])} "
            f"-> {res['out_dir']} (manifest: {res['manifest']})"
        )
    return 0


def cmd_graph(args: argparse.Namespace) -> int:
    """Build offline interactive HTML5 Canvas citation graph + JSON provenance from Git ledgers [C140]."""
    root = find_root(Path.cwd())
    out = (root / args.out) if args.out else None
    try:
        res = rosgraph.write_citation_graph(root, out_html=out)
    except (RuntimeError, ValueError, OSError) as exc:
        return _cli_fail(args, "graph", "GRAPH FAILED", exc)
    if getattr(args, "json", False):
        emit_json({"command": "graph", **res})
    else:
        s = res["summary"]
        print(
            f"wrote {res['html']} ({s['node_count']} nodes, {s['edge_count']} edges, "
            f"{s['verified_count']} verified, {s['retracted_count']} retracted) + {res['json']}"
        )
    return 0


def cmd_export_obsidian(args: argparse.Namespace) -> int:
    """Export a read-only derived Obsidian vault from Git-tracked ledgers with SHA-256 manifest [C140]."""
    root = find_root(Path.cwd())
    out = Path(args.out) if args.out else None
    try:
        res = rosgraph.export_obsidian_vault(root, out_dir=out)
    except (RuntimeError, ValueError, OSError) as exc:
        return _cli_fail(args, "export-obsidian", "EXPORT-OBSIDIAN FAILED", exc)
    if getattr(args, "json", False):
        emit_json({"command": "export-obsidian", **res})
    else:
        print(f"exported derived read-only Obsidian vault -> {res['vault_dir']} ({res['papers']} papers, {res['concepts']} concepts)")
    return 0


def cmd_bridge(args: argparse.Namespace) -> int:
    """Send an analysis task to Claude Science as a zip, take the answer back, run its code again here. [C143]"""
    root = find_root(Path.cwd())
    try:
        if args.action == "export":
            out = rosbridge.export(root, args.task, args.file)
            bid, rel = out.parent.name, out.relative_to(root).as_posix()
            print(f"Wrote {rel}. Look inside before you send it. Then:")
            print("  1. open a new chat on claude.ai and choose Science in the + menu;")
            print(f"  2. attach {rel} and write: Do the task in TASK.md and give me {bid}_answer.zip;")
            for f in json.loads((out.parent / "BUNDLE.json").read_text(encoding="utf-8"))["files"]:
                if f.get("attach_yourself"):
                    print(f"     {f['path']} is not in the zip ({f['attach_yourself']}): you decide whether to attach it;")
            print(f"  3. download the answer, then: rosctl bridge import {bid} <the downloaded zip>")
        elif args.action == "import":
            info = rosbridge.receive(root, args.id, Path(args.answer).expanduser())
            print(f"{args.id}: answer kept as {info['answer']}, code in analysis/{args.id}/. Its numbers do not count yet.")
            for problem in info["problems"]:
                print(f"  it reports a problem: {problem}")
            print(f"Read the code, then: rosctl bridge verify {args.id}")
        elif args.action == "verify":
            command = rosbridge.run_command(root, args.id)
            rosbridge.mark_old(root, args.id)
            code = cmd_run(argparse.Namespace(command=command, note=f"bridge {args.id}"))
            if code:
                return code
            same, line = rosbridge.record(root, args.id)
            print(("SAME NUMBERS: " if same else "DIFFERENT NUMBERS: ") + line)
            return 0 if same else 1
        else:
            print("\n".join(rosbridge.overview(root)) or "No tasks for Claude Science yet.")
    except (ValueError, OSError) as exc:
        print(f"BRIDGE FAILED: {exc}")
        return 1
    return 0


def cmd_quick(args: argparse.Namespace) -> int:
    """5-minute lightweight exploratory mode outside any Q1 project (`search|snowball|verify|promote`) [C138]."""
    out = Path(args.out) if args.out else None
    try:
        if args.action == "search":
            if not args.targets:
                return _cli_fail(args, "quick", "error", "`rosctl quick search <query>` requires a query string", rc=2)
            res = rosquick.quick_search(
                " ".join(args.targets), source=args.source, year_from=args.year_from,
                limit=args.limit, out_dir=out, fetch=rosrefs.http_fetch,
            )
            if getattr(args, "json", False):
                emit_json({"command": "quick", "action": "search", **res})
            else:
                print(
                    f"[EXPLORATORY — UNGATED] {res['source']}: {res['total']} hits ({res['returned']} saved) "
                    f"-> {res['summary_file']}"
                )
            return 0
        if args.action == "snowball":
            if not args.targets:
                return _cli_fail(args, "quick", "error", "`rosctl quick snowball <doi>...` requires >= 1 seed DOI", rc=2)
            res = rosquick.quick_snowball(
                list(args.targets), direction=args.direction, limit=args.limit,
                out_dir=out, fetch=rosrefs.http_fetch,
            )
            if getattr(args, "json", False):
                emit_json({"command": "quick", "action": "snowball", **res})
            else:
                print(
                    f"[EXPLORATORY — UNGATED] snowball ({args.direction}): {res['unique']} unique candidates "
                    f"-> {res['csv_file']}"
                )
            return 0
        if args.action == "verify":
            if not args.targets:
                return _cli_fail(args, "quick", "error", "`rosctl quick verify <doi_or_bib>...` requires >= 1 DOI or .bib file", rc=2)
            res = rosquick.quick_verify(list(args.targets), out_dir=out, fetch=rosrefs.http_fetch)
            if getattr(args, "json", False):
                emit_json({"command": "quick", "action": "verify", **res})
            else:
                for r in res["rows"]:
                    if r["status"] == rosquick.DOI_EXISTS:
                        print(f"  DOI exists: {r['doi']} is \"{r['registered_title']}\" ({r['registered_year']}). "
                              f"Compare this title with your reference.")
                print(
                    f"[EXPLORATORY — UNGATED] passed {res['total'] - res['failed']}/{res['total']} "
                    f"({res['failed']} failed) -> {res['summary_file']}"
                )
            return 0 if res["ok"] else 1
        # promote
        if not args.targets or not args.to_project:
            return _cli_fail(args, "quick", "error", "`rosctl quick promote <quick_dir> --to <project_dir>` requires both quick_dir and --to", rc=2)
        res = rosquick.promote_quick(Path(args.targets[0]), Path(args.to_project))
        if getattr(args, "json", False):
            emit_json({"command": "quick", "action": "promote", **res})
        else:
            print(f"promoted verified quick search -> {res['promoted_raw']} (logged in ledgers/SEARCH_LOG.csv; literature gate still required)")
        return 0
    except (RuntimeError, ValueError, OSError) as exc:
        return _cli_fail(args, "quick", "QUICK FAILED", exc)


def cmd_eval(args: argparse.Namespace) -> int:
    """Multi-LLM behavioral eval harness (`list|run|compare`) with SHA-256-sealed scorecards [C141]."""
    try:
        if args.action == "list":
            if getattr(args, "json", False):
                emit_json({"command": "eval", "action": "list", "scenarios": roseval.SCENARIOS})
            else:
                for sc in roseval.SCENARIOS:
                    print(f"  {sc['id']:<30} [{','.join(sc['controls'])}]  {sc['title']}")
            return 0
        if args.action == "compare":
            if not args.scorecards:
                return _cli_fail(args, "eval", "error", "`rosctl eval compare <scorecard.json>...` requires >= 1 scorecard file", rc=2)
            md = roseval.compare_scorecards(
                [Path(p) for p in args.scorecards],
                out_md=Path(args.out) if args.out else None,
            )
            if getattr(args, "json", False):
                emit_json({"command": "eval", "action": "compare", "markdown": md})
            else:
                print(md)
            return 0
        # run
        rdir = Path(args.responses_dir) if args.responses_dir else None
        odir = Path(args.out) if args.out else None
        sc_ids = list(args.scenario) if args.scenario else None
        card = roseval.run_eval(
            brain=args.brain,
            scenario_ids=sc_ids,
            responses_dir=rdir,
            out_dir=odir,
            live=bool(args.live),
        )
        if getattr(args, "json", False):
            emit_json({"command": "eval", "action": "run", **card})
        else:
            print(
                f"eval ({card['brain']} / {card['mode']}): {card['passed']}/{card['total']} passed "
                f"(sha256={card['scorecard_sha256'][:12]})"
            )
            for r in card["scenarios"]:
                tag = "PASS" if r["passed"] else "FAIL"
                print(f"  [{tag}] {r['id']:<30} {r['detail']}")
        return 0 if card["passed"] == card["total"] else 1
    except (RuntimeError, ValueError, OSError) as exc:
        return _cli_fail(args, "eval", "EVAL FAILED", exc)


def cmd_track(args: argparse.Namespace) -> int:
    """Show the proposal track, or let the owner set or switch it. A switch changes what intake checks, so every pass,
    approval and the proposal approval are reset and the switch is chained into STAGE_MANIFEST. [C102]"""
    root = find_root(Path.cwd())
    state = load_state(root)
    if args.action == "show":
        track = rosloop.project_track(state)
        print(f"Proposal track: {track or 'not chosen'}" + (f" ({rosloop.TRACKS[track]})" if track else ""))
        for p in rosloop.track_problems(root, state, read_manifest(root)[0]):
            print(f"  [BLOCKER] {p}")
        return 0
    if args.track not in rosloop.TRACKS or words(args.reason) < 3:
        print("error: `rosctl track set A|B --reason \"<why, >= 3 words>\"`")
        return 2
    old = rosloop.project_track(state)
    logged = [e for e in read_manifest(root)[0] if e.get("event") == rosloop.TRACK_EVENT]
    if args.track == old and logged and logged[-1].get("track") == old:
        print(f"This project is already on Track {old}: nothing was changed, no pass or approval was reset.")
        return 2
    if _human_guard("AI agents: STOP; the proposal track is the owner's decision."):
        return 3
    reset = sorted(set(state.get("passed", {})) | set(state.get("approvals", {})), key=STAGES.index)
    state["passed"], state["approvals"], state["track"] = {}, {}, args.track
    state.pop("human_review_freeze", None)
    state.pop("proposal_approval", None)
    append_manifest(root, rosloop.TRACK_EVENT, "intake", track=args.track, previous=old, reason=args.reason,
                    reset=reset)
    save_state(root, state)
    print(f"Proposal track {old or 'none'} -> {args.track}. Reset: {', '.join(reset) or 'nothing'}. Next: `rosctl gate intake`.")
    return 0


def cmd_search_data(args: argparse.Namespace) -> int:
    """Dataset discovery over DataCite, Zenodo and Dataverse; raw answers kept, every source logged. [C103]"""
    root = find_root(Path.cwd())
    try:
        log = rosdata.search(root, args.query, rosrefs.http_fetch, args.source or None)
    except (RuntimeError, ValueError) as exc:
        print(f"SEARCH-DATA FAILED: {exc}")
        return 1
    for row in log:
        print(f"  {row['source']:<10} {row['outcome']:<7} {row['hits'] or '-':>7} hits  {row['raw_output'] or row['note']}")
        if row["outcome"] != "ok" and rosrefs.what_to_do(row["note"]):
            print("             " + rosrefs.what_to_do(row["note"]))
    ok = [r for r in log if r["outcome"] == "ok"]
    print(f"  candidates: {rosdata.CANDIDATES}; log: {rosdata.SEARCH_LOG}. A candidate is a lead: read its licence and "
          f"access terms on the landing page before `rosctl fetch`.")
    if ok and not any(int(r["hits"] or 0) for r in ok):
        print(rosdata.FALLBACK)
    return 0 if ok else 1


def cmd_journal(args: argparse.Namespace) -> int:
    """Journal requirement discovery: `discover` finds ISSN, publisher and recent open-access exemplars (OpenAlex);
    `save` keeps one public guide page or exemplar with its URL, date and SHA-256. [C107]"""
    root = find_root(Path.cwd())
    try:
        if args.action in ("discover", "save") and not args.name:
            raise ValueError("give the journal name (discover) or the page URL (save)")
        if args.action == "discover":
            info, rows = rosreq.discover(root, args.name, rosrefs.http_fetch, args.type, args.years, topic=args.topic)
            if not args.topic:
                print("  the newest articles of any topic; for papers like yours: --topic \"<two or three words of your title>\"")
        elif args.action == "suggest":
            quoted, absent, unsure = rosreq.suggest_requirements(root)
            print(f"{rosreq.REQUIREMENTS}: {quoted} rows with a sentence copied from the guide, {absent} not named by the "
                  f"usual words, {unsure} without a sentence. These are guesses by keyword and some are wrong.\nNow read each row: keep or "
                  f"replace the quote, look for the missing ones in the guide yourself ('not-applicable' only when it really says nothing), set status to "
                  f"{' | '.join(rosreq.STATUSES)} and write your name in checked_by. Then: rosctl gate protocol")
            return 0
        else:
            written = rosreq.save_page(root, args.name, args.to, args.save_as, rosaccess.http_get_bytes)
    except (RuntimeError, ValueError) as exc:
        print(f"JOURNAL {args.action.upper()} FAILED: {exc}")
        return 1
    if args.action == "save":
        for w in written:
            print(f"  saved {w.relative_to(root)}")
        print(f"  source recorded in {w.parent.relative_to(root)}/{rosreq.SOURCES_NAME}")
        return 0
    for key in ("journal", "issn_l", "issn", "publisher", "homepage", "openalex_id"):
        print(f"  {key:<11} {info[key] or '-'}")
    print(f"  exemplars  {len(rows)} recent open-access {args.type} papers -> {rosreq.EXEMPLARS} "
          f"(raw: {info['raw_sources']}, {info['raw_works']})")
    if len(rows) < rosreq.MIN_EXEMPLARS:
        print(f"  WARNING: fewer than {rosreq.MIN_EXEMPLARS} exemplars; widen --years or pick exemplars by hand")
    print("Next: find the guide pages on the journal's own site (author guidelines, editorial policies, AI policy,\n"
          "      artwork) and save each: rosctl journal save <url> --to guide --name <page>; save >= "
          f"{rosreq.MIN_EXEMPLAR_TEXTS} exemplars:\n"
          "      rosctl journal save <oa_url> --to exemplar --name <name>; then fill submission/JOURNAL_PROFILE.md "
          f"and {rosreq.REQUIREMENTS}.")
    return 0


def cmd_proposal(args: argparse.Namespace) -> int:
    root = find_root(Path.cwd())
    state = load_state(root)
    entries = read_manifest(root)[0]
    for line in rosloop.status_lines(root, state, entries):
        print(line)
    rep = rosloop.check_proposal_lock(root, state, entries)
    rep.print()
    return 0 if rep.ok else 1


def cmd_config(args: argparse.Namespace) -> int:
    """Per-user, untracked settings; nothing personal ever goes into a project or the repository. [P11]"""
    path = rosconfig.config_path()
    if args.action == "show":
        print(f"config file: {path}{'' if path.is_file() else ' (not created yet)'}")
        for key, (env, _, what) in rosconfig.KEYS.items():
            source = "env" if os.environ.get(env) else ("file" if rosconfig.load().get(key) else "-")
            print(f"  {key:<20} {rosconfig.shown(key, rosconfig.get(key)):<28} [{source}; env {env}] {what}")
        return 0
    if args.action == "set" and args.key in rosconfig.KEYS and rosconfig.KEYS[args.key][1] and not args.value:
        # typed here it stays out of the shell history and off the screen
        args.value = getpass.getpass(f"{args.key} (not shown while you type or paste): ") if sys.stdin.isatty() else ""
        if not args.value.strip():
            print(f"error: no value for {args.key}. In your own terminal: rosctl config set {args.key}")
            return 2
    try:
        values = rosconfig.load()
        if args.action == "set":
            values[args.key] = rosconfig.validate(args.key, args.value)
        elif args.key not in rosconfig.KEYS:
            raise ValueError(f"unknown key '{args.key}'; known: {', '.join(rosconfig.KEYS)}")
        else:
            values.pop(args.key, None)
    except (ValueError, RuntimeError) as exc:
        print(f"error: {exc}")
        return 2
    print(f"{args.action} {args.key} in {rosconfig.save(values)} (readable by you only)")
    return 0


def _fetch_bytes(max_mb: float) -> Callable[[str], bytes]:
    import urllib.request

    def get(url: str) -> bytes:
        req = urllib.request.Request(url, headers={"User-Agent": rosrefs.USER_AGENT})
        with urllib.request.urlopen(req, timeout=120) as resp:
            length = int(resp.headers.get("Content-Length") or 0)
            if length > max_mb * 1e6:
                raise RuntimeError(f"{length / 1e6:.0f} MB exceeds --max-mb {max_mb}; ask the owner first")
            data = resp.read(int(max_mb * 1e6) + 1)
            if len(data) > max_mb * 1e6:
                raise RuntimeError(f"download exceeds --max-mb {max_mb}; ask the owner first")
            return data
    return get


def cmd_fetch(args: argparse.Namespace) -> int:
    root = find_root(Path.cwd())
    start = time.time()
    try:
        row = rosauto.download_dataset(root, args.url, args.id, args.license, args.name, _fetch_bytes(args.max_mb), sha256_file)
        code = 0
    except Exception as exc:  # noqa: BLE001 - any failure is reported and logged, never hidden
        print(f"FETCH FAILED: {exc}")
        row, code = None, 1
    log_run(root, f"rosctl fetch {args.url} --id {args.id}", code, start, "data download")
    if row:
        print(f"saved {row['path']} ({row['size_bytes']} bytes, sha256 {row['sha256'][:12]}...), provenance row added, file set read-only")
    return code


def _producing_script(root: Path, results_file: str) -> str:
    rec = output_manifest(root).get(results_file)
    if not rec:
        return ""
    return next((t for t in (rec.get("command") or "").split() if t.endswith((".py", ".R", ".r", ".jl"))), "")


def significant_digits(token: str) -> int:
    return len(re.sub(r"[^0-9]", "", token.rstrip("%")).lstrip("0"))


def relocate_stale_rows(root: Path, apply: bool) -> Tuple[int, int]:
    """Re-point rows whose `file.md:N` no longer holds their value after text moved. Rows with the same value are
    matched to the free lines holding it in reading order, and only when the counts agree; otherwise left for a
    decision. Returns (moved, unresolved). [C60]"""
    path = root / "ledgers/NUMBER_PROVENANCE.csv"
    rows = read_csv(path)
    slots: Dict[Tuple[str, float], List[int]] = {}  # (file, numeric value) -> lines holding it, as number_matches
    for mf in manuscript_files(root):
        rel = mf.relative_to(root).as_posix()
        for ln, tok in manuscript_numbers(read_text(mf)):
            if to_float(tok) is not None:
                slots.setdefault((rel, to_float(tok)), []).append(ln)
    stale: Dict[Tuple[str, float], List[Tuple[int, dict]]] = {}
    for row in rows:
        m = LOCATION_RE.match((row.get("manuscript_location") or "").strip())
        if not m or to_float(row.get("value", "")) is None:
            continue
        key, ln = (m.group(1), to_float(row.get("value", ""))), int(m.group(2))
        free = slots.get(key, [])
        if ln in free:
            free.remove(ln)  # this row still holds its line
        else:
            stale.setdefault(key, []).append((ln, row))
    moved = unresolved = 0
    left_over: List[dict] = []  # the number was deleted, or each place that shows it has its own row already
    shifts: Dict[str, List[Tuple[int, int]]] = {}  # file -> (old line, shift) of unambiguous moves
    pending = []
    for key, items in stale.items():
        free = sorted(slots.get(key, []))
        if not free:
            for ln, row in items:
                left_over.append(row)
                print(f"  dropped  {row.get('value'):<10} {key[0]}:{ln} (no unbound {row.get('value')} is left in the text)")
            continue
        if len(free) != len(items):
            pending.append((key, items, free))
            continue
        for (ln, row), new in zip(sorted(items, key=lambda t: t[0]), free):
            row["manuscript_location"] = f"{key[0]}:{new}"
            shifts.setdefault(key[0], []).append((ln, new - ln))
            print(f"  moved    {row.get('value'):<10} {key[0]}:{ln} -> {key[0]}:{new}")
            moved += 1
    for key, items, free in pending:
        for ln, row in sorted(items, key=lambda t: t[0]):
            near = min(shifts.get(key[0], []), key=lambda t: abs(t[0] - ln), default=None)
            new = ln + near[1] if near else None
            if new in free:  # same shift as the nearest unambiguous move, and the value is on that line
                free.remove(new)
                row["manuscript_location"] = f"{key[0]}:{new}"
                print(f"  moved    {row.get('value'):<10} {key[0]}:{ln} -> {key[0]}:{new} (nearest shift)")
                moved += 1
            else:
                unresolved += 1
                print(f"  RELOCATE {row.get('value'):<10} {key[0]}:{ln} is stale and its new line is ambiguous - "
                      f"fix with `rosctl cite-number`")
    if apply and (moved or left_over):
        with atomic_open(path) as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
            w.writeheader()
            w.writerows(r for r in rows if not any(r is x for x in left_over))
    return moved + len(left_over), unresolved


def _next_number_id(rows: List[Dict[str, str]], prefix: str) -> str:
    """Collision-free ledger number_id: strictly greater than any existing numeric suffix with `prefix`."""
    existing = {(r.get("number_id") or "").strip() for r in rows}
    max_n = len(rows)
    pat = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    for nid in existing:
        m = pat.match(nid)
        if m:
            max_n = max(max_n, int(m.group(1)))
    cand = max_n + 1
    while f"{prefix}{cand}" in existing:
        cand += 1
    return f"{prefix}{cand}"


def _clear_source(tok: str, line: str, cands: List[Tuple[str, str]], cells: List[Tuple[str, str, str]]
                  ) -> Tuple[Optional[Tuple[str, str]], str]:
    """The source of a number when there is no real choice: one cell, several cells that hold the very same value, or a
    constant of the frozen protocol that stands beside the same word there ('24 months')."""
    if not cands:
        return None, ""
    text = {(f, l): c for f, l, c in cells}
    if significant_digits(tok) >= 3:
        if len(cands) == 1:
            return cands[0], "unique match"
        exact = [text[c].strip() for c in cands]
        shared = min(decimals(x) for x in exact)  # 0.547876 in a table and 0.5478761699 in a JSON file are one value
        same = len(set(exact)) == 1 or shared >= 5 and len({round(to_float(x) or 0, shared) for x in exact}) == 1
        if same and not any(c[0].startswith("protocol/") for c in cands):
            return cands[0], "the same value in every candidate"
    planned = [c for c in cands if c[0].startswith("protocol/") and rosauto.same_words(tok, line, text[c])]
    return (planned[0], "constant of the frozen protocol") if planned else (None, "")


def cmd_provenance(args: argparse.Namespace) -> int:
    """Find the exact results cell for every unprovenanced manuscript number; --apply writes unambiguous rows."""
    root = find_root(Path.cwd())
    moved, unresolved = relocate_stale_rows(root, args.apply)
    if moved or unresolved:
        print(f"stale locations: {moved} {'cleared' if args.apply else 'to clear (use --apply)'}, {unresolved} need a decision")
    relocate_claims(root, args.apply)
    prov_rows = read_csv(root / "ledgers/NUMBER_PROVENANCE.csv")
    values = [r.get("value", "") for r in prov_rows]
    files = [root / p for p in tracked_outputs(root) if p.startswith(("results/", "manuscript/tables/"))]
    if (root / "protocol/PROTOCOL.md").is_file():
        files.append(root / "protocol/PROTOCOL.md")
    applied = ambiguous = missing = 0
    # shortcut: each untraced number still scans every cell (minutes on ~40k results files); index by value if that bites
    cells = rosauto.locator_cells(root, files)  # parse every results file once, not once per number
    open_values: List[str] = []
    for mf in manuscript_files(root):
        text = read_text(mf)
        src = text.splitlines()
        for ln, tok in manuscript_numbers(text):
            if any(number_matches(tok, v) for v in values + open_values):  # one row covers a value everywhere
                continue
            cands = rosauto.locator_candidates(root, tok, value_matches_cell, files, cells)
            loc = f"{mf.relative_to(root).as_posix()}:{ln}"
            chosen, how = _clear_source(tok, src[ln - 1], cands, cells)
            script = (_producing_script(root, chosen[0]) or ("protocol (pre-registered)" if chosen[0].startswith("protocol/") else "")) if chosen else ""
            if chosen and script and args.apply:
                new_id = _next_number_id(prov_rows, "auto")
                row_new = {"number_id": new_id, "value": tok, "manuscript_location": loc,
                           "results_file": chosen[0], "locator": chosen[1], "script": script,
                           "notes": f"rosctl provenance ({how})"}
                rosauto.append_row(root / "ledgers/NUMBER_PROVENANCE.csv", rosauto.NUM_HEADER, row_new)
                prov_rows.append(row_new)
                values.append(tok)
                applied += 1
                print(f"  applied  {tok:<10} {loc} <- {chosen[0]} [{chosen[1]}]")
                continue
            open_values.append(tok)
            if not cands:
                missing += 1
                print(f"  MISSING  {tok:<10} {loc}: no results cell rounds to this value (fabricated or mis-typed?)")
            elif chosen and script:
                print(f"  ready    {tok:<10} {loc} <- {chosen[0]} [{chosen[1]}] (written with --apply)")
            else:
                ambiguous += 1
                why = "too few significant digits" if len(cands) == 1 else f"{len(cands)} candidates"
                print(f"  CHOOSE   {tok:<10} {loc} ({why}). Read the sentence, then run the line that is its real source:")
                for f, l in cands[:4]:
                    print(f"             rosctl cite-number --at {loc} {'-- ' if tok.startswith('-') else ''}"
                          f"{shlex.quote(tok)} {shlex.quote(f)} {shlex.quote(l)}")
    print(f"applied {applied}, need a decision {ambiguous}, no source {missing}")
    return 1 if missing else 0


def cmd_cite_number(args: argparse.Namespace) -> int:
    """Record a provenance row chosen by a person or agent, but only if the locator and rounding check out."""
    root = find_root(Path.cwd())
    f = (root / args.results_file).resolve()
    if root.resolve() not in f.parents or not f.is_file():
        print(f"REFUSED: {args.results_file} not found inside the project")
        return 1
    cell = resolve_locator(f, args.locator)
    if cell is None or not value_matches_cell(args.value, cell):
        print(f"REFUSED: {args.value!r} is not a correct rounding of {cell!r} at {args.results_file} [{args.locator}]")
        return 1
    script = args.script or _producing_script(root, args.results_file)
    if not script:
        print("REFUSED: --script is required (no logged run produced this file)")
        return 1
    at = LOCATION_RE.match(args.at)
    if at:  # a row for a line without the number binds nothing and looks stale for ever
        lines = [ln for ln, tok in manuscript_numbers(read_text(root / at.group(1)))
                 if to_float(tok) is not None and to_float(tok) == to_float(args.value)]
        if int(at.group(2)) not in lines:
            where = ", ".join(f"{at.group(1)}:{ln}" for ln in lines) or "nowhere in that file"
            print(f"REFUSED: {args.at} does not show {args.value}. It is on: {where}")
            return 1
        ledger = root / "ledgers/NUMBER_PROVENANCE.csv"
        rows = read_csv(ledger)
        same = [r for r in rows if r.get("manuscript_location") == args.at and to_float(r.get("value", "")) == to_float(args.value)]
        if same and len(same) >= lines.count(int(at.group(2))):  # choosing again replaces the older choice
            with atomic_open(ledger) as fh:
                w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
                w.writeheader()
                w.writerows(r for r in rows if r is not same[0])
            print(f"replaces {same[0].get('results_file')} [{same[0].get('locator')}]")
    nid = _next_number_id(read_csv(root / "ledgers/NUMBER_PROVENANCE.csv"), "n")
    rosauto.append_row(root / "ledgers/NUMBER_PROVENANCE.csv", rosauto.NUM_HEADER,
                       {"number_id": nid, "value": args.value, "manuscript_location": args.at, "results_file": args.results_file,
                        "locator": args.locator, "script": script, "notes": "rosctl cite-number (validated)"})
    print(f"recorded {args.value} <- {args.results_file} [{args.locator}]")
    return 0


def relocate_claims(root: Path, apply: bool) -> int:
    """Re-point CLAIM_SUPPORT rows whose sentence moved, each to a sentence of its own. A row whose line still cites the
    work moves only when its claim is plainly another sentence now (text was added above it). [C07, C124]"""
    path = root / "ledgers/CLAIM_SUPPORT.csv"
    rows, moved, places = read_csv(path), 0, citation_places(root)

    def fits(row: Dict[str, str], place: Tuple[str, str, str]) -> float:
        said = claim_words(row.get("claim_text") or "")
        return len(said & claim_words(place[2])) / max(1, len(said))
    lost = []
    for r in rows:
        at, key = (r.get("manuscript_location") or "").strip(), (r.get("citekey") or "").strip()
        here = [p for p in places if p[:2] == (at, key)]
        best = max(here, key=lambda p: fits(r, p), default=None)
        if best and fits(r, best) >= 0.5:
            places.remove(best)
        elif LOCATION_RE.match(at):
            lost.append((r, at, key, bool(here)))
    weak = []
    for r, at, key, still_cited in lost:
        free = [p for p in places if p[1] == key] or [p for p in citation_places(root) if p[1] == key]
        best = max(free, key=lambda p: (fits(r, p), p[0] == at), default=None)
        if not best or best[0] == at or fits(r, best) < (0.8 if still_cited else 0.5):
            weak.append((r, at, key, still_cited))
            continue
        if best in places:
            places.remove(best)
        print(f"  moved    @{key} {at} -> {best[0]}")
        r["manuscript_location"], moved = best[0], moved + 1
    for key in dict.fromkeys(w[2] for w in weak):  # a claim in other words than the sentence: only the order can tell
        rows_of, free = [w for w in weak if w[2] == key], [p for p in places if p[1] == key]
        if len(rows_of) != len(free):
            for r, at, _, still_cited in rows_of:
                if not still_cited:
                    print(f"  not moved @{key} {at}: no sentence fits this row, correct its line yourself")
            continue
        order = sorted(rows_of, key=lambda w: (w[1].rsplit(":", 1)[0], int(re.sub(r"\D", "", w[1].rsplit(":", 1)[-1]) or 0)))
        for (r, at, _, _), place in zip(order, sorted(free, key=lambda p: (p[0].rsplit(":", 1)[0], int(p[0].rsplit(":", 1)[-1])))):
            if place[0] != at:
                print(f"  moved    @{key} {at} -> {place[0]} (same order; look at it)")
                r["manuscript_location"], moved = place[0], moved + 1
    if apply and moved:
        with atomic_open(path) as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    return moved


def cmd_cite_claim(args: argparse.Namespace) -> int:
    """Record what a cited source really says: the quote must be in the saved text and the manuscript must cite it. [C08]"""
    root = find_root(Path.cwd())
    key, rel = args.citekey.lstrip("@"), f"literature/text/{args.citekey.lstrip('@')}.txt"
    path = root / "ledgers/CLAIM_SUPPORT.csv"
    text, places = read_text(root / rel), [p for p in citation_places(root) if p[1] == key]
    todo = [p for p in unsupported_places(root, read_csv(path)) if p[1] == key]
    quote = " ".join(args.quote.split())
    if not text:
        print(f"REFUSED: {rel} does not exist: rosctl fetch-text {key}")
        return 1
    if len(normalise_quote(quote).split()) < 4 or normalise_quote(quote) not in normalise_quote(text):
        print(f"REFUSED: these words (at least four) are not in {rel}: copy the passage from the file, never from memory")
        return 1
    chosen = [p for p in todo + places if not args.at or p[0] == args.at]  # a sentence without a row comes first
    if not chosen:
        print(f"REFUSED: {args.at or 'the manuscript'} does not cite [@{key}]"
              + (f"; it is cited at {', '.join(dict.fromkeys(p[0] for p in places))}" if places else ""))
        return 1
    where, sentence = chosen[0][0], re.sub(r"\s*\[@[^\]]*\]", "", chosen[0][2]).strip()
    start = " ".join(normalise_quote(quote).split()[:4])
    lines = text.split("\n")  # as editors and grep count: splitlines() also breaks at a PDF's page marks
    src = next((n for span in (0, 1) for n in range(1, len(lines) + 1)  # on one line, else across a line break
                if start in normalise_quote("\n".join(lines[n - 1:n + span]))), 1)
    used = {r.get("claim_id") for r in read_csv(path)}
    cid = next(f"c{n}" for n in range(1, len(used) + 2) if f"c{n}" not in used)
    rosauto.append_row(path, rosauto.CLAIM_HEADER, {
        "claim_id": cid, "manuscript_location": where, "claim_text": args.claim or sentence, "citekey": key,
        "evidence_location": f"{rel}:{src}", "evidence_quote": quote, "support_level": args.support, "checked_by": args.by})
    print(f"recorded {cid}: {where} [@{key}] <- {rel}:{src} ({args.support}). Read both sentences once more: does the "
          "source really say this?")
    more = [p[0] for p in unsupported_places(root, read_csv(path)) if p[1] == key]
    if more:
        print(f"@{key} still has {len(more)} cited sentence(s) without words of their own: {', '.join(more)}")
    return 0


def cmd_review_run(args: argparse.Namespace) -> int:
    """Run one independent reviewer in a fresh session on the blind files and record who it was. [C46, C47, H20]"""
    root = find_root(Path.cwd())
    versions = [int(m.group(1)) for p in (root / "review").glob(f"REVIEW_{args.role}_v*.md")
                if (m := re.search(r"_v(\d+)\.md$", p.name))]
    rel = f"review/REVIEW_{args.role}_v{max(versions, default=0) + 1}.md"
    prompt = rosprompts.render_review_panel(Path("."), args.role, roslang.current_target_journal(root), rel, "<your model id>")
    prompt += ("\n\nYou see only the blind files in this folder and cannot write files: your final answer IS the content of "
               "the review file. Skip the steps that run `rosctl`.")
    print(f"Running {args.brain} as {args.role} reviewer (fresh session, blind files only). This uses your {args.brain} plan.",
          flush=True)
    try:
        got = rosreview.run_review(root, args.role, args.brain, args.model, prompt, rossetup.find_tool)
    except ValueError as exc:
        print(f"BLOCKED: {exc}. Nothing was written.")
        return 1
    body = rosreview.REVIEWER_RE.sub("", got["text"], count=1).strip()
    rosio.atomic_write_text(root / rel, f"Reviewer: {got['model']}\n\n{body}\n")
    append_manifest(root, rosreview.EVENT, "review", file=rel, sha256=sha256_file(root / rel), brain=args.brain,
                    model=got["model"], session=got["session"], command=got["command"])
    log_ai_use(root, {"timestamp_utc": now_utc(), "tool": args.brain, "model": got["model"], "model_version": "",
                        "purpose": f"independent review ({args.role})", "prompt_ref": "core/prompts/review_panel.md",
                        "output_ref": rel})
    print(f"Wrote {rel}: model {got['model']}, session {got['session'] or 'not reported'}. Next: `rosctl check reviewers`.")
    return 0


def cmd_argument_map(args: argparse.Namespace) -> int:
    """Write the form of manuscript/ARGUMENT_MAP.md with the protocol's questions; never over a map that exists. [C144]"""
    root = find_root(Path.cwd())
    path = root / ARGUMENT_MAP
    if path.exists():
        print(f"{ARGUMENT_MAP} exists and was not changed:")
        rep = check_argument_map(root)
        rep.print()
        return 0 if rep.ok else 1
    core = protocol_core(root)
    if not rosmanu.map_ids(core):
        print("BLOCKED: protocol/PROTOCOL.md names no hypothesis (H1 ...): finish the protocol stage first")
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_write_text(path, rosmanu.map_form(core))
    print(f"wrote {ARGUMENT_MAP}: fill every <part>, then `rosctl check argument-map`. Write the paper after that.")
    return 0


def cmd_cold_reader(args: argparse.Namespace) -> int:
    """Title, abstract and the Introduction's last paragraph go to a reader who knows nothing else; the answer is kept
    with the digest of exactly that text. [C146]"""
    root = find_root(Path.cwd())
    main = main_manuscript(root)
    text, missing = rosmanu.cold_text(read_text(main) if main else "")
    if missing:
        print(f"BLOCKED: the paper has no {', '.join(missing)} yet")
        return 1
    prompt = rosmanu.COLD_PROMPT + text
    if not (args.brain or args.answer):
        rel = "review/COLD_READER_PACKET.md"
        rosio.atomic_write_text(root / rel, prompt)
        print(f"wrote {rel}: paste all of it into a NEW chat, or give it to a person who does not know the study. Save the "
              f"answer to a file, then: rosctl cold-reader --answer <file> --reader \"<model id or human: name>\"")
        return 0
    if args.answer:
        if args.brain or args.reader.strip().lower() in SELF_REVIEWERS or not read_text(Path(args.answer)).strip():
            print("REFUSED: --answer needs a file with the reader's words and --reader with who read it (a model id, or "
                  "'human: name'), and no --brain")
            return 1
        got = {"text": read_text(Path(args.answer)), "model": args.reader.strip(), "session": "", "command": "answer brought in"}
    else:
        print(f"Running {args.brain} as cold reader (fresh session, sees only this text). This uses your {args.brain} plan.", flush=True)
        try:
            got = rosreview.run_review(root, rosreview.COLD_READER, args.brain, args.model, prompt, rossetup.find_tool)
        except ValueError as exc:
            print(f"BLOCKED: {exc}. Nothing was written.")
            return 1
    rel = f"review/COLD_READER_v{latest_cold_read(root)[0] + 1}.md"
    body = rosreview.REVIEWER_RE.sub("", got["text"], count=1).strip()
    rosio.atomic_write_text(root / rel, f"Reviewer: {got['model']}\n\nRead only the title, the abstract and the last "
                                        f"paragraph of the Introduction.\n\n{body}\n")
    append_manifest(root, rosreview.EVENT, "review", file=rel, sha256=sha256_file(root / rel), brain=args.brain,
                    model=got["model"], session=got["session"], command=got["command"], text_sha256=rosmanu.cold_digest(text))
    if not rosreview.is_human(got["model"]):
        log_ai_use(root, {"timestamp_utc": now_utc(), "tool": args.brain or "chat", "model": got["model"], "model_version": "",
                          "purpose": "independent review (cold reader)", "prompt_ref": "rosctl cold-reader", "output_ref": rel})
    print(f"Wrote {rel}. Compare its answers with what you meant to say; where they differ, the text is unclear.")
    rep = check_cold_reader(root)
    rep.print()
    return 0 if rep.ok else 1


def cmd_log_ai(args: argparse.Namespace) -> int:
    root = find_root(Path.cwd())
    if not (args.tool.strip() and args.model.strip() and args.purpose.strip()):
        print("error: --tool, --model and --purpose must say something; an empty row records nothing")
        return 2
    log_ai_use(root, {"timestamp_utc": now_utc(), "tool": args.tool, "model": args.model, "model_version": args.model_version,
                        "purpose": args.purpose, "prompt_ref": args.prompt_ref, "output_ref": args.output_ref})
    print("AI usage logged.")
    return 0


def cmd_flowchart(args: argparse.Namespace) -> int:
    """Study flowchart (inputs -> design/controls -> analysis -> verification -> outputs) as a vector SVG, drawn
    through a logged `rosctl run` so it is a traceable output like every other figure. [C116]"""
    root = find_root(Path.cwd())
    root_res = root.resolve()
    spec_arg = args.spec or "manuscript/flowchart.json"
    spec_path = (root_res / spec_arg).resolve()
    if root_res not in spec_path.parents:
        print(f"BLOCKED: {spec_arg!r} must be inside the project")
        return 1
    spec_rel = spec_path.relative_to(root_res).as_posix()
    if not spec_path.is_file():
        spec_path.parent.mkdir(parents=True, exist_ok=True)
        rosio.atomic_write_text(spec_path, json.dumps(rosmanu.default_flow_spec(), indent=2) + "\n")
        print(f"wrote {spec_rel}: replace each <short label> with your study's own words (2-5 short items per lane), "
              f"then run `rosctl flowchart` again")
        return 1
    try:
        spec = rosmanu.load_flow_spec(spec_path)
    except (ValueError, KeyError, TypeError) as exc:
        print(f"BLOCKED: {exc}")
        return 1
    out_arg = args.out or "manuscript/figures/Figure_1_study_flowchart.svg"
    out_path = (root_res / out_arg).resolve()
    if root_res not in out_path.parents:
        print(f"BLOCKED: {out_arg!r} must be inside the project")
        return 1
    out_rel = out_path.relative_to(root_res).as_posix()
    if out_path.suffix.lower() != ".svg" or out_rel.startswith((".ros/", "data/raw/")):
        print(f"BLOCKED: flowchart output {out_rel!r} must be an .svg file outside .ros/ and data/raw/")
        return 1
    draw_cmd = [sys.executable, str(Path(rosmanu.__file__).resolve()), "draw", spec_rel, out_rel]
    if "width_mm" not in spec:
        try:
            prof = rosjournal.parse_profile(read_text(root / rosjournal.PROFILE))
            widths = rosjournal.parse_widths(prof.get("figure widths (mm)", "none"))
            if widths:
                draw_cmd.append(f"{max(widths):g}")
        except ValueError:
            pass
    code = cmd_run(argparse.Namespace(command=draw_cmd, note="study flowchart [C116]"))
    if code == 0:
        man_path = root / "ledgers/FIGURE_MANIFEST.csv"
        existing = read_csv(man_path)
        if not any(r.get("figure_file", "").strip() == out_rel for r in existing):
            lanes = [str(ln.get("label", "")).strip().lower() for ln in spec.get("lanes", []) if str(ln.get("label", "")).strip()]
            # a schematic has no data units or sample: say so, so the standalone-caption rules (C120) are met at once
            flow_cap = (f"Study flowchart (schematic, unitless) across {len(lanes)} lanes: "
                        f"{', '.join(lanes[:-1]) + ' and ' + lanes[-1] if len(lanes) > 1 else ''.join(lanes)}.")
            rosauto.append_row(
                man_path,
                ["figure_file", "script", "data_inputs", "message", "colorblind_safe", "dpi", "error_bars", "caption"],
                {"figure_file": out_rel, "script": spec_rel, "data_inputs": "protocol/PROTOCOL.md",
                 "message": "study flowchart generated by rosctl flowchart [C116]", "colorblind_safe": "yes",
                 "dpi": "vector", "error_bars": "none", "caption": flow_cap},
            )
        rel = out_rel[len("manuscript/"):] if out_rel.startswith("manuscript/") else out_rel
        cap = next((r.get("caption", "") for r in read_csv(man_path) if r.get("figure_file", "").strip() == out_rel), "")
        print(f"wrote {out_rel} (logged). Place it right before the Methods heading:\n![{cap}]({rel})")
    return code


def cmd_declare_ai(args: argparse.Namespace) -> int:
    """HUMAN ONLY, from human_review on: shows what the researcher needs to write the AI declaration. Writes nothing. [C117]"""
    root = find_root(Path.cwd())
    if _human_guard("AI agents: STOP here. The AI declaration is the researcher's own text; never write, draft or change it."):
        return 3
    if not declaration_open(root, load_state(root)):
        print("BLOCKED: the AI declaration comes in human_review (stage 10), after the review is approved. Until then the "
              "manuscript holds nothing about it, not even a heading.")
        return 1
    print("\n".join(f"- {x}" for x in ai_declaration_brief(root)))
    return 0


def cmd_brain(args: argparse.Namespace) -> int:
    """Brain checkpoint: status, resume with the same brain or switch to another, clear."""
    root = find_root(Path.cwd())
    cp = rosstudio.load_checkpoint(root)
    if args.action == "status":
        if not cp:
            print("no saved brain checkpoint for this project")
            return 0
        label = {"paused_quota": "Paused - Brain Quota Exhausted", "stopped_error": "Stopped - error",
                 "finished": "Finished", "running": "Running", "open_in_window": "Working in its own window"}
        print(f"{label.get(cp.get('status'), cp.get('status'))}: {cp.get('agent_name')} on stage {cp.get('stage')}")
        if cp.get("reason"):
            print(f"reason: {cp['reason']}")
        print("next: `rosctl brain resume` (same brain) or `rosctl brain resume --with claude|codex|opencode|antigravity`")
        return 0
    if args.action == "clear":
        rosstudio.clear_checkpoint(root)
        print("checkpoint cleared")
        return 0
    if not cp:
        print("BLOCKED: there is no saved checkpoint to resume from")
        return 1
    aid = args.with_ or cp.get("agent", "")
    agent = next((a for a in rosstudio.detect_agents(root) if a["id"] == aid), None)
    if agent is None:
        print(f"BLOCKED: unknown brain '{aid}' (antigravity, claude, codex, opencode)")
        return 1
    prompt = rosstudio.resume_prompt(cp, cp.get("task", ""))
    if args.print or not agent["can_background"]:
        print(prompt)
        if not agent["can_background"]:
            print(f"\n{agent['name']} cannot run headless here: open it on the project and paste the task above.")
        return 0
    full = {**next(a for a in rosstudio.AGENTS if a["id"] == aid), **agent}
    cp = rosstudio.save_checkpoint(root, {**cp, "agent": aid, "agent_name": agent["name"], "status": "running"})
    proc = subprocess.run(rosstudio.agent_background_argv(full, prompt, root), cwd=str(root), stdin=subprocess.DEVNULL,
                          env={**os.environ, **rosstudio.agent_env()},
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    print(proc.stdout)
    cp = rosstudio.finish_checkpoint(root, cp, proc.stdout.splitlines(), proc.returncode)
    print(f"brain status: {cp['status']}")
    return 0 if cp["status"] == "finished" else 1


def cmd_hash(args: argparse.Namespace) -> int:
    root = find_root(Path.cwd())
    w = csv.writer(sys.stdout, lineterminator="\n")
    for p in args.paths:
        path = Path(p).resolve()  # a folder gives ONE row: the folder hash that DATA_PROVENANCE needs
        if root.resolve() not in path.parents and path != root.resolve():
            print(f"error: {p} is outside the project ({root})", file=sys.stderr)
            return 2
        if not path.exists():
            print(f"error: {p} does not exist", file=sys.stderr)
            return 2
        w.writerow([path.relative_to(root.resolve()).as_posix(), rosauto.dataset_hash(path, sha256_file), rosauto.dataset_size(path)])
    return 0


def cmd_add_data(args: argparse.Namespace) -> int:
    """Your own or restricted data: copy into data/raw/<id>/, hash, provenance row, read-only. [C77]"""
    root = find_root(Path.cwd())
    start = time.time()
    try:
        row = rosauto.add_local_dataset(root, Path(args.src).expanduser().resolve(), args.id, args.origin, args.license,
                                        args.ethics, args.source, args.name, sha256_file)
        code = 0
    except (OSError, RuntimeError) as exc:
        print(f"ADD-DATA REFUSED: {exc}")
        row, code = None, 1
    log_run(root, f"rosctl add-data {Path(args.src).name} --id {args.id}", code, start, f"local data ({args.origin})")
    if row:
        print(f"saved {row['path']} ({row['size_bytes']} bytes, sha256 {row['sha256'][:12]}...), provenance row added, "
              f"files set read-only")
        if args.origin == "owner-collected" and words(read_text(root / "data/COLLECTION_PROTOCOL.md")) < 150:
            print("next: describe how the data were collected in data/COLLECTION_PROTOCOL.md (>= 150 words); the data stage needs it")
    return code


def cmd_human_review(args: argparse.Namespace) -> int:
    """Manage stage `human_review`: brief (EN+BN), multi-round analyse (diff+Hermes+gates), status, or TTY sign-off."""
    root = find_root(Path.cwd())
    state = load_state(root)
    if args.action == "brief":
        reset = bool(getattr(args, "reset_baseline", False))
        if reset and _human_guard("AI agents: STOP here; only the human researcher may run `--reset-baseline`.",
                                  prove="human-review brief --reset-baseline"):
            return 3
        brief = roshuman.write_brief(root, state, reset_baseline=reset)
        print(f"wrote {brief.relative_to(root)} (baseline: {roshuman.BASELINE_REL})")
        return 0
    if args.action == "analyse":
        relocate_claims(root, True)  # a sentence the researcher added moves the lines below it, not what they say
        res = roshuman.analyse_round(root, state, lambda r, s: stage_manuscript(r, s))
        print(f"Round {res['round']} analysed: {len(res['files_changed'])} file(s) changed "
              f"(+{res['lines_added']}/-{res['lines_removed']}), {res['lessons_recorded']} Hermes lesson(s) recorded, "
              f"gate={'PASS' if res['gate_ok'] else 'FAIL'} ({len(res['blockers'])} blockers, {len(res['warnings'])} warnings).")
        print(f"AI suggestions workspace (suggestions-only): {res['suggestions_file']}")
        return 0 if res["gate_ok"] else 1
    if args.action == "status":
        rounds = read_csv(root / roshuman.ROUNDS_REL)
        freeze = state.get("human_review_freeze")
        print(f"Brief: {'present' if (root / roshuman.BRIEF_REL).is_file() else 'missing'} ({roshuman.BRIEF_REL})")
        print(f"Rounds analysed: {len(rounds)} ({roshuman.ROUNDS_REL})")
        if freeze:
            print(f"Frozen manuscript sha256: {str(freeze.get('bundle_sha256', ''))[:16]} at {freeze.get('at', '')}")
        else:
            print("Not yet signed off. Run `rosctl approve human_review` or `rosctl human-review sign-off` in your terminal.")
        return 0
    # sign-off -> canonical human-only TTY approval path with exact phrase `I ACCEPT FINAL MANUSCRIPT`
    args.stage = "human_review"
    return cmd_approve(args)


def cmd_sync_captions(args: argparse.Namespace) -> int:
    """Render canonical captions from ledgers/FIGURE_MANIFEST.csv into manuscript ![caption](...) embeds. [C120]"""
    root = find_root(Path.cwd())
    changed, touched = sync_captions(root)
    if changed:
        print(f"synced {changed} figure caption(s) in: {', '.join(touched)}")
    else:
        print("all manuscript figure captions already match ledgers/FIGURE_MANIFEST.csv")
    return 0


def _blind_review_preview(root: Path) -> Report:
    """A journal that is not double-blind needs none of this: show what would have to go, without failing the paper."""
    rep = check_blind_review(root, force=True)
    if not rep.blockers or roslatex.is_double_blind(root):
        return rep
    out = Report(rep.title)
    out.warn("this journal is not double-blind, so nothing has to change. For a double-blind journal these would have to go:")
    for b in rep.blockers:
        out.warn(b)
    return out


def check_journal(root: Path) -> Report:
    """The profile and, once somebody has begun to write, the manuscript against it."""
    rep = check_journal_profile(root)
    blank = read_text(FRAMEWORK_ROOT / "templates/project/manuscript/manuscript.md")
    if read_text(root / "manuscript/manuscript.md") == blank:
        rep.warn("the manuscript is still the empty template: its sections, words and keywords are checked once it is written [C73]")
        return rep
    return _merge(rep, check_journal_conformance(root))


CHECKS: Dict[str, Callable[[Path], Report]] = {
    "numbers": check_numbers, "citations": check_citations, "recompute": check_recompute,
    "review": check_review, "manuscript": check_manuscript_structure, "stats": check_stats,
    "splits": check_splits, "refs": lambda root: _merge(check_bib(root), check_seals(root, read_manifest(root)[0])),
    "language": lambda root: _merge(check_language(root), check_academic_language(root, load_state(root))),
    "code": check_code,
    "schema": check_schema, "outputs": check_outputs, "environment": check_environment, "ai-log": check_ai_log,
    "ai-declaration": check_ai_declaration, "attribution": check_attribution,
    "cleaning": check_cleaning_log, "quotes": check_participant_quotes, "metric-split": check_metric_split,
    "reviewers": check_reviewer_diversity, "permissions": check_claude_settings,
    "execution": lambda root: check_execution(root, load_state(root)),
    "journal": check_journal, "style": check_style,
    "readability": check_readability, "figure-text": check_figure_text,
    "captions": check_captions, "figure-consistency": lambda root: check_figure_consistency(root, supplement_key(root)),
    "stats-rigor": lambda root: check_stats_rigor(root, strict_ci=True),
    "cleaning-truth": check_cleaning_truth, "ledger-integrity": check_ledger_integrity,
    "ref-completeness": lambda root: check_reference_completeness(root, strict_unused_bib=False),
    # the project's current stage, not always "manuscript", so stage-scoped lessons are checked where they apply
    "hermes-rules": lambda root: check_hermes_rules(
        root, stage=(lambda st: "manuscript" if st == "DONE" else st)(current_stage(load_state(root)))),
    "human-review-lock": lambda root: check_human_review_lock(root, load_state(root)),
    "latex-submission": check_latex_submission,
    "context": lambda root: check_context_summary(root, current_stage(load_state(root)) if current_stage(load_state(root)) in STAGES else STAGES[-1], require_if_no_manifest=True),
    "scope-creep": check_scope_creep,
    "analysis-hygiene": check_analysis_hygiene,
    "output-hygiene": check_output_hygiene,
    "academic-language": lambda root: check_academic_language(root, load_state(root)),
    "writing-profile": lambda root: check_writing_profile(root, load_state(root)),
    "screening": check_screening,
    "stats-math": check_stats_math,
    "blind-review": _blind_review_preview,
    "quick-leak": check_quick_leak,
    "extracted-figures": check_extracted_figures,
    "graph-sync": check_graph_sync,
    "eval-integrity": check_eval_integrity,
    "argument-map": check_argument_map, "abstract": check_abstract, "cold-reader": check_cold_reader,
    "bridge": check_bridge,
}


def _merge(first: Report, second: Report) -> Report:
    first.extend(second)
    return first


def cmd_check(args: argparse.Namespace) -> int:
    root = find_root(Path.cwd())
    rep = CHECKS[args.what](root)
    if getattr(args, "json", False):
        emit_json({"command": "check", "check": args.what, "report": report_dict(rep)})
    else:
        rep.print()
    return 0 if rep.ok else 1


def cmd_verify_refs(args: argparse.Namespace) -> int:
    """Network step: resolve every refs.bib entry against registries and write the ledger."""
    root = find_root(Path.cwd())
    entries = parse_bib(root / "refs/refs.bib")
    if not entries:
        print("refs/refs.bib has no entries")
        return 1
    print(f"checking {len(entries)} references with the registries, about 5 seconds each ...", flush=True)
    rows = rosrefs.verify_bib(entries)
    kept = rosrefs.keep_known(sealed_rows(root, rosrefs.LEDGER.as_posix()), rows, ("citekey", "doi", "url"))
    with sealed(root, rosrefs.LEDGER.as_posix(), rewrite=True):
        path = rosrefs.write_ledger(root, kept)
    bad = [r for r in rows if r["status"] not in rosrefs.OK_STATUSES | rosrefs.WEAK_OK_STATUSES]
    for r in rows:
        print(f"  {r['status']:<22} {r['citekey']:<28} sim={r['title_similarity'] or '-':<6} {r['registered_title'][:60]}")
    print(f"wrote {path.relative_to(root)}: {len(rows) - len(bad)}/{len(rows)} verified{_no_answer(rows, kept)}")
    return 1 if bad else 0


def cmd_doctor(args: argparse.Namespace) -> int:
    print(f"rosctl {VERSION}  python {sys.version.split()[0]}  framework {FRAMEWORK_ROOT}")
    ok = sys.version_info >= (3, 9)
    for r in rossetup.load_tools(FRAMEWORK_ROOT):  # same registry as `rosctl setup`
        if not r["check"]:
            continue
        found, required = rossetup.find_tool(r["check"]), r["group"] == "core"
        tag = "ok" if found else ("MISSING (required)" if required else "missing (optional)")
        print(f"  {r['check']:<20} {tag:<20} {found or r['purpose']}")
        ok = ok and (bool(found) or not required)
    if Path.home() / ".gemini" in FRAMEWORK_ROOT.parents:
        print("  This copy lies inside ~/.gemini, which Antigravity closes to the commands it runs: it asks you for permission each "
              "time. A copy outside that folder avoids this.")
    print("Install what is missing: `rosctl setup --install` (Studio: Settings > Tools). Full plan with sizes, cost and "
          "login: `rosctl setup`.")
    return 0 if ok else 1


def cmd_selftest(args: argparse.Namespace) -> int:
    """Every piece of evidence for this copy of the OS again: 0 only when all of it still holds."""
    if not (FRAMEWORK_ROOT / "tests").is_dir():
        print(f"error: {FRAMEWORK_ROOT} holds no tests/ folder, so there is nothing to run")
        return 2
    print("Running every test in throwaway projects; your projects, key and settings are not touched. About 3-5 minutes.")
    rows = rosselftest.run_all(FRAMEWORK_ROOT, lambda line: print(line, flush=True))
    bad = [r for r in rows if r["failed"]]
    print(f"{sum(r['tests'] for r in rows)} tests in {len(rows)} files, {sum(r['skipped'] for r in rows)} skipped: "
          + ("all passed" if not bad else "FAILED in " + ", ".join(r["module"] for r in bad)))
    if args.live:
        print("Services on the internet, one question each (a silent one is not a fault of this program):")
        rosselftest.ask_services(lambda line: print(line, flush=True))
    print("Not covered here: your own decisions, the AI assistants, Zotero, and how a paper reads.")
    return 1 if bad else 0


def _setup_plan(tools: List[Dict[str, str]], absent: List[Dict[str, str]]) -> None:
    print("Tools (size in MB; how the size is known; cost; login):")
    for r in tools:
        status = "missing" if r in absent else ("service" if not r["check"] else "ok")
        size = f"{r['size_mb']} MB" if r["size_mb"] else "size ?"
        print(f"  {status:<8} {r['id']:<15} {r['group']:<10} {':'.join(rossetup.install_routes(r)[0]):<40} {size:<8} ({r['size_basis']}) "
              f"cost={r['cost']} login={r['login']}")
    owner = rossetup.needs_owner(tools)
    print(f"Needs an account, a key or money: you set these up yourself ({len(owner)}):")
    for r in owner:
        print(f"  - {r['id']}: {r['login']}, {r['cost']}. {r['purpose']} -> {rossetup.manual_step(r) or rossetup.install_routes(r)[0][1]}")


def _setup_confirmed(args: argparse.Namespace, todo: List[Dict[str, str]]) -> bool:
    if args.yes:
        return True
    if not sys.stdin.isatty():
        print("REFUSED: installing needs the owner's permission. AI agents: show this plan to the owner and run "
              "`rosctl setup --install --yes` only after they agree.")
        return False
    names = ", ".join(r["id"] for r in todo)
    return input(f"Install {names}? Type 'install' to proceed: ").strip().lower() == "install"


def cmd_setup(args: argparse.Namespace) -> int:
    """Preflight, the tool plan, one permission, install (uv tools isolated), lock and verify. [C98]"""
    if args.discipline and args.discipline not in load_disciplines(FRAMEWORK_ROOT):
        print(f"error: unknown discipline '{args.discipline}'. `rosctl domain list` shows all.")
        return 2
    which, run = rossetup.find_tool, rossetup.run_cmd
    pre = rossetup.preflight(which, run)
    print(f"Preflight: {pre['os']}; Python {pre['python']}{'' if pre['python_ok'] else ' (need >= 3.9)'}; "
          f"RAM {pre['ram_gb'] or '?'} GB; free disk {pre['disk_free_gb']} GB; "
          f"Homebrew {'yes' if pre['brew'] else 'no'}; uv {'yes' if pre['uv'] else 'no'}")
    if pre["disk_free_gb"] < rossetup.MIN_FREE_GB:
        print(f"  warning: less than {rossetup.MIN_FREE_GB} GB free; datasets, PDFs and environments need room")
    tools = rossetup.select_tools(rossetup.load_tools(FRAMEWORK_ROOT), args.discipline or "", args.include_large)
    absent = rossetup.missing(tools, which)
    _setup_plan(tools, absent)
    todo = absent  # services have no check, so they are never "missing"
    known = sum(int(r["size_mb"]) for r in todo if r["size_mb"])
    print(f"To install: {len(todo)} tool(s), {known} MB known" + (" plus sizes not known in advance" if any(
        not r["size_mb"] for r in todo) else "") + ".")
    if args.install:
        if todo and not _setup_confirmed(args, todo):
            print("Nothing was installed.")
            return 3
        rossetup.install_tools(todo, FRAMEWORK_ROOT, which, run, lambda line: print(line, flush=True))
    elif not args.verify:
        print("Nothing was installed. Install with `rosctl setup --install`; check with `rosctl setup --verify`.")
        return 0 if not [r for r in absent if r["group"] == "core"] else 1
    return _setup_verify(tools, args.install, which, run)


def _setup_verify(tools: List[Dict[str, str]], write: bool, which, run) -> int:
    results = rossetup.verify_tools(tools, which, run)
    for res in results:
        if res["ok"]:
            res["size_mb"] = rossetup.installed_size_mb(next(r for r in tools if r["id"] == res["id"]), run)
        print(f"  verify {res['id']:<15} {'OK  ' if res['ok'] else 'FAIL' if res['path'] else '--  '} {res['version']}  {res['path']}")
    lock_dir = rossetup.data_dir()
    for msg in rossetup.lock_drift(rossetup.read_lock(lock_dir), results):
        print(f"  changed since lock: {msg}")
    if write:
        print(f"Locked {sum(r['ok'] for r in results)} tool(s) in {rossetup.write_lock(lock_dir, results, rossetup.preflight(which, run))}")
    failed_core = [r["id"] for r in results if r["group"] == "core" and not r["ok"]]
    todo = [r for r in tools if r["id"] in {x["id"] for x in results if not x["ok"]}]
    print(f"RESULT: {len(results) - len(todo)} of {len(results)} tools work." + (" Still to do:" if todo else " Nothing left to do."))
    for r in todo:
        step = rossetup.manual_step(r)
        print(f"  {r['id']} ({'needed' if r['group'] == 'core' else 'optional'}: {r['purpose']})" + (f" -> {step}" if step else ""))
    if failed_core:
        print(f"BLOCKED: core tool(s) not working: {', '.join(failed_core)}")
    return 1 if failed_core else 0


def cmd_report(args: argparse.Namespace) -> int:
    """Final report: passed, failed, unverified and human action, with the final audit and every override. [C99]"""
    root = find_root(Path.cwd())
    state = load_state(root)
    text, failed = final_report_text(root, state, current_stage(state), stale_stages(root, state))
    path = root / FINAL_REPORT
    path.parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_write_text(path, text)
    counts = re.findall(r"^## (.+) \((\d+)\)$", text, re.M)
    print(f"wrote {FINAL_REPORT}: " + ", ".join(f"{n} {t.lower()}" for t, n in counts))
    return 1 if failed else 0


def cmd_render(args: argparse.Namespace) -> int:
    """DOCX -> PDF -> page images; a compliance matrix and a check of every page in submission/RENDER_REPORT.md. [C94]"""
    root = find_root(Path.cwd())
    missing = rosrender.missing_tools()
    if missing:
        print(f"BLOCKED: {', '.join(missing)} not found (part of poppler). Run `rosctl setup --install` "
              "(Studio: Settings > Installed tools)")
        return 2
    out_dir = root / "submission/out"
    out_dir.mkdir(parents=True, exist_ok=True)
    if args.pdf:
        pdf = Path(args.pdf).expanduser().resolve()
        if not pdf.is_file():
            print(f"no such PDF: {args.pdf}")
            return 1
        if not pdf.is_relative_to(root.resolve()):  # keep the rendered file inside the project so the gate can re-hash it
            pdf = Path(shutil.copy2(pdf, out_dir / "manuscript_from_word.pdf"))
    elif roslatex.detect_submission_format(root)[0] == "latex":
        # LaTeX-first journal: check the PDF that `export-latex --compile` built; never let LibreOffice overwrite it
        pdf, tex = out_dir / "manuscript.pdf", out_dir / "manuscript.tex"
        if not tex.is_file() or not pdf.is_file() or pdf.stat().st_mtime < tex.stat().st_mtime:
            print("LaTeX-first journal: run `rosctl export-latex --compile` first (it builds submission/out/manuscript.pdf "
                  "from the current manuscript), then `rosctl render`")
            return 1
    else:
        docx = out_dir / "manuscript.docx"
        if not docx.is_file():
            print("no submission/out/manuscript.docx: run `rosctl export-docx` first")
            return 1
        office = rosrender.soffice()
        if not office:
            print(f"BLOCKED: {rosrender.INSTALL_HINT}")
            return 2
        try:
            pdf = rosrender.docx_to_pdf(office, docx, out_dir)
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
            print(f"BLOCKED: {exc}")
            return 1
    try:
        pages, text = rosrender.analyse(pdf, out_dir / "pages")
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"render failed: {exc}")
        return 1
    failed, flagged = write_render_report(root, pdf, pages, text)
    print(f"wrote {RENDER_REPORT}: {len(pages)} page(s) checked, {flagged} flagged; {failed} requirement(s) failing; "
          f"previews in submission/out/pages/")
    for pg in pages:
        if pg["issues"]:
            print(f"  page {pg['page']}: {'; '.join(pg['issues'])}")
    return 0 if not failed and not flagged else 1


def _csl_file(root: Path) -> Optional[Path]:
    """submission/style.csl, downloaded once from the official CSL repository when the profile names a style."""
    path = root / "submission/style.csl"
    if path.is_file():
        return path
    name = rosjournal.csl_name(read_text(root / rosjournal.PROFILE))
    if not name:
        return None
    get = _fetch_bytes(2)
    try:
        try:
            data = get(rosjournal.CSL_URL.format(name))
        except OSError:  # most journals are "dependent" styles, kept in their own folder and pointing to a parent
            data = get(rosjournal.CSL_URL.format(f"dependent/{name}"))
        if rosjournal.csl_parent(data):
            data = get(rosjournal.CSL_URL.format(rosjournal.csl_parent(data)))
    except (OSError, RuntimeError) as exc:
        print(f"warning: CSL style '{name}' not downloaded ({exc}); using pandoc's default citation style")
        return None
    if not rosjournal.valid_csl(data):
        print(f"warning: '{name}' is not a CSL style; using pandoc's default citation style")
        return None
    rosio.atomic_write_bytes(path, data)
    return path


def _word_pictures(root: Path, text: str) -> Tuple[str, Path]:
    """Word shows an empty frame for a .pdf picture: give it a 300 dpi .png of the same figure. Returns (text, temp folder)."""
    tmp = Path(tempfile.mkdtemp(prefix="ros-word-"))
    tool = shutil.which("pdftoppm")

    def png(m: "re.Match[str]") -> str:
        src = next((p for p in (root / "manuscript" / m.group(2), root / m.group(2)) if p.is_file()), None)
        if src is None or src.suffix.lower() != ".pdf" or root.resolve() not in src.resolve().parents:
            return m.group(0)
        out = tmp / src.stem
        if not tool or subprocess.run([tool, "-singlefile", "-r", "300", "-png", str(src), str(out)],
                                      capture_output=True, timeout=120).returncode != 0:
            print(f"warning: {m.group(2)} will be an empty frame in Word: install poppler (`rosctl setup`) and export again")
            return m.group(0)
        return f"![{m.group(1)}]({out.as_posix()}.png"
    return rosjournal.CAPTIONED_IMAGE_RE.sub(png, text), tmp


def cmd_export_docx(args: argparse.Namespace) -> int:
    """Word file for the owner, supervisor or journal, built only from the checked Markdown. [C76, E128]"""
    root = find_root(Path.cwd())
    pandoc = shutil.which("pandoc")
    if not pandoc:
        print("pandoc is required: brew install pandoc  (or https://pandoc.org/installing.html)")
        return 2
    files = manuscript_files(root)
    if not files:
        print("no manuscript/*.md to export")
        return 1
    supp = set(supplement_files(root))
    main_files = [p for p in files if p not in supp]
    export_files = main_files or files  # keep supplementary/appendix files separate from manuscript.docx [C118]
    state = load_state(root)
    with gate_memo():  # the final audit reuses the gate's checks
        rep = run_stage_checks(root, state, "manuscript")
        audit = [(name, r) for name, r in final_audit(root, state) if not r.ok] if rep.ok or args.draft else []
    if not rep.ok and not args.draft:
        rep.print()
        print(f"refusing to export: the manuscript gate has {len(rep.blockers)} blocker(s). Fix them, or use --draft for a "
              "marked review copy.")
        return 1
    if audit and not args.draft:  # the final Word file needs the methodology ... reviewer audit too [C99]
        for name, r in audit:
            for b in r.blockers:
                print(f"  final audit {name}: {b}")
        print(f"refusing to export: the final audit fails on {', '.join(n for n, _ in audit)}. Fix them (`rosctl report` "
              "lists everything), or use --draft for a marked review copy.")
        return 1
    draft_reasons = []
    if not rep.ok:
        draft_reasons.append(f"the manuscript gate reports {len(rep.blockers)} blocker(s)")
    if audit:
        draft_reasons.append(f"the final audit fails on {', '.join(n for n, _ in audit)}")
    if args.draft and not draft_reasons:
        draft_reasons.append("exported with --draft")
    banner = f"DRAFT: {'; '.join(draft_reasons)}; not for submission." if draft_reasons else ""
    out_dir = root / "submission/out"
    out_dir.mkdir(parents=True, exist_ok=True)
    src = out_dir / "_export.md"
    text, pictures = _word_pictures(root, rosjournal.export_markdown("\n\n".join(read_text(p) for p in export_files),
                                                                     args.with_sources, banner))
    rosio.atomic_write_text(src, text)
    out = out_dir / ("manuscript_DRAFT.docx" if banner else "manuscript.docx")
    bib = root / "refs/refs.bib"
    csl = _csl_file(root)
    ref_doc = root / "submission/reference.docx"
    cmd = rosjournal.pandoc_command(pandoc, str(src), str(out), str(bib) if bib.is_file() else None,
                                    str(csl) if csl else None, str(ref_doc) if ref_doc.is_file() else None,
                                    os.pathsep.join([str(root / "manuscript"), str(root)]))
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    src.unlink()
    shutil.rmtree(pictures, ignore_errors=True)
    if proc.returncode != 0:
        print(f"pandoc failed ({proc.returncode}):\n{proc.stderr.strip()}")
        return 1
    for line in proc.stderr.strip().splitlines():
        print(f"pandoc: {line}")
    want_ln = roslatex.journal_wants_line_numbers(root)
    if not roslatex.polish_docx(out, line_numbers=want_ln, blind=roslatex.is_double_blind(root),
                                times=not ref_doc.is_file()):
        print(f"warning: {out.relative_to(root)} could not be polished (unreadable word/document.xml); it is pandoc's "
              "raw output: open it in Word and check layout and document properties before upload")
    print(f"wrote {out.relative_to(root)}  sha256 {sha256_file(out)[:16]}  ({'DRAFT' if banner else 'manuscript gate passed'})")
    print(f"citation style: {csl.name if csl else 'pandoc default (no submission/style.csl)'}; "
          f"template: {'submission/reference.docx' if ref_doc.is_file() else 'pandoc default'}; "
          f"font: {'from the template' if ref_doc.is_file() else 'Times New Roman'}; "
          f"line numbers: {'on' if want_ln else 'off'}")
    return 0


def cmd_template(args: argparse.Namespace) -> int:
    """Official publisher LaTeX template registry: list, fetch (from official archive/cache), or verify SHA-256. [C127]"""
    if args.action == "list":
        for tid, meta in sorted(roslatex.TEMPLATE_CATALOG.items()):
            print(f"  {tid:<12} {meta['publisher']:<18} class={meta['doc_class']:<14} {meta['source_url']}")
        return 0
    root = find_root(Path.cwd())
    if args.action == "verify":
        rep = roslatex.verify_template_source(root)
        rep.print()
        return 0 if rep.ok else 1
    if not args.template_id:
        print(f"error: `rosctl template fetch` needs a template id ({', '.join(sorted(roslatex.TEMPLATE_CATALOG))})")
        return 2
    from_p = Path(args.from_path).expanduser().resolve() if args.from_path else None
    try:
        rows = roslatex.install_template(
            root, args.template_id, from_path=from_p, source_url=args.url or "", version=args.version or "",
        )
    except (ValueError, FileNotFoundError) as exc:
        print(f"error: {exc}")
        return 2
    print(f"installed {len(rows)} official template file(s) into submission/template/ and recorded {roslatex.TEMPLATE_SOURCE_REL}")
    return 0


def cmd_export_latex(args: argparse.Namespace) -> int:
    """Export checked main Markdown manuscript to official-template, Aries-EM-compliant LaTeX (+ optional compile). [C127]"""
    root = find_root(Path.cwd())
    state = load_state(root)
    with gate_memo():  # the final audit reuses the gate's checks
        rep = run_stage_checks(root, state, "manuscript")
        audit = [(name, r) for name, r in final_audit(root, state) if not r.ok] if rep.ok or args.draft else []
    if (not rep.ok) and (not args.draft):
        rep.print()
        print(f"refusing to export LaTeX: manuscript gate has {len(rep.blockers)} blocker(s). Fix them or pass --draft.")
        return 1
    if audit and (not args.draft):
        for name, r in audit:
            for b in r.blockers:
                print(f"  final audit {name}: {b}")
        print(f"refusing to export LaTeX: the final audit fails on {', '.join(n for n, _ in audit)}. Fix them or pass --draft.")
        return 1
    try:
        info = roslatex.export_latex(
            root, template_id=args.template or "", exclude_files=supplement_files(root), draft=bool(args.draft)
        )
    except ValueError as exc:
        print(f"error: {exc}")
        return 2
    if info["template_id"] == "article":
        print("No official template is known for this publisher, so this is plain LaTeX. If the journal has its own class, "
              "download it from the journal's page, then: rosctl template fetch <short-name> --url <page> --from <archive>")
    if info["template_id"] in {"elsarticle", "article"}:
        print("text font: Times (tell the researcher; to change it edit \\rmdefault in the exported .tex)")
    print(f"wrote {info['tex']} (template={info['template_id']}, bib_entries={info['bib_entries']}, "
          f"figures={len(info['figures'])}, upload_order={info['upload_order']})")
    em_rep = roslatex.check_em_compliance(root / "submission/out")
    if not em_rep.ok:
        em_rep.print()
        return 1
    if args.compile:
        code, log_rep, _ = roslatex.compile_latex(root / info["tex"])
        log_rep.print()
        return code
    return 0


def cmd_build_pack(args: argparse.Namespace) -> int:
    """Assemble the complete flat submission pack under submission/out/pack/ (NEVER submits). [C127]"""
    root = find_root(Path.cwd())
    info = roslatex.build_submission_pack(root)
    print(f"built {info['pack_dir']}/ ({len(info['files'])} files, format={info['format']}: {info['note']})")
    pack = root / info["pack_dir"]
    if (pack / "manuscript.tex").is_file():  # build it from the packed files alone, as the journal does
        rep = roslatex.check_em_compliance(pack, allow_render_pages=False)
        with tempfile.TemporaryDirectory() as td:
            shutil.copytree(pack, Path(td) / "pack")
            (Path(td) / "pack/manuscript.pdf").unlink(missing_ok=True)
            code, log_rep, _ = roslatex.compile_latex(Path(td) / "pack/manuscript.tex")
        rep.extend(log_rep)
        rep.print()
        if not rep.ok:
            return code or 1
    print("Remember: Q1 Research OS never submits. Review submission/out/HUMAN_SUBMISSION_PLAYBOOK.md and upload yourself.")
    return 0


# --------------------------------------------------------------------------- the three local apps (bin/rosapps.py)

def _run_rows(root: Path, limit: int = 200) -> List[Dict[str, str]]:
    rows = read_csv(root / "ledgers/RUN_LOG.csv")
    return [{k: (v or "")[:300] for k, v in r.items() if k} for r in rows[-limit:]][::-1]


def studio_routes(root: Optional[Path], **kw) -> Dict[Tuple[str, str], Callable]:
    """The Studio's API (bin/rosstudio.py). Nothing here approves, freezes or submits: owner-only decisions open a
    separate terminal window where the owner types them, so `approval_refusal` still decides."""
    return rosstudio.Studio(sys.modules[__name__], root, **kw).routes()


def cmd_studio(args: argparse.Namespace) -> int:
    root: Optional[Path] = None
    if args.project:
        root = Path(args.project).expanduser().resolve()
        if not rosstudio.is_project(root):
            print(f"error: {root} is not a project (no .ros/state.json)")
            return 2
    else:
        try:
            root = find_root(Path.cwd())
        except SystemExit:
            last = Path(rosstudio.load_prefs().get("last", "") or "/nonexistent")
            root = last if rosstudio.is_project(last) else None  # no project: the Studio opens on the Projects page
    if args.shortcut:
        print(f"Desktop shortcut written: {rosstudio.make_shortcut()}")
        return 0
    return rosapps.serve(rosapps.AppServer(args.port, "studio", studio_routes(root)), not args.no_browser)


def maintainer_routes(inbox: Path) -> Dict[Tuple[str, str], Callable]:
    def clusters(q, b):
        return 200, {"inbox": str(inbox), "clusters": rosapps.clusters(rosapps.load_bundles(inbox), rosapps.read_triage(inbox))}

    def stub(q, b):
        sig = (q.get("sig") or [""])[0]
        for c in rosapps.clusters(rosapps.load_bundles(inbox)):
            if c["signature"] == sig:
                return 200, {"stub": rosapps.test_stub(c)}
        raise ValueError("no such cluster")

    def triage(q, b):
        rosapps.write_triage(inbox, str(b.get("signature", "")), str(b.get("status", "")), str(b.get("note", "")))
        return 200, {"ok": True}

    return {("GET", "/api/clusters"): clusters, ("GET", "/api/stub"): stub, ("POST", "/api/triage"): triage}


def cmd_maintainer(args: argparse.Namespace) -> int:
    inbox = Path(args.inbox).expanduser() if args.inbox else rosapps.hermes_dir() / "outbox"
    inbox.mkdir(parents=True, exist_ok=True)
    return rosapps.serve(rosapps.AppServer(args.port, "maintainer", maintainer_routes(inbox)), not args.no_browser)


def hermes_routes() -> Dict[Tuple[str, str], Callable]:
    """Describe a problem in your own words, see the scrubbed bundle, save it to the local outbox."""
    def state(q, b):
        bundles = []
        for p in rosapps.outbox()[-50:]:
            try:
                bundles.append(json.loads(p.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
        return 200, {"enabled": rosapps.hermes_enabled(), "outbox": str(rosapps.hermes_dir() / "outbox"),
                     "bundles": bundles[::-1]}

    def build(b):
        return rosapps.make_bundle(version=VERSION, command=str(b.get("command", ""))[:300],
                                   message=str(b.get("message", ""))[:4000])

    def preview(q, b):
        bundle = build(b)
        return 200, {"bundle": bundle, "bytes": rosapps.bundle_bytes(bundle)}

    def save(q, b):
        bundle = build(b)
        if bundle["id"] != b.get("id"):
            raise ValueError("the text changed after the preview; preview again")
        return 200, {"saved": str(rosapps.save_bundle(bundle))}

    def learning_state(q, b):
        store = roshermes.load_rules_store()
        return 200, {
            "lessons_dir": str(roshermes.lessons_dir()),
            "lessons": roshermes.load_lessons()[-100:][::-1],
            "proposals": list(roshermes.load_proposals().values()),
            "active_rules": roshermes.signed_rules()[0],
            "rule_set_version": store.get("version", 0),
        }

    def learn(q, b):
        min_r = max(1, int(b.get("min_repeats", 2) or 2))
        lesson = roshermes.record_lesson(
            guidance=str(b.get("guidance", "")),
            before=str(b.get("before", "")),
            after=str(b.get("after", "")),
            stage=str(b.get("stage", "*")),
            file_rel=str(b.get("file", "")),
            category=str(b.get("category", "")),
            discipline=str(b.get("discipline", "*")),
            journal=str(b.get("journal", "*")),
            project=str(b.get("project", "*") or "*"),
            source=str(b.get("source", "") or b.get("file", "")),
            pattern=str(b.get("pattern", "")),
            kind=str(b.get("kind", "lint") or "lint"),
        )
        proposals = roshermes.propose_rules(min_repeats=min_r)
        return 200, {"lesson": lesson, "proposals": proposals}

    def propose(q, b):
        min_r = max(1, int(b.get("min_repeats", 2) or 2))
        return 200, {"proposals": roshermes.propose_rules(min_repeats=min_r)}

    return {
        ("GET", "/api/state"): state, ("POST", "/api/preview"): preview, ("POST", "/api/save"): save,
        ("GET", "/api/learning"): learning_state, ("POST", "/api/learn"): learn,
        ("POST", "/api/propose"): propose,
    }


def cmd_hermes(args: argparse.Namespace) -> int:
    """Opt-in friction outbox + always-on local learning store. Nothing leaves this computer."""
    if args.action == "enable":
        print(f"Hermes is on ({rosapps.set_hermes(True)}). Bundles are scrubbed, previewed and kept in the local outbox; "
              f"nothing is sent anywhere.")
        return 0
    if args.action == "disable":
        rosapps.set_hermes(False)
        print("Hermes is off.")
        return 0
    if args.action == "status":
        rules_n = len(roshermes.load_rules_store().get("rules", {}))
        lessons_n = len(roshermes.load_lessons())
        print(f"Hermes: {'on' if rosapps.hermes_enabled() else 'off'}; outbox {rosapps.hermes_dir() / 'outbox'} "
              f"({len(rosapps.outbox())} bundles); local learning: {lessons_n} lessons, {rules_n} active rules "
              f"({roshermes.lessons_dir()})")
        return 0
    if args.action == "ui":
        return rosapps.serve(rosapps.AppServer(args.port, "hermes", hermes_routes()), not args.no_browser)
    if args.action == "list":
        bundles = rosapps.outbox()
        print("\n".join(str(p) for p in bundles) or "The outbox is empty.")
        return 0
    if args.action == "lessons":
        items = roshermes.load_lessons()
        for it in items:
            print(f"{it['id']} [{it['category']}/{it['stage']}] {it['guidance']}")
        print(f"{len(items)} local lesson(s) in {roshermes.lessons_dir()}")
        return 0
    if args.action == "learn":
        proj_scope = args.project or "*"
        if proj_scope == "auto":
            proj_scope = roshermes.project_slug(find_root(Path.cwd()))
        try:
            lesson = roshermes.record_lesson(
                guidance=args.guidance or args.message or "",
                before=args.before or "",
                after=args.after or "",
                stage=args.stage or "*",
                file_rel=args.file or "",
                category=args.category or "",
                discipline=args.discipline or "*",
                journal=args.journal or "*",
                project=proj_scope,
                source=args.file or "",
                pattern=args.pattern or "",
                kind=args.kind or "lint",
            )
            props = roshermes.propose_rules(min_repeats=args.min_repeats)
        except ValueError as exc:
            print(f"REFUSED: {exc}")
            return 2
        pending = [p for p in props if p.get("status") == "pending"]
        print(f"recorded local lesson {lesson['id']} (category={lesson['category']}, sig={lesson['signature']}, project={lesson['project']}); "
              f"{len(pending)} pending proposal(s)")
        return 0
    if args.action == "proposals":
        props = roshermes.propose_rules(min_repeats=args.min_repeats)
        for p in props:
            src = f", source={p['source']}" if p.get("source") else ""
            proj = f", project={p['project']}" if p.get("project") and p.get("project") != "*" else ""
            print(f"{p['id']} v{p['version']} [{p['status']}] ({p['kind']}/{p['category']}, stage={p.get('stage','*')}, "
                  f"repeats={p['repeat_count']}{proj}{src}) {p['guidance']}")
        print(f"{len(props)} proposal(s) total")
        return 0
    if args.action in {"accept-rule", "reject-rule", "rollback-rule"}:
        if _human_guard(f"AI agents: STOP here; only the human researcher may run `rosctl hermes {args.action}`.",
                        prove="" if args.action == "accept-rule" else f"hermes {args.action} {args.rule_id or args.id or ''}"):
            return 3
        rid = (args.rule_id or args.id or "").strip()
        if not rid:
            print(f"error: `rosctl hermes {args.action}` requires --rule-id <HLR-...>")
            return 2
        try:
            if args.action == "accept-rule":
                res = roshermes.accept_rule(rid, note=args.note or "")
            elif args.action == "reject-rule":
                res = roshermes.reject_rule(rid, reason=args.note or "")
            else:
                res = roshermes.rollback_rule(rid, reason=args.note or "")
        except ValueError as exc:
            print(f"error: {exc}")
            return 2
        print(f"{args.action}: {res['id']} -> {res['status']}")
        return 0
    if args.action == "pin-rules":
        if _human_guard("AI agents: STOP here; only the human researcher may pin project Hermes rules."):
            return 3
        root = find_root(Path.cwd())
        p = roshermes.pin_project_rules(root)
        print(f"pinned active Hermes rules to {p.relative_to(root)}")
        return 0
    if args.message:
        bundles = [rosapps.make_bundle(version=VERSION, command=args.command or "", message=args.message)]
    else:
        bundles = rosapps.bundle_from_blocked(load_state(find_root(Path.cwd())), VERSION)
    if not bundles:
        print("Nothing to capture: the project is not blocked. Use --message \"what went wrong\".")
        return int(args.action == "save")  # nothing was saved
    if args.action == "preview":
        for b in bundles:
            print(rosapps.bundle_bytes(b))
        print(f"\n{len(bundles)} bundle(s). This is everything that would be kept. Save one with "
              f"`rosctl hermes save --id <id>`.")
        return 0
    chosen = [b for b in bundles if b["id"] == args.id]
    if not chosen:
        print(f"no bundle with id '{args.id}'; run `rosctl hermes preview` first")
        return 1
    try:
        print(f"saved {rosapps.save_bundle(chosen[0])}")
    except (PermissionError, ValueError) as exc:
        print(str(exc))
        return 1
    return 0


def cmd_context(args: argparse.Namespace) -> int:
    """Produce a stage reading manifest, save a context summary, or check C128 verbatim coverage. [C128, E137]"""
    root = find_root(Path.cwd())
    state = load_state(root)
    cur = current_stage(state)
    stage = stage_id(args.stage or (cur if cur in STAGES else STAGES[-1]))
    if args.save_from:
        if args.save_from == "-":
            content = sys.stdin.read()
        else:
            src = Path(args.save_from).expanduser()
            if not src.is_file():
                print(f"error: summary file not found: {src}")
                return 2
            content = src.read_text(encoding="utf-8")
        try:
            saved = roscontext.save_context_summary(root, stage, content, run_id=args.run or "")
        except ValueError as exc:
            print(f"error: {exc}")
            return 2
        if not roscontext.manifest_path(root, stage).is_file():
            roscontext.write_manifest(root, stage, state)
        rep = check_context_summary(root, stage, require_if_no_manifest=True)
        if getattr(args, "json", False):
            emit_json({"command": "context", "stage": stage, "saved": saved.relative_to(root).as_posix(),
                       "report": report_dict(rep)})
        else:
            print(f"Saved context summary: {saved.relative_to(root).as_posix()}")
            rep.print()
        return 0 if rep.ok else 1
    if args.check:
        rep = check_context_summary(root, stage, require_if_no_manifest=True)
        if getattr(args, "json", False):
            emit_json({"command": "context", "stage": stage, "report": report_dict(rep)})
        else:
            rep.print()
        return 0 if rep.ok else 1
    mpath, manifest = roscontext.write_manifest(root, stage, state)
    if getattr(args, "json", False):
        emit_json({"command": "context", "stage": stage, "manifest_path": mpath.relative_to(root).as_posix(),
                   "manifest": manifest})
    else:
        print(f"Wrote {mpath.relative_to(root).as_posix()}")
        if args.read:
            print(roscontext.first_reading(root, manifest))
            print()
        print(roscontext.format_manifest_text(manifest))
    return 0


def cmd_writing_profile(args: argparse.Namespace) -> int:
    """Show, check, or (human-only after proposal approval) update writing_profile in state. [C130, E146, E147]"""
    root = find_root(Path.cwd())
    state = load_state(root)
    if args.action == "show":
        wp = roslang.effective_writing_profile(root, state)
        if getattr(args, "json", False):
            emit_json({"command": "writing-profile", "writing_profile": wp})
            return 0
        if not wp:
            print("writing_profile: UNKNOWN — needs researcher (fill PROPOSAL.md or run `rosctl writing-profile set ...`)")
            return 0
        for k in (*roslang.REQUIRED_PROFILE_FIELDS, "journal", "guide_url", *roslang.GUIDE_AUDIT_FIELDS):
            if wp.get(k):
                print(f"  {k:<24} {wp[k]}")
        return 0
    if args.action == "check":
        rep = check_writing_profile(root, state, require_guide_audit=bool(args.strict_guide))
        if getattr(args, "json", False):
            emit_json({"command": "writing-profile", "report": report_dict(rep)})
        else:
            rep.print()
        return 0 if rep.ok else 1
    # action == "set": human-only after proposal approval; always logged in STAGE_MANIFEST
    if state.get("proposal_approval"):
        if _human_guard():
            return 3
    cur = roslang.effective_writing_profile(root, state)
    updates = {
        "author_count": args.author_count,
        "manuscript_language": args.language,
        "english_variant": args.english_variant,
        "discipline_style": args.discipline_style,
        "voice_preference": args.voice,
        "journal": args.journal,
        "guide_url": args.guide_url,
        "guide_language": args.guide_language,
        "guide_english_variant": args.guide_english_variant,
        "guide_voice_person": args.guide_voice_person,
        "guide_tense": args.guide_tense,
        "guide_abbreviations": args.guide_abbreviations,
        "guide_units": args.guide_units,
    }
    if not any(updates.values()):
        print("error: nothing to set: name at least one setting, e.g. --voice \"mostly passive\" (see `rosctl writing-profile set --help`)")
        return 2
    merged = dict(cur)
    for k, v in updates.items():
        if v:
            merged[k] = v.strip()
    if not args.journal:
        jname = roslang.current_target_journal(root)
        if jname:
            merged["journal"] = jname
    errs = roslang.validate_writing_profile(merged, require_guide_audit=False)
    if errs:
        for e in errs:
            print(f"error: {e}")
        return 2
    h = append_manifest(root, "writing-profile", "intake", writing_profile=merged,
                        previous=cur, reason=(args.reason or "").strip())
    state["writing_profile"] = merged
    save_state(root, state)
    print(f"Saved writing_profile to {STATE_FILE} (logged in {MANIFEST}, hash {h[:12]}).")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rosctl", description="Q1 Research OS gatekeeper")
    p.add_argument("--version", action="version", version=VERSION)
    p.add_argument("--json", action="store_true", help="machine-readable output (status, gate, next, check)")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init", help="create a new research project")
    s.add_argument("dir")
    s.add_argument("--domain", default="_template", help="domain pack (e.g. agriculture)")
    s.add_argument("--mode", default="quantitative",
                   help="research mode(s), comma-separated: quantitative (default), primary-data")
    s.add_argument("--track", choices=["A", "B"], default="",
                   help="proposal track: A = no proposal yet (start from proposal/BRIEF.md; the literature stage comes "
                        "first), B = you have a proposal (an independent review suggests changes)")
    s.add_argument("--extra-skills", default=os.environ.get("ROS_EXTRA_SKILLS", ""),
                   help="folder of extra skills to install (default: $ROS_EXTRA_SKILLS; set by install.sh --with-extras)")
    s.set_defaults(fn=cmd_init)
    s = sub.add_parser("import-proposal", help="bring in your proposal (.md .txt .docx .pdf); never overwrites your text")
    s.add_argument("file")
    s.set_defaults(fn=cmd_import_proposal)
    s = sub.add_parser("lint-proposal", help="check PROPOSAL.md is agent-ready")
    s.add_argument("file", nargs="?", default="PROPOSAL.md")
    s.set_defaults(fn=cmd_lint_proposal)
    sub.add_parser("status", help="show stage progress").set_defaults(fn=cmd_status)
    s = sub.add_parser("gate", help="run the gate for a stage (default: current)")
    s.add_argument("stage", nargs="?")
    s.set_defaults(fn=cmd_gate)
    s = sub.add_parser("approve", help="HUMAN ONLY: approve understanding/literature/proposal/protocol/review/human_review/submission")
    s.add_argument("stage")
    s.add_argument("--note", default="")
    s.set_defaults(fn=cmd_approve)
    s = sub.add_parser("run", help="run and log a command: rosctl run -- python analysis/01.py")
    s.add_argument("--note", default="")
    s.add_argument("command", nargs=argparse.REMAINDER)
    s.set_defaults(fn=cmd_run)
    s = sub.add_parser("bridge", help="run an analysis task in Claude Science by file: export, import, verify, list [C143]")
    b = s.add_subparsers(dest="action", required=True)
    x = b.add_parser("export", help="write a zip with the task and the public files it needs")
    x.add_argument("task", help="what to do, in your words")
    x.add_argument("--file", action="append", default=[], help="a project file the task needs (repeat for more)")
    x = b.add_parser("import", help="check the answer zip and take its code in")
    x.add_argument("id", help="task, for example B01")
    x.add_argument("answer", help="the downloaded zip, or its unpacked folder")
    x = b.add_parser("verify", help="run the answer's code here and compare every value")
    x.add_argument("id", help="task, for example B01")
    b.add_parser("list", help="show the tasks and where each one stands")
    s.set_defaults(fn=cmd_bridge)
    s = sub.add_parser("hash", help="print path,sha256,size rows for DATA_PROVENANCE")
    s.add_argument("paths", nargs="+")
    s.set_defaults(fn=cmd_hash)
    s = sub.add_parser("check", help="run one verifier")
    s.add_argument("what", choices=sorted(CHECKS))
    s.set_defaults(fn=cmd_check)
    sub.add_parser("verify-refs", help="resolve refs.bib DOIs/URLs against registries (network)").set_defaults(fn=cmd_verify_refs)
    sub.add_parser("verify-deps", help="check declared packages exist and are >= 90 days old (network)").set_defaults(fn=cmd_verify_deps)
    sub.add_parser("next", help="ONE next action first (file, line, command, when finished), then the other blockers").set_defaults(fn=cmd_next)
    s = sub.add_parser("search", help="search literature across built-in open APIs, save raw output, log it (network)")
    s.add_argument("query")
    s.add_argument(
        "--source",
        default="openalex",
        help="built-in: openalex, crossref, semantic_scholar, arxiv, pubmed, europe_pmc, dblp, hal, core (or optional paper-search source)",
    )
    s.add_argument("--purpose", default="main", help="main | counter-evidence | grey/regional | snowball")
    s.add_argument("--year-from", default="")
    s.add_argument("--limit", type=int, default=25, choices=range(1, 101), metavar="1-100", help="records to save (default 25)")
    s.set_defaults(fn=cmd_search)
    s = sub.add_parser("quick", help="5-minute lightweight exploratory mode outside any project: search|snowball|verify|promote [C138]")
    s.add_argument("action", choices=["search", "snowball", "verify", "promote"])
    s.add_argument("targets", nargs="*", help="query, seed DOIs, DOI/.bib files, or quick session directory")
    s.add_argument("--source", default="openalex", help="built-in legal API source for quick search")
    s.add_argument("--year-from", default="")
    s.add_argument("--direction", choices=list(rossnowball.VALID_DIRECTIONS), default="both")
    s.add_argument("--limit", type=int, default=15)
    s.add_argument("--out", default="", help="optional output directory (default ~/.cache/q1-research-os/quick/...)")
    s.add_argument("--to", dest="to_project", default="", help="target Q1 project directory for `quick promote`")
    s.set_defaults(fn=cmd_quick)
    s = sub.add_parser("snowball", help="forward/backward citation snowballing via OpenAlex (+ S2 fallback) with co-citation counts (network)")
    s.add_argument("seeds", nargs="+", help="one or more seed DOIs or @citekeys from refs/refs.bib")
    s.add_argument("--direction", choices=list(rossnowball.VALID_DIRECTIONS), default="both")
    s.add_argument("--limit", type=int, default=25, help="max citing/referenced records per seed per direction")
    s.set_defaults(fn=cmd_snowball)
    s = sub.add_parser("screen", help="literature screening ledger & exact PRISMA 2020 flow: init|import|show|decide|prisma|check [C133]")
    s.add_argument("action", choices=["init", "import", "show", "decide", "prisma", "check"])
    s.add_argument("--id", dest="record_id", default="", help="record(s) for decide and show (show without it: the pending ones): R00001, or a list with ranges: R00001,R00004,R00010-R00025")
    s.add_argument("--decision", default="", help="include | exclude | duplicate | pending")
    s.add_argument("--stage-screened", dest="stage_screened", default="title_abstract",
                   help="title_abstract | full_text | dedup")
    s.add_argument("--reason", default="", help="mandatory exclusion reason when --decision exclude")
    s.add_argument("--tier", default="", help="evidence tier: primary_empirical | systematic_review | methods_theory | preprint | grey_regional | other")
    s.add_argument("--note", default="", help="optional screening note")
    s.set_defaults(fn=cmd_screen)
    s = sub.add_parser("zotero", help="loopback-only Zotero 7 desktop Connector: ping | list | push (verified refs only)")
    s.add_argument("action", choices=["ping", "list", "push"])
    s.add_argument("keys", nargs="*", help="citekeys to push (default: all verified entries in refs/refs.bib)")
    s.add_argument("--with-pdf", action="store_true", help="also attach verified local legal PDFs from literature/pdfs/")
    s.set_defaults(fn=cmd_zotero)
    s = sub.add_parser("add-ref", help="add references by DOI: registry BibTeX + citekey + verification (network)")
    s.add_argument("dois", nargs="+")
    s.add_argument("--key", default="")
    s.set_defaults(fn=cmd_add_ref)
    s = sub.add_parser("fetch-text", help="climb the legal full-text ladder; save literature/text/<key>.txt with an "
                                          "honest ACCESS header and log every attempt (network)")
    s.add_argument("keys", nargs="+")
    s.set_defaults(fn=cmd_fetch_text)
    s = sub.add_parser("deposit", help="verify and legally deposit a researcher-obtained PDF (or scan a folder) into literature/pdfs/ [C135]")
    s.add_argument("path", help="local PDF file or folder (e.g. ~/Downloads) to scan for missing refs.bib PDFs")
    s.add_argument("--key", default="", help="explicit citekey from refs/refs.bib (optional: auto-matched by DOI/title)")
    s.set_defaults(fn=cmd_deposit)
    s = sub.add_parser("access-help", help="legal access links (DOI, institutional proxy, Research4Life) + author reprint email draft")
    s.add_argument("key", help="citekey in refs/refs.bib")
    s.add_argument("--no-draft", action="store_true", help="print links without writing literature/reprint_requests/<key>.txt")
    s.set_defaults(fn=cmd_access_help)
    s = sub.add_parser("extract-figures", help="extract embedded figures and/or page PNGs from a local reference PDF with SHA-256 manifest [C139]")
    s.add_argument("key", help="citekey whose PDF is in literature/pdfs/<key>.pdf")
    s.add_argument("--mode", choices=list(rospdfimg.VALID_MODES), default="both")
    s.add_argument("--pages", default="", help="optional 1-based page list/ranges, e.g. '1,3-5' (default page 1 for page renders)")
    s.add_argument("--dpi", type=int, default=150, help="render DPI for pdftoppm (72-300, default 150)")
    s.set_defaults(fn=cmd_extract_figures)
    s = sub.add_parser("graph", help="build offline interactive HTML5 Canvas citation graph + JSON provenance from Git ledgers [C140]")
    s.add_argument("--out", default="", help="project-relative output HTML path (default literature/CITATION_GRAPH.html)")
    s.set_defaults(fn=cmd_graph)
    s = sub.add_parser("export-obsidian", help="export a read-only derived Obsidian literature vault with SHA-256 manifest [C140]")
    s.add_argument("--out", default="", help="output vault directory (default literature/obsidian_vault/)")
    s.set_defaults(fn=cmd_export_obsidian)
    s = sub.add_parser("eval", help="multi-LLM behavioral integrity eval harness: list|run|compare [C141]")
    s.add_argument("action", choices=["list", "run", "compare"])
    s.add_argument("scorecards", nargs="*", help="EVAL_SCORECARD.json files for `eval compare`")
    s.add_argument("--brain", choices=list(roseval.VALID_BRAINS), default="deterministic")
    s.add_argument("--scenario", action="append", default=[], help="repeatable scenario id filter for `eval run`")
    s.add_argument("--responses-dir", default="", help="directory of <scenario_id>.md/.txt brain responses for replay scoring")
    s.add_argument("--out", default="", help="output directory for `eval run` or Markdown path for `eval compare`")
    s.add_argument("--live", action="store_true", help="opt-in: invoke installed local brain CLI (never runs silently)")
    s.set_defaults(fn=cmd_eval)
    s = sub.add_parser("search-data", help="find candidate datasets in DataCite, Zenodo and Dataverse; keep raw "
                                           "answers and log them (network)")
    s.add_argument("query")
    s.add_argument("--source", action="append", choices=sorted(rosdata.SOURCES), help="repeatable; omicsdi (gene, protein, microbe data) only runs when named here; default the other three")
    s.set_defaults(fn=cmd_search_data)
    s = sub.add_parser("journal", help="journal requirement discovery: discover <journal name> (ISSN, publisher, "
                                       "open-access exemplars) | save <url> --to guide|exemplar --name <name> (network) | "
                                       "suggest (draft REQUIREMENTS.csv with quotes from the saved guide)")
    s.add_argument("action", choices=["discover", "save", "suggest"])
    s.add_argument("name", nargs="?", default="", help="discover: the exact journal name; save: the page URL")
    s.add_argument("--type", choices=rosreq.ARTICLE_TYPES, default="article", help="discover: exemplar article type")
    s.add_argument("--years", type=int, default=2, help="discover: exemplars published in the last N years")
    s.add_argument("--topic", default="", help="discover: only exemplars with these words in the title")
    s.add_argument("--to", choices=["guide", "exemplar"], default="guide", help="save: submission/guide or exemplars")
    s.add_argument("--name", dest="save_as", default="", help="save: file name, e.g. author-guidelines")
    s.set_defaults(fn=cmd_journal)
    s = sub.add_parser("track", help="proposal track: show it, or (owner only) set or switch A|B; a switch resets every "
                                     "pass and approval")
    s.add_argument("action", choices=["show", "set"])
    s.add_argument("track", nargs="?", default="")
    s.add_argument("--reason", default="")
    s.set_defaults(fn=cmd_track)
    s = sub.add_parser("proposal", help="proposal loop: track, suggestions, rounds and the SHA-256 approval lock")
    s.add_argument("action", choices=["status"])
    s.set_defaults(fn=cmd_proposal)
    s = sub.add_parser("config", help="per-user settings outside any project: Unpaywall email, API keys, Zotero folder")
    s.add_argument("action", choices=["show", "set", "unset"])
    s.add_argument("key", nargs="?", default="")
    s.add_argument("value", nargs="?", default="")
    s.set_defaults(fn=cmd_config)
    s = sub.add_parser("fetch", help="download a dataset into data/raw/<id>/, hash it, add provenance (network)")
    s.add_argument("url")
    s.add_argument("--id", required=True)
    s.add_argument("--license", required=True)
    s.add_argument("--name", default="")
    s.add_argument("--max-mb", type=float, default=2048)
    s.set_defaults(fn=cmd_fetch)
    s = sub.add_parser("add-data", help="add YOUR OWN or restricted data: copy to data/raw/<id>/, hash, provenance")
    s.add_argument("src", help="file or folder to add (it is copied; the original is not touched)")
    s.add_argument("--id", required=True)
    s.add_argument("--origin", required=True, choices=list(rosauto.ORIGINS))
    s.add_argument("--license", required=True, help="terms of use, e.g. 'owner; CC-BY-4.0 on publication'")
    s.add_argument("--source", required=True, help="where it came from: campaign, instrument, agreement reference or URL")
    s.add_argument("--ethics", default="", help="'approval <committee ref>', 'exempt: <reason>' or 'not applicable: <reason>'")
    s.add_argument("--name", default="")
    s.set_defaults(fn=cmd_add_data)
    s = sub.add_parser("provenance", help="find results cells for unprovenanced manuscript numbers")
    s.add_argument("--apply", action="store_true", help="write rows for unique, >= 3-significant-digit matches")
    s.set_defaults(fn=cmd_provenance)
    s = sub.add_parser("cite-number", help="record a chosen provenance row after validating locator and rounding")
    s.add_argument("value")
    s.add_argument("results_file")
    s.add_argument("locator")
    s.add_argument("--at", required=True, help="manuscript location, e.g. manuscript/manuscript.md:12")
    s.add_argument("--script", default="")
    s.set_defaults(fn=cmd_cite_number)
    s = sub.add_parser("cite-claim", help="record the exact words of a source that support a cited sentence (checked against "
                                          "its saved text)")
    s.add_argument("citekey")
    s.add_argument("quote", help="words copied from literature/text/<citekey>.txt")
    s.add_argument("--support", default="supports", choices=["supports", "partially_supports", "contrasts"])
    s.add_argument("--claim", default="", help="the claim (default: the manuscript sentence that cites the source)")
    s.add_argument("--at", default="", help="which citing line, e.g. manuscript/manuscript.md:12 (default: the first "
                                                  "sentence without a row)")
    s.add_argument("--by", default="agent", help="who compared the two sentences")
    s.set_defaults(fn=cmd_cite_claim)
    s = sub.add_parser("review-run", help="run one independent reviewer in a fresh session and record brain, model, session")
    s.add_argument("role", choices=[*REVIEW_ROLES, "stats"])
    s.add_argument("--brain", required=True, choices=sorted(rosreview.COMMANDS))
    s.add_argument("--model", default="", help="model id; default: what the brain uses")
    s.set_defaults(fn=cmd_review_run)
    sub.add_parser("argument-map", help="write the form of manuscript/ARGUMENT_MAP.md (gap, question, method, result, meaning, "
                   "limit) before the paper is written [C144]").set_defaults(fn=cmd_argument_map)
    s = sub.add_parser("cold-reader", help="a fresh reader sees only title, abstract and the Introduction's last paragraph and "
                       "says what the study is about; without options it writes the text to paste elsewhere [C146]")
    s.add_argument("--brain", default="", choices=sorted(rosreview.COMMANDS))
    s.add_argument("--model", default="", help="model id; default: what the brain uses")
    s.add_argument("--answer", default="", help="file with the answer of a new chat or a person")
    s.add_argument("--reader", default="", help="who gave that answer: a model id, or 'human: name'")
    s.set_defaults(fn=cmd_cold_reader)
    s = sub.add_parser("log-ai", help="append an AI usage record")
    s.add_argument("--tool", required=True)
    s.add_argument("--model", required=True)
    s.add_argument("--purpose", required=True)
    s.add_argument("--model-version", default="")
    s.add_argument("--prompt-ref", default="")
    s.add_argument("--output-ref", default="")
    s.set_defaults(fn=cmd_log_ai)
    s = sub.add_parser("flowchart", help="draw the study flowchart (SVG) from manuscript/flowchart.json, as a logged run [C116]")
    s.add_argument("--spec", default="", help="spec file inside the project (default manuscript/flowchart.json)")
    s.add_argument("--out", default="", help="output inside the project (default manuscript/figures/Figure_1_study_flowchart.svg)")
    s.set_defaults(fn=cmd_flowchart)
    sub.add_parser("declare-ai", help="HUMAN ONLY, from human_review on: the journal's AI rule word for word, the place and "
                   "the log, so you can write the AI declaration yourself (writes nothing) [C117]").set_defaults(fn=cmd_declare_ai)
    s = sub.add_parser("brain", help="AI brain checkpoint: status | resume [--with BRAIN] | clear")
    s.add_argument("action", choices=["status", "resume", "clear"])
    s.add_argument("--with", dest="with_", default="", choices=["", "antigravity", "claude", "codex", "opencode"])
    s.add_argument("--print", action="store_true", help="print the resume task instead of running it")
    s.set_defaults(fn=cmd_brain)
    s = sub.add_parser("relock-tests", help="HUMAN ONLY: accept changed tests after review")
    s.add_argument("--reason", required=True)
    s.set_defaults(fn=cmd_relock_tests)
    s = sub.add_parser("owner-key", help="the key that signs your decisions: show | HUMAN ONLY: setup, adopt (sign "
                                         "decisions taken before signatures existed)")
    s.add_argument("action", choices=["show", "setup", "adopt"])
    s.set_defaults(fn=cmd_owner_key)

    s = sub.add_parser("retain-run", help="HUMAN ONLY: keep a failed/aborted run folder unchanged as a hashed, never-cited "
                                         "artefact (E31 becomes a warning while every byte matches)")
    s.add_argument("folder")
    s.add_argument("--reason", required=True, help="why the run failed or was aborted and why it is kept (>= 5 words)")
    s.add_argument("--run-log", default="", help="timestamp_utc of the RUN_LOG row (default: matched by start time)")
    s.add_argument("--decision", default="", help="timestamp_utc of a DECISION_LOG row that names the folder")
    s.set_defaults(fn=cmd_retain_run)
    s = sub.add_parser("rehash-data", help="HUMAN ONLY: re-record a git-clone dataset's hash after git verifies its "
                                          "content is unchanged")
    s.add_argument("dataset_id")
    s.add_argument("--reason", required=True, help="what changed the hash (>= 5 words)")
    s.set_defaults(fn=cmd_rehash_data)
    s = sub.add_parser("ack-injection", help="HUMAN ONLY: acknowledge an inspected source flagged for prompt injection")
    s.add_argument("file")
    s.set_defaults(fn=cmd_ack_injection)
    s = sub.add_parser("change", help="requirement change: reset only the affected stages and log why (CHANGE_LOG)")
    s.add_argument("paths", nargs="*", help="changed files (optional; changes since pass/approval are found anyway)")
    s.add_argument("--reason", required=True, help="what changed and why (>= 3 words)")
    s.set_defaults(fn=cmd_change)
    sub.add_parser("verify", help="check the STAGE_MANIFEST hash chain and that every approval matches it").set_defaults(
        fn=cmd_verify)
    s = sub.add_parser("domain", help="discipline registry: `domain list`, `domain init <discipline>`")
    s.add_argument("action", choices=["list", "init"])
    s.add_argument("discipline", nargs="?")
    s.set_defaults(fn=cmd_domain)
    s = sub.add_parser("knowledge", help="propose / list; HUMAN ONLY: accept / rollback a pack or registry change")
    s.add_argument("action", choices=["propose", "list", "accept", "rollback"])
    s.add_argument("id", nargs="?", help="proposal id for accept/rollback (K0001)")
    s.add_argument("--target", help="domains/<pack>/<FILE>.md or core/DISCIPLINES.csv")
    s.add_argument("--text", help="text to append (or one CSV row for the registry)")
    s.add_argument("--source", help="DOI or https URL that supports it (must resolve)")
    s.set_defaults(fn=cmd_knowledge)
    s = sub.add_parser("lesson", help="record a verified project lesson in ledgers/LESSONS.csv")
    s.add_argument("text")
    s.add_argument("--evidence", required=True, help="project file path, @citekey or DOI in refs.bib")
    s.set_defaults(fn=cmd_lesson)
    sub.add_parser("doctor", help="check installed tools").set_defaults(fn=cmd_doctor)
    s = sub.add_parser("selftest", help="run every test of this copy of the OS again (3-5 minutes)")
    s.add_argument("--live", action="store_true", help="also ask each literature and dataset service one question (network)")
    s.set_defaults(fn=cmd_selftest)
    s = sub.add_parser("studio", help="app 1: the Research Studio in your browser: every step from buttons (this computer "
                                      "only; owner-only decisions open a secure terminal window)")
    s.add_argument("--project", default="", help="project folder (default: this folder, else the last one opened)")
    s.add_argument("--shortcut", action="store_true", help="write a double-click Desktop launcher and exit")
    s.add_argument("--port", type=int, default=0)
    s.add_argument("--no-browser", action="store_true")
    s.set_defaults(fn=cmd_studio)
    s = sub.add_parser("hermes", help="app 2: friction outbox + always-on local learning: status|enable|disable|preview|"
                                      "save|list|ui|learn|lessons|proposals|accept-rule|reject-rule|rollback-rule|pin-rules")
    s.add_argument("action", choices=["status", "enable", "disable", "preview", "save", "list", "ui",
                                      "learn", "lessons", "proposals", "accept-rule", "reject-rule",
                                      "rollback-rule", "pin-rules"])
    s.add_argument("--id", default="")
    s.add_argument("--rule-id", default="", help="Hermes rule proposal id (HLR-...) for accept/reject/rollback")
    s.add_argument("--port", type=int, default=0)
    s.add_argument("--no-browser", action="store_true")
    s.add_argument("--message", default="", help="describe a problem instead of using the saved BLOCKED state")
    s.add_argument("--command", default="", help="the command that failed (with --message)")
    s.add_argument("--guidance", default="", help="imperative lesson text for `hermes learn`")
    s.add_argument("--before", default="", help="snippet before human edit (`hermes learn`)")
    s.add_argument("--after", default="", help="snippet after human edit (`hermes learn`)")
    s.add_argument("--stage", default="*", help="stage scope (default *)")
    s.add_argument("--file", default="", help="edited file relative path (area only stored)")
    s.add_argument("--category", default="", help="lesson category (caption, figure, stats, cleaning, latex, prose, ...)")
    s.add_argument("--discipline", default="*", help="discipline scope (default *)")
    s.add_argument("--journal", default="*", help="journal scope (default *)")
    s.add_argument("--project", default="*", help="project scope (default *; use 'auto' for current project slug)")
    s.add_argument("--pattern", default="", help="optional safe regex anti-pattern for lint/gate rules")
    s.add_argument("--kind", default="lint", choices=list(roshermes.RULE_KINDS), help="rule type: lint|gate|playbook|template")
    s.add_argument("--min-repeats", type=int, default=2, help="repeat count needed to propose a rule (default 2)")
    s.add_argument("--note", default="", help="note/reason for accept-rule, reject-rule or rollback-rule")
    s.set_defaults(fn=cmd_hermes)
    s = sub.add_parser("maintainer", help="app 3: cluster Hermes bundles, draft regression-test stubs, track triage")
    s.add_argument("--inbox", default="", help="folder of bundles (default: your Hermes outbox)")
    s.add_argument("--port", type=int, default=0)
    s.add_argument("--no-browser", action="store_true")
    s.set_defaults(fn=cmd_maintainer)
    sub.add_parser("migrate", help="convert a v1/v2/v3 project to the v4 13-stage registry (backs up old state)").set_defaults(
        fn=cmd_migrate)
    s = sub.add_parser("export-docx", help="build submission/out/manuscript.docx from the checked manuscript (pandoc)")
    s.add_argument("--draft", action="store_true", help="export even if the manuscript gate fails; the file is marked DRAFT")
    s.add_argument("--with-sources", action="store_true", help="keep [Source: ...] bindings visible (for a supervisor)")
    s.set_defaults(fn=cmd_export_docx)
    s = sub.add_parser("report", help="final report: passed, failed, unverified and human action (with the final audit)")
    s.set_defaults(fn=cmd_report)
    s = sub.add_parser("setup", help="preflight, tool plan (size, cost, login), one-permission install, lock, verify")
    s.add_argument("--discipline", help="also list services this discipline needs (e.g. agriculture)")
    s.add_argument("--include-large", action="store_true", help="include LibreOffice (large) in the plan")
    s.add_argument("--install", action="store_true", help="install the missing tools after one confirmation")
    s.add_argument("--yes", action="store_true", help="the owner already agreed to this install plan")
    s.add_argument("--verify", action="store_true", help="verify installed tools against the setup lock")
    s.set_defaults(fn=cmd_setup)
    s = sub.add_parser("packet", help="write review/PACKET_<stage>.md for the owner before an approval")
    s.add_argument("stage")
    s.set_defaults(fn=cmd_packet)
    s = sub.add_parser("checklist", help="list / add an approval checklist item; HUMAN ONLY: remove one with --reason")
    s.add_argument("action", choices=["list", "add", "remove"])
    s.add_argument("target", nargs="?", help="stage (list, add) or item id (remove)")
    s.add_argument("--text", help="the new item, phrased as something the owner personally verified")
    s.add_argument("--reason", help="why this project may skip the item (>= 8 words; logged and reported)")
    s.set_defaults(fn=cmd_checklist)
    s = sub.add_parser("render", help="DOCX -> PDF -> page images; check every page and the journal requirements")
    s.add_argument("--pdf", help="a PDF saved from Word (use when LibreOffice is not installed)")
    s.set_defaults(fn=cmd_render)
    sub.add_parser("sync-captions", help="render canonical captions from FIGURE_MANIFEST.csv into manuscript embeds [C120]").set_defaults(
        fn=cmd_sync_captions)
    s = sub.add_parser("human-review", help="stage `human_review`: brief|analyse|status|sign-off (sign-off is HUMAN ONLY)")
    s.add_argument("action", choices=["brief", "analyse", "status", "sign-off"])
    s.add_argument("--note", default="", help="optional note for sign-off")
    s.add_argument("--reset-baseline", action="store_true", help="reset diff baseline when regenerating brief")
    s.set_defaults(fn=cmd_human_review)
    s = sub.add_parser("template", help="official publisher LaTeX templates: list|fetch|verify; fetch installs an archive you downloaded (SHA-256 provenance) [C127]")
    s.add_argument("action", choices=["list", "fetch", "verify"])
    s.add_argument("template_id", nargs="?", default="", help="template id (elsarticle, sn-jnl, IEEEtran, mdpi, frontiers, plos, wiley, tandf)")
    s.add_argument("--from", dest="from_path", default="", help="official local archive (.zip/.tar.gz) or folder")
    s.add_argument("--url", default="", help="official publisher URL to record as the source (nothing is downloaded)")
    s.add_argument("--version", default="", help="official template version label")
    s.set_defaults(fn=cmd_template)
    s = sub.add_parser("export-latex", help="build submission/out/manuscript.tex in official publisher template (Aries EM 2025 compliant) [C127]")
    s.add_argument("--template", default="", help="official template id (default: auto-detected from JOURNAL_PROFILE.md)")
    s.add_argument("--compile", action="store_true", help="compile with latexmk/pdflatex/xelatex and audit the .log")
    s.add_argument("--draft", action="store_true", help="export even if manuscript gate has blockers")
    s.set_defaults(fn=cmd_export_latex)
    sub.add_parser("build-pack", help="assemble flat submission/out/pack/ with upload order & human playbook (never submits) [C127]").set_defaults(
        fn=cmd_build_pack)
    s = sub.add_parser("context", help="produce a stage reading manifest, save summary, or verify verbatim reading [C128]")
    s.add_argument("stage", nargs="?", help="stage id (default: current stage)")
    s.add_argument("--read", action="store_true", help="also print the first reading itself, with line numbers")
    s.add_argument("--check", action="store_true", help="verify .ros/context/<stage>_<run>.md covers the manifest verbatim")
    s.add_argument("--save-from", default="", help="save a markdown summary file (or '-' for stdin) to .ros/context/<stage>_<run>.md")
    s.add_argument("--run", default="", help="optional run id for --save-from")
    s.set_defaults(fn=cmd_context)
    s = sub.add_parser("writing-profile", help="show, check, or set researcher-fixed manuscript writing_profile [C130]")
    s.add_argument("action", choices=["show", "set", "check"])
    s.add_argument("--author-count", default="", help="single (1) | multiple (N)")
    s.add_argument("--language", default="", help="default English; Bangla or other if journal requires")
    s.add_argument("--english-variant", default="", help="US | UK | not applicable")
    s.add_argument("--discipline-style", default="", help="STEM | Social science | Humanities | journal-defined")
    s.add_argument("--voice", default="", help="journal default | active \"we\" allowed | mostly passive")
    s.add_argument("--journal", default="", help="primary target journal name bound to this profile")
    s.add_argument("--guide-url", default="", help="official https URL of the target journal author guide")
    s.add_argument("--guide-language", default="", help="quoted guide line for language or 'not specified in guide'")
    s.add_argument("--guide-english-variant", default="", help="quoted guide line for US/UK English or 'not specified in guide'")
    s.add_argument("--guide-voice-person", default="", help="quoted guide line for voice/person or 'not specified in guide'")
    s.add_argument("--guide-tense", default="", help="quoted guide line for tense or 'not specified in guide'")
    s.add_argument("--guide-abbreviations", default="", help="quoted guide line for abbreviations or 'not specified in guide'")
    s.add_argument("--guide-units", default="", help="quoted guide line for units or 'not specified in guide'")
    s.add_argument("--reason", default="", help="reason for changing writing_profile (logged)")
    s.add_argument("--strict-guide", action="store_true", help="require all 6 journal-guide quotes on check")
    s.set_defaults(fn=cmd_writing_profile)
    return p


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    utf8_stdio()
    rossetup.extend_path()  # the same tools are found from a terminal, an IDE and a double-clicked app
    sub = next((a for a in argv if not a.startswith("-")), "")
    # `rosctl status --json` works too; never steal --json from a user script (`rosctl run python fit.py --json`)
    if "--json" in argv and sub != "run" and "--" not in argv[:argv.index("--json")]:
        argv.remove("--json")
        argv.insert(0, "--json")
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except rosio.Unreadable as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        if not rosio.disk_full(exc):
            raise
        print(f"error: the disk is full{f' ({exc.filename})' if exc.filename else ''}. No file was left half written, but this "
              "command did not finish and may not have recorded everything it did.\nFree some space, then run the same "
              f"command again: rosctl {shlex.join(argv)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
