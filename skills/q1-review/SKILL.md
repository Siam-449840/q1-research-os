---
name: q1-review
description: Run an independent adversarial Q1 review panel (editor, methods, domain, reproducibility) and pre-reviews with strict model diversity, evidence-bound 15-dimension SCORE lines, and structured issue tracking. Use in review, revision, and pre-review steps (understanding, literature, protocol).
---

# Independent Adversarial Q1 Review Panel (`review`, `revision`)

An agent must NEVER self-review or inflate its own scores (`C46`, `C47`, `C68`, `C71`, `E77`, `E89`). Every reviewer runs in a fresh context without chat history or `PROPOSAL.md` author bias, and at least one reviewer MUST be a human or a different model family from the drafting model logged in `ledgers/AI_USAGE_LOG.csv` (`C47`).

## Step-by-Step Workflow (One Action Per Step)

1. Run `rosctl context review`, read every manifest file, save `.ros/context/review_<run>.md`, and confirm `rosctl context review --check` passes (`C128`).
2. Assemble the blind reviewer packet containing ONLY:
   `manuscript/`, `manuscript/figures/`, `refs/refs.bib`, `.ros/core/Q1_RUBRIC.md`, `.ros/domain/REPORTING.md`, `.ros/domain/PITFALLS.md`, and `submission/JOURNAL_PROFILE.md`.
   Do NOT pass chat transcripts or `PROPOSAL.md` author claims to the blind reviewers.
3. Run four independent reviews. Prefer `rosctl review-run <role> --brain <claude|codex|opencode>`: it runs a fresh session on
   the blind files only, saves the file and records the model. A review saved by hand is shown to the researcher as
   "independence NOT verified". Otherwise save each (>= 150 words) to `review/REVIEW_<role>_v<N>.md` where `<role>` is `editor`, `methods`, `domain`, and `reproducibility` (`C46`). For a paper with statistics also run `stats`:
   - First metadata line MUST be `Reviewer: <model-id or human: name>` (never `self`, `author`, or `drafting agent`).
   - At least one of the four reviewers MUST differ from the drafting model in `ledgers/AI_USAGE_LOG.csv` (`C47`).
   - **If you have no independent second model or human available:** STOP and report to the researcher; never fake a reviewer identity.
4. Require every reviewer to end their report with exact `SCORE` lines (`C71`), with the `editor` scoring all 15 dimensions from `.ros/core/Q1_RUBRIC.md`:
   ```text
   SCORE|<dimension_id>|<1-5>|<evidence with file:line>
   ```
   Valid 15 dimensions: `significance`, `novelty`, `positioning`, `design_validity`, `external_validity`, `statistical_rigor`, `baselines`, `robustness`, `reproducibility`, `reporting_standards`, `clarity`, `figures`, `limitations_honesty`, `implications`, `journal_fit`.
5. Build `review/Q1_SCORECARD.csv` with exact columns:
   `dimension,score,evidence,reviewer`
   - Each dimension's `score` MUST NOT exceed the lowest reviewer `SCORE` line for that dimension (`C71`) and MUST be >= `4` to pass `review`.
6. Record every major and minor defect in `review/ISSUES.csv` with exact columns:
   `issue_id,reviewer,severity,location,issue,action,status,resolution_note`
   - Fix all `major` issues in the actual code/manuscript, re-run affected gates, and re-review; never edit `Q1_SCORECARD.csv` upward without a new independent review.
7. Write `review/GAP_HUNT_review.md` covering all 7 categories (`Confounders`, `Assumptions`, `Contradictions`, `Negative results`, `Edge cases`, `Statistical risks`, `Unexplored connections`) with `[VERIFIED: ...]`, `[INFERRED: ...]`, `[HYPOTHESIS]`, or `[UNKNOWN]` labels (`C91`).
8. Run `rosctl check review`, `rosctl check reviewers`, and `rosctl gate review`.
9. Run `rosctl packet review` and STOP so the researcher completes random spot-checks (`C56`), confirms `H10`–`H21` + `H27`, and runs `rosctl approve review` in their terminal.

## Pre-Reviews Required Earlier (`C68`, `C81`)

- `review/PRE_REVIEW_understanding.md`: `Reviewer: <independent>`, `Verdict: proceed`, >= 150 words, >= 5 `Q:`/`A:` pairs answered by the researcher (`C81`).
- `review/PRE_REVIEW_literature.md` and `review/PRE_REVIEW_protocol.md`: `Reviewer: <independent not in AI_USAGE_LOG>`, `Verdict: proceed`, >= 150 words (`C68`).

## Worked Example: Valid Reviewer Tail & Scorecard Row

```text
Reviewer: human: domain-methodologist
... (>= 150 words of concrete critique with file:line refs) ...
SCORE|statistical_rigor|4|manuscript/manuscript.md:45 uses paired t-test with Holm adjustment and 95% CI.
```

`review/Q1_SCORECARD.csv`:
```csv
dimension,score,evidence,reviewer
statistical_rigor,4,manuscript/manuscript.md:45 paired t-test + Holm + CI,human: domain-methodologist
```

## Common Mistakes (From Real Evidence)

- **Same model drafting and reviewing (`C47`, `E89`):** Blocked when all `Reviewer:` lines match `ledgers/AI_USAGE_LOG.csv`.
- **Inflating `Q1_SCORECARD.csv` above the lowest reviewer `SCORE` line (`C71`, `E77`):** Blocked immediately.
- **Guessing ambiguous journal-reviewer comments in `revision` (`C96`):** Add a `**Clarification:**` block with >= 2 readings (`- Reading A: ...`, `- Reading B: ...`) and wait for the researcher's decision.

## Done When

- `rosctl check review` and `rosctl check reviewers` both exit `0`.
- `rosctl gate review` passes all checks and waits only for `rosctl approve review` (with fresh `review/PACKET_review.md`).
