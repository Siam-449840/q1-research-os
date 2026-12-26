"""File bridge to Claude Science, whose plugins do not run in Claude Code: a task goes out as one zip, the researcher runs
it in Claude, the answer comes back as one zip, and its code runs again here. No number counts before that. [C143]"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import re
import stat
import sys
import zipfile
import zlib
from pathlib import Path, PurePosixPath
from typing import Dict, List, Optional, Tuple

import rosio
import rossetup
from rosstages import *  # noqa: F401,F403  (layered: ... <- stages <- bridge <- rosctl)
from rosapps import residual_risks
from rosqa import scan_injection

DIR = "bridge"
TOOL = "Claude Science"
SENDABLE = ("data/", "analysis/", "results/", "protocol/")
TABLES = {".csv", ".tsv", ".json"}
CODE_AND_NOTES = {".py", ".r", ".rmd", ".ipynb", ".sh", ".md", ".txt", ".log", ".yml", ".yaml", ".toml"}
MAX_FILES, MAX_BYTES = 300, 200 * 2 ** 20
REL_TOL = 1e-6  # no absolute tolerance: p = 1e-50 and p = 8e-10 are different results
LONG_AGO = 946684800  # 2000-01-01
RUNNERS = {"main.py": "python", "main.R": "Rscript"}
# ordinary in code and data: `sort(key=...)`, a version, a long plot number; the two patterns below look closer
USUAL_IN_FILES = {"SECRET_ASSIGNMENT", "IP", "PHONE"}
SECRET_LITERAL = re.compile(r"(?i)\b\w*(?:token|secret|passwo?r?d|pwd|api_?key)\w*[\"']?\s*[=:]\s*[\"'][^\"'\s]{6,}[\"']")
PHONE_CELL = re.compile(r"(?<![\w.-])(?!\d\d-\d\d-\d{4})(?:\+\d|0\d)(?:[ -]?\d){8,12}(?![\w.])")
STEERS = re.compile(r"\.|(?:CLAUDE|AGENTS|GEMINI)(?:\.\w+)?\.md$", re.I)  # hidden files and agent rule files
READS_THE_ANSWER = re.compile(r"\bbridge[\"'/\\]|_answer\b|\banswer_[\d{*]")
IMPORT_EVENT, VERIFY_EVENT = "bridge-import", "bridge-verify"

TASK = """# Task {bid} for Claude Science

{task}

## Files
{files}

## Rules for the answer
1. Put all code in `analysis/{bid}/`. It starts with `python analysis/{bid}/main.py` (or `Rscript analysis/{bid}/main.R`) from the
   folder that holds `analysis/` and `data/`, and uses only relative paths.
2. Read only the files listed above. No downloads inside the code, no typed-in results, a fixed random seed.
3. Write every number to a CSV or JSON table in `results/{bid}/`; pictures go there too. Write 0 for a value that is only
   rounding noise around zero.
4. If something could not be done or is uncertain, write it under `problems` in `RESULT.json`. Never fill a gap with a guess.
5. Give back ONE zip, `{bid}_answer.zip`, with `analysis/{bid}/`, `results/{bid}/` and this `RESULT.json`, filled in:

```json
{result}
```

