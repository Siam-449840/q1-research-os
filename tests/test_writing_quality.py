"""Argument map, abstract against Results, cold reader, and the proposal's falsifiability and equipment. [C144, C145, C146]"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import EXAMPLE, ProjectCase, quiet, rosctl  # noqa: E402
import rosstages  # noqa: E402

rosmanu, rosreview = rosctl.rosmanu, rosctl.rosreview

PAPER = """# Heat and rice yield

## Abstract

Does heat at flowering lower rice yield? Yield fell by 12.4% (95% CI 9.1 to 15.7) per degree in 640 plots. One region was \
studied, so the result cannot be extended to others.

**Keywords:** rice; heat

## 1. Introduction

Rice feeds many people [@smith2020].

The loss at flowering is not known for local varieties [@smith2020]. We ask how much yield falls per degree of heat at \
flowering, and measure it in farmers' plots over ten years. The study contributes:

- one estimate of the loss per degree;
- a comparison of two varieties.

![Study flowchart](figures/flow.svg)

The rest of this paper is organised as follows.

## 2. Methods

We used 640 plots.

## 3. Results

### 3.1 Loss per degree

Yield changed by -12.4% per degree (95% CI -15.7 to -9.1).

### 3.2 Varieties

The two varieties did not differ.

## 4. Discussion

Earlier work gave 33.3 kg per degree [@smith2020].

## References
"""
MAP = """# Argument map

## RQ1, H1: loss per degree

- **Gap:** The loss at flowering is not known here. Evidence: @smith2020
- **Question:** How much does yield fall per degree? Evidence: `protocol/PROTOCOL.md`
- **Method:** Compare plots with cool and hot flowering weeks. Evidence: protocol/PROTOCOL.md
- **Result:** Yield fell by twelve percent per degree. Evidence: loss; results/m.json#L2
- **Meaning:** Heat at flowering may matter for yield. Evidence: loss, @smith2020 p. 4
- **Limit:** One region only was studied here. Evidence: results/m.json [$.loss]

## Contributions

