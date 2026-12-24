"""P13: the proposal optimisation loop, the SHA-256 approval lock, dataset discovery and the P11 carry-overs.

Every test protects one promise to the owner: nothing reaches the protocol that the owner did not approve in exactly
this form, no suggestion claims evidence it cannot quote, and no BLOCKER/MAJOR suggestion is waved through in bulk.
"""

from __future__ import annotations

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_access import AccessCase, KEY, LONG, api, fake_pdf, files  # noqa: E402  (AccessCase has no tests)
import test_e2e  # noqa: E402  (module import: its TestEndToEnd is not collected twice)
from test_e2e import EXAMPLE, SUGGESTION_REPORT, SUGGESTIONS_CSV, quiet, rosctl  # noqa: E402
from test_rosctl import ProjectCase  # noqa: E402

import roschecks  # noqa: E402  (bin/ is on sys.path via test_rosctl)

rosloop, rosdata, rosaccess = rosctl.rosloop, rosctl.rosdata, rosctl.rosaccess
HEAD = "id,severity,area,suggestion,why,evidence_citekey,quote,label,owner_decision,owner_note\n"
QUOTE = "transfer across sites without any loss of predictive skill"
DATA_LOG = "timestamp_utc,source,query,hits,raw_output,outcome,note\n20261129T000000,zenodo,q,3,r.json,ok,\n"


def read_rows(path: Path):
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


class LoopCase(test_e2e.TestEndToEnd):
    """A project whose literature stage the owner has approved: where the proposal loop runs."""

    def setUp(self):
        super().setUp()
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))
        self.s_understanding(); self.approve("understanding")
        self.s1_literature(); self.approve("literature")

    def test_full_pipeline_s0_to_s10_then_fault_injection(self):
        """Inherited e2e test; already covered by test_e2e."""

    def round_b(self, suggestions=SUGGESTIONS_CSV, report=SUGGESTION_REPORT, data_log=DATA_LOG):
        self.write(rosloop.SUGGESTIONS, suggestions)
        self.write("proposal/SUGGESTION_REPORT_r1.md", report)
        if data_log:
            self.write(rosdata.SEARCH_LOG, data_log)

    def approve_proposal(self, minor=("S2",)):
        return rosctl.record_proposal_approval(self.proj, rosctl.load_state(self.proj), "t", list(minor))

    def lock(self) -> str:
        rep = rosloop.check_proposal_lock(self.proj, rosctl.load_state(self.proj), rosctl.read_manifest(self.proj)[0])
        return "\n".join(rep.blockers)

    def findings(self) -> str:
        return "\n".join(rosloop.proposal_findings(self.proj, rosctl.load_state(self.proj),
                                                   rosctl.read_manifest(self.proj)[0])[0].blockers)

    def rounds(self):
        return read_rows(self.proj / rosloop.ROUNDS)


