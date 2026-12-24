# Stage 8 (`manuscript`): Evidence-Bound, Journal-Targeted, Academic-Language Manuscript

## Goal
Draft `manuscript/manuscript.md` (plus `submission/HIGHLIGHTS.md` and `submission/REPORTING_CHECKLIST.md`) obeying the researcher-fixed `writing_profile` (`C130`), the target journal's profile and declarations (`C73`, `C108`), 100% code-traced numbers (`C39`, `C60`, `C61`), verbatim-verified citations (`C05`, `C07`, `C08`, `C62`, `C69`), canonical figure captions (`C120`), and clean academic language (`C130`, `C74`, `C75`, `C109`–`C119`, `C124`).

## Step-by-Step Procedure (One Action Per Step)

1. Generate and verify the stage reading manifest (`C128`):
   ```bash
   rosctl context manuscript
   # Read every manifest file (including .ros/context/manuscript_brief.md), write notes/ctx_manuscript.md
   rosctl context manuscript --save-from notes/ctx_manuscript.md
   rosctl context manuscript --check
   ```
   - **If `rosctl context manuscript --check` fails:** stop and fix the summary before drafting.
2. Read and repeat the active `writing_profile` (`C130`):
   ```bash
   rosctl writing-profile show
   rosctl writing-profile check
   ```
   - **If `writing_profile` is missing or reports a journal change:** STOP, write `UNKNOWN — needs researcher`, and ask the researcher to confirm via `rosctl writing-profile set ...`; NEVER guess `author_count`, `manuscript_language`, or `english_variant` (`E144`, `E146`, `E147`).
3. Verify the study flowchart sits right before or opens `## Methods` (`C116`): run `rosctl flowchart` if not yet generated.
   Then make the argument map BEFORE the first sentence (`C144`): `rosctl argument-map` writes `manuscript/ARGUMENT_MAP.md`; fill every line (gap, question, method, result, meaning, limit, contributions), each with its evidence, then `rosctl check argument-map`.
   - **If a claim has no evidence:** drop the claim; never invent a pointer. The map is a working file, never part of the paper or the package.
4. Draft `manuscript/manuscript.md` ONE section at a time (<= 800 words/chunk) matching exact `submission/JOURNAL_PROFILE.md` headings (`C73`) and required declarations (`C108`, using official 14 CRediT roles where required):
   - **Mandatory Academic Language Rules (`C130`, `E145`–`E150`):**
     - **Person & voice:** No `"you/your"`; no `"we/our"` when `author_count=single`; no anthropomorphism (`"the paper believes"` -> `"the study examines"`); passive voice in Methods where procedure matters unless journal style says otherwise.
     - **IMRaD tense:** Abstract (present context/conclusions; past methods/results); Introduction (present established facts); Literature review (present perfect for research lines; past for specific studies); Methods (past); Results (past; present when pointing to displays, `"Figure 2 shows"`); Discussion (present + modals).
     - **Claim strength & reporting verbs:** Hedge correlational/uncertain claims (`may`, `suggests`, `is associated with`); NEVER use causal verbs (`causes`, `leads to`, `drives`) on non-causal designs (`E148`); NEVER boost weak/partial evidence (`demonstrates`, `confirms`) or upgrade tentative `CLAIM_SUPPORT.csv` quotes (`E149`).
     - **Formal style:** Zero contractions; one consistent `US` or `UK` English variant matching `writing_profile.english_variant` (`E147`); avoid informal phrasal verbs, vague intensifiers (`very`, `really`, `huge`), stacked nominalizations, and non-person-first bias language.
     - **Bangla manuscripts (`manuscript_language=Bangla`):** Standard colloquial প্রমিত চলিত throughout (সাধু/চলিত গুরুচণ্ডালী mixing blocks); impersonal style (`"বর্তমান গবেষণায় পর্যবেক্ষণ করা হয়েছে"`, never `"আমি দেখেছি"`); first-use English technical term in brackets; zero newspaper/literary idioms (`E150`).
   - **Evidence & rigor:** Every `H#` from `PROTOCOL.md` reported (`C41`); Limitations >= 120 words (`C42`); every Results p-value paired with effect size/CI (`C122`); Holm floor respects `m / (B + 1)` (`C122`); zero workflow words (`rosctl`, `Stage N`, `by owner`, `[OWNER:`, `C111`); use `"specified and frozen before the confirmatory runs"` instead of `"pre-registered"` unless a public registry entry is cited (`C110`).
   - **Title, abstract, Introduction (`C145`):** the abstract holds the question, the main number with its uncertainty and one main limitation; every number in it stands in the paper (`rosctl check abstract`). The last paragraph of the Introduction names the specific gap, the question, what was done and 1-5 contributions, the same as in the map. One idea per paragraph; explain a term where it first appears; simpler wording never removes a number, an uncertainty or a limit.
