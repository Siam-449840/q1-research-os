"""Credit and internal matter: no AI model or tool is credited as author, maker or helper, and nothing internal leaves
in a package. Technical names (commands, settings, file names, a model under study) are not credit. [C142]

- commits and pull requests: `python3 bin/rosattrib.py message <file>` (the commit-msg hook),
  `python3 bin/rosattrib.py commits <range>` (CI), `python3 bin/rosattrib.py history` (lists, never changes)
- files: `scan_file` reads text and metadata of DOCX/XLSX/PPTX, PDF, PNG, SVG, JPEG, LaTeX and ZIP (nested)
"""

from __future__ import annotations

import io
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path
from typing import Dict, Iterator, List, Tuple

import rosio

# Names that mean the tool in any sentence. "Claude", "Gemini", "Llama" or "cursor" alone are also people, a telescope,
# an animal and a database term, so those count only next to a word of credit.
CLEAR = (r"claude[ -](?:code|opus|sonnet|haiku|fable|\d)|anthropic|chatgpt|openai|gpt-?[345o]\w*|github copilot|gemini[ -](?:pro|flash|cli|\d)"
         r"|google antigravity|opencode|codex[ -]cli|openai codex")
NAMES = CLEAR + r"|claude(?! \w+ university)|codex|copilot|gemini(?! (?:north|south|observatory|telescope))|antigravity|cursor|deepseek|llama|mistral|grok|qwen|hermes"
AI = rf"(?:{NAMES}|(?:an? |the )?(?:generative )?(?:ai|artificial intelligence|llms?|(?:large )?language models?)(?: (?:agent|assistant|model|tool)s?)?)"
CLEAR_RE = re.compile(rf"\b(?:{CLEAR})\b", re.I)
_LEAD = r"[\s\[(*_\"'“]*"
CREDIT = re.compile(
    rf"^\s*(?:co-?authored|assisted|generated|created|helped|reviewed|signed-off|written|made)-(?:by|with)\s*:.*\b(?:{NAMES}|ai)\b"
    rf"|noreply@anthropic\.com"
    rf"|\bco-?author(?:ed|s)?\s+(?:by|with|is|are){_LEAD}{AI}\b"
    rf"|\b(?:generated|created|made|written|built|authored|drafted|produced|developed|implemented|coded|powered)\s+"
    rf"(?:\w+\s+){{0,2}}?(?:by|with|using){_LEAD}{AI}\b"
    rf"|\b(?:thanks? to|thank|grateful to|acknowledges? the (?:help|support|assistance) of){_LEAD}{AI}\b"
    rf"|\bwith (?:the )?(?:help|aid|assistance|support) (?:of|from){_LEAD}{AI}\b",
    re.I | re.M)
QUOTED = re.compile(r"`[^`\n]*`|\"[^\"\n]*\"|“[^”\n]*”|(?<!\w)'[^'\n]*'(?!\w)")

INTERNAL_DIRS = {".claude", ".agents", ".agent", ".ros", "ledgers", "prompts", "review", "notes", ".git"}
INTERNAL_FILES = re.compile(r"^(?:AGENTS|CLAUDE|GEMINI)\.md$|^\.mcp\.json|^(?:REVIEW_|PACKET_|PRE_REVIEW|HUMAN_REVIEW|GAP_HUNT|ARGUMENT_MAP|COLD_READER)"
                            r"|SCORECARD|AI_USAGE_LOG|STAGE_MANIFEST|OUTPUT_MANIFEST|^HUMAN_SUBMISSION_PLAYBOOK|^RENDER_REPORT"
                            r"|^AI_DECLARATION|^PROPOSAL\.md$|\.prompt(?:\.md|\.txt)?$", re.I)
TEXT = {".md", ".txt", ".tex", ".bib", ".bbl", ".sty", ".cls", ".bst", ".csv", ".tsv", ".html", ".htm", ".xml", ".rels",
        ".svg", ".json", ".yml", ".yaml", ".py", ".r", ".js", ".css", ".sh", ".rtf"}
OFFICE = {".docx", ".dotx", ".xlsx", ".pptx"}
MAX_BYTES = 64 * 1024 * 1024  # per file and per zip member: a larger one is reported, never skipped in silence
Finding = Tuple[str, str, str]  # where, what kind ("credit", "metadata", "internal", "unread"), the words


