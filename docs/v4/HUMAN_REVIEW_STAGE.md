# Stage `human_review` & Deep Revision Loop (v4.0)

## Position in Pipeline
Q1 Research OS v4.0 (`STATE_VERSION = 3`, `VERSION = "4.0.0"`) inserts **`human_review`** at position `10` — strictly
after `review` (position 9) and before `submission` (position 11):

`... -> manuscript (8) -> review (9) -> human_review (10, approval + manuscript freeze) -> submission (11) -> revision (12)`

## Key Controls (`C126`, `H30`)
1. **Bilingual Human Review Brief (`review/HUMAN_REVIEW_BRIEF.md`)**:
   - Auto-generated when `review` is approved (`rosctl approve review`) and refreshable via `rosctl human-review brief`.
   - Lists in English and Bangla what the researcher must personally verify, a complete map of every output folder/file
     with SHA-256 digests, open issues from `review/ISSUES.csv`, and exact editable targets (`manuscript/*.md`,
     `ledgers/FIGURE_MANIFEST.csv`, `submission/TITLE_PAGE.md`, `submission/HIGHLIGHTS.md`, `submission/COVER_LETTER.md`).
   - Captures `.ros/human_review_baseline.json` (hashes, text snapshots, `AI_USAGE_LOG` & `OUTPUT_MANIFEST` row counts).
2. **Human-Only Edit Enforcement (`C126`, `bin/roshuman.py:check_human_review_lock`)**:
   - Enforces `.claude/settings.json` deny rules (`CLAUDE_REQUIRED_DENY` includes `Edit/Write(/review/HUMAN_REVIEW_SIGN_OFF*)`,
     `Edit/Write(/review/HUMAN_REVIEW_ROUNDS.csv)`, `Bash(rosctl human-review sign-off*)`, `Bash(rosctl human-review brief*--reset-baseline*)`,
     `Bash(rosctl hermes accept-rule *)`, `Bash(rosctl hermes reject-rule *)`, `Bash(rosctl hermes rollback-rule *)`, `Bash(rosctl hermes pin-rules*)`).
   - Blocks AI edit markers (`<!-- edited-by-ai -->`, `[AI-EDITED]`), logged direct AI manuscript edits in
     `AI_USAGE_LOG.csv` after `human_review` opened, unapproved automated `rosctl run` commands that overwrite `manuscript/*.md` (even on non-zero exit),
     and any forged or hand-edited `review/HUMAN_REVIEW_ROUNDS.csv` lacking a hash-chain-verified `human-review-analyse` `rounds_sha` in `ledgers/STAGE_MANIFEST.jsonl`.
3. **Multi-Round Analysis & Hermes Local Learning (`rosctl human-review analyse`)**:
   - Diffs every human-edited file against the previous snapshot (`r1, r2, ...`), logs round stats to
     `review/HUMAN_REVIEW_ROUNDS.csv`.
   - Automatically records scrubbed local lessons via `roshermes.record_lesson()` so Hermes learns from the researcher's
     real editorial preferences without leaking unpublished prose or credentials.
   - Re-runs all manuscript, provenance, citation, caption, figure, stats, and Hermes gates.
   - Writes an AI-suggestions-only file (`review/HUMAN_REVIEW_SUGGESTIONS_rN.md`) where the AI may only propose changes
     for the researcher to accept or reject manually.
4. **Human-Only Final Sign-Off & Freeze (`H30`)**:
   - `rosctl approve human_review` or `rosctl human-review sign-off` runs strictly inside a human TTY (`approval_refusal`
     refuses AI sessions/CI/Studio jobs), requires a fresh `review/PACKET_human_review.md`, confirmation of `H30`, and
     typing the exact phrase **`I ACCEPT FINAL MANUSCRIPT`**.
   - Freezes `state["human_review_freeze"]["bundle_sha256"]` and logs `freeze_sha` in `ledgers/STAGE_MANIFEST.jsonl`.
   - `stage_submission` re-verifies the frozen hash; any post-sign-off change to `manuscript/*.md` blocks until re-signed.
5. **Backwards Compatibility (`rosctl migrate`)**:
   - Projects on state `v1` (S0–S10) or `v2` (v2/v3.x 12 stages) migrate cleanly via `rosctl migrate`: backs up to
     `state.v1.json` or `state.v2.json`, upgrades `ledgers/FIGURE_MANIFEST.csv` with `caption` (backfilling existing
     manuscript embeds atomically), migrates `blocked.stage`, refreshes local stage playbooks, merges v4 deny rules into
     `.claude/settings.json`, preserves all existing `passed` and `approvals` (noting grandfathered pre-v4 `submission`
     records if present), and opens `human_review` before `submission`.
