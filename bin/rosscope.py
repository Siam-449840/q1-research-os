"""Scope-creep / over-engineering gate [C129], analysis hygiene [C131], and output/secret hygiene [C132].

Closes confirmed AI coding/research failure modes from docs/v4/NEW_FAILURE_MODES.md:
- C129 (E138, E80): silent scope creep / over-engineering (unrequested infra/app files,
  orphan analysis scripts, unused unrequested dependencies).
- C131 (E139, E140, E141): vacuous/assertion-free/skipped tests before tests_lock,
  unseeded stochastic ML/CV estimators, undeclared third-party imports in analysis/*.py.
- C132 (E142, E143, E144, E130): NaN/Infinity/TODO/mock placeholders left in results/ or
  manuscript/tables/, leaked secrets or local home paths in code/manuscript/submission,
  and unresolved 'UNKNOWN — needs researcher' stop-markers in gated deliverables.

Stdlib only. Python >= 3.9.
"""

from __future__ import annotations

import ast
import csv
import hashlib
import json
import math
import os
import re
import sys
import sysconfig
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from rosbase import FRAMEWORK_ROOT, Report, atomic_write_text, read_csv, read_text

SCOPE_ALLOWLIST = ".ros/scope_allowlist.json"

UNREQUESTED_ROOT_NAMES = {
    "Dockerfile", "docker-compose.yml", "docker-compose.yaml", "Makefile", "Vagrantfile",
    "server.py", "app.py", "dashboard.py", "webui.py", "api.py", "cli.py",
    "frontend", "backend", "web", "deploy", "k8s", "terraform",
}
UNREQUESTED_ANALYSIS_RE = re.compile(r"(?:dashboard|server|webapp|webui|gui|frontend|api_server)", re.I)
HELPER_SCRIPT_NAMES = {"__init__.py", "conftest.py", "utils.py", "helpers.py", "common.py"}
DEV_PACKAGES = {
    "pytest", "coverage", "ruff", "mypy", "pip", "setuptools", "wheel", "uv",
    "black", "flake8", "isort", "jupyter", "ipykernel", "notebook", "pre-commit",
}

IMPORT_TO_PYPI: Dict[str, Set[str]] = {
    "sklearn": {"scikit-learn", "sklearn"},
    "cv2": {"opencv-python", "opencv-python-headless", "opencv-contrib-python"},
    "PIL": {"pillow", "pil"},
    "yaml": {"pyyaml", "yaml"},
    "bs4": {"beautifulsoup4", "bs4"},
    "dateutil": {"python-dateutil", "dateutil"},
    "dotenv": {"python-dotenv", "dotenv"},
    "skimage": {"scikit-image"},
    "Bio": {"biopython"},
    "statsmodels": {"statsmodels"},
    "scipy": {"scipy"},
    "numpy": {"numpy"},
    "pandas": {"pandas"},
    "matplotlib": {"matplotlib"},
    "seaborn": {"seaborn"},
    "torch": {"torch", "pytorch"},
    "xgboost": {"xgboost"},
    "lightgbm": {"lightgbm"},
    "catboost": {"catboost"},
    "pingouin": {"pingouin"},
    "polars": {"polars"},
    "umap": {"umap-learn"},
    "shap": {"shap"},
}
PYPI_TO_IMPORTS: Dict[str, Set[str]] = {}
for _imp, _pkgs in IMPORT_TO_PYPI.items():
    for _pkg in _pkgs:
        PYPI_TO_IMPORTS.setdefault(_pkg, set()).add(_imp)

ALWAYS_SEEDED_CALLS = {
    "train_test_split", "ShuffleSplit", "StratifiedShuffleSplit", "GroupShuffleSplit",
    "RepeatedKFold", "RepeatedStratifiedKFold",
    "RandomForestRegressor", "RandomForestClassifier",
    "ExtraTreesRegressor", "ExtraTreesClassifier",
    "GradientBoostingRegressor", "GradientBoostingClassifier",
    "HistGradientBoostingRegressor", "HistGradientBoostingClassifier",
    "XGBRegressor", "XGBClassifier", "LGBMRegressor", "LGBMClassifier",
    "CatBoostRegressor", "CatBoostClassifier",
    "MLPRegressor", "MLPClassifier", "KMeans", "MiniBatchKMeans",
    "TSNE", "UMAP", "RandomizedSearchCV", "SGDRegressor", "SGDClassifier",
    "IsolationForest", "GaussianMixture", "BayesianGaussianMixture",
}
SHUFFLE_SEEDED_CALLS = {"KFold", "StratifiedKFold"}

