"""Every rosctl command on a copy of the finished, honest project (test_acceptance), once with right input and once with
wrong input: the right one does its work, the wrong one stops with a non-zero exit, says why and leaves every file alone.
Human-only commands are only ever refused here. The network is off: a command that needs it must fail in plain words."""

from __future__ import annotations

import argparse
import contextlib
import csv
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_acceptance  # noqa: E402  (the module: its own tests must not run again here)
from test_e2e import rosctl  # noqa: E402
import rosrefs  # noqa: E402
import rosselftest  # noqa: E402

REFS, DEPS = "ledgers/REFERENCE_VERIFICATION.csv", "ledgers/DEPENDENCY_VERIFICATION.csv"

RAW, MS = "data/raw/d1/plots.csv", "manuscript/manuscript.md"

TINY = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self): pass\n    def test_b(self): pass\n"
WHY = "one two three four five six seven eight nine"
TEXT = "Report the unit of analysis, the number of sites and the years next to every accuracy value."
METRIC = ["results/metrics.json", "$.group_cv_rmse"]
PY = [sys.executable, "-c"]
SPEC = {"title": "Study overview", "lanes": [{"label": n, "items": ["plots", "sites"]} for n in ("Inputs", "Analysis", "Outputs")]}

# command: (right input, words of the answer, file it writes), then (wrong input, words of the refusal, files it may log to)
COMMANDS = {
    "init": (["init", "new", "--domain", "forestry"], "Created project at", "new/PROPOSAL.md", ["init", "."], "is already a project"),
    "import-proposal": (["import-proposal", "PROPOSAL.md"], "score 100/100", "proposal/IMPORT_REPORT.md", ["import-proposal", "none.docx"], "is not a file"),
    "lint-proposal": (["lint-proposal"], "score: 100/100", "", ["lint-proposal", "protocol/PROTOCOL.md"], "missing section"),
    "status": (["status"], "Current stage: DONE", "", None, ""),
    "gate": (["gate", "data"], "data PASSED", ".ros/state.json", ["gate", "nostage"], "unknown stage"),
    "run": (["run", "--", *PY, "open('results/new.txt', 'w').write('1')"], "", "results/new.txt", ["run"], "usage: rosctl run"),
    "bridge export": (["bridge", "export", TEXT, "--file", RAW], "choose Science", "bridge/B01/B01_task.zip",
                      ["bridge", "export", TEXT, "--file", "PROPOSAL.md"], "does not go out"),
    "bridge import": (None, "", "", ["bridge", "import", "B01", "none.zip"], "no task 'B01'"),
    "bridge verify": (None, "", "", ["bridge", "verify", "B01"], "no answer for B01 yet"),
    "bridge list": (["bridge", "list"], "No tasks for Claude Science yet", "", None, ""),
    "hash": (["hash", RAW], RAW + ",<its SHA-256>", "", ["hash", "none.csv"], "does not exist"),
    "check": (["check", "numbers"], "PASS", "", ["check", "nothing"], "invalid choice"),
    "next": (["next"], "All stages passed", "", None, ""),
    "screen init": (["screen", "init"], "ready", "ledgers/SCREENING_LOG.csv", None, ""),
    "screen import": (["screen", "import"], "imported into", "ledgers/SCREENING_LOG.csv", None, ""),
    "screen show": (["screen", "show"], "0 record(s)", "", ["screen", "show", "--id", "R9"], "not found in"),
    "screen decide": (None, "", "", ["screen", "decide", "--id", "R1", "--decision", "exclude"], "non-empty --reason"),
    "screen prisma": (["screen", "prisma"], "identified=0", "literature/PRISMA_FLOW.md", None, ""),
    "screen check": (["screen", "check"], "PASS", "", None, ""),
    "access-help": (["access-help", "work01"], "Legal access steps", "literature/reprint_requests/work01.txt", ["access-help", "nokey"], "is not in refs/refs.bib"),
    "graph": (["graph"], "10 nodes", "literature/CITATION_GRAPH.html", None, ""),
    "export-obsidian": (["export-obsidian"], "10 papers", "literature/obsidian_vault/00_INDEX.md", None, ""),
    "eval list": (["eval", "list"], "S10_blinded", "", None, ""),
    "eval run": (["eval", "run", "--out", "review/evals/one"], "10/10 passed", "review/evals/one/EVAL_SCORECARD.json", ["eval", "run", "--scenario", "S99"], "unknown scenario"),
    "eval compare": (None, "", "", ["eval", "compare", "none.json"], "scorecard not found"),
    "track show": (["track", "show"], "Proposal track: B", "", None, ""),
    "proposal status": (["proposal", "status"], "Approval: valid", "", None, ""),
    "config show": (["config", "show"], "unpaywall_email", "", None, ""),
    "config set": (["config", "set", "auto_update", "off"], "auto_update", "", ["config", "set", "nokey", "x"], "unknown key"),
    "config unset": (["config", "unset", "auto_update"], "unset auto_update", "", ["config", "unset", "nokey"], "unknown key"),
    "add-data": (["add-data", "PROPOSAL.md", "--id", "D2", "--origin", "restricted", "--license", "agreement 2026", "--source", "Letter 12",
                  "--ethics", "exempt: no people"], "provenance row added", "data/raw/D2/PROPOSAL.md",
                 ["add-data", "none.csv", "--id", "D2", "--origin", "restricted"], "are required"),
    "provenance": (["provenance"], "need a decision 0", "", None, ""),
    "cite-number": (["cite-number", "2.769", *METRIC, "--at", "manuscript/manuscript.md:12"], "", "ledgers/NUMBER_PROVENANCE.csv",
                    ["cite-number", "9.9", *METRIC, "--at", "manuscript/manuscript.md:12"], "is not a correct rounding"),
    "cite-claim": (["cite-claim", "work00", "random splits were optimistic", "--claim", "bias", "--at", "manuscript/manuscript.md:5"], "", "ledgers/CLAIM_SUPPORT.csv",
                   ["cite-claim", "work00", "these words were never written"], "are not in literature/text/work00.txt"),
    "log-ai": (["log-ai", "--tool", "T", "--model", "M", "--purpose", "draft"], "logged", "ledgers/AI_USAGE_LOG.csv",
               ["log-ai", "--tool", " ", "--model", " ", "--purpose", " "], "must say something"),
    "argument-map": (["argument-map"], "exists and was not changed", "", None, ""),
    "cold-reader": (["cold-reader"], "NEW chat", "review/COLD_READER_PACKET.md", ["cold-reader", "--answer", "PROPOSAL.md"], "REFUSED"),
    "flowchart": (["flowchart", "--spec", "manuscript/mine.json"], "", "manuscript/figures/Figure_1_study_flowchart.svg", ["flowchart"], "replace the <placeholders>"),
    "brain status": (["brain", "status"], "no saved brain checkpoint", "", None, ""),
    "brain resume": (None, "", "", ["brain", "resume", "--print"], "no saved checkpoint"),
    "brain clear": (["brain", "clear"], "cleared", "", None, ""),
    "owner-key show": (["owner-key", "show"], "Owner key: SHA256:", "", None, ""),
    "change": (["change", "PROPOSAL.md", "--reason", WHY], "Reset passes: intake", "ledgers/CHANGE_LOG.csv", ["change", "none.md", "--reason", WHY], "check the name"),
    "verify": (["verify"], "chain intact", "", None, ""),
    "domain list": (["domain", "list"], "agriculture", "", None, ""),
    "domain init": (None, "", "", ["domain", "init", "nodomain"], "unknown discipline"),
    "knowledge propose": (None, "", "", ["knowledge", "propose", "--target", "core/CONTROLS.csv", "--text", TEXT, "--source", "10.5555/x"], "cannot change"),
    "knowledge list": (["knowledge", "list"], "No knowledge proposals", "", None, ""),
    "lesson": (["lesson", TEXT, "--evidence", "results/metrics.json"], "Recorded lesson L1", "ledgers/LESSONS.csv", ["lesson", TEXT, "--evidence", "none"], "is not a file"),
    "selftest": (["selftest", "--live"], "2 tests in 1 files, 0 skipped: all passed", "", None, ""),
    "doctor": (["doctor"], "python3", "", None, ""),
    "hermes status": (["hermes", "status"], "Hermes: off", "", None, ""),
    "hermes enable": (["hermes", "enable"], "Hermes is on", "", None, ""),
    "hermes disable": (["hermes", "disable"], "Hermes is off", "", None, ""),
    "hermes preview": (["hermes", "preview", "--message", TEXT], TEXT[:20], "", None, ""),
    "hermes save": (None, "", "", ["hermes", "save", "--id", "none", "--message", TEXT], "no bundle with id"),
    "hermes list": (["hermes", "list"], "The outbox is empty", "", None, ""),
    "hermes learn": (["hermes", "learn", "--guidance", TEXT, "--category", "prose"], "recorded local lesson", "", ["hermes", "learn"], "requires guidance"),
    "hermes lessons": (["hermes", "lessons"], "local lesson(s)", "", None, ""),
    "hermes proposals": (["hermes", "proposals"], "proposal(s) total", "", None, ""),
    "migrate": (["migrate"], "Already on the latest", "", None, ""),
    "report": (["report"], "0 failed", "submission/FINAL_REPORT.md", None, ""),
    "setup": (["setup"], "Nothing was installed", "", ["setup", "--discipline", "nodomain"], "unknown discipline"),
    "packet": (["packet", "review"], "gate PASS", "review/PACKET_review.md", ["packet", "data"], "packets are for approval stages"),
    "checklist list": (["checklist", "list"], "[H07]", "", None, ""),
    "checklist add": (["checklist", "add", "review", "--text", WHY], "add P01", "ledgers/CHECKLIST_OVERRIDES.csv", ["checklist", "add", "review", "--text", "x"], "words"),
    "render": (None, "", "", ["render"], "run `rosctl export-docx` first"),
    "sync-captions": (["sync-captions"], "synced 1", MS, None, ""),
    "human-review brief": (["human-review", "brief"], "wrote review", "review/HUMAN_REVIEW_BRIEF.md", None, ""),
    "human-review analyse": (["human-review", "analyse"], "gate=PASS", "review/HUMAN_REVIEW_ROUNDS.csv", None, ""),
    "human-review status": (["human-review", "status"], "Rounds analysed: 1", "", None, ""),
    "template list": (["template", "list"], "elsarticle", "", None, ""),
    "template fetch": (None, "", "", ["template", "fetch", "elsarticle"], "no local official archive"),
    "template verify": (["template", "verify"], "PASS", "", None, ""),
    "export-latex": (None, "", "", ["export-latex", "--template", "none"], "is not installed"),
    "build-pack": (["build-pack"], "built submission/out/pack/", "submission/out/pack/UPLOAD_ORDER.txt", None, ""),
    "context": (["context", "revision"], "Files to read", ".ros/context/revision_manifest.json", ["context", "revision", "--check"], "no reading manifest"),
    "writing-profile show": (["writing-profile", "show"], "multiple (2)", "", None, ""),
    "writing-profile check": (["writing-profile", "check"], "PASS", "", None, ""),
    # the network is off here; the right input runs in the tests named in ELSEWHERE and, live, in audit/
    "search": (None, "", "", ["search", "rice yield"], "check the internet"),
    "quick search": (None, "", "", ["quick", "search", "rice"], "nothing saved"),
    "quick snowball": (None, "", "", ["quick", "snowball", "10.5555/x"], "nothing saved"),
    "quick verify": (None, "", "", ["quick", "verify", "10.5555/x"], "passed 0/1"),
    "quick promote": (None, "", "", ["quick", "promote", "none"], "requires both"),
    "snowball": (None, "", "", ["snowball", "10.5555/x"], "nothing logged"),
    "zotero ping": (None, "", "", ["zotero", "ping"], "is not running"),
    "zotero list": (None, "", "", ["zotero", "list"], "unavailable"),
    "zotero push": (None, "", "", ["zotero", "push", "work00"], "not reachable"),
    "add-ref": (None, "", "", ["add-ref", "smith 2020"], "is not a DOI"),
    "fetch-text": (None, "", "", ["fetch-text", "nokey"], "is not in refs/refs.bib"),
    "deposit": (None, "", "", ["deposit", "none.pdf"], "not a regular PDF"),
    "extract-figures": (None, "", "", ["extract-figures", "work00"], "PDF not found"),
    "search-data": (None, "", "", ["search-data", "rice"], "failed", "ledgers/DATA_SEARCH_LOG.csv"),
    "journal discover": (None, "", "", ["journal", "discover", "Field Crops Research"], "FAILED"),
    "journal save": (None, "", "", ["journal", "save", "https://example.org/x", "--name", "guide-a"], "FAILED"),
    "journal suggest": (["journal", "suggest"], "0 rows", "", None, ""),
    "fetch": (None, "", "", ["fetch", "https://example.org/x.csv", "--id", "D2", "--license", "CC0"], "FETCH FAILED", "ledgers/RUN_LOG.csv ledgers/STAGE_MANIFEST.jsonl .ros/manifest_head"),
    "verify-refs": (None, "", "", ["verify-refs"], "no answer for 10", REFS + " ledgers/STAGE_MANIFEST.jsonl .ros/manifest_head"),
    "verify-deps": (["verify-deps"], "no declared dependencies", "", None, ""),
    **{f"review-run {role}": (None, "", "", ["review-run", role, "--brain", "codex"], "is not installed") for role in ("editor", "methods", "domain", "reproducibility", "stats")},
    "export-docx": (["export-docx", "--draft"], "(DRAFT)", "submission/out/manuscript_DRAFT.docx", None, "") if shutil.which("pandoc") else (None, "", "", None, ""),
}
HUMAN = {
    "approve": ["approve", "review"], "track set": ["track", "set", "A", "--reason", WHY], "declare-ai": ["declare-ai"],
    "relock-tests": ["relock-tests", "--reason", WHY], "owner-key setup": ["owner-key", "setup"], "owner-key adopt": ["owner-key", "adopt"],
    "retain-run": ["retain-run", "results", "--reason", WHY], "rehash-data": ["rehash-data", "D1", "--reason", WHY],
    "ack-injection": ["ack-injection", "literature/text/work00.txt"], "knowledge accept": ["knowledge", "accept", "K1"],
    "knowledge rollback": ["knowledge", "rollback", "K1"], "hermes accept-rule": ["hermes", "accept-rule", "--rule-id", "HLR-1"],
    "hermes reject-rule": ["hermes", "reject-rule", "--rule-id", "HLR-1"], "hermes rollback-rule": ["hermes", "rollback-rule", "--rule-id", "HLR-1"],
    "hermes pin-rules": ["hermes", "pin-rules"], "checklist remove": ["checklist", "remove", "H07", "--reason", WHY],
    "human-review sign-off": ["human-review", "sign-off"], "writing-profile set": ["writing-profile", "set", "--voice", "passive", "--reason", WHY],
}
SERVERS = {"studio": "test_studio", "maintainer": "test_v4_apps_http", "hermes ui": "test_v4_apps_http"}  # they run until stopped

