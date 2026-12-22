"""The three local apps of Q1 Research OS (stdlib only; macOS, Windows and Linux).

1. Studio      `rosctl studio`      the researcher's dashboard: stages, plain-language blockers, runs, reader checks.
2. Hermes      `rosctl hermes ...`  opt-in friction capture: scrubbed bundles, previewed, kept in a local outbox.
3. Maintainer  `rosctl maintainer`  reads Hermes bundles, clusters them, drafts a regression-test stub, tracks triage.

Safety rules (owner brief 2026-12-05), enforced here and tested in tests/test_apps.py:
- Servers bind to 127.0.0.1 only, need a random per-launch token, and refuse a foreign Host header (DNS rebinding).
- No app approves a stage, freezes a protocol or submits anything: approvals stay typed by the human in a terminal.
- Hermes is off until the user enables it; a bundle holds only whitelisted fields, every string is scrubbed (paths,
  emails, keys, tokens, high-entropy strings, quoted text), and the user sees the exact bytes before saving.
  Nothing is sent over the network: the outbox is a folder the user may attach to an issue themselves.
- These apps never change the OS: the Maintainer only proposes, and a release is the owner's decision. (The packaged
  desktop app installs published releases when it quits: see rosupdate.py.)
"""

from __future__ import annotations

import csv
import hashlib
import hmac
import json
import math
import os
import platform
import re
import secrets
import sys
import threading
import webbrowser
from collections import Counter
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Tuple
from urllib.parse import parse_qs, urlparse

APPS_DIR = Path(__file__).resolve().parent.parent / "apps"
STATIC_RE = re.compile(r"/[a-z0-9_-]{1,40}\.(js|css|json|svg)")
STATIC_TYPES = {"js": "text/javascript; charset=utf-8", "css": "text/css; charset=utf-8",
                "json": "application/json; charset=utf-8", "svg": "image/svg+xml"}
BUNDLE_SCHEMA = 1
BUNDLE_FIELDS = ("schema", "id", "created_utc", "rosctl_version", "os", "python", "stage", "command", "codes",
                 "check", "message", "traceback")
MAX_FIELD = 4000


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------- Hermes: scrubber

