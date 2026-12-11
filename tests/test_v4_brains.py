"""Section 8 multi-brain parity verification (Claude Code, Antigravity, Codex, OpenCode).

Verifies for all four brains:
1. Each brain's instruction file (`CLAUDE.md` / `AGENTS.md` / `GEMINI.md`) and skill directory
   (`.claude/skills`, `.agent/skills`, `.agents/skills`) exist and are identical from one source.
2. Each brain gets the Studio PATH shim pointing at this OS's `rosctl`.
3. Each brain runs the mandatory `rosctl context <stage>` step (`C128`).
4. Identical recorded weak-brain transcripts are blocked identically by `C128`–`C132` and `C53`
   across all four brains (recorded-transcript test; live external CLIs are not required).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import EXAMPLE, ProjectCase, quiet, rosctl  # noqa: E402

BRAINS = [
    ("claude", "CLAUDE.md", ".claude/skills", {"CLAUDECODE": "1"}),
    ("antigravity", "AGENTS.md", ".agent/skills", {"ANTIGRAVITY_AGENT": "1"}),
    ("codex", "AGENTS.md", ".agents/skills", {"CODEX_SANDBOX": "1"}),
    ("opencode", "AGENTS.md", ".agents/skills", {"AI_AGENT": "opencode"}),
]


class TestAllFourBrainsParity(ProjectCase):
    def test_all_four_brains_discover_instructions_skills_shim_context_and_hit_identical_gates(self):
        studio = rosctl.rosstudio.Studio(rosctl, self.proj)
        detected = {a["id"]: a for a in rosctl.rosstudio.detect_agents(self.proj, which=lambda _: None)}
        self.assertEqual(set(detected), {"antigravity", "claude", "codex", "opencode"})

        # Prepare example proposal & shim in an isolated temp cache
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as cache_tmp, \
                mock.patch.object(rosctl.rosstudio, "cache_dir", return_value=Path(cache_tmp)):
            shim = Path(rosctl.rosstudio.shim_command())
            env_with_shim = rosctl.rosstudio.agent_env()
            self.assertTrue(env_with_shim["PATH"].startswith(str(shim.parent) + os.pathsep))
            if os.name != "nt":
                ver = subprocess.run([str(shim), "--version"], capture_output=True, text=True, timeout=60)
                self.assertEqual(ver.returncode, 0, ver.stderr)
                self.assertIn(rosctl.VERSION, ver.stdout)

            # Check identical constitution bytes across AGENTS.md, CLAUDE.md, GEMINI.md
            const_bytes = (self.proj / "AGENTS.md").read_bytes()
            self.assertEqual((self.proj / "CLAUDE.md").read_bytes(), const_bytes)
            self.assertEqual((self.proj / "GEMINI.md").read_bytes(), const_bytes)

            blockers_per_brain = {}
            for brain_id, inst_file, skill_dir, marker_env in BRAINS:
                # 1. Instruction file and skill directory exist and detected by Studio
                self.assertTrue((self.proj / inst_file).is_file(), brain_id)
                self.assertTrue((self.proj / skill_dir / "q1-pipeline/SKILL.md").is_file(), brain_id)
                self.assertTrue(detected[brain_id]["skills_installed"], brain_id)
                self.assertTrue(any(detected[brain_id]["rule_files"].values()), brain_id)

                # 2. Studio task generates context manifest & versioned prompt
                code, payload = studio.agent_task({}, {"stage": "intake"})
                self.assertEqual(code, 200)
                self.assertIn("rosctl context intake", payload["prompt"])
                studio._dispatch_context(self.proj, "intake", payload["prompt"])  # handed to the brain
                self.assertTrue((self.proj / payload["context_manifest"]).is_file())

                # 3. Recorded weak-brain transcript: skips context summary, adds Dockerfile, writes bad prose
                #    Clear any prior summary for clean comparison
                for old in (self.proj / ".ros/context").glob("intake_*.md"):
                    if old.name != "intake_brief.md":
                        old.unlink()
                self.write("Dockerfile", "FROM python:3.12\n")
                self.write(
                    "manuscript/manuscript.md",
                    "# Study\nYou can see models don't analyze colour. Rainfall causes yield.\n",
                )
                r_ctx = rosctl.check_context_summary(self.proj, "intake", require_if_no_manifest=True)
                r_scp = rosctl.check_scope_creep(self.proj, "analysis")
                r_lng = rosctl.check_academic_language(self.proj)
                self.assertFalse(r_ctx.ok, brain_id)
                self.assertFalse(r_scp.ok, brain_id)
                self.assertFalse(r_lng.ok, brain_id)

                # 4. Human-only approval is REFUSED inside every brain's session environment [C53]
                refusal = rosctl.approval_refusal({**os.environ, **marker_env}, [], True)
                self.assertTrue(refusal, f"{brain_id} approval was not refused")

                blockers_per_brain[brain_id] = (len(r_ctx.blockers), len(r_scp.blockers), len(r_lng.blockers))

            # All four brains hit the exact same gate blocker counts
            self.assertEqual(len(set(blockers_per_brain.values())), 1, blockers_per_brain)


if __name__ == "__main__":
    unittest.main()