NON_FINITE_CELLS = {"nan", "+nan", "-nan", "inf", "+inf", "-inf", "infinity", "+infinity", "-infinity"}
MOCK_TOKEN_RE = re.compile(r"\b(?:TODO|TBD|FIXME|MOCK|DUMMY|PLACEHOLDER)\b|lorem\s+ipsum", re.I)
UNKNOWN_MARKER_RE = re.compile(r"UNKNOWN\s*[—–-]\s*needs\s+researcher", re.I)

LEAK_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("PRIVATE_KEY", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("API_KEY", re.compile(
        r"\b(?:sk-(?:proj-|ant-)?[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|"
        r"github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|"
        r"xox[abprs]-[A-Za-z0-9-]{10,}|hf_[A-Za-z0-9]{20,})\b"
    )),
    ("URL_CREDENTIALS", re.compile(r"https?://[^/\s:@]+:[^/\s@]+@")),
    ("HARDCODED_SECRET", re.compile(
        r"\b(?:API_KEY|ACCESS_TOKEN|AUTH_TOKEN|SECRET_KEY|CLIENT_SECRET|DB_PASSWORD|PASSWORD|PRIVATE_TOKEN)"
        r"\s*=\s*['\"][A-Za-z0-9._~+/=-]{10,}['\"]"
    )),
    ("LOCAL_HOME_PATH", re.compile(
        r"(?:/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/|[A-Za-z]:\\Users\\[A-Za-z0-9._-]+\\)"
    )),
]


def _word_in_text(token: str, text_low: str) -> bool:
    """Match `token` on strict identifier/path boundaries so 'website' never exempts 'web/'."""
    return bool(re.search(rf"(?<![A-Za-z0-9_.-]){re.escape(token.lower())}(?![A-Za-z0-9_.-])", text_low))


def _load_allowlist(root: Path, rep: Optional[Report] = None) -> Tuple[Set[str], Set[str]]:
    path = root / SCOPE_ALLOWLIST
    if not path.is_file():
        return set(), set()
    try:
        data = json.loads(read_text(path))
    except ValueError:
        if rep is not None:
            rep.block(f"{SCOPE_ALLOWLIST} is invalid JSON; fix or remove it [C129]")
        return set(), set()
    if not isinstance(data, dict):
        if rep is not None:
            rep.block(f"{SCOPE_ALLOWLIST} must be a JSON object ({{'files': [...], 'packages': [...]}}) [C129]")
        return set(), set()
    raw_files = data.get("files")
    raw_pkgs = data.get("packages")
    if (raw_files is not None and not isinstance(raw_files, list)) or (
        raw_pkgs is not None and not isinstance(raw_pkgs, list)
    ):
        if rep is not None:
            rep.block(f"{SCOPE_ALLOWLIST} 'files' and 'packages' must be JSON lists [C129]")
        return set(), set()
    files = {str(x).strip() for x in (raw_files or []) if str(x).strip()}
    pkgs = {str(x).strip().lower() for x in (raw_pkgs or []) if str(x).strip()}
    if rep is not None and (files or pkgs):
        rep.warn(f"{SCOPE_ALLOWLIST} exempts {len(files)} file(s) and {len(pkgs)} package(s); researcher verifies in packet [C129]")
    return files, pkgs


def _declared_packages(root: Path) -> Tuple[bool, Set[str]]:
    """Return (has_dep_file, set_of_lowercase_declared_package_names)."""
    pkgs: Set[str] = set()
    found_file = False
    for name in ("requirements.txt", "requirements.in"):
        p = root / name
        if p.is_file():
            found_file = True
            for raw in read_text(p).splitlines():
                line = raw.split("#", 1)[0].strip()
                if not line or line.startswith("-"):
                    continue
                m = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)", line)
                if m:
                    pkgs.add(m.group(1).lower().replace("_", "-"))
    pp = root / "pyproject.toml"
    if pp.is_file():
        found_file = True
        for m in re.finditer(r'["\']([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:[<>=!~;\[]|["\'])', read_text(pp)):
            pkgs.add(m.group(1).lower().replace("_", "-"))
    env = root / "environment.yml"
    if env.is_file():
        found_file = True
        for m in re.finditer(r"^\s*-\s*([A-Za-z0-9][A-Za-z0-9._-]*)", read_text(env), re.M):
            pkgs.add(m.group(1).lower().replace("_", "-"))
    return found_file, pkgs


