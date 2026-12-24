"""v4.2.0: defects found by driving a complete test paper through all 13 stages by hand."""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import sys
import tarfile
import tempfile
import textwrap
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import EXAMPLE, ProjectCase, quiet, rosctl  # noqa: E402

import rosbase  # noqa: E402
import roschecks  # noqa: E402


def lint(text):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "PROPOSAL.md"
        path.write_text(text, encoding="utf-8")
        return rosctl.lint_proposal(path).blockers


class TestProposalLint(unittest.TestCase):
    def test_a_line_break_inside_a_phrase_never_fails_a_good_proposal(self):
        good = EXAMPLE.read_text(encoding="utf-8")
        for width in range(60, 121, 6):
            body = "\n".join(textwrap.fill(ln, width) if ln and ln[0].isalpha() else ln for ln in good.split("\n"))
            self.assertEqual(lint(body), [], width)

    def test_rolling_origin_is_a_validation_strategy(self):
        text = EXAMPLE.read_text(encoding="utf-8")
        line = re.search(r"- \*\*Validation strategy:\*\*.*", text).group(0)
        rest = text.replace("cross-validation", "split").replace("leave-", "drop ").replace("hold-out", "x").replace("held-out", "x")
        line = line.replace("cross-validation", "split").replace("leave-", "drop ")
        without = [b for b in lint(rest) if "validation strategy" in b]
        self.assertTrue(without)
        rolling = rest.replace(line, "- **Validation strategy:** rolling-origin evaluation; training data end before each origin.")
        self.assertFalse([b for b in lint(rolling) if "validation strategy" in b])


class TestReferences(ProjectCase):
    def test_an_incomplete_or_oddly_keyed_registry_record_never_breaks_the_bib_file(self):
        bib = self.proj / "refs/refs.bib"
        before = bib.read_text(encoding="utf-8")
        bare = "@article{optimised sarima models_2026, DOI={10.4430/bgo00520}, publisher={OGS}, year={2026} }"
        with self.assertRaisesRegex(RuntimeError, "has no title and no author.*not added"):
            rosctl.rosauto.add_reference(self.proj, "10.4430/bgo00520", lambda u, h: (200, bare))
        self.assertEqual(bib.read_text(encoding="utf-8"), before)
        full = bare.replace("DOI=", "title={Optimised models}, author={Silva, Ana}, DOI=")
        key, _ = rosctl.rosauto.add_reference(self.proj, "10.4430/bgo00520", lambda u, h: (200, full))
        self.assertEqual(key, "silva2026optimised")
        self.assertIn("@article{silva2026optimised, title=", bib.read_text(encoding="utf-8"))

    def test_registry_markup_never_reaches_the_bib_file(self):
        raw = ("@article{Betts_2018, title={A successful prediction of the record CO\n                    2\n                    rise}, "
               "journal={Journal of Business &amp; Economic <i>Statistics</i>}, year={2018}, pages={1–9} }")
        out = rosctl.rosauto.clean_bibtex(raw)
        self.assertIn("title={A successful prediction of the record CO2 rise}", out)
        self.assertIn(r"journal={Journal of Business \& Economic Statistics}", out)
        self.assertNotIn("\n", out)


