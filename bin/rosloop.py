"""Proposal optimisation loop (P13): two tracks, the suggestion ledger and the SHA-256 approval lock. [C101, C102]

Track A (no proposal yet): the literature stage runs first and the agent drafts PROPOSAL.md; every citation in the
draft's gap section carries a verbatim quote found in the saved source text.
Track B (the researcher's proposal): an independent second literature review writes proposal/SUGGESTION_REPORT_rN.md
and proposal/SUGGESTIONS.csv; the owner decides every BLOCKER and MAJOR row with a note, MINOR rows may be
acknowledged in bulk at `rosctl approve proposal`.
Either way the approval binds the SHA-256 of PROPOSAL.md (and of SUGGESTIONS.csv): one changed byte voids it, the
round re-opens, and protocol stays blocked until the owner approves again. Every round is a row in
proposal/PROPOSAL_ROUNDS.csv.
"""
from __future__ import annotations

from roschecks import *  # noqa: F401,F403  (helpers from rosbase/rosproposal/roschecks)
from roschecks import _wrap  # private names are not star-exported
import rosdata
import rosio

PROPOSAL = "PROPOSAL.md"
SUGGESTIONS = "proposal/SUGGESTIONS.csv"
SUGGESTION_HEADER = ["id", "severity", "area", "suggestion", "why", "evidence_citekey", "quote", "label",
                     "owner_decision", "owner_note"]
ROUNDS = "proposal/PROPOSAL_ROUNDS.csv"
ROUNDS_HEADER = ["round", "timestamp_utc", "event", "proposal_sha256", "suggestions_sha256", "report", "by", "note"]
REPORT_GLOB = "SUGGESTION_REPORT_r*.md"
SEVERITIES = ("BLOCKER", "MAJOR", "MINOR")
NEEDS_OWNER_NOTE = ("BLOCKER", "MAJOR")
AREAS = ("gap", "RQ", "method", "variable", "dataset", "novelty", "impact", "journal-fit")
LABELS = ("VERIFIED", "INFERRED", "HYPOTHESIS")
DECISIONS = ("accept", "reject", "modify")
BULK_ACK = "acknowledged"
MIN_OWNER_NOTE_WORDS = 3
TRACKS = {"A": "no proposal yet: literature first, then a gap-backed draft",
          "B": "researcher's proposal: independent second review and suggestion report"}
TRACK_RE = re.compile(r"proposal track:\**\s*([AB])\b", re.I)
# (keyword found in the heading, heading to write)
REPORT_SECTIONS = (("already", "## Already well studied"),
                   ("gap check", "## Gap check (closest work, full text)"),
                   ("alternative", "## Alternative research questions and hypotheses"),
                   ("dataset", "## Dataset availability"),
                   ("counter-evidence", "## Counter-evidence (outside the proposal's references)"))
NONE_FOUND = "none found"
BRIEF = "proposal/BRIEF.md"
BRIEF_TEMPLATE = "templates/brief/BRIEF.md"
MIN_BRIEF_WORDS = 60
# A Track A project's draft PROPOSAL.md is guarded by the full lint, the gap-quote check and the SHA-256 lock at
# `rosctl approve proposal`, so it is not an intake input there; its intake input is the brief. Track B is the reverse.
TRACK_EXCLUDED_INPUTS = {"A": {PROPOSAL}, "B": {BRIEF}}
TRACK_EVENT = "track"
QUOTE_RE = re.compile(r"\"([^\"]{20,})\"|“([^”]{20,})”")


def proposal_track(text: str) -> str:
    m = TRACK_RE.search(find_section(split_sections(text), "metadata") or "")
    return m.group(1).upper() if m else ""


def project_track(state: dict) -> str:
    return state.get("track", "")


def excluded_inputs(root: Path) -> set:
    """Registered stage inputs that do not count for this project's track (see TRACK_EXCLUDED_INPUTS)."""
    state = load_state(root) if (root / STATE_FILE).exists() else {}
    return TRACK_EXCLUDED_INPUTS.get(project_track(state), set())


