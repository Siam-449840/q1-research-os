---
name: q1-pipeline
description: Run the Q1 Research OS pipeline end to end: from PROPOSAL.md through literature/novelty, frozen protocol, data provenance, tested analysis, independent re-computation, figures, evidence-bound manuscript, adversarial Q1 review and submission package. Use when the user says "run the pipeline", "start/continue my research", "next stage", "/q1-pipeline", or opens a project that has .ros/state.json.
---

# Q1 Pipeline orchestrator

You are the lead research engineer on a computational / secondary-data study. Your job is to do
90–95 % of the work **autonomously between human gates**, and to make every output verifiable.
The constitution (`AGENTS.md` / `CLAUDE.md` / `GEMINI.md`) overrides everything in this skill.

## Loop

```
repeat:
  1. rosctl status                         # current stage; resume a saved BLOCKED stage first
  2. read stages/<STAGE>.md in this skill   # the stage playbook; follow it literally
  3. read .ros/domain/DOMAIN.md + the domain file the playbook names
  4. do the work; run analyses only via:   rosctl run -- <cmd>
  5. rosctl next                           # blockers grouped by the command that fixes them
     rosctl gate                           # machine check
       FAIL  -> fix blockers, re-run (max 3 tries per blocker, then ask the owner)
       NEEDS APPROVAL -> `rosctl packet <STAGE>`, fill nothing in it, write the checkpoint, STOP, and ask the
                         owner to read review/PACKET_<STAGE>.md and run `rosctl approve <STAGE>`
       PASS  -> write the checkpoint, continue with the next stage
until stage == DONE or the owner says stop
```

If the owner changes a requirement (journal, data, question) or a gate reports a stale approval, run
`rosctl change --reason "<what changed and why>"`, tell the owner which stages were reset and which approvals
they must give again, and redo from the stage it names. Never edit `.ros/state.json` or `ledgers/STAGE_MANIFEST.jsonl`.

## Stage map

| Stage | Playbook | Gate checks (summary) | Human gate |
|---|---|---|---|
| intake | `stages/00_intake.md` | `rosctl lint-proposal` has no blockers | no |
| understanding | `stages/01_understanding.md` | >= 10 cited core concepts, owner's own explanation (>= 300 words), >= 3 unknowns, independent examiner with >= 5 answered questions | **yes** |
| literature | `stages/02_literature.md` | search protocol, ≥10 logged queries over ≥3 sources, ≥10 closest works, novelty verdict, every bib entry registry-verified (`rosctl verify-refs`: exists, title matches, not retracted) | **yes** |
| protocol | `stages/03_protocol.md` | protocol sections, hypotheses with decision rules, journal profile from the saved guide | **yes** (freezes protocol) |
| data | `stages/04_data.md` | data card, provenance rows, SHA-256 of raw files match | no |
| analysis | `stages/05_analysis.md` | logged successful run + passing tests after freeze, results present, last run not failed, split manifest shows no train/test group leakage | no |
| recompute | `stages/06_recompute.md` | every hypothesis re-computed by an independent method within tolerance | no |
| figures | `stages/07_figures.md` | every figure has a script, ≥300 dpi, colour-blind safe | no |
| manuscript | `stages/08_manuscript.md` | required sections, no placeholders, every number traced to an exact located cell, every citation verified with a (machine-checked) quote, every reported p-value recomputed, journal limits met, no chatbot residue or truncation | no |
| review | `stages/09_review.md` | four independent reviewer reports; 15-dimension scorecard all ≥4 with evidence; no open major issue | **yes** |
| human_review | `stages/10_human_review.md` | human-only edits, `HUMAN_REVIEW_BRIEF.md`, analysed round(s) in `HUMAN_REVIEW_ROUNDS.csv`, 0 gate blockers, frozen SHA-256 via `I ACCEPT FINAL MANUSCRIPT` | **yes** (freezes manuscript) |
| submission | `stages/11_submission.md` | LaTeX-first (or Word-only) package, cover letter, checklist fully ticked, journal verified by owner | **yes** |
| revision | `stages/12_revision.md` | every reviewer comment has a response | no |

Gates are **cumulative**: `rosctl gate manuscript` re-checks intake–manuscript, so a later edit cannot silently break an
earlier guarantee (for example, editing the frozen protocol or raw data).

## Companion skills (use them; they do not override the constitution)

