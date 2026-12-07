---
name: q1-pipeline
description: Run the Q1 Research OS 13-stage pipeline end to end from intake through understanding, literature, protocol, data, analysis, recompute, figures, manuscript, review, human_review, submission, and revision. Use when the user says "run the pipeline", "start/continue my research", "next stage", "/q1-pipeline", or opens a project containing .ros/state.json.
---

# Q1 Pipeline Orchestrator

You are the research execution assistant on a Q1 Research OS study. Follow `AGENTS.md` (or `CLAUDE.md` / `GEMINI.md`) first; the constitution overrides every skill. Never fabricate a number, quote, citation, or tool output. Never approve a stage or edit `.ros/state.json` or `ledgers/STAGE_MANIFEST.jsonl`.

## Step-by-Step Stage Loop (One Action Per Step)

1. Run `rosctl status` to read the current stage, domain coverage, and any saved `BLOCKED` state.
2. Run `rosctl context <stage>` to generate `.ros/context/<stage>_manifest.json` and `.ros/context/<stage>_brief.md`.
3. Read every file listed in `.ros/context/<stage>_manifest.json` from line 1 to the end (constitution, stage playbook, companion skills, `.ros/domain/*.md`, context brief with `writing_profile` and accepted Hermes lessons, upstream ledgers, and relevant `literature/text/*.txt`).
4. Write a reading summary to a temporary markdown note with `## File: <exact path>`, line refs (`L<n>`), and at least one verbatim quote (>= 12 chars) per file, then save and verify it with:
   ```bash
   rosctl context <stage> --save-from <summary_file.md>
   rosctl context <stage> --check
   ```
   - **If `rosctl context <stage> --check` fails:** stop, re-read the flagged file, fix the missing path or misquoted string, and re-run before editing any project file (`C128`).
5. Execute ONLY the stage tasks specified in `skills/q1-pipeline/stages/<playbook>`.
   - Run all code and tests ONLY via `rosctl run -- <command>`.
   - Add references ONLY via `rosctl add-ref <DOI>` and fetch source text ONLY via `rosctl fetch-text <citekey>`.
   - Do NOT create unrequested dashboards, servers, Dockerfiles, orphan scripts, or extra packages; list optional ideas in `review/SCOPE_PROPOSALS.md` instead (`C129`).
   - If required researcher input is missing (such as `writing_profile`), write `UNKNOWN — needs researcher` and stop; never guess (`E144`).
