"""Desktop entry for the packaged Research Studio (.app / .exe / Linux package).

The packaged app carries its own Python, so a researcher needs no Python, git or terminal to start it. One binary
plays three roles:

- double-click (no arguments): start the Studio and show it in a native window (pywebview, when bundled) or, if no
  native window is available, in the default browser;
- `<app> /path/to/bin/rosctl.py <args>` or `<app> /path/to/bin/rosmanu.py <args>`: the Studio starts its jobs as
  `[sys.executable, ROSCTL, ...]`, and in a frozen app sys.executable is this binary, so it runs that script;
- `<app> <rosctl args>`: the binary also works as `rosctl` on the command line.

Owner-only approvals still open a separate terminal window (rosstudio.terminal_script); this file adds no way to
approve.
"""
from __future__ import annotations

import os
import runpy
import sys
import threading
from pathlib import Path

# Frozen: the OS ships as source under <bundle>/bin (the build keeps ros*.py out of the frozen archive), so every
# module finds core/, apps/, skills/ and templates/ next to it exactly as in a git checkout.
BIN = (Path(getattr(sys, "_MEIPASS", "")) / "bin").resolve() if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
if str(BIN) not in sys.path:
    sys.path.insert(0, str(BIN))
sys.dont_write_bytecode = True  # the app bundle may be read-only (e.g. /Applications)
# A windowed Windows build started by double-click has no console: give print() somewhere harmless to go. When the
# Studio starts it as a job, stdout/stderr are pipes and stay as they are.
for _name in ("stdout", "stderr"):
    if getattr(sys, _name) is None:
        setattr(sys, _name, open(os.devnull, "w", encoding="utf-8"))



def use_system_ca_bundle(env=os.environ, candidates=("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt",
                                                     "/etc/pki/tls/certs/ca-bundle.crt")) -> str:
    """The frozen app's OpenSSL looks for CA certificates at the build machine's path, which does not exist on the
    user's computer, so every HTTPS call failed ("HTTP 0"). Point it at the system bundle; children inherit it.
    Windows reads its own certificate store and needs nothing."""
    import ssl
    cafile = ssl.get_default_verify_paths().cafile
    if os.name == "nt" or env.get("SSL_CERT_FILE") or (cafile and os.path.isfile(cafile)):
        return ""
    found = next((c for c in candidates if os.path.isfile(c)), "")
    if found:
        env["SSL_CERT_FILE"] = found
    return found


if getattr(sys, "frozen", False):
    use_system_ca_bundle()
    if sys.platform.startswith("linux"):  # the bundle's own libraries must not be forced on brew, pandoc or an AI CLI
        _orig = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
        os.environ.pop("LD_LIBRARY_PATH", None)
        if _orig:
            os.environ["LD_LIBRARY_PATH"] = _orig

RUNNABLE = {"rosctl.py", "rosmanu.py"}
APP_NAME = "Q1 Research Studio"


def frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def run_script(path: str, args: list) -> int:
    """Run one of the OS's own scripts as __main__ (only files inside this app's bin/)."""
    target = Path(path).resolve()
    if target.parent != BIN or target.name not in RUNNABLE:
        print(f"refusing to run {path}: only this app's own rosctl.py / rosmanu.py", file=sys.stderr)
        return 2
    sys.argv = [str(target), *args]
    try:
        runpy.run_path(str(target), run_name="__main__")
    except SystemExit as exc:
        code = exc.code
        if code is not None and not isinstance(code, int):
            print(code, file=sys.stderr)  # Python prints SystemExit("message") itself only when nobody catches it
        return code if isinstance(code, int) else (0 if code is None else 1)
    return 0


def start_server():
    """The Studio server on a free local port, for the last project (or the Projects page)."""
    import rosctl
    import rosapps
    import rosstudio
    last = Path(rosstudio.load_prefs().get("last", "") or "/nonexistent")
    root = last if rosstudio.is_project(last) else None
    server = rosapps.AppServer(0, "studio", rosctl.studio_routes(root))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def native_window(url: str) -> bool:
    """Show the Studio in a native window; False when pywebview is not available here."""
    try:
        import webview  # pywebview, bundled in the macOS and Windows builds
    except Exception:  # noqa: BLE001  (any import failure means: use the browser)
        return False
    try:
        webview.create_window(APP_NAME, url, width=1360, height=880, min_size=(980, 640),
                              text_select=True)  # off by default: nothing on the page could be selected or copied
        webview.start()
        return True
    except Exception:  # noqa: BLE001  (e.g. no WebView2 runtime): fall back to the browser
        return False


def desktop() -> int:
    server = start_server()
    updater = start_updater()
    try:
        return _show(server)
    finally:
        if updater:
            import rosupdate
            updater.apply_on_exit(rosupdate.app_location())  # installs after this process exits


def start_updater():
    try:
        import rosstudio
        import rosupdate
        return rosupdate.start(rosstudio.cache_dir())
    except Exception:  # noqa: BLE001  an update problem must never stop the Studio from opening
        return None


def _show(server) -> int:
    if native_window(server.url):
        server.shutdown()  # the window was closed: the app quits
        return 0
    import webbrowser
    webbrowser.open(server.url)
    print(f"{APP_NAME} is open in your browser:\n  {server.url}\nClose this window (or press Ctrl+C) to stop it.",
          flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    server.shutdown()
    return 0


def main(argv: list) -> int:
    import rosbase
    import rossetup
    rosbase.utf8_stdio()
    rossetup.extend_path()  # a double-clicked app starts with a bare PATH: no Homebrew, uv or AI assistant on it
    try:
        return _dispatch(argv)
    except Exception:  # noqa: BLE001  a windowed build would show a modal error box and hang a Studio job: print it
        import traceback
        traceback.print_exc()
        return 1


def _dispatch(argv: list) -> int:
    if argv and Path(argv[0]).name in RUNNABLE:
        return run_script(argv[0], argv[1:])
    if not argv or argv[0].startswith("-psn_"):  # double-click (macOS adds -psn_ on old systems)
        return desktop()
    import rosctl
    return rosctl.main(argv)


if __name__ == "__main__":
    if os.environ.get("ROS_HANG_DUMP", "").isdigit():  # build smoke test: show where a hung run is stuck
        import faulthandler
        faulthandler.dump_traceback_later(int(os.environ["ROS_HANG_DUMP"]), exit=True)
    if frozen() and os.name == "nt":
        import multiprocessing
        multiprocessing.freeze_support()
    sys.exit(main(sys.argv[1:]))
