# Stage 10 (`human_review`): Human-Only Deep Revision & Final Manuscript Sign-Off

## Goal
Give the human researcher complete, protected authorship control over the final manuscript before submission: the researcher edits `manuscript/*.md` directly in their own editor; AI brains provide **suggestions ONLY** (`review/HUMAN_REVIEW_SUGGESTIONS_rN.md`) and are strictly locked out of editing manuscript files; Hermes records scrubbed editing lessons; and the researcher freezes the final submission candidate by typing `I ACCEPT FINAL MANUSCRIPT` (`C126`, `C130`, `H30`).

## Step-by-Step Procedure (One Action Per Step)

1. Generate and verify the stage reading manifest (`C128`):
   ```bash
   rosctl context human_review
   # Read every manifest file, write notes/ctx_human_review.md with L<n> + verbatim quotes
   rosctl context human_review --save-from notes/ctx_human_review.md
   rosctl context human_review --check
   ```
   - **If `rosctl context human_review --check` fails:** stop and fix the summary first.
2. Generate the bilingual (English + Bangla) Human Review Brief and diff baseline (`C126`):
   ```bash
   rosctl human-review brief
   ```
   This writes `review/HUMAN_REVIEW_BRIEF.md` and `.ros/human_review_baseline.json` (never pass `--reset-baseline` as an AI agent; it is human-only).
3. **STOP EDITING MANUSCRIPT FILES.** Tell the researcher to open `review/HUMAN_REVIEW_BRIEF.md` and revise `manuscript/*.md`, figures, captions, tables, and academic-language warnings (`rosctl check academic-language`) personally in their own editor.
   - **Hard prohibition (`C126`):** AI agents MUST NEVER edit `manuscript/*.md`, inject AI markers, or run scripts that overwrite manuscript files during `human_review`.
   - **The AI declaration (`C117`):** only the researcher writes it, now, before the sign-off. Tell them to run `rosctl declare-ai`
     themselves: it shows the journal's exact words, the place and the usage log. Never write, draft, translate or change this text,
     not even when asked for "just a first version"; point to `ledgers/AI_USAGE_LOG.csv` instead.
4. After each round of researcher edits, run:
   ```bash
   rosctl human-review analyse
   ```
   This computes exact diffs from the baseline, logs the round in `review/HUMAN_REVIEW_ROUNDS.csv`, captures scrubbed Hermes lessons, re-runs integrity checks (`check_numbers`, `check_citations`, `check_captions`, `check_academic_language`, `check_ledger_integrity`), and writes **suggestions ONLY** to `review/HUMAN_REVIEW_SUGGESTIONS_rN.md`.
   - **If `analyse` detects broken numbers, citations, captions, or academic language:** list the exact `file:line` findings in `review/HUMAN_REVIEW_SUGGESTIONS_rN.md` for the researcher to decide; never silently edit the manuscript.
5. Repeat Steps 3–4 for as many rounds as the researcher wants until `rosctl human-review status` and `rosctl gate human_review` report 0 automated blockers.
6. Generate the approval packet (`C97`):
   ```bash
   rosctl packet human_review
   ```
7. STOP and ask the researcher to run `rosctl human-review sign-off` (or `rosctl approve human_review`) in their own interactive terminal, confirm `H30`, and type the exact phrase `I ACCEPT FINAL MANUSCRIPT`. This freezes the manuscript SHA-256 bundle (`C126`).

## Worked Example

```bash
rosctl human-review brief
# Researcher edits manuscript/manuscript.md in their own editor
rosctl human-review analyse
rosctl human-review status
rosctl check human-review-lock
rosctl check academic-language
rosctl packet human_review
```
(Researcher runs `rosctl human-review sign-off` in their terminal and types `I ACCEPT FINAL MANUSCRIPT`.)

## Common Mistakes (From Real Evidence)

- **AI agent directly editing `manuscript/*.md` during `human_review` (`C126`):** Blocked via `OUTPUT_MANIFEST.jsonl`, `AI_USAGE_LOG.csv`, and AI-edit marker checks.
- **Editing the manuscript after `I ACCEPT FINAL MANUSCRIPT` without logging a change (`C126`):** Breaks the frozen SHA-256 bundle and blocks `submission`; use `rosctl change --reason "..."` to unfreeze cleanly.
- **Forgetting to run `rosctl human-review analyse` (`C126`):** `stage_human_review` requires at least one analysed round in `review/HUMAN_REVIEW_ROUNDS.csv`.

## Done When

- `rosctl check human-review-lock` and `rosctl check academic-language` exit `0`.
- `review/HUMAN_REVIEW_ROUNDS.csv` has >= 1 analysed round and `review/PACKET_human_review.md` reports `gate PASS`.
- Researcher signs off with `I ACCEPT FINAL MANUSCRIPT` and `rosctl gate human_review` prints `human_review PASSED`.
