"""Constants, Report, file/state utilities and sibling modules of rosctl. Split from rosctl.py in v2 P0 without behaviour change."""

from __future__ import annotations

import argparse
import contextlib
import csv
import getpass
import hashlib
import json
import math
import os
import re
import secrets
import threading
import shutil
import subprocess
import struct
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

VERSION = "4.1.5"
FRAMEWORK_ROOT = Path(__file__).resolve().parent.parent
OS_METADATA_FILES = {".DS_Store", "Thumbs.db", "desktop.ini"}  # written by the OS file browser, never research output
sys.path.insert(0, str(FRAMEWORK_ROOT / "bin"))

import rosauto  # noqa: E402  (sibling stdlib-only modules)
import rosaccess  # noqa: E402,F401
import rosconfig  # noqa: E402,F401
import rosdata  # noqa: E402,F401
import rosfig  # noqa: E402
import rosjournal  # noqa: E402
import rosqa  # noqa: E402
import rosreq  # noqa: E402
import rosrender  # noqa: E402
import rosrefs  # noqa: E402
import rosstats  # noqa: E402

REVIEW_ROLES = ["editor", "methods", "domain", "reproducibility"]
MIN_LIMITATION_WORDS = 120
OUTPUT_MANIFEST = Path("ledgers/OUTPUT_MANIFEST.jsonl")
OUTPUT_DIRS = ["results", "manuscript/figures", "manuscript/tables", "literature/text"]
# written by independent re-computation scripts, so a typed audit row cannot pass [E40,E42]
OUTPUT_FILES = ["ledgers/RECOMPUTATION_AUDIT.csv"]
METRIC_RE = re.compile(r"\b(R2|R²|r-squared|accuracy|RMSE|MAE|AUC|F1|precision|recall|MAPE|NSE|kappa)\b", re.I)
TRAIN_RE = re.compile(r"(?<![a-z])train(ing)?(?![a-z])", re.I)
CLAUDE_REQUIRED_DENY = [
    "Edit(/data/raw/**)", "Write(/data/raw/**)",
    "Edit(/.ros/**)", "Write(/.ros/**)",
    "Edit(/ledgers/OUTPUT_MANIFEST.jsonl)", "Write(/ledgers/OUTPUT_MANIFEST.jsonl)",
    "Edit(/ledgers/STAGE_MANIFEST.jsonl)", "Write(/ledgers/STAGE_MANIFEST.jsonl)",
    "Edit(/ledgers/RETAINED_RUNS.jsonl)", "Write(/ledgers/RETAINED_RUNS.jsonl)",
    "Edit(/ledgers/RUN_LOG.csv)", "Write(/ledgers/RUN_LOG.csv)",
    "Edit(/protocol/OWNER_METHOD.md)", "Write(/protocol/OWNER_METHOD.md)",
    "Edit(/ledgers/REFERENCE_VERIFICATION.csv)", "Write(/ledgers/REFERENCE_VERIFICATION.csv)",
    "Edit(/ledgers/DEPENDENCY_VERIFICATION.csv)", "Write(/ledgers/DEPENDENCY_VERIFICATION.csv)",
    "Edit(/ledgers/CHECKLIST_OVERRIDES.csv)", "Write(/ledgers/CHECKLIST_OVERRIDES.csv)",
    "Bash(rosctl approve *)", "Bash(rosctl relock-tests *)",
    "Bash(rosctl ack-injection *)", "Bash(rosctl checklist remove *)",
    "Bash(rosctl retain-run *)", "Bash(rosctl rehash-data *)",
    "Bash(rosctl track set *)", "Bash(rosctl knowledge accept *)",
    "Bash(rosctl knowledge rollback *)",
    "Edit(/review/HUMAN_REVIEW_ROUNDS.csv)", "Write(/review/HUMAN_REVIEW_ROUNDS.csv)",
    "Bash(rosctl human-review sign-off)", "Bash(rosctl human-review sign-off *)",
    "Bash(rosctl human-review brief *--reset-baseline*)",
    "Bash(rosctl hermes accept-rule *)", "Bash(rosctl hermes reject-rule *)",
    "Bash(rosctl hermes rollback-rule *)", "Bash(rosctl hermes pin-rules*)",
    "Bash(rosctl writing-profile set*)",
    "Edit(/.ros/scope_allowlist.json)", "Write(/.ros/scope_allowlist.json)",
]
MIN_REVIEW_WORDS = 150
SELF_REVIEWERS = {"", "self", "author", "authors", "writer", "drafting agent"}
AGENT_ENV_MARKERS = ["CLAUDECODE", "AI_AGENT", "CODEX_SANDBOX", "CODEX_MANAGED_BY_NPM", "GEMINI_CLI", "ANTIGRAVITY_AGENT",
                     "OPENCODE"]  # OpenCode is also caught by its process name (AGENT_PROCESS_NAMES)
