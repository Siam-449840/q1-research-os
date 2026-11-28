# review: Adversarial Q1 review

**Goal:** find every reason a Q1 journal could reject the paper, and fix it before submission.

## Steps

1. Run the `q1-review` skill. It must use **fresh, independent reviewers** that did not write the
   paper: a new agent session, a subagent with no drafting history, or a different model. Reviewers get
   only: `manuscript/`, figures, `refs/refs.bib`, `.ros/core/Q1_RUBRIC.md`, the domain reporting
   checklist and the target journal's scope.
2. Panel: (a) methods/statistics expert, (b) domain expert, (c) handling editor (runs the desk-reject
   simulation first), (d) reproducibility auditor (tries to rerun `analysis/run_all.sh` from a clean
   clone and checks NUMBER_PROVENANCE by script).
3. Each reviewer writes major and minor issues to `review/ISSUES.csv` and a report (≥ 150 words) to
   `review/REVIEW_editor_vN.md`, `REVIEW_methods_vN.md`, `REVIEW_domain_vN.md`,
   `REVIEW_reproducibility_vN.md`. The gate requires all four.
4. The editor consolidates scores into `review/Q1_SCORECARD.csv` (every dimension, score 1–5, evidence,
   and the `reviewer` role that gave it; `self`/`author` are rejected as not independent).
5. Run the literature audit tools (see `q1-verify`): `academic-refchecker`, `bibvet`, and an
   adversarial PaperQA2 query "What evidence contradicts our main claims?" if allowed.
6. Fix loop: address each major issue (new analysis → back to analysis/recompute/figures with deviations logged; text →
   manuscript). Mark `resolved` with a note, or `justified` with a written argument. Re-review the changed parts
   with a fresh reviewer.
7. **Gap hunt.** Copy `review/GAP_HUNT_TEMPLATE.md` to `review/GAP_HUNT_review.md` and hunt for what a hostile
   reviewer would find: confounders, assumptions, contradictions, negative results, edge cases, statistical risks
   and unexplored connections. Label every item with exactly one of `[VERIFIED: evidence]`, `[INFERRED: evidence]`,
   `[HYPOTHESIS]` or `[UNKNOWN]` (evidence = a @citekey or DOI in refs.bib, or a project file such as
   `results/x.csv#L4`). An empty category needs `None found.` and `Searched: <how>`. Never upgrade a hypothesis to
   VERIFIED without the evidence; open items are shown to the owner.
8. Repeat until every dimension ≥ 4 and no major issue is open. Then `rosctl gate review`.

## Human gate

The owner reads the reviews, the scorecard and the diff of changes, and runs `rosctl approve review`.
Honest note for the owner: this is an internal standard; real reviewers may still disagree.

## v1.2 requirements (enforced)

Each `REVIEW_*.md` contains `Reviewer: <model id or human name>`; at least one reviewer must be a human or a
model other than the drafting model in `AI_USAGE_LOG.csv` [E89,E135]. At `rosctl approve review` the owner answers
checklist items H10-H21 and personally verifies a random sample of 3 numbers and 3 claims [E133].

## v1.5 requirements (enforced)

- Each reviewer writes `SCORE|<dimension>|<1-5>|<evidence>` lines for the rubric dimensions they assess.
  Copy them into `review/Q1_SCORECARD.csv`; a scorecard value above the lowest reviewer score for that
  dimension, or a dimension no reviewer scored, blocks review (C71).
- Remind the owner of H27: open the code for each `PROTOCOL_EXECUTION` row before approving.
