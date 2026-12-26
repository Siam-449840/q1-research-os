"""Behavioural tests for rosctl. Run: python3 -m unittest discover -s tests -v"""

from __future__ import annotations

import atexit
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("rosctl", ROOT / "bin" / "rosctl.py")
rosctl = importlib.util.module_from_spec(spec)
sys.modules["rosctl"] = rosctl
spec.loader.exec_module(rosctl)

EXAMPLE = ROOT / "examples/agriculture-rice-yield-transfer/PROPOSAL.md"
# file-hash caches written during tests stay in a throwaway folder, never in the developer's ~/.cache
os.environ["XDG_CACHE_HOME"] = tempfile.mkdtemp(prefix="ros-test-cache-")
atexit.register(shutil.rmtree, os.environ["XDG_CACHE_HOME"], True)  # never leave it behind in /tmp
# nor may a test ever read, or make an owner key in, the developer's own config folder
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="ros-test-config-")
atexit.register(shutil.rmtree, os.environ["XDG_CONFIG_HOME"], True)
# nor write a toy lesson, template or setup lock among the developer's own (~/.local/share)
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp(prefix="ros-test-data-")
atexit.register(shutil.rmtree, os.environ["XDG_DATA_HOME"], True)
os.environ["ROS_DATA_DIR"] = os.environ["XDG_DATA_HOME"]
LEDGER_HEADER = "citekey,doi,url,status,title_similarity,registered_title,registered_year,bib_year,is_retracted,source,checked_at\n"  # v1.1 subset; extra v1.2 columns are optional for gates


def quiet(fn, *args):
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        code = fn(*args)
    return code, buf.getvalue()


OWNER_PASSPHRASE = "test owner passphrase"  # of a key that exists only inside a test's temporary folder


def test_owner(case, config_home):
    """A researcher for one test: a throwaway key in the test's own config folder, and someone who types its
    passphrase. Signing and checking stay the real thing; with any other key this passphrase is useless."""
    key = Path(config_home) / "q1-research-os/owner_key"
    key.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-a", "1", "-N", OWNER_PASSPHRASE, "-C", "t", "-f", str(key)],
                   check=True)
    real = rosctl.rosowner._ssh_keygen
    typed = mock.patch.object(rosctl.rosowner, "_ssh_keygen", lambda *a, **k: real(
        *(("-P", OWNER_PASSPHRASE) if "sign" in a else ()), *a, **{**k, **({"capture_output": True} if "sign" in a else {})}))
    typed.start()
    case.addCleanup(typed.stop)


test_owner.__test__ = False


