"""No AI is credited, nothing internal leaves, and only the researcher writes the AI declaration. [C43, C117, C142]"""

from __future__ import annotations

import io
import json
import subprocess
import sys
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest import mock

from tests.test_rosctl import ProjectCase, quiet, rosctl

rosattrib = rosctl.rosattrib
ROOT = Path(__file__).resolve().parents[1]
LOG = ("timestamp_utc,tool,model,model_version,purpose,prompt_ref,output_ref,notes\n"
       "t,Claude Code,claude-opus-5-5,v,drafting the methods,p,o,\n")
CREDITS = ["Co-Authored-By: Claude Opus 5.5 <x@y.z>", "co-authored-by: Codex", "🤖 Generated with [Claude Code](https://x.y)",
           "Generated-by: opencode", "written by ChatGPT", "This figure was created with Gemini.", "Made with AI",
           "We thank Claude for the analysis.", "with the help of GPT-4o", "Checked-by: bot <noreply@anthropic.com>", "The code was produced by an AI assistant"]
TECHNICAL = ["fix: pass --strict-mcp-config to `claude -p`", "docs: explain codex exec and opencode run",
             "Read CLAUDE.md, GEMINI.md and AGENTS.md", "Works with Claude Code, Codex, OpenCode and Antigravity",
             "Add a brain choice for Antigravity in .claude/settings.json", "Data collected by Claude Bernard University",
             "Observations made with the Gemini North telescope were not used", "the cursor written by the driver",
             "GPT-4o and Llama 3 were compared on 200 questions", "maintained by the authors"]


