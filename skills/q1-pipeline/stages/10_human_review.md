# Stage 10 — `human_review` (Human Review & Deep Revision Loop)

## Purpose
After internal adversarial AI review (`review`) is approved, **the human researcher takes direct control** of the
manuscript before any journal submission package is built.

## Hard Rules [C126, H30]
1. **Human-only direct editing:** From `review` approval until `human_review` sign-off, **ONLY the human researcher**
   edits `manuscript/*.md`, `ledgers/FIGURE_MANIFEST.csv`, `submission/TITLE_PAGE.md`, `submission/HIGHLIGHTS.md`, or
   `submission/COVER_LETTER.md`.
2. **AI is suggestions-only:** The AI assistant MUST NOT edit manuscript files directly or sign off. When asked for
   help, the AI writes concrete suggestions **only** inside `review/HUMAN_REVIEW_SUGGESTIONS_rN.md` for the researcher
   to accept or reject manually.
3. **Human-only sign-off (`H30`):** Signing off requires a real human terminal, confirmation of checklist item `H30`,
   and typing the exact phrase **`I ACCEPT FINAL MANUSCRIPT`**. This freezes the manuscript SHA-256 as the submission
   candidate.

## Required Outputs
- `review/HUMAN_REVIEW_BRIEF.md` — bilingual (EN + BN) map of every project output folder, open review issues, and
  editable manuscript files (generated automatically on `review` approval or via `rosctl human-review brief`).
- `review/HUMAN_REVIEW_ROUNDS.csv` — multi-round log produced by `rosctl human-review analyse` (`r1`, `r2`, …).
- `review/HUMAN_REVIEW_SUGGESTIONS_rN.md` — AI suggestions-only workspace with automated gate findings, human edit diff
  summary, and researcher accept/reject table.

## Workflow
1. Ensure `review/HUMAN_REVIEW_BRIEF.md` exists (`rosctl human-review brief`).
2. Wait for the researcher to read the brief and edit `manuscript/*.md` in their own editor.
3. Run `rosctl human-review analyse` after each round of human edits: diffs edits, records scrubbed Hermes local
   lessons, re-runs all manuscript/integrity gates, and writes `review/HUMAN_REVIEW_SUGGESTIONS_rN.md`.
4. If asked, add optional suggestions ONLY in `review/HUMAN_REVIEW_SUGGESTIONS_rN.md`. Never edit `manuscript/*.md`.
5. Repeat rounds until 0 blockers remain and the researcher is satisfied.
6. Run `rosctl gate human_review` and `rosctl packet human_review`, then stop and ask the researcher to run
   `rosctl approve human_review` (or `rosctl human-review sign-off`) in their own terminal and type
   `I ACCEPT FINAL MANUSCRIPT`.
