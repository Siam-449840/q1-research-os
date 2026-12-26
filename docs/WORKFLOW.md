# Workflow: one prompt per stage

This page is the copy-paste sheet for a whole paper. For each of the 13 stages it gives the prompt to send
your AI agent, the files you should see afterwards, what `rosctl gate` should say, and what only you can do.
The agent-facing detail for each stage is in [`skills/q1-pipeline/stages/`](../skills/q1-pipeline/stages/);
what to check before each approval is in [PLAYBOOK.md](PLAYBOOK.md). বাংলায়: [GUIDE_BN.md](GUIDE_BN.md).

Every prompt works the same in Claude Code, Codex and Antigravity: the rules live in the project files,
and `rosctl` enforces the gates, whichever agent you use.

## 0. Before the first stage

### Start the agent in the project folder

| Agent | How to start | What it reads |
|---|---|---|
| Claude Code | `cd ~/research/my-paper && claude` (or open that folder in the Claude desktop app) | `CLAUDE.md`, skills in `.claude/skills/`, permissions in `.claude/settings.json` |
| Codex | `cd ~/research/my-paper && codex` | `AGENTS.md`; tell it to read `.agents/skills/q1-pipeline/SKILL.md` (first prompt below) |
| Antigravity | open the project folder as the workspace | `AGENTS.md` / `GEMINI.md`, skills in `.agents/skills/` |

Start in the project folder itself. Claude Code applies the permission rules (no editing raw data, no
self-approval) only when the session starts there.

First prompt, for any agent:

```
Read AGENTS.md (including the effort contract) and .agents/skills/q1-pipeline/SKILL.md, then PROPOSAL.md.
Run `rosctl status` and tell me the current stage and what blocks it. Do not start work yet.
```

### The project folder

