"""P10: journal requirement discovery, submission/REQUIREMENTS.csv, the reporting-guideline registry and declarations.

Every test protects one promise: no journal rule enters the project from memory. A rule the journal sets is quoted
verbatim from a saved page of its guide; a rule it does not set is shown absent from the guide and from real articles;
a guideline version is the one its primary source calls current.
"""

from __future__ import annotations

import csv
import json
import re
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_journal_style import GUIDE, REQ_CSV, REQ_GUIDE, requirement_fixture  # noqa: E402
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

rosreq = rosctl.rosreq
HEAD = ",".join(rosreq.REQ_HEADER) + "\n"
PAGE = "submission/guide/author-guidelines.txt"
POLICY = ("# Editorial policies\n\nData availability\nAll authors must include a data availability statement in the "
          "manuscript. Highlights are mandatory for research papers and must not exceed 85 characters each. ") * 4
EXEMPLAR = ("# A study of soil moisture\n\nAbstract\nWe measured soil moisture across sites. This highlights the role of "
            "drainage in water balance and stresses that the results reveal no single driver.\n"
            # pdftotext wraps prose: a long unpunctuated line, a short sentence line and a lowercase fragment
            "This highlights the role of soil texture and of root depth in the\nThis highlights drainage.\n"
            "highlights the role of drainage\n\n## Methods\n"
            "We sampled 40 plots over two years and modelled the series.\n\n## References\nSmith 2020.\n") * 3


def blockers(rep) -> str:
    return " | ".join(rep.blockers)


class RequirementsCase(ProjectCase):
    def setUp(self):
        super().setUp()
        self.elements = rosreq.load_elements()

    def check(self, rows_csv: str, guides=None, unreadable=(), exemplars=None) -> str:
        rows = list(csv.DictReader(rows_csv.splitlines()))
        return " | ".join(rosreq.check_requirements(rows, guides if guides is not None else {PAGE: POLICY},
                                                    list(unreadable), exemplars or {}, self.elements))

    def only(self, row: str) -> str:
        """Problems of one row, ignoring the coverage of the other seed elements."""
        return " | ".join(p for p in self.check(HEAD + row + "\n").split(" | ") if "no rule for" not in p)


class TestGuidePages(RequirementsCase):
    def test_multi_page_guide_counts_and_the_single_file_guide_still_works(self):
        self.assertEqual(rosreq.guide_files(self.proj), [])
        self.write("submission/guide/ai-policy.html", "<html><h2>Generative AI</h2><p>" + "Declare AI use. " * 20 + "</p></html>")
        self.write("submission/guide/author-guidelines.txt", POLICY)
        self.write("submission/guide/SOURCES.csv", "file,url\nx,y\n" * 40)
        rels = [p.relative_to(self.proj).as_posix() for p in rosreq.guide_files(self.proj)]
        self.assertEqual(rels, ["submission/guide/ai-policy.html", "submission/guide/author-guidelines.txt"])
        texts = rosreq.readable_texts(self.proj, rosreq.guide_files(self.proj))
        self.assertIn("# Generative AI", texts["submission/guide/ai-policy.html"])  # <h2> kept as a heading line
        self.assertNotIn("[E72]", blockers(rosctl.stage_submission(self.proj, {})))
        for p in list((self.proj / "submission/guide").iterdir()):
            p.unlink()
        self.assertIn("[E72]", blockers(rosctl.stage_submission(self.proj, {})))
        self.write("submission/GUIDE_FOR_AUTHORS.txt", GUIDE)  # v2 single file
        self.assertNotIn("[E72]", blockers(rosctl.stage_submission(self.proj, {})))

    def test_profile_limits_are_cross_checked_against_every_saved_page(self):
        self.write("submission/guide/limits.txt", GUIDE)
        self.write("submission/guide/policies.txt", POLICY)
        guides = rosreq.readable_texts(self.proj, rosreq.guide_files(self.proj))
        self.assertEqual(len(guides), 2)
        profile = "- Main text word limit: 8000\n- Abstract word limit: 250\n"
        self.assertEqual(rosctl.rosjournal.limits_missing_from_guide(profile, "\n".join(guides.values())), [])