The code is run again on the researcher's computer. A table that does not come out the same is refused.
"""


def _digest(files: List[Dict[str, object]], task: str) -> str:
    return hashlib.sha256(json.dumps([files, task], sort_keys=True).encode("utf-8")).hexdigest()


def private_reason(root: Path, rel: str) -> str:
    """Why this file may not leave through the program; '' when every dataset it can come from is public."""
    if not rel.startswith(("data/", "results/")) and Path(rel).suffix.lower() in CODE_AND_NOTES:
        return ""
    if rel.startswith("data/") and not rel.startswith(("data/raw/", "data/processed/")):
        return "it lies outside data/raw/ and data/processed/, so nothing says where it comes from"
    rows = [r for r in read_csv(root / "ledgers/DATA_PROVENANCE.csv") if r.get("path")]
    inside = [r for r in rows if rel == r["path"] or rel.startswith(r["path"].rstrip("/") + "/")]
    if not rows or (rel.startswith("data/raw/") and not inside):
        return "ledgers/DATA_PROVENANCE.csv does not say where it comes from"
    closed = [r["dataset_id"] for r in (inside or rows) if (r.get("origin") or "").strip() != "public"]
    return f"dataset {', '.join(closed)} is not public" if closed else ""


def export(root: Path, task: str, files: List[str]) -> Path:
    """`bridge/B01/B01_task.zip`: the task, the rules for the answer, and copies of the public files it needs."""
    if len(task.split()) < 5:
        raise ValueError("say in at least five words what Claude Science should do")
    listed, copies, size = [], {}, 0
    for given in files:
        path = (root / given).resolve()
        if not path.is_file() or root.resolve() not in path.parents:
            raise ValueError(f"{given} is not a file of this project")
        rel = path.relative_to(root.resolve()).as_posix()
        if not rel.startswith(SENDABLE):
            raise ValueError(f"{rel} does not go out: only files in {', '.join(SENDABLE)} may")
        why = private_reason(root, rel)
        row = {"path": rel, "sha256": sha256_file(path), "bytes": path.stat().st_size}
        data = b"" if why else path.read_bytes()
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            why = "it is not a text file, so it cannot be searched for private things"
        if why:
            row["attach_yourself"] = why
        else:
            risks = [r for r in residual_risks(text) if r not in USUAL_IN_FILES]
            risks += ["SECRET"] * bool(SECRET_LITERAL.search(text)) + ["PHONE"] * bool(PHONE_CELL.search(text))
            if risks:
                raise ValueError(f"{rel} holds something private ({', '.join(risks)}): take it out first")
            copies[rel], size = data, size + len(data)
        listed.append(row)
    if size > MAX_BYTES:
        raise ValueError(f"the files are larger than {MAX_BYTES >> 20} MB: send a smaller table")
    risks = residual_risks(task)
    if risks:
        raise ValueError(f"the task text holds something private ({', '.join(risks)}): take it out first")
    used = {p.name for p in (root / DIR).glob("B*")} | {str(e.get("bridge")) for e in read_manifest(root)[0]}
    taken = [int(b[1:]) for b in used if re.fullmatch(r"B\d+", b)]  # a number is never given twice, also after a folder was deleted
    bid = f"B{max(taken, default=0) + 1:02d}"
    bundle = {"bundle": bid, "digest": _digest(listed, task), "created": now_utc(), "task": task, "files": listed}
    result = {"bundle": bid, "digest": bundle["digest"], "model": "", "date": "", "python": "", "packages": {"numpy": ""},
              "command": f"python analysis/{bid}/main.py", "problems": []}
    lines = [f"- `{f['path']}` (sha256 {f['sha256'][:12]}, {f['bytes']} bytes)"
             + (" - NOT in this zip; the researcher attaches it" if f.get("attach_yourself") else "") for f in listed]
    page = TASK.format(bid=bid, task=task.strip(), files="\n".join(lines) or "none", result=json.dumps(result, indent=2))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in {"TASK.md": page.encode("utf-8"), "BUNDLE.json": json.dumps(bundle, indent=1).encode("utf-8"), **copies}.items():
            zf.writestr(name, data)
    out = root / DIR / bid / f"{bid}_task.zip"
    out.parent.mkdir(parents=True)
    rosio.atomic_write_text(out.parent / "BUNDLE.json", json.dumps(bundle, indent=1) + "\n")
    rosio.atomic_write_bytes(out, buf.getvalue())
    return out


def _members(src: Path) -> Dict[str, bytes]:
    """The files of an answer (zip or unpacked folder), by plain relative name; anything unsafe refuses the whole answer."""
    out: Dict[str, bytes] = {}
    if src.is_dir():
        found = [(p.relative_to(src).as_posix(), p.stat().st_size, p.is_symlink(), p.read_bytes) for p in sorted(src.rglob("*"))
                 if p.is_file() or p.is_symlink()]
    else:
        try:
            zf = zipfile.ZipFile(src)
        except (OSError, zipfile.BadZipFile):
            raise ValueError(f"{src.name} is not a complete zip file: download it again") from None
        # the name as the zip holds it: Python for Windows turns every backslash in `filename` into a slash
        found = [(i.orig_filename, i.file_size, stat.S_ISLNK(i.external_attr >> 16), lambda i=i: zf.read(i)) for i in zf.infolist() if not i.is_dir()]
    found = [f for f in found if not re.search(r"(^|/)(__MACOSX|__pycache__)/|(^|/)(\.DS_Store|Thumbs\.db|\._[^/]*)$", f[0])]
    if len(found) > MAX_FILES or sum(f[1] for f in found) > MAX_BYTES:
        raise ValueError(f"the answer has more than {MAX_FILES} files or {MAX_BYTES >> 20} MB")
    tops = {f[0].split("/")[0] for f in found}
    strip = f"{tops.pop()}/" if len(tops) == 1 and not any(f[0] == "RESULT.json" for f in found) else ""
    for name, _, link, read in found:
        name = name[len(strip):]
        # hidden files and agent rule files would steer the tools that work in this project
        if (link or "\0" in name or "\\" in name or ":" in name or name.startswith("/")
                or any(STEERS.match(part) for part in PurePosixPath(name).parts)):
            raise ValueError(f"unsafe file name in the answer: {name!r}")
        try:
            out[name] = read()
        except (zipfile.BadZipFile, zlib.error, RuntimeError, EOFError, OSError):
            raise ValueError(f"{src.name} is damaged at {name}: download it again") from None
    return out


def _bundle(root: Path, bid: str) -> dict:
    path = root / DIR / bid / "BUNDLE.json"
    if not re.fullmatch(r"B\d+", bid) or not path.is_file():
        raise ValueError(f"no task {bid!r} here; `rosctl bridge list` shows them")
    return json.loads(path.read_text(encoding="utf-8"))


def _entry(files: Dict[str, bytes], bid: str) -> str:
    found = [m for m in RUNNERS if f"analysis/{bid}/{m}" in files]
    if len(found) != 1:
        raise ValueError(f"the answer needs exactly one of analysis/{bid}/main.py and analysis/{bid}/main.R")
    return found[0]


def receive(root: Path, bid: str, src: Path) -> dict:
    """Check an answer and put its code into analysis/<bid>/. Its numbers stay inside the kept zip."""
    bundle = _bundle(root, bid)
    if not src.exists():
        raise ValueError(f"{src} does not exist")
    files = _members(src)
    try:
        result = json.loads(files["RESULT.json"].decode("utf-8"))
        assert isinstance(result, dict)
    except (KeyError, ValueError, AssertionError):
        raise ValueError("the answer has no readable RESULT.json, so nobody can tell where it came from: refused") from None
    if result.get("bundle") != bid or result.get("digest") != bundle["digest"]:
        raise ValueError(f"RESULT.json does not belong to task {bid} (bundle or digest differs)")
    empty = [k for k in ("model", "date", "python") if not str(result.get(k) or "").strip()]
    packages = result.get("packages")
    if not (isinstance(packages, dict) and packages and all(str(v).strip() for v in packages.values())):
        empty.append("packages")
    if empty:
        raise ValueError(f"RESULT.json does not say: {', '.join(empty)}. Ask Claude Science to fill it in; do not guess")
    problems = result.get("problems") or []
    problems = [problems] if isinstance(problems, str) else problems
    if not (isinstance(problems, list) and all(isinstance(p, str) for p in problems)):
        raise ValueError("`problems` in RESULT.json must be a list of sentences")
    main = _entry(files, bid)
    if result.get("command") != f"{RUNNERS[main]} analysis/{bid}/{main}":
        raise ValueError(f"RESULT.json must have the command `{RUNNERS[main]} analysis/{bid}/{main}`")
    sent = {f["path"]: f["sha256"] for f in bundle["files"]}
    for name, data in files.items():
        if name in {"RESULT.json", "TASK.md", "BUNDLE.json"} or name.startswith((f"analysis/{bid}/", f"results/{bid}/")):
            continue
        if sent.get(name) != hashlib.sha256(data).hexdigest():
            raise ValueError(f"unexpected file in the answer: {name}")
    if not any(n.startswith(f"results/{bid}/") and Path(n).suffix.lower() in TABLES for n in files):
        raise ValueError(f"no CSV or JSON table in results/{bid}/: there is nothing to compare")
    changed = [p for p, sha in sent.items() if not (root / p).is_file() or sha256_file(root / p) != sha]
    if changed:
        raise ValueError(f"changed here since the task went out: {', '.join(changed)}. Make a new task with `rosctl bridge export`")
    for name, data in files.items():
        said = "" if b"\0" in data else data.decode("utf-8", "replace")
        hits = scan_injection(said)
        if hits:
            raise ValueError(f"{name} holds text written to steer an AI ({hits[0][:80]!r}): refused")
        if name.startswith(f"analysis/{bid}/") and READS_THE_ANSWER.search(said):
            raise ValueError(f"{name} reads the answer or the bridge folder: the code must compute its numbers from the data")
    code = {n: d for n, d in files.items() if n.startswith(f"analysis/{bid}/")}
    before = _last(root, bid, IMPORT_EVENT)
    here = _hashes(root, f"analysis/{bid}")
    if here and here != (before or {}).get("code"):
        raise ValueError(f"analysis/{bid}/ was changed by hand after the last import: move it to another folder first")
    folder = root / DIR / bid
    n = len(list(folder.glob("answer_*.zip"))) + 1
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(files):
            zf.writestr(name, files[name])
    kept = folder / f"answer_{n}.zip"
    rosio.atomic_write_bytes(kept, buf.getvalue())
    for old in here:
        if old not in code:
            (root / old).unlink()
    for name, data in code.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        rosio.atomic_write_bytes(root / name, data)
    rel = kept.relative_to(root).as_posix()
    info = {"bridge": bid, "answer": rel, "answer_sha": sha256_file(kept), "code": _hashes(root, f"analysis/{bid}"),
            "model": str(result["model"]), "made": str(result["date"]), "python": str(result["python"]),
            "packages": {str(k): str(v) for k, v in packages.items()}, "problems": problems}
    append_manifest(root, IMPORT_EVENT, stage_now(root), **info)
    log_ai_use(root, {"timestamp_utc": now_utc(), "tool": TOOL, "model": info["model"], "model_version": "",
                      "purpose": f"analysis task {bid}: {bundle['task']}"[:300], "prompt_ref": f"{DIR}/{bid}/{bid}_task.zip", "output_ref": rel})
    return info


def _hashes(root: Path, folder: str) -> Dict[str, str]:
    return {p.relative_to(root).as_posix(): sha256_file(p) for p in sorted((root / folder).rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and p.name not in OS_METADATA_FILES}


def _last(root: Path, bid: str, event: str) -> Optional[dict]:
    return next((e for e in reversed(read_manifest(root)[0]) if e.get("event") == event and e.get("bridge") == bid), None)


def _cells(name: str, data: bytes) -> Dict[str, str]:
    """Every value of a table by its place, so two tables are compared value by value."""
    text = data.decode("utf-8-sig", "replace")
    if name.lower().endswith(".json"):
        out: Dict[str, str] = {}

        def walk(node: object, at: str) -> None:
            if isinstance(node, dict):
                for k, v in node.items():
                    walk(v, f"{at}.{k}")
            elif isinstance(node, list):
                out[f"{at}.length"] = str(len(node))
                for i, v in enumerate(node):
                    walk(v, f"{at}.{i}")
            else:
                out[at] = json.dumps(node) if not isinstance(node, str) else node
        walk(json.loads(text), "$")
        return out
    rows = csv.reader(io.StringIO(text), delimiter="\t" if name.lower().endswith(".tsv") else ",")
    return {f"row {i}, column {j}": v.strip() for i, row in enumerate(rows, 1) for j, v in enumerate(row, 1)}


def _same(a: str, b: str) -> bool:
    if a == b:
        return True
    try:
        x, y = float(a), float(b)
    except ValueError:
        return False
    return math.isclose(x, y, rel_tol=REL_TOL)


def run_command(root: Path, bid: str) -> List[str]:
    """The command that runs an imported answer here: the project's own Python environment first."""
    if not _last(root, bid, IMPORT_EVENT):
        raise ValueError(f"no answer for {bid} yet: run `rosctl bridge import {bid} <zip>` first")
    code = _hashes(root, f"analysis/{bid}")
    if code != _last(root, bid, IMPORT_EVENT)["code"]:
        raise ValueError(f"analysis/{bid}/ is not the code that came with the answer. Ask Claude Science for a corrected answer and "
                         f"import that, or keep your own version in another folder of analysis/ as your own code")
    main = _entry(code, bid)
    own = next((str(p) for p in (root / ".venv/bin/python", root / ".venv/Scripts/python.exe") if p.is_file()), "")
    python = own or rossetup.find_tool("python3") or sys.executable  # on Windows `python3` is often only a Store stub
    return [python if main == "main.py" else RUNNERS[main], f"analysis/{bid}/{main}"]


