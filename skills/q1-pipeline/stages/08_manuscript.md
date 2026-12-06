# manuscript: Evidence-bound manuscript

**Goal:** a complete, journal-formatted draft in which every number is provenanced, every citation is
verified and supports its sentence, and the contribution is unmistakable.

## Writing order (do not change)

Methods → Results → Discussion (incl. Limitations) → Introduction → Conclusion → Abstract → Title →
Keywords / Highlights → statements (data, code, AI use, CRediT, competing interests, funding).

## Section recipes

- **Methods:** enough detail to replicate: data (IDs, versions, access dates), preprocessing, models,
  hyperparameter search, validation design, metrics, statistics as specified in the frozen protocol, software versions
  (in `code spans`), seeds, hardware, and a "Deviations from protocol" paragraph. The Deviations paragraph must match
  `ledgers/PROTOCOL_EXECUTION.csv`; the manuscript gate blocks "no deviations" while any analysis is a deviation or unexecuted. Cite the reporting
  guideline you followed.
- **Results:** one subsection per RQ. First sentence answers the RQ. Then numbers with uncertainty and
  figure/table references. No interpretation beyond the numbers. Exploratory results clearly labelled.
- **Discussion:** principal findings → comparison with the closest work (agree / disagree and why) →
  mechanisms → implications bounded by the evidence → limitations (construct, internal, external,
  conclusion validity, with the likely direction of bias) → future work.
- **Introduction:** stakes (quantified, cited) → what is known → the evidenced gap (from
  NOVELTY_VERDICT) → contributions as 2–4 bullets → roadmap. Keep it to 4–6 paragraphs.
- **Abstract:** context, aim, data, method, 2–3 key numbers with uncertainty, meaning. Within limit.
- **Title:** specific; includes the main variable, approach and setting; no hype.

## Mechanics

After editing text, run `rosctl provenance --apply`: it re-points ledger rows whose line moved (C60).

1. Draft ≤ 800 words at a time in `manuscript/manuscript.md` (or one file per section; files starting
   with `_` are ignored by checks and must be merged or removed before submission).
2. While drafting, bind sources: `[@citekey]` or `[Source: results/<file>]`. Copy numbers from results
   files, never from memory. Never cite as (Author, Year), `\cite{}` or [1]: those bypass verification (C62).
   Inequalities are numbers too: bind `p < .001` with `rosctl cite-number "<.001" <file> <locator> --at <manuscript.md:line>`
   (the cell must satisfy it). Never put a bare result inside a code span (C61).
3. After each chunk:
   - add rows to `ledgers/NUMBER_PROVENANCE.csv` (`number_id, value, manuscript_location,
     results_file, locator, script`), value written exactly as in the text (e.g. `0.82`, `12.5%`).
     The **locator is mandatory** and must point at exactly one place: `model=rf:rmse` (CSV row whose
     `model` is `rf`, column `rmse`), `rmse` (CSV with one data row), `$.h1.ci.0` (JSON path), or
     `line:12` (text file). The text value must be a correct rounding of that exact cell;
   - add rows to `ledgers/CLAIM_SUPPORT.csv` for each citation (`evidence_location`, short
     `evidence_quote`, `support_level` = `supports | partially_supports | contrasts`);
   - run `rosctl check numbers`, `rosctl check citations` and `rosctl check stats`; fix everything.
     Report test results in APA style (`t(23) = 2.45, p = .021`, `F(2, 57) = 4.10, p = .022`,
     `χ2(1) = 3.84, p = .050`) so `check stats` can recompute each p-value from the statistic and
     degrees of freedom; a DECISION ERROR means the reported significance is wrong.
4. Language and journal style: follow the `q1-write` skill. It covers the journal profile, the exemplar
   papers, and a science-aware pass that removes generic LLM prose while keeping scientific conventions
   ("associated with", passive Methods, calibrated hedges). Run `rosctl check style` and `rosctl check journal`.
5. Fill the domain reporting checklist (`.ros/domain/REPORTING.md`) in `submission/REPORTING_CHECKLIST.md`
   (C70; attached as a supplement).
6. Embed every figure where the text first cites it: `![Fig. 1. <self-contained caption>](figures/<file>)`.
   C93 blocks a figure that is not embedded, a caption under 8 words, an embedded file that does not exist, a
   pipe table without a `Table: <caption>` line directly above or below it, and a display equation (`$$...$$`)
   with unpaired `$$`, unbalanced braces, or unmatched `\left`/`\right` or `\begin`/`\end`.
   `rosctl export-docx --draft --with-sources` builds a marked review copy for the supervisor at any time;
   `rosctl export-docx` builds the clean final `submission/out/manuscript.docx` once the manuscript gate AND
   `final_audit` (Stage 9 review) pass (C76, C99).
