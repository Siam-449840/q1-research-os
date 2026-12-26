"""P4: the hidden-gap hunt (C91). At literature, analysis and review the agent must search seven categories of hidden
gaps; each item carries checkable evidence or an honest HYPOTHESIS/UNKNOWN label, and an empty category must say how it
was searched. Unlabelled claims and evidence that does not exist block the gate."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, rosctl  # noqa: E402

SEARCHED = "Searched: read every closest work and all logged runs for null results and found none reported anywhere."
ITEMS = {
    "Confounders": "- Irrigation drives both input use and yield [HYPOTHESIS]",
    "Assumptions": "- Plots inside a site are exchangeable [INFERRED: @smith2020]",
    "Contradictions": "- Smith reports no loss of skill across sites [VERIFIED: @smith2020; 10.1234/abc.5]",
    "Negative results": f"None found.\n{SEARCHED}",
    "Edge cases": "- Sites with few plots give unstable errors [UNKNOWN]",
    "Statistical risks": "- Few test plots per fold [VERIFIED: results/metrics.csv#L2]",
    "Unexplored connections": "- Soil moisture may explain the gap [HYPOTHESIS]",
}


def hunt(items=None, drop=()):
    items = {**ITEMS, **(items or {})}
    return "# Gap hunt\n\n" + "".join(f"## {h}\n{b}\n\n" for h, b in items.items() if h not in drop)


class TestGapHunt(ProjectCase):
    def setUp(self):
        super().setUp()
        self.write("refs/refs.bib", "@article{smith2020,\n title={T},\n doi={10.1234/abc.5},\n}\n")
        self.write("results/metrics.csv", "fold,rmse\n1,0.4\n")

    def check(self, text, stage="analysis"):
        self.write(f"review/GAP_HUNT_{stage}.md", text)
        return rosctl.check_gap_hunt(self.proj, stage)

    def blockers(self, text):
        return " | ".join(self.check(text).blockers)

    def test_complete_hunt_passes_and_open_items_are_surfaced(self):
        rep = self.check(hunt())
        self.assertEqual(rep.blockers, [])
        self.assertTrue(any("3 HYPOTHESIS/UNKNOWN item(s) remain open" in w for w in rep.warnings))

    def test_missing_file_or_category_blocks(self):
        self.assertIn("GAP_HUNT_review.md missing", " | ".join(rosctl.check_gap_hunt(self.proj, "review").blockers))
        for heading, cat in zip(ITEMS, rosctl.GAP_CATEGORIES):
            with self.subTest(cat):
                self.assertIn(f"'{cat}' needs items", self.blockers(hunt(drop=[heading])))

    def test_every_item_needs_exactly_one_label(self):
        out = self.blockers(hunt({"Confounders": "- Irrigation drives yield"}))
        self.assertIn("(confounder): label each item", out)
        out = self.blockers(hunt({"Edge cases": "- Small sites [UNKNOWN] [HYPOTHESIS]"}))
        self.assertIn("(edge case): label each item", out)

    def test_verified_and_inferred_need_evidence_that_exists(self):
        self.assertIn("[VERIFIED] needs evidence", self.blockers(hunt({"Contradictions": "- Smith disagrees [VERIFIED]"})))
        self.assertIn("[INFERRED] needs evidence", self.blockers(hunt({"Assumptions": "- Exchangeable [INFERRED: ]"})))
        for bad in ("@ghost2021", "10.9999/none", "results/missing.csv", "../outside.txt"):
            with self.subTest(bad):
                out = self.blockers(hunt({"Statistical risks": f"- Few plots [VERIFIED: {bad}]"}))
                self.assertIn("(statistical risk): evidence", out)

    def test_a_number_the_cited_paper_does_not_hold_is_named(self):
        said = "- Smith reports a loss of 99% across sites [VERIFIED: @smith2020]"
        self.write("literature/text/smith2020.txt", "The loss was 21% across sites.")
        for text, wrong in ((said, True), (said.replace("99", "21"), False)):
            warned = " ".join(self.check(hunt({"Contradictions": text})).warnings)
            self.assertEqual("99 is not in the saved text of @smith2020" in warned, wrong, text)

    def test_empty_category_must_say_how_it_was_searched(self):
        for body in ("None found.", "None found.\nSearched: briefly.", SEARCHED):
            with self.subTest(body):
                self.assertIn("'negative result' needs items", self.blockers(hunt({"Negative results": body})))

    def test_hunt_runs_at_literature_analysis_and_review(self):
        state = rosctl.load_state(self.proj)
        for stage, fn in (("literature", rosctl.stage_literature), ("analysis", rosctl.stage_analysis),
                          ("review", rosctl.stage_review)):
            with self.subTest(stage):
                self.assertTrue(any(f"GAP_HUNT_{stage}.md missing" in b for b in fn(self.proj, state).blockers))
                self.assertIn(f"review/GAP_HUNT_{stage}.md", rosctl.STAGE_INPUTS[stage])  # edits make approvals stale


if __name__ == "__main__":
    unittest.main()
