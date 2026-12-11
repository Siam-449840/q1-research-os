"""v3.2: manuscript architecture (C114-C119) and the four AI brains with quota pause, resume and hot-switch.

Fixtures are short frozen excerpts of the kinds of text found in the p2 pilot, never the live pilot.
"""
from __future__ import annotations

import json
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402
from test_studio import PinnedPlatform  # noqa: E402

rosmanu = rosctl.rosmanu
rosstudio = rosctl.rosstudio

METHODS_DOC = """# Title
## Abstract
We audit irrigated runs.
## 1. Introduction
Why it matters.

{flow}

## 2. Methods
We installed every release.

{late}
## 3. Results
Numbers.
"""
FLOW = "![Study flowchart: inputs, design, analysis, verification, outputs.](figures/Figure_1_study_flowchart.svg)"


class TestRepetition(unittest.TestCase):
    def test_repeated_sentence_warns_and_short_ones_do_not(self):
        s = "The pinned reference scenario was rerun on every release with identical inputs and seeds throughout."
        _, w = rosmanu.check_repetition("m.md", f"{s} Other text here.\n\nMore words. {s}")
        self.assertTrue(any("[C114]" in x for x in w), w)
        _, w = rosmanu.check_repetition("m.md", "Results were stable.\n\nResults were stable.")
        self.assertEqual(w, [])


class TestIdKey(unittest.TestCase):
    def test_undefined_code_blocks_and_keyed_or_defined_code_passes(self):
        b, _ = rosmanu.check_id_key("m.md", "We then ran S07 on all releases.", set())
        self.assertTrue(any("S07" in x and "[C119]" in x for x in b), b)
        key = rosmanu.id_key(["| Code | Plain name |\n|---|---|\n| S07 | pinned weather scenario |\n"])
        self.assertEqual(key, {"S07"})
        self.assertEqual(rosmanu.check_id_key("m.md", "We then ran S07 on all releases.", key)[0], [])
        self.assertEqual(rosmanu.check_id_key("m.md", "the pinned weather scenario (S07) and later S07 again.", set())[0], [])
        self.assertEqual(rosmanu.check_id_key("m.md", "S07 (pinned weather) was rerun.", set())[0], [])
        self.assertEqual(rosmanu.check_id_key("m.md", "See Table S10 and Figs. S3 and S14.", set())[0], [])


class TestScope(unittest.TestCase):
    groups = rosmanu.scope_groups("")

    def test_scope_drift_between_abstract_and_highlights_blocks(self):
        b, _ = rosmanu.check_scope("Drift in irrigated runs.", {"HIGHLIGHTS.md": "Drift in rainfed runs."}, self.groups)
        self.assertTrue(any("rainfed" in x and "[C115]" in x for x in b), b)

    def test_consistent_scope_passes(self):
        b, _ = rosmanu.check_scope("Drift in irrigated runs.", {"HIGHLIGHTS.md": "Irrigated runs drift.",
                                                                 "COVER_LETTER.md": "We show irrigated drift."}, self.groups)
        self.assertEqual(b, [])
        custom = rosmanu.scope_groups("# comment\nwet season | dry season\n")
        self.assertIn(("wet season", "dry season"), custom)


class TestFlowchart(unittest.TestCase):
    def test_missing_or_late_flowchart_blocks(self):
        b, _ = rosmanu.check_flowchart("m.md", METHODS_DOC.format(flow="", late=""))
        self.assertTrue(any("no study flowchart" in x for x in b), b)
        b, _ = rosmanu.check_flowchart("m.md", METHODS_DOC.format(flow="", late="### 2.1 Data\n\n" + FLOW))
        self.assertTrue(any("appears late" in x for x in b), b)

    def test_flowchart_before_methods_passes(self):
        b, w = rosmanu.check_flowchart("m.md", METHODS_DOC.format(flow=FLOW, late=""))
        self.assertEqual(b, [])
        b, w = rosmanu.check_flowchart("m.md", METHODS_DOC.format(flow=FLOW, late=""), "word " * 200)
        self.assertTrue(any("words" in x for x in w), w)

    def test_svg_has_no_placeholders_and_lane_limits(self):
        with self.assertRaises(ValueError):
            rosmanu.flowchart_svg({"lanes": [{"label": "one"}]})
        svg = rosmanu.flowchart_svg({"title": "T <&>", "lanes": [{"label": "In", "items": ["a"]}, {"label": "Out"}]})
        self.assertIn("T &lt;&amp;&gt;", svg)


