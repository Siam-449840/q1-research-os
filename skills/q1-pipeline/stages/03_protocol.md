# Stage 3 (`protocol`): Proposal Approval, Journal Profile & Protocol Freeze

## Goal
Lock the approved proposal (`C101`), ground every journal rule verbatim in the target journal's official author guide (`C72`, `C105`, `C107`), complete the full analysis protocol (`protocol/PROTOCOL.md`) with numbered pre-registered analyses (`A1`, `A2`, ...), and freeze its SHA-256 hash before touching real data (`C23`, `C24`).

## Step-by-Step Procedure (One Action Per Step)

1. Generate and verify the stage reading manifest (`C128`):
   ```bash
   rosctl context protocol
   # Read every manifest file, write notes/ctx_protocol.md with L<n> + verbatim quotes
   rosctl context protocol --save-from notes/ctx_protocol.md
   rosctl context protocol --check
   ```
   - **If `rosctl context protocol --check` fails:** stop and fix the summary first.
2. Complete the proposal approval loop before freezing the protocol (`C101`, `C102`, `C103`):
   - **Track B (owner's proposal):**
     - If public data is planned, run `rosctl search-data "<query>"` so `ledgers/DATA_SEARCH_LOG.csv` and `data/DATA_CANDIDATES.csv` are populated (`C103`).
     - Obtain an independent second review writing `proposal/SUGGESTION_REPORT_r1.md` (with sections: already studied, gap check, alternatives, dataset availability, counter-evidence, and the first 12 characters of the sha256 of the `PROPOSAL.md` it judged) and `proposal/SUGGESTIONS.csv` (`id,severity,area,suggestion,why,evidence_citekey,quote,label,owner_decision,owner_note`).
     - STOP for the researcher to decide every `BLOCKER`/`MAJOR` row and run `rosctl approve proposal` in their terminal.
   - **Track A (agent-drafted proposal):**
     - Draft `PROPOSAL.md` with `Proposal track: A`, complete `### Writing Profile`, and verbatim quotes for every gap citation; verify `rosctl lint-proposal` and `rosctl writing-profile check`; STOP for the researcher to run `rosctl approve proposal`.
3. Discover the target journal and save its official guide pages + >= 2 recent open-access exemplars (`C72`, `C105`, `C107`):
   ```bash
   rosctl journal discover "<Exact Primary Target Journal Name>"
   rosctl journal save <guide_url> --to guide --name author-guidelines
   rosctl journal save <exemplar1_url> --to exemplar --name exemplar1
   rosctl journal save <exemplar2_url> --to exemplar --name exemplar2
   ```
   This saves readable text under `submission/guide/` (or `submission/GUIDE_FOR_AUTHORS.txt`) and `submission/exemplars/`.
   - **If `rosctl journal save` returns 403 or login required:** stop and ask the researcher to save the official guide page from their browser into `submission/guide/` or `submission/GUIDE_FOR_AUTHORS.txt`.
4. Build `submission/JOURNAL_PROFILE.md` (>= 80 words) matching `Primary target journal` in `PROPOSAL.md` (`C72`), and fill `submission/REQUIREMENTS.csv` (`rule_id,element,status,source,quote,evidence,checked_by`) covering all 35 seed elements of `core/SUBMISSION_ELEMENTS.csv` with verbatim >= 3-word quotes from the saved guide (`C105`).
   - Start with `rosctl journal suggest`: it writes a draft row for every element with a real sentence from the saved guide and the page. Read each quote; correct the status or quote where it does not fit. `not stated` is a valid answer, a guess is not.
   - Also check `writing_profile` language rules against the saved guide (`rosctl writing-profile check --strict-guide`). If the primary target journal changed, ask the researcher to update via `rosctl writing-profile set ...` (`C130`).
5. Write `protocol/PROTOCOL.md` (>= 300 words) containing every required section (`Research Questions`, `Hypotheses`, `Data`, `Variables`, `Primary Analysis`, `Validation Strategy`, `Robustness and Sensitivity`, `Multiple Comparisons and Uncertainty`, `Stopping Rules`, `Success Criteria`, `Deviations`):
   - Every hypothesis `H1..` MUST have an explicit `Decision rule`.
   - Label every planned analysis `A1`, `A2`, ... (`C59`).
   - Include method-conditional details (`C24`: random seeds, grouping/dependence structure, baseline tuning parity, multiplicity control, outlier policy, assumption checks).
   - If `Method source: own`, explicitly cite and implement `protocol/OWNER_METHOD.md` (`C84`).
6. Obtain an independent design pre-review at `review/PRE_REVIEW_protocol.md` (`Reviewer: <not in AI_USAGE_LOG>`, `Verdict: proceed`, >= 150 words, `C68`).
7. Run `rosctl gate protocol` and `rosctl packet protocol`. STOP and hand `review/PACKET_protocol.md` to the researcher to run `rosctl approve protocol` (`H06`–`H09`, which freezes `protocol/PROTOCOL.md` SHA-256).

## Worked Example

```bash
rosctl proposal status
rosctl journal discover "Field Crops Research"
rosctl journal save https://example.org/guide --to guide --name author-guidelines
rosctl check journal
rosctl gate protocol
rosctl packet protocol
```

## Common Mistakes (From Real Evidence)

- **Editing `PROPOSAL.md` after `rosctl approve proposal` (`C101`):** One changed byte voids approval; use `rosctl change PROPOSAL.md --reason "..."` and re-approve.
- **Inventing journal limits from memory (`E72`, `C72`, `C105`):** Blocked unless every limit and requirement quotes a saved page under `submission/guide/` or `submission/GUIDE_FOR_AUTHORS.txt`.
- **Omitting `A1`, `A2` labels (`C59`):** Blocks protocol freeze and prevents execution verification later.
- **Editing frozen `protocol/PROTOCOL.md` core (`C23`):** After approval, write changes ONLY under `## Deviations`.

## Done When

- `rosctl check journal` exits `0`.
- `rosctl packet protocol` reports `gate PASS (0 blockers)`.
- Researcher runs `rosctl approve protocol` and `rosctl gate protocol` prints `protocol PASSED`.