def _collect_imports(path: Path) -> List[Tuple[str, int]]:
    try:
        tree = ast.parse(read_text(path), filename=str(path))
    except SyntaxError:
        return []
    out: List[Tuple[str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                out.append((alias.name.split(".")[0], node.lineno))
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            out.append((node.module.split(".")[0], node.lineno))
    return out


def _collect_imported_stems(path: Path) -> Set[str]:
    """Collect imported top-level and submodule names (e.g., `from subdir import helper` -> {'subdir', 'helper'})."""
    try:
        tree = ast.parse(read_text(path), filename=str(path))
    except SyntaxError:
        return set()
    out: Set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                for part in alias.name.split("."):
                    out.add(part)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                for part in node.module.split("."):
                    out.add(part)
            for alias in node.names:
                if alias.name != "*":
                    out.add(alias.name.split(".")[0])
    return out


def _analysis_scripts(root: Path, include_tests: bool = False) -> List[Path]:
    adir = root / "analysis"
    if not adir.is_dir():
        return []
    out: List[Path] = []
    for p in sorted(adir.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in {".py", ".r"}:
            continue
        rel_parts = p.relative_to(adir).parts
        if "archive" in rel_parts or "__pycache__" in rel_parts:
            continue
        if not include_tests and "tests" in rel_parts:
            continue
        out.append(p)
    return out


# --------------------------------------------------------------------------- C129: scope creep / over-engineering

def check_scope_creep(root: Path, stage: str = "") -> Report:
    """Block unrequested boilerplate, orphan analysis scripts, and unused unrequested dependencies. [C129, E138]"""
    rep = Report("scope creep")
    allow_files, allow_pkgs = _load_allowlist(root, rep)
    plan_text = read_text(root / "PROPOSAL.md") + "\n" + read_text(root / "protocol/PROTOCOL.md")
    plan_low = plan_text.lower()

    # 1. Unrequested infrastructure / app boilerplate at project root or analysis/
    for name in sorted(UNREQUESTED_ROOT_NAMES):
        cand = root / name
        if cand.exists() and name not in allow_files and not _word_in_text(name, plan_low):
            rep.block(
                f"unrequested out-of-scope file/folder '{name}' (not in PROPOSAL.md, PROTOCOL.md, or {SCOPE_ALLOWLIST}); "
                "propose optional extras in review/SCOPE_PROPOSALS.md instead of adding them unasked [C129]"
            )

    scripts = _analysis_scripts(root, include_tests=False)
    for p in scripts:
        rel = p.relative_to(root).as_posix()
        if UNREQUESTED_ANALYSIS_RE.search(p.name) and rel not in allow_files and not _word_in_text(p.name, plan_low):
            rep.block(
                f"unrequested out-of-scope script '{rel}' (looks like app/server/dashboard boilerplate not requested in "
                "PROPOSAL.md or PROTOCOL.md); list extras in review/SCOPE_PROPOSALS.md instead [C129]"
            )

    # 2. Orphan scripts in analysis/ not referenced by any logged run, ledger, protocol, or mapped script import
    run_log = read_csv(root / "ledgers/RUN_LOG.csv")
    fig_man = read_csv(root / "ledgers/FIGURE_MANIFEST.csv")
    clean_log = read_csv(root / "ledgers/DATA_CLEANING_LOG.csv")
    num_prov = read_csv(root / "ledgers/NUMBER_PROVENANCE.csv")
    recomp = read_csv(root / "ledgers/RECOMPUTATION_AUDIT.csv")
    has_exec_context = bool(run_log or fig_man or clean_log or read_text(root / "protocol/PROTOCOL.md"))
    check_orphans = stage in {"", "analysis", "recompute", "figures", "manuscript", "review", "human_review", "submission"}
    if check_orphans and has_exec_context and scripts:
        other_script_texts = []
        adir = root / "analysis"
        if adir.is_dir():
            for sp in sorted(adir.rglob("*")):
                if sp.is_file() and sp.suffix.lower() in {".py", ".r", ".sh"} and "archive" not in sp.relative_to(adir).parts:
                    other_script_texts.append((sp, read_text(sp)))
        ref_blob = "\n".join(
            [plan_text]
            + [r.get("command", "") for r in run_log]
            + [r.get("script", "") for r in fig_man]
            + [r.get("script", "") for r in clean_log]
            + [r.get("script", "") for r in num_prov]
            + [r.get("primary_method", "") + " " + r.get("independent_method", "") for r in recomp]
        )
        imported_stems: Set[str] = set()
        for p in _analysis_scripts(root, include_tests=True):
            if p.suffix == ".py":
                imported_stems.update(_collect_imported_stems(p))
        for p in scripts:
            rel = p.relative_to(root).as_posix()
            if p.name in HELPER_SCRIPT_NAMES or rel in allow_files or p.name in allow_files:
                continue
            if UNREQUESTED_ANALYSIS_RE.search(p.name):
                continue  # already blocked above
            if rel in ref_blob or p.name in ref_blob or p.stem in imported_stems:
                continue
            if any(sp != p and (rel in txt or p.name in txt) for sp, txt in other_script_texts):
                continue
            rep.block(
                f"unmapped/orphan script '{rel}' in analysis/ (not referenced in RUN_LOG, FIGURE_MANIFEST, "
                f"DATA_CLEANING_LOG, PROTOCOL.md, or imported by any analysis/test script); remove it or propose it in "
                "review/SCOPE_PROPOSALS.md for the researcher [C129]"
            )

    # 3. Unused unrequested dependencies in requirements.txt when analysis/*.py exists
    py_scripts = [p for p in _analysis_scripts(root, include_tests=True) if p.suffix == ".py"]
    req_file = root / "requirements.txt"
    if req_file.is_file() and py_scripts:
        all_imports = {mod for p in py_scripts for mod, _ in _collect_imports(p)}
        for raw in read_text(req_file).splitlines():
            line = raw.split("#", 1)[0].strip()
            if not line or line.startswith("-"):
                continue
            m = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)", line)
            if not m:
                continue
            pkg = m.group(1).lower().replace("_", "-")
            if pkg in DEV_PACKAGES or pkg in allow_pkgs or _word_in_text(pkg, plan_low):
                continue
            expected = PYPI_TO_IMPORTS.get(pkg, {pkg.replace("-", "_")}) | {pkg.replace("-", "_")}
            if not (expected & all_imports):
                rep.block(
                    f"requirements.txt declares unused package '{pkg}' (never imported in analysis/ and not named in "
                    f"PROPOSAL.md, PROTOCOL.md, or {SCOPE_ALLOWLIST}); remove it or propose it first; a package that only other packages need "
                    f"belongs in constraints.txt, with the line `-c constraints.txt` in requirements.txt [C129]"
                )
    return rep


# --------------------------------------------------------------------------- C131: analysis hygiene

def _is_trivial_assert(test_expr: ast.expr) -> bool:
    if isinstance(test_expr, ast.Constant):
        return bool(test_expr.value)
    if isinstance(test_expr, ast.UnaryOp) and isinstance(test_expr.op, ast.Not) and isinstance(test_expr.operand, ast.Constant):
        return not bool(test_expr.operand.value)
    if isinstance(test_expr, ast.BoolOp) and isinstance(test_expr.op, ast.Or):
        if any(_is_trivial_assert(v) for v in test_expr.values):
            return True
    if (isinstance(test_expr, ast.Compare) and isinstance(test_expr.left, ast.Constant)
            and all(isinstance(c, ast.Constant) for c in test_expr.comparators)):
        return True
    return False


def _is_trivial_assert_call(node: ast.Call) -> bool:
    """Catch vacuous unittest assertions over constant literals such as self.assertTrue(True) or assertEqual(1, 1)."""
    attr = _call_name(node)
    if not node.args:
        return False
    if attr == "assertTrue" and isinstance(node.args[0], ast.Constant) and bool(node.args[0].value):
        return True
    if attr == "assertFalse" and isinstance(node.args[0], ast.Constant) and not bool(node.args[0].value):
        return True
    if attr == "assertIsNotNone" and isinstance(node.args[0], ast.Constant) and node.args[0].value is not None:
        return True
    if attr in {"assertEqual", "assertNotEqual", "assertIs", "assertGreater", "assertLess"} and len(node.args) >= 2:
        if isinstance(node.args[0], ast.Constant) and isinstance(node.args[1], ast.Constant):
            return True
    return False


def _is_skip_decorator(dec: ast.expr) -> bool:
    if isinstance(dec, ast.Call):
        fn = dec.func
        name = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else "")
        if name == "skip":
            return True
        if name.lower() == "skipif" and dec.args and isinstance(dec.args[0], ast.Constant) and bool(dec.args[0].value):
            return True
        return False
    name = dec.attr if isinstance(dec, ast.Attribute) else (dec.id if isinstance(dec, ast.Name) else "")
    return name == "skip"


def _has_unconditional_skip_call(fn: ast.AST) -> bool:
    """Flag direct top-level self.skipTest(...) or pytest.skip(...) inside a test body (not inside `if` guards)."""
    for st in getattr(fn, "body", []):
        if isinstance(st, ast.Expr) and isinstance(st.value, ast.Call):
            call = st.value
            if isinstance(call.func, ast.Attribute) and isinstance(call.func.value, ast.Name):
                recv, attr = call.func.value.id, call.func.attr
                if (recv == "self" and attr == "skipTest") or (recv == "pytest" and attr == "skip"):
                    return True
    return False


def _has_real_assertion(node: ast.AST) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Assert) and not _is_trivial_assert(sub.test):
            return True
        if isinstance(sub, ast.Call):
            if _is_trivial_assert_call(sub):
                continue
            fn = sub.func
            attr = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else "")
            if attr.startswith(("assert", "check_")) or attr in {"raises", "fail", "assert_allclose", "assert_frame_equal", "assert_array_equal"}:
                return True
    return False


