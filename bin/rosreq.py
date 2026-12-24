"""Journal requirements (P10): saved guide pages, submission/REQUIREMENTS.csv, the reporting-guideline registry,
manuscript declarations and `rosctl journal discover|save`. [C105, C106, C107, C108]

Every rule is read from the journal's own saved pages: a required, optional or prohibited rule carries a verbatim
quote found in one saved guide page; a not-applicable rule is either quoted (the guide excludes it) or checked as
absent from every guide page and every saved exemplar article by heading and policy-phrase matching, never by a bare
substring (the verb "highlights" in a sentence is not a Highlights section).
"""
from __future__ import annotations

import csv
import hashlib
import html
import json
import re
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import rosio  # noqa: E402
import rosbase  # noqa: E402

ROS_ROOT = Path(__file__).resolve().parent.parent
ELEMENTS_CSV = ROS_ROOT / "core/SUBMISSION_ELEMENTS.csv"
GUIDELINES_CSV = ROS_ROOT / "core/GUIDELINES.csv"

GUIDE_GLOB = "GUIDE_FOR_AUTHORS.*"  # the single-file guide of earlier versions still counts
GUIDE_DIR = "submission/guide"
EXEMPLAR_DIR = "submission/exemplars"
SOURCES_NAME = "SOURCES.csv"
SOURCES_HEADER = ["file", "url", "retrieved_utc", "http_status", "sha256", "bytes"]
MIN_GUIDE_BYTES = 1000  # the single-file guide (unchanged from v2)
MIN_PAGE_BYTES = 200  # one page of a multi-page guide (an AI-policy page can be short)
READABLE = (".txt", ".html", ".htm", ".md")

REQUIREMENTS = "submission/REQUIREMENTS.csv"
REQ_HEADER = ["rule_id", "element", "status", "source", "quote", "evidence", "checked_by"]
QUOTED = ("required", "optional", "prohibited")
NOT_APPLICABLE = "not-applicable"
STATUSES = QUOTED + (NOT_APPLICABLE,)
ABSENT = "absent_in_guide_and_exemplars"
MIN_QUOTE_WORDS = 3
MIN_EXEMPLAR_TEXTS = 2
DECLARATION = "declaration"

EXEMPLARS = "submission/EXEMPLARS.csv"
EXEMPLAR_HEADER = ["doi", "title", "publication_date", "type", "oa_url", "license"]
DISCOVERY_RAW = "submission/discovery_raw"
ARTICLE_TYPES = ("article", "review")
MIN_EXEMPLARS = 3
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,59}$")

CREDIT_ROLES = ("Conceptualization", "Data curation", "Formal analysis", "Funding acquisition", "Investigation",
                "Methodology", "Project administration", "Resources", "Software", "Supervision", "Validation",
                "Visualization", "Writing - original draft", "Writing - review & editing")

TAG = "[C105]"
Fetch = Callable[[str, Dict[str, str]], Tuple[int, str]]
FetchBytes = Callable[[str, Dict[str, str]], Tuple[int, bytes]]

# ----------------------------------------------------------------------------- text

_PUNCT = {ord(c): "-" for c in "‐‑‒–—−"}
_PUNCT.update({ord("‘"): "'", ord("’"): "'", ord("“"): '"', ord("”"): '"', ord(" "): " "})


def flat(text: str) -> str:
    """Whitespace, typographic quotes and dashes normalised; case and wording kept (a quote must still be verbatim)."""
    return " ".join(html.unescape(text).translate(_PUNCT).split())


def html_text(raw: str) -> str:
    """Visible text of an HTML page with one line per block; <hN> becomes a '# ' heading line."""
    t = re.sub(r"<(script|style|noscript)\b.*?</\1\s*>", " ", raw, flags=re.S | re.I)
    t = re.sub(r"<h[1-6]\b[^>]*>", "\n# ", t, flags=re.I)
    t = re.sub(r"</?(?:h[1-6]|p|div|li|br|tr|section|article|dt|dd|ul|ol|table)\b[^>]*>", "\n", t, flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return "\n".join(" ".join(line.split()) for line in t.splitlines() if line.strip())


def page_text(path: Path) -> str:
    raw = path.read_text(encoding="utf-8", errors="replace")
    return html_text(raw) if path.suffix.lower() in (".html", ".htm") else raw


def _pages(folder: Path, min_bytes: int) -> List[Path]:
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir()
                  if p.is_file() and p.name != SOURCES_NAME and not p.name.startswith(".") and p.stat().st_size > min_bytes)