class TestRequirementRules(RequirementsCase):
    def test_required_optional_and_prohibited_rules_need_a_verbatim_quote_from_a_saved_guide_page(self):
        quote = "Highlights are mandatory for research papers"
        for status in rosreq.QUOTED:
            self.assertEqual(self.only(f'R1,highlights,{status},{PAGE},"{quote}",,agent'), "")
            self.assertIn("not found verbatim", self.only(f'R1,highlights,{status},{PAGE},"Highlights are optional '
                                                          f'for research papers",,agent'))
            self.assertIn("verbatim quote of >= 3 words", self.only(f"R1,highlights,{status},{PAGE},Highlights,,agent"))
            self.assertIn("verbatim quote of >= 3 words", self.only(f"R1,highlights,{status},{PAGE},,,agent"))
        # typographic quotes, dashes and line breaks in the saved page do not break an exact quote
        page = {PAGE: POLICY.replace("must not exceed", "must\nnot\u00a0exceed") + "Give the authors\u2019 roles \u2013 one per line. "}
        for q in ("must not exceed 85 characters", "Give the authors' roles - one per line"):
            rows = list(csv.DictReader((HEAD + f'R1,highlights,required,{PAGE},"{q}",,a\n').splitlines()))
            self.assertFalse([p for p in rosreq.check_requirements(rows, page, [], {}, self.elements) if "line 2" in p], q)
        self.assertIn("status must be one of", self.only(f'R1,highlights,mandatory,{PAGE},"{quote}",,agent'))
        self.assertIn("checked_by is empty", self.only(f'R1,highlights,required,{PAGE},"{quote}",,'))
        self.assertIn("rule_id is empty or repeated",
                      self.check(HEAD + f'R1,highlights,required,{PAGE},"{quote}",,a\nR1,keywords,required,{PAGE},"{quote}",,a\n'))
        self.assertIn("lacks columns", self.check("rule_id,element,status\nR1,highlights,required\n"))
        self.assertIn("has no rows", self.check(HEAD))

    def test_quote_from_an_exemplar_or_unreadable_pdf_page_is_refused(self):
        quote = "This highlights the role of drainage"
        self.assertIn("not a saved guide page", self.only(f'R1,highlights,required,submission/exemplars/a.txt,"{quote}",,a'))
        rows = list(csv.DictReader((HEAD + 'R1,highlights,required,submission/guide/g.pdf,"Highlights are mandatory '
                                           'for research",,a\n').splitlines()))
        out = " | ".join(rosreq.check_requirements(rows, {}, ["submission/guide/g.pdf"], {}, self.elements))
        self.assertIn("cannot be read: save a .txt or .html copy", out)

    def test_every_seed_element_needs_a_rule(self):
        self.assertEqual(len(self.elements), 35)
        out = self.check(HEAD + f'R1,highlights,required,{PAGE},"Highlights are mandatory for research papers",,a\n')
        self.assertEqual(out.count("no rule for"), 34)
        self.assertIn("no rule for 'author-contributions'", out)
        guide, rows = requirement_fixture(PAGE)
        self.assertEqual(self.check(rows, {PAGE: guide}), "")