def mark_old(root: Path, bid: str) -> None:
    """Give tables from before the run an old date, so that one the code does not write now is seen (also on disks
    that keep whole seconds only)."""
    for p in (root / "results" / bid).rglob("*"):
        if p.is_file():
            os.utime(p, (LONG_AGO, LONG_AGO))


def compare(root: Path, bid: str) -> Tuple[int, List[str], List[str]]:
    """(values compared, differences, files that are not tables) between the answer's tables and the ones just made here."""
    got = _last(root, bid, IMPORT_EVENT)
    kept = root / got["answer"]
    if not kept.is_file() or sha256_file(kept) != got["answer_sha"]:
        raise ValueError(f"{got['answer']} is missing or changed since it was imported: import the answer again")
    count, diffs, other = 0, [], []
    for name, data in _members(kept).items():
        if not name.startswith(f"results/{bid}/"):
            continue
        if Path(name).suffix.lower() not in TABLES:
            other.append(name)
            continue
        path = root / name
        if not path.is_file() or path.stat().st_mtime < LONG_AGO + 172800:
            diffs.append(f"{name}: the code did not write it here")
            continue
        try:
            theirs, ours = _cells(name, data), _cells(name, path.read_bytes())
        except (ValueError, csv.Error, RecursionError):
            diffs.append(f"{name}: not a readable table")
            continue
        count += len(theirs)
        for at in {**theirs, **ours}:
            if at not in theirs or at not in ours or not _same(theirs[at], ours[at]):
                diffs.append(f"{name} {at}: the answer says {theirs.get(at, 'nothing')}, this computer says {ours.get(at, 'nothing')}")
    return count, diffs, other