SCRUB_RULES: List[Tuple[str, re.Pattern]] = [
    ("PRIVATE_KEY", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|$)", re.S)),
    ("URL_CREDENTIALS", re.compile(r"(?<=://)[^/\s:@]+:[^/\s@]+(?=@)")),
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")),
    ("API_KEY", re.compile(r"\b(sk-(ant-)?[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
                           r"AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|xox[abprs]-[A-Za-z0-9-]{10,}|hf_[A-Za-z0-9]{20,})\b")),
    ("BEARER", re.compile(r"(?i)\b(bearer|token|authorization)\s*[:=]?\s+[A-Za-z0-9._~+/=-]{12,}")),
    ("SECRET_ASSIGNMENT", re.compile(r"(?i)\b([A-Z0-9_]*(KEY|TOKEN|SECRET|PASSWORD|PASSWD|PWD)[A-Z0-9_]*)\s*[=:]\s*\S+")),
    ("HOME_PATH", re.compile(r"(/Users/|/home/|[A-Za-z]:\\\\?Users\\\\?)[^/\\\s'\"]+")),
    ("IP", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("PHONE", re.compile(r"(?<![\w.])\+?\d[\d -]{8,}\d(?![\w.])")),
    ("QUOTED_TEXT", re.compile(r"'[^'\n]{3,}'|\"[^\"\n]{3,}\"|“[^”\n]{3,}”|‘[^’\n]{3,}’")),
]
ENTROPY_TOKEN = re.compile(r"[A-Za-z0-9+/_=-]{32,}")
HEX_DIGEST = re.compile(r"^[0-9a-f]{40}$|^[0-9a-f]{64}$")


def _entropy(s: str) -> float:
    counts = Counter(s)
    return -sum(c / len(s) * math.log2(c / len(s)) for c in counts.values())


def scrub(text: str) -> str:
    """Remove anything that could identify the user or carry their research: the bundle keeps the shape of the
    error, never its content. Quoted text is removed because blockers quote manuscript sentences."""
    out = str(text)
    for name, rx in SCRUB_RULES:
        out = rx.sub(f"<{name}>", out)

    def entropy(m: re.Match) -> str:
        tok = m.group(0)
        if HEX_DIGEST.match(tok):  # a commit or file hash says nothing about the user
            return tok
        return "<HIGH_ENTROPY>" if _entropy(tok) >= 4.0 else tok
    out = ENTROPY_TOKEN.sub(entropy, out)
    return out[:MAX_FIELD]


def residual_risks(text: str) -> List[str]:
    """Second pass over a scrubbed bundle: anything that still looks sensitive stops the save."""
    risks = []
    for name, rx in SCRUB_RULES:
        if name == "QUOTED_TEXT":
            continue
        if rx.search(text.replace(f"<{name}>", "")):
            risks.append(name)
    return risks


# --------------------------------------------------------------------------- Hermes: settings, bundles, outbox

def hermes_dir(env: Optional[Mapping[str, str]] = None) -> Path:
    env = os.environ if env is None else env
    base = env.get("XDG_CONFIG_HOME") or str(Path(env.get("HOME") or Path.home()) / ".config")
    return Path(base) / "q1-research-os" / "hermes"


def hermes_enabled(env: Optional[Mapping[str, str]] = None) -> bool:
    try:
        return json.loads((hermes_dir(env) / "settings.json").read_text(encoding="utf-8")).get("enabled") is True
    except (OSError, ValueError):
        return False


def set_hermes(enabled: bool, env: Optional[Mapping[str, str]] = None) -> Path:
    d = hermes_dir(env)
    d.mkdir(parents=True, exist_ok=True)
    p = d / "settings.json"
    p.write_text(json.dumps({"enabled": enabled, "changed_utc": now_utc()}, indent=1), encoding="utf-8")
    return p


CODE_RE = re.compile(r"\b[CEH]\d{1,3}[a-z]?\b")
LOCATION_RE = re.compile(r"[\w./-]+\.(md|csv|py|R|json|txt|bib|docx|pdf):\d+")


def make_bundle(*, version: str, stage: str = "", command: str = "", check: str = "", message: str = "",
                traceback: str = "") -> Dict[str, object]:
    """A friction bundle from whitelisted fields only. Every string is scrubbed; file:line locations become
    <LOCATION> (they point into the user's manuscript)."""
    msg = LOCATION_RE.sub("<LOCATION>", message)
    bundle: Dict[str, object] = {
        "schema": BUNDLE_SCHEMA,
        "created_utc": now_utc(),
        "rosctl_version": scrub(version)[:20],
        "os": f"{platform.system()} {platform.machine()}",
        "python": platform.python_version(),
        "stage": scrub(stage)[:40],
        "command": scrub(command)[:200],
        "codes": sorted(set(CODE_RE.findall(message + " " + traceback))),
        "check": scrub(check)[:60],
        "message": scrub(msg),
        "traceback": scrub(LOCATION_RE.sub("<LOCATION>", traceback)),
    }
    body = json.dumps({k: bundle[k] for k in BUNDLE_FIELDS if k in bundle and k != "created_utc"}, sort_keys=True)
    bundle["id"] = hashlib.sha256(body.encode()).hexdigest()[:12]
    return {k: bundle[k] for k in BUNDLE_FIELDS}


def bundle_from_blocked(state: dict, version: str) -> List[Dict[str, object]]:
    """One bundle per blocker of the project's saved BLOCKED state (the commonest friction)."""
    blocked = state.get("blocked") or {}
    return [make_bundle(version=version, stage=blocked.get("stage", ""), command=f"rosctl gate {blocked.get('stage', '')}",
                        check=(re.findall(r"\[([a-z][a-z ]+)\]", b) or [""])[-1], message=b)
            for b in blocked.get("blockers", [])]


def bundle_bytes(bundle: Dict[str, object]) -> str:
    return json.dumps(bundle, ensure_ascii=False, indent=1, sort_keys=True)


def save_bundle(bundle: Dict[str, object], env: Optional[Mapping[str, str]] = None) -> Path:
    """Write a previewed bundle to the local outbox. Refuses when Hermes is off or a residual risk remains."""
    if not hermes_enabled(env):
        raise PermissionError("Hermes is off. Turn it on yourself: `rosctl hermes enable`")
    if set(bundle) - set(BUNDLE_FIELDS):
        raise ValueError(f"bundle has fields outside the whitelist: {sorted(set(bundle) - set(BUNDLE_FIELDS))}")
    text = bundle_bytes(bundle)
    risks = residual_risks(text)
    if risks:
        raise ValueError(f"bundle still looks sensitive ({', '.join(risks)}); not saved")
    out = hermes_dir(env) / "outbox"
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"{str(bundle['created_utc']).replace(':', '')}_{bundle['id']}.json"
    tmp = p.with_suffix(f".{secrets.token_hex(4)}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, p)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    return p


def outbox(env: Optional[Mapping[str, str]] = None) -> List[Path]:
    d = hermes_dir(env) / "outbox"
    return sorted(d.glob("*.json")) if d.is_dir() else []


# --------------------------------------------------------------------------- Maintainer: clustering and triage

NORMALISE = [(re.compile(r"\d+"), "N"), (re.compile(r"<[A-Z_]+>"), "<X>"), (re.compile(r"\s+"), " ")]


def signature(bundle: Mapping[str, object]) -> str:
    """Same codes + same check + same message shape = same friction."""
    msg = str(bundle.get("message", ""))
    msg = re.sub(r"^(\[[^\]]+\]\s*)+", "", msg)  # drop the [gate] [check] prefixes
    for rx, rep in NORMALISE:
        msg = rx.sub(rep, msg)
    key = f"{','.join(bundle.get('codes', []) or [])}|{bundle.get('check', '')}|{msg[:120]}"
    return hashlib.sha256(key.encode()).hexdigest()[:10]


def load_bundles(inbox: Path) -> List[Dict[str, object]]:
    out = []
    for p in sorted(inbox.glob("*.json")):
        try:
            b = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(b, dict) and b.get("schema") == BUNDLE_SCHEMA:
            out.append({k: b.get(k) for k in BUNDLE_FIELDS})  # anything outside the whitelist is ignored
    return out


TRIAGE = "TRIAGE.csv"
TRIAGE_FIELDS = ["signature", "status", "note", "changed_utc"]
TRIAGE_STATUS = {"open", "accepted", "duplicate", "wontfix", "fixed"}


def read_triage(inbox: Path) -> Dict[str, Dict[str, str]]:
    p = inbox / TRIAGE
    if not p.is_file():
        return {}
    with p.open(encoding="utf-8-sig", newline="") as fh:
        return {r["signature"]: r for r in csv.DictReader(fh)}


def write_triage(inbox: Path, sig: str, status: str, note: str) -> None:
    if status not in TRIAGE_STATUS:
        raise ValueError(f"status must be one of {sorted(TRIAGE_STATUS)}")
    if not re.fullmatch(r"[0-9a-f]{10}", sig):
        raise ValueError("bad signature")
    rows = read_triage(inbox)
    rows[sig] = {"signature": sig, "status": status, "note": scrub(note)[:300], "changed_utc": now_utc()}
    target = inbox / TRIAGE
    tmp = target.with_suffix(f".{secrets.token_hex(4)}.tmp")
    try:
        with tmp.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=TRIAGE_FIELDS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows.values())
        os.replace(tmp, target)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def clusters(bundles: List[Dict[str, object]], triage: Optional[Dict[str, Dict[str, str]]] = None) -> List[dict]:
    triage = triage or {}
    groups: Dict[str, List[Dict[str, object]]] = {}
    for b in bundles:
        groups.setdefault(signature(b), []).append(b)
    out = []
    for sig, items in groups.items():
        first = items[0]
        out.append({
            "signature": sig, "count": len(items), "codes": first.get("codes", []), "check": first.get("check", ""),
            "stage": first.get("stage", ""), "example": first.get("message", ""),
            "versions": sorted({str(i.get("rosctl_version", "")) for i in items}),
            "os": sorted({str(i.get("os", "")) for i in items}),
            "first_seen": min(str(i.get("created_utc", "")) for i in items),
            "last_seen": max(str(i.get("created_utc", "")) for i in items),
            "status": triage.get(sig, {}).get("status", "open"), "note": triage.get(sig, {}).get("note", ""),
        })
    return sorted(out, key=lambda c: (c["status"] != "open", -c["count"], c["signature"]))


def test_stub(cluster: Mapping[str, object]) -> str:
    """A failing-first regression test skeleton for one cluster. The maintainer fills in the frozen fixture."""
    # Inbox bundles are untrusted: identifiers become [a-z0-9_] and docstring text cannot close the docstring.
    def ident(v: object) -> str:
        return re.sub(r"[^a-z0-9_]", "_", str(v).lower())[:40]

    def doc(v: object) -> str:
        return re.sub(r"[\\\r\n\"\']", " ", str(v))[:160]

    codes_list = [str(c) for c in (cluster.get("codes", []) or [])]
    codes = "_".join(ident(c) for c in codes_list) or "nocode"
    stage = ident(cluster.get("stage", "") or "unknown")
    sig = ident(cluster.get("signature", "")) or "unknown"
    return f'''class TestFriction_{sig}(ProjectCase):
    """Hermes cluster {sig}: {doc(cluster.get("count"))} report(s), codes {doc(", ".join(codes_list)) or "none"},
    stage {stage}, versions {doc(", ".join(str(v) for v in cluster.get("versions", []) or []))}.
    Example (scrubbed): {doc(cluster.get("example", ""))}
    Write the test first, see it fail, then fix the core (Phase 0 rule)."""

    def test_{codes}_{stage}_reproduces_then_passes(self):
        # 1. Build a frozen fixture that triggers the report (never a live project).
        # 2. Assert the behaviour the user expected.
        self.fail("fixture not written yet")
'''


# --------------------------------------------------------------------------- local server (shared by the apps)

class AppServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int, app: str, routes: Dict[Tuple[str, str], Callable], token: Optional[str] = None):
        super().__init__(("127.0.0.1", port), AppHandler)
        self.app = app
        self.routes = routes
        self.token = token or secrets.token_urlsafe(24)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}/?token={self.token}"


