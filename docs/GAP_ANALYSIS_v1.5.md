# Gap analysis v1.5: what can and cannot be raised to "High" (2026-11-28)

## 1. The question, and the honest short answer

The goal: raise confidence that this repository supports a Q1-quality paper to above 90%, using evidence,
not optimism.

- **Integrity and reproducibility** (nothing fabricated, every number, citation and quote traceable,
  analyses as planned): about 90% or higher is defensible today. The evidence is 125 tests, red-team
  fault injection, mutation testing of every rule added in v1.4 and v1.5, and a real pilot.
- **"The paper reaches Q1 quality"**: no change to the code can justify more than about 70% today, because
  the evidence is one pilot that did **not** reach the bar. Above 90% can only come from measured outcomes
  on several independent studies (section 6). Claiming it before that would be the inflated score this
  repository exists to prevent.

## 2. Should proposal requirements be much stricter?

Yes, but stricter on **evidence and falsifiability**, not on length. A lint can check that a proposal names
its closest work, states an effect size it would accept, plans uncertainty and multiplicity, and says what
a failed hypothesis would mean. A lint cannot judge whether the question matters. Making a lint stricter in
ways it cannot measure invites gaming (Goodhart's law): padded citation lists, boilerplate threats. So v1.5
does two things:

1. **C67 (machine gate at S0):** the checkable elements are now blockers. Labels alone no longer count
   (a bare "Uncertainty:" or "Multiplicity:" line fails; a method must be named).
2. **C68 (independent judgement at S1 and S2):** importance, novelty and design quality are judged by a
   reviewer who has not worked on the project, before the owner approves, when changes are still cheap.

Evidence this targets the right thing: the pilot's proposal cited **zero** prior works by DOI. v1.5 blocks it
at S0. The independent reviewer later scored it 2/5 on positioning, the dimension this rule protects.

## 3. Stage ratings before and after v1.5

"High" here means: a fail-closed check exists, it is tested (including a mutation that removes it), and the
remaining judgement is assigned to a named human or independent-review step.

| Stage | v1.4 | v1.5 | What changed | What still limits it |
|---|---|---|---|---|
| S0 proposal | Medium-high | **High** (completeness and evidence) | C67: 11 checkable elements now block, each tested | Whether the question matters: human plus S1 pre-review |
| S1 literature | Medium-high | **High** (process) | C68 novelty pre-review; C69 overlapping work read in full | Reviewer quality; legal access to PDFs |
| S2 protocol | Medium | **Medium-high** | C68 design pre-review before the freeze | Methodological appropriateness stays human judgement (H06-H09) |
| S3-S6 data to figures | High | High | (v1.4: C64, C65) | none new |
| S7 manuscript | High integrity, medium writing | High integrity, medium writing | C70 reporting checklist; C69 | Writing quality is not machine-measurable |
| S8 review | Medium | **Medium-high** | C71 scorecard cannot exceed reviewer scores | Reviewer quality; LLM reviewers vary |
| S9 submission | Medium | Medium | none | Journal fit and similarity checks are human |

Why S2, S8 and S9 are not rated High: what decides them (is this the right design, is this review competent,
does this journal fit) is judgement. Writing a rule for it would only produce a number to game.

## 4. Gap register (complete as of v1.5)

| ID | Type | Gap | Status | Evidence / next step |
|---|---|---|---|---|
| G1 | Methodological | Gap section could cite no prior work | **Fixed** (C67) | `TestStrictProposal`; the pilot proposal now blocks |
| G2 | Methodological | Effect size, uncertainty, multiplicity, power, null plan were warnings or satisfied by labels | **Fixed** (C67) | 10 subtests; mutation 19/19 |
| G3 | Validation | "power" matched the dataset name "NASA POWER" | **Fixed** | Found by the new test; regex now needs statistical context |
| G4 | Validation | No independent judgement before S8 | **Fixed** (C68) | `test_missing_novelty_pre_review_blocks_s1`, `test_pre_review_must_be_independent_and_positive` |
| G5 | Methodological | Overlapping work cited from abstracts | **Fixed** (C69) | `test_abstract_only_reading_of_overlapping_work_is_blocked` |
| G6 | Validation | Reporting guideline never checked | **Fixed** (C70) | `test_reporting_checklist_without_locations_is_blocked` |
| G7 | Validation | Scorecard could be typed higher than reviews (W14) | **Fixed** (C71) | `test_scorecard_above_reviewer_score_is_blocked` |
| G8 | Domain | Software-engineering pack thin (about 900 words) | **Improved** (about 1,330) | URLs verified by HTTP request; still lighter than agriculture |
| G9 | Documentation | README said 96 tests; README, constitution and playbooks lacked the v1.4 rules | **Fixed** | Docs synced |
| G10 | Architecture | Control-matrix generator lived in a scratch folder and was lost | **Fixed** | CSVs are the source of truth; `gen_matrix_doc.py` renders the doc |
| G11 | Architecture | `rosctl.py` is about 2,100 lines in one file | Open (P2) | Split into modules without behaviour change, guarded by the existing tests |
| G12 | Security | A process running as the owner can forge an approval in `.ros/state.json` (W13) | Open (residual) | Documented expected-failure test; next step: commit state at each approval |
| G13 | Validation | Numbers written as words are not extracted (W16) | Open (P3) | Human spot-check H10 |
| G14 | Environment | R not installed on the reference machine | Open (user) | `brew install r` when an R analysis is pre-registered |
| G15 | Evidence | Only one pilot; time and quality numbers rest on it | **Open (P1)** | Section 6 |
| G16 | Evidence | Pilot results were rewritten outside a logged run on 2026-11-15 10:19 (cause unknown); the gate now blocks them | Open (owner) | Values match the reported ones; re-run `02_models.py` and `04_protocol_items.py` with `rosctl run` |
| G17 | Evidence | The pilot was produced under v1.3/v1.4 rules and now fails v1.5 (no cited prior work, no pre-reviews, abstract-only reading, no reporting checklist) | Expected | This is the intended effect of v1.5, not a regression |

## 5. Verification of v1.5 (evidence)

| Check | Result |
|---|---|
| Full suite | 125 tests OK (1 documented expected failure) on Python 3.14 and 3.9 |
| New red-team tests | 5 attacks, each blocked by the intended check |
| Targeted mutation testing of v1.5 rules | 19/19 killed (4 survivors in the first run led to 4 new tests) |
| Example proposal | Passes all strict rules (score 100) after adding 5 registry-verified DOIs |
| Pilot under v1.5 | 21 blockers, each one a real gap in that study (G16, G17) |

## 6. What would justify "above 90%" for Q1 outcomes

Code changes can no longer move this number much. Measured outcomes can. A validation protocol:

1. **Three to five independent studies**, by researchers other than the framework's author, in at least two
   domains, each starting from the researcher's own proposal.
2. **Pre-registered success measures:** (a) S8 independent review with all 15 dimensions at least 4/5 from a
   reviewer of a different model family or a human; (b) false-positive rate of the gates (blockers the
   researcher shows to be wrong); (c) agent and human hours per stage; (d) where possible, editorial
   outcome (desk reject or not) after submission.
3. **Decision rule:** claim "high confidence" only if at least 80% of studies meet (a) with a false-positive
   rate below 5%, and report every study, including failures.

Until then, the honest statement is: **high confidence in integrity and reproducibility; moderate confidence
in reaching Q1 quality, conditional on a strong question, full-text reading and competent independent
review.**