OUTSIDE = {"selftest", "domain", "doctor", "hermes", "eval", "config", "owner-key", "template", "knowledge"}  # about this computer, not one project
WHICH = shutil.which
TOOLS = {"git", "uv", "pandoc", "pdftoppm", "pdfinfo", "pdftotext"}


def every_command():
    """Each command of the parser; one with an `action` (or a review role) counts once per action."""
    def sub(parser):
        return next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction)).choices
    for name, parser in sub(rosctl.build_parser()).items():
        first = next((a for a in parser._actions if not a.option_strings and a.dest in {"action", "role"}), None)
        yield from [f"{name} {c}" for c in first.choices] if first else [name]


def said(argv):
    """Exit code and every word a person would see, also when rosctl stops with SystemExit."""
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(out):
        try:
            code = rosctl.main(argv)
        except SystemExit as stop:
            code = stop.code if isinstance(stop.code, int) else 1
            out.write("" if stop.code == code else str(stop.code))
    return code, out.getvalue()


class Finished(test_acceptance.TestAcceptance):
    """The finished project, with no network."""

    def setUp(self):
        super().setUp()
        for target in ("urllib.request.urlopen", "rosrefs.time.sleep"):
            patch = mock.patch(target, side_effect=urllib.error.URLError("offline") if "url" in target else None)
            patch.start()
            self.addCleanup(patch.stop)

    def files(self):
        return {p.relative_to(self.proj).as_posix(): p.read_bytes() for p in self.proj.rglob("*")
                if p.is_file() and p.suffix != ".lock" and "__pycache__" not in p.parts}