class TestFlowchartCommand(ProjectCase):
    def test_flowchart_command_draws_a_logged_svg(self):
        code, out = quiet(rosctl.main, ["flowchart"])
        self.assertEqual(code, 1, out)  # placeholders not filled yet
        self.assertIn("<short label>", out + (self.proj / "manuscript/flowchart.json").read_text(encoding="utf-8"))
        spec = {"title": "Study overview", "lanes": [{"label": l, "items": ["x"]} for l in rosmanu.FLOW_STAGES]}
        (self.proj / "manuscript/flowchart.json").write_text(json.dumps(spec), encoding="utf-8")
        code, out = quiet(rosctl.main, ["flowchart"])
        self.assertEqual(code, 0, out)
        svg = self.proj / "manuscript/figures/Figure_1_study_flowchart.svg"
        self.assertIn("Verification", rosmanu.svg_text(svg))
        self.assertIn("manuscript/figures/Figure_1_study_flowchart.svg", rosctl.output_manifest(self.proj))  # logged


class TestAiDeclaration(ProjectCase):
    def test_self_sabotaging_ai_claims_block(self):
        for bad in ("This manuscript was written entirely by AI.", "Claude wrote the entire manuscript.",
                    "The AI drafted the entire paper.", "The whole paper was generated by ChatGPT."):
            self.assertTrue(rosmanu.check_declaration_wording("m.md", bad)[0], bad)
        ok = "During the preparation of this work the author used Claude Code for writing analysis code."
        self.assertEqual(rosmanu.check_declaration_wording("m.md", ok)[0], [])
        (self.proj / "submission/COVER_LETTER.md").write_text("This script was generated entirely by AI.\n", encoding="utf-8")
        self.assertTrue(any("[C117]" in b for b in rosctl.check_ai_wording(self.proj).blockers))

    def test_declaration_names_logged_tools_and_tasks_only(self):
        rows = [{"tool": "Claude Code", "model": "m1", "purpose": "wrote and tested analysis code"},
                {"tool": "Codex", "model": "m2", "purpose": "verified citations"}]
        text = rosmanu.ai_declaration(rows, "elsevier")
        self.assertIn("Claude Code (m1)", text)
        self.assertIn("Codex (m2)", text)
        self.assertIn("Declaration of generative AI and AI-assisted technologies", text)
        self.assertNotIn("literature", text)  # no task the log does not show
        self.assertEqual(rosmanu.check_declaration_wording("d.md", text)[0], [])
        self.assertEqual(rosmanu.detect_publisher("Publisher: IEEE"), "ieee")
        self.assertEqual(rosmanu.detect_publisher("unknown press"), "generic")
        with self.assertRaises(ValueError):
            rosmanu.ai_declaration([], "generic")
        code, out = quiet(rosctl.main, ["log-ai", "--tool", "OpenCode", "--model", "m3", "--purpose", "language editing"])
        code, out = quiet(rosctl.main, ["declare-ai", "--publisher", "plos"])
        self.assertEqual(code, 0, out)
        self.assertIn("OpenCode (m3)", (self.proj / "submission/AI_DECLARATION.md").read_text(encoding="utf-8"))


class TestManuscriptGateRunsTheNewChecks(ProjectCase):
    def test_manuscript_gate_includes_flowchart_and_ai_wording(self):
        (self.proj / "manuscript/manuscript.md").write_text(
            "# T\n## Abstract\nx\n## 2. Methods\nThis manuscript was written entirely by AI.\n", encoding="utf-8")
        rep = rosctl.stage_manuscript(self.proj, rosctl.load_state(self.proj))
        text = " ".join(rep.blockers)
        self.assertIn("[C116]", text)
        self.assertIn("[C117]", text)


class TestSeparation(ProjectCase):
    def test_separation_blocks_bulk_tables_missing_pack_and_inline_appendix(self):
        main = self.proj / "manuscript/manuscript.md"
        main.write_text("# T\n## Abstract\nx\n## Appendix\n" + "word " * 1600 + "\n## References\n", encoding="utf-8")
        (self.proj / "submission/TITLE_PAGE.md").unlink()  # scaffolded since v4.1.1; a deleted one is still caught
        supp = self.proj / "manuscript/supplementary_material.md"
        supp.write_text("| run | value |\n|---|---|\n" + "".join(f"| r{i} | {i} |\n" for i in range(70)), encoding="utf-8")
        rep = rosctl.check_separation(self.proj)
        text = " ".join(rep.blockers)
        self.assertIn("appendix of about", text)
        self.assertIn("table of 70 rows", text)
        self.assertIn("TITLE_PAGE.md is missing", text)
        self.assertNotIn("HUMAN_SUBMISSION_PLAYBOOK.md is missing", text)  # comes with the project template
        out = self.proj / "submission/out"
        out.mkdir(parents=True, exist_ok=True)
        (out / "combined_preview.docx").write_text("x", encoding="utf-8")
        self.assertTrue(any("INTERNAL_" in w for w in rosctl.check_separation(self.proj).warnings))


