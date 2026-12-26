# Stage 0 (`intake`): Proposal Intake, Writing Profile & Lint

## Goal
Validate that the researcher's proposal (`PROPOSAL.md` on Track B, or `proposal/BRIEF.md` on Track A) is specific, falsifiable, feasible, and has a researcher-fixed Stage 0 `writing_profile` before any literature search or coding begins.

## Step-by-Step Procedure (One Action Per Step)

1. Generate and verify the stage reading manifest (`C128`):
   ```bash
   rosctl context intake
   # Read every manifest file, write notes/ctx_intake.md with L<n> + verbatim quotes (>= 12 chars)
   rosctl context intake --save-from notes/ctx_intake.md
   rosctl context intake --check
   ```
   - **If `rosctl context intake --check` fails:** stop, re-read the missing/misquoted file, fix the summary, and re-run before editing anything.
2. Check the project's proposal track (`C104`):
   ```bash
   rosctl track show
   ```
   - Never run `rosctl track set` yourself (owner-only).
3. If the researcher provided an external proposal file (`.md`, `.txt`, `.docx`, `.pdf`), import it without overwriting existing owner text (`C86`):
   ```bash
   rosctl import-proposal <path_to_file>
   ```
   This writes `proposal/IMPORT_REPORT.md` and preserves the original read-only under `proposal/source/`.
   - **If `import-proposal` fails (missing `pandoc`/`pdftotext` or scanned PDF):** stop and report the exact error to the researcher.
4. Check which track applies:
   - **Track A:** Fill `proposal/BRIEF.md` with the researcher (do NOT draft `PROPOSAL.md` until after `literature` approval).
   - **Track B:** Complete every required section in `PROPOSAL.md` (`C21`, `C22`, `C67`, `C84`, `C85`), including the mandatory **`### Writing Profile`** block inside `## 0. Metadata` (`C130`):
     - `Author count:` `single (1)` | `multiple (N)`
     - `Manuscript language:` default `English`; `Bangla` or other only if target journal requires it
     - `English variant:` `US` | `UK` | `not applicable`
     - `Discipline style:` `STEM` | `Social science` | `Humanities` | `journal-defined`
     - `Voice preference:` `journal default` | `active "we" allowed` | `mostly passive`
     - `Journal language guide URL:` official `https://` URL + 6 `Guide — ...` lines (`language`, `US/UK English`, `voice and person`, `tense`, `abbreviations`, `units`) quoted from the guide or `not specified in guide`.
   - **If `Method source: own` (`C84`):** ensure the researcher wrote `protocol/OWNER_METHOD.md` (>= 150 words; agents never edit it).
   - **If any researcher input is missing:** write `UNKNOWN — needs researcher` and ask the researcher; never invent values (`E144`).
   - **Track A and the researcher has no idea yet:** offer 2-3 options in `notes/IDEA_OPTIONS.md` (question, data, closest known works, risk). The researcher chooses and writes `proposal/BRIEF.md` in their own words; log the choice with `decided_by`. Never choose for them.
5. Log any intake design decision in `ledgers/DECISION_LOG.csv` with exact header:
   `timestamp_utc,stage,decision,options_considered,rationale,decided_by`
6. Run the intake verifiers (Track A: only `rosctl gate intake`; PROPOSAL.md is drafted after the literature stage, leave it alone now):
   ```bash
   rosctl lint-proposal
   rosctl writing-profile check
   rosctl check permissions
   rosctl gate intake
   ```
   - **If `rosctl gate intake` fails:** list every blocker with its exact section/line and resolve with the researcher (max 3 retries before stopping).

## Worked Example

```bash
rosctl track show
rosctl lint-proposal
rosctl writing-profile check
rosctl gate intake
```
Expected final output: `intake PASSED. Next stage: understanding`

## Common Mistakes (From Real Evidence)

- **Blank or guessed `writing_profile` (`E146`, `E147`):** Leaving `<placeholder>` or guessing `author_count`/`english_variant` blocks `lint-proposal` and `approve proposal`.
- **Leading research questions (`E83`, `E84`, `C22`):** "Why does model A beat model B?" is blocked; use neutral phrasing ("How does model A compare with model B?").
- **Fewer than 5 prior works cited by DOI in `## 3. State of Knowledge and Gap` (`C67`):** Blocks `intake` immediately.
- **Unresolved `UNKNOWN — needs researcher` markers left in `PROPOSAL.md` (`C132`, `E144`):** Resolve every marker with the researcher before passing the gate.

## Done When

- `rosctl context intake --check` exits `0`.
- `rosctl lint-proposal` and `rosctl writing-profile check` exit `0` (Track B).
- `rosctl gate intake` prints `intake PASSED`.