7. `rosctl gate manuscript`.

## Failure modes

- Rounding a number differently in abstract and results.
- "Previous studies have shown [@a; @b; @c]" where only one actually shows it.
- Discussion that only restates results.
- Limitations that are generic ("more data is needed").

## v1.2 requirements (enforced)

- Language lint blocks: consensus claims with fewer than 3 citations [E12]; unhedged first-study claims
  [E17]; "proves", non-significance read as no effect, highly/marginally significant [E41,E60]; a plus-minus
  sign without SD/SE/CI [E44]; five or more decimals [E113]; tortured phrases [E71]; hype words [E20]. Causal
  verbs are listed for reviewers [E48].
- Every protocol hypothesis appears in the manuscript [E60,E80]; Limitations has >= 120 words [E61].

## v3.1 reader rules (enforced, from the p2 pilot)

Write for a reader who never saw the protocol. `rosctl check readability` and `rosctl check figure-text` enforce:

- **No internal IDs in the main text** (A1, S01, NC1, PC-INSTALL, Deviation 21, `not_ok_asis`): 3 or more per
  1,000 words blocks [C109]. Use plain names ("the parameter-perturbation control"). The supplement may keep codes,
  with one name-to-code key table.
- **"Pre-registered" only with a registry entry** (OSF, AsPredicted, ClinicalTrials.gov ...). A protocol frozen in
  the project is "specified and frozen before the confirmatory runs" [C110].
- **No workflow words**: "by owner", "the agent", "Stage 9", rosctl, `[OWNER: ...]`. "After the second review"
  reads as earlier peer review: write "after internal review" [C111].
- **Concise without losing information** (no word cap): one idea per paragraph, however long it needs to be; never
  drop a fact, number, method or action to save words; never say the same thing twice (a repeated sentence warns,
  C114); captions of 80 words or fewer; about 8,000 words of main text when the journal states no limit. Methods give
  a short protocol-deviation summary; the full deviation table goes to the supplement or the archive [C112].
- **Codes are defined or keyed**: a code left in the main text (A1, S01, Deviation 3) is defined at first use
  ("the pinned-input scenario (S01)") or listed in a name-to-code table in the supplement [C119].
- **Study flowchart before Methods**: fill `manuscript/flowchart.json` (inputs, design and controls, analysis,
  verification, outputs; 2-5 short labels each), run `rosctl flowchart`, and put the figure right before the Methods
  heading [C116].
- **Scope words agree** across Abstract, Highlights, graphical abstract and cover letter (irrigated vs rainfed,
  pinned vs default inputs, ...; add your own pairs in `submission/SCOPE_TERMS.txt`) [C115].
- **AI declaration**: `rosctl declare-ai` drafts it from the AI usage log for the journal's publisher. Never write
  that the AI wrote or drafted the paper: the author conceived, directed, verified and revised it [C117].
- **Figures follow the same rules**: the text drawn in each figure PDF and the graphical abstract is scanned [C113].

- Performance numbers traced only to training data block [E47]; participant quotes must occur verbatim in
  `data/raw` transcripts [E122].
- Log every AI-assisted step in `ledgers/AI_USAGE_LOG.csv` (tool, model, version, date, purpose, prompt and
  output refs) and name each tool in the generative-AI declaration [E75,E108].

## Fast path (v1.3)

After each drafting chunk run `rosctl provenance`: it lists every unprovenanced number with its candidate
results cells. `rosctl provenance --apply` writes rows only for unique matches with >= 3 significant digits
whose producing script is known from the output manifest; decide the `CHOOSE` items yourself and treat
`MISSING` items as errors in the text. Log AI assistance with `rosctl log-ai`.

## v1.5 requirements (enforced)

- Complete `submission/REPORTING_CHECKLIST.md` (C70): name the guideline from `.ros/domain/REPORTING.md`
  and give one row per item with the section, figure or table that answers it (>= 8 rows, no empty or n/a
  locations).
- Overlapping closest works must be cited from full text (C69); see literature.

## v1.6 requirements (enforced)

- Journal conformance (C73): headings follow the profile's `Section order`; main text, abstract, keywords,
  highlights (`submission/HIGHLIGHTS.md`), references and figures + tables stay within the journal's limits;
  a structured abstract has every label.
- Style (C74): chatbot residue, model knowledge-limit text and staged run-ups block; stock LLM phrasing
  blocks at >= 4 per 1,000 words (each hit is listed). Quotations are exempt.
- Completeness (C75): "omitted for brevity", "rest unchanged", "similarly for the other ...", "continued in
  the next response" and ellipsis-only lines block.