def guide_files(root: Path) -> List[Path]:
    """The saved guide: submission/GUIDE_FOR_AUTHORS.* and/or the pages under submission/guide/."""
    single = sorted(g for g in (root / "submission").glob(GUIDE_GLOB) if g.stat().st_size > MIN_GUIDE_BYTES)
    return single + _pages(root / GUIDE_DIR, MIN_PAGE_BYTES)


def readable_texts(root: Path, files: Sequence[Path]) -> Dict[str, str]:
    # a web page and its plain-text copy are one page, not two
    return {p.relative_to(root).as_posix(): page_text(p) for p in files if p.suffix.lower() in READABLE
            and not (p.suffix.lower() in (".html", ".htm") and p.with_suffix(".txt") in files)}


def exemplar_texts(root: Path) -> Dict[str, str]:
    return readable_texts(root, _pages(root / EXEMPLAR_DIR, MIN_PAGE_BYTES))


# ----------------------------------------------------------------------------- heading and policy-term matching

MAX_HEADING_WORDS = 8
_POLICY_AFTER = (r"(?:\s+\w+){0,3}?\s+(?:is|are|must|should|shall|will)\s+(?:not\s+)?(?:be\s+)?"
                 r"(?:required|mandatory|optional|encouraged|permitted|accepted|allowed|needed|prohibited|included|"
                 r"provided|submitted|supplied|limited)\b")
_POLICY_BEFORE = r"\b(?:include|provide|submit|supply|add|prepare)\s+(?:a|an|the)?\s*(?:\w+\s+){0,2}?"


def _term(term: str) -> str:
    return r"\b" + r"[\s-]+".join(re.escape(w) for w in term.split()) + r"\b"


def _heading(line: str) -> str:
    """The heading text of a line, or '' for prose. A heading is a '#' line or a short capitalised line that does not
    end like a sentence."""
    s = line.strip().strip("*_ ").strip()
    if s.startswith("#"):
        return s.lstrip("#").strip()
    if s and (s[0].isupper() or s[0].isdigit()) and len(s.split()) <= MAX_HEADING_WORDS and not s.endswith((".", ",", ";")):
        return s
    return ""


def mentions(text: str, terms: Sequence[str]) -> str:
    """The first heading, 'Term:' label line or policy sentence naming one of the terms, or '' when absent."""
    pats = [re.compile(_term(t), re.I) for t in terms]
    for line in text.splitlines():
        head = _heading(line)
        label = re.match(r"^\W*(?:\d+(?:\.\d+)*\.?\s*)?([^:]{1,60}):", line.strip())
        lab = label.group(1).strip().strip("*_ ") if label else ""
        for p in pats:
            if (head and p.search(head)) or (lab and p.match(lab)):
                return line.strip()[:120]
    for sentence in re.split(r"(?<=[.!?])\s+", flat(text)):
        for t in terms:
            if re.search(_term(t) + _POLICY_AFTER, sentence, re.I) or re.search(_POLICY_BEFORE + _term(t), sentence, re.I):
                return sentence[:120]
    return ""


# ----------------------------------------------------------------------------- registries

def load_elements(path: Path = ELEMENTS_CSV) -> Dict[str, Tuple[str, List[str]]]:
    """core/SUBMISSION_ELEMENTS.csv: the seed checklist, {element: (group, terms)}. Malformed rows stop rosctl."""
    out: Dict[str, Tuple[str, List[str]]] = {}
    with rosio.open_csv(path) as fh:
        for row in csv.DictReader(fh):
            terms = [t.strip().lower() for t in (row.get("terms") or "").split(";") if t.strip()]
            if not row.get("element") or not terms or row["element"] in out:
                raise ValueError(f"{path.name}: bad or duplicate row {row}")
            out[row["element"]] = (row.get("group", ""), terms)
    return out