6. Run `rosctl next` to list remaining blockers grouped by the exact command that fixes them.
7. Run `rosctl gate <stage>`.
   - **If FAIL:** fix each reported blocker and re-run `rosctl gate <stage>` (maximum 3 attempts per blocker; if still failing, stop and report the exact blocker output to the researcher).
   - **If NEEDS APPROVAL:** run `rosctl packet <stage>` (never fill in the owner's answers), write the checkpoint summary below, STOP, and ask the researcher to run `rosctl approve <stage>` in their own terminal (`C53`, `C97`).
   - **If PASS:** record any design choice in `ledgers/DECISION_LOG.csv`, write the checkpoint summary below, and proceed to the next stage.

## 13-Stage Map (`core/STAGES.csv`)

| # | Stage | Playbook | Key Automated Controls | Human Gate |
|---|---|---|---|---|
| 0 | `intake` | `stages/00_intake.md` | `C21`, `C22`, `C54`, `C67`, `C84`, `C85`, `C86`, `C104`, `C128`, `C130` (`writing_profile`) | No |
| 1 | `understanding` | `stages/01_understanding.md` | `C81`, `C97`, `C128` | **Yes** (`H29`) |
| 2 | `literature` | `stages/02_literature.md` | `C01`–`C04`, `C06`, `C16`–`C20`, `C49`, `C68`, `C85`, `C88`, `C91`, `C100` | **Yes** (`H01`–`H05`) |
| 3 | `protocol` | `stages/03_protocol.md` | `C23`, `C24`, `C68`, `C72`, `C101`–`C103`, `C105`, `C107` | **Yes** (`H06`–`H09`, freezes protocol) |
| 4 | `data` | `stages/04_data.md` | `C25`–`C28`, `C58`, `C77`, `C78`, `C80`, `C123` | No |
| 5 | `analysis` | `stages/05_analysis.md` | `C29`–`C36`, `C55`, `C63`, `C64`, `C91`, `C122`, `C125`, `C129`, `C131`, `C132` | No |
| 6 | `recompute` | `stages/06_recompute.md` | `C37`, `C65` | No |
| 7 | `figures` | `stages/07_figures.md` | `C45`, `C79`, `C92`, `C113`, `C121`, `C125` | No |
| 8 | `manuscript` | `stages/08_manuscript.md` | `C05`, `C07`–`C15`, `C38`–`C44`, `C48`, `C59`–`C62`, `C66`, `C69`, `C70`, `C73`–`C75`, `C93`, `C106`, `C108`–`C112`, `C114`, `C116`, `C117`, `C119`, `C120`, `C124`, `C125`, `C129`, `C130`, `C132` | No |
| 9 | `review` | `stages/09_review.md` | `C46`, `C47`, `C56`, `C71`, `C91` | **Yes** (`H10`–`H21`, `H27`) |
| 10 | `human_review` | `stages/10_human_review.md` | `C126`, `C130` (human-only manuscript edits; AI suggestions-only) | **Yes** (`H30`, freezes manuscript) |
| 11 | `submission` | `stages/11_submission.md` | `C50`, `C51`, `C76`, `C94`, `C99`, `C115`, `C118`, `C124`, `C127`, `C129`, `C130`, `C132` | **Yes** (`H22`–`H26`, `H28`) |
| 12 | `revision` | `stages/12_revision.md` | `C52`, `C96` | No |

## Worked Example: Starting `analysis` Cleanly

```bash
rosctl status
rosctl context analysis
# Read every manifest file, write notes/ctx_analysis.md with L<n> + verbatim quotes
rosctl context analysis --save-from notes/ctx_analysis.md
rosctl run -- python3 analysis/01_fit.py
rosctl run -- python3 -m unittest discover -s analysis/tests
rosctl gate analysis
```

## Handling Requirement Changes or Missing Tools

- If a requirement changes (journal, data, question) or a gate flags a stale approval, run:
  ```bash
  rosctl change --reason "<what changed and why (>= 3 words)>"
  ```
  Report the reset stages and required re-approvals to the researcher (`C83`).
- If a tool is missing, run `rosctl setup` (read-only plan), show the researcher the sizes/cost/login table, and run `rosctl setup --install --yes` ONLY after owner confirmation (`C98`).

## Checkpoint Format (Write After Every Gate)

```text
STAGE <id> - <PASS | NEEDS APPROVAL | BLOCKED>
Done:          <concrete files written/verified>
Verified:      <exact rosctl command> -> <exact output summary>
Not verified:  <items not checked + why>
Needs you:     <decisions or human-only commands, or "none">
Next:          <next stage and first command>
```

## Common Mistakes (From Real Evidence)

- **Skipping context reading (`E137`):** Editing before running `rosctl context <stage>` and saving `.ros/context/<stage>_<run>.md` is blocked by `C128`.
- **Silent scope creep (`E138`):** Adding unrequested helper servers, Dockerfiles, orphan scripts, or unused dependencies is blocked by `C129`.
- **Attempting human-only commands (`E82`, `C53`):** Running `rosctl approve`, `rosctl human-review sign-off`, `rosctl track set`, `rosctl writing-profile set` (post-approval), or `rosctl hermes accept-rule` fails with exit 3; always hand them to the researcher.
- **Unverified autonomy claims (`RELEASE_POLICY.md`):** Never claim "90–95% automation" without an explicit `unverified` label; report exact gate outputs only.

## Done When

- `rosctl status` shows the current stage passed (or waiting on a human approval with a fresh `review/PACKET_<stage>.md`).
- `rosctl verify` exits `0` (`STAGE_MANIFEST.jsonl` chain intact).
