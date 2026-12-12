# Stage 11 (`submission`): LaTeX-First / Word Submission Pack, Render Audit & Human Handoff

## Goal
Assemble a verified, journal-compliant submission package — **LaTeX-first** whenever the target journal accepts LaTeX (using an official SHA-256-verified publisher template and Aries Editorial Manager 2025 compliance, `C127`), or polished **Word-only** (`submission/out/manuscript.docx`, `C76`, `C94`) — verify every page and final audit dimension (`C99`, `C115`, `C118`, `C124`, `C130`, `C132`), and hand off to the researcher to submit personally (the OS NEVER submits).

## Step-by-Step Procedure (One Action Per Step)

1. Generate and verify the stage reading manifest (`C128`):
   ```bash
   rosctl context submission
   # Read every manifest file, write notes/ctx_submission.md with L<n> + verbatim quotes
   rosctl context submission --save-from notes/ctx_submission.md
   rosctl context submission --check
   ```
   - **If `rosctl context submission --check` fails:** stop and fix the summary first.
2. Confirm the manuscript frozen at `human_review` has not been altered (`C126`):
   ```bash
   rosctl check human-review-lock
   ```
3. Complete the journal verification and administrative files (`C50`, `C51`, `C115`, `C118`):
   - `submission/JOURNAL_CHECK.csv` with exact header:
     `journal,publisher,issn,quartile,quartile_source,checked_date,scope_fit,apc_or_route,ai_policy_url,owner_verified`
     (Requires `owner_verified=yes`, real `quartile_source`, `checked_date`, and verifiable `https://` `ai_policy_url`.)
   - `submission/COVER_LETTER.md` (>= 150 words; scope qualifiers must match Abstract/Highlights, `C115`).
   - `submission/SUBMISSION_CHECKLIST.md` (>= 20 words, zero unchecked `- [ ]` boxes).
   - Confirm no leading-underscore draft `manuscript/_*.md` remains (`C66`) and no `[Source: ...]` tag leaks into submission files (`C124`).
4. Build the submission manuscript in the journal's required format (`C127`, `C76`):
   - **If the journal accepts LaTeX (default when accepted — check `submission/REQUIREMENTS.csv`):**
     ```bash
     rosctl template list
     rosctl template fetch <template_id> --from <official_archive_path>
     rosctl template verify
     rosctl export-latex --compile
     rosctl build-pack
     ```
     - `rosctl build-pack` compiles the packed files alone in an empty folder. Any other `.zip` with a `.tex` under
       `submission/out/` (an Overleaf zip you built yourself) is unpacked, checked for subfolders and compiled the same
       way by `rosctl check latex-submission` (`C127`). Never keep such a zip elsewhere: nothing checks it there.
     - A clean build here is NOT proof of a clean build on Overleaf or at the journal: their LaTeX version differs. Ask the
       researcher to upload the exact files to Overleaf and paste its log. If it shows a warning you do not see here,
       reproduce the warning first, then fix it, then re-test; never send a guess as a fix.
     - Render every page (`rosctl render`) and look at each one: tables split across pages or with crushed columns, a last
       page with one reference, figures before their first mention. No log reports these. Tell the researcher which font is used.
     - **If `latexmk`/`pdflatex` is not installed or compile reports errors/undefined refs:** STOP and report exact log errors; never invent a `.cls` file or hide compile errors (`C127`).
   - **For Word-only journals (or supplemental DOCX render audit):**
     - Place any journal Word template at `submission/reference.docx`.
     - Run `rosctl export-docx` (builds `submission/out/manuscript.docx`) and `rosctl render` (or `rosctl render --pdf <word_saved.pdf>` if LibreOffice is absent), which writes `submission/RENDER_REPORT.md` and page previews in `submission/out/pages/` (`C76`, `C94`).
     - **If LibreOffice or `poppler` (`pdftoppm`/`pdftotext`) is missing:** stop and report the exact install hint; never fake `submission/RENDER_REPORT.md`.
5. Run the complete submission audit and generate `submission/FINAL_REPORT.md` (`C99`, `C136`, `C137`):
   ```bash
   rosctl check latex-submission
   rosctl check blind-review
   rosctl check stats-math
   rosctl check ref-completeness
   rosctl check academic-language
   rosctl check output-hygiene
   rosctl check scope-creep
   rosctl report
   rosctl gate submission
   rosctl packet submission
   ```
   - **If `rosctl report` or `rosctl gate submission` fails:** fix every reported blocker and re-run.
6. STOP and hand `review/PACKET_submission.md`, `submission/FINAL_REPORT.md`, and `submission/out/pack/HUMAN_SUBMISSION_PLAYBOOK.md` to the researcher for `rosctl approve submission` (`H22`–`H26`, `H28`). **The researcher uploads and submits the manuscript personally in their own browser.**

## Worked Example

```bash
rosctl template fetch elsarticle --from ~/Downloads/elsarticle.zip
rosctl export-latex --compile
rosctl build-pack
rosctl export-docx
rosctl render
rosctl report
rosctl gate submission
rosctl packet submission
```

## Common Mistakes (From Real Evidence)

- **Shipping DOCX to a LaTeX-accepting journal or fabricating a look-alike `.cls` (`C127`):** Always verify official template SHA-256 in `submission/TEMPLATE_SOURCE.csv` via `rosctl template fetch`.
- **Subdirectory paths or `\write18` in Aries EM 2025 LaTeX uploads (`C127`):** `rosctl build-pack` enforces flat filenames, single `.bib`, `booktabs`, and zero shell-escape.
- **Dangling `[Source: ...]` tags or empty rendered `## References` (pilot `RC-11`, `C124`):** Blocked by `check_reference_completeness`.
- **Scope drift between Abstract, Highlights, and Cover Letter (`C115`):** Keep qualifiers (`irrigated`/`rainfed`, `in-sample`/`out-of-sample`, etc.) identical across all submission texts.

- **Calling a package ready after a check that looked at nothing (`C127`):** on a real project the format was "unspecified",
  the check passed in silence, and a zip with a `figures/` subfolder was handed over. Read what a PASS covered.

## Done When

- `rosctl check latex-submission`, `rosctl check academic-language`, `rosctl check output-hygiene`, and `rosctl report` exit `0`.
- `rosctl packet submission` reports `gate PASS (0 blockers)`.
- Researcher runs `rosctl approve submission` and `rosctl gate submission` prints `submission PASSED`.
