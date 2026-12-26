# Human submission playbook (Stage 10 -> journal)

The OS stops here. Everything below is done by you, the author, in this order. The files in this project are a
verified candidate, not the final paper: you read, edit and submit them yourself. The OS never submits.

## A. Read the separated package

- [ ] `manuscript/manuscript.md` (main manuscript) - the article only.
- [ ] `manuscript/supplementary_material.md` - compact supplementary tables and figures; bulk per-run tables are in the
      replication archive, not here.
- [ ] `manuscript/figures/` - one vector file (PDF/SVG) and one high-resolution PNG/TIFF per figure; Figure 1 is the
      study flowchart, placed right before Methods.
- [ ] `submission/TITLE_PAGE.md`, `HIGHLIGHTS.md`, graphical abstract, `COVER_LETTER.md`, `REPORTING_CHECKLIST.md`.
- [ ] `submission/out/` - the Word files to upload. A file named `INTERNAL_...` is a combined preview: never upload it.

## B. Make it yours (human revision gate)

- [ ] Revise every section in your own words and voice. You must be able to explain every sentence and number
      without the AI (you confirm this at `rosctl approve submission`, item H28).
- [ ] After each edit, run `rosctl gate manuscript` (Studio: Checks -> Check this stage). Fix what it reports.
- [ ] Keep the scope words the same in the Abstract, Highlights, graphical abstract and cover letter.
- [ ] Before you sign off in human_review, write the AI declaration yourself, true to what was really used, and check it
      against the journal's own policy. `rosctl declare-ai` shows the journal's words, the place and the log; it writes nothing.

## C. Checks only you can run

- [ ] Similarity check (Turnitin / iThenticate through your institution).
- [ ] Journal facts: scope, quartile, APC, AI policy, word limits, from the journal's current guide for authors.
- [ ] Co-authors (if any) have read and approved the final version.

## D. Replication archive

- [ ] Reserve a DOI on Zenodo (New upload -> Reserve DOI), put it in Data and Code Availability, rebuild the Word
      files, then upload the archive ZIP and publish it when the journal's policy allows.

## E. Submit

- [ ] Run `rosctl approve submission` (Studio: Approvals -> secure window) and answer each item truthfully.
- [ ] In the journal portal: enter the title, abstract, keywords, authors, ORCID, funding and declarations exactly
      as in the files; upload each file under its own type (manuscript, supplement, figures, cover letter,
      highlights, graphical abstract).
- [ ] Download the portal's PDF proof and read every page before you press Submit.

## F. After submission (Stage 11)

When the decision arrives, open Stage 11 (revision): put each reviewer comment in `review/RESPONSE_TO_REVIEWERS.md`
as `**Comment**` / `**Response**`, re-run only the analyses a comment needs through `rosctl run`, and keep tracked
changes. Stage 11 is separate: it never changes the approved Stage 10 record.