def load_guidelines(path: Path = GUIDELINES_CSV) -> List[Dict[str, str]]:
    """core/GUIDELINES.csv: reporting guidelines verified at their primary source. Malformed rows stop rosctl."""
    with rosio.open_csv(path) as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        bad = [k for k in ("guideline", "current", "official_url", "evidence_url", "evidence", "verified_on") if not r.get(k)]
        if bad or not r["official_url"].startswith("https://") or not re.match(r"^\d{4}-\d{2}-\d{2}$", r["verified_on"]):
            raise ValueError(f"{path.name}: row {r.get('current')!r} needs an https official URL, evidence and a "
                             f"YYYY-MM-DD verified_on (missing: {bad})")
    return rows


def _label(label: str) -> str:
    return r"(?<![\w+])" + r"[\s\-‐-—]*".join(re.escape(w) for w in re.split(r"[\s\-]+", label)) + r"(?![\w+])"


def superseded_named(text: str, guidelines: Sequence[Dict[str, str]]) -> List[str]:
    """Superseded guideline versions named without the current one. [C106]"""
    out = []
    for g in guidelines:
        for old in [s.strip() for s in g.get("supersedes", "").split(";") if s.strip()]:
            if not re.search(_label(old), text, re.I):
                continue
            rest = re.sub(_label(old), " ", text, flags=re.I)
            if not re.search(_label(g["current"]), rest, re.I):
                out.append(f"names {old}, which {g['current']} supersedes (core/GUIDELINES.csv, verified "
                           f"{g['verified_on']} at {g['official_url']}): use the current checklist [C106]")
    return out


# ----------------------------------------------------------------------------- REQUIREMENTS.csv

def _quote_problem(row: Dict[str, str], guides: Dict[str, str], unreadable: Sequence[str]) -> str:
    source, quote = row.get("source", "").strip(), row.get("quote", "").strip()
    if source in unreadable:
        return f"source {source} cannot be read: save a .txt or .html copy of that page under {GUIDE_DIR}/"
    if source not in guides:
        return (f"source '{source}' is not a saved guide page ({', '.join(sorted(guides)) or 'none saved'}); "
                "exemplars show practice, only the guide states rules")
    if len(quote.split()) < MIN_QUOTE_WORDS:
        return f"needs a verbatim quote of >= {MIN_QUOTE_WORDS} words from {source}"
    if flat(quote) not in flat(guides[source]):
        return f"quote is not found verbatim in {source}: copy it from the page, never paraphrase or recall it"
    return ""


def _absence_problem(element: str, terms: Sequence[str], guides: Dict[str, str], unreadable: Sequence[str],
                     exemplars: Dict[str, str]) -> str:
    if unreadable:
        return f"absence cannot be checked in {', '.join(unreadable)}: save a .txt or .html copy"
    if len(exemplars) < MIN_EXEMPLAR_TEXTS:
        return (f"absence needs >= {MIN_EXEMPLAR_TEXTS} saved exemplar articles in {EXEMPLAR_DIR}/ "
                f"(rosctl journal discover, then rosctl journal save <oa_url> --to exemplar --name <name>)")
    for rel, text in {**guides, **exemplars}.items():
        hit = mentions(text, terms)
        if hit:
            return f"'{element}' is named in {rel} ('{hit}'): it is not absent; record its status with a guide quote"
    return ""


_RULE_WORDS = re.compile(r"\b(must|should|shall|required?|mandatory|optional|encouraged?|recommended?|please|not possible|"
                         r"allowed|accepted|asked|need(?:s|ed)?|include[ds]?|limited)\b", re.I)


