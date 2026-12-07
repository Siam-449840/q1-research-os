# revision: Revision and rebuttal

Stage 11 starts only after the owner has submitted and the journal has answered. It is separate from the
approved Stage 10 record: it never edits that record, it adds the response and the targeted changes.

## Steps

1. The owner pastes the decision letter into `review/DECISION_LETTER.md`.
2. Split it into atomic comments. In `review/RESPONSE_TO_REVIEWERS.md`, for every comment write:

   ```
   **Comment R1.3:** <verbatim reviewer text>
   **Response:** <thank briefly; agree / partly agree / respectfully disagree; what we did>
   **Change:** <section, line or figure; quote the new text>
   ```

   **Clarification protocol (C96).** If a comment can reasonably mean more than one thing (vague "improve the
   discussion", no location, two reviewers asking for opposite changes), do not guess. Add, right after it:

   ```
   **Clarification:** ambiguous
   - Reading A: <one reading>
   - Reading B: <another reading>
   - Decision: owner chose Reading A        (or)   - Decision: asked the editor: <specific question>
   ```

   Ask the owner which reading to answer, or draft a question to the editor for the owner to send. Only the owner
   decides; the gate blocks a block with fewer than two readings or no decision. Detecting ambiguity is your
   judgement: the gate cannot tell that an unmarked comment was ambiguous.

3. Classify each: text fix / new analysis / new data / disagreement. New analyses go through analysis–figures
   with a `## Deviations` entry ("added at reviewer request") and new provenance rows.
4. Disagree only with evidence (data, citations with CLAIM_SUPPORT rows), never with tone.
5. Re-run `rosctl gate manuscript` and a fresh `q1-review` on the changed parts.
6. Produce a tracked-changes version for the journal when the owner asks.
7. `rosctl gate revision`. The owner submits the revision personally.

## v1.2 requirement (enforced)

Every `**Change:**` line quotes the new manuscript text; `rosctl` checks that the quote exists in the
manuscript [E127].