class TestBrains(PinnedPlatform):
    def test_exactly_four_brains_with_opencode_and_auth_evidence_only(self):
        ids = [a["id"] for a in rosstudio.AGENTS]
        self.assertEqual(ids, ["antigravity", "claude", "codex", "opencode"])
        oc = next(a for a in rosstudio.AGENTS if a["id"] == "opencode")
        self.assertEqual(oc["headless"], ["run"])
        home = Path(self.tmp.name) / "home"
        self.assertIsNone(rosstudio.auth_state("codex", home, {})["signed_in"])
        (home / ".codex").mkdir(parents=True)
        (home / ".codex/auth.json").write_text("{}", encoding="utf-8")
        self.assertTrue(rosstudio.auth_state("codex", home, {})["signed_in"])
        self.assertTrue(rosstudio.auth_state("claude", home, {"ANTHROPIC_API_KEY": "k"})["signed_in"])

    def test_quota_patterns(self):
        for line in ("Error: 429 Too Many Requests", "You've hit your usage limit", "insufficient_quota",
                     "RESOURCE_EXHAUSTED", "Claude usage limit reached. Your limit will reset at 5pm"):
            self.assertTrue(rosstudio.quota_hit(["working", line]), line)
        self.assertEqual(rosstudio.quota_hit(["all good", "done"]), "")

    def test_quota_pause_checkpoint_then_resume_or_switch(self):
        cp = rosstudio.save_checkpoint(self.proj, {"stage": "intake", "agent": "claude", "agent_name": "Claude Code",
                                                   "status": "running", "task": "THE TASK"})
        self.assertFalse(rosstudio.checkpoint_path(self.proj).with_suffix(".tmp").exists())  # atomic rename
        cp = rosstudio.finish_checkpoint(self.proj, cp, ["edited PROPOSAL.md", "Error: rate_limit_error 429"], 1)
        self.assertEqual(cp["status"], "paused_quota")
        self.assertEqual(rosstudio.load_checkpoint(self.proj)["status"], "paused_quota")
        prompt = rosstudio.resume_prompt(cp, cp["task"])
        for part in ("RESUME FROM CHECKPOINT", "Do not redo finished work", "edited PROPOSAL.md", "THE TASK",
                     "rosctl gate intake", "rosctl next"):
            self.assertIn(part, prompt)
        launched = []
        fake = {"codex": "/bin/codex", "claude": "/bin/claude"}
        studio = rosstudio.Studio(rosctl, self.proj, which=lambda c: fake.get(c), launcher=launched.append)
        self.assertEqual(studio.agents({}, {})[1]["checkpoint"]["status"], "paused_quota")
        code, d = studio.agent_resume({}, {"agent": "codex", "mode": "open"})  # hot-switch to another brain
        self.assertEqual(d["agent"], "Codex")
        self.assertTrue(launched)
        self.assertEqual(rosstudio.load_checkpoint(self.proj)["agent"], "codex")
        self.assertNotIn("THE TASK", " ".join(launched[0]))  # task still goes through a file
        code, out = quiet(rosctl.main, ["brain", "status"])
        self.assertIn("Codex", out)
        code, out = quiet(rosctl.main, ["brain", "resume", "--with", "claude", "--print"])
        self.assertIn("RESUME FROM CHECKPOINT", out)
        studio.agent_checkpoint_clear({}, {})
        self.assertIsNone(rosstudio.load_checkpoint(self.proj))

    def test_background_run_records_quota_pause_from_job_output(self):
        class FakeProc:
            def __init__(self, *a, **k):
                import io
                self.stdout = io.StringIO("step 1 done\nAPI Error: 429 rate limit exceeded\n")

            def wait(self):
                return 1

        studio = rosstudio.Studio(rosctl, self.proj, jobs=rosstudio.JobManager(popen=FakeProc),
                                  which=lambda c: "/bin/claude" if c == "claude" else None)
        code, job = studio.agent_background({}, {"agent": "claude", "prompt": "do it"})
        for _ in range(100):
            if not studio.jobs.jobs[job["id"]].summary()["running"]:
                break
            time.sleep(0.02)
        cp = rosstudio.load_checkpoint(self.proj)
        self.assertEqual(cp["status"], "paused_quota")
        self.assertIn("step 1 done", cp["tail"])


if __name__ == "__main__":
    unittest.main()