class TestNotApplicable(RequirementsCase):
    EXEMPLARS = {"submission/exemplars/a.txt": EXEMPLAR, "submission/exemplars/b.txt": EXEMPLAR}

    def na(self, element: str, guide: str = "# Guide\n\nUse SI units throughout. " * 5, exemplars=None) -> str:
        rows = list(csv.DictReader((HEAD + f"R1,{element},not-applicable,,,{rosreq.ABSENT},agent\n").splitlines()))
        return " | ".join(rosreq.check_requirements(rows, {PAGE: guide}, [], self.EXEMPLARS if exemplars is None
                                                    else exemplars, {element: self.elements[element]}))

    def test_not_applicable_is_verified_absent_by_headings_and_policy_terms_not_by_prose_substrings(self):
        # the verb 'highlights' and the word 'reveal' in exemplar prose are not a Highlights section or a policy
        self.assertEqual(self.na("highlights"), "")
        self.assertEqual(rosreq.mentions(EXEMPLAR, ["highlights"]), "")
        # but a heading, a 'Term:' label line or a policy sentence is a real mention
        for text in ("# Highlights\n\n- one\n", "Highlights\nOne finding per line.\n", "**Highlights:** three bullets\n",
                     "Highlights: authors list three to five short bullet points that summarise the main findings.\n",
                     "Authors should provide research highlights with the manuscript.\n",
                     "A highlights file is not required but research highlights are encouraged.\n"):
            self.assertTrue(rosreq.mentions(text, self.elements["highlights"][1]), text)
            self.assertIn("is named in", self.na("highlights", exemplars={**self.EXEMPLARS, "submission/exemplars/c.txt": text}))
        self.assertIn("is named in submission/guide/author-guidelines.txt", self.na("highlights", POLICY))

    def test_not_applicable_needs_saved_exemplars_or_a_guide_quote_that_excludes_it(self):
        self.assertIn(">= 2 saved exemplar articles", self.na("highlights", exemplars={}))
        rows = list(csv.DictReader((HEAD + "R1,highlights,not-applicable,,,looked,agent\n").splitlines()))
        self.assertIn(f"needs evidence '{rosreq.ABSENT}'",
                      " | ".join(rosreq.check_requirements(rows, {PAGE: POLICY}, [], {}, self.elements)))
        guide = POLICY + "Graphical abstracts are not accepted by this journal. "
        quoted = f'R1,graphical-abstract,not-applicable,{PAGE},"Graphical abstracts are not accepted",,agent'
        self.assertEqual([p for p in self.check(HEAD + quoted + "\n", {PAGE: guide}).split(" | ")
                          if "no rule for" not in p], [])
        rows = list(csv.DictReader((HEAD + f"R1,highlights,not-applicable,,,{rosreq.ABSENT},agent\n").splitlines()))
        out = " | ".join(rosreq.check_requirements(rows, {PAGE: "Use SI units. " * 9}, ["submission/guide/x.pdf"],
                                                   self.EXEMPLARS, self.elements))
        self.assertIn("absence cannot be checked in submission/guide/x.pdf", out)


class TestRequirementsGate(RequirementsCase):
    def test_protocol_gate_blocks_until_requirements_are_read_from_the_guide(self):
        self.write("submission/GUIDE_FOR_AUTHORS.txt", GUIDE + REQ_GUIDE)
        self.assertIn("[C105]", blockers(rosctl.check_journal_requirements(self.proj)))
        self.write("submission/REQUIREMENTS.csv", REQ_CSV)
        self.assertEqual(blockers(rosctl.check_journal_requirements(self.proj)), "")
        # the profile check (protocol gate) runs the requirements check
        from test_journal_style import PROFILE
        from test_rosctl import EXAMPLE
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))
        self.write("submission/JOURNAL_PROFILE.md", PROFILE)
        self.assertNotIn("[C105]", blockers(rosctl.check_journal_profile(self.proj)))
        self.write("submission/REQUIREMENTS.csv", HEAD)
        self.assertIn("[C105]", blockers(rosctl.check_journal_profile(self.proj)))
        self.write("submission/REQUIREMENTS.csv", REQ_CSV)
        # a rule typed from memory is caught at the gate
        self.write("submission/REQUIREMENTS.csv", REQ_CSV.replace("number 7.", "number 70."))
        self.assertIn("not found verbatim", blockers(rosctl.check_journal_requirements(self.proj)))
        # the same rules spread over the pages of a multi-page guide still pass, quoting the page that states them
        (self.proj / "submission/GUIDE_FOR_AUTHORS.txt").unlink()
        guide, rows = requirement_fixture("submission/guide/rules.txt")
        self.write("submission/guide/rules.txt", guide)
        self.write("submission/REQUIREMENTS.csv", rows)
        self.assertEqual(blockers(rosctl.check_journal_requirements(self.proj)), "")

    def test_a_pdf_only_guide_page_cannot_prove_an_absence(self):
        self.write("submission/guide/policies.pdf", "%PDF-1.4 " + "x" * 400)
        self.write("submission/REQUIREMENTS.csv", HEAD + f"R1,highlights,not-applicable,,,{rosreq.ABSENT},agent\n")
        self.assertIn("absence cannot be checked in submission/guide/policies.pdf",
                      blockers(rosctl.check_journal_requirements(self.proj)))
        self.write("submission/guide/policies.txt", "Use SI units throughout. " * 20)  # its text copy
        self.assertNotIn("absence cannot be checked", blockers(rosctl.check_journal_requirements(self.proj)))

    def test_requirement_files_are_manuscript_inputs_so_an_edit_makes_it_stale(self):
        for rel in ("submission/REQUIREMENTS.csv", "submission/guide/ai-policy.html", "submission/exemplars/a.txt"):
            self.assertEqual(rosctl.stages_reading(rel), ["manuscript"], rel)


