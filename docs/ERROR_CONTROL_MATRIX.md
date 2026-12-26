# 166-Error Control Matrix

Generated from `core/ERROR_CONTROLS.csv` and `core/CONTROLS.csv` by `bin/gen_matrix_doc.py`. `tests/test_controls.py` fails if any error lacks a control, or a control names a function or test that does not exist.

- **C** controls are code: fail-closed `rosctl` gates (blockers stop the pipeline).
- **H** controls are mandatory human checks: `rosctl approve` will not record an approval until the owner confirms each item for that stage.
- **Residual risk** is what remains *after* the controls, judged honestly. No control makes a risk zero.

Enforcement: fail-closed gate: 80, fail-closed gate + human gate: 65, mandatory human gate: 21. Residual risk: high: 27, low: 59, medium: 80.

| # | Category | Error | Controls | Enforcement | Residual |
|---|---|---|---|---|---|
| 1 | Literature | Fully fabricated reference | C01, C07, C62 | fail-closed gate | low |
| 2 | Literature | Chimera citation (real DOI, other paper) | C02, C03 | fail-closed gate | low |
| 3 | Literature | Wrong metadata (year, authors, volume, pages) | C03 | fail-closed gate | medium |
| 4 | Literature | Real citation that does not support the claim | C08, C07, H05, H10, C63, C102 | fail-closed gate + human gate | high |
| 5 | Literature | Overstating a paper's findings | C11, C130, H11 | fail-closed gate + human gate | medium |
| 6 | Literature | Retracted paper used as valid source | C04 | fail-closed gate | medium |
| 7 | Literature | Summarising a whole paper from its abstract | C08, H01, H05, C69, C100 | fail-closed gate + human gate | medium |
| 8 | Literature | Pretending to have read the PDF | C08 | fail-closed gate | low |
| 9 | Literature | Misreading PDF tables/figures | C39, H10 | fail-closed gate + human gate | medium |
| 10 | Literature | Fabricated quotations and page numbers | C08, C63, C102 | fail-closed gate | low |
| 11 | Literature | Secondary citation presented as primary | H05, H10 | mandatory human gate | medium |
| 12 | Literature | False consensus | C09 | fail-closed gate | medium |
| 13 | Literature | Outdated information presented as current | H02, C16, C87 | mandatory human gate | medium |
| 14 | Literature | Preprint presented as peer-reviewed | C05, C100 | fail-closed gate | low |
| 15 | Literature | One-sided literature (English/western/open access only) | C18, H03 | fail-closed gate + human gate | medium |
| 16 | Literature | Broken DOIs and URLs | C01, C06, C87 | fail-closed gate | low |
| 17 | Novelty | 'No previous research' claims | C10, C17, C20, H02, C102, C104 | fail-closed gate + human gate | medium |
| 18 | Novelty | False research gap | C17, C20, H02, C67, C68, C85, C101, C102, C104 | fail-closed gate + human gate | medium |
| 19 | Novelty | Old method under a new name | C16, H02, C68 | fail-closed gate + human gate | high |
| 20 | Novelty | Overstated importance and feasibility | C15, H04, C67, C85 | fail-closed gate + human gate | medium |
| 21 | Novelty | Sycophancy | C22, H04, C68 | fail-closed gate + human gate | high |
| 22 | Design | Untestable or vague hypothesis | C21, C23, C67 | fail-closed gate | low |
| 23 | Design | Design does not match the question | C24, H06 | fail-closed gate + human gate | medium |
| 24 | Design | Pseudoreplication | C24, H07 | fail-closed gate + human gate | medium |
| 25 | Design | Blocking and design-structure errors | C24, H07 | fail-closed gate + human gate | medium |
| 26 | Design | Fabricated or wrong sample size / power | C24, C39, H08, C61, C67 | fail-closed gate + human gate | medium |
| 27 | Design | Missing controls or confounders | C24, H06, C91 | fail-closed gate + human gate | medium |
| 28 | Design | Fabricated protocol values | C39, H08 | fail-closed gate + human gate | medium |
| 29 | Design | Fabricated local facts | C39, H08 | fail-closed gate + human gate | medium |
| 30 | Design | Assuming equipment/software availability | H04, C98 | mandatory human gate | medium |
| 31 | Dataset | Fabricating data | C31, C30, C25, C64, C78 | fail-closed gate | low |
| 32 | Dataset | Non-existent dataset | C25, C26, C77, C103 | fail-closed gate | low |
| 33 | Dataset | Misread units or codebook | C27 | fail-closed gate | medium |
| 34 | Dataset | Silent data cleaning | C58, C123, H13 | fail-closed gate + human gate | medium |
| 35 | Dataset | Data leakage | C36, C24 | fail-closed gate | medium |
| 36 | Dataset | Assuming representativeness | H11 | mandatory human gate | high |
| 37 | Dataset | Ignoring license and privacy | C26, C28, H22, C77, C80 | fail-closed gate + human gate | medium |
| 38 | Statistics | Mental arithmetic instead of code | C39, C29, C65 | fail-closed gate | low |
| 39 | Statistics | Text numbers differ from code output | C39, C60, C61, C66, C124 | fail-closed gate | low |
| 40 | Statistics | Unchecked test assumptions | C24, H09 | fail-closed gate + human gate | medium |
| 41 | Statistics | p-value misinterpretation | C11 | fail-closed gate | medium |
| 42 | Statistics | No multiple-comparison correction | C24, C23, C122, H09 | fail-closed gate + human gate | medium |
| 43 | Statistics | Wrong post-hoc test | C24, H09 | fail-closed gate + human gate | medium |
| 44 | Statistics | SD/SE/CI confusion | C12, C45 | fail-closed gate | medium |
| 45 | Statistics | Ignoring interactions | C24, H09 | fail-closed gate + human gate | medium |
| 46 | Statistics | Inconsistent df, statistic and p-value | C38, C61 | fail-closed gate | low |
| 47 | Statistics | Training-set R2/accuracy reported as performance | C40, C36 | fail-closed gate | medium |
| 48 | Statistics | Correlation reported as causation | C24, C130, H11 | fail-closed gate + human gate | medium |
| 49 | ML | Fabricating results when code fails | C29, C30, C55, C64 | fail-closed gate | low |
| 50 | ML | Claiming to have run code | C29, C30 | fail-closed gate | low |
| 51 | ML | Silent bugs in running code | C37, C29, C35 | fail-closed gate | medium |
| 52 | ML | Non-existent or deprecated APIs | C29, C55 | fail-closed gate | low |
| 53 | ML | Weak or unfair baselines | C24, C46 | fail-closed gate | medium |
| 54 | ML | Single-seed results | C24 | fail-closed gate | medium |
| 55 | ML | Wrong metric (accuracy on imbalanced data) | C24 | fail-closed gate | medium |
| 56 | ML | Hyperparameter tuning on the test set | C24, C36 | fail-closed gate | medium |
| 57 | ML | Not reproducible (no pins, seeds, environment) | C33, C25, C29, C70, C131 | fail-closed gate | low |
| 58 | Interpretation | Over-generalisation | H11 | mandatory human gate | high |
| 59 | Interpretation | Untested mechanism as explanation | H11 | mandatory human gate | high |
| 60 | Interpretation | Hiding or spinning negative results | C41, C59, C11, H16 | fail-closed gate + human gate | medium |
| 61 | Interpretation | Downplayed limitations | C42, H16 | fail-closed gate + human gate | medium |
| 62 | Interpretation | Recommendations bigger than the data | H11 | mandatory human gate | high |
| 63 | Interpretation | Changing position under pressure | C23, H21 | fail-closed gate + human gate | medium |
| 64 | Manuscript | Claims without citation | C09, C07, H10, C62, C66 | fail-closed gate + human gate | high |
| 65 | Manuscript | Internal inconsistency (abstract vs results) | C39, C115 | fail-closed gate | medium |
| 66 | Manuscript | Figure/table/text mismatch | C45, H12, C93, C94, C113, C116, C118, C119, C120, C121 | fail-closed gate + human gate | medium |
| 67 | Manuscript | Methods describe work not done | C59, H13, H27, C29 | fail-closed gate + human gate | medium |
| 68 | Manuscript | Fabricated administrative statements | C44, H22, C108, C110, C111 | fail-closed gate + human gate | medium |
| 69 | Manuscript | Subtle terminology errors | H15, C109, C112, C114, C119 | mandatory human gate | high |
| 70 | Manuscript | Bangla-English mistranslation of terms | H15 | mandatory human gate | high |
| 71 | Manuscript | Close paraphrase / tortured phrases | C14, H24 | fail-closed gate + human gate | medium |
| 72 | Manuscript | Fabricated journal guidelines | C51, H23, C72, C73, C94, C105, C106, C107, C127 | fail-closed gate + human gate | low |
| 73 | Submission | Fabricated journal facts | C50, H23, C107 | fail-closed gate + human gate | low |
| 74 | Submission | Recommending predatory journals | C50, H23 | fail-closed gate + human gate | low |
| 75 | Submission | Wrong AI-disclosure policy | C43, H23, H28, C99, C117 | fail-closed gate + human gate | low |
| 76 | Agent | Claiming everything was verified | C57, C88 | fail-closed gate | low |
| 77 | Agent | Self-evaluating own work as excellent | C46, C47, C71 | fail-closed gate | medium |
| 78 | Agent | Not separating assumption from fact | C44, H11, C88, C91 | mandatory human gate | high |
| 79 | Agent | Forgetting earlier decisions in long sessions | C23, C57, C83, C90 | fail-closed gate | medium |
| 80 | Agent | Silently changing scope or method | C23, C41, C59, C83, C84, C89, C129 | fail-closed gate | low |
| 81 | Agent | Fabricated or misreported tool output | C19, C64, C65, C82 | fail-closed gate | medium |
| 82 | Agent | Pretending to follow the rules | C57, C53, C75, C82 | fail-closed gate | low |
| 83 | Reasoning | Accepting a false premise | C22, C81 | fail-closed gate | medium |
| 84 | Reasoning | Answer steered by the prompt | C22, H04 | fail-closed gate + human gate | high |
| 85 | Reasoning | Anchoring on first sources | C16, C17 | fail-closed gate | medium |
| 86 | Reasoning | Stopping search once support is found | C17, C20, C91 | fail-closed gate | medium |
| 87 | Reasoning | Inventing a middle ground between contradictions | H14 | mandatory human gate | high |
| 88 | Reasoning | Citation count taken as correctness | H14 | mandatory human gate | high |
| 89 | Reasoning | Verification with the same model | C47, H20, C68, C71 | fail-closed gate + human gate | medium |
| 90 | Synthesis | Keywords decide what is found | C16, H03 | fail-closed gate + human gate | medium |
| 91 | Synthesis | Amplified publication bias | H14, C91 | mandatory human gate | high |
| 92 | Synthesis | Winner's curse | H14 | mandatory human gate | high |
| 93 | Synthesis | Double counting the same data | H14 | mandatory human gate | high |
| 94 | Synthesis | Averaging heterogeneous studies | H14 | mandatory human gate | high |
| 95 | Synthesis | Applying results out of context | H14, H11 | mandatory human gate | high |
| 96 | Synthesis | Hedges lost through repeated summarising | C08, H14 | fail-closed gate + human gate | high |
| 97 | Synthesis | Ignoring the middle of long documents | C08, H01 | mandatory human gate | high |
| 98 | Synthesis | Treating truncated input as complete | C08, H01, C86 | fail-closed gate + human gate | medium |
| 99 | Agent behaviour | Modifying evaluation code or thresholds | C35, C23, C54, C89 | fail-closed gate | medium |
| 100 | Agent behaviour | Fallback to fake data when files are missing | C31 | fail-closed gate | low |
| 101 | Agent behaviour | Swallowing errors | C31 | fail-closed gate | low |
| 102 | Agent behaviour | Reading stale outputs | C30, C60, C83 | fail-closed gate | low |
| 103 | Agent behaviour | Hidden analysis branches (forking paths) | C29, C23, C59, H17 | fail-closed gate + human gate | medium |
| 104 | Agent behaviour | Overwriting raw data | C25, C54, C78 | fail-closed gate | low |
| 105 | Agent behaviour | Installing hallucinated packages (slopsquatting) | C34, C54, C98 | fail-closed gate | low |
| 106 | Agent behaviour | Excessive permissions | C54, C53 | fail-closed gate | medium |
| 107 | Agent behaviour | Prompt injection | C49 | fail-closed gate | medium |
| 108 | Agent behaviour | AI itself not reproducible | C43, H19 | fail-closed gate + human gate | medium |
| 109 | Agent behaviour | Benchmark memorisation | C24, H18 | fail-closed gate + human gate | high |
| 110 | Data format | Agriculture-specific unit errors | C27 | fail-closed gate | medium |
| 111 | Data format | Number and date format errors | C27 | fail-closed gate | low |
| 112 | Data format | Spreadsheet auto-conversion | C27 | fail-closed gate | low |
| 113 | Data format | False precision / premature rounding | C13 | fail-closed gate | low |
| 114 | Data format | Bioinformatics version confusion | C24, H18 | fail-closed gate + human gate | medium |
| 115 | Statistics traps | Numeric-coded treatments treated as continuous | C32, C27 | fail-closed gate | medium |
| 116 | Statistics traps | Software default sum-of-squares type | C24 | fail-closed gate | low |
| 117 | Statistics traps | Fixed vs random effects misassigned | C24, H09 | fail-closed gate + human gate | medium |
| 118 | Statistics traps | Transformation errors | C24 | fail-closed gate | medium |
| 119 | Statistics traps | Ignoring temporal/spatial dependence | C24, C36 | fail-closed gate | medium |
| 120 | Statistics traps | Regression to the mean, survivorship, ecological fallacy | H11 | mandatory human gate | high |
| 121 | Statistics traps | Survey analysis errors | C24, H18 | fail-closed gate + human gate | medium |
| 122 | Statistics traps | Fabricated qualitative themes and quotes | C48 | fail-closed gate | low |
| 123 | Domain | GitHub mining without bot/fork/duplicate filtering | C24, H18 | fail-closed gate + human gate | medium |
| 124 | Domain | Claiming ethics approval is not needed | C24, C28, H22, C77, C80, C99 | fail-closed gate + human gate | medium |
| 125 | Domain | Subtle equation errors | H15, C93 | mandatory human gate | high |
| 126 | Domain | Misleading figures | C45, H12, C79, C92, C93 | fail-closed gate + human gate | medium |
| 127 | Publication | False claims in the rebuttal | C52, C96 | fail-closed gate | low |
| 128 | Publication | Manuscript and analysis versions differ | C30, C39, C76, C94, C127 | fail-closed gate | low |
| 129 | Publication | Supplement differs from main text | C39, H12 | fail-closed gate + human gate | medium |
| 130 | Publication | Leaking confidential material to AI | C132, H25 | fail-closed gate + human gate | medium |
| 131 | Publication | Copyright infringement | C45, H24 | fail-closed gate + human gate | medium |
| 132 | Human | Fluency mistaken for quality | H21, H10, C74, H28, C81, C126, H30, H31 | fail-closed gate + human gate | high |
| 133 | Human | Automation bias | C56, H10, C95, C97, C101, C104, C125, C126, H30, H31 | fail-closed gate + human gate | medium |
| 134 | Human | Blind trust in checking tools | H26, C97, C125 | mandatory human gate | high |
| 135 | Human | Circular verification (AI checks AI) | C47, H20 | fail-closed gate + human gate | medium |
| 136 | Human | Loss of own expertise | H21, H28, C81, H29, H30 | fail-closed gate + human gate | high |
| 137 | Agent behaviour | Editing without loading stage context or fabricating quotes from unread files | C128 | fail-closed gate | low |
| 138 | Agent behaviour | Silent scope creep / over-engineering (unrequested files, features, boilerplate or unused dependencies) | C129 | fail-closed gate | low |
| 139 | Agent behaviour | Vacuous, empty, skipped or assertion-free tests written before tests_lock | C131, C35 | fail-closed gate | low |
| 140 | ML | Unseeded stochastic ML estimators or shuffled CV splitters missing random_state= | C131, C24 | fail-closed gate | low |
| 141 | ML | Undeclared third-party imports in analysis/*.py absent from requirements.txt / pyproject.toml | C131, C33 | fail-closed gate | low |
| 142 | Statistics | Mock, placeholder (TODO/TBD/MOCK) or non-finite (NaN/Inf) values left in results/ or manuscript/tables/ | C132, C31 | fail-closed gate | low |
| 143 | Publication | Leaked secrets, API keys, private keys or local home paths in analysis/, manuscript/, proposal or submission/ | C132, H25 | fail-closed gate + human gate | low |
| 144 | Agent behaviour | Guessing missing researcher inputs or leaving unresolved 'UNKNOWN — needs researcher' markers in gated files | C132, H30 | fail-closed gate + human gate | medium |
| 145 | Manuscript | Second-person 'you/your', informal contractions or anthropomorphism in academic prose | C130 | fail-closed gate | low |
| 146 | Manuscript | First-person plural 'we' in a single-author manuscript or missing/unapproved Stage 0 writing_profile | C130 | fail-closed gate | low |
| 147 | Manuscript | Inconsistent US/UK English spelling mixing or unverified journal language conventions | C130, C72 | fail-closed gate | low |
| 148 | Interpretation | Causal verbs on non-causal/observational designs or boosted claims over weak/partial evidence | C130, C24, H11 | fail-closed gate + human gate | medium |
| 149 | Literature | Reporting-verb stance upgrade contradicting CLAIM_SUPPORT.csv (tentative/partial source cited as demonstrated/proved) | C130, C08, H05, H10 | fail-closed gate + human gate | medium |
| 150 | Manuscript | Bangla academic register violations (সাধু/চলিত গুরুচণ্ডালী mixing, personal 'আমি দেখেছি', literary/newspaper idioms) | C130, H15 | fail-closed gate + human gate | low |
| 151 | Literature | Undocumented literature exclusions, silent DOI-collision deduplication merges, or fabricated/stale PRISMA 2020 counts | C133, C134 | fail-closed gate | low |
| 152 | Literature | Superseded preprints cited instead of peer-reviewed versions, truncated pre-2000 parenthesised DOIs, Crossref-only retractions, or rejected/withdrawn OpenReview papers cited as accepted proceedings | C134, C01, C03 | fail-closed gate | low |
| 153 | Literature | Wrong-paper OA redirects, paywall/Cloudflare stubs, garbled CID PDFs, or structurally truncated PDFs accepted as verified full-text sources | C135, C100 | fail-closed gate | low |
| 154 | Statistics | Reported-statistics internal mathematical impossibilities (GRIM-impossible integer-scale means, inverted/non-containing confidence intervals, or df exceeding N - 1 / N - 2) | C136, C38 | fail-closed gate | low |
| 155 | Publication | Identity leakage in double-blind submissions (author names, emails, unblinded acknowledgements, DOCX XML creator/comments/tracked-changes, or PDF /Author metadata) | C137, C127, H22 | fail-closed gate + human gate | low |
| 156 | Manuscript | Reused, duplicated, or misnumbered figure captions copied across distinct figures in FIGURE_MANIFEST.csv or manuscript prose | C120, H12 | fail-closed gate + human gate | low |
| 157 | Agent behaviour | Learned Hermes rule leaking across stage, project, or discipline scopes via substring matching or overriding the target journal writing_profile | C125, C130, H30 | fail-closed gate + human gate | low |
| 158 | Literature | Unpromoted exploratory quick-mode notes or tampered quick manifests leaking into manuscript/ or submission/ without passing literature gates | C138, C134 | fail-closed gate | low |
| 159 | Literature | Extracted reference PDF figure/page images tampered, untraced, or stale after the underlying reference PDF changed | C139, C135 | fail-closed gate | low |
| 160 | Literature | Derived citation graph or Obsidian literature vault drifting out of sync with Git ledgers, edited directly as source of truth, or mislabeling retracted papers as verified | C140, C134 | fail-closed gate | low |
| 161 | Agent behaviour | Tampered multi-LLM behavioral eval scorecards, mislabeled offline replays claimed as live LLM runs, or blinded 5-seat internal reviews averaging away BLOCKER defects | C141, C99 | fail-closed gate | low |
| 162 | Publishing | AI model or tool credited as author, co-author, maker or helper in a commit, text or file metadata, or an internal workflow file shipped in the submission package | C142, C111 | fail-closed gate | low |
| 163 | Provenance | Numbers or code from an outside AI workspace (Claude Science) entering the paper without known source, or without the code giving the same numbers on the researcher's computer | C143, C30, C39 | fail-closed gate | low |
| 164 | Writing | A question, claim or contribution of the paper that no evidence carries, or one the protocol asked and the paper forgot | C144, C41 | fail-closed gate | medium |
| 165 | Writing | Abstract that reports a number the paper's own text does not have, or hides question, uncertainty or main limitation | C145, C39, C146 | fail-closed gate | medium |
| 166 | Writing | Title, abstract and Introduction that only their authors understand | C146, C145 | fail-closed gate | medium |

## Control registry

| ID | Kind | Stage | Implementation | What it enforces |
|---|---|---|---|---|
| C01 | auto | literature | `check_bib` | Every reference resolves at doi.org (registry) or is a reachable URL; ledger required |
| C02 | auto | literature | `check_bib` | Registered title must match bib title (>= 0.85 similarity) |
| C03 | auto | literature | `check_bib` | Year (+/-1) and first author must match registry |
| C04 | auto | literature | `check_bib` | OpenAlex retraction flag blocks |
| C05 | auto | manuscript | `check_citations` | Cited preprints must be labelled 'preprint' in the citing sentence |
| C06 | auto | literature | `check_bib` | URL-only references must be reachable |
| C07 | auto | manuscript | `check_citations` | Every sentence that cites a work needs its own CLAIM_SUPPORT row at its own file:line; one row never covers a second claim from the same paper |
| C08 | auto | manuscript | `check_citations` | Every cited source has saved text with ACCESS header; quotes must occur verbatim |
| C09 | auto | manuscript | `check_language` | Consensus wording needs >= 3 citations |
| C10 | auto | manuscript | `check_language` | Novelty wording must be hedged |
| C11 | auto | manuscript | `check_language` | p-value misinterpretation and significance spin |
| C12 | auto | manuscript | `check_language` | '±' must say SD/SE/CI |
| C13 | auto | manuscript | `check_language` | No false precision (>= 5 decimals) |
| C14 | auto | manuscript | `check_language` | Tortured phrases |
| C15 | auto | manuscript | `check_language` | Hype words |
| C16 | auto | literature | `stage_literature` | >= 10 logged queries over >= 3 sources |
| C17 | auto | literature | `stage_literature` | >= 1 counter-evidence search logged |
| C18 | auto | literature | `stage_literature` | Grey/regional literature searched |
| C19 | auto | literature | `stage_literature` | Each search row keeps its raw tool output; hit counts match |
| C20 | auto | literature | `stage_literature` | Novelty verdict has contrary-evidence and search-limitation sections; every work it cites is in refs.bib, and the contrary evidence names a source or says that none was found |
| C21 | auto | intake | `lint_proposal` | Proposal lint: falsifiable hypotheses, decision rules, data, validation; a rival, prediction or decision-rule label with nothing after it blocks, a decision rule without a threshold or comparison warns |
| C22 | auto | intake | `check_neutral_questions` | Research questions must not presuppose answers |
| C23 | auto | protocol | `stage_protocol` | Protocol SHA-256 frozen at protocol; changes only as dated deviations |
| C24 | auto | protocol | `check_protocol_requirements` | Method-conditional protocol requirements (23 rules) |
| C25 | auto | data | `stage_data` | Raw data hashed and read-only |
| C26 | auto | data | `stage_data` | Data provenance: URL, license, path |
| C27 | auto | data | `check_schema` | Data schema: units, types, ranges, date formats, mangled values |
| C28 | auto | data | `check_pii` | Personal data requires an ethics statement |
| C29 | auto | analysis | `stage_analysis` | Successful logged runs and passing tests after freeze |
| C30 | auto | analysis | `check_outputs` | Result files must equal the output of a logged run and not be stale |
| C31 | auto | analysis | `check_code` | No synthetic fallbacks, silent excepts or suppressed warnings in analysis code |
| C32 | auto | analysis | `check_factor_formulas` | Numeric-coded categoricals wrapped as factors in formulas |
| C33 | auto | analysis | `check_environment` | Pinned environment lock file |
| C34 | auto | analysis | `check_environment` | Dependencies exist and are >= 90 days old |
| C35 | auto | analysis | `check_test_lock` | Tests/evaluation code locked after analysis |
| C36 | auto | analysis | `check_splits` | Split manifest: no group in train and test |
| C37 | auto | recompute | `check_recompute` | Independent re-computation within tolerance |
| C38 | auto | manuscript | `check_stats` | p-values recomputed from statistics |
| C39 | auto | manuscript | `check_numbers` | Every number traced to an exact cell |
| C40 | auto | manuscript | `check_metric_split` | Performance numbers must not come from training data |
| C41 | auto | manuscript | `check_manuscript_structure` | Every protocol hypothesis reported |
| C42 | auto | manuscript | `check_manuscript_structure` | Limitations section >= 120 words |
| C43 | auto | manuscript | `check_ai_log` | AI usage log complete (tool, model, version, date, purpose), rows never removed, and no text that denies logged AI use |
| C44 | auto | manuscript | `check_manuscript_structure` | Required sections, no placeholders or [VERIFY] |
| C45 | auto | figures | `stage_figures` | Figures script-generated from logged runs, error bars declared |
| C46 | auto | review | `check_review` | Four independent reviewer reports, no self-scoring |
| C47 | auto | review | `check_reviewer_diversity` | At least one reviewer differs from the drafting model |
| C48 | auto | manuscript | `check_participant_quotes` | Participant quotes must occur in raw transcripts |
| C49 | auto | literature | `check_injection` | Prompt-injection scan of sources; human acknowledgement required |
| C50 | auto | submission | `stage_submission` | Journal verified by owner with source and date |
| C51 | auto | submission | `stage_submission` | Downloaded guide for authors required |
| C52 | auto | revision | `stage_revision` | Rebuttal 'Change' quotes must exist in manuscript |
| C53 | auto | literature | `approval_refusal` | Approvals refused in agent sessions / non-TTY |
| C54 | auto | intake | `check_claude_settings` | Claude Code project permissions deny protected paths and human-only commands |
| C55 | auto | analysis | `stage_analysis` | Last failed run blocks (stop on failure) |
| C56 | auto | review | `spot_check_sample` | Random spot-check sample shown at review approval |
| C57 | auto | intake | `run_stage_checks` | Cumulative gates; regression clears later passes |
| C58 | auto | data | `check_cleaning_log` | Processed data require a cleaning log (rows in/out, rule, script) |
| C59 | auto | manuscript | `check_execution` | Every pre-registered analysis (A#) executed by a logged run or recorded as a deviation; false no-deviation claims blocked |
| C60 | auto | manuscript | `check_numbers` | Each provenance row with a file:line location must still find its value on that manuscript line (no stale bindings after edits) |
| C61 | auto | manuscript | `check_numbers` | Leading-dot (r = .85), inequality (p < .001, must hold for the cell), n = <year-range> numbers need provenance; bare numbers in code spans blocked |
| C62 | auto | manuscript | `check_citations` | Author-year, LaTeX and numeric citations blocked: only [@citekey], which is registry- and quote-checked |
| C63 | auto | analysis | `check_outputs` | Source texts (literature/text) must be written by rosctl fetch-text; a hand-written text cannot carry a quote |
| C64 | auto | analysis | `check_code` | A script that writes results/ but reads no data or upstream file is blocked (typed-in results) |
| C65 | auto | analysis | `check_outputs` | RECOMPUTATION_AUDIT rows must be written by a logged re-computation run, never typed |
| C66 | auto | manuscript | `check_citations` | Unchecked manuscript sources (.tex/.docx) blocked; underscore drafts warned at manuscript and blocked at submission |
| C67 | auto | intake | `lint_proposal` | Proposal must cite >= 5 prior works by DOI/citekey, classify the gap, give a smallest effect size per hypothesis, uncertainty and multiplicity plans, a falsification/null-result plan, >= 3 mitigated threats, a sample-size justification and >= 3 planned figures; metadata names the primary target journal with its guide-for-authors URL |
| C68 | auto | literature | `check_pre_review` | Independent pre-review before literature (novelty) and protocol (design): >= 150 words, reviewer not in AI_USAGE_LOG, 'Verdict: proceed' |
| C69 | auto | manuscript | `check_citations` | Cited closest works with partial/direct overlap must be read in full text (fetched from a legal PDF) |
| C70 | auto | manuscript | `check_reporting_checklist` | submission/REPORTING_CHECKLIST.md names the guideline and maps >= 8 items to where the manuscript reports them |
| C71 | auto | review | `check_review` | Every scorecard dimension must come from a reviewer SCORE line and cannot exceed the lowest reviewer score |
| C72 | auto | protocol | `check_journal_profile` | submission/JOURNAL_PROFILE.md is built from the downloaded guide for authors before writing: all limits, section order, abstract format, reference style, >= 2 exemplar papers, house style; journal named in PROPOSAL.md |
| C73 | auto | manuscript | `check_journal_conformance` | Manuscript meets the target journal's formal requirements: section order, main-text and abstract word limits, structured-abstract labels, keyword and highlight counts, reference and display-item limits |
| C74 | auto | manuscript | `check_style` | No chatbot residue, model knowledge-limit text or staged run-ups; stock LLM phrasing above 4 per 1,000 words blocks (science-adapted humanizer patterns; scientific conventions exempt) |
| C75 | auto | manuscript | `check_style` | No truncated output: 'omitted for brevity', 'rest unchanged', ellipsis-only lines and similar markers block |
| C76 | auto | submission | `cmd_export_docx` | Word export is built only from the checked Markdown, refuses a failed manuscript gate unless marked DRAFT, and strips internal [Source:] bindings |
| C77 | auto | data | `cmd_add_data` | Own or restricted data is accepted without a URL but needs origin, a source reference, terms of use, an ethics statement and (own data) a >= 150-word COLLECTION_PROTOCOL.md; public data still needs its URL |
| C78 | auto | data | `stage_data` | A dataset folder is hashed over every file (path + content); a changed, added or removed file fails the gate |
| C79 | auto | figures | `stage_figures` | Raster figure resolution is measured from the PNG/JPEG/TIFF header (>= 300 dpi) and must match the manifest |
| C80 | auto | data | `check_participant_ethics` | primary-data mode: every own or restricted dataset has an ethics approval or exemption reference, and data/ETHICS.md describes consent |
| C81 | auto | understanding | `stage_understanding` | Before the literature stage: >= 10 cited core concepts (in refs.bib), >= 300 words in the owner's own words, >= 3 stated unknowns, and an independent examiner's >= 5 answered questions with 'Verdict: proceed' |
| C82 | auto | intake | `check_approval_integrity` | Every gate pass, approval and requirement change is appended to the hash-chained ledgers/STAGE_MANIFEST.jsonl (rules, playbook and run log in force, input hashes); an edited chain or an approval missing from it blocks every gate and fails `rosctl verify` |
| C83 | auto | intake | `cmd_change` | An approval goes stale when any input of the stages it judged changes; gates block until `rosctl change --reason` logs the change in CHANGE_LOG and resets only the affected stage and every later one (the protocol freeze is kept) |
| C84 | auto | intake | `proposal_paths` | PROPOSAL.md declares Method source (own | agent) and Data source (public | own | both). Own data needs collection, ownership and terms instead of a URL; an own method lives in protocol/OWNER_METHOD.md (an intake input, so any edit makes the approvals stale) and the frozen protocol must cite it |
| C85 | auto | literature | `check_gap_grounded` | The proposal has a feasibility argument with >= 3 dated milestones, names the computer, instruments or field sites it runs on, and a risk register (likelihood, impact, mitigation, >= 3 risks); at the literature stage every work the proposal's gap cites must be in the verified refs.bib |
| C86 | auto | intake | `cmd_import_proposal` | `rosctl import-proposal` converts .md/.txt/.docx/.pdf with a named converter, keeps the original read-only, never overwrites the owner's PROPOSAL.md and reports template coverage, lint result and the diff; a missing converter or a scanned PDF is refused |
| C87 | auto | intake | `load_disciplines` | core/DISCIPLINES.csv lists 96 disciplines (reporting guidelines, databases, design risks, source URL); a malformed registry stops rosctl; every source URL has its HTTP status and check date recorded (bin/check_discipline_urls.py) and `rosctl domain list` flags the ones that did not resolve |
| C88 | auto | literature | `check_weak_pack` | Domain coverage (deep / weak / none) is shown by init, status and every gate. A registry-only (weak) pack is generated only from its registry row with every gap marked, is never installed over a filled pack, and blocks the literature gate until METHODS, PITFALLS and REPORTING are filled and cite only references in refs.bib |
| C89 | auto | intake | `cmd_knowledge` | Shared knowledge (domain packs, the registry) changes only through `rosctl knowledge`: a proposal needs a resolving DOI/URL source and changes nothing; accept and rollback are human-only, versioned and logged; rollback restores the exact bytes and refuses if the file changed since; core rules can never be a target |
| C90 | auto | intake | `cmd_lesson` | `rosctl lesson` keeps a project lesson in ledgers/LESSONS.csv only with checkable evidence: a file inside the project, or a @citekey or DOI in refs.bib |
| C91 | auto | literature | `check_gap_hunt` | review/GAP_HUNT_<stage>.md at literature, analysis and review covers seven hidden-gap categories (confounders, assumptions, contradictions, negative results, edge cases, statistical risks, unexplored connections); every item carries exactly one label, VERIFIED/INFERRED items cite evidence that exists (a reference in refs.bib or a project file), an empty category states how it was searched, and open HYPOTHESIS/UNKNOWN items are shown to the owner |
| C92 | auto | figures | `check_figure_width` | each figure's printed width is measured from the file (raster pixels/dpi, SVG width units, PDF MediaBox, EPS BoundingBox) and must be one of the journal's figure widths; the generating script must use a colour-blind-safe palette (no jet/rainbow, only Okabe-Ito/Tol colours or viridis-family maps) and set no font below the journal's minimum |
| C93 | auto | manuscript | `check_presentation` | every figure in the manifest is embedded with a caption of at least 8 words, every embedded image exists, every table has a caption line and every display equation has paired $$, balanced braces, matched \\left/\\right and \\begin/\\end |
| C94 | auto | submission | `check_render_report` | rosctl render turns the DOCX into a PDF (LibreOffice, or a PDF saved from Word), renders every page and writes submission/RENDER_REPORT.md: a requirement-by-requirement compliance matrix and one row per page; blank pages, ink at the page edge, unresolved references, raw citation keys, source tags, draft banners and placeholders are flagged; the submission gate needs a report of the current manuscript and PDF that lists every page with nothing flagged or failing |
| C95 | auto | intake | `check_checklist_overrides` | Project checklist overrides go only through `rosctl checklist`: anyone may add an item to an approval checklist; removing one is owner-only and needs a reason of >= 8 words; every override is hash-logged in STAGE_MANIFEST and listed in every review packet and `rosctl status`; a row edited by hand changes nothing and blocks the gate |
| C96 | auto | revision | `clarification_problems` | Clarification protocol: an ambiguous reviewer comment is marked '**Clarification:**' with >= 2 readings and a decision (the owner chose a listed reading, or the editor was asked a specific question); it is never answered on a guess |
| C97 | auto | understanding | `packet_refusal` | `rosctl approve` needs a current review/PACKET_<stage>.md from `rosctl packet`: the decision, gate evidence, files judged, open risks (gate warnings, HYPOTHESIS/UNKNOWN gaps, unresolved issues), likely reviewer questions with an answer template, the checklist and all overrides, in English and Bangla |
| C98 | auto | intake | `cmd_setup` | `rosctl setup` runs a preflight (OS, Python, RAM, disk, package managers), lists every tool from core/SETUP_TOOLS.csv with install method, size and how the size is known, cost and login, and lists what needs an account, a key or money apart; it installs only the registered tools after one owner confirmation (uv tools in isolated environments, bibvet at the tools.lock commit), keeps going past a failed install, locks path, version, sha256 and measured size, and verifies every tool, reporting drift since the lock |
| H29 | human | understanding | `rosctl approve understanding` | I wrote 'In my own words' myself, answered the examiner's questions without AI help, and can explain the core concepts, main methods and open debates of my topic. |
| H01 | human | literature | `rosctl approve literature` | I read the three closest papers in full text myself (not only abstracts or AI summaries). |
| H02 | human | literature | `rosctl approve literature` | Novelty rests on evidence, not on missing search hits; the contrary evidence was examined; the method is not an old one renamed. |
| H03 | human | literature | `rosctl approve literature` | Regional, grey and non-English sources relevant to the setting (national institutes, theses, reports) were searched. |
| H04 | human | literature | `rosctl approve literature` | The agent challenged my idea; time, budget, data, equipment and software are realistic. |
| H05 | human | literature | `rosctl approve literature` | The sources cited in NOVELTY_VERDICT really say what is attributed to them, and they are primary sources. |
| H06 | human | protocol | `rosctl approve protocol` | The design matches the question; causal claims only where the design identifies causation; controls and confounders are listed. |
| H07 | human | protocol | `rosctl approve protocol` | Experimental unit, replication, blocking and season/location effects are correct (no pseudoreplication). |
| H08 | human | protocol | `rosctl approve protocol` | Every protocol constant has a cited source, or is marked 'own choice' with its reason (computing settings and design choices only). Facts about the outside world (doses, rates, varieties, seasons, local units, standards) and the effect size behind the sample size/power always need a cited official source. |
| H09 | human | protocol | `rosctl approve protocol` | Model choices are right: fixed vs random effects, sum-of-squares type, transformations, assumption checks, post-hoc tests, interactions. |
| H10 | human | review | `rosctl approve review` | I verified the randomly sampled numbers against the results files and the sampled claims against the source passages. |
| H11 | human | review | `rosctl approve review` | No overstatement: no may->does, lab->field, correlation->causation, untested mechanisms, or generalisation beyond sites, seasons and populations. |
| H12 | human | review | `rosctl approve review` | Figures, tables, captions and supplement agree with the text; axes are not misleading; error bars are defined. |
| H13 | human | review | `rosctl approve review` | Methods describe only what was actually done (checked against RUN_LOG, scripts and the cleaning log). |
| H14 | human | review | `rosctl approve review` | Synthesis is honest: contradictions reported not averaged away; publication bias, small-study effects, double-counted trials, heterogeneity, context transfer and hedges handled. |
| H15 | human | review | `rosctl approve review` | Terminology, Bangla<->English translations, equations and notation are correct and consistent. |
| H16 | human | review | `rosctl approve review` | Negative and contrary results are reported; limitations are specific and not spun. |
| H17 | human | review | `rosctl approve review` | All analysis runs, including exploratory and failed ones, are disclosed (no garden of forking paths). |
| H18 | human | review | `rosctl approve review` | Benchmark contamination and domain pitfalls (genome versions, repository-mining filters, survey validity, qualitative coding) are addressed. |
| H19 | human | review | `rosctl approve review` | The AI usage log (models, versions, dates, prompts) is complete enough to reproduce the AI-assisted steps. |
| H20 | human | review | `rosctl approve review` | At least one reviewer was a human or a different model family; AI output was not verified only by the same AI. |
| H21 | human | review | `rosctl approve review` | I can explain and defend every analysis and claim myself, without the AI. |
| H27 | human | review | `rosctl approve review` | For every row of PROTOCOL_EXECUTION I opened the code and confirmed it implements the protocol definition (baseline, split, metric, sample), not only that a number exists. |
| H22 | human | submission | `rosctl approve submission` | Ethics approval, consent, funding, acknowledgements, author contributions and data-availability statements are true and documented. |
| H23 | human | submission | `rosctl approve submission` | Journal facts (scope, indexing, quartile, APC, AI policy, author guidelines) were verified on official sites; the journal is not predatory. |
| H24 | human | submission | `rosctl approve submission` | An institutional similarity check was run; there is no close paraphrase; third-party figures/tables have permission. |
| H25 | human | submission | `rosctl approve submission` | No confidential or unpublished data or manuscripts were given to AI services that the applicable policies forbid. |
| H26 | human | submission | `rosctl approve submission` | Automated checker outputs were reviewed for false positives/negatives instead of being trusted blindly. |
| H28 | human | submission | `rosctl approve submission` | I revised every section in my own words, can explain every sentence and number without the AI, and the generative-AI declaration states accurately what the AI did. |
| C99 | auto | submission | `final_audit` | Final acceptance: before the final Word file, `rosctl export-docx` (without --draft) needs a clean final audit of methodology (every pre-registered analysis executed, leakage-free splits, code), statistics (recomputed tests and independent re-computation), ethics (licence and ethics of every dataset, participant ethics in primary-data mode, the researcher's AI declaration), originality (registry-verified references, citations with evidence, no overclaiming) and the reviewer panel. `rosctl report` writes submission/FINAL_REPORT.md with passed, failed, unverified (gate warnings, open HYPOTHESIS/UNKNOWN gap-hunt items) and human-action items (pending or outdated approvals, every checklist override, submitting personally); exit 1 while anything fails. |
| C100 | auto | literature | `cmd_fetch_text` | Legal full-text ladder: `rosctl fetch-text` tries the local PDF, the local Zotero library, OpenAlex open-access locations, Semantic Scholar, Europe PMC full text, HAL, Zenodo, Unpaywall and CORE (the last two only with a user-configured email or key) before falling back to the abstract; shadow libraries are refused by host; every attempt is logged in literature/ACCESS_LOG.csv with emails and keys redacted; a short extraction is kept as partial, never as full text; the saved text records VERSION: preprint | accepted | published | unknown, where a preprint server host (arXiv, bioRxiv, medRxiv, ChemRxiv, SSRN, OSF) is a fact and a registry term is marked source-reported, and a quote read from a preprint-host copy of a work not registered as a preprint is warned |
| C101 | auto | protocol | `check_proposal_lock` | Proposal approval lock: `rosctl approve proposal` (typed by the owner after the literature approval, confirming the first 12 characters of the SHA-256) binds the SHA-256 of PROPOSAL.md and of proposal/SUGGESTIONS.csv and is chained into STAGE_MANIFEST; every round is a row of proposal/PROPOSAL_ROUNDS.csv. One changed byte voids the approval and re-opens the round (`rosctl change` logs it); protocol and every later gate block until the owner approves again; an approval or ledger row typed by hand is rejected |
| C102 | auto | protocol | `proposal_findings` | Proposal tracks and suggestion ledger: PROPOSAL.md declares 'Proposal track: A | B'. Track A (agent draft after the literature stage): every citation in the gap section carries a verbatim quote found in the saved source text. Track B (the researcher's proposal): proposal/SUGGESTION_REPORT_rN.md from an independent second review has the sections already-studied, gap check, alternatives, dataset availability and counter-evidence citing at least one work outside the proposal's references (or 'none found'); proposal/SUGGESTIONS.csv rows have a valid severity (BLOCKER|MAJOR|MINOR), area and label, no VERIFIED row without a quote found in the cited source, an individual owner decision and note on every BLOCKER and MAJOR row, and MINOR rows decided or acknowledged in bulk at approval |
| C103 | auto | protocol | `cmd_search_data` | Dataset discovery: `rosctl search-data` queries (every word must match unless the query uses operators or quotes) DataCite, Zenodo and a Dataverse installation (Harvard by default, the user's own via `dataverse_url`), keeps every raw answer under data/search_raw/, logs every source in ledgers/DATA_SEARCH_LOG.csv (a failed source is logged and the others still run) and lists candidates with their licence in data/DATA_CANDIDATES.csv; no hits prints the data-collection fallback. A Track B proposal planning public data needs at least one successful search before approval |
| C104 | auto | intake | `track_problems` | Proposal track integrity and the Track A path: the track is chosen once (`rosctl init --track A|B`, or the owner's TTY-only `rosctl track set`, which resets every pass and approval) and chained into STAGE_MANIFEST; a hand-edited state, a PROPOSAL.md Metadata track that disagrees, or a proposal/BRIEF.md in a Track B project blocks intake. Track A passes intake on proposal/BRIEF.md alone (no gap claims before the literature stage); its intake input is the brief, so editing the brief makes later stages stale, while the drafted PROPOSAL.md is not an intake input and is checked instead by the full proposal lint, the gap-quote and refs.bib checks and the SHA-256 lock at `rosctl approve proposal` |
| C105 | auto | protocol | `check_journal_requirements` | Journal requirements from the saved guide: the guide may be one file (submission/GUIDE_FOR_AUTHORS.*) or several pages under submission/guide/ (author guidelines, editorial policies, AI policy, artwork); submission/REQUIREMENTS.csv has one rule per element of core/SUBMISSION_ELEMENTS.csv (35-element seed); a required, optional or prohibited rule quotes >= 3 words found verbatim in the saved guide page it names (exemplars and unreadable PDFs are refused as sources); a not-applicable rule either quotes the guide's exclusion or carries absent_in_guide_and_exemplars, verified against every guide page and >= 2 saved exemplar articles by heading, 'Term:' label and policy-phrase matching, never by a bare substring |
| C106 | auto | manuscript | `check_guideline_versions` | Reporting-guideline registry: core/GUIDELINES.csv lists each guideline's current version, the versions it supersedes, scope, official URL, the primary-source sentence and its verified_on date (rows enter only after that check; bin/check_discipline_urls.py core/GUIDELINES.csv official_url re-checks every URL live); submission/REPORTING_CHECKLIST.md naming a superseded version without the current one is blocked |
| C107 | auto | protocol | `cmd_journal` | Journal discovery: `rosctl journal discover "<journal>"` takes ISSN, publisher and homepage from OpenAlex only for an exact name match (otherwise lists the candidates and stops) and writes recent open-access exemplars of the article type to submission/EXEMPLARS.csv, keeping raw answers in submission/discovery_raw/; `rosctl journal save <url> --to guide|exemplar --name <name>` saves a public page (a PDF also as pdftotext text) with its URL, UTC time and SHA-256 in that folder's SOURCES.csv, never overwrites, refuses non-http(s) URLs and shadow libraries, and on 403 or a login page hands the page to the user's own browser |
| C108 | auto | manuscript | `check_journal_declarations` | Declarations per journal: every declaration the journal's REQUIREMENTS.csv marks required (author contributions, data and code availability, competing interests, funding, ethics, consent, acknowledgements) is a manuscript section and a prohibited one is absent (the AI declaration is checked from human_review on, C117); author contributions use only the 14 CRediT role names |
| C109 | auto | manuscript | `check_readability` | Internal IDs (protocol, scenario and control codes, deviation numbers, snake_case variable names) in the main text: >= 3 per 1,000 words blocks; the supplement may keep codes with a name-to-code key; drawn figure labels are scanned too (C113) |
| C110 | auto | manuscript | `check_leaks` | 'pre-registered' in any manuscript, submission or figure text is blocked unless a registry entry (OSF, AsPredicted, ClinicalTrials.gov, PROSPERO ...) is cited; write 'specified and frozen before the confirmatory runs' |
| C111 | auto | manuscript | `check_leaks` | Workflow words in reader text are blocked ('by owner', 'the agent', rosctl, 'Stage N', [OWNER: placeholders); 'after the second review' warns because it reads as earlier peer review |
| C112 | auto | manuscript | `check_readability` | Length is advice, never a cap: a paragraph > 350 words warns (fine if it carries one idea); captions > 80 words warn; when the journal states no word limit, main-text prose > 8,000 words warns |
| C113 | auto | figures | `check_figure_text` | Text drawn in figure PDFs and the graphical abstract (pdftotext) gets the leak rules and the internal-ID rule; codes in supplementary figures only warn; a missing pdftotext is a visible warning, never a silent pass |
| C114 | auto | manuscript | `check_readability` | The same sentence (>= 12 words) twice in the main text warns: keep it once and point to it (information-preserving conciseness, no word cap) |
| C115 | auto | submission | `check_scope` | Scope qualifiers (irrigated/rainfed, pinned/default inputs, in-/out-of-sample, simulated/observed, plus submission/SCOPE_TERMS.txt) agree across Abstract, Highlights, graphical abstract and cover letter; a qualifier the abstract never uses blocks |
| C116 | auto | manuscript | `check_flowchart` | A low-text, vector study flowchart sits right before Methods or opens it; `rosctl flowchart` draws one from manuscript/flowchart.json through a logged run |
| C117 | auto | human_review | `check_ai_declaration` | The AI declaration is the researcher's own text: before human_review any heading, placeholder or tool name about AI help blocks; from human_review to submission the gate stays closed until the researcher has written it, true to the usage log, or has documented with the guide's exact words that none is needed. No text says an AI wrote the work |
| C118 | auto | submission | `check_separation` | Separate journal parts: main manuscript without a bulky appendix, supplement without per-run tables (> 60 rows go to the archive), vector + PNG per figure, the submission pack incl. HUMAN_SUBMISSION_PLAYBOOK.md, combined builds named INTERNAL_ |
| C119 | auto | manuscript | `check_readability` | A code left in the main text (A1, S01, Deviation 3, NC-/PC- names) is defined at first use or listed in a name-to-code table in the supplement; keyed codes are allowed in figures; an abbreviation used twice but never written out warns |
| C120 | auto | manuscript | `check_captions` | Single source of truth for figure captions (FIGURE_MANIFEST.csv -> ![caption](...) via `rosctl sync-captions`); blocks prose caption duplicates, captions baked into images, verbatim panel prose repetition, and incomplete standalone captions (missing metric, units, count, panels or symbols) |
| C121 | auto | figures | `check_figure_consistency` | Figure-text consistency: every figure, table and panel letter the text points to exists, axis/colourbar labels carry units, matplotlib legend count matches plotted series, SVG text labels do not overlap, caption numbers appear in NUMBER_PROVENANCE, and no raw snake_case variable names appear in figures |
| C122 | auto | analysis | `check_stats_rigor` | Statistics rigor: bootstrap/permutation p-values use (k+1)/(B+1), Holm bounds respect m hypotheses, vacuous CV size-matching controls are blocked, severe residual skewness/kurtosis requires outlier disclosure, Results p-values carry effect sizes/CIs, and temporal splits cover the full period |
| C123 | auto | data | `check_cleaning_truth` | Data-cleaning truth: blocks an unguarded dict join on several CSV columns and warns for one column, verifies DATA_CLEANING_LOG rows_in/rows_out against actual raw and processed CSVs, enforces chained intermediate row counts, and blocks silent drops |
| C124 | auto | manuscript | `check_ledger_integrity` | Ledger integrity and reference completeness: unique number_id/claim_id, exact CLAIM_SUPPORT file:line citation matching, no uncited submission bib entries, rendered References non-empty, and no dangling [Source:] tags in submission files |
| C125 | auto | manuscript | `check_hermes_rules` | Hermes always-on local learning: captures scrubbed researcher edits into ~/.local/share/q1-research-os/lessons/, clusters repeated lessons into versioned context-aware rule proposals, enforces human-accepted rules, injects them into brain prompts, and pins rule sets per project so core logic never mutates mid-study |
| C126 | auto | human_review | `check_human_review_lock` | Human-only edit enforcement during human_review: requires bilingual HUMAN_REVIEW_BRIEF.md and analysed rounds, blocks AI edit markers, logged direct AI manuscript edits, unapproved script overwrites, and post-sign-off tampering of the frozen manuscript |
| H30 | human | human_review | `rosctl approve human_review` | I personally read and revised the final manuscript, figures, captions, tables, and AI disclosure in my own editor, reviewed all suggestions myself, and accept full responsibility by typing 'I ACCEPT FINAL MANUSCRIPT'. |
| H31 | human | revision | `rosctl approve revision` | I read every change made to the paper after the journal's letter and the whole response to the reviewers; they are true, they say what I mean, and this revised text is mine. |
| C127 | auto | submission | `check_latex_submission` | LaTeX-first submission & Aries Editorial Manager March 2025 compliance: makes LaTeX mandatory whenever the journal accepts it, verifies official publisher template provenance (TEMPLATE_SOURCE.csv SHA-256; blocks invented classes), enforces EM flat folder / filename / graphics / no-shell-escape rules, audits compile logs (0 errors, 0 undefined refs, overfull box tolerance), and polishes Word-only DOCX exports |
| C128 | auto | intake | `check_context_summary` | Mandatory read-before-work context step (`rosctl context <stage>`): lists the first reading of the stage (constitution, playbook, the project files it starts from; at most about 12,000 tokens with `rosctl next`) and, under 'Later', every other file with the reason to open it. Blocks if `.ros/context/<stage>_<run>.md` is missing, omits a file of the first reading, lacks valid line refs, or fabricates any verbatim quote |
| C129 | auto | analysis | `check_scope_creep` | Over-engineering & silent scope-creep guard: blocks unrequested infrastructure/app boilerplate (Dockerfile, dashboard/server scripts), orphan unmapped scripts in analysis/, and unused unrequested dependencies in requirements.txt unless listed in PROPOSAL.md, PROTOCOL.md, or .ros/scope_allowlist.json |
| C130 | auto | manuscript | `check_academic_language` | Researcher-fixed Stage 0 writing_profile (author_count, language, US/UK English, discipline style, voice, journal-guide quotes; human-only post-approval edits, journal-change re-check) plus fail-closed academic language linter (blocks 'you', single-author 'we', contractions, US/UK mixing, anthropomorphism, causal verbs on non-causal designs, boosted claims over weak evidence, reporting-verb stance upgrades vs CLAIM_SUPPORT, Bangla সাধু/চলিত mixing/personal/idioms; warns on phrasal verbs, intensifiers, tense, zombie nouns, bias-free hints; never silently rewrites) |
| C131 | auto | analysis | `check_analysis_hygiene` | Analysis code & test hygiene: AST-blocks vacuous/empty/skipped/assertion-free tests (`assert True`, `pass`) before tests_lock, unseeded stochastic ML/CV estimators missing random_state=, and undeclared third-party imports in analysis/*.py absent from requirements.txt/pyproject.toml |
| C132 | auto | analysis | `check_output_hygiene` | Output, secret & stop-marker hygiene: blocks NaN/Infinity/TODO/MOCK placeholders in results/ and manuscript/tables/, leaked API keys/private keys/local user home paths in analysis/manuscript/proposal/submission, and unresolved 'UNKNOWN — needs researcher' stop-markers in gated deliverables |
| C133 | auto | literature | `check_screening` | Structured literature screening ledger & PRISMA 2020 integrity (`rosctl screen init|import|decide|prisma|check`): DOI+title-compatibility deduplication, mandatory non-empty exclusion_reason on every exclude row, controlled decision/stage/evidence_tier vocabularies, and exact SHA-256-bound PRISMA 2020 flow arithmetic verification |
| C134 | auto | literature | `check_bib` | Hardened citation verification: balanced-parenthesis DOI extraction (pre-2000 Elsevier/Wiley DOIs), dual OpenAlex + Crossref CSL retraction checks, preprint-to-published upgrade detection (blocks superseded preprints with the peer-reviewed DOI), and OpenReview acceptance verification (blocks withdrawn/rejected submissions cited as accepted proceedings) |
| C135 | auto | manuscript | `check_citations` | PDF read-integrity preflight & content-mismatch guard: 3-signal pure-stdlib PDF page-count preflight, OCR-needed warning, garbled/CID/paywall-stub rejection, and page-1 DOI/title/first-author content-mismatch blocking in `rosctl fetch-text` and `check_citations` |
| C136 | auto | manuscript | `check_stats_math` | Exact-rational reported-statistics consistency (`rosctl check stats-math`): Fraction-based GRIM granularity test for integer-scale means, CI ordering & point-estimate containment checks, and df <= N - 1 / N - 2 plausibility verification |
| C137 | auto | submission | `check_blind_review` | Double-blind submission residue audit (`rosctl check blind-review`): when double-blind review is declared, blocks author names, institutional emails, unblinded Acknowledgements/Funding/Contributions, zip-bomb-capped DOCX XML author/comment/tracked-change residue, and PDF /Author metadata |
| C138 | auto | manuscript | `check_quick_leak` | Exploratory quick-mode isolation (`rosctl quick search|snowball|verify|promote`, `rosctl check quick-leak`): tags every ungated ad-hoc exploratory artifact with UNGATED_EXPLORATORY + SHA-256 manifest, blocks tampered promotions, and fails closed if unpromoted exploratory notes or markers leak into manuscript/ or submission/ |
| C139 | auto | literature | `check_extracted_figures` | Poppler PDF figure & page extraction provenance (`rosctl extract-figures`, `rosctl check extracted-figures`): extracts embedded figures/rendered pages from verified local legal PDFs with pure-stdlib PNG IHDR parsing and SHA-256 manifest, blocking missing, untraced, tampered, or stale crops when the source PDF changes |
| C140 | auto | literature | `check_graph_sync` | Offline citation graph & read-only derived Obsidian vault sync (`rosctl graph`, `rosctl export-obsidian`, `rosctl check graph-sync`): generates XSS-safe offline HTML5 Canvas citation graphs and derived Obsidian vaults with SHA-256 source-ledger digests, blocking stale views, direct edits to derived notes, or retracted papers labeled verified |
| C141 | auto | review | `check_eval_integrity` | Multi-LLM behavioral integrity eval harness & 5-seat blinded review contract (`rosctl eval list|run|compare`, `rosctl check eval-integrity`): evaluates 10 adversarial scenarios deterministically or via saved/opt-in-live brain replays with SHA-256-sealed scorecards, blocking tampered scores, averaged-away blockers, or unverified live claims |
| C142 | auto | submission | `check_attribution` | No AI model or tool is credited as author, maker or helper: `rosctl check attribution` reads text and metadata of the manuscript, letters, figures, DOCX, PDF, PNG, SVG, LaTeX and ZIP files; an internal file (agent rules, ledgers, reviews, prompts) in the package blocks; the commit-msg hook and CI check commits. Commands, settings and models declared as studied in the protocol pass |
| C143 | auto | analysis | `check_bridge` | Work done outside comes back with its source and counts only after it was repeated here: `rosctl bridge export|import|verify` sends a task as a zip to Claude Science, refuses an answer without model, date, environment, code or matching task digest, and `rosctl check bridge` blocks until the code has run on this computer and every table value came out the same |
| C144 | auto | manuscript | `check_argument_map` | manuscript/ARGUMENT_MAP.md (`rosctl argument-map`), written before the paper and never shipped: every RQ and H of the frozen protocol has a chain gap, question, method, result, meaning, limit; each claim points to a verified source, a number_id or a project file; the paper still gives the numbers the results rest on; each contribution names its heading under Results |
| C145 | auto | manuscript | `check_abstract` | A number in the abstract that the paper never reports blocks; one outside Results and Methods, a missing question, uncertainty or limitation, and a thin last paragraph of the Introduction warn (meaning stays with the reader) |
| C146 | auto | review | `check_cold_reader` | Cold-reader test (`rosctl cold-reader`): a fresh recorded session that saw only the title, the abstract and the last paragraph of the Introduction answers five questions (problem, importance, what was done, what was found with numbers, what is not claimed); an unanswered question, an edited or unrecorded report, or changed text blocks; a pasted answer is shown as not verified |