def suggest_quote(terms: Sequence[str], guides: Dict[str, str]) -> Tuple[str, str]:
    """(source, sentence): the guide sentence that most looks like a rule about one of the terms, or ('', '')."""
    best: Tuple[int, str, str] = (0, "", "")
    pats = [re.compile(_term(t), re.I) for t in terms]
    for source, text in sorted(guides.items()):
        for line in text.splitlines():
            for sentence in re.split(r"(?<=[.!?;])\s+", flat(line)):
                words = len(sentence.split())
                if words < MIN_QUOTE_WORDS or not any(p.search(sentence) for p in pats):
                    continue
                score = 1 + 4 * bool(_RULE_WORDS.search(sentence)) + 2 * (6 <= words <= 60) + bool(
                    any(p.match(sentence) for p in pats))
                if score > best[0]:
                    best = (score, source, sentence)
    return best[1], best[2]


def suggest_requirements(root: Path) -> Tuple[int, int, int]:
    """Add a draft row for every element that has none: the quote is copied from the saved guide, and `status` and
    `checked_by` stay empty, so the gate stays closed until somebody has read it. (quoted, absent, to search by hand)"""
    import rosauto  # owns the CSV helpers
    guides = readable_texts(root, guide_files(root))
    if not guides:
        raise ValueError(f"no readable guide page under {GUIDE_DIR}/: first rosctl journal save <url> --to guide --name <page>")
    exemplars, path = exemplar_texts(root), root / REQUIREMENTS
    have = rosbase.read_csv(path)
    done, n, counts = {r.get("element", "").strip() for r in have}, len(have), [0, 0, 0]
    for element, (_, terms) in load_elements().items():
        if element in done:
            continue
        n += 1
        source, quote = suggest_quote(terms, guides)
        absent = not quote and not _absence_problem(element, terms, guides, [], exemplars)
        counts[0 if quote else 1 if absent else 2] += 1
        rosauto.append_row(path, REQ_HEADER, {
            "rule_id": f"R{n:02d}", "element": element, "status": "", "source": source, "quote": quote, "evidence": "",
            "checked_by": ""})
    return counts[0], counts[1], counts[2]


def check_requirements(rows: Sequence[Dict[str, str]], guides: Dict[str, str], unreadable: Sequence[str],
                       exemplars: Dict[str, str], elements: Dict[str, Tuple[str, List[str]]]) -> List[str]:
    """Every seed element has a rule read from the saved guide; quotes verbatim, absences verified. [C105]"""
    if not rows:
        return [f"{REQUIREMENTS} has no rows: one row per element of core/SUBMISSION_ELEMENTS.csv "
                f"({', '.join(REQ_HEADER)}) {TAG}"]
    missing_cols = [c for c in REQ_HEADER if c not in rows[0]]
    if missing_cols:
        return [f"{REQUIREMENTS} lacks columns {', '.join(missing_cols)} {TAG}"]
    out, seen = [], set()
    for n, row in enumerate(rows, 2):
        rid, element, status = row["rule_id"].strip(), row["element"].strip(), row["status"].strip().lower()
        where = f"{REQUIREMENTS} line {n} ({rid or 'no rule_id'}, {element or 'no element'})"
        problem = ""
        if not rid or rid in seen:
            problem = "rule_id is empty or repeated"
        elif not element:
            problem = "element is empty"
        elif status not in STATUSES:
            problem = f"status must be one of {', '.join(STATUSES)}"
        elif not row["checked_by"].strip():
            problem = "checked_by is empty (who read the guide)"
        elif status in QUOTED or row["quote"].strip():
            problem = _quote_problem(row, guides, unreadable)
        elif row["evidence"].strip() != ABSENT:
            problem = f"not-applicable needs evidence '{ABSENT}' or a guide quote that excludes it"
        else:
            terms = elements.get(element, ("", [element.replace("-", " ")]))[1]
            problem = _absence_problem(element, terms, guides, unreadable, exemplars)
        seen.add(rid)
        if problem:
            out.append(f"{where}: {problem} {TAG}")
    covered = {r["element"].strip() for r in rows}
    for element in elements:
        if element not in covered:
            out.append(f"{REQUIREMENTS}: no rule for '{element}' (core/SUBMISSION_ELEMENTS.csv); read the guide "
                       f"and record required, optional, prohibited or not-applicable {TAG}")
    return out


# ----------------------------------------------------------------------------- declarations

def _role_key(text: str) -> str:
    t = text.lower().replace("&", "and").replace("isation", "ization")
    return re.sub(r"[^a-z]", "", t)