`rosctl init ~/research/my-paper --domain <discipline>` creates one folder per paper (list the
disciplines with `rosctl domain list`). The layout is in [README section 16](../README.md#16-project-folder-layout).
Three rules matter from day one:

- `data/raw/` is read-only and hashed. Never copy files into it yourself; use `rosctl fetch` or `rosctl add-data`.
- `.ros/` and the ledgers that `rosctl` writes are not edited by hand, by you or the agent.
- `results/` holds only outputs of runs logged with `rosctl run`.

### The proposal format

`PROPOSAL.md` has 15 sections (0–14). Replace every `<placeholder>` and check it with `rosctl lint-proposal`
(aim for no blockers and a score of 90+). The full guide with weak-to-strong examples is
[PROPOSAL_GUIDE.md](PROPOSAL_GUIDE.md); a worked example is
[examples/agriculture-rice-yield-transfer/PROPOSAL.md](../examples/agriculture-rice-yield-transfer/PROPOSAL.md).
Already have a proposal in Word or PDF? `rosctl import-proposal FILE` keeps the original read-only and
reports which sections it found and which are missing; it never overwrites your `PROPOSAL.md`.

### Where your dataset goes

| Your data | Command | Result |
|---|---|---|
| Public, downloadable | `rosctl fetch <URL> --id D1 --license "<from the source page>"` | `data/raw/D1/`, hashed, read-only, provenance row |
| Your own, or restricted | `rosctl add-data <path> --id D1 --origin owner-collected --license "..." --source "..." --ethics "..."` | copied into `data/raw/D1/`, hashed, origin and ethics recorded |

Both refuse rather than guess: a missing licence, a missing ethics note or an existing target stops them.

### Writing the proposal when you already have the dataset

Describe only what you have opened and checked: URL or origin, version, licence, coverage, units and access
status (PROPOSAL.md section on data). Then add the data before the data stage with `rosctl add-data` or
`rosctl fetch`, so its hash is recorded. If you collected it from people or animals, create the project with
`--mode primary-data`: ethics approval and consent are then enforced. Prompt:

```
I already have the dataset at <path>. Open it, list its columns, units, rows, date range and missing values,
and draft the data section of PROPOSAL.md from what you actually see. Do not invent any field. Then run
`rosctl lint-proposal` and show me the blockers.
```

## 1. The stages

Each prompt ends at a gate. **PASS** means the agent may continue. **NEEDS APPROVAL** means the checks
passed and you decide: run `rosctl packet <stage>`, read `review/PACKET_<stage>.md`, then
`rosctl approve <stage>` in your own terminal. **FAIL** means fix and re-run; `rosctl next` shows which
command fixes each blocker.

### intake: Proposal

```
Use the q1-pipeline skill, stage intake. Critique PROPOSAL.md, suggest sharper questions and hypotheses,
and show me every edit before making it. Run `rosctl lint-proposal`, then `rosctl gate intake`, and give
me the checkpoint.
```

Expected output:
- `PROPOSAL.md` revised with your agreement; `proposal/IMPORT_REPORT.md` if you imported a Word/PDF proposal
- `ledgers/DECISION_LOG.csv` rows for choices made
- Gate: **PASS** (no blockers)

You do: write the proposal and accept or reject each edit.

### understanding: Understanding

```
Stage understanding. Teach me the core concepts of this project from verified sources only: add each
source with `rosctl add-ref`, keep its text with `rosctl fetch-text`, fill understanding/UNDERSTANDING.md,
and ask me check questions. Then run `rosctl gate understanding` and stop at the gate.
```

Expected output:
- `understanding/UNDERSTANDING.md` with at least 10 cited core concepts and 3 honest unknowns
- `refs/refs.bib` with every concept source
- `review/PRE_REVIEW_understanding.md` from an independent examiner
- Gate: **NEEDS APPROVAL**

You do: write "In my own words" (300+ words), answer the examiner, then `rosctl approve understanding`.

### literature: Literature and novelty

```
Stage literature. Write literature/SEARCH_PROTOCOL.md first. Then search with `rosctl search` (main,
counter-evidence and grey/regional purposes, at least 10 queries over 3 sources), add references only with
`rosctl add-ref`, fill literature/CLOSEST_WORK.csv and literature/NOVELTY_VERDICT.md, write the gap hunt,
run `rosctl verify-refs` and `rosctl gate literature`. Show me the 3 closest works side by side and stop.
```

Expected output:
- `literature/SEARCH_PROTOCOL.md`, raw results in `literature/search_raw/`, rows in `ledgers/SEARCH_LOG.csv`
- `literature/CLOSEST_WORK.csv` (10+ works) and `literature/NOVELTY_VERDICT.md` (proceed / reframe / stop)
- `ledgers/REFERENCE_VERIFICATION.csv` with no not-found, mismatched or retracted entry
- `review/GAP_HUNT_literature.md` and `review/PRE_REVIEW_literature.md`
- Gate: **NEEDS APPROVAL**

You do: read the 3 closest papers yourself, then `rosctl approve literature` or ask for a reframe.

### protocol: Protocol (freezes the plan)

```
Stage protocol. Draft protocol/PROTOCOL.md as a specified and frozen analysis plan: label every analysis A1, A2, ...,
give each hypothesis its decision rule. Run `rosctl journal discover "<journal>"`, save the guide pages
(`rosctl journal save <url> --to guide --name <page>`) and >= 2 exemplar articles, then build
submission/JOURNAL_PROFILE.md and submission/REQUIREMENTS.csv from them (every rule quoted from the guide).
Get an independent design pre-review, then run `rosctl gate protocol` and stop.
```

Expected output:
- `protocol/PROTOCOL.md` with every analysis labelled and every decision rule
- the guide pages in `submission/guide/` (or `submission/GUIDE_FOR_AUTHORS.txt`) and
  `submission/JOURNAL_PROFILE.md` (limits taken from the guide)
- `submission/REQUIREMENTS.csv`: every rule quoted verbatim from a guide page, or verified absent
- `review/PRE_REVIEW_protocol.md` with `Verdict: proceed`
- Gate: **NEEDS APPROVAL**

You do: check the plan tests what you care about, then `rosctl approve protocol`. After this, changes go
only under "Deviations".

### data: Data

```
Stage data. Get every dataset with `rosctl fetch` or `rosctl add-data` (ask me before any large download),
write data/DATA_CARD.md and data/SCHEMA.csv, audit the data with a script run through `rosctl run`, log
every cleaning step, then run `rosctl gate data`.
```

Expected output:
- `data/raw/<dataset_id>/` (read-only) with rows in `ledgers/DATA_PROVENANCE.csv`
- `data/DATA_CARD.md`, `data/SCHEMA.csv`, `data/ETHICS.md` for personal data
- `ledgers/DATA_CLEANING_LOG.csv`, audit outputs in `results/data_audit/`
- Gate: **PASS**

You do: confirm licences and any large download.

### analysis: Analysis

```
Stage analysis. Pin the environment and run `rosctl verify-deps`. Write tested, leakage-free analysis code
under analysis/ with tests in analysis/tests/, run everything only through `rosctl run`, write the split
manifest in results/splits/ and the gap hunt, then run `rosctl gate analysis`.
```

Expected output:
- `analysis/` scripts, `analysis/tests/test_*.py`, `analysis/run_all.sh`
- outputs in `results/<step>/` from logged runs; `results/splits/<design>.csv` (or `results/splits/NOT_APPLICABLE.md`)
- `review/GAP_HUNT_analysis.md`
- Gate: **PASS**

You do: check the results are plausible. If tests had to change after the freeze, only you run
`rosctl relock-tests --reason "..."`.

### recompute: Independent re-computation

```
Stage recompute. Re-compute every hypothesis's key statistic a second, independent way under
analysis/recompute/, run it with `rosctl run`, fill ledgers/RECOMPUTATION_AUDIT.csv, and run
`rosctl gate recompute`. If a value disagrees, stop and show me both.
```

Expected output:
- `analysis/recompute/` scripts and `ledgers/RECOMPUTATION_AUDIT.csv`, every value within tolerance
- Gate: **PASS**

You do: nothing, unless a value disagrees.

### figures: Figures

```
Stage figures. One script per figure (analysis/07_fig_<name>.py), colour-blind safe, at least 300 dpi,
error-bar type declared; run each with `rosctl run`, fill ledgers/FIGURE_MANIFEST.csv, then run
`rosctl gate figures`.
```

Expected output:
- figures in `manuscript/figures/`, tables in `manuscript/tables/`
- `ledgers/FIGURE_MANIFEST.csv`
- Gate: **PASS**

You do: judge whether each figure carries its message.

### manuscript: Manuscript

```
Stage manuscript. Use the q1-write skill. Draft manuscript/manuscript.md in the journal's section order and
limits. Cite only as [@citekey]. Record number sources with `rosctl provenance --apply` and
`rosctl cite-number`, AI use with `rosctl log-ai`, and fill the reporting checklist. Run
`rosctl gate manuscript`, then `rosctl export-docx --draft` so I can read it in Word.
```

Expected output:
- `manuscript/manuscript.md`, `submission/HIGHLIGHTS.md`, `submission/REPORTING_CHECKLIST.md`
- `ledgers/NUMBER_PROVENANCE.csv`, `ledgers/CLAIM_SUPPORT.csv`, `ledgers/AI_USAGE_LOG.csv`
- `submission/out/manuscript.docx` (draft copy)
- Gate: **PASS**

You do: revise the voice and the interpretation in your own words.

### review: Internal review

```
Stage review. Run the independent reviewer panel (editor, methods, domain, reproducibility; at least one
reviewer must not be the model that drafted). Write each report, record issues in review/ISSUES.csv, fix
them, fill review/Q1_SCORECARD.csv from the reviewers' SCORE lines and write the gap hunt. Then run
`rosctl gate review` and stop.
```

Expected output:
- `review/REVIEW_editor_vN.md` and the other three reports
- `review/ISSUES.csv` with no open major issue; `review/Q1_SCORECARD.csv` with every score 4 or more
- `review/GAP_HUNT_review.md`
- Gate: **NEEDS APPROVAL**

You do: read the reviews, answer the checklist and the random spot-check, then `rosctl approve review`.

### human_review: Human review and final sign-off

```
Stage human_review. Generate or refresh review/HUMAN_REVIEW_BRIEF.md with `rosctl human-review brief`.
Do NOT edit manuscript/*.md directly. Wait for my edits, then run `rosctl human-review analyse` so my
changes are diffed, logged as scrubbed Hermes lessons, and checked by every gate. Write optional
suggestions ONLY in review/HUMAN_REVIEW_SUGGESTIONS_rN.md. When I am ready, run `rosctl gate human_review`
and `rosctl packet human_review`, then stop.
```

Expected output:
- `review/HUMAN_REVIEW_BRIEF.md` (bilingual EN + BN map of every project output and edit target)
- `review/HUMAN_REVIEW_ROUNDS.csv` and `review/HUMAN_REVIEW_SUGGESTIONS_rN.md` (AI suggestions-only)
- Gate: **NEEDS APPROVAL**

You do: read the brief, edit `manuscript/*.md` directly in your own editor across as many rounds as you need, run `rosctl human-review analyse`, then in your own terminal run `rosctl approve human_review` (or `rosctl human-review sign-off`) and type `I ACCEPT FINAL MANUSCRIPT`.

### submission: Submission

```
Stage submission. Write submission/COVER_LETTER.md, fill submission/SUBMISSION_CHECKLIST.md and
submission/JOURNAL_CHECK.csv, build the Word file with `rosctl export-docx`, render and check every page
with `rosctl render`, run `rosctl gate submission`, then `rosctl report` and show me its Failed and
Unverified lists. Stop there.
```

Expected output:
- `submission/COVER_LETTER.md`, `submission/SUBMISSION_CHECKLIST.md`, `submission/JOURNAL_CHECK.csv`
- `submission/out/manuscript.docx` (uses `submission/reference.docx` if you added your Word template)
- `submission/RENDER_REPORT.md` and page images in `submission/out/pages/`
- `submission/FINAL_REPORT.md`: passed, failed, unverified and human action
- Gate: **NEEDS APPROVAL**

You do: verify the journal, run your institution's similarity check, confirm you revised the text yourself,
`rosctl approve submission`, then submit personally.

### revision: Journal revision

Save the editor's letter with the reviewers' comments as `review/DECISION_LETTER.md`, then:

```
Stage revision. Read review/DECISION_LETTER.md. Answer every reviewer comment in
review/RESPONSE_TO_REVIEWERS.md, make each promised change in the manuscript, list the comments where you
disagree for me to decide, re-run `rosctl gate manuscript`, then run `rosctl gate revision`.
```

Expected output:
- `review/RESPONSE_TO_REVIEWERS.md` answering every comment
- every claimed change present in the manuscript
- Gate: **NEEDS APPROVAL**

You do: decide every disagreement, read every change since the letter, `rosctl approve revision`, then submit the
revision yourself. Until the letter is saved, the text you signed stays frozen.

## 2. Handling review

- **Before an approval:** `rosctl packet <stage>` writes `review/PACKET_<stage>.md` with the decision, the
  evidence, open risks and the questions a reviewer is likely to ask, with an answer template.
- **A checklist item that does not fit your project:** only you can run
  `rosctl checklist remove <id> --reason "..."` (8 or more words); it is logged and shown in every packet.
  Add a project-specific item with `rosctl checklist add <stage> --text "..."`.
- **Journal reviews:** use the revision stage above. A reviewer who asks for a new analysis is a protocol
  deviation: record it under "Deviations" in `protocol/PROTOCOL.md`, never by editing the frozen plan.
- **The requirements changed** (new journal, new data, narrower question):
  `rosctl change <file> --reason "..."` resets only the affected stage and every later one.

## 3. When something fails

- `rosctl next` lists the blockers grouped by the command that fixes each.
- `rosctl status` shows the saved BLOCKED reason and how to resume.
- If a script fails, the agent must stop and report the error. It must never guess a result.

```
`rosctl gate <stage>` fails. Show me each blocker, the file and line it points to, and the command that
fixes it. Fix only what is yours to fix and ask me about the rest.
```