def _call_name(node: ast.Call) -> str:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return ""


def _check_vacuous_tests(root: Path, rep: Report) -> None:
    tdir = root / "analysis/tests"
    if not tdir.is_dir():
        return
    for p in sorted(tdir.rglob("*.py")):
        if not (p.name.startswith("test_") or p.name.endswith("_test.py")):
            continue
        rel = p.relative_to(root).as_posix()
        try:
            tree = ast.parse(read_text(p), filename=str(p))
        except SyntaxError as exc:
            rep.block(f"{rel}: syntax error ({exc.msg}) [C131, E139]")
            continue
        test_funcs = [
            n for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")
        ]
        if not test_funcs:
            # Top-level script test: check for trivial assert True or zero assertions
            for n in ast.walk(tree):
                if isinstance(n, ast.Assert) and _is_trivial_assert(n.test):
                    rep.block(f"{rel}:{n.lineno} contains trivial tautology assertion (`assert True` / constant) [C131, E139]")
            if not _has_real_assertion(tree):
                rep.block(f"{rel} has no test assertions (vacuous test file) [C131, E139]")
            continue
        for fn in test_funcs:
            if any(_is_skip_decorator(d) for d in fn.decorator_list):
                rep.block(f"{rel}:{fn.lineno} test '{fn.name}' is unconditionally skipped [C131, E139]")
                continue
            body = [
                st for st in fn.body
                if not (isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and isinstance(st.value.value, str))
            ]
            if not body or all(isinstance(st, ast.Pass) or (isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and st.value.value is Ellipsis) for st in body):
                rep.block(f"{rel}:{fn.lineno} test '{fn.name}' is empty/pass (vacuous test) [C131, E139]")
                continue
            if _has_unconditional_skip_call(fn):
                rep.block(f"{rel}:{fn.lineno} test '{fn.name}' calls skipTest/skip unconditionally [C131, E139]")
                continue
            trivial = [
                sub for sub in ast.walk(fn)
                if (isinstance(sub, ast.Assert) and _is_trivial_assert(sub.test))
                or (isinstance(sub, ast.Call) and _is_trivial_assert_call(sub))
            ]
            if trivial:
                rep.block(f"{rel}:{trivial[0].lineno} test '{fn.name}' uses trivial tautology assertion (`assert True`) [C131, E139]")
                continue
            if not _has_real_assertion(fn):
                rep.block(f"{rel}:{fn.lineno} test '{fn.name}' contains zero assertions [C131, E139]")