def track_problems(root: Path, state: dict, entries: List[dict]) -> List[str]:
    """The track is chosen once (`rosctl init --track`, or the owner's `rosctl track set`), chained into STAGE_MANIFEST,
    and every file must agree with it: a dropped brief or an edited Metadata line cannot switch the rules. [C104]"""
    track = project_track(state)
    if track not in TRACKS:
        return ["no proposal track recorded: create projects with `rosctl init --track A|B`; for an existing project "
                "the owner runs `rosctl track set A|B --reason \"...\"` in a real terminal [C104]"]
    logged = [e for e in entries if e.get("event") == TRACK_EVENT]
    out = []
    if not logged or logged[-1].get("track") != track:
        out.append(f"the recorded track {track} has no matching STAGE_MANIFEST entry (state edited by hand): the owner "
                   f"runs `rosctl track set A|B --reason \"...\"` [C104]")
    declared = proposal_track(read_text(root / PROPOSAL))
    if declared and declared != track:
        out.append(f"PROPOSAL.md says 'Proposal track: {declared}' but this project is Track {track}: write "
                   f"'Proposal track: {track}' there; to change the track itself, the owner runs `rosctl track set` [C104]")
    if track == "B" and (root / BRIEF).exists():
        out.append(f"{BRIEF} exists but this is a Track B project (the researcher's proposal is the intake input): "
                   f"remove it, or the owner switches tracks with `rosctl track set A` [C104]")
    return out


BRIEF_PARTS = ["topic and why it matters", "question idea", "data idea", "setting and constraints", "journal idea"]


def check_brief(root: Path) -> Report:
    """Track A intake: a short brief, no gap claims yet (they come from the literature stage). [C104]"""
    rep = Report("brief")
    text = read_text(root / BRIEF)
    if not text:
        rep.block(f"Track A starts from {BRIEF} (topic, question idea, data idea, journal idea): copy "
                  f"{BRIEF_TEMPLATE} from the framework or ask the agent to interview you [C104]")
        return rep
    if words(text) < MIN_BRIEF_WORDS:
        rep.block(f"{BRIEF} has {words(text)} words (< {MIN_BRIEF_WORDS}): say what you want to find out and why")
    for ph in placeholders(text):
        rep.block(f"{BRIEF}: placeholder {ph!r}")
    for part in BRIEF_PARTS:
        if not heading_body(text, part).strip():
            rep.block(f"{BRIEF} needs '## {part.capitalize()}' with your answer (\"unknown\" is an answer for data and journal) [C104]")
    early = re.search(r"\b10\.\d{4,9}/\S+|\[@\S+|\b(?:no (?:earlier |previous )?(?:study|work|paper)|the gap is)\b", text, re.I)
    if early:
        rep.block(f"{BRIEF} says '{early[0][:50]}': no reference and no gap claim yet, the literature stage finds them [C104]")
    leading = re.search(r"\bwhy (?:is|are|does|do) .{1,80}\b(?:better|best|worse|superior|outperform\w*)\b|\bto (?:prove|show|confirm) that\b",
                        heading_body(text, "question idea"), re.I)
    if leading:
        rep.block(f"{BRIEF}: '{leading[0][:70]}' already holds the answer; ask openly (\"how does A compare with B?\") [E83,E84]")
    return rep


def file_sha(path: Path) -> str:
    return sha256_file(path) if path.is_file() else ""


def lock_shas(root: Path) -> Tuple[str, str]:
    """What an approval binds: (PROPOSAL.md, SUGGESTIONS.csv) SHA-256, '' for a missing file."""
    return file_sha(root / PROPOSAL), file_sha(root / SUGGESTIONS)


def source_has_quote(root: Path, key: str, quote: str) -> bool:
    return normalise_quote(quote) in normalise_quote(read_text(root / "literature/text" / f"{key}.txt"))


def check_track_a(root: Path) -> Report:
    """The draft passes the full proposal lint, and every citation in its gap section is a [@citekey] backed by a
    verbatim quote from the saved source. [C67, C102]"""
    rep = Report("proposal track A")
    text = read_text(root / PROPOSAL)
    rep.extend(lint_proposal(root / PROPOSAL))
    rep.extend(_wrap("neutral questions", rosqa.check_neutral_questions(text)))
    if proposal_paths(text)[0] == "own" and words(read_text(root / OWNER_METHOD)) < MIN_OWNER_METHOD_WORDS:
        rep.block(f"Method source is own: {OWNER_METHOD} needs >= {MIN_OWNER_METHOD_WORDS} words [C84]")
    gap = find_section(split_sections(text), "gap") or ""
    registered = set(parse_bib(root / "refs/refs.bib"))
    for key in sorted(set(CITE_RE.findall(gap)) - registered):
        rep.block(f"the draft's gap cites @{key}, which is not in refs/refs.bib (`rosctl add-ref <DOI>`) [C85]")
    for line in (ln.strip() for ln in gap.splitlines()):
        keys = CITE_RE.findall(line)
        if not keys:
            if re.search(r"\b10\.\d{4,9}/", line):
                rep.block("a Track A gap claim cites by DOI only: cite it as [@citekey] with a verbatim quote so the "
                          "quote can be checked against the saved text [C102]")
            continue
        quotes = [a or b for a, b in QUOTE_RE.findall(line)]
        if not quotes:
            rep.block(f"gap claim citing @{', @'.join(keys)} has no verbatim quote (\"...\", >= 20 characters): a "
                      f"Track A draft quotes the source for every gap claim [C102]")
            continue
        for q in quotes:
            if not any(source_has_quote(root, k, q) for k in keys):
                rep.block(f"gap quote \"{q[:60]}\" is not in literature/text/{keys[0]}.txt"
                          f"{' (or the other cited texts)' if len(keys) > 1 else ''}: misquotation or wrong source [C102]")
    return rep