_ROLE_KEYS = {_role_key(r) for r in CREDIT_ROLES}


def credit_problems(section: str) -> List[str]:
    """Contribution items that are not one of the 14 CRediT roles ('Name: Role, Role' or 'Role: names'). [C108]"""
    out = []
    structured = False
    for line in section.splitlines():
        line = re.sub(r"^\s*[-*+]\s*", "", line).strip()
        for seg in re.split(r";\s*(?=[^;:]*:)", line):
            if ":" not in seg:
                continue
            structured = True
            left, right = seg.split(":", 1)
            if _role_key(left) in _ROLE_KEYS:
                continue
            for item in re.split(r"[,;]", right):
                item = re.sub(r"^\s*and\s+", "", item.strip()).rstrip(". ").strip()
                if item and _role_key(item) not in _ROLE_KEYS:
                    out.append(f"'{item}' is not a CRediT role (use: {'; '.join(CREDIT_ROLES)}) [C108]")
    if not structured:
        out.append(f"author contributions must list official CRediT roles in 'Author: Role, Role' or 'Role: Authors' form "
                   f"(roles: {'; '.join(CREDIT_ROLES)}) [C108]")
    return out


def _section(text: str, terms: Sequence[str]) -> Optional[str]:
    """Body under the first markdown heading naming one of the terms, or None."""
    pats = [re.compile(_term(t), re.I) for t in terms]
    hits = list(re.finditer(r"^#{1,6}\s*(.+?)\s*$", text, re.M))
    for i, h in enumerate(hits):
        if any(p.search(h.group(1)) for p in pats):
            end = hits[i + 1].start() if i + 1 < len(hits) else len(text)
            return text[h.end():end]
    return None


BLIND_TOKENS = ("blinded", "redacted", "anonymized", "anonymised", "omitted for peer review", "removed for review")


def is_redacted(body: str) -> bool:
    low = (body or "").lower()
    return any(tok in low for tok in BLIND_TOKENS)


def check_declarations(rows: Sequence[Dict[str, str]], manuscript: str,
                       elements: Dict[str, Tuple[str, List[str]]], title_page: Optional[str] = None,
                       skip: Sequence[str] = ()) -> List[str]:
    """Statements the journal requires are present as sections, prohibited ones absent, CRediT roles exact. [C108]
    `title_page` is given for a double-blind journal: a required statement may then be redacted in the manuscript
    ('[Redacted for double-blind review]', as C137 demands) when the full statement is in submission/TITLE_PAGE.md,
    where it is checked instead (CRediT roles too). A redaction with no full statement there still fails."""
    out = []
    for row in rows:
        element, status = row.get("element", "").strip(), row.get("status", "").strip().lower()
        group, terms = elements.get(element, ("", []))
        if group != DECLARATION or status not in ("required", "prohibited") or element in skip:
            continue
        body = _section(manuscript, terms)
        if title_page is not None and status == "required" and body is not None and is_redacted(body):
            full = _section(title_page, terms)
            if full is None or is_redacted(full) or not full.strip():
                out.append(f"'{element}' is redacted for double-blind review, but submission/TITLE_PAGE.md has no full "
                           f"'{terms[0].title()}' section to replace it [C108, C137]")
            elif element == "author-contributions":
                out.extend(f"submission/TITLE_PAGE.md: {msg}" for msg in credit_problems(full))
            continue
        if status == "required" and body is None:
            out.append(f"this journal requires a '{element}' statement ({REQUIREMENTS} {row.get('rule_id')}); add a "
                       f"manuscript section headed e.g. '{terms[0].title()}' [C108]")
        elif status == "prohibited" and body is not None:
            out.append(f"the journal does not allow a '{element}' section ({REQUIREMENTS} {row.get('rule_id')}) [C108]")
        elif status == "required" and element == "author-contributions":
            out.extend(credit_problems(body or ""))
    return out


# ----------------------------------------------------------------------------- discovery and saving