class TestContextSummary(ProjectCase):
    def test_a_doi_inside_a_quote_is_not_read_as_a_line_number(self):
        text = self.write("literature/text/a2020.txt", "ACCESS: abstract-only\nSOURCE: OpenAlex abstract for doi:10.1029/94jd01951\n")
        quiet(rosctl.main, ["context", "literature"])
        files = json.loads((self.proj / ".ros/context/literature_manifest.json").read_text(encoding="utf-8"))["files"]
        self.assertIn("literature/text/a2020.txt", [f["path"] for f in files])

        def summary(line):
            return f'## File: literature/text/a2020.txt\n- L{line}: "{text.read_text(encoding="utf-8").splitlines()[1]}" - source\n'
        for line, refused in ((2, False), (10, True)):
            self.write("notes/ctx.md", summary(line))
            quiet(rosctl.main, ["context", "literature", "--save-from", "notes/ctx.md"])
            found = [b for b in rosctl.roscontext.check_context_summary(self.proj, "literature").blockers if "out-of-range" in b]
            self.assertEqual(bool(found), refused, (line, found))


    def test_the_work_of_a_stage_does_not_undo_the_proof_of_reading(self):
        quiet(rosctl.main, ["context", "literature"])
        files = json.loads((self.proj / ".ros/context/literature_manifest.json").read_text(encoding="utf-8"))["files"]
        parts = []
        for f in files:
            lines = (self.proj / f["path"]).read_text(encoding="utf-8").splitlines()
            n = next(i for i, ln in enumerate(lines) if len(ln.strip()) >= 12 and '"' not in ln)
            parts.append(f'## File: {f["path"]}\n- L{n + 1}: "{lines[n].strip()[:300]}" - noted\n')
        self.write("notes/ctx.md", "\n".join(parts))
        code, out = quiet(rosctl.main, ["context", "literature", "--save-from", "notes/ctx.md"])
        self.assertEqual(code, 0, out)
        check = lambda: rosctl.roscontext.check_context_summary(self.proj, "literature").blockers  # noqa: E731
        for name in ("literature/CLOSEST_WORK.csv", "ledgers/SEARCH_LOG.csv"):
            self.assertIn(name, [f["path"] for f in files])
            self.write(name, "new work\n")
        self.assertEqual(check(), [])
        summary = next(p for p in (self.proj / ".ros/context").glob("literature_2*.md"))
        kept = summary.read_bytes()
        summary.write_bytes(kept + b"\n")  # another summary was never checked against the old files
        self.assertTrue(check())
        summary.write_bytes(kept)
        self.assertEqual(check(), [])
        rules = self.proj / "AGENTS.md"
        rules.write_text("# other rules\n" * 400, encoding="utf-8")  # the rules must have been read as they are now
        self.assertTrue(any("AGENTS.md" in b for b in check()))


    def test_a_copied_project_keeps_its_newest_proof_of_reading(self):
        for stamp, age in (("20261222T170000Z", 0), ("20261222T180000Z", 900)):  # the older file was copied last
            path = rosctl.roscontext.save_context_summary(self.proj, "data", "x", stamp)
            os.utime(path, (time.time() - age,) * 2)
        self.assertIn("T180000Z", rosctl.roscontext._latest_summary(self.proj, "data").name)


class TestStepByStep(ProjectCase):
    """What the app shows as the one thing to do now."""

    def step(self):
        import rosstudio
        return rosstudio.Studio(rosctl, self.proj).overview({}, {})[1]["next_step"]

    def state(self, **change):
        state = {**rosctl.load_state(self.proj), **change}
        rosctl.save_state(self.proj, state)

    def test_approval_is_asked_for_only_when_the_checks_passed(self):
        self.state(passed={"intake": {"at": "x"}})
        self.assertEqual(self.step(), "work")
        report = rosctl.Report("gate understanding")
        with mock.patch.object(rosctl, "run_stage_checks", return_value=report):
            quiet(rosctl.main, ["gate"])
        self.assertEqual(self.step(), "approve")
        failed = rosctl.Report("gate understanding")
        failed.block("something is open")
        with mock.patch.object(rosctl, "run_stage_checks", return_value=failed):
            quiet(rosctl.main, ["gate"])
        self.assertEqual(self.step(), "fix")
        self.state(blocked=None, approvals={"understanding": {"at": "x"}})
        self.assertEqual(self.step(), "record")

    def test_a_finished_paper_whose_files_changed_is_not_called_finished(self):
        self.state(passed={s: {"at": "x"} for s in rosctl.STAGES}, approvals={s: {"at": "x"} for s in rosctl.APPROVAL_STAGES})
        for command in ("gate", "next"):
            with mock.patch.object(rosctl, "stale_stages", return_value=[]):
                self.assertEqual(quiet(rosctl.main, [command]), (0, "All stages passed.\n"))
            with mock.patch.object(rosctl, "stale_stages", return_value=["literature"]):
                code, out = quiet(rosctl.main, [command])
            self.assertEqual((code, "files of literature changed" in out), (1, True), out)

    def test_two_stages_with_the_same_problem_name_it_once(self):
        import rosstages
        same = rosctl.Report("output hygiene")
        same.block("manuscript/manuscript.md:3 is open")

        def check(name):
            def run(root, state):
                rep = rosctl.Report(name)
                rep.extend(same)
                return rep
            return run
        with mock.patch.dict(rosstages.STAGE_CHECKS, {"intake": check("intake"), "understanding": check("understanding")}):
            found = rosstages._run_stage_checks(self.proj, rosctl.load_state(self.proj), "understanding").blockers
        self.assertEqual([b for b in found if "is open" in b], ["[understanding] [output hygiene] manuscript/manuscript.md:3 is open"])