5. Sync canonical captions from `ledgers/FIGURE_MANIFEST.csv` into `manuscript/manuscript.md` (`C120`) — never type a duplicate prose caption below an image:
   ```bash
   rosctl sync-captions
   ```
   Figures are numbered by their order in the text, and the study flowchart counts: the first image is `Figure 1`. Every "Figure n" you type must follow that order.
6. Update required manuscript ledgers and companion files:
   - `ledgers/PROTOCOL_EXECUTION.csv` (`analysis_id,description,status,results_file,locator,notes`, `C59`): `status` is `done` or `deviation`, nothing else; one results file and one locator per row.
   - `ledgers/NUMBER_PROVENANCE.csv` (`number_id,value,manuscript_location,results_file,locator,script,notes`): run `rosctl provenance --apply`; for each number it could not settle it prints a ready `rosctl cite-number ...` line: check that the file and place are right, then run that line (`C39`, `C60`, `C61`, `C124`).
   - `ledgers/CLAIM_SUPPORT.csv` (`claim_id,manuscript_location,claim_text,citekey,evidence_location,evidence_quote,support_level,checked_by`): add rows ONLY with `rosctl cite-claim <citekey> "<words copied from literature/text/<citekey>.txt>"`; it finds the sentence and line and refuses a quote that is not in the source. EVERY sentence that cites a work needs its own row, also a second claim from the same paper (`C07`, `C08`, `C124`).
   - `ledgers/AI_USAGE_LOG.csv` (`timestamp_utc,tool,model,model_version,purpose,prompt_ref,output_ref,notes`): run `rosctl log-ai ...` for every step you did (`C43`); never remove a row. Write NOTHING about AI help in the manuscript: no declaration, heading, placeholder or tool name. The researcher writes the declaration in `human_review` (`C117`). A model the paper studies or uses as a method is named only when the protocol lists it under "AI Models Under Study".
   - `submission/HIGHLIGHTS.md` (if required by journal) and `submission/REPORTING_CHECKLIST.md` (>= 8 items naming the current guideline version from `core/GUIDELINES.csv` and exact manuscript locations, `C70`, `C106`).
7. Run the complete manuscript verification battery and build a draft Word preview (`submission/out/manuscript.docx` via `--draft` if desired for supervisor reading):
   ```bash
   rosctl check argument-map
   rosctl check abstract
   rosctl check numbers
   rosctl check citations
   rosctl check execution
   rosctl check stats
   rosctl check stats-rigor
   rosctl check language
   rosctl check academic-language
   rosctl check style
   rosctl check readability
   rosctl check captions
   rosctl check figure-consistency
   rosctl check ledger-integrity
   rosctl check journal
   rosctl check output-hygiene
   rosctl check scope-creep
   rosctl gate manuscript
   ```
   - **If `rosctl gate manuscript` fails:** fix every reported `file:line` blocker; NEVER rewrite silently past `C130` warnings without surfacing them for `human_review`.

## Worked Example

```bash
rosctl writing-profile check
rosctl sync-captions
rosctl provenance --apply
rosctl check academic-language
rosctl gate manuscript
```

## Common Mistakes (From Real Evidence)

- **Single-author `"we"`, `"you"`, contractions, US/UK mixing, or Bangla গুরুচণ্ডালী (`E145`–`E150`, `C130`):** Blocked fail-closed with `file:line` and suggested fix.
- **Wrong Holm floor (`p < 1/B` for `m = 2`, pilot `RC-05`, `C122`):** Holm multiplies smallest p-value by `m`.
- **Duplicate `number_id` or off-by-one `CLAIM_SUPPORT.csv` lines (pilot `RC-10`, `C124`):** Always keep IDs unique and verify exact line numbers after edits.
- **Duplicate prose caption under `![caption](...)` (pilot `RC-01`, `C120`):** Always edit `FIGURE_MANIFEST.csv` and run `rosctl sync-captions`.

## Done When

- `rosctl check academic-language`, `rosctl check captions`, `rosctl check ledger-integrity`, and `rosctl check output-hygiene` all exit `0`.
- `rosctl gate manuscript` prints `manuscript PASSED`.
