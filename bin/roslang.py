"""Academic language linter and Stage 0 writing_profile verifier [C130, E145-E150].

Enforces researcher-fixed writing settings (`writing_profile` at Stage 0) and
academic language quality across English and Bangla manuscripts without ever
rewriting text silently — every hit reports `file:line` and a concrete fix.

Stdlib only. Python >= 3.9.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from rosbase import (
    ARGUMENT_MAP,
    CITE_RE,
    Report,
    find_section,
    load_state,
    read_csv,
    read_text,
    split_sections,
)


def _body_without_references(text: str) -> str:
    m = re.search(r"^##\s+references\b.*$", text, re.I | re.M)
    return text[: m.start()] if m else text


def _manuscript_files(root: Path) -> List[Path]:
    mdir = root / "manuscript"
    if not mdir.is_dir():
        return []
    return sorted(p for p in mdir.glob("*.md") if p.is_file() and not p.name.startswith("_")
                  and p.name.lower() != Path(ARGUMENT_MAP).name.lower())

REQUIRED_PROFILE_FIELDS = (
    "author_count",
    "manuscript_language",
    "english_variant",
    "discipline_style",
    "voice_preference",
)
GUIDE_AUDIT_FIELDS = (
    "guide_language",
    "guide_english_variant",
    "guide_voice_person",
    "guide_tense",
    "guide_abbreviations",
    "guide_units",
)
VALID_STYLES = ("stem", "social science", "humanities", "journal-defined")
VALID_VOICES = ("journal default", "active", "mostly passive", "passive")
CAUSAL_DESIGN_RE = re.compile(
    r"\b(?:randomi[sz]ed\s+controlled|RCT|randomi[sz]ed\s+experiment|causal\s+inference|"
    r"instrumental\s+variable|difference-in-differences|regression\s+discontinuity|"
    r"mendelian\s+randomi[sz]ation|propensity\s+score\s+matching|experimental\s+manipulation|"
    r"controlled\s+field\s+experiment)\b",
    re.I,
)

# --------------------------------------------------------------------------- writing_profile parsing & checks

_BULLET_PATTERNS = {
    "author_count": re.compile(r"^\s*[-*]\s*\*\*Author\s+count:\*\*\s*(.+)$", re.I | re.M),
    "manuscript_language": re.compile(r"^\s*[-*]\s*\*\*Manuscript\s+language:\*\*\s*(.+)$", re.I | re.M),
    "english_variant": re.compile(r"^\s*[-*]\s*\*\*English\s+variant:\*\*\s*(.+)$", re.I | re.M),
    "discipline_style": re.compile(r"^\s*[-*]\s*\*\*Discipline\s+style:\*\*\s*(.+)$", re.I | re.M),
    "voice_preference": re.compile(r"^\s*[-*]\s*\*\*Voice\s+preference:\*\*\s*(.+)$", re.I | re.M),
    "guide_url": re.compile(r"^\s*[-*]\s*\*\*Journal\s+language\s+guide\s+URL:\*\*\s*(.+)$", re.I | re.M),
    "guide_language": re.compile(r"^\s*[-*]\s*\*\*Guide\s*[—–-]\s*language:\*\*\s*(.+)$", re.I | re.M),
    "guide_english_variant": re.compile(r"^\s*[-*]\s*\*\*Guide\s*[—–-]\s*US/UK\s+English:\*\*\s*(.+)$", re.I | re.M),
    "guide_voice_person": re.compile(r"^\s*[-*]\s*\*\*Guide\s*[—–-]\s*voice\s+and\s+person:\*\*\s*(.+)$", re.I | re.M),
    "guide_tense": re.compile(r"^\s*[-*]\s*\*\*Guide\s*[—–-]\s*tense:\*\*\s*(.+)$", re.I | re.M),
    "guide_abbreviations": re.compile(r"^\s*[-*]\s*\*\*Guide\s*[—–-]\s*abbreviations:\*\*\s*(.+)$", re.I | re.M),
    "guide_units": re.compile(r"^\s*[-*]\s*\*\*Guide\s*[—–-]\s*units:\*\*\s*(.+)$", re.I | re.M),
}
_PRIMARY_JOURNAL_LINE = re.compile(r"^\s*[-*]\s*\*\*Primary\s+target\s+journal:\*\*\s*([^;\n]+)", re.I | re.M)
_PRIMARY_JOURNAL_URL = re.compile(r"^\s*[-*]\s*\*\*Primary\s+target\s+journal:\*\*[^\n]*(https?://\S+)", re.I | re.M)
_PROFILE_JOURNAL_LINE = re.compile(r"^\s*[-*]\s*\*{0,2}Journal\s*:\*{0,2}\s*([^\n(]+)", re.I | re.M)


def _clean_val(raw: str) -> str:
    val = raw.strip()
    if re.search(r"<[^>\n]{2,}>", val):
        return ""
    return val


def _extract_primary_journal(text: str) -> Tuple[str, str]:
    m_name = _PRIMARY_JOURNAL_LINE.search(text)
    m_url = _PRIMARY_JOURNAL_URL.search(text)
    name = m_name.group(1).strip().rstrip(".,;") if m_name else ""
    url = m_url.group(1).strip().rstrip(").,;") if m_url else ""
    return _clean_val(name), url


def parse_writing_profile(proposal_text: str) -> Dict[str, str]:
    """Parse Writing Profile fields from PROPOSAL.md Metadata / Writing Profile block."""
    meta = find_section(split_sections(proposal_text), "metadata") or proposal_text
    out: Dict[str, str] = {}
    for key, rx in _BULLET_PATTERNS.items():
        m = rx.search(meta)
        if m:
            val = _clean_val(m.group(1))
            if val:
                out[key] = val
    journal, url = _extract_primary_journal(meta)
    if journal:
        out["journal"] = journal
    if url and not out.get("guide_url"):
        out["guide_url"] = url
    return out


def author_mode(profile: Dict[str, str]) -> str:
    raw = (profile.get("author_count") or "").strip().lower()
    if raw.startswith("single") or raw == "1":
        return "single"
    if raw.startswith("multiple") or (raw.isdigit() and int(raw) > 1):
        return "multiple"
    return ""


def norm_english_variant(profile: Dict[str, str]) -> str:
    raw = (profile.get("english_variant") or "").strip().lower()
    if raw in {"us", "us english", "american", "american english"}:
        return "US"
    if raw in {"uk", "uk english", "british", "british english"}:
        return "UK"
    if raw in {"not applicable", "n/a", "na", "none"}:
        return "N/A"
    return ""


def is_english_manuscript(profile: Dict[str, str]) -> bool:
    lang = (profile.get("manuscript_language") or "English").strip().lower()
    return lang.startswith("eng")


def is_bangla_manuscript(profile: Dict[str, str], text: str = "") -> bool:
    lang = (profile.get("manuscript_language") or "").strip().lower()
    if any(tok in lang for tok in ("bangla", "bengali", "বাংলা")):
        return True
    return bool(re.search(r"[\u0980-\u09FF]{3,}", text))


def validate_writing_profile(profile: Dict[str, str], *, require_guide_audit: bool = False) -> List[str]:
    """Return blocking errors for an incomplete or inconsistent writing_profile. [C130, E146, E147]"""
    errs: List[str] = []
    for f in REQUIRED_PROFILE_FIELDS:
        val = (profile.get(f) or "").strip()
        if not val or "unknown" in val.lower() or re.search(r"<[^>\n]+>", val):
            errs.append(f"writing_profile missing required field '{f}' (fill in PROPOSAL.md or `rosctl writing-profile set`) [C130, E146]")
    if errs:
        return errs
    amode = author_mode(profile)
    if not amode:
        errs.append(f"writing_profile.author_count '{profile['author_count']}' must start with 'single' or 'multiple' [C130, E146]")
    ev = norm_english_variant(profile)
    if is_english_manuscript(profile) and ev not in {"US", "UK"}:
        errs.append(f"writing_profile.english_variant '{profile['english_variant']}' must be 'US' or 'UK' for English manuscripts [C130, E147]")
    style = (profile.get("discipline_style") or "").strip().lower()
    if not any(style.startswith(v) for v in VALID_STYLES):
        errs.append(
            f"writing_profile.discipline_style '{profile['discipline_style']}' must be STEM, Social science, Humanities, or journal-defined [C130]"
        )
    voice = (profile.get("voice_preference") or "").strip().lower()
    if not any(voice.startswith(v) for v in VALID_VOICES):
        errs.append(
            f"writing_profile.voice_preference '{profile['voice_preference']}' must be 'journal default', 'active \"we\" allowed', or 'mostly passive' [C130]"
        )
    if amode == "single" and voice.startswith("active"):
        errs.append(
            "writing_profile conflict: author_count=single forbids voice_preference='active \"we\" allowed' (no royal 'we') [C130, E146]"
        )
    if require_guide_audit:
        gurl = (profile.get("guide_url") or "").strip()
        if not re.match(r"^https?://\S+", gurl, re.I):
            errs.append("writing_profile.guide_url must be the target journal's official https:// author-guide URL [C130, E147]")
        for gf in GUIDE_AUDIT_FIELDS:
            gv = (profile.get(gf) or "").strip()
            if not gv or gv.lower() == "unknown" or re.search(r"UNKNOWN\s*[—–-]\s*needs\s+researcher", gv, re.I):
                errs.append(
                    f"writing_profile missing journal-guide item '{gf}' (quote the author guide line or write 'not specified in guide') [C130, E147]"
                )
    return errs


def current_target_journal(root: Path) -> str:
    """Primary target journal from submission/JOURNAL_PROFILE.md (if set) else PROPOSAL.md."""
    jp = read_text(root / "submission/JOURNAL_PROFILE.md")
    m = _PROFILE_JOURNAL_LINE.search(jp)
    if m and _clean_val(m.group(1)):
        return _clean_val(m.group(1))
    prop = read_text(root / "PROPOSAL.md")
    return _extract_primary_journal(prop)[0]


def effective_writing_profile(root: Path, state: Optional[dict] = None) -> Dict[str, str]:
    """Merge PROPOSAL.md Writing Profile with human-locked `.ros/state.json['writing_profile']`."""
    state = load_state(root) if state is None else state
    parsed = parse_writing_profile(read_text(root / "PROPOSAL.md"))
    saved = state.get("writing_profile")
    if isinstance(saved, dict) and saved:
        merged = {**parsed, **{k: v for k, v in saved.items() if v != ""}}
        return merged
    return parsed


def _manifest_writing_profile(root: Path) -> Tuple[Optional[dict], List[str]]:
    """Latest hash-chain-verified writing_profile in ledgers/STAGE_MANIFEST.jsonl, plus manifest problems.

    A broken or tampered manifest is reported, never treated as "no profile recorded" (that would fail open)."""
    import rosstages
    entries, problems = rosstages.read_manifest(root)
    if problems:
        return None, list(problems)
    latest = None
    for e in entries:
        if e.get("event") in {"writing-profile", "approve-proposal"} and isinstance(e.get("writing_profile"), dict):
            latest = e["writing_profile"]
    return latest, []


def check_writing_profile(root: Path, state: Optional[dict] = None, *, require_guide_audit: bool = False) -> Report:
    """Verify writing_profile completeness, STAGE_MANIFEST integrity, and target-journal consistency. [C130, E146, E147]"""
    state = load_state(root) if state is None else state
    rep = Report("writing profile")
    profile = effective_writing_profile(root, state)
    for err in validate_writing_profile(profile, require_guide_audit=require_guide_audit):
        rep.block(err)
    saved = state.get("writing_profile") if isinstance(state.get("writing_profile"), dict) else {}
    if state.get("proposal_approval") and saved:
        man_wp, man_problems = _manifest_writing_profile(root)
        if man_problems:
            rep.block("ledgers/STAGE_MANIFEST.jsonl is broken or tampered, so the writing profile cannot be verified: "
                      f"{man_problems[0]} [C130, E146]")
        elif man_wp is not None and man_wp != saved:
            rep.block(
                "state.json writing_profile does not match ledgers/STAGE_MANIFEST.jsonl (hand-edited?): "
                "update only via human-only `rosctl writing-profile set ...` [C130, E146]"
            )
    text = "\n".join(read_text(p) for p in _manuscript_files(root))
    bangla, latin = len(re.findall(r"[\u0980-\u09FF]", text)), len(re.findall(r"[A-Za-z]", text))
    language = (profile.get("manuscript_language") or "English").strip()
    if bangla + latin > 500 and (is_bangla_manuscript(profile) and bangla < latin or is_english_manuscript(profile) and latin < bangla):
        rep.block(f"the writing profile says the manuscript is in {language}, but most of it is in {'English' if latin > bangla else 'Bangla'}: "
                  f"change the text, or the researcher changes the profile (`rosctl writing-profile set --language ...`) [C130, E146]")
    if not is_english_manuscript(profile) and not is_bangla_manuscript(profile):
        rep.warn(f"the language checks know English and Bangla only: for '{language}' a person has to check the language [C130]")
    saved_journal = (saved.get("journal") or "").strip().lower()
    now_journal = current_target_journal(root).strip().lower()
    if saved_journal and now_journal and saved_journal != now_journal:
        rep.block(
            f"target journal changed from '{saved.get('journal')}' to '{current_target_journal(root)}': "
            "re-check writing_profile against the new journal's author guide via `rosctl writing-profile set ...` [C130, E147]"
        )
    return rep


# --------------------------------------------------------------------------- Academic language rules [C130]

SECOND_PERSON_RE = re.compile(r"\b(you|your|yours|yourself|yourselves)\b", re.I)
FIRST_PLURAL_RE = re.compile(r"\b(?:[Ww]e|WE|[Oo]ur|OUR|[Oo]urs|OURS|[Oo]urselves|OURSELVES|us)\b")
FIRST_SINGULAR_RE = re.compile(
    r"(?<!\bType\s)(?<!\bPhase\s)(?<!\bClass\s)(?<!\bStage\s)(?<!\bTable\s)(?<!\bFigure\s)(?<!\bPart\s)"
    r"(?<![A-Za-z0-9\-])I(?![A-Za-z0-9\-])"
)

CONTRACTIONS: Dict[str, str] = {
    "don't": "do not", "doesn't": "does not", "didn't": "did not", "can't": "cannot",
    "won't": "will not", "wouldn't": "would not", "shouldn't": "should not", "couldn't": "could not",
    "isn't": "is not", "aren't": "are not", "wasn't": "was not", "weren't": "were not",
    "haven't": "have not", "hasn't": "has not", "hadn't": "had not", "it's": "it is",
    "that's": "that is", "there's": "there is", "here's": "here is", "we're": "we are",
    "we've": "we have", "we'll": "we will", "we'd": "we would", "they're": "they are",
    "they've": "they have", "they'll": "they will", "let's": "let us",
    "i'm": "I am", "i've": "I have", "i'll": "I will", "i'd": "I would",
}
CONTRACTION_RE = re.compile(
    r"\b(" + "|".join(re.escape(k).replace("'", "['’]") for k in sorted(CONTRACTIONS, key=len, reverse=True)) + r")\b",
    re.I,
)

US_UK_PAIRS: List[Tuple[str, str]] = [
    ("analyze", "analyse"), ("analyzed", "analysed"), ("analyzing", "analysing"),
    ("color", "colour"), ("colors", "colours"), ("colored", "coloured"),
    ("behavior", "behaviour"), ("behaviors", "behaviours"), ("behavioral", "behavioural"),
    ("modeling", "modelling"), ("modeled", "modelled"),
    ("center", "centre"), ("centered", "centred"), ("centers", "centres"),
    ("optimize", "optimise"), ("optimized", "optimised"), ("optimizing", "optimising"),
    ("generalize", "generalise"), ("generalized", "generalised"), ("generalizing", "generalising"),
    ("summarize", "summarise"), ("summarized", "summarised"), ("summarizing", "summarising"),
    ("categorize", "categorise"), ("categorized", "categorised"),
    ("utilize", "utilise"), ("utilized", "utilised"), ("utilizing", "utilising"),
    ("standardize", "standardise"), ("standardized", "standardised"),
    ("parameterize", "parameterise"), ("parameterized", "parameterised"),
    ("characterize", "characterise"), ("characterized", "characterised"),
    ("normalize", "normalise"), ("normalized", "normalised"),
    ("minimize", "minimise"), ("minimized", "minimised"),
    ("maximize", "maximise"), ("maximized", "maximised"),
    ("emphasize", "emphasise"), ("emphasized", "emphasised"),
    ("visualize", "visualise"), ("visualized", "visualised"), ("visualization", "visualisation"),
    ("favor", "favour"), ("favorable", "favourable"),
    ("neighbor", "neighbour"), ("neighbors", "neighbours"), ("neighboring", "neighbouring"),
    ("gray", "grey"), ("labor", "labour"), ("prioritize", "prioritise"),
]
US_TO_UK = dict(US_UK_PAIRS)
UK_TO_US = {uk: us for us, uk in US_UK_PAIRS}
US_WORD_RE = re.compile(r"\b(" + "|".join(sorted(US_TO_UK, key=len, reverse=True)) + r")\b", re.I)
UK_WORD_RE = re.compile(r"\b(" + "|".join(sorted(UK_TO_US, key=len, reverse=True)) + r")\b", re.I)

ANTHRO_RE = re.compile(
    r"\b(?:the|this|our)\s+(?:paper|study|article|manuscript|table|figure|model|dataset|data|results?|experiment|method|analysis)"
    r"\s+(believes?|thinks?|feels?|wants?|hopes?|tries?|attempts?\s+to\s+understand|knows?|decides?)\b",
    re.I,
)
CAUSAL_VERB_RE = re.compile(
    r"(?<!-)\b(causes|caused|leads\s+to|lead\s+to|led\s+to|drives|drove|induces|induced|induce|"
    # "archived results in about four minutes", "results in Table 2": the noun, not the verb
    r"(?<!the\s)(?<!our\s)(?<!these\s)(?<!archived\s)(?<!similar\s)(?<!same\s)results\s+in"
    r"(?!\s+(?:about|under|less|more|Table|Tables|Fig|Figs|Figure|Figures|Section|Appendix|the\s+supplement)\b)|"
    r"resulted\s+in|driven\s+by|"
    # the verb "cause" takes an object; "not a demonstrated cause." / "its cause, the soil" are the noun
    r"(?<!the\s)(?<!a\s)(?<!no\s)(?<!one\s)(?<!main\s)(?<!root\s)(?<!common\s)(?<!its\s)(?<!their\s)"
    r"cause(?!\s+of\b)(?=\s+[\w(])|"
    r"(?<!hard\s)(?<!test\s)(?<!disk\s)(?<!a\s)(?<!the\s)drive(?!\s+(?:space|letter|test)\b))\b", re.I)
CAUSAL_DISCLAIM_RE = re.compile(
    r"\b(?:not\s+cause|no\s+causal|cannot\s+establish|non-causal|does\s+not\s+imply|rival\s+explanation|"
    r"(?:root|main|leading|primary|major|common|underlying)\s+causes|"
    r"no\s+(?:single\s+)?\w+\s+(?:drove|drives|caused|causes)|"
    r"(?:test|check|assess|evaluate|examine|ask)\s+whether\b[^\n.!?]{0,90}\b(?:drives|drove|causes|caused|leads\s+to|led\s+to))\b"
    r"|\b(?:data\s+leakage|leakage|overfitting|autocorrelation|missingness|selection\s+bias|reporting\s+bias|"
    r"small\s+sample\s+size|truncation|rounding|class\s+imbalance)\b[^\n.!?]{0,60}"
    r"\b(?:causes|caused|leads\s+to|led\s+to|drives|drove|induces|induced)\b",
    re.I,
)
_PROPER_NOUN_US_RE = re.compile(
    r"\b(?:NASA|Langley|Research|National|Medical|Clinical|Climate|Space|Science|University|Data|Cancer)\s+"
    r"(?:[A-Z][a-z]+\s+){0,2}Center\b|\bCenter\s+for\s+[A-Z]",
)
_CREDIT_SECTION_RE = re.compile(r"\b(?:credit|author\s+contributions?|contributor\s+roles?)\b", re.I)
_NEGATED_REPORT_RE = re.compile(r"\b(?:not|never|neither|nor|cannot|could\s+not)\s+(?:be\s+)?(?:demonstrated|proved|confirmed|established|shown)\b", re.I)

BOOSTED_VERB_RE = re.compile(
    r"\b(demonstrates?|confirms?|proves?|conclusively\s+shows?|establishes?\s+definitively)\b", re.I
)
STRONG_REPORT_RE = re.compile(
    r"\b(demonstrated|proved|confirmed|showed\s+conclusively)\b"
    r"|(?<!\ban\s)(?<!\bthe\s)(?<!\ba\s)(?<!\bwell-)(?<!\blong-)(?<!\bpreviously\s)\b(established)\b",
    re.I,
)
TENTATIVE_QUOTE_RE = re.compile(
    r"\b(may(?!\s+\d)|might|could|suggest(?:s|ed)?|preliminary|tentative|associated\s+with|possible|potentially|uncertain)\b",
    re.I,
)
WEAK_EVIDENCE_LINE_RE = re.compile(
    r"\b(?:not\s+significant|non-significant|marginal(?:ly)?|weak\s+correlation|inconclusive|trend\s+toward)\b"
    r"|\bp\s*[>=]\s*0\.[1-9]",
    re.I,
)

# Warnings
PHRASAL_VERBS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"\bfind\s+out\b", re.I), "determine"),
    (re.compile(r"\blook\s+into\b", re.I), "investigate"),
    (re.compile(r"\bcome\s+up\s+with\b", re.I), "develop"),
    (re.compile(r"\bget\s+rid\s+of\b", re.I), "remove"),
    (re.compile(r"\bfigure\s+out\b", re.I), "identify"),
    (re.compile(r"\bcarry\s+out\b", re.I), "conduct"),
    (re.compile(r"\bpoint\s+out\b", re.I), "note"),
    (re.compile(r"\bbring\s+about\b", re.I), "produce"),
]
INTENSIFIER_RE = re.compile(r"\b(very|really|huge|a\s+lot\s+of|extremely|tremendous|massive)\b", re.I)
METHODS_FUTURE_RE = re.compile(r"\bwill\s+(?:be|use|apply|train|evaluate|run|test|measure|fit|compute)\b", re.I)
FIG_PAST_RE = re.compile(r"\b(?:Fig(?:ure)?\.?\s*\d+|Table\s*\d+)\s+(?:showed|displayed|illustrated|presented|depicted)\b", re.I)
ZOMBIE_NOUNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"\bmake\s+a\s+decision\b", re.I), "decide"),
    (re.compile(r"\bconduct\s+an\s+investigation\s+of\b", re.I), "investigate"),
    (re.compile(r"\bperform\s+an\s+evaluation\s+of\b", re.I), "evaluate"),
    (re.compile(r"\bprovide\s+an\s+explanation\s+of\b", re.I), "explain"),
    (re.compile(r"\bgive\s+an\s+indication\s+of\b", re.I), "indicate"),
]
BIAS_FREE: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"\b(?:the\s+disabled|disabled\s+people)\b", re.I), "people with disabilities"),
    (re.compile(r"\bschizophrenics\b", re.I), "people with schizophrenia"),
    (re.compile(r"\bdiabetics\b", re.I), "people with diabetes"),
    (re.compile(r"\bmankind\b", re.I), "humanity"),
]

# Bangla academic register rules [E150]
BN_SADHU_FORMS = (
    "করিয়াছে", "করিয়াছিল", "করিতেছে", "হইয়াছে", "হইয়াছিল", "হইতেছে",
    "বাড়িয়াছে", "বাড়িয়াছে", "যাইতেছে", "দেখিয়াছে", "থাকিয়া", "করিয়া", "হইয়া",
    "তাহার", "তাহারা", "ইহার", "যাহা", "উহা", "করিবার", "হইবার",
)
BN_CHOLITO_FORMS = (
    "করেছে", "করেছিল", "করছে", "হয়েছে", "হয়েছিল", "হচ্ছে",
    "বেড়েছে", "বাড়ে", "যাচ্ছে", "দেখেছে", "থেকে", "করে", "হয়ে",
    "তার", "তারা", "এর", "যা", "ও", "করার", "হওয়ার",
)
BN_PERSONAL_RE = re.compile(r"আমি\s+(?:দেখেছি|লক্ষ্য\s+করেছি|মনে\s+করি|বিশ্বাস\s+করি|পেয়েছি|করেছি)")
BN_IDIOMS = (
    "বলার অপেক্ষা রাখে না",
    "অকল্পনীয় সাফল্য",
    "যুগান্তকারী বিপ্লব",
    "নজিরবিহীন সাফল্য",
    "অবিশ্বাস্য অগ্রগতি",
    "চমকপ্রদ বিপ্লব",
)


def _strip_inline_noise(line: str) -> str:
    """Remove inline code, inline math, URLs, markdown link/image targets, HTML comments and direct quotes."""
    s = re.sub(r"<!--.*?-->", " ", line)
    s = re.sub(r"`[^`]*`", " ", s)
    s = re.sub(r"\$[^$\n]+\$", " ", s)
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", s)
    s = re.sub(r"\]\([^)]*\)", "]", s)
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r'"[^"\n]{2,}"|“[^”\n]{2,}”', " ", s)
    return s


_DESIGN_NEGATION_RE = re.compile(
    r"\b(?:not|no|non|neither|nor|without|unlike|instead\s+of|rather\s+than|cannot|isn't|is\s+not|was\s+not)\b"
    r"[^.!?\n]{0,40}$", re.I)


def _is_causal_design(root: Path) -> bool:
    """True only for an affirmed design: "this is not an RCT" or "unlike an RCT" must never unlock causal verbs."""
    blob = read_text(root / "PROPOSAL.md") + "\n" + read_text(root / "protocol/PROTOCOL.md")
    return any(not _DESIGN_NEGATION_RE.search(blob[max(0, m.start() - 60):m.start()])
               for m in CAUSAL_DESIGN_RE.finditer(blob))


def _claim_support_by_key(root: Path) -> Dict[str, List[Dict[str, str]]]:
    by_key: Dict[str, List[Dict[str, str]]] = {}
    for row in read_csv(root / "ledgers/CLAIM_SUPPORT.csv"):
        key = (row.get("citekey") or "").strip()
        if key:
            by_key.setdefault(key, []).append(row)
    return by_key


def _bn_word_hits(line_nfc: str, vocab: Tuple[str, ...]) -> List[str]:
    hits = []
    for w in vocab:
        w_nfc = unicodedata.normalize("NFC", w)
        if re.search(rf"(?<![\u0980-\u09FF]){re.escape(w_nfc)}(?![\u0980-\u09FF])", line_nfc):
            hits.append(w_nfc)
    return hits


def check_academic_language(root: Path, state: Optional[dict] = None) -> Report:
    """Fail-closed academic language & writing_profile linter (English & Bangla). Never rewrites text. [C130, E145-E150]"""
    state = load_state(root) if state is None else state
    rep = Report("academic language")
    profile = effective_writing_profile(root, state)

    # Check writing_profile validity whenever PROPOSAL.md has a writing profile or state stores one
    # (and always block journal mismatch if saved_journal differs from current journal).
    has_profile_block = bool(
        state.get("writing_profile")
        or state.get("proposal_approval")
        or parse_writing_profile(read_text(root / "PROPOSAL.md"))
    )
    if has_profile_block:
        has_guide_fields = any(profile.get(k) for k in GUIDE_AUDIT_FIELDS)
        rep.extend(check_writing_profile(root, state, require_guide_audit=has_guide_fields))

    files = _manuscript_files(root)
    if not files:
        return rep

    amode = author_mode(profile)
    ev = norm_english_variant(profile)
    style_low = (profile.get("discipline_style") or "").strip().lower()
    causal = _is_causal_design(root)
    claims_by_key = _claim_support_by_key(root)
    us_hits: List[Tuple[str, int, str]] = []
    uk_hits: List[Tuple[str, int, str]] = []
    bn_sadhu_hits: List[Tuple[str, int, str]] = []
    bn_cholito_hits: List[Tuple[str, int, str]] = []

    for mf in files:
        rel = mf.relative_to(root).as_posix()
        raw = _body_without_references(read_text(mf))
        in_code = False
        section = ""
        for lineno, orig in enumerate(raw.splitlines(), 1):
            if orig.strip().startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue
            hm = re.match(r"^#{1,3}\s+(.+)$", orig.strip())
            if hm:
                section = hm.group(1).strip().lower()
                continue
            if orig.strip().startswith("|") and re.fullmatch(r"[\s|:-]+", orig.strip()):
                continue
            # Preserve citekeys before stripping quotes/noise
            citekeys = CITE_RE.findall(orig)
            line = _strip_inline_noise(orig)
            if not line.strip():
                continue
            loc = f"{rel}:{lineno}"
            # the rows of this very line; a row for another claim from the same paper says nothing about this one
            claims_here = {k: [r for r in claims_by_key.get(k, []) if (r.get("manuscript_location") or "").strip() == loc]
                           or claims_by_key.get(k, []) for k in citekeys}

            # 1. Second-person "you/your" [E145]
            m = SECOND_PERSON_RE.search(line)
            if m:
                rep.block(
                    f"{loc}: second-person '{m.group(0)}' addressed to reader; "
                    'suggested fix: use impersonal phrasing (e.g., "As shown in Table 1") [C130, E145]'
                )

            # 2. First-person plural "we/our" when single author [E146]
            if amode == "single":
                m_we = FIRST_PLURAL_RE.search(line)
                if m_we:
                    rep.block(
                        f"{loc}: '{m_we.group(0)}' is forbidden when author_count=single (no royal 'we'); "
                        'suggested fix: use passive voice or "this study" [C130, E146]'
                    )
                if "humanities" not in style_low and "qualitative" not in style_low and FIRST_SINGULAR_RE.search(line):
                    rep.warn(
                        f"{loc}: first-person 'I' in STEM/non-humanities single-author prose; "
                        'suggested fix: use impersonal or passive phrasing unless journal style permits "I" [C130]'
                    )

            # 3. Contractions [E145]
            m_con = CONTRACTION_RE.search(line)
            if m_con:
                tok = m_con.group(1)
                fix = CONTRACTIONS.get(tok.lower().replace("’", "'"), "full uncontracted form")
                rep.block(f"{loc}: informal contraction '{tok}'; suggested fix: replace with '{fix}' [C130, E145]")

            # 4. Anthropomorphism [E145]
            m_an = ANTHRO_RE.search(line)
            if m_an:
                rep.block(
                    f"{loc}: anthropomorphism '{m_an.group(0)}'; "
                    'suggested fix: use neutral verbs such as "examines", "reports", or "indicates" [C130, E145]'
                )

            # 5. US/UK spelling collection [E147] (skip CRediT role names required by C108 and proper-noun Centers)
            if is_english_manuscript(profile) and not _CREDIT_SECTION_RE.search(section):
                spell_line = _PROPER_NOUN_US_RE.sub(" ", line)
                for mu in US_WORD_RE.finditer(spell_line):
                    us_hits.append((rel, lineno, mu.group(1)))
                for mk in UK_WORD_RE.finditer(spell_line):
                    uk_hits.append((rel, lineno, mk.group(1)))

            # 6. Causal verbs on non-causal design [E148, E48]
            if not causal and not CAUSAL_DISCLAIM_RE.search(line):
                m_c = CAUSAL_VERB_RE.search(line)
                if m_c:
                    rep.block(
                        f"{loc}: causal verb '{m_c.group(1)}' used without a causal/experimental design; "
                        'suggested fix: replace with "is associated with", "correlates with", or "relates to" [C130, E148]'
                    )

            # 7. Boosted claims over weak/partial evidence [E148, E5]
            m_b = BOOSTED_VERB_RE.search(line)
            if m_b:
                weak_claim = any(
                    (row.get("support_level") or "").strip().lower() in {"partially_supports", "contrasts", "weak"}
                    for k in citekeys for row in claims_here[k]
                )
                if weak_claim or WEAK_EVIDENCE_LINE_RE.search(line):
                    rep.block(
                        f"{loc}: boosted claim verb '{m_b.group(1)}' over weak/partial evidence; "
                        'suggested fix: hedge with "suggests", "indicates", or "is consistent with" [C130, E148]'
                    )

            # 8. Reporting-verb stance upgrade vs CLAIM_SUPPORT.csv [E149] (sentence-scoped, skip negated)
            if citekeys and STRONG_REPORT_RE.search(line):
                for sent_orig in re.split(r"(?<=[.!?])\s+", orig):
                    sent_keys = CITE_RE.findall(sent_orig)
                    if not sent_keys:
                        continue
                    sent_clean = _strip_inline_noise(sent_orig)
                    if _NEGATED_REPORT_RE.search(sent_clean):
                        continue
                    m_sr = STRONG_REPORT_RE.search(sent_clean)
                    if not m_sr:
                        continue
                    verb = next((g for g in m_sr.groups() if g), m_sr.group(0))
                    for k in sent_keys:
                        for row in claims_here[k]:
                            lvl = (row.get("support_level") or "").strip().lower()
                            q = row.get("evidence_quote") or ""
                            if (lvl and lvl != "supports") or TENTATIVE_QUOTE_RE.search(q):
                                rep.block(
                                    f"{loc}: strong reporting verb '{verb}' upgrades tentative/partial source @{k}; "
                                    'suggested fix: match source stance using "suggested", "proposed", or "reported" [C130, E149]'
                                )
                                break

            # 9. Bangla academic register checks [E150]
            if is_bangla_manuscript(profile, orig):
                nfc = unicodedata.normalize("NFC", line)
                for sw in _bn_word_hits(nfc, BN_SADHU_FORMS):
                    bn_sadhu_hits.append((rel, lineno, sw))
                for cw in _bn_word_hits(nfc, BN_CHOLITO_FORMS):
                    bn_cholito_hits.append((rel, lineno, cw))
                m_bp = BN_PERSONAL_RE.search(nfc)
                if m_bp:
                    rep.block(
                        f"{loc}: personal Bangla phrasing '{m_bp.group(0)}'; "
                        'suggested fix: use impersonal academic Bangla ("বর্তমান গবেষণায় পর্যবেক্ষণ করা হয়েছে") [C130, E150]'
                    )
                for idiom in BN_IDIOMS:
                    if unicodedata.normalize("NFC", idiom) in nfc:
                        rep.block(
                            f"{loc}: literary/newspaper Bangla idiom '{idiom}'; "
                            "suggested fix: replace with neutral evidence-based wording [C130, E150]"
                        )

            # ---- Warnings (never block; researcher reviews in Human Review)
            for rx, repl in PHRASAL_VERBS:
                mp = rx.search(line)
                if mp:
                    rep.warn(f"{loc}: informal phrasal verb '{mp.group(0)}'; suggested fix: '{repl}' [C130]")
            mi = INTENSIFIER_RE.search(line)
            if mi:
                rep.warn(f"{loc}: vague intensifier '{mi.group(1)}'; suggested fix: report the exact metric or CI [C130]")
            if "method" in section and METHODS_FUTURE_RE.search(line):
                rep.warn(f"{loc}: future tense in Methods; suggested fix: use past tense for completed procedures [C130]")
            if "result" in section and FIG_PAST_RE.search(line):
                rep.warn(f"{loc}: past tense on figure/table pointer; suggested fix: use present tense ('Figure X shows') [C130]")
            for rx, repl in ZOMBIE_NOUNS:
                mz = rx.search(line)
                if mz:
                    rep.warn(f"{loc}: stacked nominalization '{mz.group(0)}'; suggested fix: '{repl}' [C130]")
            for rx, repl in BIAS_FREE:
                mb = rx.search(line)
                if mb:
                    rep.warn(f"{loc}: bias-free language hint for '{mb.group(0)}'; suggested fix: '{repl}' [C130]")

    # Cross-file US/UK spelling consistency & variant enforcement [E147]
    if us_hits and uk_hits:
        u_rel, u_ln, u_w = us_hits[0]
        k_rel, k_ln, k_w = uk_hits[0]
        rep.block(
            f"{u_rel}:{u_ln} & {k_rel}:{k_ln}: mixed US ('{u_w}') and UK ('{k_w}') English spellings; "
            f"suggested fix: standardize on {ev or 'one'} English variant consistently [C130, E147]"
        )
    elif ev == "US" and uk_hits:
        k_rel, k_ln, k_w = uk_hits[0]
        rep.block(
            f"{k_rel}:{k_ln}: UK spelling '{k_w}' conflicts with writing_profile.english_variant=US; "
            f"suggested fix: '{UK_TO_US.get(k_w.lower(), k_w)}' [C130, E147]"
        )
    elif ev == "UK" and us_hits:
        u_rel, u_ln, u_w = us_hits[0]
        rep.block(
            f"{u_rel}:{u_ln}: US spelling '{u_w}' conflicts with writing_profile.english_variant=UK; "
            f"suggested fix: '{US_TO_UK.get(u_w.lower(), u_w)}' [C130, E147]"
        )

    # Cross-file Bangla সাধু/চলিত mixing (গুরুচণ্ডালী) [E150]
    if bn_sadhu_hits and bn_cholito_hits:
        s_rel, s_ln, s_w = bn_sadhu_hits[0]
        c_rel, c_ln, c_w = bn_cholito_hits[0]
        rep.block(
            f"{s_rel}:{s_ln} & {c_rel}:{c_ln}: Bangla সাধু ('{s_w}') and চলিত ('{c_w}') mixing (গুরুচণ্ডালী); "
            "suggested fix: convert সাধু forms to standard colloquial প্রমিত চলিত throughout [C130, E150]"
        )
    elif bn_sadhu_hits:
        s_rel, s_ln, s_w = bn_sadhu_hits[0]
        rep.block(
            f"{s_rel}:{s_ln}: archaic Bangla সাধু form '{s_w}'; "
            "suggested fix: use standard colloquial প্রমিত চলিত throughout [C130, E150]"
        )

    return rep