def _stdlib_names() -> Set[str]:
    names = getattr(sys, "stdlib_module_names", None)
    if names is not None:
        return set(names) | {"builtins", "__future__"}
    # Python 3.9 fallback: enumerate built-ins + stdlib, lib-dynload, and Windows DLLs cleanly.
    out = set(sys.builtin_module_names) | {"builtins", "__future__"}
    search_dirs: List[Path] = []
    for key in ("stdlib", "platstdlib"):
        d = sysconfig.get_path(key)
        if d:
            p = Path(d)
            search_dirs.extend((p, p / "lib-dynload"))
    dlls = Path(sys.base_prefix) / "DLLs"
    if dlls.is_dir():
        search_dirs.append(dlls)
    for p in search_dirs:
        if not p.is_dir():
            continue
        for child in p.iterdir():
            if child.name in ("site-packages", "dist-packages", "__pycache__", "lib-dynload"):
                continue
            if child.is_file() and child.suffix in (".py", ".so", ".pyd"):
                out.add(child.name.split(".", 1)[0])
            elif child.is_dir() and (child / "__init__.py").is_file():
                out.add(child.name)
    return out


def _check_unseeded_and_imports(root: Path, rep: Report) -> None:
    has_dep_file, declared = _declared_packages(root)
    allow_files, allow_pkgs = _load_allowlist(root)
    declared |= allow_pkgs
    stdlib = _stdlib_names()
    fw_mods = {p.stem for p in (FRAMEWORK_ROOT / "bin").glob("*.py")}
    local_mods = {p.stem for p in (root / "analysis").rglob("*.py")} if (root / "analysis").is_dir() else set()
    local_mods |= {p.name for p in (root / "analysis").iterdir() if p.is_dir()} if (root / "analysis").is_dir() else set()
    if (root / "src").is_dir():
        local_mods |= {p.stem for p in (root / "src").rglob("*.py")}
        local_mods |= {p.name for p in (root / "src").iterdir() if p.is_dir()}
    local_mods |= {p.stem for p in root.glob("*.py")}

    for p in _analysis_scripts(root, include_tests=False):
        if p.suffix != ".py":
            continue
        rel = p.relative_to(root).as_posix()
        src = read_text(p)
        lines = src.splitlines()
        try:
            tree = ast.parse(src, filename=str(p))
        except SyntaxError as exc:
            rep.block(f"{rel}: Python syntax error at line {exc.lineno} ({exc.msg}); a live analysis script that "
                      "cannot parse cannot be checked or re-run - fix it or move it to analysis/archive/ [E140]")
            continue
        # 1. Unseeded stochastic ML / CV calls [E140]
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            cname = _call_name(node)
            line_text = lines[node.lineno - 1] if 0 < node.lineno <= len(lines) else ""
            if re.search(r"#\s*ros:\s*allow-unseeded\s+\S+\s+\S+", line_text):
                rep.warn(f"{rel}:{node.lineno} uses `# ros: allow-unseeded` waiver on {cname}(...); verify in review [C131]")
                continue
            kw = {k.arg: k.value for k in node.keywords if k.arg}
            needs_seed = cname in ALWAYS_SEEDED_CALLS
            if cname in SHUFFLE_SEEDED_CALLS:
                sh = kw.get("shuffle")
                needs_seed = isinstance(sh, ast.Constant) and sh.value is True
            if needs_seed:
                rs = kw.get("random_state")
                if rs is None and cname.startswith("CatBoost"):
                    rs = kw.get("random_seed")
                if rs is None or (isinstance(rs, ast.Constant) and rs.value is None):
                    rep.block(
                        f"{rel}:{node.lineno} calls {cname}(...) without a fixed random_state= seed "
                        "(or `# ros: allow-unseeded <reason>`) [C131, E140]"
                    )
        # 2. Undeclared third-party imports [E141]
        if has_dep_file and rel not in allow_files and p.name not in allow_files and not re.search(r"#\s*ros:\s*external-env\b", src):
            reported: Set[str] = set()
            for mod, lineno in _collect_imports(p):
                if mod in stdlib or mod in local_mods or mod in fw_mods or mod in reported:
                    continue
                if re.search(r"#\s*ros:\s*allow-import\b", lines[lineno - 1] if 0 < lineno <= len(lines) else ""):
                    continue
                cands = IMPORT_TO_PYPI.get(mod, {mod.lower(), mod.lower().replace("_", "-")})
                if not (cands & declared):
                    reported.add(mod)
                    rep.block(
                        f"{rel}:{lineno} imports third-party package '{mod}' which is not declared in "
                        "requirements.txt / pyproject.toml [C131, E141]"
                    )


