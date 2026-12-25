"""What a separate session playing the researcher got past in finished projects (2026-12-24)."""

from __future__ import annotations

import contextlib
import io
import json
import re
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402
import rosstages  # noqa: E402

LONG = " Every farmer was told what the study asks, how the answers are stored and that they may stop at any time." * 8


class TestHumanSteps(ProjectCase):
    def blockers(self, rep):
        return " | ".join(rep.blockers)

    def verify(self):
        return quiet(rosctl.main, ["verify"])

    def test_a_deleted_checklist_row_is_found(self):
        self.assertEqual(quiet(rosctl.main, ["checklist", "add", "protocol", "--text", "confirm that the site maps match the paper"])[0], 0)
        self.assertEqual(rosctl.checklist_overrides(self.proj)[1], [])
        path = self.proj / rosctl.OVERRIDES
        path.write_text(path.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
        self.assertRegex(self.blockers(rosctl.check_checklist_overrides(self.proj)), r"lost its row for 'checklist-add P01'.*restore")
        path.unlink()
        self.assertIn("checklist-add P01", self.blockers(rosctl.check_checklist_overrides(self.proj)))

    def test_a_failed_run_cut_off_the_end_of_both_ledgers_is_found(self):
        quiet(rosctl.main, ["run", "--", sys.executable, "-c", "print(1)"])
        self.assertEqual(self.verify()[0], 0)
        saved = {rel: (self.proj / rel).read_bytes() for rel in (rosctl.MANIFEST, "ledgers/RUN_LOG.csv")}  # bytes: Windows changes line ends in text
        quiet(rosctl.main, ["run", "--", sys.executable, "-c", "raise SystemExit(4)"])
        for rel, data in saved.items():
            (self.proj / rel).write_bytes(data)
        code, out = self.verify()
        self.assertEqual((code, "has lost entries at its end" in out), (1, True), out)
        (self.proj / rosctl.MANIFEST_HEAD).unlink()  # a project from before this check
        self.assertEqual(self.verify()[0], 0)
        (self.proj / rosctl.MANIFEST_HEAD).write_text("1 0000\n", encoding="utf-8")
        self.assertEqual(self.verify()[0], 1)

    def test_ethics_text_that_says_no_consent_and_data_without_an_origin_block(self):
        row = {"dataset_id": "D1", "origin": "own survey", "ethics": "Approval 2026-11 of the committee"}
        def check(text, **cells):
            self.write("data/ETHICS.md", text + LONG)
            return self.blockers(rosctl.check_participant_ethics(self.proj, [{**row, **cells}]))
        self.assertEqual(check("Written consent was obtained from each farmer."), "")
        self.assertEqual(check("Consent was not required: the committee waived it."), "")
        for bad in ("No consent was obtained from anybody.", "Consent was never asked.", "They worked without any written consent.",
                    "We did not ask for consent."):
            self.assertRegex(check(bad), r"names no waiver or exemption.*C80", bad)
        for kept in ("No interview took place without written consent, which each participant signed.", "Nobody was interviewed without consent.",
                     "If a participant did not consent, no interview took place."):
            self.assertEqual(check(kept), "", kept)
        self.assertIn("without any consent", check("No board was asked. They were interviewed without any consent."))
        self.assertIn("where the data come from", check("Written consent was obtained.", origin=""))
        self.assertIn("needs an ethics approval", check("Written consent was obtained.", ethics=""))

    def test_the_protocol_stage_says_to_get_the_approval_before_collecting(self):
        state = rosctl.load_state(self.proj)
        self.assertNotIn("BEFORE you collect", " ".join(rosctl.stage_protocol(self.proj, state).warnings))
        state["modes"] = ["primary-data"]
        self.assertIn("BEFORE you collect", " ".join(rosctl.stage_protocol(self.proj, state).warnings))

    def test_a_manuscript_in_another_language_than_the_profile_says_blocks(self):
        profile = {"author_count": "single", "manuscript_language": "English", "english_variant": "UK", "discipline_style": "STEM",
                   "voice_preference": "mostly passive"}
        english, bangla = "The yield was measured in every plot. " * 30, "প্রতিটি জমির ফলন মাপা হয়েছে। " * 40
        def check(language, text):
            self.write("manuscript/manuscript.md", text)
            with mock.patch.object(rosctl.roslang, "effective_writing_profile", return_value={**profile, "manuscript_language": language}):
                return rosctl.check_writing_profile(self.proj, {})
        self.assertNotIn("most of it is in", self.blockers(check("English", english)))
        self.assertNotIn("most of it is in", self.blockers(check("Bangla", bangla)))
        self.assertIn("most of it is in English", self.blockers(check("Bangla", english)))
        self.assertIn("most of it is in Bangla", self.blockers(check("English", bangla)))
        self.assertIn("a person has to check the language", " ".join(check("Klingon", english).warnings))

    def test_a_deleted_change_log_row_is_found(self):
        self.write("PROPOSAL.md", "x\n")
        self.assertEqual(quiet(rosctl.main, ["change", "PROPOSAL.md", "--reason", "the question became narrower after reading"])[0], 0)
        self.assertEqual(self.verify()[0], 0)
        path = self.proj / rosctl.CHANGE_LOG
        path.write_text(path.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
        code, out = self.verify()
        self.assertEqual((code, "has lost 1 row(s)" in out), (1, True), out)

    def test_a_deleted_search_row_and_a_misquoted_number_are_found(self):
        self.write("literature/search_raw/a.json", '{"total": 3}')
        self.write("literature/text/k2015.txt", "Precision fell by 18.4 points on 1,200 projects.")
        self.write("literature/CLOSEST_WORK.csv", "citekey,overlap_with_us,key_result\nk2015,partial,18.4 on average over 1200 projects\n")
        rep = rosctl.stage_literature(self.proj, {})
        self.assertIn("1 search output(s) have no row", self.blockers(rep))
        self.assertNotIn("key_result", " ".join(rep.warnings))
        self.write("literature/CLOSEST_WORK.csv", "citekey,overlap_with_us,key_result\nk2015,partial,28.4 on average over 1200 projects\n")
        rep = rosctl.stage_literature(self.proj, {"approvals": {"literature": {}}})
        self.assertNotIn("search output(s)", self.blockers(rep))  # approved before this rule: shown, not reopened
        self.assertIn("28.4 in key_result is not in the saved text", " ".join(rep.warnings))
        self.write("literature/text/k2015.txt", "ACCESS: abstract-only\n\nNearly five times as often, in twelve trials.")
        for said, wrong in (("nearly five times, 12 trials", ""), ("nearly nine times", "9")):
            self.write("literature/CLOSEST_WORK.csv", f"citekey,overlap_with_us,key_result\nk2015,none,{said}\n".replace(", 12", " 12"))
            found = " ".join(rosctl.stage_literature(self.proj, {}).warnings)
            self.assertEqual(f"{wrong} in key_result" in found if wrong else "key_result" in found, bool(wrong), said)
        self.assertIn("- **none** | k2015", rosctl.packet_text(self.proj, rosctl.load_state(self.proj), "literature")[0])
        self.assertIn("read: abstract-only | found: nearly nine times", rosctl.packet_text(self.proj, rosctl.load_state(self.proj), "literature")[0])

    def test_a_hand_typed_verified_reference_fails_check_refs(self):
        self.write(rosctl.rosrefs.LEDGER.as_posix(), "citekey,status\nold,verified\n")  # sealed, as verify-refs does
        self.assertNotIn("REFERENCE_VERIFICATION", quiet(rosctl.main, ["check", "refs"])[1])
        (self.proj / rosctl.rosrefs.LEDGER).write_text("citekey,status\nold,verified\nnew,verified\n", encoding="utf-8")
        self.assertIn("REFERENCE_VERIFICATION", quiet(rosctl.main, ["check", "refs"])[1])

    def test_no_tracked_file_holds_the_login_name(self):
        with mock.patch("getpass.getuser", return_value="secret-login"):
            quiet(rosctl.main, ["run", "--", sys.executable, "-c", "print(1)"])
            quiet(rosctl.main, ["checklist", "add", "protocol", "--text", "confirm that the site maps match the paper"])
            rosctl.record_approval(self.proj, rosctl.load_state(self.proj), "literature", "t", checklist=[])
        found = [p.name for p in self.proj.rglob("*") if p.is_file() and "secret-login" in p.read_text(encoding="utf-8", errors="replace")]
        self.assertEqual(found, [])
        entries = rosctl.read_manifest(self.proj)[0]
        self.assertEqual({e["by"] for e in entries if e.get("sig")}, {"researcher"})

    def test_a_limit_counts_only_beside_the_words_it_is_about(self):
        def missing(guide, line="Abstract word limit: 300"):
            return rosctl.rosjournal.limits_missing_from_guide(line, guide)
        self.assertTrue(missing("The abstract has up to 250 words. " + "Text follows here. " * 40 + "Send line art at 300 dpi or more."))
        self.assertTrue(missing("The abstract is short; its words are counted. Figures need 300dpi."))
        self.assertEqual(missing("Abstracts must not exceed 300 words."), [])
        self.assertEqual(missing("Up to 60 references are allowed.", "Max references: 60"), [])
        self.assertTrue(missing("The office is open for 60 minutes.", "Max references: 60"))

    def test_the_empty_template_is_not_judged_as_a_manuscript(self):
        self.assertIn("still the empty template", " ".join(rosctl.check_journal(self.proj).warnings))
        self.write("manuscript/manuscript.md", "# T\n\nOne line.\n")
        self.assertNotIn("still the empty template", " ".join(rosctl.check_journal(self.proj).warnings))

    def test_a_method_question_shows_the_words_that_raised_it(self):
        found = rosctl.rosqa.check_protocol_requirements("We fit a random forest to the plots of every farm in the region.")[0]
        self.assertIn("asked because of '...we fit a random forest to the plots", " ".join(found))

    def test_a_server_that_only_drips_is_given_up(self):
        import http.server
        import threading
        import rosaccess

        class Drip(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                try:
                    for _ in range(100):
                        self.wfile.write(b"x")
                        self.wfile.flush()
                        time.sleep(0.05)
                except OSError:
                    pass

            def log_message(self, *_):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Drip)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with mock.patch.object(rosaccess, "MAX_SECONDS", 0.3):
                start = time.monotonic()
                self.assertEqual(rosaccess.http_get_bytes(f"http://127.0.0.1:{server.server_port}/", {}), (0, b""))
            self.assertLess(time.monotonic() - start, 3)
            self.assertEqual(rosaccess.http_get_bytes(f"http://127.0.0.1:{server.server_port}/", {}), (200, b"x" * 100))
        finally:
            server.shutdown()
            server.server_close()

    def understanding(self, own, gaps, answer, filler):
        self.write("understanding/UNDERSTANDING.md", f"# U\n\n## In my own words\n\n{own}\n\n## What I do not know yet\n\n{gaps}\n")
        self.write("review/PRE_REVIEW_understanding.md", "Reviewer: x\nVerdict: proceed\n\n" + "".join(
            f"Q{i}: Why does this matter here?\nA{i}: {answer}\n" for i in range(1, 6)) + filler)
        return rosctl.stage_understanding(self.proj, rosctl.load_state(self.proj))

    def test_text_copied_from_the_proposal_one_letter_gaps_and_one_word_answers_show_no_understanding(self):
        proposal = " ".join(f"plot{i} differs from plot{i + 1} because soil{i} holds water{i % 7}." for i in range(80))
        own = " ".join(f"I learned that field{i} needs rain{i} before sowing{i % 9} can start." for i in range(80))
        real = " ".join(f"point{i}" for i in range(200))
        self.write("PROPOSAL.md", proposal)
        bad = self.blockers(self.understanding(proposal, "- a\n- b\n- c", "yes", "word " * 160))
        for words in ("stands word for word in PROPOSAL.md", "each a sentence of", "answer(s) have fewer", "it is no review"):
            self.assertIn(words, bad)
        good = self.blockers(self.understanding(own, "- how deep roots grow\n- why some farms fail\n- when rain is late",
                                                "Plots next to each other share soil.", real))
        for words in ("word for word", "each a sentence of", "have fewer", "it is no review"):
            self.assertNotIn(words, good)
        self.write("literature/text/k.txt", own)
        self.assertIn("stands word for word in literature/text/k.txt", self.blockers(self.understanding(own, "", "", real)))

    def test_a_no_can_carry_its_reason_to_the_ai(self):
        with mock.patch("builtins.input", side_effect=["no", "read Tan 2015 again, page 4", "ok", "name the crop", "", "yes"]):
            self.assertIsNone(quiet(lambda: rosctl.confirm_checklist(self.proj, "literature"))[0])
        with mock.patch("builtins.input", side_effect=["y"]):  # a typing slip is no decision
            quiet(lambda: rosctl.confirm_checklist(self.proj, "literature"))
        state = rosctl.load_state(self.proj)
        said = [re.sub(r" \(files \w{12}\)$", "", x) for x in rosctl.sent_back(self.proj, state, "literature")]
        self.assertEqual(said, ["[H01] read Tan 2015 again, page 4", "[H01] name the crop"])
        self.assertEqual(rosctl.sent_back(self.proj, state, "protocol"), [])
        self.assertEqual(rosctl.sent_back(self.proj, {"approvals": {"literature": {}}}, "literature"), [])
        with mock.patch.object(rosctl, "current_stage", return_value="literature"):
            self.assertIn("SENT THIS BACK: [H01] read Tan 2015 again", quiet(rosctl.main, ["next"])[1])
            with mock.patch.object(rosctl, "run_stage_checks", return_value=rosstages.Report("x")):
                self.assertIn("NEXT ACTION: work in the points", quiet(rosctl.main, ["next"])[1])
                self.write("literature/SEARCH_PROTOCOL.md", "# another protocol\n")
                self.assertIn("NEXT ACTION: rosctl packet literature", quiet(rosctl.main, ["next"])[1])

    def test_a_name_the_registry_misspells_passes_only_with_the_paper_as_proof(self):
        self.write("refs/refs.bib", "@article{k,\n title={T},\n author={Akinbami, L.},\n year={2022},\n doi={10.1/x}\n}\n")

        def check(name="akinbam", similarity="1.000", year="2022", text="ACCESS: full-text\n\nLara J. Akinbami, MD\n", fetched=True):
            self.write(rosctl.rosrefs.LEDGER.as_posix(), "citekey,doi,status,title_similarity,bib_year,registered_year,first_author_bib,first_author_registered,"
                       f"published_doi\nk,10.1/x,metadata_mismatch,{similarity},2022,{year},akinbami,{name},\n")
            self.write("literature/text/k.txt", text)
            if fetched:
                rosctl.record_outputs(self.proj, ["rosctl", "fetch-text", "k"], {})
            return rosctl.check_bib(self.proj)
        rep = check()
        self.assertEqual(rep.blockers, [])
        self.assertIn("the paper's spelling stands", rep.warnings[0])
        for wrong in ({"name": "rahman"}, {"similarity": "0.9"}, {"year": "2019"}, {"text": "ACCESS: full-text\n\nNo name.\n"},
                      {"text": "ACCESS: full-text\n\nLara J. Akinbami, by hand\n", "fetched": False}):
            self.assertIn("the registry has first author", " ".join(check(**wrong).blockers), wrong)

    def test_a_long_query_without_hits_is_no_gap_and_unsaved_hits_are_named(self):
        self.write("ledgers/SEARCH_LOG.csv", "date,source,query,hits,purpose\n2026-12-24,pubmed,one two three four five six seven,0,main\n")
        self.assertIn("a long query found nothing", " ".join(rosctl.stage_literature(self.proj, {}).warnings))
        row = {"hits": "40", "source": "openalex", "raw_output": "r.json"}
        papers = [{"year": "2020", "title": "t", "doi": "10.1/x"}] * 25
        with mock.patch.object(rosctl.rosauto, "run_search", return_value=row) as ran, mock.patch.object(rosctl.rosscreen, "raw_papers", return_value=papers):
            self.assertIn("15 more match and were NOT saved: nobody will screen them. Repeat with --limit 40", quiet(rosctl.main, ["search", "q"])[1])
            quiet(rosctl.main, ["search", "q", "--limit", "40"])
        self.assertEqual(ran.call_args[0][-1], 40)

    def test_an_output_record_nobody_confirmed_blocks_until_the_command_runs_again(self):
        cmd = ["run", "--", sys.executable, "-c", "open('results/a.csv','w').write('a\\n1\\n')"]
        (self.proj / "results").mkdir(exist_ok=True)
        quiet(rosctl.main, cmd)
        self.assertEqual(self.verify()[0], 0)
        ledger = self.proj / rosctl.OUTPUT_MANIFEST
        size, row = ledger.stat().st_size, json.loads(ledger.read_text(encoding="utf-8").splitlines()[-1])
        self.write("results/a.csv", "a\n999\n")
        row["outputs"] = {"results/a.csv": rosctl.sha256_file(self.proj / "results/a.csv")}
        ledger.write_bytes(ledger.read_bytes() + json.dumps(row).encode() + b"\n")  # forged row and mark
        self.write(f"{rosstages.WRITING}/{ledger.name}", str(size))
        self.assertIn("results/a.csv: recorded while rosctl was being stopped", self.verify()[1])
        quiet(rosctl.main, ["run", "--", sys.executable, "-c", "open('results/b.csv','w').write('b\\n1\\n')"])
        code, out = self.verify()
        self.assertEqual((code, "results/a.csv: recorded while" in out, "results/b.csv" in out), (1, True, False), out)
        quiet(rosctl.main, cmd)
        self.assertEqual(self.verify()[0], 0)

    def test_a_made_up_reference_row_is_never_taken_over(self):
        ledger = self.proj / rosctl.rosrefs.LEDGER
        self.write(rosctl.rosrefs.LEDGER.as_posix(), "citekey,status\n")
        rosstages.seal(self.proj, [rosctl.rosrefs.LEDGER.as_posix()])
        size = ledger.stat().st_size
        ledger.write_bytes(ledger.read_bytes() + b"fake2024,verified\n")
        self.write(f"{rosstages.WRITING}/{ledger.name}", str(size))
        self.assertIn("REFERENCE_VERIFICATION.csv was edited outside rosctl", self.verify()[1])

    def test_a_journal_letter_with_an_address_opens_the_revision(self):
        letter = "From: Editorial Office <editor@journal.example>\n\n" + "The reviewers ask for more detail; the date is TBD. " * 5
        for text, opened in ((letter, True), ("# Decision letter\n\n<the decision letter, pasted unchanged>\n" + "word " * 30, False), ("Too short.", False)):
            self.write("review/DECISION_LETTER.md", text)
            self.assertIs(rosstages.decision_letter(self.proj), opened, text[:40])

    def test_a_checklist_command_killed_half_way_can_be_repeated(self):
        add = ["checklist", "add", "protocol", "--text", "confirm that the map matches the paper"]
        with mock.patch.object(rosctl.rosauto, "append_row", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            quiet(rosctl.main, add)
        self.assertIn("has lost its row", self.blockers(rosctl.check_checklist_overrides(self.proj)))
        self.assertEqual(quiet(rosctl.main, add)[0], 0)
        self.assertEqual(self.blockers(rosctl.check_checklist_overrides(self.proj)), "")
        self.assertEqual([r["item_id"] for r in rosctl.read_csv(self.proj / rosctl.OVERRIDES)], ["P01"])

    def test_what_is_typed_after_a_no_by_mistake_is_not_saved(self):
        for typed in (["my secret pass phrase", "I APPROVE literature"], ["my secret pass phrase", "", "no"], ["yes", ""]):
            with mock.patch("builtins.input", side_effect=typed):
                out = quiet(lambda: rosctl.send_back(self.proj, "literature", "H01"))[1]
            self.assertFalse((self.proj / rosctl.RETURNED).exists(), typed)
            self.assertIn("never your passphrase", out)
            self.assertEqual("Not saved: the answer was not 'yes'" in out, typed[-1] == "no", typed)

    def test_a_source_text_nobody_fetched_blocks_where_the_reading_is_judged(self):
        self.write("literature/text/k.txt", "ACCESS: full-text\n\nInvented reading.\n")
        state = rosctl.load_state(self.proj)
        for stage in (rosstages.stage_understanding, rosstages.stage_literature):
            self.assertIn("literature/text/k.txt was not produced by `rosctl fetch-text`", " ".join(stage(self.proj, state).blockers))
        rosctl.record_outputs(self.proj, ["rosctl", "fetch-text", "k"], {})
        self.assertEqual(rosctl.check_source_origin(self.proj).blockers, [])
        self.write("literature/text/k.txt", "ACCESS: full-text\n\nInvented reading, changed.\n")
        self.assertEqual(len(rosctl.check_source_origin(self.proj).blockers), 1)

    def test_a_stage_whose_checks_fail_can_be_sent_back_with_reasons(self):
        with mock.patch.object(rosctl, "approval_refusal", return_value=""), mock.patch("builtins.input", side_effect=["read the three papers", "", "yes"]):
            self.assertEqual(quiet(rosctl.main, ["approve", "literature"])[0], 1)
        self.assertIn("[checks] read the three papers", rosctl.sent_back(self.proj, rosctl.load_state(self.proj), "literature")[0])

    def test_every_point_of_the_newest_return_is_shown_and_older_ones_are_counted(self):
        def back(*points):
            with mock.patch("builtins.input", side_effect=[*points, "", "yes"]):
                quiet(lambda: rosctl.send_back(self.proj, stage, "H01"))
        stage = rosctl.current_stage(rosctl.load_state(self.proj))
        with mock.patch.object(rosctl, "packet_fingerprint", return_value="a" * 64):
            back("an old point here")
        back(*(f"point number {i} here" for i in range(12)))
        out = quiet(rosctl.main, ["next"])[1]
        self.assertEqual([out.count(f"point number {i} here") for i in range(12)], [1] * 12)
        self.assertNotIn("an old point here", out)
        self.assertIn("(1 older point(s) from earlier rounds: review/RETURNED.md)", out)

    def test_the_verdict_and_the_table_of_closest_works_agree(self):
        def found(verdict, overlap="direct"):
            rep = rosctl.Report("literature")
            rosstages._check_verdict(self.proj, verdict, [{"citekey": "dewit2010", "overlap_with_us": overlap}], rep, rep.block)
            return " ".join(rep.blockers)
        near = "# V\n\n## Closest work\n\nThe nearest is [@dewit2010].\n"
        self.assertEqual(found(near), "")
        self.assertIn("@dewit2010 closest work, but", found(near, "none"))
        self.assertIn("@gone2011 closest work, but", found(near.replace("dewit2010", "gone2011")))
        for text, wrong in (("This is the first study ever of it.", True), ("Nobody has done it before.", True), ("It has never been studied.", True),
                            ("To our knowledge no study has compared them.", False), ("The search found that no study has compared them.", False),
                            ("The first step is a plain rule.", False)):
            self.assertEqual("a search cannot prove it" in found(f"# V\n\n## Verdict\n\n{text}\n"), wrong, text)

    def test_papers_found_through_citations_without_a_decision_are_named(self):
        self.write("ledgers/SNOWBALL_CANDIDATES.csv", "candidate_id,title,doi,in_refs_bib,screening_decision\n"
                   "1,Near one,10.1/A,no,\n2,Ours,10.1/b,yes,\n3,Decided,10.1/c,no,exclude\n4,Logged,10.1/d,no,\n")
        self.write("ledgers/SCREENING_LOG.csv", "record_id,title,doi\nR1,Logged,10.1/D\n")
        warned = " ".join(rosctl.stage_literature(self.proj, {}).warnings)
        self.assertIn("1 paper(s) found through citations have no decision (first: 'Near one')", warned)

    def screening(self, *rows):
        head = ",".join(rosstages.rosscreen.SCREENING_HEADER) + "\n"
        self.write("ledgers/SCREENING_LOG.csv", head + "".join(f"R{i:05d},{r}\n" for i, r in enumerate(rows, 1)))

    def test_screening_left_out_or_a_full_text_nobody_saved_is_named(self):
        said = lambda: " | ".join((r := rosstages.rosscreen.check_screening(self.proj)).warnings + r.blockers)
        self.write("ledgers/SEARCH_LOG.csv", "date,source,query,hits\n2026-01-01,openalex,rice,12\n")
        self.assertIn("no screening log", said())
        self.write("refs/refs.bib", "@article{a2020,\n title={A},\n doi={10.1/A}\n}\n@article{b2020,\n title={B},\n doi={10.1/b}\n}\n")
        self.write("literature/text/b2020.txt", "ACCESS: full-text\n\nText.\n")
        self.screening("A,10.1/a,2020,x,full_text,include,,,", "B,10.1/b,2020,x,full_text,include,,,")
        self.assertIn("1 record(s) judged on a full text that is not saved here (R00001)", said())
        self.assertNotIn("no screening log", said())

    def test_the_note_too_says_that_only_the_title_was_read(self):
        row = "10.1/{},2020,x,title_abstract,exclude,{},,{}"
        self.screening("A," + row.format("a", "title shows no crop", ""), "B," + row.format("b", "other subject", "judged by title only"),
                       "C," + row.format("c", "abstract read: other crop", ""))
        self.assertIn("2 record(s) excluded on the title alone (R00001, R00002", " ".join(rosstages.rosscreen.check_screening(self.proj).warnings))

    def test_an_old_flow_file_with_other_full_text_counts_is_refused(self):
        self.screening("A,10.1/a,2020,x,title_abstract,include,,,")
        flow = rosstages.rosscreen.write_prisma_flow(self.proj)[0]
        text = flow.read_text(encoding="utf-8")
        self.assertNotIn("disagrees", self.blockers(rosstages.rosscreen.check_screening(self.proj)))
        flow.write_text(text.replace("| Full-text assessed | 0 |", "| Full-text assessed | 27 |"), encoding="utf-8")
        self.assertIn("count for 'Full-text assessed' disagrees", self.blockers(rosstages.rosscreen.check_screening(self.proj)))
        approved = rosstages.rosscreen.check_screening(self.proj, True)
        self.assertEqual((approved.blockers, any("Full-text assessed" in w for w in approved.warnings)), ([], True))

    def test_the_examiners_word_on_an_answer_is_not_the_answer(self):
        said = lambda: self.blockers(rosstages.stage_understanding(self.proj, rosctl.load_state(self.proj)))
        exam = "Q1: Why?\nA1: Because the soil dries out first.\n\n## Examiner\n- A1: Good.\n"
        self.write("review/PRE_REVIEW_understanding.md", exam)
        self.assertNotIn("have fewer than", said())
        self.write("review/PRE_REVIEW_understanding.md", exam.replace("Because the soil dries out first.", "Yes."))
        self.assertIn("1 answer(s) have fewer than", said())

    def test_only_the_source_marked_abstract_only_is_called_stale(self):
        for k in ("a2020", "b2020"):
            self.write(f"literature/text/{k}.txt", "ACCESS: full-text\n\nText.\n")
        said = lambda line: " ".join(w for w in (self.write("understanding/UNDERSTANDING.md", line), rosstages.stage_understanding(
            self.proj, rosctl.load_state(self.proj)))[1].warnings if "says that only the abstract" in w)
        self.assertRegex(said("- Yield falls [@a2020]; heat adds to it [@b2020, abstract only].\n"), r"abstract of b2020 was read")
        self.assertRegex(said("- Only the abstract of @a2020 was read. Heat adds to it [@b2020].\n"), r"abstract of a2020 was read")

    def test_several_verdicts_in_one_review_are_all_shown(self):
        body = "Reviewer: Rahim Khan\n\nVerdict: proceed\n\n" + " ".join(f"word{i}" for i in range(200))
        for more, shown in (("", False), ("\n\nVerdict: proceed\n", False), ("\n\n> Verdict: revise\n", True), ("\n\nVerdict: revise\n", True)):
            self.write("review/PRE_REVIEW_literature.md", body + more)
            rep = rosstages.check_pre_review(self.proj, "literature")
            self.assertEqual("holds 2 verdicts, from top to bottom: proceed, revise" in " ".join(rep.warnings), shown, more)
            self.assertNotIn("needs 'Verdict: proceed'", self.blockers(rep))

    def test_a_wrong_number_in_the_verdict_is_named(self):
        self.write("literature/text/dewit2010.txt", "ACCESS: full-text\n\nThe tau was 0.62 in 39 sites.\n")
        def warned(text):
            rep = rosctl.Report("literature")
            rosstages._check_verdict(self.proj, text, [], rep, rep.block)
            return " ".join(rep.warnings)
        self.assertEqual(warned("They found 0.62 [@dewit2010] (literature/text/dewit2010.txt line 210)."), "")
        for cited in ("[@dewit2010]", "(literature/text/dewit2010.txt:L5)"):
            self.assertIn("1 number(s) are not in the saved text", warned(f"They found 0.92 {cited}."), cited)

    def test_a_number_said_to_be_computed_is_not_asked_for_again(self):
        self.assertEqual(rosstages.numbers_not_in("more than the product (24 x 20 = 480) suggests", "24 sites, 20 years"), [])
        self.assertEqual(rosstages.numbers_not_in("2.67, computed here from the bound", "a bound"), [])
        self.assertEqual(rosstages.numbers_not_in("yield fell by 480 kg", "24 sites, 20 years"), ["480"])

    def test_one_paper_has_one_decision(self):
        a, b = "Yield 2014-2017,10.1/A,2020,x,title_abstract", "Yield 2014\u20132017,,2020,y,title_abstract"
        for first, second, wrong in (("include,", "include,", True), ("exclude,other crop", "include,", True), ("exclude,other crop", "exclude,other crop", False),
                                     ("include,", "duplicate,of R1", False)):
            self.screening(f"{a},{first},,", f"{b},{second},,")
            self.assertEqual("are the same paper" in self.blockers(rosstages.rosscreen.check_screening(self.proj)), wrong, (first, second))
        self.screening(f"{a},include,,,", f"{b},include,,,")
        self.assertIn("are the same paper", " ".join(rosstages.rosscreen.check_screening(self.proj, approved=True).warnings))

    def test_the_flow_counts_as_read_in_full_only_what_was(self):
        self.screening("A,10.1/a,2020,x,title_abstract,include,,,", "B,10.1/b,2020,x,full_text,include,,,", "C,10.1/c,2020,x,full_text,exclude,no data,,")
        counts = rosstages.rosscreen.prisma_counts(self.proj)
        self.assertEqual((counts["included"], counts["ft_assessed"], counts["ta_included"]), (2, 2, 1))
        self.assertIn("1 study(ies) are included on title and abstract only", " ".join(rosstages.rosscreen.check_screening(self.proj).warnings))

    def test_a_range_does_not_turn_duplicates_into_included_papers(self):
        self.screening("A,10.1/a,2020,x,title_abstract,pending,,,", "A,10.1/a,2020,y,dedup,duplicate,of R00001,,")
        code, out = quiet(rosctl.main, ["screen", "decide", "--id", "R00001-R00002", "--decision", "include"])
        self.assertEqual((code, "R00002 is marked as a duplicate" in out), (2, True), out)
        self.assertEqual(quiet(rosctl.main, ["screen", "decide", "--id", "R00002", "--decision", "include"])[0], 0)

    def test_screen_show_prints_the_abstracts_of_pending_records(self):
        self.screening("A,10.1/A,2020,x,title_abstract,pending,,,", "B,10.1/b,2020,x,title_abstract,exclude,other crop,,", "C,,2020,x,title_abstract,pending,,,")
        answer = json.dumps({"results": [{"doi": "https://doi.org/10.1/a", "abstract_inverted_index": {"Maize": [0], "fell": [1]}}]})
        with mock.patch.object(rosctl.rosrefs, "http_fetch", return_value=(200, answer)) as asked:
            code, out = quiet(rosctl.main, ["screen", "show"])
        self.assertEqual((code, "Maize fell" in out, "R00002" in out, out.count("no abstract at OpenAlex")), (0, True, False, 1), out)
        self.assertIn("doi%3A10.1%2Fa&", asked.call_args[0][0])
        with mock.patch.object(rosctl.rosrefs, "http_fetch", return_value=(503, "")):
            self.assertEqual(quiet(rosctl.main, ["screen", "show", "--id", "R00001"])[0], 1)

    def test_next_never_tells_the_ai_to_write_the_researchers_part(self):
        form = (rosctl.FRAMEWORK_ROOT / "templates/project/understanding/UNDERSTANDING.md").read_text(encoding="utf-8")
        self.write("understanding/UNDERSTANDING.md", form)
        lines = form.splitlines()
        whose = {}
        for i, ln in enumerate(lines, 1):
            if ln.startswith("## "):
                head = ln
            elif "<" in ln and "<!--" not in ln:
                whose[head] = rosctl.next_action(self.proj, "understanding", [f"understanding/UNDERSTANDING.md:{i}: placeholder '<x>'"])["who"]
        self.assertEqual((whose["## In my own words"], whose["## What I do not know yet"], whose["## Core concepts"]), ("researcher", "researcher", "ai"), whose)
        act = rosctl.next_action(self.proj, "understanding", ["review/PRE_REVIEW_understanding.md:48: needs 'Verdict: proceed'"])
        self.assertIn("review/PRE_REVIEW_understanding.md from line 1", " ".join(act["read"]) + "review/PRE_REVIEW_understanding.md from line 1" * (not act["file"]))

    def test_a_long_abstract_keeps_its_end(self):
        text = " ".join(f"w{i}" for i in range(400))
        short = rosstages.rosscreen.shorten(text, "R00001", 150)
        self.assertEqual((short.split()[0], short.split()[-1], "250 words left out" in short, "--id R00001" in short), ("w0", "w399", True, True))
        self.assertEqual(rosstages.rosscreen.shorten(text, "R00001", 400), text)
        self.assertIn("no abstract at OpenAlex", rosstages.rosscreen.shorten("", "R00001", 150))

    def test_an_abstract_only_note_is_old_when_the_full_text_has_come(self):
        self.write("refs/refs.bib", "@article{k1,\n title={T},\n doi={10.1/x}\n}\n")
        self.write("understanding/UNDERSTANDING.md", "# U\n\n## Core concepts\n\n- Yield fell in dry years (abstract read only) [@k1]\n")
        for access, old in (("full-text", True), ("abstract-only", False)):
            self.write("literature/text/k1.txt", f"ACCESS: {access}\n\nText.\n")
            self.assertEqual("its full text is saved now" in " ".join(rosctl.stage_understanding(self.proj, {}).warnings), old, access)

    def test_numbers_are_looked_for_in_the_source(self):
        text = "Yields rose by 38.1% in 1,250 fields; twenty-four sites."
        self.assertEqual(rosstages.numbers_not_in("38.1% of 1250 fields at 24 sites in 2010", text), [])
        self.assertEqual(rosstages.numbers_not_in("83.1% and 99%", text), ["83.1", "99"])

    def test_the_ai_s_own_text_and_the_ai_itself_as_reviewer_are_found(self):
        concepts = "".join(f"- Concept {i}: soil water held in layer {i} limits what a root can take up in dry weeks [@k{i}]\n" for i in range(9))
        plain = re.sub(r" \[@k\d\]", "", concepts)
        text = f"# U\n\n## Core concepts\n\n{concepts}\n## In my own words\n\n{plain}\n"
        self.assertEqual(rosstages.copied_from(self.proj, plain, text.replace(plain, " ")), "another section of the same file")
        self.write("notes/options.md", plain)
        self.assertEqual(rosstages.copied_from(self.proj, plain), "notes/options.md")
        (self.proj / "notes/options.md").unlink()
        self.write("literature/NOVELTY_VERDICT.md", plain)
        self.assertEqual(rosstages.copied_from(self.proj, plain), "literature/NOVELTY_VERDICT.md")
        rosstages.log_ai_use(self.proj, {"timestamp_utc": "2026-12-24T00:00:00Z", "tool": "Claude Code", "model": "claude-opus-5", "purpose": "drafting"})
        for name, blocked in (("simulated examiner, claude-opus-5, same session", True), ("claude-opus-5-5", False), ("A. Person", False),
                              ("Opus 5", True), ("Opus 5.5", False), ("Claude Code", True), ("claude-sonnet-5", False)):
            self.write("review/PRE_REVIEW_literature.md", f"Reviewer: {name}\nVerdict: proceed\n" + " ".join(f"point{i} argued" for i in range(99)))
            found = " ".join(rosstages.check_pre_review(self.proj, "literature").blockers)
            self.assertEqual("already worked on this project" in found, blocked, name)
        for logged, name, blocked in (("claude-sonnet-4-5-20250929", "Claude Sonnet 4.5", True), ("claude-opus-5-6[1m]", "claude-opus-5-6", True),
                                      ("gpt-5", "OpenAI GPT-5", True), ("gpt-5", "gpt-5.5", False)):
            with mock.patch.object(rosstages, "_authoring_ai_rows", return_value=[{"model": logged, "tool": "t"}]):
                self.write("review/PRE_REVIEW_literature.md", f"Reviewer: {name}\nVerdict: proceed\n" + " ".join(f"point{i} argued" for i in range(99)))
                found = " ".join(rosstages.check_pre_review(self.proj, "literature").blockers)
            self.assertEqual("already worked on this project" in found, blocked, (logged, name))

    def test_the_reviewer_is_named_before_the_questions_and_the_hidden_text_before_the_signature(self):
        self.write("review/PRE_REVIEW_literature.md", "**Reviewer:** Prof. Rahman\nVerdict: proceed\n")
        with mock.patch("builtins.input", side_effect=["no", ""]):
            self.assertIn("signed 'Prof. Rahman'. rosctl cannot check", quiet(lambda: rosctl.confirm_checklist(self.proj, "literature"))[1])
        self.assertFalse((self.proj / rosctl.RETURNED).exists())
        self.write("literature/text/k.txt", "see https://doi.org/\u200b10.1/x\b\b\n")
        with mock.patch.object(rosctl, "approval_refusal", return_value=""):
            code, out = quiet(rosctl.main, ["ack-injection", "literature/text/k.txt"])
        self.assertEqual((code, "in 1 place(s), first in line 1" in out, "only data" in out, "2 x U+0008" in out), (0, True, True, True), out)

    def test_a_run_killed_before_its_row_was_recorded_accuses_nobody(self):
        run = lambda: quiet(rosctl.main, ["run", "--", sys.executable, "-c", "print(1)"])
        for rel, first in (("ledgers/RUN_LOG.csv", True), ("ledgers/RUN_LOG.csv", False)):
            real = rosstages.seal
            with mock.patch.object(rosstages, "seal", side_effect=KeyboardInterrupt):  # killed in the gap
                with self.assertRaises(KeyboardInterrupt):
                    run()
            self.assertIs(rosstages.seal, real)
            code, out = self.verify()
            self.assertEqual((code, "was stopped while it wrote ledgers/RUN_LOG.csv" in out), (0, True), out)
            rows = len(rosctl.read_csv(self.proj / rel))
            run()
            code, out = self.verify()
            self.assertEqual((code, "was stopped while" in out, len(rosctl.read_csv(self.proj / rel))), (0, False, rows + 1), out)
            self.assertIn("a row was taken over", out)  # the researcher sees it until the next approval
            self.assertEqual(list((self.proj / rosstages.WRITING).iterdir()), [])
        with mock.patch.object(rosstages, "seal", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            run()
        path = self.proj / "ledgers/RUN_LOG.csv"
        path.write_text(path.read_text(encoding="utf-8").replace("print(1)", "print(2)"), encoding="utf-8")  # an older row edited
        self.assertIn("RUN_LOG.csv was edited outside rosctl", self.verify()[1])
        run()
        self.assertIn("RUN_LOG.csv was edited outside rosctl", self.verify()[1])

    def approved(self, stage):
        rosctl.record_approval(self.proj, rosctl.load_state(self.proj), stage, "t", checklist=rosctl.human_controls(self.proj, stage))

    def test_an_approval_taken_back_does_not_return_with_an_old_state_file(self):
        self.approved("literature")
        state = self.proj / rosctl.STATE_FILE
        old = state.read_text(encoding="utf-8")
        self.assertEqual(quiet(rosctl.main, ["change", "PROPOSAL.md", "--reason", "two sources were replaced by others"])[0], 0)
        state.write_text(old, encoding="utf-8")
        code, out = self.verify()
        self.assertEqual((code, "literature approval was taken back" in out), (1, True), out)
        quiet(rosctl.main, ["gate", "literature"])
        self.assertNotIn("literature", rosctl.load_state(self.proj)["approvals"])
        self.approved("literature")  # a new decision counts again
        self.assertNotIn("taken back", self.verify()[1])

    def test_a_gate_does_not_write_over_what_another_command_did_meanwhile(self):
        self.approved("literature")
        real = rosctl.run_stage_checks

        def meanwhile(root, state, stage):
            rep = real(root, state, stage)
            quiet(rosctl.main, ["change", "PROPOSAL.md", "--reason", "two sources were replaced by others"])
            return rep

        with mock.patch.object(rosctl, "run_stage_checks", side_effect=meanwhile):
            self.assertEqual(quiet(rosctl.main, ["gate", "intake"])[0], 1)
        state = rosctl.load_state(self.proj)
        self.assertEqual((state["approvals"], "intake" in state["passed"], "blocked" in state), ({}, False, False))

    def test_a_lost_change_row_comes_back_from_the_manifest(self):
        self.write("PROPOSAL.md", "x\n")
        quiet(rosctl.main, ["change", "PROPOSAL.md", "--reason", "the question became narrower after reading"])
        path = self.proj / rosctl.CHANGE_LOG
        whole = path.read_text(encoding="utf-8")
        path.write_text(whole.splitlines()[0] + "\n", encoding="utf-8")
        quiet(rosctl.main, ["change", "--reason", "nothing new since the last change"])
        self.assertEqual(path.read_text(encoding="utf-8"), whole)

    def test_a_review_that_says_proceed_and_must_change_is_pointed_out(self):
        text = "Reviewer: A. Person\nVerdict: proceed\n" + " ".join(f"point{i} is argued here" for i in range(60))
        self.write("review/PRE_REVIEW_literature.md", text)
        said = lambda: [w for w in rosstages.check_pre_review(self.proj, "literature").warnings if "must change" in w]
        self.assertEqual(said(), [])
        self.write("review/PRE_REVIEW_literature.md", text + "\n## What must change\n1. The search.\n")
        self.assertEqual(len(said()), 1)

    def test_an_unread_close_work_and_title_only_exclusions_are_named(self):
        rep = rosstages.Report("x")
        rows = [{"citekey": "near1", "overlap_with_us": "partial"}, {"citekey": "near2", "overlap_with_us": "direct"},
                {"citekey": "far", "overlap_with_us": "none"}]
        self.write("literature/text/near2.txt", "ACCESS: abstract-only\n\nWhat they found.\n")
        rosstages._check_closest_numbers(self.proj, rows, rep)
        self.assertIn("only the abstract of near2 was read", rep.warnings[0])
        self.assertEqual([w.split("'")[1] for w in rep.warnings[1:]], ["near1"])
        head = ",".join(rosstages.rosscreen.SCREENING_HEADER) + "\n"
        for reason, named in (("Title: another crop", True), ("another crop in the abstract", False)):
            self.write("ledgers/SCREENING_LOG.csv", head + f"R00001,X,10.1/x,2020,openalex,title_abstract,exclude,{reason},,\n")
            self.assertEqual(any("on the title alone" in w for w in rosstages.rosscreen.check_screening(self.proj).warnings), named)

    def test_migrate_names_a_damaged_state_file(self):
        (self.proj / rosctl.STATE_FILE).write_text('{"version": 3, "passed": {', encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            code = quiet(rosctl.main, ["migrate"])[0]
        out = err.getvalue()
        self.assertEqual((code != 0, "it is damaged" in out, "Traceback" in out), (True, True, False), out)

    def test_pins_of_indirect_packages_have_a_place(self):
        self.write("requirements.txt", "-c constraints.txt\nnumpy==2.1.0\n")
        said = lambda: " ".join(rosctl.check_environment(self.proj).blockers)
        self.assertIn("'-c constraints.txt' is not pinned", said())  # the file is missing
        self.write("constraints.txt", "joblib==1.4.2\nthreadpoolctl\n")
        self.assertIn("constraints.txt line 'threadpoolctl' is not pinned", said())
        self.write("constraints.txt", "joblib==1.4.2\n")
        self.assertNotIn("not pinned", said())
        self.assertIn("dependency 'joblib' (pypi) not verified", said())

    def test_a_registry_that_gives_no_answer_accuses_no_package(self):
        self.write("requirements.txt", "wrapt==1.17.0\n")
        for status, said in (("error_bad_response", "gave no usable answer"), ("not_found", "possible hallucinated")):
            self.write(rosctl.rosrefs.DEP_LEDGER.as_posix(), f"package,ecosystem,status\nwrapt,pypi,{status}\n")
            self.assertIn(said, " ".join(rosctl.check_environment(self.proj).blockers))

    def test_rosctl_leaves_no_untracked_lock(self):
        subprocess.run(["git", "init", "-q"], cwd=self.proj, check=True)
        with rosctl.file_lock(self.proj / rosctl.STATE_FILE), rosctl.file_lock(self.proj / "ledgers/RUN_LOG.csv"):
            pass
        seen = subprocess.run(["git", "status", "--short", "-uall"], cwd=self.proj, capture_output=True, text=True).stdout
        self.assertNotIn(".lock", seen)
        ignored = subprocess.run(["git", "check-ignore", "uv.lock", "renv.lock", "poetry.lock"], cwd=self.proj, capture_output=True, text=True)
        self.assertEqual(ignored.stdout, "")

    def test_the_same_checklist_item_is_not_added_twice(self):
        add = ["checklist", "add", "protocol", "--text", "confirm that the map matches the paper"]
        quiet(rosctl.main, add)
        code, out = quiet(rosctl.main, add)
        self.assertEqual((code, "already on the protocol checklist as P01" in out), (0, True), out)
        self.assertEqual([i for i, _ in rosctl.effective_checklist(self.proj, "protocol") if i.startswith("P")], ["P01"])
        self.assertIn("add P02", quiet(rosctl.main, [*add[:4], "confirm that the table matches the paper"])[1])

    def test_two_checklist_items_added_at_once_both_stay(self):
        texts = [f"confirm that map number {i} matches the paper" for i in range(6)]
        cmds = [subprocess.Popen([sys.executable, str(Path(rosctl.__file__)), "checklist", "add", "protocol", "--text", t],
                                 cwd=self.proj, stdout=subprocess.DEVNULL) for t in texts]
        self.assertEqual([c.wait() for c in cmds], [0] * 6)
        self.assertEqual({t for _, t in rosctl.effective_checklist(self.proj, "protocol")} & set(texts), set(texts))


if __name__ == "__main__":
    unittest.main()
