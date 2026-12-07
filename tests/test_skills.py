"""Tests for Section 2 (skill & playbook consistency against code + single-source skill distribution)."""

from __future__ import annotations

import csv
import json
import re
import shlex
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

FW = rosctl.FRAMEWORK_ROOT
SKILL_FILES = sorted((FW / "skills").rglob("*.md"))
PLAYBOOK_DIR = FW / "skills/q1-pipeline/stages"
CMD_LINE_RE = re.compile(r"(?:`rosctl\s+([^`\n]+)`|^\s*rosctl\s+([^\n#]+))", re.M)
CONTROL_ID_RE = re.compile(r"\b(C\d{2,3}|H\d{2})\b")
AUTONOMY_UNLABELLED_RE = re.compile(r"90\s*[–-]\s*95\s*%", re.I)


def _parser_index():
    """Map subcommand -> (positional_choices, option_flags) directly from rosctl.build_parser()."""
    parser = rosctl.build_parser()
    sub = next(a for a in parser._actions if a.__class__.__name__ == "_SubParsersAction")
    top_flags = {opt for a in parser._actions for opt in a.option_strings}
    idx = {}
    for name, sp in sub.choices.items():
        pos_choices = set()
        flags = set(top_flags)
        for act in sp._actions:
            flags.update(act.option_strings)
            if not act.option_strings and act.choices:
                pos_choices.update(str(c) for c in act.choices)
        idx[name] = (pos_choices, flags)
    return idx


def _tree_hashes(base: Path):
    return {
        p.relative_to(base).as_posix(): rosctl.sha256_file(p)
        for p in sorted(base.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts
    }


class TestSkillsConsistency(unittest.TestCase):
    def test_every_rosctl_command_subcommand_and_flag_in_skills_exists_in_parser(self):
        idx = _parser_index()
        self.assertGreaterEqual(len(SKILL_FILES), 19)
        for path in SKILL_FILES:
            rel = path.relative_to(FW).as_posix()
            text = path.read_text(encoding="utf-8")
            for m in CMD_LINE_RE.finditer(text):
                raw = (m.group(1) or m.group(2) or "").strip()
                if not raw:
                    continue
                # Stop before shell separators or prose explanations
                raw = re.split(r"\s*(?:&&|\|\||;|\||->|\()", raw)[0].strip()
                try:
                    tokens = shlex.split(raw)
                except ValueError:
                    tokens = raw.split()
                if not tokens:
                    continue
                cmd = tokens[0]
                if cmd.startswith("<"):
                    continue
                self.assertIn(cmd, idx, f"{rel}: unknown `rosctl {cmd}` in `{raw}`")
                pos_choices, valid_flags = idx[cmd]
                # Check subcommand choice if present and literal
                if len(tokens) > 1 and pos_choices:
                    arg1 = tokens[1]
                    if not arg1.startswith(("-", "<", "[")) and arg1 != "...":
                        self.assertIn(arg1, pos_choices, f"{rel}: invalid choice `{arg1}` for `rosctl {cmd}`")
                # Check all flags before `--`
                for tok in tokens[1:]:
                    if tok == "--":
                        break
                    if tok.startswith("--"):
                        flag = tok.split("=", 1)[0].rstrip(".,:]")
                        if "<" in flag or "[" in flag:
                            continue
                        self.assertIn(flag, valid_flags, f"{rel}: unknown flag `{flag}` for `rosctl {cmd}`")

    def test_every_control_id_in_skills_exists_in_controls_csv(self):
        with (FW / "core/CONTROLS.csv").open(encoding="utf-8") as fh:
            valid = {r["control_id"] for r in csv.DictReader(fh)}
        for path in SKILL_FILES:
            rel = path.relative_to(FW).as_posix()
            text = path.read_text(encoding="utf-8")
            for cid in set(CONTROL_ID_RE.findall(text)):
                self.assertIn(cid, valid, f"{rel}: references unknown control ID {cid}")

    def test_every_stage_playbook_has_weak_model_structure_and_context_step(self):
        for row in rosctl.STAGE_ROWS:
            stage = row["id"]
            pb = PLAYBOOK_DIR / row["playbook"]
            self.assertTrue(pb.is_file(), f"missing playbook {pb}")
            text = pb.read_text(encoding="utf-8")
            self.assertIn(f"rosctl context {stage}", text, f"{pb.name} missing mandatory `rosctl context {stage}`")
            self.assertIn("## Worked Example", text, f"{pb.name} missing Worked Example")
            self.assertIn("## Common Mistakes", text, f"{pb.name} missing Common Mistakes")
            self.assertIn("## Done When", text, f"{pb.name} missing Done When")
            self.assertIn("If ", text, f"{pb.name} missing explicit failure stop-and-report guidance")

    def test_skills_contain_no_unlabelled_autonomy_percentage_claims(self):
        for path in SKILL_FILES:
            rel = path.relative_to(FW).as_posix()
            for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if AUTONOMY_UNLABELLED_RE.search(line):
                    self.assertIn("unverified", line.lower(), f"{rel}:{lineno} has unlabelled 90-95% claim")

    def test_template_csv_headers_cited_in_skills_match_templates_exactly(self):
        tpl_root = FW / "templates/project"
        tpl_headers = {}
        for p in tpl_root.rglob("*.csv"):
            lines = p.read_text(encoding="utf-8").splitlines()
            if lines:
                tpl_headers[p.relative_to(tpl_root).as_posix()] = lines[0].strip()
        for path in SKILL_FILES:
            text = path.read_text(encoding="utf-8")
            for rel_csv, expected_hdr in tpl_headers.items():
                # Whenever a skill gives an explicit "exact header:" / "exact columns:" for rel_csv, verify it matches
                pat = re.compile(re.escape(rel_csv) + r"[^\n]*exact\s+(?:header|columns?):\s*\n?\s*`([^`\n]+)`", re.I)
                for m in pat.finditer(text):
                    self.assertEqual(
                        m.group(1).strip(), expected_hdr,
                        f"{path.name}: header for {rel_csv} drifted from template",
                    )


class TestSingleSourceSkillsDistribution(ProjectCase):
    def test_init_and_migrate_copy_all_three_skill_folders_identically_from_source(self):
        src_hashes = _tree_hashes(FW / "skills")
        self.assertTrue(src_hashes)
        # 1. Fresh `rosctl init` copies identically to all 3 agent skill directories
        for target in (".claude/skills", ".agents/skills", ".agent/skills"):
            self.assertEqual(_tree_hashes(self.proj / target), src_hashes, f"init diverged in {target}")

        # 2. `rosctl migrate` re-syncs all 3 agent skill directories from single source
        (self.proj / ".claude/skills/q1-pipeline/SKILL.md").write_text("stale drift\n", encoding="utf-8")
        (self.proj / ".agent/skills/q1-write/SKILL.md").write_text("stale drift\n", encoding="utf-8")
        (self.proj / ".agents/skills/q1-verify/SKILL.md").write_text("stale drift\n", encoding="utf-8")
        st_path = self.proj / ".ros/state.json"
        st_path.write_text(json.dumps({"version": 2, "domain": "agriculture", "passed": {}, "approvals": {}}), encoding="utf-8")
        code, out = quiet(rosctl.main, ["migrate"])
        self.assertEqual(code, 0, out)
        for target in (".claude/skills", ".agents/skills", ".agent/skills"):
            self.assertEqual(_tree_hashes(self.proj / target), src_hashes, f"migrate diverged in {target}")


if __name__ == "__main__":
    unittest.main()