class TestApprovalLock(LoopCase):
    def test_protocol_waits_for_the_owner_to_approve_the_proposal_so_unreviewed_plans_never_freeze(self):
        self.round_b()
        self.assertIn("PROPOSAL.md is not approved", self.lock())
        code, out = quiet(rosctl.main, ["gate", "protocol"])
        self.assertEqual(code, 1)
        self.assertIn("rosctl approve proposal", out)
        self.assertEqual(self.approve_proposal(), 1)
        self.assertEqual(self.lock(), "")
        row = self.rounds()[-1]
        self.assertEqual((row["round"], row["event"], row["report"]), ("1", "approve", "proposal/SUGGESTION_REPORT_r1.md"))
        self.assertEqual(row["proposal_sha256"], rosctl.sha256_file(self.proj / "PROPOSAL.md"))

    def test_one_changed_byte_voids_the_approval_reopens_the_round_and_needs_a_new_approval(self):
        self.round_b()
        self.approve_proposal()
        (self.proj / "PROPOSAL.md").write_text(EXAMPLE.read_text(encoding="utf-8") + " ", encoding="utf-8")
        lock = self.lock()
        self.assertIn("PROPOSAL.md changed after the owner approved round 1", lock)
        self.assertIn("round 2 is open", lock)
        code, out = quiet(rosctl.main, ["change", "PROPOSAL.md", "--reason", "tightened the gap statement wording"])
        self.assertEqual(code, 0, out)
        self.assertIn("round 2 is open", out)
        self.assertNotIn("proposal_approval", rosctl.load_state(self.proj))
        self.assertEqual([(r["round"], r["event"]) for r in self.rounds()], [("1", "approve"), ("2", "reopen")])
        self.assertEqual(self.approve_proposal(minor=()), 2)
        self.assertEqual(self.lock(), "")

    def test_edit_without_rosctl_change_is_logged_as_a_reopened_round_at_the_next_approval(self):
        self.round_b()
        self.approve_proposal()
        (self.proj / "PROPOSAL.md").write_text(EXAMPLE.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        self.assertEqual(self.approve_proposal(minor=()), 2)
        self.assertEqual([(r["round"], r["event"]) for r in self.rounds()],
                         [("1", "approve"), ("2", "reopen"), ("2", "approve")])

    def test_changing_an_owner_decision_after_approval_voids_it(self):
        self.round_b()
        self.approve_proposal()
        path = self.proj / rosloop.SUGGESTIONS
        path.write_text(path.read_text(encoding="utf-8").replace("modify,added as a robustness", "reject,added as a robustness"), encoding="utf-8")
        self.assertIn("proposal/SUGGESTIONS.csv changed after the owner approved round 1", self.lock())

    def test_approval_typed_into_state_or_ledger_by_hand_is_rejected(self):
        self.round_b()
        self.approve_proposal()
        state = rosctl.load_state(self.proj)
        good = dict(state["proposal_approval"])
        state["proposal_approval"]["manifest"] = "0" * 64
        rosctl.save_state(self.proj, state)
        self.assertIn("no matching STAGE_MANIFEST entry", self.lock())
        state["proposal_approval"] = good
        rosctl.save_state(self.proj, state)
        ledger = self.proj / rosloop.ROUNDS
        ledger.write_text(ledger.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
        self.assertIn("has no approve row for round 1", self.lock())

    def test_accepted_corrections_must_be_in_the_proposal_before_it_is_locked(self):
        rows = HEAD + "S1,BLOCKER,gap,Drop the claim,Already done,,,INFERRED,accept,the gap claim goes\n"
        self.round_b(rows)
        report = rosloop.latest_report(self.proj)
        judged = rosctl.sha256_file(self.proj / "PROPOSAL.md")[:12]
        report.write_text(report.read_text(encoding="utf-8") + f"\nJudged: PROPOSAL.md sha256 {judged}\n", encoding="utf-8")
        found = lambda: " ".join(rosloop.proposal_findings(self.proj, rosctl.load_state(self.proj), rosctl.read_manifest(self.proj)[0])[0].blockers)
        self.assertIn("accepted 1 BLOCKER/MAJOR suggestion(s) (S1), but PROPOSAL.md is still the text", found())
        with (self.proj / "PROPOSAL.md").open("a", encoding="utf-8") as fh:
            fh.write("\nThe claim is gone.\n")
        self.assertNotIn("still the text", found())
        self.round_b(rows.replace("accept,the gap claim goes", "accept,ok ok ok"))
        self.assertIn("3 different words", found())
        self.round_b(rows)
        sha = rosctl.sha256_file(self.proj / "PROPOSAL.md")
        with mock.patch.object(rosctl, "approval_refusal", return_value=""):
            for said, want in ((["not all"], 1), (["all in", f"I APPROVE proposal {sha[:12]}"], 0)):
                with mock.patch("builtins.input", side_effect=said):
                    code, out = quiet(rosctl.main, ["approve", "proposal"])
                self.assertEqual(code, want, out)
                self.assertIn("S1 BLOCKER: Drop the claim", out)

    def test_owner_approval_command_needs_a_human_literature_approval_and_the_exact_sha_phrase(self):
        self.round_b()
        code, out = quiet(rosctl.main, ["approve", "proposal"])  # the test runner has no TTY: agents are refused
        self.assertEqual(code, 3, out)
        sha = rosctl.sha256_file(self.proj / "PROPOSAL.md")
        with mock.patch.object(rosctl, "approval_refusal", return_value=""):
            with mock.patch("builtins.input", side_effect=["no"]):  # MINOR rows not acknowledged: nothing recorded
                self.assertEqual(quiet(rosctl.main, ["approve", "proposal"])[0], 1)
            with mock.patch("builtins.input", side_effect=["ack", "all in", "I APPROVE proposal"]):
                code, out = quiet(rosctl.main, ["approve", "proposal"])
            self.assertEqual(code, 1, out)
            self.assertNotIn("proposal_approval", rosctl.load_state(self.proj))
            with mock.patch("builtins.input", side_effect=["ack", "all in", f"I APPROVE proposal {sha[:12]}"]):
                code, out = quiet(rosctl.main, ["approve", "proposal"])
            self.assertEqual(code, 0, out)
            self.assertEqual(rosctl.load_state(self.proj)["proposal_approval"]["sha256"], sha)
            self.assertEqual(read_rows(self.proj / rosloop.SUGGESTIONS)[1]["owner_decision"], rosloop.BULK_ACK)
            state = rosctl.load_state(self.proj)
            state["approvals"].pop("literature")
            state.pop("proposal_approval")
            rosctl.save_state(self.proj, state)
            code, out = quiet(rosctl.main, ["approve", "proposal"])
            self.assertEqual(code, 1)
            self.assertIn("before the literature stage is approved", out)
            state["approvals"]["literature"] = {"at": "x"}
            self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8").replace("**Proposal track:** B", "**Proposal track:** A"))
            rosctl.save_state(self.proj, state)
            code, out = quiet(rosctl.main, ["approve", "proposal"])
            self.assertEqual(code, 1, out)
            self.assertIn("but this project is Track B", out)


class TestSuggestions(LoopCase):
    def test_blocker_and_major_need_the_owners_own_decision_while_minor_rows_can_be_acknowledged_in_bulk(self):
        self.round_b(HEAD + "S1,BLOCKER,gap,Drop claim,Already done,,,INFERRED,,\n"
                     "S2,MAJOR,method,Add arm,Confounded,,,INFERRED,accept,\n"
                     "S3,MINOR,impact,Name users,Editors ask,,,HYPOTHESIS,,\n")
        found = self.findings()
        self.assertEqual(found.count("cannot be acknowledged in bulk"), 2, found)
        self.round_b(HEAD + "S1,BLOCKER,gap,Drop claim,Already done,,,INFERRED,accept,the gap claim goes\n"
                     "S2,MAJOR,method,Add arm,Confounded,,,INFERRED,accept,added a year arm\n"
                     "S3,MINOR,impact,Name users,Editors ask,,,HYPOTHESIS,,\n")
        rep, pending = rosloop.proposal_findings(self.proj, rosctl.load_state(self.proj), rosctl.read_manifest(self.proj)[0])
        self.assertEqual((rep.blockers, pending), ([], ["S3"]))
        self.assertIn("1 MINOR suggestion(s) have no decision", self.lock())
        self.approve_proposal(minor=["S3", "S1"])  # a BLOCKER id slipped into the bulk list is ignored
        rows = {r["id"]: r for r in read_rows(self.proj / rosloop.SUGGESTIONS)}
        self.assertEqual((rows["S1"]["owner_decision"], rows["S3"]["owner_decision"]), ("accept", rosloop.BULK_ACK))
        self.assertEqual(self.lock(), "")

    def test_verified_suggestion_needs_a_quote_found_in_the_saved_source_text(self):
        row = "S1,MAJOR,novelty,Cite it,It contradicts H1,{key},{quote},VERIFIED,accept,will discuss it\n"
        self.round_b(HEAD + row.format(key="", quote=""))
        self.assertIn("VERIFIED needs an evidence_citekey and a verbatim quote", self.findings())
        self.round_b(HEAD + row.format(key="work05", quote=QUOTE))
        self.assertIn("quote not found in literature/text/work05.txt", self.findings())
        self.write("literature/text/work05.txt", f"ACCESS: full-text\nSOURCE: test\n\nThe models {QUOTE}, they report.\n")
        self.assertEqual(self.findings(), "")
        self.round_b(HEAD + row.format(key="nosuchkey", quote=QUOTE))
        self.assertIn("@nosuchkey is not in refs/refs.bib", self.findings())
        self.round_b(HEAD + row.format(key="", quote=QUOTE).replace("VERIFIED", "INFERRED"))
        self.assertIn("a quote needs the evidence_citekey", self.findings())

    def test_unknown_severity_area_or_label_and_missing_columns_are_rejected(self):
        self.round_b(HEAD + "S1,CRITICAL,gap,Drop,Done,,,INFERRED,accept,the gap claim goes\n")
        self.assertIn("severity must be BLOCKER|MAJOR|MINOR", self.findings())
        self.round_b(HEAD + "S1,MAJOR,vibes,Drop,Done,,,INFERRED,accept,the gap claim goes\n")
        self.assertIn("area gap|RQ|method", self.findings())
        self.round_b(HEAD + "S1,MAJOR,gap,Drop,Done,,,PROBABLY,accept,the gap claim goes\n")
        self.assertIn("label VERIFIED|INFERRED|HYPOTHESIS", self.findings())
        self.round_b("id,severity,suggestion\nS1,MAJOR,Drop\n")
        self.assertIn("lacks columns", self.findings())

    def test_report_needs_every_section_and_counter_evidence_beyond_the_proposals_own_references(self):
        self.round_b(report=SUGGESTION_REPORT.replace("## Dataset availability", "## Data"))
        self.assertIn("needs a '## Dataset availability' section", self.findings())
        self.round_b(report=SUGGESTION_REPORT.replace("[@work05]", "[@work00]"))  # work00's DOI is in the proposal
        self.assertIn("cites no work outside the proposal's own references", self.findings())
        self.round_b(report=SUGGESTION_REPORT.replace("One study reports", "none found after queries q10-q12; one "
                                                      "study reports").replace("[@work05]", "[@work00]"))
        self.assertEqual(self.findings(), "")

    def test_dataset_availability_must_be_searched_when_public_data_is_planned(self):
        self.round_b(data_log="")
        self.assertIn("rosctl search-data", self.findings())

    def test_track_conflicts_are_rejected_so_files_cannot_switch_the_rules(self):
        self.assertFalse((self.proj / rosloop.BRIEF).exists(), "a Track B project gets no brief template")
        self.write(rosloop.BRIEF, BRIEF_TEXT)
        self.assertIn("exists but this is a Track B project", self.gate_out("intake"))
        (self.proj / rosloop.BRIEF).unlink()
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8").replace("**Proposal track:** B", "**Proposal track:** A"))
        self.assertIn("says 'Proposal track: A' but this project is Track B", self.gate_out("intake"))
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))
        state = rosctl.load_state(self.proj)
        state["track"] = "A"  # hand edit: no STAGE_MANIFEST entry
        rosctl.save_state(self.proj, state)
        self.assertIn("has no matching STAGE_MANIFEST entry", self.gate_out("intake"))
        state.pop("track")
        rosctl.save_state(self.proj, state)
        self.assertIn("no proposal track recorded", self.gate_out("intake"))
        self.assertIn("Proposal track: A", "\n".join(rosctl.lint_proposal(self._no_track()).blockers))
        self.assertEqual(rosctl.lint_proposal(EXAMPLE).blockers, [])

    def _no_track(self):
        return self.write("proposal/no_track.md", EXAMPLE.read_text(encoding="utf-8").replace("- **Proposal track:** B\n", ""))

    def gate_out(self, stage):
        return quiet(rosctl.main, ["gate", stage])[1]

    def test_only_the_owner_switches_tracks_and_a_switch_resets_every_pass_and_approval(self):
        code, out = quiet(rosctl.main, ["track", "set", "A", "--reason", "no proposal after all"])
        self.assertEqual(code, 3, out)  # the test runner has no TTY: agents are refused
        self.round_b()
        self.approve_proposal()
        before = (self.proj / rosctl.STATE_FILE).read_bytes()
        with mock.patch.object(rosctl, "approval_refusal", return_value=""):
            code, out = quiet(rosctl.main, ["track", "set", "B", "--reason", "the same track again"])
            self.assertEqual((code, "already" in out), (2, True), out)  # nothing is thrown away for nothing
            self.assertEqual((self.proj / rosctl.STATE_FILE).read_bytes(), before)
            code, out = quiet(rosctl.main, ["track", "set", "A", "--reason", "no proposal after all"])
        self.assertEqual(code, 0, out)
        state = rosctl.load_state(self.proj)
        self.assertEqual((state["track"], state["approvals"], state["passed"]), ("A", {}, {}))
        self.assertNotIn("proposal_approval", state)
        entry = [e for e in rosctl.read_manifest(self.proj)[0] if e["event"] == "track"][-1]
        self.assertEqual((entry["track"], entry["previous"]), ("A", "B"))
        self.assertEqual(quiet(rosctl.main, ["track", "set", "C", "--reason", "x y z"])[0], 2)