class TestStackedFiles(ProjectCase):
    def test_raw_files_stacked_into_one_table_are_summed(self):
        head = "step,input_file,output_file,rule,rows_in,rows_out,script,notes\n"
        self.write("data/processed/all.csv", "x\n" + "1\n" * 5)
        log = lambda a, b: self.write("ledgers/DATA_CLEANING_LOG.csv", head  # noqa: E731
                                      + f"1,data/raw/A/a.txt,data/processed/all.csv,keep,4,{a},s,\n"
                                      + f"2,data/raw/B/b.txt,data/processed/all.csv,keep,4,{b},s,\n")
        log(3, 2)
        self.assertEqual(rosctl.check_cleaning_truth(self.proj).blockers, [])
        log(3, 3)  # one row disappeared without a trace
        self.assertIn("rows_out=6 does not match", rosctl.check_cleaning_truth(self.proj).blockers[0])


class TestJournalSuggest(ProjectCase):
    def test_draft_rows_quote_the_guide_and_never_pass_unread(self):
        req = self.proj / "submission/REQUIREMENTS.csv"
        code, out = quiet(rosctl.main, ["journal", "suggest"])
        self.assertEqual(code, 1)
        self.assertIn("no readable guide page", out)
        filler = "The journal publishes work on many topics of interest to its readers. " * 6
        guide = ("# Guide\n" + filler + "\nWe like the abstract. The abstract must not exceed 250 words. More text.\n"
                 "Should you have used AI tools, please describe the usage in the Methods section.\n")
        self.write("submission/guide/author-guidelines.txt", guide)
        for i in (1, 2):
            self.write(f"submission/exemplars/e{i}.txt", filler)
        code, out = quiet(rosctl.main, ["journal", "suggest"])
        self.assertEqual(code, 0, out)
        rows = {r["element"]: r for r in rosctl.read_csv(req)}
        self.assertEqual(rows["abstract"]["quote"], "The abstract must not exceed 250 words.")
        self.assertIn("AI tools", rows["ai-disclosure"]["quote"])
        self.assertEqual((rows["highlights"]["status"], rows["highlights"]["evidence"]),
                         ("", ""))  # a keyword search is no proof that the guide says nothing
        self.assertEqual((rows["abstract"]["status"], rows["abstract"]["checked_by"]), ("", ""))
        self.assertEqual(len(rosctl.check_journal_requirements(self.proj).blockers), len(rows))  # each one must be read
        size = req.stat().st_size
        quiet(rosctl.main, ["journal", "suggest"])
        self.assertEqual(req.stat().st_size, size)  # a second run adds nothing
        self.assertEqual(quiet(rosctl.main, ["journal", "save"])[0], 1)


class TestSearchAndScreening(ProjectCase):
    def test_search_shows_the_papers_not_only_a_count(self):
        body = json.dumps({"meta": {"count": 41}, "results": [
            {"display_name": f"Paper {i}", "doi": f"https://doi.org/10.1/p{i}", "publication_year": 2020} for i in range(12)]})
        with mock.patch.object(rosctl.rosrefs, "http_fetch", lambda url, headers: (200, body)):
            code, out = quiet(rosctl.main, ["search", "co2 forecast"])
            self.assertEqual(code, 0, out)
            self.assertIn("2020  Paper 0  [10.1/p0]", out)
            self.assertNotIn("Paper 10", out)
            self.assertIn("12 records saved, the first 10 shown", out)
        empty = json.dumps({"meta": {"count": 0}, "results": []})
        with mock.patch.object(rosctl.rosrefs, "http_fetch", lambda url, headers: (200, empty)):
            self.assertIn("fewer, broader words", quiet(rosctl.main, ["search", "a very long question"])[1])

    def test_many_records_are_screened_in_one_step_or_not_at_all(self):
        row = "R{0:05d},Title {0},,2020,openalex,title_abstract,pending,,,\n"
        ledger = self.write("ledgers/SCREENING_LOG.csv", ",".join(rosctl.rosscreen.SCREENING_HEADER) + "\n"
                            + "".join(row.format(i) for i in range(1, 9)))
        blockers = rosctl.rosscreen.check_screening(self.proj).blockers
        self.assertEqual(len(blockers), 1)
        self.assertIn("8 record(s) still pending (R00001, R00002, R00003, R00004, R00005 and 3 more)", blockers[0])
        decide = ["screen", "decide", "--decision", "exclude", "--reason", "off topic", "--id"]
        code, out = quiet(rosctl.main, decide + ["R00001, R00003-R00005"])
        self.assertEqual(code, 0, out)
        self.assertIn("updated R00004: decision=exclude stage=title_abstract  Title 4", out)
        left = [r["record_id"] for r in rosctl.read_csv(ledger) if r["decision"] == "pending"]
        self.assertEqual(left, ["R00002", "R00006", "R00007", "R00008"])
        before = ledger.read_bytes()
        for bad in ("R00006,R00099", "R00006-R00099", "R00008-R00006", ","):
            self.assertEqual(quiet(rosctl.main, decide + [bad])[0], 2, bad)
        self.assertEqual(ledger.read_bytes(), before)