def latest_report(root: Path) -> Optional[Path]:
    found = [(int(m.group(1)), p) for p in (root / "proposal").glob(REPORT_GLOB)
             for m in [re.search(r"_r(\d+)\.md$", p.name)] if m]
    return max(found)[1] if found else None


def _proposal_refs(root: Path) -> set:
    """Citekeys the proposal cites, directly or through a DOI that refs.bib maps to a key."""
    text = read_text(root / PROPOSAL)
    dois = set(extract_dois(text))
    by_doi = {rosrefs.norm_doi(rosrefs.bib_fields(body).get("doi", "")): key
              for key, body in parse_bib(root / "refs/refs.bib").items()}
    return set(CITE_RE.findall(text)) | {by_doi[d] for d in dois if d in by_doi}


def check_report(root: Path) -> Report:
    """The Track B suggestion report covers what the owner needs and looked beyond the proposal's own sources."""
    rep = Report("suggestion report")
    path = latest_report(root)
    if path is None:
        rep.block(f"Track B needs proposal/SUGGESTION_REPORT_r1.md from an independent second literature review "
                  f"(new queries, counter-evidence) [C102]")
        return rep
    text = read_text(path)
    for key, heading in REPORT_SECTIONS:
        if not heading_body(text, key).strip():
            rep.block(f"{path.name} needs a '{heading}' section [C102]")
    counter = heading_body(text, "counter-evidence")
    outside = set(CITE_RE.findall(counter)) - _proposal_refs(root)
    if counter.strip() and not outside and NONE_FOUND not in counter.lower():
        rep.block(f"{path.name}: the counter-evidence section cites no work outside the proposal's own references; "
                  f"search beyond them, or write '{NONE_FOUND}' with the queries you ran [C102]")
    if proposal_paths(read_text(root / PROPOSAL))[1] != "own" and not any(
            r.get("outcome") == "ok" for r in read_csv(root / rosdata.SEARCH_LOG)):
        rep.block("dataset availability is unchecked: run `rosctl search-data \"<query>\"` (DataCite, Zenodo, "
                  "Dataverse) and report the result [C103]")
    return rep


def suggestion_rows(root: Path) -> Tuple[Report, List[str]]:
    """Ledger findings and the ids of MINOR rows still waiting for the owner (bulk-acknowledgeable). [C102]"""
    rep, pending = Report("suggestions"), []
    path = root / SUGGESTIONS
    if not path.is_file():
        rep.block(f"Track B needs {SUGGESTIONS} with columns {','.join(SUGGESTION_HEADER)} [C102]")
        return rep, pending
    with rosio.open_csv(path) as fh:
        header = next(csv.reader(fh), [])
    missing = [c for c in SUGGESTION_HEADER if c not in header]
    if missing:
        rep.block(f"{SUGGESTIONS} lacks columns {missing} [C102]")
        return rep, pending
    rows = read_csv(path)
    if not rows:
        rep.warn(f"{SUGGESTIONS} has no suggestions: say in the report why the proposal needs no change")
    bib = parse_bib(root / "refs/refs.bib")
    for n, r in enumerate(rows, 2):
        _check_suggestion(root, f"{SUGGESTIONS} line {n} ({r.get('id') or 'no id'})", r, bib, rep, pending)
    return rep, pending