A_QUOTES = ["random cross-validation overestimated map accuracy in every spatial setting tested",
            "yield forecasts trained on few seasons lost skill when moved to new districts",
            "nested selection exposed optimism that single splits concealed in crop models",
            "spatial blocking changed the tuned hyperparameters and the error estimates",
            "random splits reported errors well below those of the spatial hold-out"]
BRIEF_TEXT = ("# Research brief\n\n## Topic and why it matters\n\n" + "I want to know whether rice yield models "
              "built from satellite and weather data in one part of Bangladesh still work in other agro-ecological "
              "zones, because extension services reuse such models across districts without checking. " * 3
              + "\n\n## Question idea\n\nHow much accuracy is lost when a model moves to a new zone?\n"
              "\n## Data idea\n\nPublic satellite and weather data; yields from the district office.\n"
              "\n## Setting and constraints\n\nBangladesh, one author, no budget.\n\n## Journal idea\n\nunknown\n")


def track_a_draft():
    """The example proposal as a Track A draft: its gap cites [@citekey] with verbatim quotes, not bare DOIs."""
    text = EXAMPLE.read_text(encoding="utf-8").replace("**Proposal track:** B", "**Proposal track:** A")
    start = text.index("Closest works known so far")
    end = text.index("Gap types:")
    lines = "".join(f"\n- Closest work {i}: [@work{i:02d}]: \"{q}\"" for i, q in enumerate(A_QUOTES))
    return text[:start] + "Closest works verified in the literature stage:\n" + lines + "\n\n" + text[end:]