def zipped(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


def png(text):
    def chunk(kind, body):
        return len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", b"\0" * 13) + text(chunk) + chunk(b"IEND", b"")


class TestScanner(unittest.TestCase):
    def test_credit_is_caught_and_technical_names_pass(self):
        for text in CREDITS:
            self.assertTrue(rosattrib.credits(text), text)
        for text in TECHNICAL:
            self.assertEqual(rosattrib.credits(text), [], text)
        self.assertEqual(rosattrib.credits("blocks 'written by ChatGPT' texts", quotes_count=False), [])

    def test_forbidden_credit_is_caught_inside_every_file_type(self):
        docx_text = zipped({"word/document.xml": "<w:p><w:r><w:t>Generated </w:t></w:r><w:r><w:t>with Claude Code</w:t></w:r></w:p>"})
        cases = {
            "a.docx": docx_text,
            "meta.docx": zipped({"docProps/core.xml": "<dc:creator>ChatGPT</dc:creator>"}),
            "comment.docx": zipped({"word/comments.xml": '<w:comment w:author="Claude"><w:t>ok</w:t></w:comment>'}),
            "plain.pdf": b"%PDF-1.4\n1 0 obj <</Producer (pdfTeX) /Creator (Claude)>> endobj",
            "utf16.pdf": b"%PDF-1.4\n1 0 obj <</Author <" + "\ufeffCodex".encode("utf-16-be").hex().encode() + b">>> endobj",
            "packed.pdf": b"%PDF-1.5\nstream\n" + zlib.compress(b"<</Author (Gemini)>>") + b"\nendstream",
            "text.png": png(lambda c: c(b"tEXt", b"Software\0ChatGPT")),
            "packed.png": png(lambda c: c(b"zTXt", b"Comment\0\0" + zlib.compress(b"made by claude"))),
            "f.svg": b"<svg><!-- Codex --><text>x</text></svg>",
            "main.tex": b"\\section{A}\n% Generated with Claude Code\n",
            "src.zip": zipped({"deep.zip": zipped({"main.tex": "% co-authored by Codex"})}),
            "photo.jpg": b"\xff\xd8\xff\xe1 OpenAI \xff\xd9",
        }
        for name, data in cases.items():
            self.assertTrue([f for f in rosattrib.scan_file(name, data) if f[1] in {"credit", "metadata"}], name)
        self.assertTrue(rosattrib.scan_file("broken.docx", b"not a zip")[0][1] == "unread")

    def test_clean_files_and_the_researchers_own_declaration_pass(self):
        own = "The author used ChatGPT for language. Tables were drafted with ChatGPT and corrected by the author."
        for name, data in {"a.docx": zipped({"docProps/core.xml": "<dc:creator>A. Author</dc:creator>",
                                             "word/document.xml": f"<w:p><w:t>{own}</w:t></w:p>"}),
                           "b.pdf": b"%PDF-1.4\n1 0 obj <</Producer (pdfTeX-1.40) /Author (Claudette Roe)>> endobj",
                           "c.png": png(lambda c: c(b"tEXt", b"Software\0Matplotlib 3.9"))}.items():
            self.assertEqual(rosattrib.scan_file(name, data, own), [], name)
        self.assertTrue(rosattrib.scan_file("a.md", b"Tables were drafted with ChatGPT.", ""))


class TestCommits(unittest.TestCase):
    def test_commit_hook_refuses_ai_credit_from_any_agent(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)

            def git(*a):
                return subprocess.run(["git", "-c", "user.name=A", "-c", "user.email=a@b.c", *a], cwd=repo, capture_output=True,
                                      text=True, encoding="utf-8", errors="replace")
            git("init", "-q")
            self.assertEqual(rosattrib.install_hook(repo), "")
            self.assertEqual(git("commit", "--allow-empty", "-m", "fix: call `claude -p` with fewer tools").returncode, 0)
            bad = git("commit", "--allow-empty", "-m", "fix: x\n\nCo-Authored-By: Claude <noreply@anthropic.com>")
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("AI credit", bad.stdout + bad.stderr)
            hook = repo / ".git/hooks/commit-msg"
            hook.write_text(hook.read_text(encoding="utf-8").replace("rosattrib.py", "moved.py"), encoding="utf-8")
            self.assertNotEqual(git("commit", "--allow-empty", "-m", "x\n\nCo-Authored-By: Codex").returncode, 0)
            self.assertEqual(git("commit", "--allow-empty", "-m", "plain").returncode, 0)
            git("commit", "--allow-empty", "--no-verify", "-m", "y\n\nGenerated with Codex")  # CI sees what --no-verify hides
            self.assertEqual(len(rosattrib.commit_problems(repo, "HEAD")), 1)
            hook.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            self.assertIn("already have your own hook", rosattrib.install_hook(repo))
            self.assertEqual(hook.read_text(encoding="utf-8"), "#!/bin/sh\nexit 0\n")

    def test_no_file_of_this_repository_credits_an_ai(self):
        listed = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        if listed.returncode:
            self.skipTest("not a git checkout")
        found = []
        for rel in listed.stdout.split("\n"):
            path = ROOT / rel
            if rel and path.is_file() and not rel.startswith("tests/"):
                if path.suffix.lower() in rosattrib.TEXT:
                    found += [f"{rel}:{n}: {w}" for n, w in rosattrib.credits(path.read_text(encoding="utf-8", errors="replace"), False)]
                else:
                    found += [str(f) for f in rosattrib.scan_file(rel, path.read_bytes())]
        self.assertEqual(found, [])


class TestProject(ProjectCase):
    MS = "# T\n\n## 2. Methods\nOrdinary least squares.\n"

    def setUp(self):
        super().setUp()
        self.write("ledgers/AI_USAGE_LOG.csv", LOG)
        self.write("manuscript/manuscript.md", self.MS)
        self.write("submission/guide/ai.txt", "Policy.\nAuthors must disclose the use of generative AI in the Methods section. "
                   "AI-assisted artwork must be named in the figure caption. " + "Other rules apply here. " * 30)

    def early(self):
        return rosctl.check_no_early_declaration(self.proj, rosctl.load_state(self.proj)).blockers

    def reviewed(self):
        state = self.state()
        state["approvals"]["review"] = {"at": "x"}
        rosctl.save_state(self.proj, state)

    def test_new_project_has_the_hook_and_the_setting(self):
        self.assertIn("[C142]", (self.proj / ".git/hooks/commit-msg").read_text(encoding="utf-8"))
        settings = json.loads((self.proj / ".claude/settings.json").read_text(encoding="utf-8"))
        self.assertEqual(settings["attribution"], {"commit": "", "pr": "", "sessionUrl": False})
        del settings["attribution"]
        self.write(".claude/settings.json", json.dumps(settings))
        self.assertTrue(rosctl._upgrade_claude_settings_deny(self.proj))
        self.assertIn("attribution", json.loads((self.proj / ".claude/settings.json").read_text(encoding="utf-8")))
        template = (ROOT / "templates/project/manuscript/manuscript.md").read_text(encoding="utf-8")
        self.assertNotRegex(template.lower(), r"generative ai|declare-ai")

    def test_nothing_about_ai_help_before_human_review(self):
        self.assertEqual(self.early(), [])
        for text in ("## Declaration of Generative AI Use\n", "## Use of AI tools\nx\n", "Text was polished in ChatGPT.\n"):
            self.write("manuscript/manuscript.md", self.MS + text)
            self.assertIn("manuscript/manuscript.md:5", self.early()[0], text)
        self.reviewed()
        self.assertEqual(self.early(), [])

    def test_technical_names_and_studied_models_pass(self):
        study = self.MS + "GPT-4o answered 200 questions.\n\n## 3. Use of large language models in triage\nIt helped.\n"
        self.write("manuscript/manuscript.md", study)
        self.assertEqual(len(self.early()), 2)
        self.write("protocol/PROTOCOL.md", "## 5. Primary Analysis\n\n### AI Models Under Study\n\n- GPT-4o | 2026-05-13 | OpenAI\n")
        self.assertEqual(self.early(), [])
        self.write("manuscript/manuscript.md", study + "## Declaration of generative AI use\nx\n")
        self.assertEqual(len(self.early()), 1)  # a study of AI still gets no early declaration
        self.assertEqual(rosctl.check_attribution(self.proj).blockers, [])

    def test_sign_off_and_submission_wait_for_the_researchers_declaration(self):
        def blockers():
            return rosctl.check_ai_declaration(self.proj).blockers
        self.assertIn("not written yet", blockers()[0])
        for stage in (rosctl.stage_human_review, rosctl.stage_submission):
            self.assertTrue(any("not written yet" in b for b in stage(self.proj, self.state()).blockers), stage.__name__)
        self.write("manuscript/manuscript.md", self.MS + "## Declaration of generative AI use\nA tool was used.\n")
        self.assertIn("'Claude Code' is in the usage log", blockers()[0])
        self.write("manuscript/manuscript.md", self.MS + "## Declaration of generative AI use\nThe author used Claude Code for code.\n")
        self.assertEqual(blockers(), [])

    def test_no_declaration_needs_the_guides_exact_words(self):
        note = "submission/AI_DECLARATION_NOT_NEEDED.md"
        self.write(note, "Source: submission/guide/ai.txt\nQuote: AI never needs to be declared here\n")
        self.assertIn("not found verbatim", rosctl.check_ai_declaration(self.proj).blockers[0])
        self.write("submission/guide/ai.txt", "No statement on AI tools is needed for copy editing. " + "Other rules apply here. " * 30)
        self.write(note, 'Source: submission/guide/ai.txt\nQuote: "No statement on AI tools is needed for copy editing"\n')
        self.assertEqual(rosctl.check_ai_declaration(self.proj).blockers, [])
        self.write("submission/REQUIREMENTS.csv", "rule_id,element,status,source,quote,evidence,checked_by\nR1,ai-disclosure,required,s,q,,me\n")
        self.assertIn("contradicts", rosctl.check_ai_declaration(self.proj).blockers[0])

    def test_declare_ai_is_human_only_and_writes_nothing(self):
        before = {p: p.read_bytes() for p in self.proj.rglob("*") if p.is_file()}
        with mock.patch.object(rosctl, "approval_refusal", return_value="this session was started by an AI agent"):
            code, out = quiet(rosctl.main, ["declare-ai"])
        self.assertEqual(code, 3)
        self.assertIn("never write, draft or change it", out)
        with mock.patch.object(rosctl, "approval_refusal", return_value=""):
            code, out = quiet(rosctl.main, ["declare-ai"])
            self.assertEqual(code, 1)
            self.assertIn("comes in human_review", out)
            self.assertEqual(before, {p: p.read_bytes() for p in self.proj.rglob("*") if p.is_file()})
            self.reviewed()
            code, out = quiet(rosctl.main, ["declare-ai"])
        self.assertEqual(code, 0, out)
        self.assertIn('"Authors must disclose the use of generative AI in the Methods section."', out)
        self.assertIn("the guide names figure captions", out)
        self.assertIn("Claude Code claude-opus-5-5 v: drafting the methods", out)
        self.assertEqual((self.proj / "manuscript/manuscript.md").read_text(encoding="utf-8"), self.MS)
        self.assertIn("only you write it", rosctl.packet_text(self.proj, self.state(), "human_review")[0])

    def test_internal_files_in_the_package_block(self):
        self.write("submission/out/HUMAN_SUBMISSION_PLAYBOOK.md", "run rosctl")  # beside the pack: a note for the researcher
        self.assertEqual(rosctl.check_attribution(self.proj).blockers, [])
        for rel in ("AGENTS.md", ".claude/settings.json", ".ros/state.json", "ledgers/RUN_LOG.csv", "REVIEW_editor_v1.md", "prompts/p.txt"):
            self.write(f"submission/out/pack/{rel}", "x")
            self.assertTrue(any("internal file" in b for b in rosctl.check_attribution(self.proj).blockers), rel)
            (self.proj / "submission/out/pack" / rel).unlink()
            (self.proj / "submission/out/source.zip").write_bytes(zipped({f"code/{rel}": "x", "main.tex": "x"}))
            self.assertTrue(any("internal file" in b for b in rosctl.check_attribution(self.proj).blockers), rel)
            (self.proj / "submission/out/source.zip").unlink()

    def test_workflow_words_and_credit_block_in_every_deliverable(self):
        for rel in ("submission/out/manuscript.tex", "submission/out/pack/COVER_LETTER.md", "review/RESPONSE_TO_REVIEWERS.md"):
            for text, tag in (("We ran rosctl again.\n", "[C111]"), ("Written with Claude Code.\n", "[C142]")):
                self.write(rel, text)
                self.assertTrue(any(tag in b and rel in b for b in rosctl.check_attribution(self.proj).blockers), (rel, text))
            (self.proj / rel).unlink()
        self.assertIn("attribution", rosctl.CHECKS)
        for line in ("The paper passed an AI review panel.", "After simulated peer review we changed Table 2.",
                     "The review scorecard was 4.2."):
            self.assertTrue(rosctl.rosqa.check_leaks("m.md", line)[0], line)
        for line in ("Peer review of forecasts is rare.", "We used a balanced scorecard.", "An internal review board approved it."):
            self.assertEqual(rosctl.rosqa.check_leaks("m.md", line)[0], [], line)


if __name__ == "__main__":
    unittest.main()