AGENT_PROCESS_NAMES = {"claude", "codex", "opencode", "gemini", "agy", "antigravity", "cursor-agent", "aider"}  # gemini kept: approval refusal must still spot it
STATE_FILE = Path(".ros/state.json")
# stage order, labels, gates and approvals: core/STAGES.csv (loaded below, after read_csv)
RUBRIC_DIMENSIONS = [
    "significance", "novelty", "positioning", "design_validity",
    "external_validity", "statistical_rigor", "baselines", "robustness",
    "reproducibility", "reporting_standards", "clarity", "figures",
    "limitations_honesty", "implications", "journal_fit",
]
MIN_RUBRIC_SCORE = 4
MIN_SEARCH_ROWS = 10
MIN_SEARCH_SOURCES = 3
MIN_CLOSEST_WORK = 10
MIN_VERDICT_WORDS = 150
MAX_ABSTRACT_WORDS = 300
SKIP_INT_MAX = 10  # integers <= this are not provenance-checked (counts like "3 sites")
PLACEHOLDER_RE = re.compile(r"\bTODO\b|\bTBD\b|\bTBA\b|\[VERIFY|\bXXX\b|lorem ipsum|"
                            r"<(?!https?:|/?(?:sub|sup|br|hr|i|b|u|em|strong|small|span|p|td|tr|th)\b)[A-Za-z][^<>\n]{1,200}>")
SUPERSCRIPT_DIGITS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
# 1.2e-5, 2.5E+3, 3.4 × 10^-5, 3.4×10⁻⁵: one number, so provenance checks the value, not the exponent's digits
SCI_NUMBER = r"\d+(?:\.\d+)?(?:[eE][-+−]?\d+|\s*[×x]\s*10(?:\s*\^\s*[-+−]?\d+|[⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+))"
NUMBER_RE = re.compile(rf"(?<![\w.@/])(?:(?<=[\s(=:,])[-−])?(?:{SCI_NUMBER}|\d[\d,]*(?:\.\d+)?%?)(?![\w/]|\.\d)")
LEADING_DOT_RE = re.compile(r"(?<![\w.])\.\d+%?(?![\w/]|\.\d)")  # APA style: r = .85, p < .001
INEQ_RE = re.compile(r"^\s*([<>≤≥])\s*(.*)$")
CODE_SPAN_NUMBER_RE = re.compile(r"`\s*[<>≤≥=]?\s*[-−]?(?:\d*\.\d+%?|\d+%)\s*`")  # a result hidden in a code span
AUTHOR_YEAR_RE = re.compile(r"\(\s*[A-Z][\w'’\-]+(?:\s+(?:et al\.?|and|&)\s*[A-Z]?[\w'’\-]*)?,?\s+(?:19|20)\d{2}[a-z]?\s*[;)]"
                            r"|\b[A-Z][\w'’\-]+\s+et al\.?\s*\((?:19|20)\d{2}[a-z]?\)")
LATEX_CITE_RE = re.compile(r"\\(?:cite|citep|citet|parencite|textcite|autocite)\*?\s*(?:\[[^\]]*\])?\s*\{")
NUMERIC_CITE_RE = re.compile(r"(?<![\w\]])\[\d{1,3}(?:\s*[,–-]\s*\d{1,3})*\](?!\()")
UNCHECKED_SOURCES = (".tex", ".docx", ".doc", ".rtf", ".odt")
CITE_RE = re.compile(r"(?<![\w.])@([A-Za-z][\w:.\-]*\w)")
_DOI_RAW_RE = re.compile(r"\b10\.\d{4,9}/[^\s,;\"'`\]]+")