- One estimate of the loss per degree. Results part: 3.1 Loss per degree
- A comparison of two rice varieties here. Results part: Varieties
"""
ANSWER = "\n\n".join(f"## {n}. {q}\nThe text says clearly that this is so, {x}." for n, (q, x) in enumerate(zip(
    rosmanu.COLD_QUESTIONS, ["heat", "food", "plots", "a loss of 12.4% per degree", "other regions"]), 1))


class WritingCase(ProjectCase):
    def setUp(self):
        super().setUp()
        self.write("refs/refs.bib", "@article{smith2020,\n title={T},\n doi={10.1000/x},\n year={2020}\n}\n")
        self.write("protocol/PROTOCOL.md", "# Protocol\n\nRQ1: How much?\nH1: Yield falls.\n\n## Deviations\n\nH9 was dropped.\n")
        self.write("results/m.json", '{\n"loss": 12.4}\n')
        self.write("ledgers/NUMBER_PROVENANCE.csv", "number_id,value,manuscript_location,results_file,locator,script,notes\n"
                   "loss,12.4%,Results,results/m.json,$.loss,a.py,\n")
        self.write("manuscript/manuscript.md", PAPER)
        self.write(rosctl.ARGUMENT_MAP, MAP)

    def blocks(self, check, *words):
        found = check(self.proj).blockers
        for w in words:
            self.assertTrue(any(w in b for b in found), f"'{w}' not in {found}")
        self.assertEqual(len(found), len(words), found)


class TestArgumentMap(WritingCase):
    def with_map(self, old, new):
        self.assertIn(old, MAP)
        self.write(rosctl.ARGUMENT_MAP, MAP.replace(old, new))

    def test_an_honest_map_passes(self):
        self.blocks(rosctl.check_argument_map)

    def test_the_map_is_not_part_of_the_paper_and_never_shipped(self):
        self.write(rosctl.ARGUMENT_MAP, MAP + "\nThe yield was 77.7 t and the paper is TODO.\n")
        self.assertEqual([p.name for p in rosctl.manuscript_files(self.proj)], ["manuscript.md"])
        self.assertEqual([p.name for p in rosctl.roslang._manuscript_files(self.proj)], ["manuscript.md"])
        self.assertFalse([b for b in rosctl.check_numbers(self.proj).blockers if "77.7" in b])
        self.assertEqual(rosctl.check_scope_creep(self.proj, "manuscript").blockers, [])
        self.write("submission/out/pack/ARGUMENT_MAP.md", MAP)
        self.write("submission/out/pack/COLD_READER_v1.md", "x")
        found = rosctl.check_attribution(self.proj).blockers
        for name in ("ARGUMENT_MAP.md", "COLD_READER_v1.md"):
            self.assertTrue(any(name in b and "internal file" in b for b in found), found)

    def test_a_blind_reviewer_never_sees_the_authors_plan(self):
        seen = []

        def runner(argv, cwd, **_):
            seen.extend(p.name for p in Path(cwd).rglob("*"))
            return subprocess.CompletedProcess([], 1, "", "")
        with mock.patch.object(rosreview.run_review, "__defaults__", (runner,)):
            with self.assertRaises(ValueError):
                rosreview.run_review(self.proj, "editor", "claude", "", "p", lambda _: "/bin/brain")
        self.assertIn("manuscript.md", seen)
        self.assertNotIn("ARGUMENT_MAP.md", seen)

    def test_the_built_package_holds_neither_plan_nor_cold_report(self):
        self.write(rosctl.ARGUMENT_MAP, MAP.replace("not known here", "not known here xplanx"))
        self.write("review/COLD_READER_v1.md", "Reviewer: x\n\nxcoldx\n")
        self.write("review/COLD_READER_PACKET.md", "xcoldx\n")
        self.write("manuscript/manuscript.md", PAPER.replace("![Study flowchart](figures/flow.svg)\n", ""))
        latex = rosctl.roslatex
        for fmt in ("latex", "docx"):
            with mock.patch.object(latex, "detect_submission_format", return_value=(fmt, "")):
                self.write("submission/out/manuscript.docx", "stand-in")
                latex.export_latex(self.proj)
                pack = self.proj / latex.build_submission_pack(self.proj)["pack_dir"]
            files = [p for p in pack.rglob("*") if p.is_file()]
            self.assertTrue(files)
            for p in files + list((self.proj / "submission/out").glob("*.tex")):
                self.assertNotRegex(p.name.upper(), "ARGUMENT_MAP|COLD_READER")
                self.assertNotRegex(p.read_text(encoding="utf-8", errors="replace"), "xplanx|xcoldx")

    def test_a_project_without_a_map_is_told_the_one_command(self):
        (self.proj / rosctl.ARGUMENT_MAP).unlink()
        self.blocks(rosctl.check_argument_map, "run `rosctl argument-map`")
        code, out = quiet(rosctl.main, ["argument-map"])
        self.assertEqual(code, 0, out)
        form = (self.proj / rosctl.ARGUMENT_MAP).read_text(encoding="utf-8")
        self.assertIn("## RQ1, H1\n", form)
        self.assertNotIn("H9", form)  # below '## Deviations' the protocol is not frozen
        self.blocks(rosctl.check_argument_map, "not filled in")
        self.write(rosctl.ARGUMENT_MAP, MAP)
        self.assertEqual(quiet(rosctl.main, ["argument-map"])[0], 0)
        self.assertEqual((self.proj / rosctl.ARGUMENT_MAP).read_text(encoding="utf-8"), MAP)  # never overwritten

    def test_the_form_needs_a_protocol(self):
        (self.proj / rosctl.ARGUMENT_MAP).unlink()
        self.write("protocol/PROTOCOL.md", "# Protocol\n")
        code, out = quiet(rosctl.main, ["argument-map"])
        self.assertEqual(code, 1)
        self.assertIn("names no hypothesis", out)
        self.assertFalse((self.proj / rosctl.ARGUMENT_MAP).exists())

    def test_every_question_and_hypothesis_of_the_protocol_appears(self):
        self.with_map("## RQ1, H1:", "## H1:")
        self.blocks(rosctl.check_argument_map, "names RQ1 of the frozen protocol")

    def test_each_step_is_there(self):
        self.with_map("- **Limit:** One region only was studied here. Evidence: results/m.json [$.loss]\n", "")
        self.blocks(rosctl.check_argument_map, "the step 'Limit' is missing")

    def test_a_claim_without_evidence_blocks(self):
        self.with_map("yield. Evidence: loss, @smith2020 p. 4", "yield.")
        self.blocks(rosctl.check_argument_map, "'Meaning: Heat at flowering may matter for yield.' has no evidence")

    def test_a_label_without_a_claim_blocks(self):
        self.with_map("One region only was studied here.", "")
        self.blocks(rosctl.check_argument_map, "'Limit' states no claim")

    def test_a_line_without_a_step_blocks(self):
        self.with_map("## Contributions", "- Heat is bad for rice.\n\n## Contributions")
        self.blocks(rosctl.check_argument_map, "'Heat is bad for rice.' has no step")

    def test_evidence_that_leads_nowhere_blocks(self):
        self.with_map("Evidence: loss, @smith2020 p. 4", "Evidence: gone_id; @ghost2021; results/none.json; ../other.json")
        self.blocks(rosctl.check_argument_map, "gone_id is not a file in this project, and no number_id", "@ghost2021 is not in refs",
                    "results/none.json is not a file", "../other.json is not a file")

    def test_the_paper_is_not_evidence_for_itself(self):
        self.with_map("Evidence: loss, @smith2020 p. 4", "Evidence: manuscript/manuscript.md#L9")
        self.blocks(rosctl.check_argument_map, "is the paper itself")

    def test_gap_rests_on_literature_and_result_on_results(self):
        self.with_map("known here. Evidence: @smith2020", "known here. Evidence: protocol/PROTOCOL.md")
        self.blocks(rosctl.check_argument_map, "Gap needs a @citekey")
        self.with_map("Evidence: loss; results/m.json#L2", "Evidence: protocol/PROTOCOL.md")
        self.blocks(rosctl.check_argument_map, "Result needs a number_id or a results/ file")

    def test_simplifying_the_paper_cannot_drop_a_number_the_argument_rests_on(self):
        self.write("manuscript/manuscript.md", PAPER.replace("12.4%", "a lot"))
        self.blocks(rosctl.check_argument_map, "the paper no longer gives 12.4% (loss)")

    def test_each_contribution_has_its_part_of_results(self):
        self.with_map("Results part: Varieties", "Results part: 4. Discussion")
        self.blocks(rosctl.check_argument_map, "points to '4. Discussion', which is no heading under Results")
        self.with_map("Results part: Varieties", "Results part: 3.2")
        self.blocks(rosctl.check_argument_map)
        self.with_map(" Results part: Varieties", "")
        self.blocks(rosctl.check_argument_map, "needs a sentence and 'Results part: <heading>'")
        self.with_map("- A comparison", "- One more thing here. Results part: 3.1\n" * 4 + "- A comparison")
        self.blocks(rosctl.check_argument_map, "needs 1 to 5 lines")

    def test_the_manuscript_gate_asks_for_the_map_and_the_abstract(self):
        (self.proj / rosctl.ARGUMENT_MAP).unlink()
        self.write("manuscript/manuscript.md", PAPER.replace("fell by 12.4%", "fell by 21.4%"))
        found = " ".join(rosctl.stage_manuscript(self.proj, rosctl.load_state(self.proj)).blockers)
        self.assertIn("[C144]", found)
        self.assertIn("[C145]", found)


class TestAbstract(WritingCase):
    def paper(self, old, new):
        self.assertIn(old, PAPER)
        self.write("manuscript/manuscript.md", PAPER.replace(old, new, 1))
        return rosctl.check_abstract(self.proj)

    def test_an_honest_abstract_passes_without_advice(self):
        rep = rosctl.check_abstract(self.proj)  # -12.4% in Results is 'fell by 12.4%'; 640 plots stand in Methods
        self.assertEqual((rep.blockers, rep.warnings), ([], []))

    def test_a_number_results_does_not_have_blocks(self):
        rep = self.paper("fell by 12.4%", "fell by 21.4%")
        self.assertEqual(len(rep.blockers), 1)
        self.assertIn("the abstract gives 21.4%, which the paper itself never reports", rep.blockers[0])

    def test_rounding_and_numbers_in_table_files_are_accepted(self):
        self.assertEqual(self.paper("fell by 12.4%", "fell by 12%").blockers, [])
        self.assertTrue(self.paper("fell by 12.4%", "fell by 55.5%").blockers)
        self.write("manuscript/tables/t1.csv", "a,b\nx,55.5%\n")
        self.assertEqual(rosctl.check_abstract(self.proj).blockers, [])

    def test_the_same_number_written_another_way_is_not_blocked(self):
        for abstract, results in (
                ("12.4%", "12.37%"), ("12%", "12.4%"), ("1,234 kg", "1234 kg"), ("1234 kg", "1 234 kg"), ("1 234 kg", "1,234 kg"),
                ("12 percent", "12%"), ("12.4%", "12.4 per cent"), ("45%", "0.45"), ("0.45", "45.3%"), ("45 percent", "0.45"),
                ("12.1–15.3%", "12.1% to 15.3%"), ("12.1 to 15.3", "12.1-15.3"), ("seen in 1987 and 2021", "x"),
                ("1.2 (95% CI 1.1 to 1.3)", "1.2, 1.1 to 1.3"), ("1.2 (90 % bootstrap confidence interval 1.1–1.3)", "1.2 [1.1, 1.3]"),
                ("−0.52", "-0.52"), ("a drop of 0.52", "−0.52"), ("3.4 × 10^-5", "3.4e-5"), ("3.4×10⁻⁵", "0.000034"),
                ("p < 0.001", "p = 0.0004"), ("p = 0.630", "p = 0.63"), ("1.2 million ha", "1,234,567 ha"), ("15 thousand", "15,000"),
                ("12.4%", "![Loss was 12.4%.](figures/a.png)"), ("12.4%", "**Figure 1.** Loss was 12.4%."),
                ("24 plots", "Twenty-four plots failed."), ("13 sites", "thirteen sites"), ("60 sites", "sixty sites")):
            text = PAPER.replace("Yield fell by 12.4% (95% CI 9.1 to 15.7) per degree in 640 plots.", f"It was {abstract}.")
            self.write("manuscript/manuscript.md", text.replace("Yield changed by -12.4% per degree (95% CI -15.7 to -9.1).", results))
            self.assertEqual(rosctl.check_abstract(self.proj).blockers, [], (abstract, results))
        self.assertIn("a year, or a result?", " ".join(self.paper("in 640 plots", "since 1850").warnings))

    def test_a_different_number_is_still_blocked(self):
        for abstract, results in (("21.4%", "12.4%"), ("0.98", "0.89"), ("45%", "4.5"), ("0.45", "4.5%"), ("1.2 million", "120,000"),
                                  ("a loss of 95% here", "12.4%"), ("1 234 kg", "1,243 kg"), ("n = 1850", "n = 1805"),
                                  ("3.4e-5", "3.4e-4"), ("p < 0.001", "p = 0.04"), ("12.45%", "12.4%"),
                                  ("42 plots", "Twenty-four plots"), ("24 plots", "twenty plots in four rows"), ("31 plots", "thirty plots and one")):
            text = PAPER.replace("Yield fell by 12.4% (95% CI 9.1 to 15.7) per degree in 640 plots.", f"It was {abstract}.")
            self.write("manuscript/manuscript.md", text.replace("Yield changed by -12.4% per degree (95% CI -15.7 to -9.1).", results))
            self.assertTrue(rosctl.check_abstract(self.proj).blockers, (abstract, results))

    def test_every_results_section_counts(self):
        rep = self.paper("### 3.2 Varieties", "## 4. Results of the second trial\n\nThe loss was 55.5%.\n\n### 4.1 More")
        self.assertEqual(rep.blockers, [])
        text = (self.proj / "manuscript/manuscript.md").read_text(encoding="utf-8")
        self.write("manuscript/manuscript.md", text.replace("fell by 12.4%", "fell by 55.5%", 1))
        self.assertEqual(rosctl.check_abstract(self.proj).blockers, [])

    def test_a_number_from_the_discussion_is_shown_to_the_researcher(self):
        rep = self.paper("fell by 12.4%", "fell by 33.3 kg")
        self.assertEqual(rep.blockers, [])
        self.assertTrue(any("33.3" in w and "not in Results or Methods" in w for w in rep.warnings), rep.warnings)

    def test_missing_question_uncertainty_and_limit_are_advice(self):
        rep = self.paper("Does heat at flowering lower rice yield? Yield fell by 12.4% (95% CI 9.1 to 15.7) per degree in 640 "
                         "plots. One region was studied, so the result cannot be extended to others.", "Yield fell by 12.4%.")
        self.assertEqual(rep.blockers, [])
        for words in ("what the study asks", "without its uncertainty", "no main limitation"):
            self.assertTrue(any(words in w for w in rep.warnings), words)

    def test_numbers_in_words_with_an_exponent_and_with_an_interval_name(self):
        for text, want in (("Twenty-four plots", ["24"]), ("One hundred and twenty-four fields", ["124"]), ("five thousand", ["5000"]),
                           ("twelve thousand three hundred", ["12300"]), ("one of them", []), ("two or three", ["2", "3"])):
            self.assertEqual(rosstages.number_words(text), want, text)
        same = lambda a, b: rosstages.says_number(rosstages.result_numbers(a)[0], rosstages.result_numbers(b))
        self.assertTrue(same("1.5e-3", "0.0015"))
        self.assertFalse(same("1.5e-3", "1.5e3"))
        self.assertTrue(same("-12.5%", "12.5%"))
        for name in ("95% highest-density interval", "95% t-interval", "95% CI", "95% credible interval"):
            self.assertEqual(rosstages.result_numbers(name), [], name)
        self.assertEqual(rosstages.result_numbers("95% of plots"), ["95%"])

    def test_a_structured_abstract_keeps_its_labels(self):
        text = PAPER.replace("## Abstract\n\n", "## Abstract\n\n### Background\n\nHeat. ").replace("Yield fell", "\n\n### Results\n\nYield fell", 1)
        self.assertIn("640 plots", rosmanu.abstract_of(text))
        self.write("manuscript/manuscript.md", text.replace("fell by 12.4%", "fell by 21.4%"))
        self.assertEqual(len(rosctl.check_abstract(self.proj).blockers), 1)

    def test_last_paragraph_is_the_one_before_figures_and_outline(self):
        last = rosmanu.last_intro_paragraph(PAPER)
        self.assertTrue(last.startswith("The loss at flowering"), last)
        self.assertTrue(last.endswith("- a comparison of two varieties."), last)
        rep = self.paper("The loss at flowering is not known", "Heat.\n\nHeat hurts.\n\n# x\n\nThe loss is not known")
        self.assertTrue(any("last paragraph of the Introduction has" in w for w in rep.warnings), rep.warnings)

    def test_an_abbreviation_is_explained_where_it_first_appears(self):
        name, body = "m.md", "# T\n\n## Abstract\n\nRMSE.\n\n## 1. Introduction\n\n"
        warn = lambda text: rosmanu.check_abbreviations(name, body + text)[1]  # noqa: E731
        self.assertIn("RMSE", warn("The RMSE fell. The RMSE rose.")[0])
        self.assertEqual(warn("The root mean square error (RMSE) fell. The RMSE rose."), [])
        self.assertEqual(warn("Large language models (LLMs) grow. An LLM and LLMs."), [])
        self.assertEqual(warn("The RMSE fell once. DNA and DNA, GPU and GPU, part II and part II."), [])


class TestColdReader(WritingCase):
    def run_brain(self, text=ANSWER, session="cold-1"):
        self.seen = {}

        def runner(argv, cwd, **_):
            self.seen = {"prompt": argv[-1], "files": [p for p in Path(cwd).rglob("*")]}
            body = {"result": text, "session_id": session, "is_error": False, "modelUsage": {"claude-haiku-4-5": {"outputTokens": 9}}}
            return subprocess.CompletedProcess([], 0, json.dumps(body), "")
        with mock.patch.object(rosctl.rossetup, "find_tool", return_value="/bin/brain"), \
                mock.patch.object(rosreview.run_review, "__defaults__", (runner,)):
            return quiet(rosctl.main, ["cold-reader", "--brain", "claude"])

    def answer_file(self, text=ANSWER):
        path = self.proj.parent / "answer.md"
        path.write_text(text, encoding="utf-8")
        return str(path)

    def test_a_recorded_fresh_session_that_saw_only_the_three_texts_passes(self):
        self.blocks(rosctl.check_cold_reader, "rosctl cold-reader --brain")
        code, out = self.run_brain()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.seen["files"], [])
        for there in ("Heat and rice yield", "12.4%", "The loss at flowering", "a comparison of two varieties"):
            self.assertIn(there, self.seen["prompt"])
        for hidden in ("The two varieties did not differ", "Keywords", "Rice feeds many people", "organised as follows"):
            self.assertNotIn(hidden, self.seen["prompt"])
        rep = rosctl.check_cold_reader(self.proj)
        self.assertEqual((rep.blockers, rep.warnings), ([], []))
        self.assertIn("independent review (cold reader)", (self.proj / "ledgers/AI_USAGE_LOG.csv").read_text(encoding="utf-8"))

    def test_changed_text_makes_the_reading_stale_and_a_new_one_settles_it(self):
        self.run_brain()
        self.write("manuscript/manuscript.md", PAPER.replace("## 4. Discussion", "## 4. Discussion\n\nMore."))
        self.blocks(rosctl.check_cold_reader)  # the reader never saw the Discussion
        for old, new in (("# Heat and", "# Drought and"), ("One region was", "One small region was"), ("ten years", "nine years")):
            self.write("manuscript/manuscript.md", PAPER.replace(old, new, 1))
            self.blocks(rosctl.check_cold_reader, "changed after review/COLD_READER_v1.md")
        self.assertEqual(self.run_brain(session="cold-2")[0], 0)
        self.assertTrue((self.proj / "review/COLD_READER_v2.md").is_file())
        self.blocks(rosctl.check_cold_reader)

    def test_a_report_nobody_recorded_or_somebody_edited_blocks(self):
        self.write("review/COLD_READER_v1.md", f"Reviewer: gemini-3-pro\n\n{ANSWER}\n")
        self.blocks(rosctl.check_cold_reader, "no record")
        self.run_brain()
        path = self.proj / "review/COLD_READER_v2.md"
        path.write_text(path.read_text(encoding="utf-8").replace("clearly", "very clearly"), encoding="utf-8")
        self.blocks(rosctl.check_cold_reader, "changed since")

    def test_a_reader_who_could_not_tell_sends_the_text_back(self):
        code, out = self.run_brain(ANSWER.replace("The text says clearly that this is so, food.", "NOT STATED: who is affected."))
        self.assertEqual(code, 1)
        self.blocks(rosctl.check_cold_reader, "could not tell 'Why it matters'")
        code, out = self.run_brain(ANSWER.replace("this is so, food.", "this is so, food. NOT STATED: how much."), "cold-2")
        self.assertEqual(code, 0, out)  # an answer, and a wish on top of it, as small models write
        self.assertIn("also misses: how much.", " ".join(rosctl.check_cold_reader(self.proj).warnings))

    def test_all_five_answers_are_needed(self):
        self.run_brain(ANSWER.split("## 5.")[0])
        self.blocks(rosctl.check_cold_reader, "no answer to '## 5. What is not claimed'")

    def test_the_reader_names_a_number_of_the_text(self):
        self.run_brain(ANSWER.replace("a loss of 12.4% per degree", "a clear loss per degree"))
        self.blocks(rosctl.check_cold_reader, "names no number of the abstract")
        self.run_brain(ANSWER.replace("a loss of 12.4%", "a loss of 12.4% or 88.8%"), session="cold-2")
        rep = rosctl.check_cold_reader(self.proj)
        self.assertEqual(rep.blockers, [])
        self.assertTrue(any("88.8%" in w for w in rep.warnings), rep.warnings)

    def test_the_session_of_a_review_is_not_a_fresh_one(self):
        self.run_brain(session="s-1")
        rosctl.append_manifest(self.proj, rosreview.EVENT, "review", file="review/REVIEW_editor_v1.md", sha256="x", session="s-1")
        self.blocks(rosctl.check_cold_reader, "comes from the session that also wrote another review")

    def test_a_pasted_answer_counts_but_is_shown_as_not_verified(self):
        code, out = quiet(rosctl.main, ["cold-reader"])
        self.assertEqual(code, 0, out)
        packet = (self.proj / "review/COLD_READER_PACKET.md").read_text(encoding="utf-8")
        self.assertIn("NOT STATED", packet)
        self.assertIn("12.4%", packet)
        for who in ([], ["--reader", "self"]):
            code, out = quiet(rosctl.main, ["cold-reader", "--answer", self.answer_file(), *who])
            self.assertEqual(code, 1)
            self.assertIn("REFUSED", out)
        bold = ANSWER
        for n, q in enumerate(rosmanu.COLD_QUESTIONS, 1):
            bold = bold.replace(f"## {n}. {q}\n", f"**{n}. {q}:** ")
        code, out = quiet(rosctl.main, ["cold-reader", "--answer", self.answer_file(bold), "--reader", "human: Rahim"])
        self.assertEqual(code, 0, out)
        self.assertTrue(any("independence NOT verified" in w for w in rosctl.check_cold_reader(self.proj).warnings))
        self.assertNotIn("Rahim", (self.proj / "ledgers/AI_USAGE_LOG.csv").read_text(encoding="utf-8"))  # a person is no AI
        packet = rosctl.packet_text(self.proj, rosctl.load_state(self.proj), "review")[0]
        self.assertIn("The text says clearly that this is so, food.", packet)  # the researcher reads and judges it

    def test_without_an_abstract_nothing_is_sent(self):
        self.write("manuscript/manuscript.md", PAPER.replace("## Abstract", "## Summary"))
        for argv in (["cold-reader"], ["cold-reader", "--brain", "claude"]):
            code, out = quiet(rosctl.main, argv)
            self.assertEqual(code, 1)
            self.assertIn("the paper has no abstract yet", out)
        self.blocks(rosctl.check_cold_reader, "abstract, which is missing")

    def test_the_review_gate_asks_for_it(self):
        self.assertIn("[C146]", " ".join(rosctl.stage_review(self.proj, rosctl.load_state(self.proj)).blockers))


class TestProposal(ProjectCase):
    def lint(self, *edits, locked=False):
        text = EXAMPLE.read_text(encoding="utf-8")
        for old, new in edits:
            self.assertIn(old, text)
            text = text.replace(old, new)
        path = self.write("PROPOSAL.md", text)
        state = rosctl.load_state(self.proj)
        state["proposal_approval"] = {"sha256": "x"} if locked else None
        rosctl.save_state(self.proj, state)
        return rosctl.lint_proposal(path)

    def test_an_empty_field_is_no_answer_even_when_its_word_stands_elsewhere(self):
        rule = "H2 is supported if the partial Spearman correlation is at least 0.4 and its 95% bootstrap CI excludes 0."
        rival = "larger errors reflect noisier official statistics in some zones rather than dissimilarity."
        self.assertEqual(self.lint().blockers, [])
        self.assertIn("only 1 of 2 hypotheses say something after 'decision rule", self.lint((rule, "")).blockers[0])
        rep = self.lint((rival, ""))
        self.assertEqual(len(rep.blockers), 1)
        self.assertIn("after 'rival", rep.blockers[0])
        self.assertEqual(self.lint((f" {rule}", f"\n    {rule}")).blockers, [])  # the answer may stand on the next line
        rep = self.lint((rule, "H2 is supported if the pictures look convincing."))
        self.assertEqual(rep.blockers, [])
        self.assertTrue(any("no threshold" in w for w in rep.warnings), rep.warnings)

    def test_equipment_is_named(self):
        edits = [("; laptop with 16 GB RAM; Earth Engine for satellite aggregation (free research tier)", ""),
                 ("The models run on a 16 GB laptop; satellite aggregation uses the\nfree Earth Engine research tier.", "")]
        text = EXAMPLE.read_text(encoding="utf-8")
        body = rosctl.find_section(rosctl.split_sections(text), "constraints") or ""
        rep = self.lint(*edits, *([(body, "\nThe budget is zero, so only free services may be used, and no download may be larger than the limit.\n\n")] if body else []))
        self.assertEqual(len(rep.blockers), 1, rep.blockers)
        self.assertIn("what the study runs on", rep.blockers[0])
        locked = self.lint(*edits, *([(body, "\nThe budget is zero, so only free services may be used, and no download may be larger than the limit.\n\n")] if body else []), locked=True)
        self.assertEqual(locked.blockers, [])  # an approved proposal is not reopened by a newer rule ...
        self.assertTrue(any("what the study runs on" in w for w in locked.warnings))  # ... but the owner sees it

    def test_the_novelty_verdict_names_real_sources_and_contrary_evidence(self):
        self.write("refs/refs.bib", "@article{smith2020,\n title={T},\n doi={10.1000/x}\n}\n")

        def verdict(contrary, approved=False):
            self.write("literature/NOVELTY_VERDICT.md", f"# Verdict\n\nNew.\n\n## Contrary evidence\n\n{contrary}\n\n## Search limitations\n\nx\n")
            state = {**rosctl.load_state(self.proj), "approvals": {"literature": {}} if approved else {}}
            rep = rosctl.stage_literature(self.proj, state)
            return [b for b in rep.blockers if "[C20" in b], [w for w in rep.warnings if "[C20" in w]
        self.assertEqual(verdict("One study disagrees [@smith2020]."), ([], []))
        self.assertEqual(verdict("None found. Queries q2 and q7 looked for it."), ([], []))
        self.assertIn("names no source", verdict("Some disagree.")[0][0])
        self.assertIn("ghost2021", verdict("One study disagrees [@ghost2021].")[0][0])
        blocks, warns = verdict("Some disagree.", approved=True)
        self.assertEqual((blocks, len(warns)), ([], 1))


if __name__ == "__main__":
    unittest.main()