class TestWritingNumbersAndClaims(ProjectCase):
    def test_a_long_table_is_addressed_by_as_many_columns_as_it_needs(self):
        t = self.write("results/a/long.csv", "station,horizon,rmse\nMLO,12,0.51\nMLO,24,0.62\nBRW,12,0.73\n")
        cells = {loc: c for _, loc, c in rosctl.rosauto._csv_cells(t, "results/a/long.csv")}
        self.assertEqual(cells["station=MLO&horizon=24:rmse"], "0.62")
        self.assertEqual(roschecks._csv_cell(t, "station=MLO&horizon=24:rmse"), "0.62")
        self.assertFalse(roschecks._csv_cell(t, "station=MLO&horizon=99:rmse"))
        same = self.write("results/a/twice.csv", "a,b,c,v\n1,1,1,5\n1,1,1,6\n")
        self.assertEqual(rosctl.rosauto._csv_cells(same, "x"), [])  # no key can tell these rows apart

    def test_a_number_gets_its_source_by_itself_only_when_there_is_no_choice(self):
        clear = rosctl._clear_source
        cell = lambda f, v: (f, "x", v)  # noqa: E731
        self.assertEqual(clear("0.548", "", [("a", "x")], [cell("a", "0.547876")])[0], ("a", "x"))
        both = [("a", "x"), ("b", "x")]
        self.assertEqual(clear("0.548", "", both, [cell("a", "0.547876"), cell("b", "0.5478761699")])[0], ("a", "x"))
        self.assertIsNone(clear("0.548", "", both, [cell("a", "0.547876"), cell("b", "0.548231")])[0])
        self.assertIsNone(clear("24", "24 stations", [("a", "x")], [cell("a", "24")])[0])  # two digits match by chance
        plan = [("protocol/PROTOCOL.md", "x")]
        self.assertTrue(clear("24", "blocks of 24 months", plan, [cell(plan[0][0], "a block of 24 months")])[0])
        self.assertIsNone(clear("24", "24 stations", plan, [cell(plan[0][0], "a block of 24 months")])[0])

    def test_choosing_a_source_again_replaces_it_and_a_deleted_number_leaves_no_row(self):
        self.write("results/m.csv", "model,rmse,mae\nrf,1.578,1.578\n")
        self.write("manuscript/manuscript.md", "# T\n\nThe error was 1.578.\n")
        cite = lambda loc, at: quiet(rosctl.main, ["cite-number", "1.578", "results/m.csv", loc, "--script", "analysis/m.py",
                                                   "--at", f"manuscript/manuscript.md:{at}"])
        code, out = cite("model=rf:rmse", 1)  # a wrong line would look stale for ever
        self.assertEqual((code, "It is on: manuscript/manuscript.md:3" in out), (1, True), out)
        for loc in ("model=rf:rmse", "model=rf:mae"):
            self.assertEqual(cite(loc, 3)[0], 0)
        ledger = lambda: [r["locator"] for r in rosctl.read_csv(self.proj / "ledgers/NUMBER_PROVENANCE.csv")]
        self.assertEqual(ledger(), ["model=rf:mae"])
        self.write("manuscript/manuscript.md", "# T\n\nThe error was small.\n")
        _, out = quiet(rosctl.main, ["provenance"])
        self.assertIn("dropped  1.578", out)
        self.assertEqual(ledger(), ["model=rf:mae"])  # nothing is written without --apply
        quiet(rosctl.main, ["provenance", "--apply"])
        self.assertEqual(ledger(), [])

    def test_dates_are_not_results(self):
        strip = lambda t: rosbase.REF_STRIP_RE.sub("", t)  # noqa: E731
        for text in ("last accessed 22 December 2026", "accessed December 22, 2026"):
            self.assertNotIn("22", strip(text))
        self.assertIn("22", strip("a mean of 22 days"))

    def test_a_claim_is_recorded_only_with_words_the_source_really_has(self):
        self.write("literature/text/a2020.txt", "Title\n\nThe amplitude grew by half\nat northern stations after 1960.\n")
        self.write("manuscript/manuscript.md", "# T\n\nWarming is known. The amplitude has grown [@a2020].\n")
        for argv in (["a2020", "the amplitude shrank at northern stations"], ["a2020", "amplitude grew"],
                     ["b2021", "The amplitude grew by half"], ["a2020", "The amplitude grew by half", "--at", "manuscript/manuscript.md:1"]):
            code, out = quiet(rosctl.main, ["cite-claim", *argv])
            self.assertEqual((code, "REFUSED" in out), (1, True), argv)
        code, out = quiet(rosctl.main, ["cite-claim", "a2020", "amplitude grew by half at northern stations"])
        self.assertEqual(code, 0, out)
        row = rosctl.read_csv(self.proj / "ledgers/CLAIM_SUPPORT.csv")[-1]
        self.assertEqual((row["manuscript_location"], row["claim_text"], row["evidence_location"]),
                         ("manuscript/manuscript.md:3", "The amplitude has grown.", "literature/text/a2020.txt:3"))
        self.write("manuscript/manuscript.md", "# T\n\nNew line.\n\nWarming is known. The amplitude has grown [@a2020].\n")
        self.assertEqual(quiet(rosctl.relocate_claims, self.proj, True)[0], 1)
        self.assertEqual(rosctl.read_csv(self.proj / "ledgers/CLAIM_SUPPORT.csv")[-1]["manuscript_location"], "manuscript/manuscript.md:5")

    def test_a_cited_sentence_ends_at_its_citation_and_not_at_a_title(self):
        for text, n in (("Yield fell [@a2020]. mRNA rose [@a2020]. 12 sites agreed [@a2020].", 3), ("Yield fell [@a2020]; prices rose [@a2020].", 2),
                        ("The study [@a2020] by Dr. Rahman and J. Smith was large [@a2020].", 1)):
            self.write("manuscript/manuscript.md", text + "\n")
            self.assertEqual(len(rosctl.citation_places(self.proj)), n, text)

    def test_claims_in_other_words_keep_their_order_when_a_line_is_added_above(self):
        head = "claim_id,manuscript_location,claim_text,citekey,evidence_location,evidence_quote,support_level,checked_by\n"
        self.write("ledgers/CLAIM_SUPPORT.csv", head + "c1,manuscript/manuscript.md:1,drought lowers harvests,a2020,x:1,yield loss under drought,supports,me\n"
                   "c2,manuscript/manuscript.md:2,prices climb afterwards,a2020,x:9,market price went up,supports,me\n")
        body = "Yield fell strongly in dry years [@a2020].\nMarkets became more expensive later [@a2020].\n"
        at = lambda: [r["manuscript_location"][-1] for r in rosctl.read_csv(self.proj / "ledgers/CLAIM_SUPPORT.csv")]  # noqa: E731
        self.write("manuscript/manuscript.md", "A new opening line.\n" + body)
        self.assertIn("same order", quiet(rosctl.relocate_claims, self.proj, True)[1])
        self.assertEqual(at(), ["2", "3"])
        self.write("manuscript/manuscript.md", "One.\nTwo.\nThree.\nFour.\n" + body + "Soil was dry too [@a2020].\n")  # three sentences, two rows
        code, out = quiet(rosctl.relocate_claims, self.proj, True)
        self.assertEqual((out.count("not moved"), at()), (2, ["2", "3"]))

    def test_a_second_claim_from_the_same_paper_gets_its_own_row_and_keeps_it(self):
        self.write("literature/text/a2020.txt", "The amplitude grew by half at northern stations. Soil respiration stayed flat over decades.\n")
        one, two = "The amplitude has grown [@a2020].", "Respiration did not change [@a2020]."
        rows = lambda: rosctl.read_csv(self.proj / "ledgers/CLAIM_SUPPORT.csv")  # noqa: E731
        place = lambda: [(r["claim_text"], r["manuscript_location"]) for r in rows()]  # noqa: E731
        self.write("manuscript/manuscript.md", f"# T\n\n{one} {two}\n")
        code, out = quiet(rosctl.main, ["cite-claim", "a2020", "The amplitude grew by half"])
        self.assertIn("still has 1 cited sentence", out)
        code, out = quiet(rosctl.main, ["cite-claim", "a2020", "Soil respiration stayed flat over decades"])
        self.assertNotIn("still has", out)
        self.assertEqual([c for c, _ in place()], ["The amplitude has grown.", "Respiration did not change."])
        self.assertEqual(rosctl.unsupported_places(self.proj, rows()), [])
        # the first sentence moves onto the line the second one held: each row follows its own sentence
        self.write("manuscript/manuscript.md", f"# T\n\n{one}\n\n{two}\n")
        quiet(rosctl.relocate_claims, self.proj, True)
        self.write("manuscript/manuscript.md", f"# T\n\nNew.\n\n{one}\n\n{two}\n")
        quiet(rosctl.relocate_claims, self.proj, True)
        self.assertEqual(place(), [("The amplitude has grown.", "manuscript/manuscript.md:5"), ("Respiration did not change.", "manuscript/manuscript.md:7")])
        self.assertEqual(rosctl.unsupported_places(self.proj, rows()), [])
        self.assertEqual(quiet(rosctl.relocate_claims, self.proj, True)[0], 0)  # nothing moves twice
        # a paraphrase a person checked stays where it is, even when a new sentence shares a word with it
        self.write("ledgers/CLAIM_SUPPORT.csv", ",".join(rows()[0]) + "\nc1,manuscript/manuscript.md:3,Seasonal swing got bigger with time,a2020,x:1,The amplitude grew by half,supports,owner\n")
        self.write("manuscript/manuscript.md", f"# T\n\n{one}\n\nWith more time, bigger trees grow [@a2020].\n")
        self.assertEqual(quiet(rosctl.relocate_claims, self.proj, True)[0], 0)
        self.assertEqual([p[0] for p in rosctl.unsupported_places(self.proj, rows())], ["manuscript/manuscript.md:5"])

    def test_only_what_a_claim_row_says_makes_an_approval_stale(self):
        led, head = "ledgers/CLAIM_SUPPORT.csv", "claim_id,manuscript_location,claim_text,citekey,evidence_location,evidence_quote,support_level,checked_by\n"
        row = "c1,manuscript/manuscript.md:{},Swing grew,a2020,x:1,{},supports,owner\n"
        fp = lambda: rosctl.fingerprint(self.proj, ["manuscript"])[led]  # noqa: E731
        self.write(led, head + row.format(3, "grew by half"))
        old, legacy = fp(), rosctl.sha256_file(self.proj / led)
        differs = lambda a, b: rosctl.changed_inputs({led: a}, {led: b}) == [led]  # noqa: E731
        self.assertFalse(differs(legacy, old))  # an approval recorded before the second digest existed
        self.write(led, head + row.format(9, "grew by half"))
        self.assertFalse(differs(old, fp()))
        for changed in (row.format(3, "grew twofold"), row.format(3, "grew by half") * 2, ""):
            self.write(led, head + changed)
            self.assertTrue(differs(old, fp()), changed)
            self.assertTrue(differs(legacy, fp()), changed)
        self.assertEqual(rosctl.changed_inputs({led: old}, {}), [led])
        self.assertEqual(rosctl.changed_inputs({}, {led: old}), [led])

    def test_common_headings_of_real_journals_are_accepted(self):
        for head in ("Data and methods", "Methodology", "Materials and Methods", "Methods"):
            self.assertTrue(rosctl.rosmanu.METHODS_HEAD.search(f"## 2. {head}\n") or rosctl.rosmanu.METHODS_HEAD.search(f"## {head}\n"), head)
        self.assertTrue(roschecks._joint_availability("code and data availability"))
        self.assertFalse(roschecks._joint_availability("data availability"))