def _check_suggestion(root: Path, where: str, r: Dict[str, str], bib: Dict[str, str], rep: Report,
                      pending: List[str]) -> None:
    sev, label, key, quote = r.get("severity", ""), r.get("label", ""), r.get("evidence_citekey", ""), r.get("quote", "")
    if sev not in SEVERITIES or r.get("area") not in AREAS or label not in LABELS:
        rep.block(f"{where}: severity must be {'|'.join(SEVERITIES)}, area {'|'.join(AREAS)}, label "
                  f"{'|'.join(LABELS)} [C102]")
    if not r.get("suggestion", "").strip() or not r.get("why", "").strip():
        rep.block(f"{where}: needs both a suggestion and why [C102]")
    if label == "VERIFIED" and not (key and quote):
        rep.block(f"{where}: VERIFIED needs an evidence_citekey and a verbatim quote; otherwise label it INFERRED or "
                  f"HYPOTHESIS [C102]")
    if key and key not in bib:
        rep.block(f"{where}: @{key} is not in refs/refs.bib (`rosctl add-ref <DOI>`) [C102]")
    elif key and quote and not source_has_quote(root, key, quote):
        rep.block(f"{where}: quote not found in literature/text/{key}.txt: misquotation or wrong source [C102]")
    elif quote and not key:
        rep.block(f"{where}: a quote needs the evidence_citekey it comes from [C102]")
    decision, note = r.get("owner_decision", "").strip().lower(), r.get("owner_note", "")
    if sev in NEEDS_OWNER_NOTE and (decision not in DECISIONS or len(set(note.lower().split())) < MIN_OWNER_NOTE_WORDS):
        rep.block(f"{where}: {sev} needs the owner's own decision ({'|'.join(DECISIONS)}) and a note of >= "
                  f"{MIN_OWNER_NOTE_WORDS} different words; it cannot be acknowledged in bulk [C102]")
    elif sev == "MINOR" and decision not in DECISIONS + (BULK_ACK,):
        pending.append(r.get("id", "") or where)


def to_work_in(root: Path) -> List[Dict[str, str]]:
    """The BLOCKER and MAJOR rows the researcher accepted: each must be in PROPOSAL.md before it is locked."""
    return [r for r in read_csv(root / SUGGESTIONS) if r.get("severity") in NEEDS_OWNER_NOTE
            and r.get("owner_decision", "").strip().lower() in {"accept", "modify"}]


def proposal_findings(root: Path, state: dict, entries: List[dict]) -> Tuple[Report, List[str]]:
    """Track integrity and the track's checks before approval, and the MINOR rows `rosctl approve proposal` may
    acknowledge. The gate and the approval both call this, so neither can run on a conflicting track."""
    rep, pending = Report("proposal loop"), []
    for p in track_problems(root, state, entries):
        rep.block(p)
    track = project_track(state)
    if track == "A":
        rep.extend(check_track_a(root))
    elif track == "B":
        rep.extend(check_report(root))
        rows, pending = suggestion_rows(root)
        rep.extend(rows)
        todo, report = to_work_in(root), latest_report(root)
        if todo and report and lock_shas(root)[0][:12] in read_text(report):
            rep.block(f"the researcher accepted {len(todo)} BLOCKER/MAJOR suggestion(s) ({', '.join(r.get('id', '') for r in todo[:6])}), but "
                      f"PROPOSAL.md is still the text {report.name} judged: work them in [C102]")
    return rep, pending


def approval_problems(root: Path, state: dict, entries: List[dict]) -> List[str]:
    """Why the recorded proposal approval does not hold now ([] when it does). [C101]"""
    appr = state.get("proposal_approval")
    if not appr:
        return ["PROPOSAL.md is not approved: after the suggestion round the owner runs `rosctl approve proposal` in a "
                "real terminal; protocol cannot start before it [C101]"]
    entry = next((e for e in entries if e.get("event") == "approve-proposal" and e.get("hash") == appr.get("manifest")),
                 None)
    if entry is None or entry.get("proposal_sha256") != appr.get("sha256"):
        return ["the proposal approval has no matching STAGE_MANIFEST entry (edited by hand): the owner re-runs "
                "`rosctl approve proposal` [C101]"]
    out = []
    proposal, suggestions = lock_shas(root)
    rnd = int(appr.get("round") or 1)
    if proposal != appr["sha256"] or suggestions != entry.get("suggestions_sha256", ""):
        changed = PROPOSAL if proposal != appr["sha256"] else SUGGESTIONS
        out.append(f"{changed} changed after the owner approved round {rnd} (PROPOSAL.md sha256 {appr['sha256'][:12]} "
                   f"-> {proposal[:12] or 'missing'}): the approval is void and round {rnd + 1} is open. Run `rosctl "
                   f"change {changed} --reason \"...\"`, then the owner re-runs `rosctl approve proposal` [C101]")
    if not any(r.get("event") == "approve" and r.get("round") == str(rnd) and r.get("proposal_sha256") == appr["sha256"]
               for r in read_csv(root / ROUNDS)):
        out.append(f"{ROUNDS} has no approve row for round {rnd} with the approved sha256 (ledger edited) [C101]")
    return out


