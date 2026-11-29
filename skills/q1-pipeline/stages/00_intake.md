# intake: Proposal intake and lint

**Goal:** make sure the brief is specific enough that 90 % autonomous work will go in the right direction.
Garbage in, garbage out: a vague proposal is the single biggest threat to a Q1 outcome.

## Track first

`rosctl track show` says which track this project is on. The owner chose it at `rosctl init --track A|B`; only the
owner can switch it (`rosctl track set`, in a real terminal), and a switch resets every pass and approval.

- **Track A (no proposal yet):** intake checks only `proposal/BRIEF.md`. Interview the owner in short rounds (the
  `q1-proposal` skill, Mode A) and help them fill the brief in their own words: topic, question idea, data idea,
  setting, journal idea. Write no gap claims, references or DOIs now: they come from the literature stage, and you
  draft PROPOSAL.md only after the literature approval. Then `rosctl gate intake`. Editing the brief later makes the
  later stages stale (`rosctl change proposal/BRIEF.md --reason "..."`).
- **Track B (the owner's proposal):** follow the steps below. A `proposal/BRIEF.md` in a Track B project blocks
  intake, and so does a PROPOSAL.md Metadata line that names the other track.

## Steps (Track B)

1. Read `PROPOSAL.md` completely, then `.ros/domain/DOMAIN.md`.
2. If the owner gave a Word, PDF or text proposal, run `rosctl import-proposal <file>` first and read
   `proposal/IMPORT_REPORT.md`. Restructure the imported text into the template using only the owner's words; list
   every missing section as a question for the owner. Then run `rosctl lint-proposal`. Record the score.
   If Method source is own, read `protocol/OWNER_METHOD.md` and implement it as written later; never edit it.
3. Beyond the linter, judge the proposal as a demanding PI would. For each item, write a finding:
   - Is the contribution one clear sentence a Q1 editor would care about? Is it more than "apply method
     M to region R"? If it is only that, propose 2–3 sharper framings (new question, transfer test,
     mechanism, decision-relevant metric).
   - Are hypotheses falsifiable, with rival explanations and decision rules?
   - Is the validation strategy matched to the data's dependence structure (see
     `.ros/domain/PITFALLS.md`)?
   - Are the baselines the strongest current ones (not straw men)?
   - Is every dataset realistically accessible under the stated constraints?
   - Do the target journals actually publish this type of paper?
4. Do **not** rewrite the owner's intent. Use the `q1-proposal` skill to propose concrete edits as a
   diff or a list, and ask the owner to accept/reject each. The owner edits `PROPOSAL.md` (or tells you
   to apply the accepted edits).
5. Re-run `rosctl lint-proposal` until it has no blockers, then `rosctl gate intake`.

## Output

- A short "Proposal review" checkpoint (what is strong, what is risky, accepted edits).
- `ledgers/DECISION_LOG.csv` rows for any framing decision.

## Failure modes

- Accepting a "new region, same method" contribution without challenge.
- Silently changing the research question.
- Starting literature with datasets that have never been opened.

## v1.5 proposal requirements (enforced by `rosctl lint-proposal`, C67)

The intake gate now blocks a proposal unless it has: >= 5 prior works cited by DOI or `[@citekey]` in
"State of Knowledge and Gap"; a gap type (evidence, method, data/coverage, contradiction, transferability);
for every hypothesis a rival explanation, discriminating prediction, decision rule and smallest effect size
of interest; access status for every dataset; an uncertainty method (bootstrap, CI, posterior...); a
multiplicity method (Holm, FDR...) or "single confirmatory test"; a sample-size, power or precision
justification; a null-result plan ("If hypotheses fail"); >= 3 threats each with a mitigation; >= 3 planned
figures. Labels alone do not count: write the method. Never invent references to reach five: if the owner
has fewer, search first (`rosctl search`) and add only works you can verify.