class TestOfflineAndWrongInput(Finished):
    def test_an_unreachable_registry_does_not_wipe_what_was_verified(self):
        before = rosctl.read_csv(self.proj / REFS)
        code, out = said(["verify-refs"])
        self.assertEqual(code, 1)
        self.assertIn("0/10 verified now; no answer for 10", out)
        self.assertEqual(rosctl.read_csv(self.proj / REFS), before)
        self.assertEqual(self.gate("literature")[0], 0)
        bib = self.proj / "refs/refs.bib"
        bib.write_text(bib.read_text(encoding="utf-8").replace("10.5555/work05", "10.5555/other"), encoding="utf-8")
        said(["verify-refs"])  # another DOI: the earlier answer was not about this one
        status = {r["citekey"]: r["status"] for r in rosctl.read_csv(self.proj / REFS)}
        self.assertEqual((status["work05"], status["work06"]), ("error_http_0", "verified"))

    def test_a_failed_request_says_what_to_do_next(self):
        for problem, words in {"OpenAlex returned HTTP 0; nothing logged": "check the internet", "network error": "check the internet",
                               "arXiv returned HTTP 429": "wait a few minutes", "DBLP returned HTTP 202": "browser check",
                               "HAL returned HTTP 503": "later", "empty query": ""}.items():
            self.assertIn(words, rosrefs.what_to_do(problem))
            self.assertEqual(bool(words), bool(rosrefs.what_to_do(problem)))

    def test_a_row_typed_into_the_ledger_is_not_kept(self):
        path = self.proj / REFS
        rows = rosctl.read_csv(path)
        rows[0]["registered_title"] = "typed by hand"
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        said(["verify-refs"])
        self.assertEqual({r["status"] for r in rosctl.read_csv(path)}, {"error_http_0"})

    def test_an_unreachable_package_index_does_not_wipe_what_was_verified(self):
        (self.proj / "requirements.txt").write_text("numpy==2.1\n", encoding="utf-8")
        info = json.dumps({"info": {"version": "2.1"}, "releases": {"1.0": [{"upload_time_iso_8601": "2006-01-01T00:00:00Z"}]}})
        with mock.patch.object(rosrefs, "http_fetch", lambda url, headers: (200, info)), \
                mock.patch.object(rosrefs.verify_dependencies, "__defaults__", (lambda url, headers: (200, info),)):
            self.assertEqual(said(["verify-deps"])[0], 0)
        before = rosctl.read_csv(self.proj / DEPS)
        self.assertEqual(before[0]["status"], "verified")
        self.assertEqual(said(["verify-deps"])[0], 1)
        self.assertEqual(rosctl.read_csv(self.proj / DEPS), before)