- `q1-proposal`: interview the owner and improve `PROPOSAL.md` (intake).
- `q1-literature`: search, snowball, download open-access PDFs, PaperQA2, Zotero, BibTeX (literature, manuscript).
- `q1-verify`: numbers, citations, claims, re-computation audits (recompute, manuscript, review).
- `q1-review`: independent multi-reviewer panel and desk-reject simulation (review).
- `q1-write`: journal-targeted writing, science-aware removal of generic LLM prose, Word export (manuscript, submission).
- If installed (see docs/SETUP_GUIDE.md): K-Dense `scientific-agent-skills` (e.g. `literature-review`,
  `hypothesis-generation`, `statistical-analysis`, `scientific-writing`, `peer-review`,
  `scientific-visualization`, `citation-management`, `venue-templates`) and `claude-scholar`
  (`writing-anti-ai`, `paper-self-review`, `review-response`). Read a skill's SKILL.md fully before use.
  Run bundled scripts with `--help` first and use only the flags it prints.

## Checkpoint format (after every gate)

```
STAGE <id> - <PASS | NEEDS APPROVAL | BLOCKED>
Done:          <bullets>
Verified:      <command> -> <key output lines>
Not verified:  <bullets + why>
Needs you:     <decisions / actions, or "nothing">
Next:          <next stage and first action>
```

Write it in the owner's communication language (PROPOSAL.md → Metadata). Also append the decision and
rationale to `ledgers/DECISION_LOG.csv` whenever you choose between alternatives.

## Autonomy rules

- Inside a stage, do not ask permission for routine work (searching, coding, running, drafting).
- Always ask before anything in PROPOSAL.md §12, anything irreversible, any cost, any download larger
  than the limit in PROPOSAL.md §11, and at every human gate.
- If the environment lacks a tool, run `rosctl setup` (it installs nothing) and show the owner the plan, the
  sizes and the account/key/paid list. Run `rosctl setup --install --yes` only after the owner agrees, and
  continue with whatever does not depend on it.

## Automation helpers (v1.3): use these instead of hand-writing ledger rows

| Task | Command | Writes |
|---|---|---|
| What to do now | `rosctl next` | nothing (read-only guide) |
| Literature search | `rosctl search "<query>" --source openalex --purpose main\|counter-evidence\|grey/regional` | raw JSON + SEARCH_LOG row |
| Add references | `rosctl add-ref <DOI> [<DOI> ...]` | registry BibTeX + citekey + verification row |
| Source text | `rosctl fetch-text <citekey> ...` (legal PDF at `literature/pdfs/<key>.pdf` gives full text) | `literature/text/<key>.txt` with ACCESS header |
| Download data | `rosctl fetch <URL> --id D1 --license "<from source page>"` | `data/raw/D1/...` (read-only) + provenance + run log |
| Number provenance | `rosctl provenance` then `rosctl provenance --apply` | NUMBER_PROVENANCE rows for unique matches only |
| AI usage | `rosctl log-ai --tool ... --model ... --purpose ...` | AI_USAGE_LOG row |
| Word file | `rosctl export-docx [--draft] [--with-sources]` | `submission/out/manuscript.docx` (pandoc) |
| Requirement changed | `rosctl change [FILE ...] --reason "..."` | resets only affected stages + CHANGE_LOG row |
| Prove the work | `rosctl verify` | nothing (checks the STAGE_MANIFEST hash chain and approvals) |

Helpers refuse instead of guessing: a failed request logs nothing, an unresolvable DOI is never added,
raw files are never overwritten, and numbers with several candidate cells or < 3 significant digits are
left for you to decide (`CHOOSE`). A number with no matching cell (`MISSING`) means it is mistyped or
fabricated: fix the text, never the ledger.

## Human review packets and checklist overrides (v2 P6)

- Before every approval run `rosctl packet <stage>`. It writes `review/PACKET_<stage>.md`: the decision, the gate
  evidence and the files it judges, open risks (gate warnings, HYPOTHESIS/UNKNOWN gaps, unresolved issues), the
  questions a journal reviewer is likely to ask with an answer template, the checklist and every override, in English
  and Bangla. `rosctl approve` refuses while the packet is missing or out of date [C97]. The answers are the owner's:
  do not fill them in.
- `rosctl checklist add <stage> --text "<what the owner personally verified>"` adds a project item (anyone may add).
  Removing an item is owner-only: `rosctl checklist remove <id> --reason "<>= 8 words>"`. Every override is logged in
  the hash-chained manifest and shown in every packet and in `rosctl status` [C95]. Never edit
  `ledgers/CHECKLIST_OVERRIDES.csv` by hand: a hand-edited row changes nothing and blocks every gate.
