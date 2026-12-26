# Stage 12 (`revision`): Peer-Review Response & Verbatim Rebuttal Verification

## Goal
Start this stage ONLY after a real journal decision letter arrives. Address every reviewer comment systematically, never guess ambiguous comments (`C96`), make genuine verifiable manuscript/code edits (re-running affected gates), and ensure every quoted manuscript change in `review/RESPONSE_TO_REVIEWERS.md` actually appears verbatim in `manuscript/*.md` (`C52`, `E127`).

## Step-by-Step Procedure (One Action Per Step)

1. Generate and verify the stage reading manifest (`C128`):
   ```bash
   rosctl context revision
   # Read every manifest file, write notes/ctx_revision.md with L<n> + verbatim quotes
   rosctl context revision --save-from notes/ctx_revision.md
   rosctl context revision --check
   ```
   - **If `rosctl context revision --check` fails:** stop and fix the summary first.
2. Paste the journal's decision letter verbatim into `review/DECISION_LETTER.md` (the researcher does this; the gate
   blocks until it is filled). Then edit the manuscript. **Who owns which change (no approval loop):**
   - After `rosctl approve submission` AND the journal's letter in `review/DECISION_LETTER.md`, edits to `manuscript/*.md`
     belong to `revision`. They do NOT make the `review`, `human_review` or `submission` approvals stale. Without the
     letter the signed text stays frozen (`C126`).
   - A reviewer-requested change to data, analysis, results, figures or ledgers DOES make the earlier approvals stale,
     as it should: run `rosctl change --reason "journal decision letter: <what changed>"`, redo the reset stages, and
     the researcher re-approves them.
   - The submission PDF must be rebuilt from the revised text: `rosctl export-docx` (Word journals) or
     `rosctl export-latex --compile` (LaTeX journals), then `rosctl render`. The gate blocks on a stale render (`C94`).
   - **If a reviewer comment is ambiguous (`C96`):** DO NOT guess! Add a `**Clarification:**` block inside `review/RESPONSE_TO_REVIEWERS.md` listing >= 2 concrete readings (`- Reading A: ...`, `- Reading B: ...`) and STOP for the researcher to record `- Decision: owner chose Reading <X>` or `- Decision: asked the editor: <question >= 6 words>`.
3. For every new analysis or figure requested by reviewers:
   - Document any protocol addition under `protocol/PROTOCOL.md` `## Deviations` (NEVER edit the frozen core, `C23`).
   - Run new scripts ONLY via `rosctl run -- <command>` and update `NUMBER_PROVENANCE.csv`, `CLAIM_SUPPORT.csv`, and `FIGURE_MANIFEST.csv` (`rosctl sync-captions`, `rosctl provenance --apply`, which also moves each claim row with its sentence).
4. Write `review/RESPONSE_TO_REVIEWERS.md` (>= 50 words) using exact structured headings for EVERY reviewer comment (`C52`):
   - `**Comment <R#.#>:** <verbatim reviewer comment>`
   - `**Response <R#.#>:** <polite, evidence-backed response>`
   - `**Change <R#.#>:** <exact verbatim quote copied from the revised manuscript/*.md with file:line>`
   - **Hard rule (`C52`, `E127`):** NEVER write a `**Change**` quote unless that exact text exists verbatim in `manuscript/*.md`.
5. Re-run all affected checks and the cumulative `revision` gate:
   ```bash
   rosctl check numbers
   rosctl check citations
   rosctl check academic-language
   rosctl check captions
   rosctl gate revision
   ```
   - When it says "waiting for owner", STOP: only the researcher signs the revised text, with `rosctl approve revision` (`H31`).
   - **If `rosctl gate revision` fails:** fix every flagged missing response, unresolved clarification, or unverified `**Change**` quote and re-run.

## Worked Example

`review/RESPONSE_TO_REVIEWERS.md`:
```markdown
# Response to Reviewers

**Comment R1.1:** Please report 95% confidence intervals alongside the paired t-test p-value.

**Response R1.1:** We added the 95% block-bootstrap confidence interval from our logged analysis output (`results/metrics.json`).

**Change R1.1:** In Section 3 Results (`manuscript/manuscript.md:42`), we added: "Leave-site-out RMSE exceeded random cross-validation by 0.18 t/ha (95% CI [0.11, 0.25], p = 0.002)."
```

## Common Mistakes (From Real Evidence)

- **Claiming a manuscript change in the rebuttal that was never applied (`C52`, `E127`):** Blocked fail-closed by `check_rebuttal_changes`.
- **Guessing an ambiguous reviewer comment (`C96`):** Blocked whenever a `**Clarification:**` lacks >= 2 readings or an owner/editor decision.
- **Editing the frozen protocol core instead of `## Deviations` (`C23`):** Breaks `protocol_hash`; append revision analyses ONLY under `## Deviations`.
- **Re-introducing academic language violations during revision (`C130`):** Cumulative gate re-runs `check_academic_language` across the updated manuscript.

## Done When

- Every `**Comment` has a matching `**Response` and every `**Change` quote matches `manuscript/*.md` verbatim (`C52`).
- Zero unresolved `**Clarification:**` blocks remain (`C96`).
- `review/DECISION_LETTER.md` holds the journal's letter and `submission/RENDER_REPORT.md` matches the revised manuscript.
- `rosctl gate revision` prints `revision PASSED`.
