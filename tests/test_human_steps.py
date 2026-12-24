"""What a separate session playing the researcher got past in finished projects (2026-12-24)."""

from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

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
        saved = {rel: (self.proj / rel).read_text(encoding="utf-8") for rel in (rosctl.MANIFEST, "ledgers/RUN_LOG.csv")}
        quiet(rosctl.main, ["run", "--", sys.executable, "-c", "raise SystemExit(4)"])
        for rel, text in saved.items():
            (self.proj / rel).write_text(text, encoding="utf-8")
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


if __name__ == "__main__":
    unittest.main()