class TestTrackA(LoopCase):
    """Track A end to end: brief -> intake -> understanding -> literature -> drafted PROPOSAL.md -> approve proposal
    -> protocol, with the draft guarded by the full lint, the quotes and the SHA-256 lock instead of intake."""

    TRACK = "A"

    def setUp(self):
        test_e2e.TestEndToEnd.setUp(self)  # skip LoopCase.setUp: Track A starts from the brief, not PROPOSAL.md
        self.assertTrue((self.proj / rosloop.BRIEF).is_file(), "init --track A must copy the brief template")
        self.write(rosloop.BRIEF, BRIEF_TEXT)

    def texts(self):
        for i, q in enumerate(A_QUOTES):
            self.write(f"literature/text/work{i:02d}.txt", f"ACCESS: full-text\nSOURCE: test\n\nThe authors found {q}.\n")
        rosctl.record_outputs(self.proj, ["rosctl", "fetch-text"], {})  # as `rosctl fetch-text` does: a hand-written text blocks

    def test_brief_passes_intake_without_any_proposal_and_the_draft_never_voids_earlier_approvals(self):
        self.assert_gate("intake")  # PROPOSAL.md is still the blank template
        self.assertIn("Is this your own idea", rosctl.packet_text(self.proj, rosctl.load_state(self.proj), "understanding")[0])
        self.s_understanding(); self.approve("understanding")
        self.s1_literature(); self.approve("literature")
        self.texts()
        self.write("PROPOSAL.md", track_a_draft())  # drafted after the literature approval
        self.assertEqual(rosctl.stale_stages(self.proj, rosctl.load_state(self.proj)), [])
        self.assert_gate("literature")
        self.write("PROPOSAL.md", track_a_draft() + "\nOne more sentence of revision.\n")  # rounds before approval
        self.assertEqual(rosctl.stale_stages(self.proj, rosctl.load_state(self.proj)), [])
        code, out = quiet(rosctl.main, ["change", "PROPOSAL.md", "--reason", "revised the drafted gap wording"])
        self.assertEqual(code, 0, out)
        self.assertEqual(sorted(rosctl.load_state(self.proj)["approvals"]), ["literature", "understanding"])
        self.assertIn("PROPOSAL.md is not approved", self.lock())
        self.assertEqual(self.approve_proposal(minor=()), 1)
        self.assertEqual(self.lock(), "")
        self.s2_protocol(); self.approve("protocol")
        self.assertIn("protocol", rosctl.load_state(self.proj)["approvals"])

    def test_draft_must_pass_the_full_lint_and_quote_every_gap_citation(self):
        self.s_understanding(); self.approve("understanding")
        self.s1_literature(); self.approve("literature")
        self.assertIn("placeholder text left", self.findings())  # the blank template is no proposal
        draft = track_a_draft()
        self.write("PROPOSAL.md", draft.replace(f': "{A_QUOTES[0]}"', ""))
        self.assertIn("has no verbatim quote", self.findings())
        self.write("PROPOSAL.md", draft)
        self.assertIn("misquotation or wrong source", self.findings())  # no saved texts yet
        self.texts()
        self.assertEqual(self.findings(), "")
        self.write("PROPOSAL.md", draft.replace("Gap types:", "Also (doi:10.1000/xyz). Gap types:"))
        self.assertIn("cites by DOI only", self.findings())
        self.write("PROPOSAL.md", draft.replace("[@work00]", "[@ghost2020]"))
        self.assertIn("@ghost2020, which is not in refs/refs.bib", self.findings())

    def test_editing_the_brief_after_intake_makes_later_stages_stale(self):
        self.s_understanding(); self.approve("understanding")
        self.write(rosloop.BRIEF, BRIEF_TEXT + "\nThe question now covers aman rice only.\n")
        self.assertIn("understanding", rosctl.stale_stages(self.proj, rosctl.load_state(self.proj)))
        code, out = quiet(rosctl.main, ["change", rosloop.BRIEF, "--reason", "narrowed the question to aman rice"])
        self.assertEqual(code, 0, out)
        self.assertNotIn("understanding", rosctl.load_state(self.proj)["approvals"])

    def test_a_track_a_project_cannot_be_relabelled_b_in_the_proposal(self):
        self.write("PROPOSAL.md", track_a_draft().replace("**Proposal track:** A", "**Proposal track:** B"))
        self.assertIn("says 'Proposal track: B' but this project is Track A", quiet(rosctl.main, ["gate", "intake"])[1])

    def test_untouched_or_missing_brief_blocks_intake(self):
        (self.proj / rosloop.BRIEF).write_text((rosctl.FRAMEWORK_ROOT / rosloop.BRIEF_TEMPLATE).read_text(encoding="utf-8"), encoding="utf-8")
        out = quiet(rosctl.main, ["gate", "intake"])[1]
        self.assertIn("placeholder", out)
        (self.proj / rosloop.BRIEF).unlink()
        self.assertIn("Track A starts from proposal/BRIEF.md", quiet(rosctl.main, ["gate", "intake"])[1])

    def test_the_ai_is_told_to_ask_for_the_idea_and_to_read_the_brief(self):
        todo = json.dumps(rosctl.next_action(self.proj, "intake", ["[brief] proposal/BRIEF.md: placeholder '<x>'"]))
        self.assertIn("ask the RESEARCHER", todo)
        for stage in ("understanding", "literature"):
            listed = [f["path"] for f in rosctl.roscontext.build_reading_manifest(self.proj, stage)["files"]]
            self.assertEqual((rosloop.BRIEF in listed, "PROPOSAL.md" in listed), (True, False), listed)

    def test_a_brief_needs_its_parts_an_open_question_and_no_early_claim(self):
        brief = self.proj / rosloop.BRIEF
        parts = "".join(f"\n## {p.capitalize()}\n\n{{{i}}}\n" for i, p in enumerate(rosloop.BRIEF_PARTS))
        filler = "I would like to learn how interval width changes when samples are small and skewed. "

        def found(question, topic=filler * 5):
            brief.write_text(parts.format(topic, question, "unknown", "one author, three months", "unknown"), encoding="utf-8")
            return " | ".join(rosloop.check_brief(self.proj).blockers)

        self.assertEqual(found("How does the bootstrap compare with the t interval for skewed data?"), "")
        self.assertIn("already holds the answer", found("Why is the bootstrap better than the t interval?"))
        self.assertIn("no reference and no gap claim yet", found("How do they compare?", filler * 5 + "No study exists yet."))
        self.assertIn("no reference and no gap claim yet", found("How do they compare?", filler * 5 + "See 10.1234/fake.5678."))
        brief.write_text("## Question idea\n\n" + "word " * 150, encoding="utf-8")
        self.assertEqual(sum("needs '## " in b for b in rosloop.check_brief(self.proj).blockers), 4)