def extract_dois(text: str) -> List[str]:
    """Extract lowercase DOIs preserving balanced inner parentheses (e.g. Elsevier/Wiley pre-2000 DOIs)
    while stripping unbalanced trailing prose punctuation and closing delimiters. [C134]"""
    out: List[str] = []
    for raw in _DOI_RAW_RE.findall(text):
        cand = raw
        while cand:
            if cand[-1] in ".,;:!?]}":
                cand = cand[:-1]
            elif cand[-1] == ")" and cand.count(")") > cand.count("("):
                cand = cand[:-1]
            elif cand[-1] == ">" and cand.count(">") > cand.count("<"):
                cand = cand[:-1]
            else:
                break
        if "/" in cand and cand.split("/", 1)[1]:
            out.append(cand.lower())
    return out


BIB_ENTRY_RE = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)(?=\n@\w+\s*\{|\Z)", re.S)
REF_STRIP_RE = re.compile(
    r"\b(?:Fig(?:ure)?s?|Tables?|Sections?|Eqs?|Equations?|Appendix|Supplementary|Algorithm|Step|Stage|RQ|H|S)\.?\s*[A-Z]?\d+(?:\.\d+)*[a-z]?",
    re.I,
)

PROPOSAL_SECTIONS = [
    ("metadata", "Metadata", 25),
    ("contribution", "Contribution", 15),
    ("problem", "Problem", 60),
    ("gap", "Gap", 60),
    ("research questions", "Research Questions", 60),
    ("data", "Data", 40),
    ("methods", "Methods", 80),
    ("expected results", "Expected Results", 40),
    ("threats", "Threats", 30),
    ("ethics", "Ethics", 15),
    ("definition of done", "Definition of Done", 20),
    ("constraints", "Constraints", 15),
    ("owner", "Decisions Reserved for the Owner", 10),
    ("timeline", "Feasibility and Timeline", 30),
    ("risk register", "Risk Register", 20),
]
PROTOCOL_SECTIONS = [
    "research questions", "hypotheses", "data", "variables", "primary analysis",
    "validation", "robustness", "multiple", "stopping", "success criteria", "deviations",
]
MANUSCRIPT_SECTIONS = [
    "abstract", "introduction", "method", "results", "discussion", "limitation",
    "conclusion", "data availability", "code availability", "generative ai",
]
HYPE_WORDS = ["groundbreaking", "revolutionary", "paradigm shift", "first ever", "unprecedented", "game-changing"]


# --------------------------------------------------------------------------- utils

_CODES = r"[CEH]\d+[a-z]?(?:\s*,\s*[CEH]\d+[a-z]?)*"
_LEADING_CODES_RE = re.compile(rf"^\[({_CODES})\]\s*")
_TRAILING_CODES_RE = re.compile(rf"\s*\[({_CODES})\]\s*$")


def canonical_tags(msg: str) -> str:
    """Control codes belong at the end ('... [C139, E159]'): --json, Studio, NEXT hints and packets read them there."""
    lead = _LEADING_CODES_RE.match(msg)
    if not lead:
        return msg
    rest = msg[lead.end():]
    tail = _TRAILING_CODES_RE.search(rest)
    codes = [c.strip() for c in lead.group(1).split(",")]
    if tail:
        codes += [c.strip() for c in tail.group(1).split(",") if c.strip() not in codes]
        rest = rest[:tail.start()]
    return f"{rest} [{', '.join(codes)}]"


class Report:
    """Collects blockers (fail the gate) and warnings (do not)."""

    def __init__(self, title: str) -> None:
        self.title = title
        self.blockers: List[str] = []
        self.warnings: List[str] = []

    def block(self, msg: str) -> None:
        self.blockers.append(canonical_tags(msg))

    def warn(self, msg: str) -> None:
        self.warnings.append(canonical_tags(msg))

    @property
    def ok(self) -> bool:
        return not self.blockers

    def extend(self, other: "Report") -> None:
        self.blockers += [f"[{other.title}] {m}" for m in other.blockers]
        self.warnings += [f"[{other.title}] {m}" for m in other.warnings]

    def print(self) -> None:
        mark = "PASS" if self.ok else "FAIL"
        print(f"== {self.title}: {mark} ({len(self.blockers)} blockers, {len(self.warnings)} warnings)")
        for m in self.blockers:
            print(f"  [BLOCKER] {m}")
        for m in self.warnings:
            print(f"  [warning] {m}")


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_text(path: Path) -> str:
    """Project text as str: '' if missing; a UTF-8 BOM (Notepad/Excel) is dropped and stray bytes become U+FFFD
    instead of crashing a gate (hashes are taken from the raw bytes elsewhere, so nothing is hidden)."""
    return path.read_text(encoding="utf-8-sig", errors="replace") if path.is_file() else ""


def read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as fh:  # -sig: Excel writes a BOM
        return [{k.strip(): (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(fh)]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def utf8_stdio() -> None:
    """Print UTF-8 whatever the console or pipe: Windows pipes default to cp1252, where a single Greek letter or
    arrow in a check message raised UnicodeEncodeError and killed the command (found by the Windows app build)."""
    for stream in (sys.stdout, sys.stderr):
        enc = (getattr(stream, "encoding", "") or "").lower().replace("-", "")
        if enc != "utf8" and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


def git(args: List[str], cwd: Path) -> str:
    try:
        out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return out.stdout.strip() if out.returncode == 0 else ""


def git_commit(root: Path) -> str:
    head = git(["rev-parse", "--short", "HEAD"], root) or "nogit"
    dirty = git(["status", "--porcelain"], root)
    return head + ("+dirty" if dirty else "")


def strip_code(text: str) -> str:
    keep_lines = lambda m: "\n" * m.group(0).count("\n")  # noqa: E731  line numbers must stay valid
    text = re.sub(r"```.*?```", keep_lines, text, flags=re.S)
    text = re.sub(r"<!--.*?-->", keep_lines, text, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", text)


def split_sections(text: str, level: int = 2) -> Dict[str, str]:
    """Map lower-cased heading text -> body for headings of exactly `level` #'s."""
    pattern = re.compile(rf"^{'#' * level}\s+(.+?)\s*$", re.M)
    hits = list(pattern.finditer(text))
    out: Dict[str, str] = {}
    for i, m in enumerate(hits):
        end = hits[i + 1].start() if i + 1 < len(hits) else len(text)
        out[m.group(1).strip().lower()] = text[m.end():end]
    return out


def find_section(sections: Dict[str, str], key: str) -> Optional[str]:
    for heading, body in sections.items():
        if re.search(rf"\b{re.escape(key)}\b", heading):
            return body
    return None


def words(text: str) -> int:
    return len(re.findall(r"\w+", strip_code(text)))


def placeholders(text: str) -> List[str]:
    return sorted({m.group(0) for m in PLACEHOLDER_RE.finditer(strip_code(text))})


def split_ineq(token: str) -> Tuple[str, str]:
    """'<.001' -> ('<', '.001'); '0.85' -> ('', '0.85')."""
    m = INEQ_RE.match(token)
    return (m.group(1), m.group(2)) if m else ("", token.strip())


def sci_to_e(token: str) -> str:
    """'3.4 × 10^-5' / '3.4×10⁻⁵' -> '3.4e-5' (other tokens unchanged)."""
    t = token.translate(SUPERSCRIPT_DIGITS).replace("−", "-")
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*[×x]\s*10\s*\^?\s*([-+]?\d+)\s*", t)
    return f"{m.group(1)}e{m.group(2)}" if m else token


def to_float(token: str) -> Optional[float]:
    t = sci_to_e(split_ineq(token)[1]).replace(",", "").replace("−", "-").rstrip("%")
    try:
        v = float(t)
    except ValueError:
        return None
    return v if math.isfinite(v) else None  # NaN/Inf would slip past every "<"/">" comparison


def decimals(token: str) -> int:
    t = sci_to_e(split_ineq(token)[1]).replace("−", "-").rstrip("%")
    m = re.fullmatch(r"(\d*(?:\.(\d+))?)[eE]([-+]?\d+)", t)
    if m:  # 1.2e-5 is rounded at the 6th decimal
        return max(len(m.group(2) or "") - int(m.group(3)), 0)
    return len(t.split(".")[1]) if "." in t else 0


# --------------------------------------------------------------------------- state

def load_state(root: Path) -> dict:
    path = root / STATE_FILE
    if not path.exists():
        raise SystemExit(f"error: {path} not found. Run `rosctl init <dir>` or cd into a project.")
    state = json.loads(path.read_text(encoding="utf-8"))
    if state.get("version", 1) < STATE_VERSION:
        raise SystemExit("error: this project uses an older state schema. Run `rosctl migrate` once; it backs "
                         "up the state and upgrades to the v4 stage registry (including `human_review`).")
    return state


@contextlib.contextmanager
def file_lock(path: Path):
    """Exclusive lock on <path>.lock across threads and processes (fcntl on POSIX, msvcrt on Windows), so two
    writers (Studio threads, two terminals) cannot both append to a hash chain built on the same last entry."""
    lock_path = path.with_name(path.name + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with _THREAD_LOCK:
        with open(lock_path, "a+b") as fh:
            if os.name == "nt":
                import msvcrt
                fh.seek(0)
                while True:
                    try:
                        msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
                        break
                    except OSError:  # LK_LOCK gives up after ~10 s; keep waiting, never write unlocked
                        continue
                try:
                    yield
                finally:
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


_THREAD_LOCK = threading.RLock()


def save_state(root: Path, state: dict) -> None:
    path = root / STATE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, json.dumps(state, indent=2, sort_keys=True) + "\n")


def atomic_write_text(path: Path, text: str) -> None:
    with atomic_open(path) as fh:
        fh.write(text)


@contextlib.contextmanager
def atomic_open(path: Path):
    """Write `path` (text, utf-8, newline="") through a unique temp file, then swap it in: a crash or a full disk
    mid-write leaves the old file whole, and two processes saving at once never share one temp file."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{secrets.token_hex(4)}.tmp")
    try:
        with tmp.open("w", newline="", encoding="utf-8") as fh:
            yield fh
        for attempt in range(100):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:  # Windows: WinError 5 while another process has `path` open; wait it out (~2 s)
                if attempt == 99:
                    raise
                time.sleep(0.02)
    finally:
        if tmp.exists():
            tmp.unlink()


def protocol_core(root: Path) -> str:
    """Protocol text above '## Deviations' - the frozen part."""
    text = read_text(root / "protocol/PROTOCOL.md")
    m = re.search(r"^##\s+.*deviation", text, flags=re.I | re.M)
    return text[: m.start()] if m else text


def protocol_hash(root: Path) -> str:
    return hashlib.sha256(protocol_core(root).encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- stage registry (v2)

STATE_VERSION = 3
STAGE_REGISTRY = FRAMEWORK_ROOT / "core/STAGES.csv"


def load_stage_registry(path: Path = STAGE_REGISTRY) -> List[Dict[str, str]]:
    """core/STAGES.csv is the single source of stage order; a malformed registry stops rosctl instead of guessing."""
    rows = read_csv(path)
    ids = [r.get("id", "") for r in rows]
    if not rows or len(set(ids)) != len(ids) or not all(re.fullmatch(r"[a-z][a-z_]*", i) for i in ids):
        raise SystemExit(f"error: {path} must list unique lower-case stage ids")
    if [r.get("position") for r in rows] != [str(i) for i in range(len(rows))]:
        raise SystemExit(f"error: {path} positions must be 0..{len(rows) - 1} in order")
    if any(r.get("approval") not in {"yes", "no"} for r in rows):
        raise SystemExit(f"error: {path} approval must be yes or no")
    return rows


STAGE_ROWS = load_stage_registry()
STAGES = [r["id"] for r in STAGE_ROWS]
STAGE_NAMES = {r["id"]: r["label"] for r in STAGE_ROWS}
APPROVAL_STAGES = {r["id"] for r in STAGE_ROWS if r["approval"] == "yes"}
LEGACY_STAGE_IDS = {r["legacy_id"]: r["id"] for r in STAGE_ROWS if r.get("legacy_id")}
MODES = {
    "quantitative": "computational or secondary-data analysis (all standard gates)",
    "primary-data": "you collect data from human participants or animals: ethics approval and consent are enforced at "
                    "the data stage",
}
PLANNED_MODES = {
    "qualitative": "interview, archival or text interpretation: coding-frame and reflexivity gates are not built yet",
    "review": "systematic review / meta-analysis: the review-specific stage gates are not built yet (`rosctl screen` already does screening and the PRISMA flow)",
}


def stage_id(name: str) -> str:
    """Normalise a stage argument; a v1 'S7' gets a clear pointer to its v2 name instead of a silent mapping."""
    low = name.strip().lower()
    if low in STAGES:
        return low
    legacy = LEGACY_STAGE_IDS.get(name.strip().upper())
    hint = f" (v1 '{name.strip().upper()}' is now '{legacy}')" if legacy else ""
    raise SystemExit(f"error: unknown stage '{name}'{hint}. Stages: {', '.join(STAGES)}")


def project_modes(state: dict) -> List[str]:
    return state.get("modes") or ["quantitative"]