def check_proposal_lock(root: Path, state: dict, entries: List[dict]) -> Report:
    """Protocol (and every later gate) needs the approved, unchanged proposal. [C101, C102]"""
    rep = Report("proposal lock")
    findings, pending = proposal_findings(root, state, entries)
    rep.extend(findings)
    if pending:
        rep.block(f"{len(pending)} MINOR suggestion(s) have no decision ({', '.join(pending[:5])}): the owner "
                  f"acknowledges them in bulk at `rosctl approve proposal` [C102]")
    for p in approval_problems(root, state, entries):
        rep.block(p)
    return rep


def append_round(root: Path, rnd: int, event: str, note: str, report: str = "") -> None:
    import rosauto  # rosauto owns the CSV helpers
    proposal, suggestions = lock_shas(root)
    rosauto.append_row(root / ROUNDS, ROUNDS_HEADER, {
        "round": str(rnd), "timestamp_utc": now_utc(), "event": event, "proposal_sha256": proposal,
        "suggestions_sha256": suggestions, "report": report, "by": "researcher", "note": note})


def reopen_if_changed(root: Path, state: dict, note: str) -> Optional[int]:
    """Drop an approval whose files changed and log the new open round; the round number, or None if nothing to do."""
    appr = state.get("proposal_approval")
    if not appr or (appr.get("sha256"), appr.get("suggestions_sha256", "")) == lock_shas(root):
        return None
    state.pop("proposal_approval")
    rnd = int(appr.get("round") or 1) + 1
    append_round(root, rnd, "reopen", note)
    return rnd


def next_round(root: Path) -> int:
    """Round an approval now closes. A last row 'approve' whose files have since changed means the proposal was
    edited without `rosctl change`: that round is logged as re-opened first."""
    rows = read_csv(root / ROUNDS)
    if not rows:
        return 1
    last, rnd = rows[-1], int(rows[-1].get("round") or 1)
    if last.get("event") == "approve" and (last.get("proposal_sha256"), last.get("suggestions_sha256", "")) != lock_shas(root):
        append_round(root, rnd + 1, "reopen", "files changed after approval without `rosctl change`")
        return rnd + 1
    return rnd


def acknowledge_minor(root: Path, ids: List[str], rnd: int) -> None:
    """Bulk acknowledgement of MINOR rows the owner did not decide one by one; BLOCKER/MAJOR rows are never touched."""
    path = root / SUGGESTIONS
    with rosio.open_csv(path) as fh:
        reader = csv.DictReader(fh)
        header, rows = list(reader.fieldnames or []), list(reader)
    for r in rows:
        if r.get("severity") == "MINOR" and r.get("id") in ids:
            r["owner_decision"], r["owner_note"] = BULK_ACK, f"bulk-acknowledged by the owner at approval of round {rnd}"
    with atomic_open(path) as fh:
        w = csv.DictWriter(fh, fieldnames=header, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def status_lines(root: Path, state: dict, entries: List[dict]) -> List[str]:
    track = project_track(state)
    rows = read_csv(root / SUGGESTIONS)
    rounds = read_csv(root / ROUNDS)
    open_major = [r.get("id", "") for r in rows if r.get("severity") in NEEDS_OWNER_NOTE
                  and r.get("owner_decision", "").strip().lower() not in DECISIONS]
    problems = approval_problems(root, state, entries)
    report = latest_report(root)
    return [f"Track: {track or 'not declared'} ({TRACKS.get(track, 'add Proposal track: A | B to the Metadata')})",
            f"Rounds logged: {len(rounds)} rows in {ROUNDS}; latest round {rounds[-1].get('round') if rounds else 'none'}",
            f"Latest suggestion report: {report.relative_to(root) if report else 'none'}",
            f"Suggestions: {len(rows)} (" + ", ".join(f"{s} {sum(r.get('severity') == s for r in rows)}"
                                                       for s in SEVERITIES) + ")",
            f"BLOCKER/MAJOR without the owner's decision: {', '.join(open_major) or 'none'}",
            f"PROPOSAL.md sha256: {lock_shas(root)[0][:16] or 'missing'}",
            "Approval: " + ("valid" if not problems else problems[0])]

