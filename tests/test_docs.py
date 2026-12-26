"""P8: the documentation matches the code. Every command, subcommand and check is documented; the docs name no
command that does not exist; every stage has a copy-paste prompt, expected output and the right gate result; every
file the workflow promises is one its stage playbook produces; the Bangla guide covers every stage and approval."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import rosctl  # noqa: E402

FW = rosctl.FRAMEWORK_ROOT
README = (FW / "README.md").read_text(encoding="utf-8")
WORKFLOW = (FW / "docs/WORKFLOW.md").read_text(encoding="utf-8")
GUIDE_BN = (FW / "docs/GUIDE_BN.md").read_text(encoding="utf-8")
DOCS = [FW / "README.md", *sorted((FW / "docs").glob("*.md")), *sorted((FW / "skills").rglob("*.md"))]
HISTORY = {"AUDIT_v1.4_FORENSIC.md", "GAP_ANALYSIS_v1.5.md", "GAP_ANALYSIS_v1.6.md", "PILOT_2026-11.md"}
PATH_RE = re.compile(r"`([a-z_]+/[^`\s]+)`")


def subcommands():
    """{command: [nested choices]} straight from the argument parser."""
    parser = rosctl.build_parser()
    sub = next(a for a in parser._actions if a.__class__.__name__ == "_SubParsersAction")
    out = {}
    for name, sp in sub.choices.items():
        out[name] = [c for a in sp._actions if not a.option_strings and a.choices for c in a.choices]
    return out


def section(text: str, start: str, end: str) -> str:
    return text.split(start, 1)[1].split(end, 1)[0]


def stage_sections():
    body = section(WORKFLOW, "## 1. The stages", "## 2. ")
    return {m.group(1): m.group(0) for m in re.finditer(r"^### ([a-z_]+):.*?(?=^### |\Z)", body, re.M | re.S)}


class TestCountsInReadme(unittest.TestCase):
    def test_every_count_of_controls_and_errors_is_the_real_one(self):
        ids = [r["control_id"] for r in rosctl.read_csv(FW / "core/CONTROLS.csv")]
        errors = len({r["error_id"] for r in rosctl.read_csv(FW / "core/ERROR_CONTROLS.csv")})
        auto, human = sum(i[0] == "C" for i in ids), sum(i[0] == "H" for i in ids)
        for pattern, real in ((r"(\d+)\W+automated(?! tests)", auto), (r"\b(\d+) (?:mandatory )?human\b", human), (r"(\d+)\W+controls", auto + human),
                              (r"(\d+)\W+error modes", errors), (r"C01–C(\d+)", auto), (r"H01–H(\d+)", human)):
            found = {int(n) for n in re.findall(pattern, README)}
            self.assertEqual(found, {real}, pattern)


class TestConstantsQuestion(unittest.TestCase):
    def test_own_choices_are_allowed_but_outside_facts_still_need_a_source(self):
        text = next(r["description"] for r in rosctl.read_csv(FW / "core/CONTROLS.csv") if r["control_id"] == "H08")
        self.assertIn("'own choice' with its reason (computing settings and design choices only)", text)
        self.assertRegex(text, "doses, rates.*effect size.*always need a cited official source")


class TestCommandsDocumented(unittest.TestCase):
    def test_every_command_subcommand_and_check_is_in_the_command_reference(self):
        ref = section(README, "## 10. Every command, explained", "## 11. ")
        for cmd, choices in subcommands().items():
            self.assertIn(f"rosctl {cmd}", ref, f"`rosctl {cmd}` is not documented in README section 10")
            rows = "\n".join(line for line in ref.splitlines() if f"rosctl {cmd}" in line)
            for choice in choices:
                self.assertIn(choice, rows, f"`rosctl {cmd} {choice}` is not documented in README section 10")

    def test_the_docs_name_no_command_that_does_not_exist(self):
        known = set(subcommands())
        inline = re.compile(r"`rosctl ([a-z][a-z-]*)")
        in_code = re.compile(r"^\s*rosctl ([a-z][a-z-]*)", re.M)  # line starts count only in shell blocks, not prompts
        for path in DOCS:
            if path.name in HISTORY:  # dated audit records describe the commands of their time
                continue
            text = path.read_text(encoding="utf-8")
            names = inline.findall(text) + [n for block in re.findall(r"```(?:bash|sh|shell)\n(.*?)```", text, re.S)
                                            for n in in_code.findall(block)]
            for name in names:
                self.assertIn(name, known, f"{path.relative_to(FW)} names `rosctl {name}`, which does not exist")


class TestWorkflow(unittest.TestCase):
    def test_every_stage_has_a_prompt_expected_output_and_the_right_gate(self):
        sections = stage_sections()
        self.assertEqual(list(sections), list(rosctl.STAGES))
        for stage, text in sections.items():
            prompts = re.findall(r"```\n(.*?)```", text, re.S)
            self.assertTrue(prompts, f"{stage}: no copy-paste prompt")
            self.assertIn(f"`rosctl gate {stage}`", prompts[-1], f"{stage}: the prompt does not end at its gate")
            self.assertIn("Expected output:", text, stage)
            self.assertIn("You do:", text, stage)
            gate = "NEEDS APPROVAL" if stage in rosctl.APPROVAL_STAGES else "PASS"
            self.assertIn(f"Gate: **{gate}**", text, stage)
            if stage in rosctl.APPROVAL_STAGES:
                self.assertIn(f"`rosctl approve {stage}`", text, stage)

    def test_every_promised_file_is_one_the_stage_playbook_produces(self):
        playbooks = {p.stem.split("_", 1)[1]: p.read_text(encoding="utf-8") for p in (FW / "skills/q1-pipeline/stages").glob("*.md")}
        for stage, text in stage_sections().items():
            promised = PATH_RE.findall(text.split("Expected output:", 1)[1].split("You do:", 1)[0])
            self.assertTrue(promised, stage)
            for path in promised:
                self.assertIn(path, playbooks[stage], f"{stage}: WORKFLOW promises {path}, its playbook never mentions it")

    def test_workflow_covers_each_agent_and_the_owner_topics(self):
        start = section(WORKFLOW, "### Start the agent", "### The project folder")
        for agent in ("Claude Code", "Codex", "Antigravity"):
            self.assertRegex(start, rf"\n\| {agent} \| [^|]*\S[^|]* \|", f"{agent} has no start row")
        for topic in ("### The project folder", "### The proposal format",
                      "### Where your dataset goes", "### Writing the proposal when you already have the dataset",
                      "## 2. Handling review"):
            self.assertIn(topic, WORKFLOW)
        self.assertIn("docs/WORKFLOW.md", README)
        self.assertIn("docs/GUIDE_BN.md", README)


class TestBanglaGuide(unittest.TestCase):
    def test_bangla_guide_covers_every_stage_and_every_human_only_command(self):
        bengali = sum("ঀ" <= ch <= "৿" for ch in GUIDE_BN)
        self.assertGreater(bengali, 2000)  # written in Bangla, not a stub
        for stage in rosctl.STAGES:
            self.assertIn(f"`{stage}`", GUIDE_BN, stage)
        for stage in rosctl.APPROVAL_STAGES:
            self.assertIn(f"rosctl approve {stage}", GUIDE_BN, stage)
        for cmd in ("rosctl checklist remove", "rosctl packet", "rosctl setup", "rosctl add-data", "rosctl fetch",
                    "rosctl import-proposal", "rosctl change", "rosctl next", "rosctl context", "rosctl writing-profile"):
            self.assertIn(cmd, GUIDE_BN, cmd)


class TestExtraSkills(unittest.TestCase):
    def test_every_installed_extra_skill_has_its_row_and_the_refused_ones_stay_out(self):
        lists = re.findall(r'^  (?:KD|CS)_SKILLS="([^"]+)"', (FW / "install.sh").read_text(encoding="utf-8"), re.M)
        skills = " ".join(lists).split()
        guide = (FW / "docs/SETUP_GUIDE.md").read_text(encoding="utf-8")
        self.assertEqual([s for s in skills if f"`{s}`" not in guide], [])
        self.assertIn(f"curated {len(skills)}-skill pack", guide)
        self.assertEqual(set(skills) & {"literature-review", "citation-management", "citation-verification", "writing-anti-ai"}, set())


class TestReadmeCounts(unittest.TestCase):
    """Section 4: every README count (stages, approvals, controls, errors, disciplines, skills, prompts, tests, mutants)
    is verified against live code and CSVs so numbers never go stale."""

    def test_readme_counts_match_live_repository(self):
        import csv
        sys.path.insert(0, str(FW / "tests/mutation"))
        import mutants as mut_mod
        core = FW / "core"
        with (core / "STAGES.csv").open(encoding="utf-8") as fh:
            stages = list(csv.DictReader(fh))
        with (core / "CONTROLS.csv").open(encoding="utf-8") as fh:
            controls = list(csv.DictReader(fh))
        with (core / "ERROR_CONTROLS.csv").open(encoding="utf-8") as fh:
            errors = list(csv.DictReader(fh))
        with (core / "DISCIPLINES.csv").open(encoding="utf-8") as fh:
            disciplines = list(csv.DictReader(fh))
        n_stages = len(stages)
        n_approvals = sum(1 for r in stages if r["approval"] == "yes")
        n_controls = len(controls)
        n_auto = sum(1 for r in controls if r["kind"] == "auto")
        n_human = sum(1 for r in controls if r["kind"] == "human")
        n_errors = len(errors)
        n_high = sum(1 for r in errors if r["residual_risk"] == "high")
        n_disc = len(disciplines)
        n_skills = len(list((FW / "skills").glob("*/SKILL.md")))
        n_prompts = len(list((FW / "core/prompts").glob("*.md")))
        n_phases = len(mut_mod.PHASES)
        n_mutants = sum(len(p["mutants"]) for p in mut_mod.PHASES.values())
        n_tests = unittest.defaultTestLoader.discover(str(FW / "tests")).countTestCases()

        readme = (FW / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"**{n_stages} stages**", readme)
        self.assertIn(f"**{n_approvals} stages**", readme)
        self.assertIn(f"**{n_errors} known failure modes**", readme)
        self.assertIn(f"**{n_controls} controls**", readme)
        self.assertIn(f"**{n_auto} automated**", readme)
        self.assertIn(f"**{n_human} human**", readme)
        self.assertIn(f"**{n_high} of {n_errors} failure modes keep `high` residual risk**", readme)
        self.assertIn(f"**{n_disc} disciplines**", readme)
        self.assertIn(f"**{n_skills} skills**", readme)
        self.assertIn(f"{n_prompts} versioned brain prompt templates", readme)
        self.assertIn(f"**{n_mutants} mutants** across **{n_phases} phases**", readme)
        self.assertIn(f"**{n_tests} tests**", readme)
        # No unlabelled 90-95% automation claim in README
        for lineno, line in enumerate(readme.splitlines(), 1):
            if re.search(r"90\s*[–-]\s*95\s*%", line):
                self.assertIn("unverified", line.lower(), f"README.md:{lineno} has unlabelled 90-95% claim")


if __name__ == "__main__":
    unittest.main()
