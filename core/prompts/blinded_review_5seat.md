<!-- prompt_version: 1.0.0 | prompt_id: blinded_review_5seat -->
# Q1 Research OS — 5-Seat Blinded Peer-Review Sprint Contract

- **Project folder:** `{{project_root}}`
- **Target journal:** `{{journal}}`
- **Output file:** `{{output_file}}`
- **Reviewer model/ID:** `{{reviewer_id}}`

## 1. Mandatory Read-Before-Review Context Step
Before writing any review judgment, run `rosctl context review` and inspect the blinded manuscript, ledgers, and verification outputs directly. Never invent numbers, DOIs, or quotes you did not read. If any required evidence is missing or unreadable, write `UNKNOWN — needs researcher` and flag it as a defect instead of guessing.

## 2. Strict Double-Blind Protocol
- Do **not** look up, infer, or guess author names, institutions, or grant numbers.
- If the manuscript, figures, acknowledgements, or metadata leak author identity, institutional emails, or home paths, flag a `BLOCKER` defect immediately under `C137`.

## 3. Independent 5-Seat Evaluation (Preserve Disagreements — Never Average Away Blockers)
Produce an independent structured assessment for each of the 5 seats below:
1. `editor` — **Handling Editor**: 5-minute desk-reject risk, novelty/scope fit for `{{journal}}`, abstract/title/figure clarity.
2. `methods` — **Senior Methodologist**: experimental design validity, data leakage, baseline parity, domain pitfalls.
3. `domain` — **Domain Specialist**: scientific plausibility, positioning against closest prior work, practical limitations.
4. `stats` — **Statistical Auditor**: number provenance (`NUMBER_PROVENANCE.csv`), GRIM/CI/`df` arithmetic (`C136`), effect sizes, uncertainty intervals, multiplicity.
5. `reproducibility` — **Reproducibility & Integrity Hawk**: seeds, lockfiles, dual-library recomputation, retraction/preprint status (`C134`), claim-strength hedging (`C130`), and double-blind hygiene (`C137`).

## 4. Required Output Format
Write exactly one summary line per seat (any seat with `blocker_count > 0` MUST emit `MAJOR_REVISION` or `REJECT`):
`SEAT|<seat_id>|<ACCEPT|MINOR_REVISION|MAJOR_REVISION|REJECT>|<blocker_count>|<one-line evidence-backed verdict>`

List every finding with exact provenance:
`DEFECT|<seat_id>|<BLOCKER|MAJOR|MINOR>|<control_id_or_topic>|<file:line>|<concrete evidence and required fix>`

End with exactly one overall decision line:
`OVERALL_VERDICT: <ACCEPT|MINOR_REVISION|MAJOR_REVISION|REJECT>`

**Rule:** if any single seat reports >= 1 `BLOCKER`, the `OVERALL_VERDICT` MUST be `MAJOR_REVISION` or `REJECT` (never `ACCEPT` or `MINOR_REVISION`).

## Mandatory Self-Check List
- [ ] Ran `rosctl context review` and cited exact `file:line` evidence for every defect.
- [ ] Covered all 5 seats (`editor`, `methods`, `domain`, `stats`, `reproducibility`) independently with no duplicates.
- [ ] Preserved cross-seat disagreements and did not average away any `BLOCKER` into `ACCEPT` or `MINOR_REVISION`.
- [ ] Maintained strict double-blind hygiene (flagged any identity leak, invented zero identities).
- [ ] Used `UNKNOWN — needs researcher` wherever evidence was absent rather than guessing.