class TestFiguresAndExports(ProjectCase):
    def test_typed_figure_numbers_follow_the_order_of_the_figures(self):
        def captions(first, second):
            self.write("ledgers/FIGURE_MANIFEST.csv", "figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars,caption\n"
                       f"manuscript/figures/a.svg,s,d,m,yes,vector,none,{first}\nmanuscript/figures/b.svg,s,d,m,yes,vector,none,{second}\n")
            self.write("manuscript/manuscript.md", f"# T\n\n![{first}](figures/a.svg)\n\n![{second}](figures/b.svg)\n")
            return [b for b in rosctl.rosv4.check_captions(self.proj).blockers if "is figure number" in b]
        self.assertEqual(len(captions("Study flowchart.", "Figure 1. Error by horizon.")), 1)
        self.assertEqual(captions("Study flowchart.", "Figure 2. Error by horizon."), [])

    def test_names_keep_their_capitals_in_the_reference_list(self):
        keep = rosctl.roslatex._keep_capitals
        self.assertEqual(keep("Trends at Mauna Loa and other stations"), "Trends at {Mauna} {Loa} and other stations")
        self.assertEqual(keep("Forecasting Global CO2 With Simple Models"), "Forecasting Global {CO2} With Simple Models")

    def test_an_unknown_publisher_gets_plain_latex_and_never_elseviers_class(self):
        self.write("submission/JOURNAL_PROFILE.md", "# Profile\n\n- Publisher: Copernicus\n")
        self.write("submission/REQUIREMENTS.csv", "rule_id\n")
        shutil.rmtree(self.proj / "submission/template", ignore_errors=True)
        tid = rosctl.roslatex._guess_template_id(self.proj)
        self.assertEqual((tid, rosctl.roslatex._template_meta(self.proj, tid)["doc_class"]), ("article", "article"))

    def test_the_flowchart_is_drawn_by_latex_with_its_words_escaped(self):
        tex = "\n".join(rosctl.roslatex._flowchart_tex({"lanes": [{"label": "Data", "items": ["95 % & more"]}, {"label": "Out", "items": []}]}))
        self.assertIn(r"95 \% \& more", tex)
        self.assertEqual(tex.count(r"\rightarrow"), 1)

    def test_word_gets_png_pictures_and_only_from_inside_the_project(self):
        self.write("manuscript/figures/a.pdf", "%PDF-1.4")
        (self.proj.parent / "secret.pdf").write_text("%PDF-1.4", encoding="utf-8")
        text = "![A](figures/a.pdf)\n\n![B](../../secret.pdf)\n\n![C](figures/c.png)\n"
        done = mock.Mock(returncode=0)
        with mock.patch.object(rosctl.shutil, "which", return_value="pdftoppm"), \
                mock.patch.object(rosctl.subprocess, "run", return_value=done) as ran:
            out, tmp = rosctl._word_pictures(self.proj, text)
        self.addCleanup(shutil.rmtree, tmp, True)
        self.assertEqual(ran.call_count, 1)
        self.assertRegex(out, r"!\[A\]\([^)]*/a\.png\)")
        self.assertIn("![B](../../secret.pdf)", out)
        self.assertIn("![C](figures/c.png)", out)
        with mock.patch.object(rosctl.shutil, "which", return_value=None):
            _, said = quiet(rosctl._word_pictures, self.proj, text)
        self.assertIn("empty frame in Word", said)

    def test_official_citation_styles_are_recognised_with_their_parent(self):
        style = b'<?xml version="1.0"?><style xmlns="http://purl.org/net/xbiblio/csl" class="in-text">'
        self.assertTrue(rosctl.rosjournal.valid_csl(style))
        self.assertFalse(rosctl.rosjournal.valid_csl(b"<html><style>body{}</style>"))
        link = b'<link href="http://www.zotero.org/styles/nature" rel="independent-parent"/>'
        self.assertEqual((rosctl.rosjournal.csl_parent(style + link), rosctl.rosjournal.csl_parent(style)), ("nature", ""))

    def test_an_unfilled_template_is_never_put_in_the_submission_pack(self):
        self.write("submission/out/manuscript.tex", "x")
        for text, packed in (("- <finding 1>\n- <finding 2>\n", False), ("- Errors grow with the horizon\n", True)):
            self.write("submission/HIGHLIGHTS.md", text)
            rosctl.roslatex.build_submission_pack(self.proj)
            self.assertEqual((self.proj / "submission/out/pack/HIGHLIGHTS.md").is_file(), packed)

    def test_the_word_copy_for_the_supervisor_does_not_block_a_latex_submission(self):
        folder = self.proj / "submission/out"
        self.write("submission/out/manuscript.docx", "x")
        self.write("submission/out/manuscript.tex", "\\documentclass{article}")
        clash = lambda pages: [b for b in rosctl.roslatex.check_em_compliance(folder, allow_render_pages=pages).blockers  # noqa: E731
                               if "duplicate basename" in b]
        self.assertEqual((len(clash(True)), len(clash(False))), (0, 1))

    def test_a_single_blind_paper_is_not_failed_for_naming_its_authors(self):
        self.write("manuscript/manuscript.md", "# T\n\n## Acknowledgements\n\nWe thank all.\n")
        for blind, code in (("single-blind", 0), ("double-blind", 1)):
            self.write("submission/JOURNAL_PROFILE.md", f"# P\n\n- Peer review: {blind}\n")
            self.assertEqual(quiet(rosctl.main, ["check", "blind-review"])[0], code, blind)