def _get_json(url: str, fetch: Fetch) -> dict:
    status, body = fetch(url, {"Accept": "application/json"})
    if status != 200:
        raise RuntimeError(f"OpenAlex returned HTTP {status or 'no answer'} for {url}")
    try:
        data = json.loads(body)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"OpenAlex answer is not JSON ({exc})") from exc
    if not isinstance(data, dict):
        raise RuntimeError("OpenAlex answer is not a JSON object")
    return data


def _keep_raw(root: Path, stamp: str, name: str, data: dict) -> str:
    raw = root / DISCOVERY_RAW / f"{stamp}_{name}.json"
    raw.parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_write_text(raw, json.dumps(data, indent=1))
    return raw.relative_to(root).as_posix()


def _pick_source(data: dict, journal: str) -> dict:
    want = " ".join(journal.lower().split())
    results = [s for s in data.get("results") or [] if isinstance(s, dict)]
    exact = [s for s in results if want in {" ".join(str(n).lower().split())
                                            for n in [s.get("display_name", "")] + list(s.get("alternate_titles") or [])}]
    if len(exact) == 1:
        return exact[0]
    listed = "; ".join(f"{s.get('display_name')} (ISSN-L {s.get('issn_l')}, {s.get('host_organization_name')})"
                       for s in (exact or results)[:8]) or "none"
    reason = "several journals match exactly" if exact else "no journal matches the name exactly"
    raise ValueError(f"{reason}: {listed}. Use the exact name from the journal's own website; never guess.")


def _exemplar_row(w: dict) -> Dict[str, str]:
    oa = w.get("best_oa_location") or {}
    return {"doi": (w.get("doi") or "").replace("https://doi.org/", ""), "title": w.get("display_name") or "",
            "publication_date": w.get("publication_date") or "", "type": w.get("type") or "",
            "oa_url": oa.get("pdf_url") or oa.get("landing_page_url") or (w.get("open_access") or {}).get("oa_url") or "",
            "license": oa.get("license") or ""}