def credits(text: str, quotes_count: bool = True) -> List[Tuple[int, str]]:
    """(line, words) of every phrase that credits an AI. `quotes_count=False`: words in quotes are examples (rule texts)."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        m = CREDIT.search(line if quotes_count else QUOTED.sub(" ", line))
        if m:
            out.append((n, m.group(0).strip()[:120]))
    return out


# ----------------------------------------------------------------------------- files

def _pdf_strings(data: bytes) -> str:
    """Document information and XMP of a PDF, also from compressed streams (stdlib only)."""
    parts = [data]
    for m in re.finditer(rb"stream\r?\n", data):
        try:
            parts.append(zlib.decompressobj().decompress(data[m.end():data.find(b"endstream", m.end())], 4 * 1024 * 1024))
        except zlib.error:
            continue
    found = []
    for blob in parts:
        for m in re.finditer(rb"/(?:Author|Creator|Producer|Title|Subject|Keywords)\s*(?:\(((?:\\.|[^\\)])*)\)|<([0-9A-Fa-f\s]+)>)", blob):
            raw = m.group(1) if m.group(1) is not None else bytes.fromhex(re.sub(rb"\s", b"", m.group(2)).decode("ascii").ljust(2, "0")[: len(re.sub(rb"\s", b"", m.group(2))) // 2 * 2])
            raw = re.sub(rb"\\([0-7]{3})", lambda o: bytes([int(o.group(1), 8) & 255]), raw)
            found.append(raw.decode("utf-16", "replace") if raw[:2] in (b"\xfe\xff", b"\xff\xfe") else raw.decode("latin-1"))
        found += [x.decode("utf-8", "replace") for x in re.findall(rb"<x:xmpmeta.*?</x:xmpmeta>", blob, re.S)]
    return "\n".join(found)


def _png_strings(data: bytes) -> str:
    out, at = [], 8
    while at + 8 <= len(data):
        size, kind = int.from_bytes(data[at:at + 4], "big"), data[at + 4:at + 8]
        body = data[at + 8:at + 8 + size]
        if kind in (b"zTXt", b"iTXt"):
            for start in [m.end() for m in re.finditer(rb"\0", body)]:
                try:
                    out.append(zlib.decompressobj().decompress(body[start:], 1 << 20).decode("utf-8", "replace"))
                except zlib.error:
                    continue
        if kind not in (b"IDAT", b"PLTE"):
            out.append(body.decode("latin-1"))
        at += 12 + size
    return "\n".join(out)


def _pdf_text(data: bytes) -> str:
    tool = shutil.which("pdftotext")
    if not tool:
        return ""
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "x.pdf"
        path.write_bytes(data)
        done = subprocess.run([tool, "-layout", str(path), "-"], capture_output=True, timeout=120)
    return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else ""


def _meta(where: str, text: str) -> List[Finding]:
    """In metadata any AI name is credit: nobody studies a model in a file's author field."""
    m = re.search(rf"\b(?:{NAMES})\b|\bc2pa\b|trainedAlgorithmicMedia", text, re.I)
    return [(where, "metadata", m.group(0))] if m else []


def read_parts(name: str, data: bytes, depth: int = 0) -> Iterator[Tuple[str, str, str]]:
    """(where, kind, text): kind is 'text' for what a reader sees, 'meta' for metadata, 'name' for a packed file's path,
    'unread' for a part that could not be read."""
    suffix = Path(name).suffix.lower()
    if len(data) > MAX_BYTES:
        yield name, "unread", f"larger than {MAX_BYTES // 1024 // 1024} MB"
    elif suffix in OFFICE or suffix == ".zip":
        if depth > 3:
            yield name, "unread", "archive nested too deep"
            return
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                for info in zf.infolist():
                    where = f"{name}!{info.filename}"
                    if info.is_dir():
                        continue
                    if info.file_size > MAX_BYTES or info.flag_bits & 1:
                        yield where, "unread", "too large or encrypted"
                        continue
                    body = zf.read(info)
                    if suffix == ".zip":
                        yield where, "name", info.filename
                        yield from read_parts(where, body, depth + 1)
                    elif info.filename.startswith("docProps/"):
                        yield where, "meta", re.sub(r"<[^>]+>", " ", body.decode("utf-8", "replace"))
                    elif info.filename.endswith(".xml"):
                        xml = re.sub(r"</w:p>|</a:p>|</si>", "\n", body.decode("utf-8", "replace"))
                        yield where, "text", re.sub(r"<[^>]+>", "", xml)
                        for who in re.findall(r'w:author="([^"]*)"', xml):  # comments and tracked changes
                            yield where, "meta", who
                    else:
                        yield from read_parts(where, body, depth + 1)
        except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError, zlib.error) as exc:
            yield name, "unread", str(exc)[:80]
    elif suffix == ".pdf":
        yield name, "meta", _pdf_strings(data)
        yield name, "text", _pdf_text(data)
    elif suffix == ".png":
        yield name, "meta", _png_strings(data)
    elif suffix in TEXT:
        text = data.decode("utf-8", "replace")
        yield name, "text", text
        if suffix == ".svg":
            yield name, "meta", " ".join(re.findall(r"<metadata.*?</metadata>|<!--.*?-->|<(?:dc:creator|desc)>.*?<", text, re.S))
    elif suffix in {".jpg", ".jpeg", ".tif", ".tiff", ".eps", ".webp", ".gif"}:
        m = CLEAR_RE.search(data.decode("latin-1"))  # raw pixels: only names that cannot occur by chance
        yield name, "meta", m.group(0) if m else ""


