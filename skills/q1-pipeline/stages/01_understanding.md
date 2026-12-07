# Stage 1 (`understanding`): Field Understanding & Independent Examiner

## Goal
Confirm the human researcher genuinely understands the core concepts, key methods, and open debates of the field before literature synthesis and protocol design (`C81`, `H29`, `E136`).

## Step-by-Step Procedure (One Action Per Step)

1. Generate and verify the stage reading manifest (`C128`):
   ```bash
   rosctl context understanding
   # Read every manifest file, write notes/ctx_understanding.md with L<n> + verbatim quotes
   rosctl context understanding --save-from notes/ctx_understanding.md
   rosctl context understanding --check
   ```
   - **If `rosctl context understanding --check` fails:** stop and fix the summary before editing any file.
2. Add at least 10 foundational references by DOI ONLY via `rosctl add-ref` (`C01`, `C81`):
   ```bash
   rosctl add-ref <DOI_1> <DOI_2> ...
   rosctl verify-refs
   ```
   This populates `refs/refs.bib` and `ledgers/REFERENCE_VERIFICATION.csv`.
   - **If a DOI fails resolution:** stop and report the unresolvable DOI; never write BibTeX from memory.
3. Help the researcher populate `understanding/UNDERSTANDING.md` with three mandatory sections (`C81`):
   - `## Core concepts`: >= 10 bullet entries, each citing a verified `[@citekey]` in `refs/refs.bib`.
   - `## In my own words`: >= 300 words written **by the human researcher** explaining the problem, main methods, and open debate (do NOT ghostwrite this section for the researcher).
   - `## What I do not know yet`: >= 3 honest bullet points listing real knowledge gaps.
4. Arrange an independent examiner (human supervisor or different model family not logged as drafting in `ledgers/AI_USAGE_LOG.csv`) to write `review/PRE_REVIEW_understanding.md` (>= 150 words) starting with:
   ```markdown
   Reviewer: <human name or independent model id>
   Verdict: proceed
   ```
   and containing >= 5 examiner questions (`Q1:`..`Q5:`) answered by the researcher (`A1:`..`A5:`).
   - **If `Verdict` is `revise`:** ask the researcher to study the flagged gaps and answer follow-up questions before re-checking.
5. Run the gate and prepare the human review packet (`C97`):
   ```bash
   rosctl gate understanding
   rosctl packet understanding
   ```
   - **If checks fail:** report exact blockers and fix them; never fabricate examiner Q&A.
6. STOP and ask the researcher to read `review/PACKET_understanding.md` and run `rosctl approve understanding` (`H29`) in their own terminal, then re-run `rosctl gate understanding`.

## Worked Example

`understanding/UNDERSTANDING.md`:
```markdown
# Understanding
## Core concepts
- Spatial autocorrelation: nearby plots share weather and soil [@roberts2017cross].
... (>= 10 cited bullets)
## In my own words
... (>= 300 words written by the researcher)
## What I do not know yet
- How agro-ecological zone boundaries were digitised.
- Magnitude of district reporting error.
- Interaction between irrigation timing and heat stress.
```

## Common Mistakes (From Real Evidence)

- **AI writing `## In my own words` or `A1:`..`A5:` (`E136`, `H29`):** Violates human-expertise gate; always have the researcher author their own explanation and answers.
- **Citing a `[@citekey]` absent from `refs/refs.bib` (`C81`):** Blocked; add every reference via `rosctl add-ref <DOI>`.
- **Fewer than 5 paired `Q:`/`A:` lines or missing `Verdict: proceed` (`C81`, `C68`):** Blocks `stage_understanding`.

## Done When

- `rosctl context understanding --check` exits `0`.
- `rosctl packet understanding` reports `gate PASS (0 blockers)` and writes `review/PACKET_understanding.md`.
- Researcher runs `rosctl approve understanding` and `rosctl gate understanding` prints `understanding PASSED`.