SEARCH_ROUTES = {
    "api.datacite.org": (200, json.dumps({"meta": {"total": 1778}, "data": [{"attributes": {
        "doi": "10.5281/zenodo.1", "titles": [{"title": "Rice plots"}], "publicationYear": 2026,
        "url": "https://zenodo.org/doi/10.5281/zenodo.1",
        "rightsList": [{"rightsIdentifier": "cc-by-4.0", "rightsUri": "https://creativecommons.org/licenses/by/4.0/"}]}}]})),
    "zenodo.org/api/records": (200, json.dumps({"hits": {"total": 6333, "hits": [{
        "doi": "10.5281/zenodo.2", "metadata": {"title": "Yield data", "publication_date": "2018-02-20",
                                                "license": {"id": "cc-by-4.0"}},
        "links": {"self_html": "https://zenodo.org/records/2"}}]}})),
    "/api/search": (200, json.dumps({"status": "OK", "data": {"total_count": 6008, "items": [{
        "name": "Drought trial", "global_id": "doi:10.7910/DVN/X", "url": "https://doi.org/10.7910/DVN/X",
        "published_at": "2019-09-20T03:46:09Z"}]}})),
}


class TestSearchData(ProjectCase):
    def run_search(self, routes, *extra):
        fetch = api(routes)
        with mock.patch.object(rosctl.rosrefs, "http_fetch", fetch):
            code, out = quiet(rosctl.main, ["search-data", "rice yield", *extra])
        return code, out, fetch

    def test_each_repository_is_queried_logged_and_its_raw_answer_kept(self):
        code, out, _ = self.run_search(SEARCH_ROUTES)
        self.assertEqual(code, 0, out)
        log = read_rows(self.proj / rosdata.SEARCH_LOG)
        self.assertEqual([(r["source"], r["outcome"], r["hits"]) for r in log],
                         [("datacite", "ok", "1778"), ("zenodo", "ok", "6333"), ("dataverse", "ok", "6008")])
        self.assertTrue(all((self.proj / r["raw_output"]).is_file() for r in log))
        cands = read_rows(self.proj / rosdata.CANDIDATES)
        self.assertEqual([(c["identifier"], c["license"]) for c in cands],
                         [("doi:10.5281/zenodo.1", "cc-by-4.0"), ("doi:10.5281/zenodo.2", "cc-by-4.0"),
                          ("doi:10.7910/DVN/X", rosdata.NO_LICENSE)])
        self.assertIn("read its licence", out)

    def test_a_failed_repository_is_logged_and_the_others_still_run_but_all_failing_is_an_error(self):
        code, out, _ = self.run_search({**SEARCH_ROUTES, "zenodo.org/api/records": (503, "")})
        self.assertEqual(code, 0, out)
        self.assertEqual([r["outcome"] for r in read_rows(self.proj / rosdata.SEARCH_LOG)], ["ok", "failed", "ok"])
        code, out, _ = self.run_search({})
        self.assertEqual(code, 1, out)

    def test_omics_data_is_searched_only_when_asked_for(self):
        answer = json.dumps({"count": 1909, "datasets": [{"id": "E-GEOD-6533", "source": "biostudies-arrayexpress",
                                                          "title": "Drought genes in rice", "publicationDate": "20100605"}]})
        code, out, _ = self.run_search({**SEARCH_ROUTES, "omicsdi.org/ws/dataset/search": (200, answer)}, "--source", "omicsdi")
        self.assertEqual(code, 0, out)
        self.assertEqual([(r["source"], r["hits"]) for r in read_rows(self.proj / rosdata.SEARCH_LOG)], [("omicsdi", "1909")])
        row = read_rows(self.proj / rosdata.CANDIDATES)[0]
        self.assertEqual((row["identifier"], row["year"], row["url"]), ("biostudies-arrayexpress:E-GEOD-6533", "2010",
                         "https://www.omicsdi.org/dataset/biostudies-arrayexpress/E-GEOD-6533"))

    def test_no_hits_anywhere_prints_the_collection_fallback(self):
        empty = {"api.datacite.org": (200, '{"meta": {"total": 0}, "data": []}'),
                 "zenodo.org/api/records": (200, '{"hits": {"total": 0, "hits": []}}'),
                 "/api/search": (200, '{"data": {"total_count": 0, "items": []}}')}
        code, out, _ = self.run_search(empty, "--source", "zenodo")
        self.assertEqual(code, 0, out)
        self.assertIn("plan collection", out)
        self.assertEqual([r["source"] for r in read_rows(self.proj / rosdata.SEARCH_LOG)], ["zenodo"])

    def test_the_users_own_dataverse_installation_is_queried_when_configured(self):
        with mock.patch.dict("os.environ", {"ROS_DATAVERSE_URL": "https://dataverse.example.org"}):
            _, _, fetch = self.run_search(SEARCH_ROUTES, "--source", "dataverse")
        self.assertTrue(fetch.calls[0][0].startswith("https://dataverse.example.org/api/search?q=rice%20AND%20yield"))
        with self.assertRaises(ValueError):
            rosctl.rosconfig.validate("dataverse_url", "http://dataverse.example.org")


    def test_every_word_must_match_so_an_absence_of_data_is_not_hidden_by_any_word_hits(self):
        self.assertEqual(rosdata.all_terms("rice  yield plots"), "rice AND yield AND plots")
        self.assertEqual(rosdata.all_terms('"rice yield" OR paddy'), '"rice yield" OR paddy')
        self.assertEqual(rosdata.all_terms("rice"), "rice")


