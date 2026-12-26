"""P1b: stage input fingerprints, requirement change impact (C83), the hash-chained stage manifest and `rosctl verify`
(C82), and the saved BLOCKED/resume state. A finished project is changed one way at a time; only the affected stages
and every later one may be reset, and the evidence trail must show it."""

from __future__ import annotations

import csv
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_e2e import EXAMPLE, TestEndToEnd, quiet, rosctl  # noqa: E402

EARLY = ["intake", "understanding", "literature", "protocol", "data", "analysis", "recompute", "figures"]


class TestChangeImpact(TestEndToEnd):
    def setUp(self):
        super().setUp()
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))
        self.assert_gate("intake")
        self.s_understanding(); self.approve("understanding")
        self.s1_literature(); self.approve("literature")
        self.s2_protocol(); self.approve("protocol")
        self.s3_data(); self.assert_gate("data")
        self.s4_analysis(); self.assert_gate("analysis")
        self.s5_recompute(); self.assert_gate("recompute")
        self.s6_figures(); self.assert_gate("figures")
        self.s7_manuscript(); self.assert_gate("manuscript")
        self.s8_review(); self.approve("review")
        self.s10_declaration(); quiet(rosctl.main, ["human-review", "analyse"]); self.approve("human_review")
        self.s9_submission(); self.approve("submission")

    def test_full_pipeline_s0_to_s10_then_fault_injection(self):
        """Inherited e2e test; already covered by test_e2e."""

    def state(self):
        return rosctl.load_state(self.proj)

    def change(self, *args):
        return quiet(rosctl.main, ["change", *args])

    def test_journal_change_resets_only_the_manuscript_onwards(self):
        """The plan's acceptance case: switching the journal must not throw away the literature, protocol or data work."""
        profile = self.proj / "submission/JOURNAL_PROFILE.md"
        profile.write_text(profile.read_text(encoding="utf-8") + "\nNote: guide re-read for the new target journal.\n", encoding="utf-8")
        code, out = self.gate("submission")
        self.assertEqual(code, 1)
        self.assertIn("review approval is stale", out)
        self.assertIn("submission/JOURNAL_PROFILE.md", out)
        self.assertIn("STALE", quiet(rosctl.main, ["status"])[1])

        code, out = self.change("--reason", "target journal switched after desk rejection")
        self.assertEqual(code, 0, out)
        self.assertIn("Redo from: manuscript", out)
        state = self.state()
        self.assertEqual(sorted(state["passed"], key=rosctl.STAGES.index), EARLY)
        self.assertEqual(sorted(state["approvals"]), ["literature", "protocol", "understanding"])
        self.assertIn("protocol_hash", state)
        with (self.proj / rosctl.CHANGE_LOG).open(encoding="utf-8") as fh:
            row = list(csv.DictReader(fh))[-1]
        self.assertEqual(row["changed"], "submission/JOURNAL_PROFILE.md")
        self.assertEqual(row["approvals_reset"], "review;human_review;submission")
        self.assertEqual(quiet(rosctl.main, ["verify"])[0], 0)

        self.assert_gate("manuscript")
        self.approve("review")  # the owner judges the paper again; nothing earlier had to be redone

    def test_data_change_is_detected_without_naming_the_file_and_keeps_the_protocol(self):
        old = {"analysis/a.py": "1"}  # a later stage may add a file; an edited or removed one voids the pass
        self.assertEqual(rosctl.pass_changes(old, {**old, "analysis/figures.py": "2"}), [])
        self.assertEqual(rosctl.pass_changes(old, {"analysis/a.py": "2"}), ["analysis/a.py"])
        card = self.proj / "data/DATA_CARD.md"
        card.write_text(card.read_text(encoding="utf-8") + "\nA second field season was added after review.\n", encoding="utf-8")
        code, out = self.change("--reason", "new field season added to the data")
        self.assertEqual(code, 0, out)
        self.assertIn("data/DATA_CARD.md", out)
        state = self.state()
        self.assertEqual(sorted(state["passed"], key=rosctl.STAGES.index), EARLY[:4])
        self.assertEqual(sorted(state["approvals"]), ["literature", "protocol", "understanding"])

    def test_proposal_change_resets_the_protocol_approval_but_not_its_freeze(self):
        frozen = self.state()["protocol_hash"]
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8") + "\nThe owner narrowed the research question.\n")
        code, out = self.change("PROPOSAL.md", "--reason", "research question narrowed by supervisor")
        self.assertEqual(code, 0, out)
        self.assertIn("stays frozen", out)
        state = self.state()
        self.assertEqual(state["passed"], {})
        self.assertEqual(state["approvals"], {})
        self.assertEqual(state["protocol_hash"], frozen)
        proto = self.proj / "protocol/PROTOCOL.md"
        proto.write_text(proto.read_text(encoding="utf-8").replace("p below alpha", "p below 0.10"), encoding="utf-8")
        code, out = self.gate("protocol")
        self.assertEqual(code, 1)
        self.assertIn("changed after freeze", out)  # a requirement change is not a way to rewrite the pre-registration

    def test_deviations_and_bytecode_do_not_make_approvals_stale(self):
        proto = self.proj / "protocol/PROTOCOL.md"
        self.assertIn("## 11. Deviations", proto.read_text(encoding="utf-8"))
        proto.write_text(proto.read_text(encoding="utf-8") + "\nD1: one plot was excluded for a sensor fault.\n", encoding="utf-8")
        self.write("analysis/tests/__pycache__/test_x.cpython-314.pyc", "bytecode")
        self.write("results/.DS_Store", "finder")
        self.assertEqual(quiet(rosctl.main, ["status"])[1].count("STALE"), 0)
        self.assert_gate("submission")

    def test_any_manifest_edit_breaks_verify_and_every_gate(self):
        path = self.proj / rosctl.MANIFEST
        lines = path.read_text(encoding="utf-8").splitlines()
        entry = json.loads(lines[1])
        entry["by"] = "someone-else"  # one field changed, hash left as it was
        lines[1] = json.dumps(entry, sort_keys=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        code, out = quiet(rosctl.main, ["verify"])
        self.assertEqual(code, 1)
        self.assertIn("line 2 breaks the hash chain", out)
        self.assertRegex(self.gate("intake")[1], r"breaks the hash chain .*restore it from git \(`rosctl verify`")
        self.assertEqual(self.change("--reason", "anything at all here")[0], 1)
        self.assertEqual(self.gate("intake")[0], 1)
        path.write_text("\n".join(path.read_text(encoding="utf-8").splitlines()[:1] + ["{not json"]) + "\n", encoding="utf-8")  # a truncated write
        code, out = quiet(rosctl.main, ["verify"])
        self.assertEqual(code, 1)
        self.assertIn("line 2 is not valid JSON", out)

    def test_manifest_records_rules_playbook_inputs_and_every_event(self):
        entries, problems = rosctl.read_manifest(self.proj)
        self.assertEqual(problems, [])
        approvals = [e["stage"] for e in entries if e["event"] == "approve"]
        self.assertEqual(approvals, ["understanding", "literature", "protocol", "review", "human_review", "submission"])
        review = next(e for e in entries if e["event"] == "approve" and e["stage"] == "review")
        self.assertIn("data/DATA_CARD.md", review["inputs"])  # the owner judged the whole paper, data included
        self.assertNotIn("PROPOSAL.md", review["inputs"])  # earlier stages are covered by their own approvals
        self.assertTrue(review["playbook"] and review["run_log"])
        self.assertIn("AGENTS.md", review["rules"])


class TestChangeAndBlocked(TestEndToEnd):
    def test_full_pipeline_s0_to_s10_then_fault_injection(self):
        """Inherited e2e test; already covered by test_e2e."""

    def test_change_refuses_vague_reasons_and_reports_unread_paths(self):
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))
        self.assert_gate("intake")
        self.assertEqual(quiet(rosctl.main, ["change", "--reason", "fix"])[0], 2)
        code, out = quiet(rosctl.main, ["change", "--reason", "nothing really changed here"])
        self.assertEqual((code, "nothing to reset" in out), (0, True))
        code, out = quiet(rosctl.main, ["change", "notes/todo.txt", "--reason", "edited my own notes"])
        self.assertIn("notes/todo.txt is read by no stage", out)
        with self.assertRaises(SystemExit):
            quiet(rosctl.main, ["change", "/etc/hosts", "--reason", "outside the project tree"])
        self.assertIn("intake", rosctl.load_state(self.proj)["passed"])

    def test_failed_gate_saves_blocked_state_and_resume_note(self):
        self.assertEqual(self.gate("intake")[0], 1)
        self.assertEqual(rosctl.load_state(self.proj)["blocked"]["stage"], "intake")
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))
        self.assert_gate("intake")
        self.assertNotIn("blocked", rosctl.load_state(self.proj))
        self.s_understanding()
        code, _ = self.gate("understanding")  # checks pass, owner approval pending: that is not a block
        self.assertEqual(code, 1)
        self.assertNotIn("blocked", rosctl.load_state(self.proj))
        (self.proj / "understanding/UNDERSTANDING.md").unlink()
        self.assertEqual(self.gate("understanding")[0], 1)
        blocked = rosctl.load_state(self.proj)["blocked"]
        self.assertEqual(blocked["stage"], "understanding")
        self.assertTrue(any("UNDERSTANDING.md" in b for b in blocked["blockers"]))
        out = quiet(rosctl.main, ["status"])[1]
        self.assertIn("BLOCKED at understanding", out)
        self.assertIn("Resume: fix these, then `rosctl gate understanding`", out)
        self.s_understanding(); self.approve("understanding")
        self.assertNotIn("blocked", rosctl.load_state(self.proj))


class TestRegistryInputs(unittest.TestCase):
    def test_every_stage_declares_inputs_and_paths_map_to_the_right_stage(self):
        self.assertTrue(all(rosctl.STAGE_INPUTS[s] for s in rosctl.STAGES))
        self.assertEqual(rosctl.stages_reading("submission/JOURNAL_PROFILE.md"), ["manuscript"])
        self.assertEqual(rosctl.stages_reading("data/raw/d1/sub/plots.csv"), ["data"])
        self.assertEqual(rosctl.stages_reading("README.md"), [])
        self.assertEqual(rosctl.approval_window("understanding"), ["intake", "understanding"])
        self.assertEqual(rosctl.approval_window("review"),
                         ["data", "analysis", "recompute", "figures", "manuscript", "review"])


if __name__ == "__main__":
    unittest.main()