def check_analysis_hygiene(root: Path) -> Report:
    """Block vacuous tests [E139], unseeded ML/CV calls [E140], and undeclared third-party imports [E141]. [C131]"""
    rep = Report("analysis hygiene")
    _check_vacuous_tests(root, rep)
    _check_unseeded_and_imports(root, rep)
    return rep


# --------------------------------------------------------------------------- C132: output, secret & stop-marker hygiene

def _retained_folders(root: Path) -> Set[str]:
    """Load retained failed-run folders ONLY from a hash-chain-verified RETAINED_RUNS.jsonl."""
    import roschecks
    entries, problems = roschecks.read_retained(root)
    if problems:
        return set()
    return {str(obj["folder"]).rstrip("/") + "/" for obj in entries if obj.get("folder")}


_UNBOUNDED_CI_KEY_RE = re.compile(r"(?:^|[._])(?:ci_high|ci_low|or_ci|log_ci|(?:upper|lower)(?:_[a-z0-9]+)*)(?:\[\d+\])?$", re.I)
_UNBOUNDED_CI_NOTE_RE = re.compile(r"\b(?:ci[ _]?(?:high|low|upper|lower)|not\s+rejected|unbounded|profile\s+ci|wild\s+cluster)\b", re.I)
_NON_CI_METRIC_COL_RE = re.compile(r"(?:^|_)(?:rmse|mae|mse|r2|mean|median|sd|se|p_?val(?:ue)?|estimate|coef(?:ficient)?|score|acc(?:uracy)?|f1|auc|loss)(?:$|_)", re.I)
_HYGIENE_CACHE_VER = 3