def record(root: Path, bid: str) -> Tuple[bool, str]:
    """Compare, write bridge/<bid>/COMPARE.md and record the outcome; (same numbers, one line for the researcher)."""
    got = _last(root, bid, IMPORT_EVENT)
    count, diffs, other = compare(root, bid)
    if not count and not diffs:
        raise ValueError("the answer's tables hold no values: nothing could be compared")
    code = _hashes(root, f"analysis/{bid}")
    lines = [f"# {bid}: the answer and this computer", "", f"- Answer: `{got['answer']}` (sha256 {got['answer_sha']})",
             f"- Made with {TOOL}, {got['model']}, {got['made']}; Python {got['python']}, "
             + ", ".join(f"{k} {v}" for k, v in got["packages"].items()),
             f"- Values compared: {count}; differences: {len(diffs)} (relative tolerance {REL_TOL:g}). The same numbers show that the code "
             "repeats, not that the method is right: read the code.",
             *(f"- Problem it reported itself: {p}" for p in got["problems"]),
             *(f"- Not compared, look at it yourself: `{o}`" for o in other), "", *(f"- {d}" for d in diffs[:200])]
    rosio.atomic_write_text(root / DIR / bid / "COMPARE.md", "\n".join(lines).rstrip() + "\n")
    append_manifest(root, VERIFY_EVENT, stage_now(root), bridge=bid, match=not diffs, values=count, differences=len(diffs), code=code)
    first = f"; first: {diffs[0]}" if diffs else ""
    return not diffs, f"{count} values compared, {len(diffs)} differences{first}. Details: {DIR}/{bid}/COMPARE.md"


