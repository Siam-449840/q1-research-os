---
name: q1-write
description: Draft and revise evidence-bound manuscripts matching the target journal's profile, Stage 0 writing_profile, academic language rules (English and Bangla), canonical figure captions, and LaTeX-first (or Word-only) export. Use in figures, manuscript, human_review, submission, and revision stages.
---

# Journal-Targeted Academic Writing (`figures`, `manuscript`, `submission`)

Follow `AGENTS.md` and `skills/q1-pipeline/stages/08_manuscript.md`. Never fabricate a number or citation, never write outside the researcher-fixed `writing_profile`, and never edit manuscript files during `human_review` (`C126`).

## Step-by-Step Workflow (One Action Per Step)

1. Run `rosctl context manuscript`, read every manifest file, save `.ros/context/manuscript_<run>.md`, and confirm `rosctl context manuscript --check` passes (`C128`).
2. Run `rosctl writing-profile show` and `rosctl writing-profile check`.
   - **If `writing_profile` is missing or invalid:** STOP immediately, output `UNKNOWN — needs researcher`, and do NOT guess `author_count`, `manuscript_language`, or `english_variant` (`C130`, `E144`, `E146`, `E147`).
   - Repeat the active `writing_profile` at the top of your drafting notes.
3. Read `submission/JOURNAL_PROFILE.md`, `submission/REQUIREMENTS.csv`, `ledgers/FIGURE_MANIFEST.csv`, `ledgers/PROTOCOL_EXECUTION.csv`, and any saved `submission/exemplars/*` completely.
4. Draft ONE section at a time (<= 800 words per chunk) using the exact `##` headings from `submission/JOURNAL_PROFILE.md` (`C73`, `C108`):
   - Plan every claim as a bullet paired with `[Source: results/...]` or `[@citekey]`; drop any claim without evidence.
   - Apply all academic language rules (`C130`, `E145`–`E150`):
     - **Person & voice:** Zero `"you/your"`; zero `"we/our"` if `author_count=single`; zero anthropomorphism (`"the paper believes"` -> `"the study examines"`); passive voice in Methods when procedure matters unless the journal specifies active.
     - **IMRaD tense:** Abstract (present context/conclusions, past methods/results); Introduction (present for established facts); Literature review (present perfect for lines of work, past for a specific study); Methods (past); Results (past, present for figure/table pointers like `"Figure 2 shows"`); Discussion (present + modals).
     - **Claim & reporting-verb strength:** Hedge correlational/uncertain findings (`may`, `suggests`, `is associated with`); NEVER use causal verbs (`causes`, `leads to`, `drives`) without a causal/RCT design (`E148`); NEVER boost weak/partial evidence (`demonstrates`, `confirms`) or upgrade tentative `CLAIM_SUPPORT.csv` quotes (`E149`).
     - **Formal register:** Zero contractions (`don't` -> `do not`); consistent `US` or `UK` spelling matching `writing_profile.english_variant` (`E147`); avoid informal phrasal verbs, vague intensifiers (`very`, `really`, `huge`), stacked nominalizations, and non-person-first bias language.
     - **Bangla manuscripts (`manuscript_language=Bangla`):** Use standard colloquial প্রমিত চলিত throughout (mixing সাধু and চলিত গুরুচণ্ডালী blocks); impersonal style (`"বর্তমান গবেষণায় পর্যবেক্ষণ করা হয়েছে"`, never `"আমি দেখেছি"`); first-use English technical term in brackets; zero newspaper/literary idioms (`"বলার অপেক্ষা রাখে না"`, `"অকল্পনীয় সাফল্য"`) (`E150`).
5. Sync figure captions strictly from `ledgers/FIGURE_MANIFEST.csv` (`C120`) — NEVER type a second caption paragraph below the image:
   ```bash
   rosctl sync-captions
   ```
6. Bind numbers and claims immediately after drafting each section:
   ```bash
   rosctl provenance --apply                       # then run the ready `rosctl cite-number` lines it prints, after checking each
   rosctl cite-claim <citekey> "<exact words of the source>"   # one per cited claim; refuses words that are not in the source
   rosctl log-ai --tool "<tool>" --model "<model>" --purpose "drafting <section>" --output-ref manuscript/manuscript.md
   ```
7. Run the full writing verifier suite after EVERY section:
   ```bash
   rosctl check numbers
   rosctl check citations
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
   ```
   - **If any check blocks:** fix ONLY the cited `file:line` issues; never delete a check or pad text to hide a problem.
8. Export for submission (LaTeX-first whenever the journal accepts LaTeX; Word-only otherwise, `C76`, `C127`):
   - **LaTeX-first:** `rosctl template list`, `rosctl template fetch <id> --from <official_archive>`, `rosctl export-latex --compile`, `rosctl build-pack`.
   - **Word-only (or supervisor draft):** `rosctl export-docx --draft --with-sources` (supervisor copy) or `rosctl export-docx` (final), then `rosctl render`.
   - **If `pdflatex`/`latexmk` or `soffice` is not installed:** stop and report the exact missing tool message; never claim a compiled PDF passed (`C94`, `C127`).

## Worked Example: Section Check Loop

```bash
rosctl writing-profile check
rosctl sync-captions
rosctl provenance --apply
rosctl check academic-language
rosctl check captions
rosctl gate manuscript
```

## Common Mistakes (From Real Evidence)

- **Duplicate or thin figure captions (pilot `RC-01`, `RC-02`, `C120`):** Always edit `caption` in `ledgers/FIGURE_MANIFEST.csv` (include metric, units, `n`, panel letters `(a),(b)`, and symbol/error-bar key) and run `rosctl sync-captions`.
- **Single-author `"we"`, `"you"`, contractions, or US/UK mixing (`E145`–`E147`, `C130`):** Blocked with `file:line`; review warnings in `human_review` instead of letting an agent silently rewrite.
- **Wrong Holm bound (`p < 1/B` for `m >= 2`, pilot `RC-05`, `C122`):** Holm minimum for `m` hypotheses is `m / (B + 1)`.
- **Self-sabotaging AI text (`"written entirely by AI"`, `C117`) or workflow leaks (`"Stage 7"`, `"rosctl"`, `C111`):** Remove every line about AI help (only the researcher declares it, in `human_review`) and scrub internal workflow IDs (`C109`, `C119`).
- **Inventing a fake LaTeX `.cls` file (`C127`):** Always install the official publisher template archive via `rosctl template fetch`.

## Done When

- `rosctl gate manuscript` exits `0` with `0 blockers` (including `C120`, `C124`, `C130`, `C132`).
- For submission: `rosctl gate submission` passes all automated checks and waits only for the researcher's `rosctl approve submission`.