class TestSelftest(unittest.TestCase):
    def test_a_broken_or_empty_test_file_fails_the_selftest(self):
        for text, words in {TINY.replace("test_b(self): pass", "test_b(self): self.fail()"): "test_b", "import nothing_here": "test_tiny",
                            "": "it ran no tests"}.items():
            with tempfile.TemporaryDirectory() as td, mock.patch.object(rosctl, "FRAMEWORK_ROOT", Path(td)):
                self.assertEqual(said(["selftest"])[0], 2)  # no tests folder
                (Path(td) / "tests").mkdir()
                (Path(td) / "tests/test_tiny.py").write_text(text, encoding="utf-8")
                code, out = said(["selftest"])
                self.assertEqual(code, 1, out)
                self.assertIn("FAILED in test_tiny", out)
                self.assertIn(words, out)

    def test_a_silent_service_is_named_with_its_reason(self):
        lines = []
        rows = rosselftest.ask_services(lines.append, lambda url, headers: (403, ""))
        self.assertEqual({ok for _, ok in rows}, {False})
        self.assertEqual({n for n, _ in rows}, {*rosselftest.SERVICES, *rosselftest.rosdata.SOURCES} - {"core"})
        self.assertTrue(all("browser check" in x for x in lines if "no key" not in x), lines)