def discover(root: Path, journal: str, fetch: Fetch, article_type: str = "article", years: int = 2,
             today: Optional[date] = None, topic: str = "") -> Tuple[Dict[str, str], List[Dict[str, str]]]:
    """ISSN, publisher and homepage from OpenAlex, plus recent open-access exemplars of one article type. Raw answers
    are kept under submission/discovery_raw/ and exemplars written to submission/EXEMPLARS.csv. [C107]"""
    if article_type not in ARTICLE_TYPES:
        raise ValueError(f"article type must be one of {', '.join(ARTICLE_TYPES)}")
    if not journal.strip():
        raise ValueError("empty journal name")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    url = "https://api.openalex.org/sources?" + urllib.parse.urlencode({"search": journal, "per-page": "25"})
    data = _get_json(url, fetch)
    raw_sources = _keep_raw(root, stamp, "sources", data)
    src = _pick_source(data, journal)
    sid = str(src.get("id", "")).rsplit("/", 1)[-1]
    since = ((today or date.today()) - timedelta(days=365 * years)).isoformat()
    works_url = "https://api.openalex.org/works?" + urllib.parse.urlencode({
        "filter": f"primary_location.source.id:{sid},is_oa:true,type:{article_type},from_publication_date:{since}"
                  + (f",title.search:{re.sub(r'[,|:]', ' ', topic)}" if topic.strip() else ""),
        "sort": "publication_date:desc", "per-page": "25"})
    works = _get_json(works_url, fetch)
    raw_works = _keep_raw(root, stamp, "works", works)
    rows = [r for r in (_exemplar_row(w) for w in works.get("results") or [] if isinstance(w, dict)) if r["oa_url"]]
    path = root / EXEMPLARS
    path.parent.mkdir(parents=True, exist_ok=True)
    with rosbase.atomic_open(path) as fh:
        w = csv.DictWriter(fh, fieldnames=EXEMPLAR_HEADER, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    info = {"journal": str(src.get("display_name", "")), "issn_l": str(src.get("issn_l") or ""),
            "issn": "; ".join(src.get("issn") or []), "publisher": str(src.get("host_organization_name") or ""),
            "homepage": str(src.get("homepage_url") or ""), "openalex_id": sid, "raw_sources": raw_sources,
            "raw_works": raw_works}
    return info, rows


_META_REFRESH_RE = re.compile(r"<meta\b[^>]*http-equiv\s*=\s*[\"']?refresh[\"']?", re.I)
_BOT_STUB_RE = re.compile(
    r"\b(?:tdm-reservation|verify you are human|attention required!\s*\|\s*cloudflare|"
    r"please enable javascript|access denied|checking your browser)\b",
    re.I,
)


def _html_stub_reason(data: bytes) -> str:
    """Return a non-empty reason if downloaded HTML is a client-side redirect or bot/TDM stub."""
    raw = data.decode("utf-8", errors="replace")
    visible = html_text(raw)
    n_words = len(visible.split())
    if _META_REFRESH_RE.search(raw[:4096]) and n_words < 200:
        return f"HTML redirect stub (<meta http-equiv=\"refresh\">, {n_words} visible words)"
    m = _BOT_STUB_RE.search(raw[:8192])
    if m and n_words < 160:
        return f"HTML access/TDM/bot stub ('{m.group(0)}', {n_words} visible words)"
    return ""


def save_page(root: Path, url: str, to: str, name: str, fetch_bytes: FetchBytes) -> List[Path]:
    """Save one public guide page or exemplar article with its URL, date and SHA-256 in that folder's SOURCES.csv.
    Existing files are never overwritten. A PDF or web page also gets a plain-text copy, so its text can be read and quoted. [C107]"""
    import rosaccess  # owns the HTTP and PDF helpers
    import rosauto  # owns the CSV helpers
    folder = {"guide": GUIDE_DIR, "exemplar": EXEMPLAR_DIR}.get(to)
    if folder is None:
        raise ValueError("--to must be guide or exemplar")
    if not NAME_RE.match(name):
        raise ValueError("--name must be lowercase letters, digits and dashes, e.g. author-guidelines")
    if urllib.parse.urlsplit(url).scheme not in ("http", "https") or rosaccess.is_blocked(url):
        raise ValueError(f"refused URL {url!r}: only public http(s) pages, never shadow libraries")
    status, data = fetch_bytes(url, {"Accept": "text/html,application/pdf,text/plain;q=0.9,*/*;q=0.5"})
    if status != 200 or not data:
        raise RuntimeError(f"HTTP {status or 'no answer'} for {url}. If the page needs a browser or a login, open it "
                           f"yourself and save it (File > Save As, plus a .txt copy) into {folder}/")
    head = data[:2048].lower()
    ext = ".pdf" if data.startswith(b"%PDF-") else ".html" if (b"<html" in head or b"<!doctype" in head) else ".txt"
    if ext == ".html":
        stub_reason = _html_stub_reason(data)
        if stub_reason:
            raise RuntimeError(
                f"refused {stub_reason} from {url}. Open the page in your own browser and save it "
                f"(File > Save As, plus a .txt copy) into {folder}/"
            )
    target = root / folder / f"{name}{ext}"
    sidecar = target.with_suffix(".txt") if ext != ".txt" else None  # readable copy: quotes are taken from plain text
    if target.exists():
        raise ValueError(f"{target.relative_to(root).as_posix()} exists; choose another --name (saved pages are never overwritten)")
    if sidecar is not None and sidecar.exists():
        raise ValueError(f"{sidecar.relative_to(root).as_posix()} exists; choose another --name (saved pages are never overwritten)")
    target.parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_write_bytes(target, data)
    written = [target]
    if sidecar is not None:
        text = rosaccess.pdf_to_text(data) if ext == ".pdf" else html_text(data.decode("utf-8", errors="replace"))
        if text.strip():
            rosio.atomic_write_text(sidecar, text)
            written.append(sidecar)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        for p in written:
            rosauto.append_row(root / folder / SOURCES_NAME, SOURCES_HEADER, {
                "file": p.name, "url": url, "retrieved_utc": stamp, "http_status": str(status),
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "bytes": str(p.stat().st_size)})
    except OSError:  # a page without its row could never be saved again
        for p in written:
            p.unlink()
        raise
    return written