class TestSourceVersion(AccessCase):
    def test_version_is_normalised_and_only_preprint_hosts_are_facts(self):
        label = rosaccess.version_label
        self.assertEqual(label("https://arxiv.org/pdf/1.pdf", "publishedVersion", "openalex"), "preprint (host arxiv.org)")
        self.assertEqual(label("https://www.biorxiv.org/x.pdf", "", "openalex"), "preprint (host biorxiv.org)")
        self.assertEqual(label("https://journals.plos.org/x.pdf", "submittedVersion", "openalex"),
                         "preprint (source-reported: openalex submittedVersion)")
        self.assertEqual(label("https://repo.example.org/a.pdf", "acceptedVersion", "unpaywall"),
                         "accepted (source-reported: unpaywall acceptedVersion)")
        self.assertEqual(label("https://notarxiv.org.example/a.pdf", "", "core"), "unknown")

    def test_saved_text_records_the_version_line(self):
        work = {"best_oa_location": {"pdf_url": "https://arxiv.org/pdf/1.pdf", "version": "submittedVersion"}}
        get = files({"https://arxiv.org/pdf/1.pdf": (200, fake_pdf(LONG))})
        rosctl.rosauto.fetch_text(self.proj, KEY, api({"api.openalex.org": (200, json.dumps(work))}), get)
        self.assertEqual(self.text().splitlines()[2], "VERSION: preprint (host arxiv.org)")

    def test_preprint_copy_warns_only_when_the_host_is_a_preprint_server(self):
        def warnings(version):
            self.write("literature/text/k1.txt", f"ACCESS: full-text\nSOURCE: s\nVERSION: {version}\n\ntext\n")
            rep = rosctl.Report("q")
            roschecks._check_quotes(self.proj, [], ["k1"], rep)
            return rep.warnings
        self.assertIn("read from a preprint copy (arxiv.org)", " ".join(warnings("preprint (host arxiv.org)")))
        self.assertEqual(warnings("preprint (source-reported: openalex submittedVersion)"), [])


class TestReportDedupe(unittest.TestCase):
    def test_one_finding_reached_through_two_reports_is_listed_once(self):
        lines = ["[manuscript] [citations] 'w1' cited from abstract-only text only",
                 "[citations] 'w1' cited from abstract-only text only", "[citations] 'w2' other"]
        self.assertEqual(rosctl.dedupe_findings(lines), [lines[0], lines[2]])


if __name__ == "__main__":
    unittest.main()