class TestAKeyIsTypedHidden(unittest.TestCase):
    def test_no_message_asks_for_the_key_on_the_command_line(self):  # it would stay in the shell's history
        root = Path(__file__).resolve().parents[1]
        for p in (*(root / "bin").glob("*.py"), *(root / "docs").glob("*.md"), root / "README.md"):
            self.assertIsNone(re.search(r"config set \w*(?:_key|_email) *<", p.read_text(encoding="utf-8")), p.name)

    def test_a_key_without_a_value_is_asked_for_and_never_shown(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": td}):
            os.environ.pop("CORE_API_KEY", None)
            with mock.patch.object(rosctl.sys.stdin, "isatty", return_value=False, create=True):
                code, out = said(["config", "set", "core_api_key"])
            self.assertEqual((code, rosctl.rosconfig.load()), (2, {}), out)
            self.assertIn("no value", out)
            with mock.patch.object(rosctl.sys.stdin, "isatty", return_value=True, create=True), \
                    mock.patch.object(rosctl.getpass, "getpass", return_value=" made-up-value-123 "):
                code, out = said(["config", "set", "core_api_key"])
            self.assertEqual((code, rosctl.rosconfig.load()), (0, {"core_api_key": "made-up-value-123"}), out)
            self.assertNotIn("made-up", out + said(["config", "show"])[1])


class TestDoctorNamesAFolderTheAgentCannotRead(unittest.TestCase):
    def test_a_missing_required_tool_is_an_error_and_an_optional_one_is_not(self):
        for gone, code in (("pandoc", 1), ("soffice", 0)):
            with mock.patch.object(rosctl.shutil, "which", lambda n, *a, **k: None if n == gone else sys.executable):
                got, out = said(["doctor"])
            self.assertEqual(got, code, out)
            self.assertRegex(out, rf"{gone} +" + ("MISSING .required" if code else "missing .optional"))

    def test_a_copy_inside_the_gemini_folder_is_named(self):
        for place, named in ((Path.home() / ".gemini/x/q1-research-os", True), (Path.home() / "q1-research-os", False)):
            with mock.patch.object(rosctl, "FRAMEWORK_ROOT", place), mock.patch.object(rosctl.rossetup, "load_tools", lambda root: []):
                self.assertEqual("Antigravity" in said(["doctor"])[1], named, place)


class TestEveryCommand(Finished):
    @contextlib.contextmanager
    def on_a_copy(self, base, name):
        with self.subTest(name):
            self.proj = base.with_name("cmd_" + name.replace(" ", "_"))
            shutil.copytree(base, self.proj, symlinks=True)
            os.chdir(self.proj)
            yield

    def changed(self, before):
        after = self.files()
        return {k for k in {*before, *after} if before.get(k) != after.get(k)}

    def test_every_command_is_listed_and_does_or_refuses_what_it_should(self):
        self.assertEqual({*COMMANDS, *HUMAN, *SERVERS}, set(every_command()))
        (self.proj / "manuscript/mine.json").write_text(json.dumps(SPEC), encoding="utf-8")
        base = self.proj.with_name("base")
        shutil.copytree(self.proj, base, symlinks=True)
        small = self.proj.with_name("framework")  # the real suite would run itself here
        (small / "tests").mkdir(parents=True)
        (small / "tests/test_tiny.py").write_text(TINY, encoding="utf-8")
        no_brain = mock.patch.object(rosctl.shutil, "which", lambda n, *a, **k: None if n == "codex" else WHICH(n, *a, **k))
        # these three only look whether the tools are there; the answer must not depend on the computer the test runs on
        all_tools = mock.patch.object(rosctl.shutil, "which", lambda n, *a, **k: WHICH(n, *a, **k) or (sys.executable if n in TOOLS else None))
        raw_sha = hashlib.sha256((self.proj / RAW).read_bytes()).hexdigest()
        for name, (right, words, writes, wrong, refusal, *logs) in COMMANDS.items():
            with self.on_a_copy(base, name):
                if wrong:  # first: it must leave the project as it was
                    before = self.files()
                    with all_tools if name == "render" else no_brain:
                        code, out = said(wrong)
                    self.assertNotEqual(code, 0, out)
                    self.assertIn(refusal, out)
                    self.assertLessEqual(self.changed(before), set(" ".join(logs).split()))
                if right:
                    before = self.files()
                    with mock.patch.object(rosctl, "FRAMEWORK_ROOT", small if name == "selftest" else rosctl.FRAMEWORK_ROOT), \
                            all_tools if name in {"doctor", "setup"} else contextlib.nullcontext():
                        code, out = said(right)
                    self.assertEqual(code, 0, out)
                    self.assertIn(words.replace("<its SHA-256>", raw_sha), out)
                    if writes:
                        self.assertIn(writes, self.changed(before))
        nowhere = base.with_name("empty")
        nowhere.mkdir()
        os.chdir(nowhere)
        for name, (right, _, _, wrong, *_) in COMMANDS.items():
            if right and not wrong and name.split()[0] not in OUTSIDE:
                with self.subTest(f"{name} outside a project"):
                    code, out = said(right)
                    self.assertEqual((code, "not inside a Q1 Research OS project" in out), (1, True), out)
        self.assertEqual(list(nowhere.iterdir()), [])

    def test_every_human_command_is_refused_without_a_person(self):
        base = self.proj.with_name("base")
        shutil.copytree(self.proj, base, symlinks=True)
        for name, argv in HUMAN.items():
            with self.on_a_copy(base, name):
                before = self.files()
                for env in ({"CLAUDECODE": "1"}, {}):  # an agent session; no terminal
                    with mock.patch.dict(os.environ, env):
                        code, out = said(argv)
                    self.assertEqual(code, 3, out)
                    self.assertIn("REFUSED", out)
                self.assertEqual(self.changed(before), set())


for _cls in (Finished, TestEveryCommand, TestOfflineAndWrongInput):
    for _name in [n for n in dir(test_acceptance.TestAcceptance) if n.startswith("test_")]:
        setattr(_cls, _name, None)
del _cls  # else unittest collects the class a second time


if __name__ == "__main__":
    unittest.main()
