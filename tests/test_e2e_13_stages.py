"""v4.1.1: all 13 stages end to end, through the CLI and the Studio HTTP API, with the researcher editing the manuscript
in human_review and again in revision (showstoppers 1, 2 and 5). Each test fails on 4e1b222."""
import contextlib
import json
import re
import sys
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_e2e as e2e  # noqa: E402
from test_rosctl import quiet, rosctl  # noqa: E402

import rosstages  # noqa: E402

HR_EDIT = "We add one clarifying sentence about site coverage here."
REV_EDIT = "Revised after peer review: one more limitation sentence."
LETTER = ("Dear author, major revision. Reviewer 1 asks for one more limitation in the Discussion and clearer "
          "uncertainty reporting in the results section.\n")


class TestThirteenStages(e2e.TestEndToEnd):
    test_full_pipeline_s0_to_s10_then_fault_injection = None  # runs in test_e2e; here only the 13-stage paths

    # ------------------------------------------------------------------ helpers
    def studio(self):
        server = rosctl.rosapps.AppServer(0, "studio", rosctl.studio_routes(self.proj), token="t0k")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def api(self, base, path, body=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(base + path, data=data, headers={"X-Ros-Token": "t0k", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            self.assertEqual(r.status, 200, path)
            return json.loads(r.read().decode("utf-8"))

    def edit_discussion(self, sentence):
        m = self.proj / "manuscript/manuscript.md"
        m.write_text(m.read_text(encoding="utf-8").replace("## 4. Discussion", f"## 4. Discussion\n\n{sentence}\n", 1),
                     encoding="utf-8")

    def rerender(self):
        rosctl.write_render_report(self.proj, self.proj / "submission/out/manuscript.pdf",
                                   [{"page": 1, "ink": 0.05, "issues": []}],
                                   (self.proj / "manuscript/manuscript.md").read_text(encoding="utf-8"))

    def through_manuscript(self):
        self.write("PROPOSAL.md", e2e.EXAMPLE.read_text(encoding="utf-8"))
        self.assert_gate("intake")
        self.s_understanding(); self.approve("understanding")
        self.s1_literature(); self.approve("literature")
        self.s2_protocol(); self.approve("protocol")
        self.s3_data(); self.assert_gate("data")
        self.s4_analysis(); self.assert_gate("analysis")
        self.s5_recompute(); self.assert_gate("recompute")
        self.s6_figures(); self.assert_gate("figures")
        self.s7_manuscript(); self.assert_gate("manuscript")

    def through_review(self):
        self.through_manuscript()
        self.s8_review(); self.approve("review")

    def no_manifests(self):
        return sorted(p.name for p in (self.proj / ".ros/context").glob("*_manifest.json"))

    # ------------------------------------------------------------------ the 13 stages
    def test_all_13_stages_with_human_review_and_revision_edits_cli_and_http(self):
        base = self.studio()
        self.through_review()
        # Showstopper 5: browsing every stage in the Studio Assistants tab never arms the C128 reading gate
        before = self.no_manifests()
        for st in rosctl.STAGES:
            task = self.api(base, "/api/agents/task", {"stage": st})
            self.assertIn(st.replace("_", " ") if st == "human_review" else st, task["prompt"].lower().replace("_", " "))
        self.assertEqual(self.no_manifests(), before)

        # Showstopper 1: the researcher edits the manuscript in human_review; the review approval stays valid
        self.s10_declaration()
        self.edit_discussion(HR_EDIT)
        self.assertEqual(quiet(rosctl.main, ["human-review", "analyse"])[0], 0)
        code, out = self.gate("human_review")
        self.assertNotIn("review approval is stale", out)
        self.assertIn("checks pass; waiting for owner: `rosctl approve human_review`", out)  # the only blocker
        self.approve("human_review")
        self.s9_submission(); self.approve("submission")

        # Showstopper 2: revision edits after submission: no freeze, no stale approvals, only a fresh render needed
        self.edit_discussion(REV_EDIT)
        self.assertIn("moved", quiet(rosctl.main, ["provenance", "--apply"])[1])  # the evidence follows its sentence
        self.write("review/DECISION_LETTER.md", LETTER)
        self.write("review/RESPONSE_TO_REVIEWERS.md", "**Comment R1.1:** add a limitation\n**Response:** Added; see "
                   f"Discussion.\n**Change:** Discussion now states \"{REV_EDIT}\"\n\n" + e2e.PROSE * 3)
        code, out = self.gate("revision")
        self.assertEqual(code, 1)
        self.assertIn("run `rosctl export-docx` then `rosctl render` again [C94]", out)
        self.assertNotIn("approval is stale", out)
        self.assertNotIn("human-review", out.split("== gate revision")[1].split("[warning]")[0].lower()
                         .replace("human-review analyse", ""))
        self.rerender()
        self.approve("revision")
        self.assert_gate("revision")
        code, out = quiet(rosctl.main, ["status"])
        self.assertIn("Current stage: DONE", out)

        # the Studio HTTP API sees the same finished project
        ov = self.api(base, "/api/overview?fresh=1")
        self.assertEqual(ov["current"], "DONE")
        self.assertEqual([s["id"] for s in ov["stages"]], list(rosctl.STAGES))
        self.assertFalse([s["id"] for s in ov["stages"] if s["stale"]])

    # ------------------------------------------------------------------ what must still block
    def test_data_edit_in_human_review_still_makes_review_stale(self):
        self.through_review()
        script = next((self.proj / "analysis").glob("*.py"))
        script.write_text(script.read_text(encoding="utf-8") + "\n# changed after review\n", encoding="utf-8")
        quiet(rosctl.main, ["human-review", "analyse"])
        code, out = self.gate("human_review")
        self.assertEqual(code, 1)
        self.assertIn("review approval is stale", out)
        self.assertIn(script.relative_to(self.proj).as_posix(), out)

    def test_a_new_abstract_needs_a_new_cold_reader_but_not_a_new_review_approval(self):
        self.through_review()
        self.s10_declaration()
        ms = self.proj / "manuscript/manuscript.md"
        ms.write_text(ms.read_text(encoding="utf-8").replace("How far does random", "By how much does random"), encoding="utf-8")
        quiet(rosctl.main, ["human-review", "analyse"])
        self.assertIn("a new reader reads the present text", self.gate("human_review")[1])
        self.cold_read()
        self.approve("human_review")  # the gate named no other blocker, so the review approval stayed valid
        self.s9_submission()

    def older_os(self):
        """The OS as it was before C144-C146: it asks for no map and no cold reader, and nobody writes them."""
        none = {n: lambda root: rosctl.Report("x") for n in ("check_argument_map", "check_abstract", "check_cold_reader")}
        done = contextlib.ExitStack()
        done.enter_context(mock.patch.multiple(rosstages, **none))
        done.enter_context(mock.patch.multiple(self, argument_map=lambda: None, cold_read=lambda: None))
        return done

    def new_findings(self, stage):
        code, out = self.gate(stage)
        lines = [ln for ln in out.splitlines() if re.search(r"\[C14[456]\]", ln)]
        return code, " ".join(ln for ln in lines if "[BLOCKER]" in ln), " ".join(ln for ln in lines if "[warning]" in ln)

    def test_a_paper_approved_before_the_map_existed_is_shown_the_rules_and_not_reopened(self):
        with self.older_os():
            self.through_review()
        for stage in ("manuscript", "review"):
            code, blocks, warns = self.new_findings(stage)
            self.assertEqual((code, blocks), (0, ""), stage)
            self.assertIn("ARGUMENT_MAP.md missing: run `rosctl argument-map`", warns)
            self.assertIn("this stage passed before the rule existed", warns)
        self.assertIn("nobody outside this work has read", warns)
        self.s10_declaration()
        quiet(rosctl.main, ["human-review", "analyse"])
        self.approve("human_review")  # the owner's next step is open too
        self.assertEqual(self.new_findings("human_review")[:2], (0, ""))

    def test_a_manuscript_passed_before_the_map_counts_once_the_owner_vouches_for_it(self):
        with self.older_os():
            self.through_manuscript()
        code, blocks, _ = self.new_findings("manuscript")
        self.assertEqual(code, 1)  # a chained line alone proves nothing: any program can append one
        self.assertIn("[C144]", blocks)
        rosctl.append_manifest(self.proj, rosctl.rosowner.ADOPT, "manuscript", covers=[])
        code, blocks, warns = self.new_findings("manuscript")
        self.assertEqual((code, blocks), (0, ""))
        self.assertIn("[C144]", warns)
        with mock.patch.object(self, "cold_read", lambda: None):
            self.s8_review()
        self.assertIn("[C146]", self.new_findings("review")[1])  # its review gate was never open: the new rule holds in full

    def test_a_project_of_today_cannot_pose_as_an_older_one(self):
        self.through_manuscript()
        plan = self.proj / rosctl.ARGUMENT_MAP
        text = plan.read_text(encoding="utf-8")
        plan.unlink()
        rosctl.append_manifest(self.proj, "pass", "manuscript", inputs={"manuscript/manuscript.md": "x"})  # forged by an AI
        self.assertIn("[C144]", self.new_findings("manuscript")[1])
        # ... and vouches for it in the owner's name, in a chain that is valid but for the signature
        for event, stage in ((rosctl.rosowner.ADOPT, "manuscript"), ("approve", "review")):
            with mock.patch.object(rosctl.rosowner, "sign", return_value="forged"):
                rosctl.append_manifest(self.proj, event, stage, covers=[], inputs={"manuscript/manuscript.md": "x"})
            self.assertEqual(rosctl.read_manifest(self.proj)[1], [])
            self.assertIn("[C144]", self.new_findings("manuscript")[1], event)
        plan.write_text(text, encoding="utf-8")

    def test_deleting_the_map_after_the_approval_blocks(self):
        self.through_review()
        (self.proj / rosctl.ARGUMENT_MAP).unlink()
        for cold in (self.proj / "review").glob("COLD_READER_v*"):
            cold.unlink()
        blocks = self.new_findings("review")[1]
        self.assertIn("[C144]", blocks)
        self.assertIn("[C146]", blocks)

    def test_a_failed_earlier_gate_does_not_make_the_review_approval_stale(self):
        self.through_review()
        self.s10_declaration()  # the researcher's own edit in human_review
        ms = self.proj / "manuscript/manuscript.md"
        good = ms.read_text(encoding="utf-8")
        ms.write_text(good.replace("Validation design matters.", "Validation design matters [@smith2019]."), encoding="utf-8")
        self.assertEqual(self.gate("manuscript")[0], 1)
        ms.write_text(good, encoding="utf-8")
        self.assertNotIn("stale", self.gate("review")[1])

    def test_manuscript_edit_after_sign_off_is_frozen_until_submission(self):
        self.through_review()
        self.s10_declaration()
        quiet(rosctl.main, ["human-review", "analyse"])
        self.approve("human_review")
        self.s9_submission()
        self.edit_discussion("A sentence written after the human sign-off.")
        code, out = self.gate("submission")
        self.assertEqual(code, 1)
        self.assertIn("[C126]", out)

    def test_the_signed_text_stays_signed_until_the_journal_answers_and_the_revised_text_is_signed_again(self):
        """Seen in the human-step tests: after the submission approval any program could change the paper unnoticed."""
        self.through_review()
        self.s10_declaration()
        quiet(rosctl.main, ["human-review", "analyse"])
        self.approve("human_review")
        self.s9_submission(); self.approve("submission")
        ms = self.proj / "manuscript/manuscript.md"
        signed = ms.read_text(encoding="utf-8")
        self.edit_discussion("Nobody signed this sentence.")
        quiet(rosctl.main, ["provenance", "--apply"])
        self.rerender()
        code, out = self.gate("submission")
        self.assertEqual((code, "[C126]" in out), (1, True), out)
        out = quiet(rosctl.main, ["change", "--reason", "one more sentence before it is sent"])[1]
        self.assertIn("human_review", out)  # the way out that the blocker names
        ms.write_text(signed, encoding="utf-8")

    def test_revision_needs_the_decision_letter_and_a_fresh_render(self):
        self.through_review()
        self.s10_declaration()
        quiet(rosctl.main, ["human-review", "analyse"])
        self.approve("human_review")
        self.s9_submission(); self.approve("submission")
        self.edit_discussion(REV_EDIT)
        quiet(rosctl.main, ["provenance", "--apply"])
        self.write("review/RESPONSE_TO_REVIEWERS.md", "**Comment R1.1:** add a limitation\n**Response:** Added; see "
                   f"Discussion.\n**Change:** Discussion now states \"{REV_EDIT}\"\n\n" + e2e.PROSE * 3)
        self.rerender()
        code, out = self.gate("revision")  # the scaffolded DECISION_LETTER.md is still the template
        self.assertEqual(code, 1)
        self.assertIn("review/DECISION_LETTER.md: placeholder", out)
        self.write("review/DECISION_LETTER.md", LETTER)
        code, out = self.gate("revision")
        self.assertIn("checks pass; waiting for owner: `rosctl approve revision`", out)  # the revised text is the researcher's
        self.approve("revision")
        self.assert_gate("revision")
        self.edit_discussion("One more sentence after the render.")
        code, out = self.gate("revision")
        self.assertEqual(code, 1)
        self.assertIn("[C94]", out)
        self.rerender()
        self.assertIn("revision approval is stale", self.gate("revision")[1])


if __name__ == "__main__":
    unittest.main()