class ProjectCase(unittest.TestCase):
    """Creates a fresh project in a temp dir and chdirs into it."""

    TRACK = "B"  # proposal track the project is created with (`rosctl init --track`)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        # never read the developer's own ~/.config/q1-research-os or credential env vars
        clean = {k: v for k, v in os.environ.items() if k not in {e for e, _, _ in rosctl.rosconfig.KEYS.values()}}
        self.env = mock.patch.dict(os.environ, {**clean, "XDG_CONFIG_HOME": str(Path(self.tmp.name) / "config"),
                                                 "XDG_CACHE_HOME": str(Path(self.tmp.name) / "cache"),
                                                 "XDG_DATA_HOME": str(Path(self.tmp.name) / "data")}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        test_owner(self, Path(self.tmp.name) / "config")
        self.old_cwd = os.getcwd()
        self.proj = Path(self.tmp.name) / "paper"
        code, out = quiet(rosctl.main, ["init", str(self.proj), "--domain", "agriculture", "--track", self.TRACK])
        self.assertEqual(code, 0, out)
        os.chdir(self.proj)

    def tearDown(self):
        os.chdir(self.old_cwd)
        self.tmp.cleanup()

    def write(self, rel, text):
        p = self.proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        if rel in rosctl.SEALED_LEDGERS and (self.proj / rosctl.STATE_FILE).is_file():
            rosctl.seal(self.proj, [rel])  # the test stands in for the rosctl command that writes this ledger
        return p

    def state(self):
        return json.loads((self.proj / ".ros/state.json").read_text(encoding="utf-8"))


class TestProposalLint(unittest.TestCase):
    def test_worked_example_passes_so_users_have_a_valid_reference(self):
        rep = rosctl.lint_proposal(EXAMPLE)
        self.assertEqual(rep.blockers, [])

    def test_blank_template_is_blocked_to_prevent_agents_starting_on_placeholders(self):
        rep = rosctl.lint_proposal(ROOT / "templates/project/PROPOSAL.md")
        self.assertFalse(rep.ok)
        self.assertTrue(any("placeholder" in b for b in rep.blockers))

    def test_hypothesis_without_decision_rule_is_blocked_because_it_cannot_be_falsified(self):
        text = EXAMPLE.read_text(encoding="utf-8").replace("**Decision rule:**", "**Rule:**")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "P.md"
            p.write_text(text, encoding="utf-8")
            rep = rosctl.lint_proposal(p)
        self.assertTrue(any("decision rule" in b for b in rep.blockers))

    def test_the_usual_ways_to_label_a_hypothesis_pass(self):
        text = EXAMPLE.read_text(encoding="utf-8")
        said = re.search(r"- \*\*H1:\*\* (.*)", text)
        with tempfile.TemporaryDirectory() as d:
            for label in ("1. **H1:**", "**Hypothesis 1 (H1):**", "**Hypothesis H1:**", "(H1)", "- [ ] **H1:**", "2) H1."):
                p = Path(d) / "P.md"
                p.write_text(text.replace(said[0], f"{label} {said[1]}"), encoding="utf-8")
                self.assertEqual([b for b in rosctl.lint_proposal(p).blockers if "statement" in b], [], label)

    def test_a_hypothesis_that_is_only_a_label_is_blocked(self):
        text = EXAMPLE.read_text(encoding="utf-8")
        said = re.search(r"- \*\*H1:\*\* .*", text)[0]
        with tempfile.TemporaryDirectory() as d:
            for line in ("- **H1:**", "- **H1:** <directional, testable statement>", "- We test H1 as described in the plan above."):
                p = Path(d) / "P.md"
                p.write_text(text.replace(said, line), encoding="utf-8")
                self.assertTrue(any("H1 has no statement" in b for b in rosctl.lint_proposal(p).blockers), line)

    def test_metadata_section_is_not_confused_with_data_section(self):
        secs = rosctl.split_sections("## 0. Metadata\nmeta words\n## 5. Data Sources\nhttps://x.org License\n")
        self.assertIn("https://x.org", rosctl.find_section(secs, "data"))


class TestInit(unittest.TestCase):
    def test_init_refuses_to_overwrite_existing_work(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "existing"
            target.mkdir()
            (target / "CLAUDE.md").write_text("my precious rules", encoding="utf-8")
            code, out = quiet(rosctl.main, ["init", str(target), "--domain", "agriculture"])
            self.assertEqual(code, 2)
            self.assertIn("CLAUDE.md", out)
            self.assertEqual((target / "CLAUDE.md").read_text(encoding="utf-8"), "my precious rules")

    def test_extra_skills_are_added_but_never_replace_framework_skills(self):
        with tempfile.TemporaryDirectory() as d:
            extra = Path(d) / "extra"
            (extra / "stats-helper").mkdir(parents=True)
            (extra / "stats-helper/SKILL.md").write_text("---\nname: stats-helper\n---\n", encoding="utf-8")
            (extra / "q1-pipeline").mkdir()
            (extra / "q1-pipeline/SKILL.md").write_text("impostor", encoding="utf-8")
            target = Path(d) / "p"
            code, out = quiet(rosctl.main, ["init", str(target), "--extra-skills", str(extra)])
            self.assertEqual(code, 0, out)
            self.assertTrue((target / ".agents/skills/stats-helper/SKILL.md").is_file())
            self.assertNotEqual((target / ".claude/skills/q1-pipeline/SKILL.md").read_text(encoding="utf-8"), "impostor")

    def test_init_rejects_unknown_domain(self):
        with tempfile.TemporaryDirectory() as d:
            code, out = quiet(rosctl.main, ["init", str(Path(d) / "p"), "--domain", "astrology"])
            self.assertFalse((Path(d) / "p").exists())
        self.assertEqual(code, 2)
        self.assertIn("unknown discipline 'astrology'", out)
        self.assertIn("rosctl domain list", out)  # the 96-row registry is too long to print; point to it instead


class TestReadOnlyInstall(unittest.TestCase):
    """An OS installed where nobody may write (a system folder, a locked copy) still makes projects one can write."""

    @unittest.skipIf(os.name == "nt", "folder permissions work differently on Windows")
    def test_a_project_from_a_write_protected_os_is_writable_and_keeps_its_script_bits(self):
        with tempfile.TemporaryDirectory() as d:
            fw, proj = Path(d) / "os", Path(d) / "p"
            for part in ("bin", "core", "skills", "templates", "domains"):
                shutil.copytree(ROOT / part, fw / part, ignore=shutil.ignore_patterns("__pycache__"))
            (fw / "skills/q1-write/scripts").mkdir(exist_ok=True)
            tool = fw / "skills/q1-write/scripts/tool.sh"
            tool.write_text("#!/bin/sh\n", encoding="utf-8")
            tool.chmod(0o755)
            env = {**os.environ, "XDG_CONFIG_HOME": f"{d}/c", "XDG_DATA_HOME": f"{d}/d", "XDG_CACHE_HOME": f"{d}/k",
                   "PYTHONDONTWRITEBYTECODE": "1"}
            run = lambda *a, cwd=d: subprocess.run([sys.executable, str(fw / "bin/rosctl.py"), *a], cwd=cwd, env=env,  # noqa: E731
                                                   capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)
            locked = [fw, *fw.rglob("*")]
            for q in reversed(locked):
                q.chmod(q.stat().st_mode & ~0o222)
            try:
                res = run("init", str(proj), "--track", "B", "--extra-skills", str(fw / "skills"))
                self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
                closed = [str(q.relative_to(proj)) for q in proj.rglob("*") if ".git" not in q.parts and not q.stat().st_mode & 0o200]
                self.assertEqual(closed, [])
                self.assertTrue((proj / ".claude/skills/q1-write/scripts/tool.sh").stat().st_mode & 0o100)
                for cmd in (("migrate",), ("domain", "init", "agriculture")):  # these copy OS files into the project again
                    res = run(*cmd, cwd=proj)
                    self.assertNotIn("Permission", res.stdout + res.stderr, cmd)
                    self.assertNotIn("Traceback", res.stderr, cmd)
            finally:
                for q in locked:
                    q.chmod(q.stat().st_mode | 0o200)


class TestInitLayout(ProjectCase):
    def test_init_installs_constitution_skills_and_domain_for_every_agent(self):
        for name in ("AGENTS.md", "CLAUDE.md", "GEMINI.md"):
            self.assertIn("Absolute rules", (self.proj / name).read_text(encoding="utf-8"))
        for d in (".claude/skills", ".agents/skills", ".agent/skills"):
            self.assertTrue((self.proj / d / "q1-pipeline/stages/08_manuscript.md").is_file())
        self.assertTrue((self.proj / ".ros/domain/PITFALLS.md").is_file())
        self.assertEqual(self.state()["domain"], "agriculture")


class TestNumbers(ProjectCase):
    def setUp(self):
        super().setUp()
        self.write("results/metrics.csv", "model,rmse,gap\nrf,0.8213,0.234\n")
        self.write("ledgers/NUMBER_PROVENANCE.csv",
                   "number_id,value,manuscript_location,results_file,locator,script,notes\n"
                   "n1,0.82,Results,results/metrics.csv,rmse,analysis/05.py,\n"
                   "n2,23.4%,Results,results/metrics.csv,gap,analysis/05.py,\n")

    def test_provenanced_numbers_pass_and_noise_is_ignored(self):
        self.write("manuscript/manuscript.md",
                   "## Results\nRMSE was 0.82 and the gap 23.4% (Fig. 3, Table 12) in 2019-2023 using "
                   "`pandas 2.2.3` and seed `20261113` across 3 sites [@a2020].\n")
        rep = rosctl.check_numbers(self.proj)
        self.assertEqual(rep.blockers, [])

    def test_unprovenanced_number_is_blocked_to_prevent_fabricated_results(self):
        self.write("manuscript/manuscript.md", "## Results\nAccuracy reached 0.97.\n")
        rep = rosctl.check_numbers(self.proj)
        self.assertTrue(any("0.97" in b for b in rep.blockers))

    def test_provenance_row_whose_value_is_absent_from_results_file_is_blocked(self):
        self.write("ledgers/NUMBER_PROVENANCE.csv",
                   "number_id,value,manuscript_location,results_file,locator,script,notes\n"
                   "n1,0.91,Results,results/metrics.csv,rmse,analysis/05.py,\n")
        self.write("manuscript/manuscript.md", "## Results\nRMSE was 0.91.\n")
        rep = rosctl.check_numbers(self.proj)
        self.assertTrue(any("not a correct rounding" in b for b in rep.blockers))

    def test_numbers_in_reference_list_are_not_checked(self):
        self.write("manuscript/manuscript.md", "## Results\nRMSE was 0.82.\n## References\nSmith 2020, 45(3), 112-130.\n")
        self.assertEqual(rosctl.check_numbers(self.proj).blockers, [])


class TestCitations(ProjectCase):
    def setUp(self):
        super().setUp()
        self.write("refs/refs.bib", "@article{smith2020yield,\n  title={T},\n  doi={10.1/x}\n}\n"
                                    "@article{nodoi2021,\n  title={U}\n}\n")
        self.write("ledgers/CLAIM_SUPPORT.csv",
                   "claim_id,manuscript_location,claim_text,citekey,evidence_location,evidence_quote,support_level,checked_by\n"
                   "c1,manuscript/manuscript.md:2,x,smith2020yield,p. 4,\"yields rose\",supports,agent\n")
        self.write("ledgers/REFERENCE_VERIFICATION.csv", LEDGER_HEADER +
                   "smith2020yield,10.1/x,,verified,0.990,T,2020,2020,no,doi.org,2026-11-14T00:00:00Z\n")

    def test_supported_citation_passes_and_emails_are_not_citations(self):
        self.write("literature/text/smith2020yield.txt", "ACCESS: full-text\nIn the panel, yields rose steadily.")
        self.write("manuscript/manuscript.md", "## Introduction\nYields rose [@smith2020yield]. Contact me@uni.edu.\n")
        rep = rosctl.check_citations(self.proj)
        self.assertFalse(any("smith2020yield" in b for b in rep.blockers))
        self.assertFalse(any("uni" in b for b in rep.blockers))

    def test_citation_missing_from_bib_is_blocked_to_prevent_hallucinated_references(self):
        self.write("manuscript/manuscript.md", "## Introduction\nAs shown [@ghost2024].\n")
        rep = rosctl.check_citations(self.proj)
        self.assertTrue(any("ghost2024" in b and "not in refs" in b for b in rep.blockers))

    def test_bib_entry_without_doi_or_url_is_blocked_because_it_cannot_be_verified(self):
        rep = rosctl.check_bib(self.proj)
        self.assertTrue(any("nodoi2021" in b for b in rep.blockers))

    def test_citation_without_claim_support_row_is_blocked(self):
        self.write("refs/refs.bib", "@article{lee2022,\n  doi={10.2/y}\n}\n")
        self.write("manuscript/manuscript.md", "## Introduction\nClaim [@lee2022].\n")
        rep = rosctl.check_citations(self.proj)
        self.assertTrue(any("CLAIM_SUPPORT" in b for b in rep.blockers))

    def test_every_sentence_that_cites_a_work_needs_its_own_evidence(self):
        """One row used to cover every later claim that leaned on the same paper."""
        ms, head = "manuscript/manuscript.md", rosctl.read_text(self.proj / "ledgers/CLAIM_SUPPORT.csv").splitlines()[0]
        row = '{0},{1},{2},smith2020yield,p. 4,"yields rose",supports,agent\n'.format

        def missing(text, *rows):
            self.write(ms, "# T\n\n" + text)
            self.write("ledgers/CLAIM_SUPPORT.csv", head + "\n" + "".join(rows))
            return [b for b in rosctl.check_citations(self.proj).blockers if "without a CLAIM_SUPPORT row" in b]
        one, two = "Yields rose in trials [@smith2020yield].", "Soil carbon doubled everywhere [@smith2020yield]."
        first = row("c1", ms + ":3", "Yields rose in trials.")
        self.assertEqual(missing(one + "\n", first), [])
        for text in (f"{one}\n\n{two}\n", f"{one} {two}\n", f"{one} *{two}*\n"):  # another line, the same line, in italics
            with self.subTest(text):
                found = missing(text, first)
                self.assertEqual(len(found), 1, found)
                self.assertIn("Soil carbon doubled", found[0])
                self.assertIn("rosctl cite-claim smith2020yield", found[0])
                self.assertEqual(len(missing(text, first, first.replace("c1", "c2"))), 1)  # the same row twice is one claim
                line = text[:text.index("Soil")].count("\n") + 3
                self.assertEqual(missing(text, first, row("c2", f"{ms}:{line}", "Soil carbon doubled everywhere.")), [])
                self.assertIn("back 2 different claims", " ".join(rosctl.check_citations(self.proj).warnings))
        self.assertEqual(len(missing(one + "\n", row("c1", "Introduction", "Yields rose."))), 1)  # a place nobody can check
        self.assertEqual(missing("Yields rose [@smith2020yield], as others say [@smith2020yield].\n", first), [])  # one sentence
        self.assertEqual(missing(one + "\n<!-- note [@smith2020yield] -->\n", first), [])


class TestRecompute(ProjectCase):
    HEADER = "stat_id,hypothesis_id,description,primary_value,primary_method,independent_value,independent_method,abs_tolerance,rel_tolerance,status\n"

    def setUp(self):
        super().setUp()
        self.write("protocol/PROTOCOL.md", "## 2. Hypotheses\nH1 ... Decision rule: x\n## 11. Deviations\nNone\n")

    def test_matching_independent_values_pass(self):
        self.write("ledgers/RECOMPUTATION_AUDIT.csv", self.HEADER + "s1,H1,rmse,0.8213,sklearn,0.82131,numpy,1e-4,,\n")
        self.assertEqual(rosctl.check_recompute(self.proj).blockers, [])

    def test_mismatch_is_blocked_so_silent_bugs_stop_the_pipeline(self):
        self.write("ledgers/RECOMPUTATION_AUDIT.csv", self.HEADER + "s1,H1,rmse,0.82,sklearn,0.91,numpy,,,\n")
        self.assertTrue(any("exceeds tolerance" in b for b in rosctl.check_recompute(self.proj).blockers))

    def test_same_method_is_not_independent(self):
        self.write("ledgers/RECOMPUTATION_AUDIT.csv", self.HEADER + "s1,H1,rmse,0.82,sklearn,0.82,sklearn,,,\n")
        self.assertTrue(any("must differ" in b for b in rosctl.check_recompute(self.proj).blockers))

    def test_uncovered_hypothesis_is_blocked(self):
        self.write("protocol/PROTOCOL.md", "## 2. Hypotheses\nH1 H2\n## 11. Deviations\n")
        self.write("ledgers/RECOMPUTATION_AUDIT.csv", self.HEADER + "s1,H1,rmse,0.82,a,0.82,b,,,\n")
        self.assertTrue(any("H2" in b for b in rosctl.check_recompute(self.proj).blockers))


class TestGatesAndApprovals(ProjectCase):
    def test_gate_s0_fails_on_blank_template_and_passes_on_good_proposal(self):
        code, _ = quiet(rosctl.main, ["gate", "intake"])
        self.assertEqual(code, 1)
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))
        code, out = quiet(rosctl.main, ["gate", "intake"])
        self.assertEqual(code, 0, out)
        self.assertIn("intake", self.state()["passed"])

    def test_failed_gate_clears_its_own_and_all_later_passes_so_status_never_lies(self):
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))
        quiet(rosctl.main, ["gate", "intake"])
        state = self.state()
        state["passed"]["literature"] = {"at": "x", "commit": "y"}
        rosctl.save_state(self.proj, state)
        self.write("PROPOSAL.md", "# broken\n")
        code, _ = quiet(rosctl.main, ["gate", "intake"])
        self.assertEqual(code, 1)
        self.assertEqual(self.state()["passed"], {})

    def test_later_gate_requires_earlier_owner_approvals(self):
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))
        code, out = quiet(rosctl.main, ["gate", "data"])
        self.assertEqual(code, 1)
        self.assertIn("rosctl approve understanding", out)

    def test_approve_refuses_non_interactive_callers_so_agents_cannot_self_approve(self):
        code, out = quiet(rosctl.main, ["approve", "literature"])
        self.assertEqual(code, 3)
        self.assertIn("REFUSED", out)

    def test_protocol_edit_after_freeze_is_detected_but_deviation_log_is_allowed(self):
        body = "## 2. Hypotheses\nH1 Decision rule: x\n## 11. Deviations\nNone yet.\n"
        self.write("protocol/PROTOCOL.md", body)
        state = self.state()
        state["protocol_hash"] = rosctl.protocol_hash(self.proj)
        rosctl.save_state(self.proj, state)
        self.write("protocol/PROTOCOL.md", body + "2026-12-01 | changed split | reason | none\n")
        self.assertFalse(any("changed after freeze" in b for b in rosctl.stage_protocol(self.proj, state).blockers))
        self.write("protocol/PROTOCOL.md", body.replace("H1", "H1 (edited)"))
        self.assertTrue(any("changed after freeze" in b for b in rosctl.stage_protocol(self.proj, state).blockers))

    def test_modified_raw_data_is_detected_by_hash(self):
        f = self.write("data/raw/d1/yield.csv", "a,b\n1,2\n")
        sha = rosctl.sha256_file(f)
        self.write("ledgers/DATA_PROVENANCE.csv",
                   "dataset_id,name,source_url,version_or_access_date,license,path,sha256,size_bytes,notes\n"
                   f"D1,yield,https://x.org,2026-11-14,CC-BY-4.0,data/raw/d1/yield.csv,{sha},8,\n")
        self.assertFalse(any("sha256" in b for b in rosctl.stage_data(self.proj, {}).blockers))
        f.write_text("a,b\n1,3\n", encoding="utf-8")
        self.assertTrue(any("sha256 mismatch" in b for b in rosctl.stage_data(self.proj, {}).blockers))

    def test_run_logs_failures_and_propagates_exit_code(self):
        code, out = quiet(rosctl.main, ["run", "--", sys.executable, "-c", "raise SystemExit(3)"])
        self.assertEqual(code, 3)
        rows = rosctl.read_csv(self.proj / "ledgers/RUN_LOG.csv")
        self.assertEqual(rows[-1]["exit_code"], "3")
        self.assertIn("never invent results", out)


class TestReview(ProjectCase):
    def test_low_score_or_open_major_issue_blocks_review_gate(self):
        rows = ["dimension,score,evidence,reviewer"] + [f"{d},5,ok,r1" for d in rosctl.RUBRIC_DIMENSIONS]
        rows[2] = "novelty,3,incremental,r2"
        self.write("review/Q1_SCORECARD.csv", "\n".join(rows) + "\n")
        self.write("review/ISSUES.csv", "issue_id,reviewer,severity,location,issue,action,status,resolution_note\n"
                                        "I1,r1,major,Sec 3,leakage,fix,open,\n")
        blockers = rosctl.check_review(self.proj).blockers
        self.assertTrue(any("novelty" in b for b in blockers))
        self.assertTrue(any("I1" in b for b in blockers))


if __name__ == "__main__":
    unittest.main()
