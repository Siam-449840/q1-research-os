"""P6: human review packets (C97), project checklist overrides (C95) and the clarification protocol for ambiguous
reviewer comments (C96). The owner decides with the evidence and open risks in front of them; a checklist item can be
added by anyone but removed only by the owner with a logged reason; an ambiguous comment is never answered on a guess."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

REASON = "this project has no field experiment, so plot replication and blocking cannot apply here"
ITEM = "I checked the sensor calibration certificates for every logger myself"
HUMAN = mock.patch.object(rosctl, "approval_refusal", return_value="")


def blockers(rep):
    return " | ".join(rep.blockers)


class TestChecklistOverrides(ProjectCase):
    def test_add_is_open_to_agents_and_lands_on_the_checklist(self):
        state = rosctl.load_state(self.proj)
        rosctl.record_approval(self.proj, state, "literature", "t", checklist=rosctl.human_controls(self.proj, "literature"))
        code, out = quiet(rosctl.main, ["checklist", "add", "literature", "--text", ITEM])
        self.assertEqual(code, 0, out)
        self.assertEqual(rosctl.effective_checklist(self.proj, "literature")[-1], ("P01", ITEM))
        self.assertNotIn("P01", rosctl.human_controls(self.proj, "protocol"))
        entries, _ = rosctl.read_manifest(self.proj)
        self.assertEqual(entries[-1]["event"], "checklist-add")
        # an approval given before the item existed no longer covers the stage
        self.assertIn("predates the current human checklist (missing ['P01'])",
                      blockers(rosctl.run_stage_checks(self.proj, state, "protocol")))

    def test_removal_needs_a_reason_and_the_owner(self):
        for argv in (["checklist", "remove", "H07"], ["checklist", "remove", "H07", "--reason", "not relevant"]):
            code, out = quiet(rosctl.main, argv)
            self.assertEqual(code, 2, out)
            self.assertIn("REFUSED", out)
        code, out = quiet(rosctl.main, ["checklist", "remove", "H07", "--reason", REASON])  # tests have no terminal
        self.assertEqual(code, 3, out)
        self.assertIn("H07", rosctl.human_controls(self.proj, "protocol"))
        self.assertFalse((self.proj / rosctl.OVERRIDES).exists())
        with HUMAN:
            code, out = quiet(rosctl.main, ["checklist", "remove", "H07", "--reason", REASON])
        self.assertEqual(code, 0, out)
        self.assertNotIn("H07", rosctl.human_controls(self.proj, "protocol"))
        self.assertIn("H06", rosctl.human_controls(self.proj, "protocol"))
        self.assertIn(f'REMOVE H07 (protocol): reason: "{REASON}"', " ".join(rosctl.override_lines(self.proj)))
        self.assertIn("REMOVE H07", quiet(rosctl.main, ["status"])[1])
        self.assertEqual(rosctl.check_checklist_overrides(self.proj).blockers, [])

    def test_hand_edited_override_changes_nothing_and_blocks(self):
        header = ",".join(rosctl.OVERRIDE_HEADER)
        self.write(rosctl.OVERRIDES, f"{header}\n2026-01-01T00:00:00Z,me,remove,protocol,H07,,{REASON},{'0' * 64}\n")
        self.assertIn("H07", rosctl.human_controls(self.proj, "protocol"))
        msg = blockers(rosctl.run_stage_checks(self.proj, rosctl.load_state(self.proj), "intake"))
        self.assertIn("has no matching ledgers/STAGE_MANIFEST.jsonl entry", msg)
        self.assertIn("INVALID", " ".join(rosctl.override_lines(self.proj)))
        code, out = quiet(rosctl.main, ["checklist", "add", "review", "--text", ITEM])  # refuses to build on a bad file
        self.assertEqual(code, 2, out)

    def test_editing_a_logged_reason_restores_the_item(self):
        with HUMAN:
            quiet(rosctl.main, ["checklist", "remove", "H07", "--reason", REASON])
        path = self.proj / rosctl.OVERRIDES
        good = path.read_text(encoding="utf-8")
        manifest = rosctl.read_csv(path)[0]["manifest"]
        for tampered in (good.replace(REASON, REASON + " and also everything else"),  # reason no longer matches
                         good.replace(manifest, "f" * 64)):  # row no longer points at its manifest entry
            path.write_text(tampered, encoding="utf-8")
            self.assertIn("H07", rosctl.human_controls(self.proj, "protocol"))
            self.assertIn("H07", blockers(rosctl.check_checklist_overrides(self.proj)))

    def test_a_forged_manifest_entry_still_needs_a_real_reason(self):
        short = "not needed"
        h = rosctl.append_manifest(self.proj, "checklist-remove", "protocol", item_id="H07", text="", reason=short)
        self.write(rosctl.OVERRIDES, ",".join(rosctl.OVERRIDE_HEADER) + f"\nt,me,remove,protocol,H07,,{short},{h}\n")
        self.assertIn("H07", rosctl.human_controls(self.proj, "protocol"))
        self.assertIn("needs a reason", blockers(rosctl.check_checklist_overrides(self.proj)))

    def test_unknown_items_wrong_stages_and_vague_items_are_refused(self):
        for argv in (["checklist", "remove", "H99", "--reason", REASON], ["checklist", "add", "data", "--text", ITEM],
                     ["checklist", "add", "review", "--text", "check it"], ["checklist", "add"]):
            code, out = quiet(rosctl.main, argv)
            self.assertEqual(code, 2, f"{argv}: {out}")
        self.assertFalse((self.proj / rosctl.OVERRIDES).exists())


class TestPackets(ProjectCase):
    def test_packet_for_every_approval_stage_has_every_section_in_both_languages(self):
        for stage in ("understanding", "literature", "protocol", "review", "submission"):
            code, out = quiet(rosctl.main, ["packet", stage])
            self.assertEqual(code, 1, out)  # a fresh project fails its gates; the packet says so
            text = (self.proj / f"review/PACKET_{stage}.md").read_text(encoding="utf-8")
            for heading in ("## 1. The decision", "## 2. Evidence", "## 3. Risks", "## 4. Questions",
                            "## 5. Checklist you will confirm", "## 6. Checklist overrides"):
                self.assertIn(heading, text, stage)
            self.assertIn(rosctl.DECISION[stage][1], text)
            self.assertIn("FAIL: not ready for approval", text)
            self.assertIn("- BLOCKER:", text)
            self.assertEqual(text.count("   - Answer / উত্তর:"), len(rosctl.QUESTIONS[stage]))
            for cid in rosctl.human_controls(self.proj, stage):
                self.assertIn(f"- [{cid}]", text)
        code, out = quiet(rosctl.main, ["packet", "data"])
        self.assertEqual(code, 2, out)

    def test_approval_needs_a_current_packet(self):
        self.assertIn("missing", rosctl.packet_refusal(self.proj, "understanding"))
        rosctl.write_packet(self.proj, rosctl.load_state(self.proj), "understanding")
        self.assertEqual(rosctl.packet_refusal(self.proj, "understanding"), "")
        self.write("understanding/UNDERSTANDING.md", "# Changed after the packet was written\n")
        self.assertIn("out of date", rosctl.packet_refusal(self.proj, "understanding"))
        rosctl.write_packet(self.proj, rosctl.load_state(self.proj), "understanding")
        with HUMAN:  # an override of another stage is listed in this packet too
            quiet(rosctl.main, ["checklist", "remove", "H07", "--reason", REASON])
        self.assertIn("out of date", rosctl.packet_refusal(self.proj, "understanding"))
        rosctl.write_packet(self.proj, rosctl.load_state(self.proj), "understanding")
        controls = self.proj / ".ros/core/CONTROLS.csv"  # a framework update that adds a core item
        controls.write_text(controls.read_text(encoding="utf-8") + "H99,human,understanding,rosctl approve understanding,"
                            "I checked a new thing myself,test_approval_needs_a_current_packet\n", encoding="utf-8")
        self.assertIn("out of date", rosctl.packet_refusal(self.proj, "understanding"))

    def test_approve_stops_before_the_checklist_without_a_packet(self):
        with HUMAN, mock.patch.object(rosctl, "run_stage_checks", return_value=rosctl.Report("ok")), \
                mock.patch("builtins.input", return_value="no") as asked:
            code, out = quiet(rosctl.main, ["approve", "understanding"])
            self.assertEqual(code, 1, out)
            self.assertIn("Cannot approve: review/PACKET_understanding.md is missing", out)
            asked.assert_not_called()
            rosctl.write_packet(self.proj, rosctl.load_state(self.proj), "understanding")
            code, out = quiet(rosctl.main, ["approve", "understanding"])
            self.assertEqual(code, 1, out)
            self.assertIn("not confirmed", out)  # reached the checklist
        self.assertNotIn("understanding", rosctl.load_state(self.proj).get("approvals", {}))

    def test_approve_confirms_project_items_and_records_them(self):
        quiet(rosctl.main, ["checklist", "add", "understanding", "--text", ITEM])
        rosctl.write_packet(self.proj, rosctl.load_state(self.proj), "understanding")
        prompts = []

        def owner(prompt):
            prompts.append(prompt)
            return "I APPROVE understanding" if "Type exactly" in prompt else "yes"
        with HUMAN, mock.patch.object(rosctl, "run_stage_checks", return_value=rosctl.Report("ok")), \
                mock.patch("builtins.input", side_effect=owner):
            code, out = quiet(rosctl.main, ["approve", "understanding"])
        self.assertEqual(code, 0, out)
        self.assertTrue(any(ITEM in p for p in prompts))
        self.assertEqual(rosctl.load_state(self.proj)["approvals"]["understanding"]["checklist"], ["H29", "P01"])

    def test_packet_shows_open_gaps_open_issues_and_overrides(self):
        self.write("review/GAP_HUNT_literature.md", "## Confounder\n- Site soil type may drive both [HYPOTHESIS]\n")
        self.write("review/ISSUES.csv", "issue_id,reviewer,severity,location,issue,action,status,resolution_note\n"
                   "I1,stats,minor,Table 2,Confidence intervals missing,add CIs,open,\n"
                   "I2,stats,major,Methods,Split leaks sites,fixed,resolved,done\n")
        with HUMAN:
            quiet(rosctl.main, ["checklist", "remove", "H07", "--reason", REASON])
        rosctl.write_packet(self.proj, rosctl.load_state(self.proj), "literature")
        lit = (self.proj / "review/PACKET_literature.md").read_text(encoding="utf-8")
        self.assertIn("Open gap (review/GAP_HUNT_literature.md): - Site soil type may drive both [HYPOTHESIS]", lit)
        self.assertIn("REMOVE H07 (protocol)", lit)
        rosctl.write_packet(self.proj, rosctl.load_state(self.proj), "review")
        rev = (self.proj / "review/PACKET_review.md").read_text(encoding="utf-8")
        self.assertIn("Issue I1 (minor, open): Confidence intervals missing", rev)
        self.assertNotIn("Issue I2", rev)


GOOD = """**Comment R2.1:** The discussion should be improved.
**Clarification:** ambiguous
- Reading A: shorten the discussion
- Reading B: compare with the regional trials
- Decision: owner chose Reading B
**Response:** We compared our estimates with the regional trials.
"""


class TestClarification(ProjectCase):
    def test_ambiguous_comments_need_readings_and_a_decision(self):
        self.assertEqual(rosctl.clarification_problems(GOOD), [])
        asked = GOOD.replace("owner chose Reading B", "asked the editor: does the reviewer want a shorter discussion?")
        self.assertEqual(rosctl.clarification_problems(asked), [])
        self.assertEqual(rosctl.clarification_problems(GOOD.replace("**Clarification:** ambiguous\n", "")
                                                       .replace("- Decision: owner chose Reading B\n", "")), [])
        bad = {
            "one reading": GOOD.replace("- Reading A: shorten the discussion\n", ""),
            "no decision": GOOD.replace("- Decision: owner chose Reading B\n", ""),
            "unlisted choice": GOOD.replace("owner chose Reading B", "owner chose Reading C"),
            "guess": GOOD.replace("owner chose Reading B", "we think B"),
            "vague question": GOOD.replace("owner chose Reading B", "asked the editor: which?"),
        }
        for name, text in bad.items():
            problems = rosctl.clarification_problems(text)
            self.assertEqual(len(problems), 1, f"{name}: {problems}")
            self.assertIn("comment R2.1", problems[0])

    def test_revision_gate_blocks_an_unresolved_clarification(self):
        self.write("review/RESPONSE_TO_REVIEWERS.md", "We thank the reviewers. " * 20 + "\n\n"
                   + GOOD.replace("- Decision: owner chose Reading B\n", ""))
        rep = rosctl.stage_revision(self.proj, rosctl.load_state(self.proj))
        self.assertIn("clarification for comment R2.1", blockers(rep))
        self.assertIn("[C96]", blockers(rep))


if __name__ == "__main__":
    unittest.main()
