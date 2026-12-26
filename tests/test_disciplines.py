"""P3: the discipline registry (C87), domain coverage and weak packs (C88), controlled knowledge updates (C89) and
project lessons (C90). A registry-only discipline is labelled weak and must be filled from verified references; shared
knowledge changes only after a human accepts a proposal whose source resolves, and every accept can be rolled back."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl, test_owner  # noqa: E402

FW = rosctl.FRAMEWORK_ROOT
OK = lambda url, headers: (200, "")  # noqa: E731
GONE = lambda url, headers: (404, "")  # noqa: E731
PITFALL = ("Pseudoreplication: plots inside one field are not independent, so the unit of analysis must be the field "
           "and the standard errors must be clustered.")


class TestRegistry(unittest.TestCase):
    def test_registry_covers_about_80_disciplines_with_every_url_checked(self):
        reg = rosctl.load_disciplines(FW)
        self.assertGreaterEqual(len(reg), 80)
        self.assertEqual({d for d, r in reg.items() if r["tier"] == "A"}, {"agriculture", "software-engineering"})
        for did, row in reg.items():  # the status is recorded for every URL, failures included, never left blank
            self.assertRegex(row["url_status"], r"^\d{1,3}$", did)
            self.assertRegex(row["url_checked"], r"^\d{4}-\d{2}-\d{2}$", did)
        self.assertGreater(sum(rosctl.url_resolved(r) for r in reg.values()), len(reg) // 2)

    def test_malformed_registry_is_refused(self):
        text = (FW / "core/DISCIPLINES.csv").read_text(encoding="utf-8")
        header, first = text.splitlines()[:2]
        bad = {
            "duplicate id": text + first + "\n",
            "http source": text.replace("https://agris.fao.org/", "http://agris.fao.org/"),
            "tier A without a pack": text.replace(",health,B,", ",health,A,", 1),
            "tier B for a deep pack": text.replace(",agriculture,A,", ",agriculture,B,", 1),
            "empty guideline": text.replace("STROBE; RECORD (routinely collected data)", ""),
            "wrong columns": text.replace(header, header.replace("tier", "level")),
            "status columns missing": text.replace(header, header.replace(",url_status,url_checked", "")),
        }
        for why, variant in bad.items():
            with self.subTest(why), self.assertRaises(SystemExit):
                rosctl.load_disciplines(FW, variant)

    def test_domain_list_flags_unresolved_urls(self):
        code, out = quiet(rosctl.main, ["domain", "list"])
        self.assertEqual(code, 0)
        self.assertIn("epidemiology", out)
        if any(not rosctl.url_resolved(r) for r in rosctl.load_disciplines(FW).values()):
            self.assertIn("[source URL: HTTP", out)


class TestCoverage(ProjectCase):
    def test_registry_discipline_gets_a_weak_pack_and_gate_shows_coverage(self):
        with tempfile.TemporaryDirectory() as d:
            code, out = quiet(rosctl.main, ["init", str(Path(d) / "epi"), "--domain", "epidemiology"])
            self.assertEqual(code, 0, out)
            self.assertIn("Domain coverage: weak", out)
            pack = (Path(d) / "epi/.ros/domain/DOMAIN.md").read_text(encoding="utf-8")
            self.assertIn("Coverage: weak", pack)
            self.assertIn("STROBE", pack)
            self.assertIn(rosctl.WEAK_MARKER, (Path(d) / "epi/.ros/domain/PITFALLS.md").read_text(encoding="utf-8"))
        self.assertIn("Domain coverage: deep", quiet(rosctl.main, ["gate"])[1])
        self.assertIn("Domain coverage: deep", quiet(rosctl.main, ["status"])[1])

    def make_weak(self):
        shutil.rmtree(self.proj / ".ros/domain")
        rosctl.write_weak_pack(rosctl.load_disciplines(FW)["ecology"], self.proj / ".ros/domain")
        state = rosctl.load_state(self.proj)
        state["domain"] = "ecology"
        rosctl.save_state(self.proj, state)
        self.write("refs/refs.bib", "@article{hurlbert1984,\n title={Pseudoreplication},\n doi={10.2307/1942661},\n}\n")

    def blockers(self):
        return " | ".join(rosctl.check_weak_pack(FW, self.proj, rosctl.load_state(self.proj)).blockers)

    def test_weak_pack_blocks_literature_until_filled_from_verified_references(self):
        self.make_weak()
        out = self.blockers()
        for name in rosctl.WEAK_PACK_CHECKED:
            self.assertIn(f".ros/domain/{name} still has '{rosctl.WEAK_MARKER}'", out)
            self.assertIn(f".ros/domain/{name} cites no reference", out)
        lit = rosctl.stage_literature(self.proj, rosctl.load_state(self.proj)).blockers
        self.assertTrue(any(".ros/domain/METHODS.md" in b for b in lit))  # wired into the literature gate
        for name in rosctl.WEAK_PACK_CHECKED:
            self.write(f".ros/domain/{name}", f"# {name}\n\n{PITFALL} [@hurlbert1984]\n")
        self.assertEqual(self.blockers(), "")
        self.write(".ros/domain/PITFALLS.md", f"# P\n\n{PITFALL} See 10.2307/1942661 and @ghost2020.\n")
        out = self.blockers()
        self.assertIn("cites ghost2020, which is not in refs/refs.bib", out)
        self.assertNotIn("1942661", out)  # a DOI that is in refs.bib counts as verified

    def test_deep_and_blank_packs_are_not_checked(self):
        self.assertEqual(self.blockers(), "")
        self.assertEqual(rosctl.domain_coverage(FW, {"domain": "_template"}), "none")
        self.assertEqual(rosctl.domain_coverage(FW, {}), "none")

    def test_domain_init_replaces_only_the_blank_template(self):
        code, out = quiet(rosctl.main, ["domain", "init", "epidemiology"])
        self.assertEqual(code, 2)  # agriculture pack installed by setUp: never overwritten
        self.assertIn("refusing to overwrite", out)
        self.assertEqual((self.proj / ".ros/domain/DOMAIN.md").read_text(encoding="utf-8"), (FW / "domains/agriculture/DOMAIN.md").read_text(encoding="utf-8"))
        shutil.rmtree(self.proj / ".ros/domain")
        shutil.copytree(FW / "domains/_template", self.proj / ".ros/domain")
        self.assertEqual(quiet(rosctl.main, ["domain", "init", "astrology"])[0], 2)
        self.assertEqual(quiet(rosctl.main, ["domain", "init"])[0], 2)
        code, out = quiet(rosctl.main, ["domain", "init", "software-engineering"])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.state()["domain"], "software-engineering")
        self.assertEqual((self.proj / ".ros/domain/PITFALLS.md").read_text(encoding="utf-8"),
                         (FW / "domains/software-engineering/PITFALLS.md").read_text(encoding="utf-8"))
        self.assertIn("Coverage: deep", out)


class TestKnowledge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fw = Path(self.tmp.name)
        for rel in ("domains/_template", "domains/agriculture", "domains/software-engineering"):
            shutil.copytree(FW / rel, self.fw / rel)
        (self.fw / "core").mkdir()
        shutil.copyfile(FW / "core/DISCIPLINES.csv", self.fw / "core/DISCIPLINES.csv")
        shutil.copyfile(FW / "core/CONSTITUTION.md", self.fw / "core/CONSTITUTION.md")
        self.target = "domains/agriculture/PITFALLS.md"
        self.original = (self.fw / self.target).read_bytes()

    def tearDown(self):
        self.tmp.cleanup()

    def propose(self, target=None, text=PITFALL, source="10.2307/1942661", fetch=OK):
        return rosctl.propose_knowledge(self.fw, target or self.target, text, source, fetch=fetch)

    def test_propose_changes_nothing_and_needs_a_resolving_source(self):
        prop = self.propose()
        self.assertEqual((prop["id"], prop["status"]), ("K0001", "proposed"))
        self.assertEqual((self.fw / self.target).read_bytes(), self.original)
        seen = []
        self.propose(fetch=lambda url, h: seen.append(url) or (200, ""))
        self.assertEqual(seen, ["https://doi.org/api/handles/10.2307/1942661"])
        for bad in [dict(fetch=GONE), dict(source="memory"), dict(source="http://x.org"), dict(text="too short")]:
            with self.subTest(bad), self.assertRaises(SystemExit):
                self.propose(**bad)
        self.assertEqual(len(rosctl.list_proposals(self.fw)), 2)  # refused proposals leave no record

    def test_core_rules_and_the_blank_template_cannot_be_targeted(self):
        for target in ("core/CONSTITUTION.md", "bin/rosctl.py", "skills/q1-pipeline/SKILL.md", "domains/_template/METHODS.md",
                       "domains/agriculture/NOTES.md", "domains/nonexistent/METHODS.md", "domains/../core/CONSTITUTION.md"):
            with self.subTest(target), self.assertRaises(SystemExit) as ctx:
                self.propose(target=target)
            self.assertIn("cannot change through a knowledge proposal", str(ctx.exception))

    def test_accept_applies_versions_and_rollback_restores_the_exact_bytes(self):
        kid = self.propose()["id"]
        self.assertEqual(rosctl.accept_knowledge(self.fw, kid), 1)
        text = (self.fw / self.target).read_text(encoding="utf-8")
        self.assertTrue(text.startswith(self.original.decode("utf-8").replace("\r\n", "\n").rstrip()))
        self.assertIn(f"{PITFALL}\n\nSource: 10.2307/1942661 (knowledge K0001)", text)
        self.assertEqual((self.fw / "knowledge/VERSION").read_text(encoding="utf-8"), "1\n")
        self.assertIn("accept K0001", (self.fw / "knowledge/CHANGELOG.md").read_text(encoding="utf-8"))
        with self.assertRaises(SystemExit):
            rosctl.accept_knowledge(self.fw, kid)  # not twice
        self.assertEqual(rosctl.rollback_knowledge(self.fw, kid), 2)
        self.assertEqual((self.fw / self.target).read_bytes(), self.original)
        self.assertIn("rollback K0001", (self.fw / "knowledge/CHANGELOG.md").read_text(encoding="utf-8"))
        self.assertEqual(rosctl.load_proposal(self.fw, kid)["status"], "rolled_back")
        with self.assertRaises(SystemExit):
            rosctl.rollback_knowledge(self.fw, kid)
        with self.assertRaises(SystemExit):  # a rolled-back proposal cannot be re-applied (the bytes match again)
            rosctl.accept_knowledge(self.fw, kid)

    def test_stale_proposals_and_rollbacks_over_later_edits_are_refused(self):
        kid = self.propose()["id"]
        (self.fw / self.target).write_text("edited by hand\n", encoding="utf-8")
        with self.assertRaises(SystemExit) as ctx:
            rosctl.accept_knowledge(self.fw, kid)
        self.assertIn("changed after K0001 was proposed", str(ctx.exception))
        (self.fw / self.target).write_bytes(self.original)
        rosctl.accept_knowledge(self.fw, kid)
        with (self.fw / self.target).open("a", encoding="utf-8") as fh:
            fh.write("later edit\n")
        with self.assertRaises(SystemExit) as ctx:
            rosctl.rollback_knowledge(self.fw, kid)
        self.assertIn("changed after K0001 was accepted", str(ctx.exception))

    def test_registry_rows_are_validated_before_they_can_be_proposed(self):
        row = ("hydrogeology,Hydrogeology,earth-environment,B,no single reporting guideline,GeoRef,"
               "aquifer heterogeneity,https://www.pangaea.de/,,")
        kid = self.propose(target="core/DISCIPLINES.csv", text=row, source="https://www.pangaea.de/")["id"]
        rosctl.accept_knowledge(self.fw, kid)
        self.assertIn("hydrogeology", rosctl.load_disciplines(self.fw))
        with self.assertRaises(SystemExit):  # tier A needs a deep pack
            self.propose(target="core/DISCIPLINES.csv", text=row.replace(",B,", ",A,"), source="https://www.pangaea.de/")
        rosctl.rollback_knowledge(self.fw, kid)
        self.assertNotIn("hydrogeology", rosctl.load_disciplines(self.fw))

    def test_cli_accept_and_rollback_are_human_only(self):
        with mock.patch.object(rosctl, "FRAMEWORK_ROOT", self.fw), \
                mock.patch.object(rosctl.rosrefs, "http_fetch", OK):
            code, out = quiet(rosctl.main, ["knowledge", "propose", "--target", self.target, "--text", PITFALL,
                                            "--source", "10.2307/1942661"])
            self.assertEqual(code, 0, out)
            self.assertIn("Nothing changed yet", out)
            for action in ("accept", "rollback"):
                code, out = quiet(rosctl.main, ["knowledge", action, "K0001"])  # tests run without a terminal
                self.assertEqual(code, 3, out)
                self.assertIn("REFUSED", out)
            self.assertEqual((self.fw / self.target).read_bytes(), self.original)
            self.assertIn("K0001  proposed", quiet(rosctl.main, ["knowledge", "list"])[1])
            home = tempfile.TemporaryDirectory()
            self.addCleanup(home.cleanup)
            test_owner(self, home.name)
            with mock.patch.object(rosctl, "approval_refusal", return_value=""), \
                    mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": home.name}):
                code, out = quiet(rosctl.main, ["knowledge", "accept", "K0001"])
            self.assertEqual(code, 0, out)
            self.assertIn("knowledge version 1", out)


class TestLessons(ProjectCase):
    def test_lessons_need_checkable_evidence(self):
        self.write("results/metrics.json", "{}")
        self.write("refs/refs.bib", "@article{hurlbert1984,\n title={P},\n doi={10.2307/1942661},\n}\n")
        lesson = "random CV overstated skill by a third"
        for evidence in ("results/metrics.json", "@hurlbert1984", "10.2307/1942661"):
            code, out = quiet(rosctl.main, ["lesson", lesson, "--evidence", evidence])
            self.assertEqual(code, 0, out)
        rows = rosctl.read_csv(self.proj / "ledgers/LESSONS.csv")
        self.assertEqual([r["id"] for r in rows], ["L1", "L2", "L3"])
        outside = Path(self.tmp.name) / "outside.txt"
        outside.write_text("x", encoding="utf-8")
        for evidence in ("results/missing.json", "@ghost2020", "10.9999/none", "../outside.txt", str(outside)):
            with self.subTest(evidence):
                self.assertEqual(quiet(rosctl.main, ["lesson", lesson, "--evidence", evidence])[0], 2)
        self.assertEqual(quiet(rosctl.main, ["lesson", "too short", "--evidence", "results/metrics.json"])[0], 2)
        self.assertEqual(len(rosctl.read_csv(self.proj / "ledgers/LESSONS.csv")), 3)


if __name__ == "__main__":
    unittest.main()