class AppHandler(BaseHTTPRequestHandler):
    server: AppServer

    def log_message(self, fmt: str, *args) -> None:  # quiet; no request logging of tokens
        pass

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        script_src = "script-src 'self'" if self.server.app == "studio" else "script-src 'self' 'unsafe-inline'"
        self.send_header("Content-Security-Policy", f"default-src 'self'; {script_src}; "
                         "style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        return host in {"127.0.0.1", "localhost"}

    def _origin_ok(self) -> bool:
        """A browser always sends Origin on cross-site POSTs; only this app's own pages may call the API. [F4]"""
        origin = self.headers.get("Origin")
        if origin is None:
            return True
        port = self.server.server_address[1]
        return origin in {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}

    def _token_ok(self, query: Dict[str, List[str]]) -> bool:
        given = self.headers.get("X-Ros-Token") or (query.get("token") or [""])[0]
        return hmac.compare_digest(given.encode(), self.server.token.encode())

    def _handle(self, method: str) -> None:
        if not self._host_ok():
            return self._json(403, {"error": "foreign Host header refused"})
        url = urlparse(self.path)
        query = parse_qs(url.query)
        if method == "GET" and url.path in {"/", "/index.html"}:
            if not self._token_ok(query):
                return self._send(403, b"Open the link printed in the terminal (it carries the access token).",
                                  "text/plain; charset=utf-8")
            page = APPS_DIR / self.server.app / "index.html"
            return self._send(200, page.read_bytes(), "text/html; charset=utf-8")
        if method == "GET" and url.path == "/common.css":
            return self._send(200, (APPS_DIR / "common.css").read_bytes(), "text/css; charset=utf-8")
        asset = STATIC_RE.fullmatch(url.path)
        if method == "GET" and asset:  # the app's own static files only: fixed folder, fixed name pattern
            path = APPS_DIR / self.server.app / url.path.lstrip("/")
            if path.is_file():
                return self._send(200, path.read_bytes(), STATIC_TYPES[asset.group(1)])
        if not url.path.startswith("/api/"):
            return self._json(404, {"error": "not found"})
        if not self._origin_ok():
            return self._json(403, {"error": "request from another web page refused"})
        if not self.headers.get("X-Ros-Token") or not self._token_ok({}):  # API: header only, never the URL
            return self._json(403, {"error": "missing or wrong token"})
        fn = self.server.routes.get((method, url.path))
        if fn is None:
            return self._json(404, {"error": "no such endpoint"})
        body = {}
        if method == "POST":
            if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
                return self._json(415, {"error": "JSON only"})
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return self._json(400, {"error": "bad Content-Length"})
            if length < 0:
                return self._json(400, {"error": "bad Content-Length"})
            if length > 100_000:
                return self._json(413, {"error": "too large"})
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                return self._json(400, {"error": "bad JSON"})
            if not isinstance(body, dict):
                return self._json(400, {"error": "JSON object expected"})
        try:
            code, obj = fn(query, body)
        except (PermissionError, ValueError) as exc:
            code, obj = 400, {"error": str(exc)}
        except SystemExit as exc:
            msg = str(exc.code or "command exited")
            code, obj = 409, {"error": msg, "needs_migration": "rosctl migrate" in msg}
        except Exception as exc:  # report, never hide: the UI shows the error text  # ros: allow-except shown to the user as an error card
            code, obj = 500, {"error": f"{type(exc).__name__}: {scrub(str(exc))}"}
        self._json(code, obj)

    def do_GET(self) -> None:  # noqa: N802
        self._handle("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._handle("POST")


def serve(server: AppServer, open_browser: bool = True) -> int:
    print(f"{server.app} is running on this computer only. Open:\n  {server.url}\nStop with Ctrl+C.", flush=True)
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(server.url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0
