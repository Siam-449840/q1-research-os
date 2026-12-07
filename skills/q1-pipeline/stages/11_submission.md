# submission: Submission package (prepared by the agent, submitted by the owner)

## Steps

1. **Journal verification.** For the chosen journal, fill `submission/JOURNAL_CHECK.csv`: publisher,
   ISSN, quartile, `quartile_source` (e.g. SJR <year>, JCR <year>), `checked_date`, scope fit,
   APC / subscription route, AI-policy URL. Quartiles change yearly and differ by category: the owner
   must verify on scimagojr.com / JCR and set `owner_verified=yes`. Check "Think. Check. Submit." to
   avoid predatory journals.
2. **Format** to the journal profile fixed in protocol (re-check the guide for changes since then): the manuscript gate
   already enforced structure and limits. Build the Word file with `rosctl export-docx` (journal CSL style;
   the journal's Word template as `submission/reference.docx` if it offers one). Graphical abstract and
   LaTeX templates: K-Dense `venue-templates` if installed.
   **Render and look at every page (C94).** `rosctl render` turns `submission/out/manuscript.docx` into a PDF
   with LibreOffice. If LibreOffice is not installed it stops with BLOCKED: ask the owner to install it
   (`brew install --cask libreoffice`, about 700 MB) or to open the DOCX in Word, save it as PDF and run
   `rosctl render --pdf <file>`. It writes `submission/RENDER_REPORT.md` (a compliance matrix, one row per
   journal requirement, plus one row per page) and page previews in `submission/out/pages/`. Blank pages, ink at
   the page edge, `??`, broken Word references, raw `@citekeys`, `[Source:` tags, the DRAFT banner and
   placeholders flag a page. Fix the cause, re-export, re-render. The submission gate needs a report for the
   current manuscript and PDF that lists every page, with nothing flagged or failing. Look at the previews
   yourself too: the automatic checks cannot judge layout quality.
3. **Cover letter** (`submission/COVER_LETTER.md`): the problem, the contribution in 2–3 sentences, why
   this journal (cite 1–2 recent papers from it), confirmation of originality and no concurrent
   submission, data/code availability, AI-use declaration, suggested reviewers (only cited authors,
   no conflicts, the owner decides).
4. **Reproducibility archive:** code, lock file, processed data (if license allows), `README`,
   `CITATION.cff`, license; zipped and ready for Zenodo (the owner uploads and inserts the DOI).
5. **Preprint** (optional, owner decides; check journal policy first).
6. Tick `submission/SUBMISSION_CHECKLIST.md` only with evidence. Owner runs the institutional similarity
   check (Turnitin/iThenticate).
7. `rosctl gate submission`.
8. **Final report (C99).** Run `rosctl report`. It writes `submission/FINAL_REPORT.md`: what passed, what
   failed, what is unverified (gate warnings, open HYPOTHESIS/UNKNOWN gap-hunt items) and what only the owner
   can do (pending or outdated approvals, every checklist override, submitting). It also runs the final audit
   (methodology, statistics, ethics, originality, reviewer) that `rosctl export-docx` needs for the final Word
   file. Show the owner the Failed and Unverified lists; never shorten them.

## Separated package (C118)

The journal receives separate files, never one combined document: `manuscript/manuscript.md` (main manuscript only),
`manuscript/supplementary_material.md` (compact supplementary tables and figures; tables over 60 rows and per-run
data go to the replication archive), `manuscript/figures/` (one vector PDF/SVG and one high-resolution PNG/TIFF per
figure), and the pack: `submission/TITLE_PAGE.md`, `HIGHLIGHTS.md`, graphical abstract, `COVER_LETTER.md`,
`REPORTING_CHECKLIST.md` and `HUMAN_SUBMISSION_PLAYBOOK.md`. A combined preview is named `INTERNAL_...` and is never
uploaded. Fill in `submission/HUMAN_SUBMISSION_PLAYBOOK.md` with anything specific to this journal: it is the A-to-Z
list the owner follows after this stage.

## Human gate

**HARD STOP.** The Stage 10 output is a verified candidate, not the final paper. The owner works through `HUMAN_SUBMISSION_PLAYBOOK.md` (rewrite in their own voice, similarity check, Zenodo DOI, portal metadata), runs `rosctl approve submission`, and **submits personally**. The agent never
submits, never creates journal accounts, never emails editors.

## v1.2 requirements (enforced)

Save the current guide for authors of the target journal as `submission/GUIDE_FOR_AUTHORS.(pdf|html|txt)` or
as pages under `submission/guide/` [E72]. At `rosctl approve submission` the owner confirms H22-H26 (administrative statements true, journal facts
verified, similarity check, no confidential material sent to forbidden AI services, checker outputs reviewed).

## v1.6 (human gate)

At `rosctl approve submission` the owner also confirms H28: they revised every section in their own words, can
explain every sentence and number without the AI, and the generative-AI declaration is accurate.