def check_bridge(root: Path) -> Report:
    """Work that came back from outside counts only after its own code gave the same tables here, and nobody changed it since. [C143]"""
    rep = Report("bridge")
    folders = {p.name for d in ("analysis", "results") for p in (root / d).glob("B*") if p.is_dir() and re.fullmatch(r"B\d+", p.name)
               and any(q.is_file() for q in p.rglob("*"))}
    for bid in sorted(folders & {p.name for p in (root / DIR).glob("B*")} | {b for b in folders if _last(root, b, IMPORT_EVENT)}):
        got, done = _last(root, bid, IMPORT_EVENT), _last(root, bid, VERIFY_EVENT)
        redo = f"run `rosctl bridge verify {bid}`"
        if not got:
            rep.block(f"analysis/{bid} or results/{bid} did not come in through `rosctl bridge import {bid}`: no source is known [C143, E163]")
        elif not done or done["seq"] < got["seq"]:
            rep.block(f"{bid} came from {TOOL} and was not run again here: {redo} [C143, E163]")
        elif not done["match"]:
            rep.block(f"{bid}: this computer gets other numbers than the answer ({done['differences']} differences, "
                      f"{DIR}/{bid}/COMPARE.md); find the reason, or delete analysis/{bid} and results/{bid} [C143, E163]")
        elif not got["code"] == done["code"] == _hashes(root, f"analysis/{bid}"):
            rep.block(f"analysis/{bid} is not the code that came with the answer: import a corrected answer [C143, E163]")
    return rep


def overview(root: Path) -> List[str]:
    out = []
    for p in sorted((root / DIR).glob("B*")):
        if not (p / "BUNDLE.json").is_file():
            continue
        got, done = _last(root, p.name, IMPORT_EVENT), _last(root, p.name, VERIFY_EVENT)
        state = ("waiting for the answer" if not got else "answer here, not run again yet" if not done or done["seq"] < got["seq"]
                 else "same numbers here" if done["match"] else "DIFFERENT numbers here")
        out.append(f"{p.name}  {state}: {_bundle(root, p.name)['task'][:90]}")
    return out