def scan_file(name: str, data: bytes, own_words: str = "", package: bool = False) -> List[Finding]:
    """`own_words`: the researcher's AI declaration; a phrase that stands in it is a disclosure, not credit."""
    own = re.sub(r"\W+", " ", own_words).lower()
    out: List[Finding] = []
    for where, kind, text in read_parts(name, data):
        if kind == "unread":
            out.append((where, "unread", text))
        elif kind == "name":
            if package and is_internal(text):
                out.append((where, "internal", text))
        elif kind == "meta":
            out += _meta(where, text)
        else:
            out += [(f"{where}:{n}", "credit", words) for n, words in credits(text)
                    if re.sub(r"\W+", " ", words).lower().strip() not in own]
    return out


def is_internal(path: str) -> bool:
    parts = path.replace("\\", "/").split("/")
    return any(p.lower() in INTERNAL_DIRS for p in parts[:-1]) or bool(INTERNAL_FILES.search(parts[-1]))


# ----------------------------------------------------------------------------- commits

HOOK = """#!/bin/sh
# Refuses a commit message that credits an AI model or tool, whoever writes it. [C142]
if [ -f "{script}" ]; then exec {python} "{script}" message "$1"; fi
# Q1 Research OS was moved: check the usual trailers without it
! grep -iE "^(co-?authored|generated|assisted)-(by|with):.*(claude|codex|gpt|gemini|copilot|opencode)|noreply@anthropic|generated with .*(claude|codex|gemini)" "$1"
"""


def _git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        raise SystemExit(f"error: git {args[0]}: {done.stderr.strip()[:300]}")
    return done.stdout


def commit_problems(root: Path, *revisions: str) -> List[str]:
    out = []
    for block in _git(root, "log", "--format=%h%x1f%an <%ae>%x1f%cn <%ce>%x1f%B%x1e", *revisions).split("\x1e"):
        if not block.strip():
            continue
        sha, author, committer, body = block.strip("\n").split("\x1f")
        hits = [w for _, w in credits(body)] + [w for who in (author, committer) for _, _, w in _meta("", who)]
        out += [f"{sha}: {hits[0]}"] if hits else []
    return out


def install_hook(root: Path) -> str:
    """Put the commit-msg hook in place; a hook of the researcher's own is never replaced."""
    folder = Path(_git(root, "rev-parse", "--git-path", "hooks").strip())
    path = (folder if folder.is_absolute() else root / folder) / "commit-msg"
    text = HOOK.format(python=f'"{sys.executable}"' if not getattr(sys, "frozen", False) else "python3",
                       script=Path(__file__).resolve().as_posix())
    if path.exists() and "[C142]" not in path.read_text(encoding="utf-8", errors="replace"):
        return f"{path.name}: you already have your own hook; add this line to it: {text.splitlines()[2]}"
    path.parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_write_bytes(path, text.encode("utf-8"))  # LF also on Windows: git runs hooks with sh
    path.chmod(0o755)
    return ""


def main(argv: List[str]) -> int:
    what, rest = (argv or [""])[0], argv[1:]
    root = Path.cwd()
    if what == "message" and len(rest) == 1:
        text = sys.stdin.read() if rest[0] == "-" else Path(rest[0]).read_text(encoding="utf-8", errors="replace")
        text = text.split("# ------------------------ >8 ------------------------")[0]
        problems = [f"line {n}: {w}" for n, w in credits("\n".join(x for x in text.splitlines() if not x.startswith("#")))]
    elif what in ("commits", "history"):
        problems = commit_problems(root, *(rest or ["HEAD"]))
    else:
        print("usage: rosattrib.py message <file|-> | commits <git revisions...> | history")
        return 2
    for p in problems:
        print(f"AI credit: {p}")
    if what == "history":
        print(f"{len(problems)} commit(s) credit an AI. Listed only: history is never rewritten.")
        return 0
    if problems:
        print("The contribution and the responsibility are the author's: remove the line that credits an AI model or tool "
              "(co-author, 'generated with', thanks). Naming a command or a setting is fine. [C142]")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
