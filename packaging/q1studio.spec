# PyInstaller spec for the Q1 Research Studio desktop app (macOS .app, Windows .exe, Linux folder).
# Build from the repository root:  pyinstaller --noconfirm packaging/q1studio.spec
# The OS itself is bundled as SOURCE under bin/ (with core/, apps/, skills/, templates/, ...), never as frozen
# bytecode, so it finds its files exactly as in a git checkout. Analysis still traces bin/rosctl.py so every
# standard-library module the OS uses is included.
import os
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
NAME = "Q1 Research Studio"
VERSION = os.environ.get("ROS_APP_VERSION", "0.0.0")
# macOS signing (release workflow, only when a Developer ID certificate is configured): hardened runtime for notarization
SIGN_ID = os.environ.get("MACOS_SIGN_IDENTITY") or None
ENTITLEMENTS = str(ROOT / "packaging" / "macos" / "entitlements.plist") if SIGN_ID else None
ICONS = ROOT / "packaging" / "icons"  # the ROS logo (make_icons.py)
ICON = str(ICONS / ("ros.ico" if sys.platform == "win32" else "ros.icns")) if sys.platform != "linux" else None

datas = [(str(ROOT / d), d) for d in ("bin", "core", "apps", "skills", "templates", "domains", "knowledge", "examples")]
datas += [(str(ROOT / f), ".") for f in ("tools.lock", "LICENSE", "THIRD_PARTY_NOTICES.md", "CITATION.cff")]

hidden = ["rosctl", "rosmanu"]
try:
    import webview  # noqa: F401  (native window on macOS and Windows; Linux falls back to the browser)
    hidden.append("webview")
except ImportError:
    pass

a = Analysis([str(ROOT / "bin" / "rosdesktop.py")], pathex=[str(ROOT / "bin")], hiddenimports=hidden,
             datas=datas, excludes=["tkinter", "test", "unittest.test"], noarchive=False)
# keep the OS out of the frozen archive: it runs from the bundled source in bin/
a.pure = [m for m in a.pure if not (m[0].startswith("ros") and (ROOT / "bin" / f"{m[0]}.py").exists())]
# strip __pycache__ and .pyc files so release bundles never ship host bytecode
a.datas = [d for d in a.datas if "__pycache__" not in d[0] and "__pycache__" not in d[1] and not d[0].lower().endswith((".pyc", ".pyo"))]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=NAME if sys.platform != "linux" else "q1-research-studio",
          console=sys.platform.startswith("linux"), icon=ICON,
          codesign_identity=SIGN_ID, entitlements_file=ENTITLEMENTS)
coll = COLLECT(exe, a.binaries, a.datas, name=NAME if sys.platform != "linux" else "q1-research-studio")
if sys.platform == "darwin":
    app = BUNDLE(coll, name=f"{NAME}.app", bundle_identifier="org.q1researchos.studio", version=VERSION, icon=ICON,
                 info_plist={"CFBundleShortVersionString": VERSION, "NSHighResolutionCapable": True,
                             "LSMinimumSystemVersion": "11.0"})