def _hygiene_cache_path(root: Path) -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(str(Path.home()), ".cache")
    key = hashlib.sha256(str(root.resolve()).encode("utf-8")).hexdigest()[:16]
    return Path(base) / "q1-research-os" / "hygiene" / f"{key}.json"


def _hygiene_stat_key(p: Path) -> str:
    st = p.stat()
    return f"{st.st_size}:{st.st_mtime_ns}:{st.st_ctime_ns}:{st.st_ino}"


def _load_hygiene_cache(root: Path) -> Dict[str, object]:
    if os.name == "nt":
        return {"off": True, "entries": {}, "dirty": False}
    try:
        data = json.loads(_hygiene_cache_path(root).read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("schema") == _HYGIENE_CACHE_VER and isinstance(data.get("entries"), dict):
            return {"off": False, "entries": data["entries"], "dirty": False}
    except (OSError, ValueError):
        pass
    return {"off": False, "entries": {}, "dirty": False}


def _save_hygiene_cache(root: Path, cache: Dict[str, object]) -> None:
    if cache.get("off") or not cache.get("dirty") or not (root / ".ros").is_dir():
        return
    target = _hygiene_cache_path(root)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(target, json.dumps({"schema": _HYGIENE_CACHE_VER, "entries": cache["entries"]}))
        cache["dirty"] = False
    except OSError:
        pass


def _scan_json_values(obj, rel: str, path: str, rep: Report) -> None:
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            if math.isinf(obj) and _UNBOUNDED_CI_KEY_RE.search(path):
                return
            rep.block(f"{rel} ({path}) contains non-finite value {obj} [C132, E142]")
    elif isinstance(obj, str):
        m = MOCK_TOKEN_RE.search(obj)
        if m:
            rep.block(f"{rel} ({path}) contains mock/placeholder text '{m.group(0)}' [C132, E142]")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _scan_json_values(v, rel, f"{path}.{k}", rep)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_json_values(v, rel, f"{path}[{i}]", rep)


def _scan_one_result_file(p: Path, rel: str) -> Tuple[List[str], List[str]]:
    """Scan one results/ or manuscript/tables/ file for NaN/Inf/mock placeholders [E142]."""
    sub = Report("one")
    suf = p.suffix.lower()
    if suf == ".json":
        try:
            data = json.loads(read_text(p))
            _scan_json_values(data, rel, "$", sub)
        except ValueError as exc:
            sub.block(f"{rel}: invalid JSON ({exc}) [C132, E142]")
    elif suf in {".csv", ".tsv"}:
        delim = "\t" if suf == ".tsv" else ","
        try:
            raw_csv = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            sub.warn(f"{rel}: contains non-UTF-8 bytes; scanned with replacement characters [C132]")
            raw_csv = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return [], []
        rows_iter = list(csv.reader(raw_csv.splitlines(), delimiter=delim))
        header = [h.strip().lower() for h in rows_iter[0]] if rows_iter else []
        for row_idx, row in enumerate(rows_iter, 1):
            row_blob = " ".join(row)
            for col_idx, cell in enumerate(row, 1):
                c = cell.strip()
                cl = c.lower()
                if cl in NON_FINITE_CELLS:
                    col_name = header[col_idx - 1] if col_idx - 1 < len(header) else ""
                    if "inf" in cl and (
                        _UNBOUNDED_CI_KEY_RE.search(col_name)
                        or (not _NON_CI_METRIC_COL_RE.search(col_name) and _UNBOUNDED_CI_NOTE_RE.search(row_blob))
                    ):
                        continue
                    sub.block(f"{rel}:{row_idx} col {col_idx} contains non-finite value '{c}' [C132, E142]")
                elif MOCK_TOKEN_RE.search(c):
                    tok = MOCK_TOKEN_RE.search(c).group(0)
                    sub.block(f"{rel}:{row_idx} col {col_idx} contains mock/placeholder '{tok}' [C132, E142]")
    elif suf in {".md", ".txt"}:
        for lineno, line in enumerate(read_text(p).splitlines(), 1):
            if MOCK_TOKEN_RE.search(line):
                tok = MOCK_TOKEN_RE.search(line).group(0)
                sub.block(f"{rel}:{lineno} contains mock/placeholder '{tok}' [C132, E142]")
            elif re.search(r"(?:^|[|,\s=:])(?:NaN|-?Infinity|-?Inf)(?:$|[|,\s;])", line, re.I):
                sub.block(f"{rel}:{lineno} contains non-finite NaN/Inf token [C132, E142]")
    return sub.blockers, sub.warnings


def check_output_hygiene(root: Path) -> Report:
    """Block NaN/Inf/mock placeholders in results/tables [E142], secrets/home paths [E143], and unresolved UNKNOWN markers [E144]. [C132]"""
    rep = Report("output hygiene")
    retained = _retained_folders(root)
    hcache = _load_hygiene_cache(root)
    centries: Dict[str, list] = hcache["entries"]  # type: ignore[assignment]

    # 1. Scan results/ and manuscript/tables/ for NaN/Infinity/TODO/MOCK [E142] (skip retained failed runs & quarantine/)
    for base in ("results", "manuscript/tables"):
        bdir = root / base
        if not bdir.is_dir():
            continue
        for p in sorted(bdir.rglob("*")):
            if not p.is_file() or p.name in {".gitkeep", ".DS_Store"}:
                continue
            suf = p.suffix.lower()
            if suf not in {".json", ".csv", ".tsv", ".md", ".txt"}:
                continue
            rel = p.relative_to(root).as_posix()
            if any(rel.startswith(rf) for rf in retained) or "/quarantine/" in f"/{rel}":
                continue
            if not hcache["off"]:
                try:
                    skey = _hygiene_stat_key(p)
                except OSError:
                    continue
                hit = centries.get(rel)
                if isinstance(hit, list) and len(hit) == 3 and hit[0] == skey:
                    for b in hit[1]:
                        rep.block(b)
                    for w in hit[2]:
                        rep.warn(w)
                    continue
                blks, wrns = _scan_one_result_file(p, rel)
                centries[rel] = [skey, blks, wrns]
                hcache["dirty"] = True
            else:
                blks, wrns = _scan_one_result_file(p, rel)
            for b in blks:
                rep.block(b)
            for w in wrns:
                rep.warn(w)
    _save_hygiene_cache(root, hcache)

    # 2. Scan code, proposal, protocol, manuscript, submission for leaked credentials or local home paths [E143]
    scan_targets: List[Path] = []
    for fixed in ("PROPOSAL.md", "protocol/PROTOCOL.md"):
        if (root / fixed).is_file():
            scan_targets.append(root / fixed)
    for folder, exts in (
        ("analysis", {".py", ".r", ".sh", ".jl", ".ipynb"}),
        ("manuscript", {".md"}),
        ("submission", {".md", ".tex"}),
    ):
        fdir = root / folder
        if not fdir.is_dir():
            continue
        for p in sorted(fdir.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in exts:
                continue
            rel_parts = p.relative_to(fdir).parts
            if "archive" in rel_parts or "guide" in rel_parts or "exemplars" in rel_parts or "template" in rel_parts:
                continue
            scan_targets.append(p)

    auto_reports = {"submission/FINAL_REPORT.md", "submission/RENDER_REPORT.md"}
    for p in scan_targets:
        rel = p.relative_to(root).as_posix()
        for lineno, line in enumerate(read_text(p).splitlines(), 1):
            for kind, rx in LEAK_PATTERNS:
                if kind == "LOCAL_HOME_PATH" and ("ros: allow-path" in line or rel in auto_reports):
                    continue
                if rx.search(line):
                    rep.block(f"{rel}:{lineno} contains leaked {kind} (remove secrets and local user home paths) [C132, E143]")
                    break

    # 3. Scan gated prose deliverables for unresolved 'UNKNOWN — needs researcher' stop-markers [E144]
    marker_targets = [
        p for p in scan_targets
        if not p.relative_to(root).as_posix().startswith("analysis/")
        and p.relative_to(root).as_posix() not in auto_reports
    ]
    for p in marker_targets:
        rel = p.relative_to(root).as_posix()
        for lineno, line in enumerate(read_text(p).splitlines(), 1):
            if UNKNOWN_MARKER_RE.search(line):
                rep.block(
                    f"{rel}:{lineno} has unresolved 'UNKNOWN — needs researcher' marker; "
                    "resolve this item with the researcher before passing the gate [C132, E144]"
                )
    return rep