class TestGuidelineRegistry(unittest.TestCase):
    def test_guideline_registry_rows_are_verified_primary_sources(self):
        rows = rosreq.load_guidelines()
        self.assertGreaterEqual(len(rows), 8)
        for r in rows:
            self.assertTrue(r["official_url"].startswith("https://"), r)
            self.assertRegex(r["verified_on"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertTrue(200 <= int(r["url_status"]) < 400, f"{r['current']}: re-run bin/check_discipline_urls.py")
            self.assertNotIn(r["current"], r["supersedes"].split(";"))
            self.assertTrue(len(r["evidence"].split()) >= 4, r)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "GUIDELINES.csv"
            path.write_text("guideline,current,supersedes,scope,official_url,evidence_url,evidence,verified_on\n"
                            "X,X 1,,s,http://x.org,https://x.org,quote,2026-01-01\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "https official URL"):
                rosreq.load_guidelines(path)

    def test_superseded_guideline_version_blocks_the_reporting_checklist(self):
        rows = rosreq.load_guidelines()
        self.assertIn("names CONSORT 2010, which CONSORT 2025 supersedes", " ".join(rosreq.superseded_named(
            "Guideline: CONSORT 2010 checklist", rows)))
        self.assertIn("TRIPOD 2015", " ".join(rosreq.superseded_named("We follow TRIPOD-2015.", rows)))
        self.assertIn("STROBE 2005", " ".join(rosreq.superseded_named("Checklist: STROBE 2005 draft", rows)))
        for ok in ("Guideline: CONSORT 2025", "We follow TRIPOD+AI.", "STROBE checklist", "REFORMS (2024)",
                   "CONSORT 2025 (the CONSORT 2010 items were renumbered)"):
            self.assertEqual(rosreq.superseded_named(ok, rows), [], ok)


class TestChecklistGate(ProjectCase):
    def test_reporting_checklist_naming_a_superseded_version_is_blocked_at_the_manuscript_gate(self):
        table = "| Item | Where |\n|---|---|\n" + "".join(f"| item {i} | Methods |\n" for i in range(10))
        self.write("submission/REPORTING_CHECKLIST.md", "# Reporting checklist\n\nGuideline: PRISMA 2009\n\n" + table)
        self.assertIn("[C106]", blockers(rosctl.check_reporting_checklist(self.proj)))
        self.write("submission/REPORTING_CHECKLIST.md", "# Reporting checklist\n\nGuideline: PRISMA 2020\n\n" + table)
        self.assertNotIn("[C106]", blockers(rosctl.check_reporting_checklist(self.proj)))


def fake_openalex(sources: dict, works: dict):
    calls = []

    def fetch(url, headers):
        calls.append(url)
        if "/sources?" in url:
            return 200, json.dumps(sources)
        if "/works?" in url:
            return 200, json.dumps(works)
        return 404, ""
    return fetch, calls


SOURCE = {"id": "https://openalex.org/S17729819", "display_name": "Agricultural and Forest Meteorology",
          "issn_l": "0168-1923", "issn": ["0168-1923", "1873-2240"], "host_organization_name": "Elsevier BV",
          "homepage_url": "http://www.elsevier.com/journal"}
WORK = {"doi": "https://doi.org/10.1016/j.agrformet.2026.111584", "display_name": "Deep water accessibility",
        "publication_date": "2026-11-25", "type": "article",
        "best_oa_location": {"landing_page_url": "https://doi.org/10.1016/j.agrformet.2026.111584", "license": "cc-by"}}


class TestDiscovery(ProjectCase):
    def test_discover_finds_the_exact_journal_and_recent_open_access_exemplars(self):
        other = {**SOURCE, "id": "https://openalex.org/S1", "display_name": "Korean Journal of Agricultural and Forest Meteorology"}
        fetch, calls = fake_openalex({"results": [other, SOURCE]}, {"results": [WORK, {**WORK, "best_oa_location": {}}]})
        info, rows = rosreq.discover(self.proj, "agricultural and  forest meteorology", fetch, "review", 2, date(2026, 11, 29))
        self.assertEqual((info["issn_l"], info["publisher"], info["openalex_id"]), ("0168-1923", "Elsevier BV", "S17729819"))
        self.assertIn("primary_location.source.id%3AS17729819%2Cis_oa%3Atrue%2Ctype%3Areview%2C"
                      "from_publication_date%3A2024-11-29", calls[1])
        self.assertEqual([r["doi"] for r in rows], ["10.1016/j.agrformet.2026.111584"])  # no OA URL -> not an exemplar
        saved = list(csv.DictReader(((self.proj / rosreq.EXEMPLARS).read_text(encoding="utf-8")).splitlines()))
        self.assertEqual(saved[0]["license"], "cc-by")
        self.assertTrue((self.proj / info["raw_sources"]).is_file() and (self.proj / info["raw_works"]).is_file())

    def test_discover_refuses_a_name_that_does_not_match_exactly(self):
        fetch, _ = fake_openalex({"results": [SOURCE]}, {"results": []})
        with self.assertRaisesRegex(ValueError, "no journal matches the name exactly: Agricultural and Forest"):
            rosreq.discover(self.proj, "Forest Meteorology", fetch)
        fetch, _ = fake_openalex({"results": [SOURCE, {**SOURCE, "id": "S2"}]}, {"results": []})
        with self.assertRaisesRegex(ValueError, "several journals match exactly"):
            rosreq.discover(self.proj, "Agricultural and Forest Meteorology", fetch)
        with self.assertRaisesRegex(RuntimeError, "HTTP 503"):
            rosreq.discover(self.proj, "x", lambda u, h: (503, ""))
        fetch, _ = fake_openalex({"results": [SOURCE]}, {"results": [WORK]})
        with mock.patch.object(rosctl.rosrefs, "http_fetch", fetch):
            code, out = quiet(rosctl.main, ["journal", "discover", "Forest Meteorology"])
            self.assertEqual(code, 1)
            self.assertIn("JOURNAL DISCOVER FAILED", out)
            code, out = quiet(rosctl.main, ["journal", "discover", "Agricultural and Forest Meteorology"])
        self.assertEqual(code, 0, out)
        self.assertIn("WARNING: fewer than 3 exemplars", out)

    def test_save_keeps_url_date_and_hash_and_never_overwrites(self):
        page = b"<!DOCTYPE html><html><h1>Guide for authors</h1>" + b"<p>Rule.</p>" * 50 + b"</html>"
        written = rosreq.save_page(self.proj, "https://journal.example/guide", "guide", "author-guidelines",
                                   lambda u, h: (200, page))
        self.assertEqual([p.name for p in written], ["author-guidelines.html", "author-guidelines.txt"])
        self.assertIn("# Guide for authors", written[1].read_text(encoding="utf-8"))
        self.assertEqual(list(rosreq.readable_texts(self.proj, rosreq.guide_files(self.proj))),
                         ["submission/guide/author-guidelines.txt"])  # one page, not two
        src = list(csv.DictReader(((self.proj / "submission/guide/SOURCES.csv").read_text(encoding="utf-8")).splitlines()))
        self.assertEqual(src[0]["url"], "https://journal.example/guide")
        self.assertEqual(len(src[0]["sha256"]), 64)
        self.assertRegex(src[0]["retrieved_utc"], r"^\d{4}-\d{2}-\d{2}T")
        with self.assertRaisesRegex(ValueError, "never overwritten"):
            rosreq.save_page(self.proj, "https://journal.example/guide", "guide", "author-guidelines", lambda u, h: (200, page))
        mine = self.proj / "submission/guide/mine.html"  # saved by hand, without the plain-text copy
        mine.write_text("my page", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "never overwritten"):
            rosreq.save_page(self.proj, "https://journal.example/guide", "guide", "mine", lambda u, h: (200, page))
        self.assertEqual(mine.read_text(encoding="utf-8"), "my page")
        with self.assertRaisesRegex(RuntimeError, "HTTP 403.*open it yourself"):
            rosreq.save_page(self.proj, "https://journal.example/g2", "guide", "g2", lambda u, h: (403, b""))
        txt = rosreq.save_page(self.proj, "https://repo.example/a", "exemplar", "paper-a", lambda u, h: (200, b"plain " * 80))
        self.assertEqual(txt[0].relative_to(self.proj).as_posix(), "submission/exemplars/paper-a.txt")
        self.assertIn("paper-a", rosreq.exemplar_texts(self.proj).__repr__())

    def test_save_refuses_shadow_libraries_bad_names_and_non_http_urls(self):
        never = lambda u, h: self.fail("no request may be sent")  # noqa: E731
        for url, name, msg in (("file:///etc/passwd", "x", "refused URL"), ("https://sci-hub.se/10.1/x", "x", "refused URL"),
                               ("https://journal.example/g", "../x", "--name must be"), ("https://j.example/g", "Guide", "--name")):
            with self.assertRaisesRegex(ValueError, msg):
                rosreq.save_page(self.proj, url, "guide", name, never)
        with self.assertRaisesRegex(ValueError, "--to must be"):
            rosreq.save_page(self.proj, "https://j.example/g", "data", "x", never)


class TestDeclarations(RequirementsCase):
    def rows(self, *pairs):
        return [{"rule_id": f"R{i}", "element": e, "status": s} for i, (e, s) in enumerate(pairs, 1)]

    def test_required_statements_must_be_manuscript_sections_and_prohibited_ones_absent(self):
        ms = "# T\n\n## Methods\nx\n\n## Data availability\nData are on Zenodo.\n"
        rows = self.rows(("data-availability", "required"), ("funding", "required"), ("highlights", "required"),
                         ("acknowledgements", "prohibited"), ("competing-interests", "optional"))
        out = " | ".join(rosreq.check_declarations(rows, ms, self.elements))
        self.assertNotIn("data-availability", out)
        self.assertIn("this journal requires a 'funding' statement", out)
        self.assertNotIn("highlights", out)  # a format element, enforced by the profile (C73), not here
        self.assertNotIn("competing", out)
        self.assertIn("does not allow a 'acknowledgements' section",
                      " | ".join(rosreq.check_declarations(rows, ms + "\n## Acknowledgements\nThanks.\n", self.elements)))

    def test_credit_roles_must_be_the_fourteen_official_names(self):
        self.assertEqual(len(rosreq.CREDIT_ROLES), 14)
        good = ("Jane Doe: Conceptualization, Methodology, Writing – original draft.\n"
                "A.B.: Software, Visualisation, and Writing - review and editing.\n"
                "J.D.: Data curation; A.B.: Supervision.\n"
                "- Formal analysis: J.D., A.B.\nAll authors approved the final version.\n")
        self.assertEqual(rosreq.credit_problems(good), [])
        bad = rosreq.credit_problems("J.D.: Study design, Data collection, Methodology.\n")
        self.assertEqual([re.search(r"'(.+?)'", b).group(1) for b in bad], ["Study design", "Data collection"])
        ms = "## Author contributions\nJ.D.: Statistical analysis.\n"
        out = " | ".join(rosreq.check_declarations(self.rows(("author-contributions", "required")), ms, self.elements))
        self.assertIn("'Statistical analysis' is not a CRediT role", out)

    def test_manuscript_gate_enforces_the_journals_required_statements(self):
        self.write("submission/REQUIREMENTS.csv", HEAD + "R1,funding,required,g,q,,a\n")
        self.write("manuscript/manuscript.md", "# T\n\n## Methods\nx\n")
        self.assertIn("[C108]", blockers(rosctl.check_journal_declarations(self.proj)))
        self.assertIn("this journal requires a 'funding' statement", blockers(rosctl.stage_manuscript(self.proj, {})))
        self.write("manuscript/manuscript.md", "# T\n\n## Methods\nx\n\n## Funding\nNone.\n")
        self.assertEqual(blockers(rosctl.check_journal_declarations(self.proj)), "")


if __name__ == "__main__":
    unittest.main()