class TestToolsAndRegistries(unittest.TestCase):
    def tree(self, names):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:xz") as t:
            for n in names:
                info = tarfile.TarInfo(n)
                info.size, info.mode = 1, 0o755
                t.addfile(info, io.BytesIO(b"x"))
        return buf.getvalue()

    def test_the_app_knows_which_tools_one_click_can_install(self):
        import rossetup
        rows = {r["id"]: r for r in rossetup.load_tools(rosctl.FRAMEWORK_ROOT)}
        with mock.patch.object(rossetup, "machine_key", return_value="darwin-arm64"):
            self.assertTrue(rossetup.can_install(rows["latex"], rosctl.FRAMEWORK_ROOT, lambda name: None))
            self.assertFalse(rossetup.can_install(rows["pqa"], rosctl.FRAMEWORK_ROOT, lambda name: None))
            self.assertTrue(rossetup.can_install(rows["pqa"], rosctl.FRAMEWORK_ROOT, lambda name: name))
        with mock.patch.object(rossetup, "machine_key", return_value="none"):
            self.assertFalse(rossetup.can_install(rows["latex"], rosctl.FRAMEWORK_ROOT, lambda name: None))

    def test_bangla_text_reaches_the_clipboard_unbroken(self):
        import rosstudio
        for plat, encoding in (("mac", "utf-8"), ("windows", "utf-16")):
            with mock.patch.object(rosstudio, "platform_name", return_value=plat), \
                    mock.patch.object(rosstudio.subprocess, "run") as run:
                run.return_value.returncode = 0
                self.assertTrue(rosstudio.copy_text("কাজ"))
                self.assertEqual(run.call_args.kwargs["input"].decode(encoding), "কাজ")

    def test_a_whole_program_folder_is_swapped_in_only_when_it_is_complete_and_safe(self):
        spec = {"tree": "TinyTeX", "programs": ["pdflatex"]}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict("os.environ", {"ROS_DATA_DIR": tmp}):
            old = Path(tmp) / "TinyTeX/bin/x/old"
            old.parent.mkdir(parents=True)
            old.write_text("x", encoding="utf-8")
            for names, why in ((["TinyTeX/bin/x/other"], "does not contain"), (["TinyTeX/../../evil"], "outside its own folder")):
                with self.assertRaisesRegex(ValueError, why):
                    rosctl.rossetup._install_tree(spec, self.tree(names), "TinyTeX.tar.xz")
                self.assertTrue(old.is_file())
            rosctl.rossetup._install_tree(spec, self.tree(["TinyTeX/bin/x/pdflatex"]), "TinyTeX.tar.xz")
            self.assertFalse(old.exists())
            self.assertIn(str(Path(tmp) / "TinyTeX/bin/x"), rosctl.rossetup.tool_dirs() if rosctl.os.name != "nt" else [str(Path(tmp) / "TinyTeX/bin/x")])

    def test_crossref_is_asked_one_question_at_a_time(self):
        now, most, guard = [0], [0], threading.Lock()

        def get(url, headers):
            with guard:
                now[0] += 1
                most[0] = max(most[0], now[0])
            time.sleep(0.02)
            with guard:
                now[0] -= 1
            return 404, ""
        entries = {f"k{i}": f"doi = {{10.1000/{i}}}" for i in range(6)}
        with mock.patch.object(rosctl.rosrefs, "_get", get):
            rows = rosctl.rosrefs.verify_bib(entries, pause_s=0)
        self.assertEqual((most[0], [r["citekey"] for r in rows]), (1, list(entries)))


if __name__ == "__main__":
    unittest.main()
