# Stage 9 (`review`): Independent Adversarial Q1 Review Panel

## Goal
Subject the manuscript to four independent adversarial reviewers (`editor`, `methods`, `domain`, `reproducibility`) with model/human diversity, strict 15-dimension scorecard grounding (`>= 4` on every dimension), zero unresolved major issues, a review-stage gap hunt, and human random spot-checks (`C46`, `C47`, `C56`, `C71`, `C91`, `H10`–`H21`, `H27`).

## Step-by-Step Procedure (One Action Per Step)

1. Generate and verify the stage reading manifest (`C128`):
   ```bash
   rosctl context review
   # Read every manifest file, write notes/ctx_review.md with L<n> + verbatim quotes
   rosctl context review --save-from notes/ctx_review.md
   rosctl context review --check
   ```
   - **If `rosctl context review --check` fails:** stop and fix the summary first.
   Then ask a cold reader (`C146`): `rosctl cold-reader --brain <claude|codex|opencode>`, or `rosctl cold-reader`, paste `review/COLD_READER_PACKET.md` into a new chat and save the answer with `rosctl cold-reader --answer <file> --reader "<model id or human: name>"`. Never answer it yourself: you know the study.
   - **If an answer begins with NOT STATED or misreads the study:** rewrite the title, abstract or last Introduction paragraph and ask a NEW reader; never edit the report.
2. Run four independent reviews in fresh contexts (giving ONLY `manuscript/`, `manuscript/figures/`, `refs/refs.bib`, `.ros/core/Q1_RUBRIC.md`, `.ros/domain/REPORTING.md`, `.ros/domain/PITFALLS.md`, and `submission/JOURNAL_PROFILE.md`) and write (>= 150 words each):
   - `review/REVIEW_editor_vN.md` (with `SCORE|<dimension>|<1-5>|<file:line evidence>` for all 15 dimensions)
   - `review/REVIEW_methods_vN.md`
   - `review/REVIEW_domain_vN.md`
   - `review/REVIEW_reproducibility_vN.md`
   - `review/REVIEW_stats_vN.md` as a fifth when the paper reports statistics (the gate warns when it is missing)
   - Every file MUST begin with `Reviewer: <model id or human: name>` (never `self`/`author`/`drafting agent`), and >= 1 reviewer MUST be a human or a model family absent from `ledgers/AI_USAGE_LOG.csv` (`C47`).
   - **If no independent reviewer model or human is available:** stop and ask the researcher; never fake a different reviewer name.
3. Build `review/ISSUES.csv` with exact header:
   `issue_id,reviewer,severity,location,issue,action,status,resolution_note`
   - Resolve every `major` issue by fixing the underlying code/manuscript, re-running affected gates, and updating `status` (`resolved` or `justified`) with concrete evidence.
4. Populate `review/Q1_SCORECARD.csv` with exact header:
   `dimension,score,evidence,reviewer`
   - Copy each score strictly from the reviewers' `SCORE|...|` lines (NEVER raise any score above the lowest reviewer score, `C71`).
   - All 15 dimensions MUST be >= `4` to pass `review`; if any dimension is < `4`, fix the paper and obtain a fresh independent review.
5. Write `review/GAP_HUNT_review.md` covering all 7 hidden-gap categories (`C91`).
6. Run the review verifiers, stage gate, and review packet generator (`C97`):
   ```bash
   rosctl check review
   rosctl check reviewers
   rosctl gate review
   rosctl packet review
   ```
7. STOP and hand `review/PACKET_review.md` to the researcher. The researcher personally performs the random number/claim spot-checks (`C56`), confirms `H10`–`H21` + `H27`, and runs `rosctl approve review` in their terminal.

## Worked Example

```bash
rosctl check review
rosctl check reviewers
rosctl gate review
rosctl packet review
```
(Researcher runs `rosctl approve review`, then `rosctl gate review` prints `review PASSED`.)

## Common Mistakes (From Real Evidence)

- **Self-review by the drafting model (`C47`, `E89`):** Blocked because `check_reviewer_diversity` compares `Reviewer:` against `ledgers/AI_USAGE_LOG.csv`.
- **Raising `Q1_SCORECARD.csv` above the lowest `SCORE` line (`C71`, `E77`):** Blocked fail-closed.
- **Marking a `major` issue `resolved` without re-running affected gates:** Cumulative gates (`C57`) re-verify `intake` through `review` automatically.

## Done When

- `rosctl check review` and `rosctl check reviewers` exit `0`.
- `rosctl packet review` reports `gate PASS (0 blockers)`.
- Researcher runs `rosctl approve review` and `rosctl gate review` prints `review PASSED`.
