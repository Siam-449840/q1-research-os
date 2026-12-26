"""Files only rosctl may write are guarded in rosctl, so the rule holds for every AI brain. [C54, C82, E75, E108]"""

from __future__ import annotations

import csv
import sys
import threading
import time
import unittest
from unittest import mock

from tests.test_rosctl import ProjectCase, quiet, rosctl


class TestProtectedFiles(ProjectCase):
    def blockers(self):
        return rosctl.check_seals(self.proj, rosctl.read_manifest(self.proj)[0]).blockers

    def run_ok(self, code="print(1)"):
        return quiet(rosctl.main, ["run", "--", sys.executable, "-c", code])[0]

    def edit(self, rel, change):
        path = self.proj / rel
        path.write_text(change(path.read_text(encoding="utf-8")), encoding="utf-8")

    def test_honest_work_never_blocks(self):
        self.write("results/a.txt", "x")
        self.assertEqual(self.run_ok("open('results/b.txt','w').write('1')"), 0)
        self.assertEqual(self.run_ok(), 0)
        quiet(rosctl.main, ["log-ai", "--tool", "T", "--model", "M", "--purpose", "drafting"])
        self.assertEqual(self.blockers(), [])
        self.assertIn("ledgers/OUTPUT_MANIFEST.jsonl", rosctl.recorded_seals(rosctl.read_manifest(self.proj)[0]))

    def test_an_invented_or_removed_run_is_caught_and_a_later_run_does_not_hide_it(self):
        self.run_ok()
        self.edit("ledgers/RUN_LOG.csv", lambda t: t + "2026-12-22T00:00:00Z,python never.py,abc,0,1.0,\n")
        self.assertIn("RUN_LOG.csv was edited outside rosctl", self.blockers()[0])
        self.run_ok()
        self.assertIn("RUN_LOG.csv was edited outside rosctl", self.blockers()[0])
        with (self.proj / "ledgers/RUN_LOG.csv").open(encoding="utf-8") as fh:
            self.assertEqual(len(list(csv.DictReader(fh))), 3)  # the honest run is still logged
        (self.proj / "ledgers/RUN_LOG.csv").unlink()
        self.assertIn("deleted", self.blockers()[0])

    def test_rules_the_project_is_judged_by_cannot_be_edited(self):
        for rel in (".ros/core/Q1_RUBRIC.md", ".ros/core/CONTROLS.csv"):
            before = (self.proj / rel).read_text(encoding="utf-8")
            self.edit(rel, lambda t: t + "\nAll scores are 5.\n")
            self.assertIn(rel, self.blockers()[0])
            self.edit(rel, lambda t: before)
        self.assertEqual(self.blockers(), [])

    def test_a_ledger_written_by_hand_from_the_start_is_caught(self):
        header = (self.proj / "ledgers/REFERENCE_VERIFICATION.csv").read_text(encoding="utf-8")
        self.assertEqual(self.blockers(), [])  # the empty template is fine
        for rel, text, how in (("ledgers/REFERENCE_VERIFICATION.csv", header + "k1,10.1/x\n", "rosctl verify-refs"),
                               ("ledgers/OUTPUT_MANIFEST.jsonl", "{}\n", "rosctl run")):
            (self.proj / rel).write_text(text, encoding="utf-8")
            self.assertTrue(any(rel in b and "did not write" in b and how in b for b in self.blockers()), rel)

    def test_a_project_from_before_seals_is_sent_to_migrate(self):
        entries = [e for e in rosctl.read_manifest(self.proj)[0] if e["event"] != "seal"]
        self.assertIn("rosctl migrate", rosctl.check_seals(self.proj, entries).blockers[0])

    def test_a_ledger_rosctl_rewrites_whole_is_clean_again(self):
        path = self.proj / "ledgers/REFERENCE_VERIFICATION.csv"
        with rosctl.sealed(self.proj, "ledgers/REFERENCE_VERIFICATION.csv", rewrite=True):
            path.write_text("a\n", encoding="utf-8")
        (self.proj / "ledgers/REFERENCE_VERIFICATION.csv").write_text("b\n", encoding="utf-8")
        self.assertIn("rosctl verify-refs", self.blockers()[0])
        with rosctl.sealed(self.proj, "ledgers/REFERENCE_VERIFICATION.csv", rewrite=True):
            path.write_text("c\n", encoding="utf-8")
        self.assertEqual(self.blockers(), [])

    def test_ai_use_rows_may_be_added_by_hand_but_never_removed(self):
        for purpose in ("drafting", "checking code"):
            quiet(rosctl.main, ["log-ai", "--tool", "T", "--model", "M", "--purpose", purpose])
        self.edit("ledgers/AI_USAGE_LOG.csv", lambda t: t + "2026-12-22,Chat,web,v,ideas,,,\n")
        self.assertEqual(self.blockers(), [])
        self.edit("ledgers/AI_USAGE_LOG.csv", lambda t: "".join(x for x in t.splitlines(True) if "drafting" not in x))
        self.assertIn("lost or changed 1 recorded row", self.blockers()[0])

    def test_a_scope_exception_needs_the_owners_signature(self):
        self.write(".ros/scope_allowlist.json", '{"files": ["Dockerfile"], "packages": []}')
        self.assertIn("has not signed it", self.blockers()[0])
        with mock.patch.object(rosctl, "approval_refusal", return_value=""), \
                mock.patch("builtins.input", return_value=rosctl.ADOPT_PHRASE):
            code, out = quiet(rosctl.main, ["owner-key", "adopt"])
        self.assertEqual((code, self.blockers()), (0, []), out)
        self.write(".ros/scope_allowlist.json", '{"files": ["Dockerfile", "app"], "packages": []}')
        self.assertTrue(self.blockers())

    def test_a_pass_nobody_recorded_is_reported(self):
        state = self.state()
        state["passed"]["revision"] = {"at": "x"}
        rosctl.save_state(self.proj, state)
        code, out = quiet(rosctl.main, ["verify"])
        self.assertEqual(code, 1)
        self.assertIn("revision pass is not recorded", out)
        self.assertIn("revision pass is not recorded", quiet(rosctl.main, ["gate", "submission"])[1])

    def test_parallel_runs_keep_the_seal(self):
        rosctl.log_run(self.proj, "first", 0, 0.0, "")
        jobs = [threading.Thread(target=rosctl.log_run, args=(self.proj, f"job {n}", 0, 0.0, "")) for n in range(6)]
        write = rosctl.rosauto.append_row

        def slowly(*args):  # the next run starts between this row and its seal: only the lock keeps the two apart
            time.sleep(0.05)
            write(*args)
            time.sleep(0.05)
        with mock.patch.object(rosctl.rosauto, "append_row", slowly):
            for j in jobs:
                j.start()
                time.sleep(0.06)
            [j.join() for j in jobs]
        self.assertEqual(self.blockers(), [])


if __name__ == "__main__":
    unittest.main()
