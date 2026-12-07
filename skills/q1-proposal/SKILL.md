---
name: q1-proposal
description: Help a researcher create, import, or sharpen PROPOSAL.md (including Stage 0 writing_profile) for Q1 Research OS. Use when the user asks to write or critique a proposal, import a .docx/.pdf proposal, or fix `rosctl lint-proposal` blockers.
---

# Proposal Coach (`intake` & Proposal Approval Loop)

Use this skill during `intake` (`00_intake.md`) and the proposal approval loop (`C101`, `C102`, `C104`). Never invent researcher intent, datasets, dates, or `writing_profile` values; write `UNKNOWN — needs researcher` and ask the researcher instead (`E144`).

## Step-by-Step Workflow (One Action Per Step)

1. Run `rosctl context intake`, read all manifest files, save `.ros/context/intake_<run>.md` via `rosctl context intake --save-from <file>`, and confirm `rosctl context intake --check` passes (`C128`).
2. Run `rosctl track show` to verify whether the project is Track A (`proposal/BRIEF.md` first) or Track B (`PROPOSAL.md` first). Never call `rosctl track set` yourself (`C104`).
3. If the researcher provides an external proposal file (`.md`, `.txt`, `.docx`, `.pdf`), run:
   ```bash
   rosctl import-proposal <path_to_file>
   ```
   - **If `rosctl import-proposal` fails** (missing `pandoc`/`pdftotext` or scanned PDF): stop and report the exact error; never guess missing text (`C86`).
4. Collect all required `PROPOSAL.md` inputs from the researcher in short rounds (at most 4 questions per round), including the mandatory Stage 0 **`### Writing Profile`** block inside `## 0. Metadata` (`C130`):
   - `Author count:` `single (1)` or `multiple (N)`
   - `Manuscript language:` default `English`; `Bangla` or other only if the target journal requires it
   - `English variant:` `US` or `UK` (or `not applicable` if non-English), from the target journal's author guide
   - `Discipline style:` `STEM (IEEE/Vancouver/Nature/Elsevier)` | `Social science (APA 7)` | `Humanities (MLA/Chicago)` | `journal-defined`
   - `Voice preference:` `journal default` | `active "we" allowed` | `mostly passive` (`single` forbids `active "we" allowed`)
   - `Journal language guide URL:` official `https://` URL + the 6 `Guide — ...` lines (`language`, `US/UK English`, `voice and person`, `tense`, `abbreviations`, `units`), each quoted verbatim from the guide or written as `not specified in guide`.
5. Confirm every required proposal section is concrete and falsifiable (`C21`, `C22`, `C67`, `C84`, `C85`):
   - `## 0. Metadata`: ranked `Target journals` (>= 2), `Primary target journal` with guide URL on the same line, `Domain pack`, `Proposal track`, `Method source` (`agent|own`), `Data source` (`public|own|both`), and complete `### Writing Profile`.
   - `## 3. State of Knowledge and Gap`: >= 5 prior works cited by DOI or `[@citekey]`, plus gap classification (`evidence gap`, `method gap`, `data/coverage gap`, `contradiction`, or `transferability gap`).
   - `## 4. Research Questions and Hypotheses`: 1–4 neutral `RQ#`, 1–8 `H#`, each with `Rival explanation`, `Discriminating prediction`, `Measurement`, `Decision rule`, and `Smallest effect size of interest`.
   - `## 5. Data Sources`: URL (or collection/ownership/terms for `own` data), license, coverage, unit, and access status.
   - `## 6. Methods`: baselines, validation strategy matching data dependence, robustness/sensitivity/ablation, uncertainty quantification, and multiple-comparison control (plus `protocol/OWNER_METHOD.md` >= 150 words if `Method source: own`).
   - `## 7. Expected Results`: >= 3 planned figures (`Fig. 1`..`Fig. 3`) and a falsification / null-result publication plan.
   - `## 8. Threats to Validity`: >= 3 threats with mitigations; sample-size or power justification anywhere in the proposal.
   - `## 13. Feasibility and Timeline`: >= 3 dated milestones (`Week N`, `Month N`, or `YYYY-MM`).
   - `## 14. Risk Register`: Markdown table with `likelihood`, `impact`, `mitigation` columns and >= 3 risks.
6. Run `rosctl lint-proposal` and `rosctl writing-profile check`.
   - **If either command returns blockers:** fix ONLY the flagged sections with researcher confirmation; never invent DOIs, numbers, or milestones.
7. Run `rosctl gate intake`.

## Proposal Track & Approval Loop (`C101`, `C102`)

- **Track A:** Pass `intake` on `proposal/BRIEF.md`. Draft `PROPOSAL.md` only AFTER `literature` approval; every citation in `## 3. State of Knowledge and Gap` must be a verified `[@citekey]` with a verbatim quote from `literature/text/<key>.txt`.
- **Track B:** After `literature`, an independent reviewer writes `proposal/SUGGESTION_REPORT_rN.md` and `proposal/SUGGESTIONS.csv` (`id,severity,area,suggestion,why,evidence_citekey,quote,label,owner_decision,owner_note`). Never edit `PROPOSAL.md` unilaterally after suggestions; the researcher decides every `BLOCKER` and `MAJOR` row and runs `rosctl approve proposal` in their terminal.
- After `rosctl approve proposal`, `writing_profile` is locked to the researcher (`rosctl writing-profile set` is human-only and logged in `ledgers/STAGE_MANIFEST.jsonl`).

## Worked Example: Valid Writing Profile Block

```markdown
### Writing Profile

- **Author count:** multiple (2)
- **Manuscript language:** English
- **English variant:** UK
- **Discipline style:** STEM (Elsevier)
- **Voice preference:** journal default
- **Journal language guide URL:** https://www.sciencedirect.com/journal/field-crops-research/publish/guide-for-authors
- **Guide — language:** "American or British usage is accepted, but not a mixture of these."
- **Guide — US/UK English:** "American or British usage is accepted, but not a mixture of these."
- **Guide — voice and person:** not specified in guide
- **Guide — tense:** not specified in guide
- **Guide — abbreviations:** "Define abbreviations that are not standard in this field in a footnote."
- **Guide — units:** "use the international system of units (SI)."
```

## Common Mistakes (From Real Evidence)

- **Leaving empty `writing_profile` or guessing `author_count`/`english_variant` (`E146`, `E147`):** Blocks `lint-proposal` and `approve proposal`; ask the researcher instead.
- **Leading research questions (`E83`, `E84`, `C22`):** Questions like "Why is X better than Y?" block `check_neutral_questions`; phrase neutrally ("How does X compare with Y?").
- **Citing < 5 prior works or omitting `Primary target journal` URL (`C67`):** Blocks `intake` immediately.
- **Leaving `<placeholder>` or `UNKNOWN — needs researcher` in `PROPOSAL.md` (`C21`, `C132`):** Resolve every marker with the researcher before running `rosctl gate intake`.

## Done When

- `rosctl lint-proposal` exits `0` with `0 blockers`.
- `rosctl writing-profile check` exits `0` with `0 blockers`.
- `rosctl gate intake` prints `intake PASSED`.
