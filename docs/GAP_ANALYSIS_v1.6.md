# Gap analysis v1.6: journal targeting, human-sounding prose, Word export (2026-11-28)

## 1. Short answer

- **Proven today:** every known rejection cause listed in section 3 except journal scope fit (a human
  judgement) now has at least one fail-closed machine check, and all 136 failure modes in the error matrix
  have a control. Each new check is tested, and each was mutation-tested (37/37 mutants killed).
- **Not proven:** a >90% chance that a paper is accepted by a Q1 journal. Coverage of failure causes is not
  the same as an outcome rate. That number can only come from the validation protocol in
  `GAP_ANALYSIS_v1.5.md` section 6 (3-5 independent studies, measured reviews and editorial outcomes).
  Claiming it earlier would be exactly the inflated score this framework blocks (C71).

## 2. What changed and why

| Gap (before v1.6) | Evidence | Fix | Control |
|---|---|---|---|
| The journal was chosen at S9, after the paper was written | S9 playbook "Format" step | Journal profile fixed at S2 from the saved guide | C67, C72 |
| Journal limits were never enforced (only a generic 300-word abstract warning) | `check_manuscript_structure` | Section order, word, keyword, highlight, reference and figure limits block at S7 | C73 |
| A remembered (fabricated) limit could pass | E72 | Each numeric limit must appear in the saved guide text | C72 |
| Chatbot residue and stock LLM prose were not detected | no check existed | Science-adapted humanizer patterns; dense stock phrasing blocks | C74 |
| A low-effort model could truncate ("omitted for brevity") | no check existed | Truncation markers block | C75 |
| No path from Markdown to a Word file for a supervisor or journal | S7 step 6 was advice only | `rosctl export-docx`, refused while S7 fails | C76 |
| AI authorship was declared but not owned | H21 covered analyses, not text | Owner confirms they revised every section | H28 |

## 3. Coverage of common rejection causes

The list is compiled from common editorial guidance and this repository's error matrix. It is not a survey
statistic.

| # | Rejection cause | Machine check (fail-closed) | Human gate |
|---|---|---|---|
| 1 | Out of the journal's scope | none (exemplar papers in C72 help) | H23 |
| 2 | Guidelines not followed (structure, length, format) | C72, C73 | H23 |
| 3 | Unclear or weak novelty | C67, C68 | H02 |
| 4 | Weak positioning against prior work | C67, C69 | H01, H05 |
| 5 | Flawed design or validation | protocol method rules, C68 | H06-H09 |
| 6 | Statistical errors, inconsistent p-values | check_stats, C68 | H08 |
| 7 | Overclaiming, causal language | language lint (E41, E48) | H16 |
| 8 | Generic or AI-sounding writing | C74 | H28, H15 |
| 9 | Fabricated or wrong references | C01, C07, C62 | H10 |
| 10 | Not reproducible | C25, C29, C33 | - |
| 11 | Reporting guideline incomplete | C70 | H26 |
| 12 | Missing statements (data, code, AI, ethics) | manuscript sections | H22 |
| 13 | Plagiarism or close paraphrase | C14 (tortured phrases) | H24 |
| 14 | Undisclosed AI use | C43 | H28 |
| 15 | Conclusions not supported by results | provenance, C71 | H21 |
| 16 | Poor figures | figure checks (dpi, colour-blind) | H12 |
| 17 | Incomplete or truncated sections | C75 | - |
| 18 | Abstract and results disagree | number provenance | H10 |

17 of 18 have a machine check; 1 (scope fit) is human only.

## 4. Stage ratings

| Stage | v1.5 | v1.6 | Reason |
|---|---|---|---|
| S7 writing quality | Medium | **Medium-high** | Journal style and limits enforced; generic LLM prose and truncation caught. Argument quality stays human |
| S9 submission | Medium | **Medium-high** | Format fixed at S2 and enforced at S7; Word export with the journal's CSL style |
| Others | unchanged | unchanged | |

## 5. Humanizer decision (blader/humanizer v4.0.0, MIT)

Analysed in full (one SKILL.md, 26 patterns, no code). **Adopted with changes, not installed as is.**

- Adopted: chatbot residue, knowledge-limit text, staged run-ups, stock words, empty contrasts, dash overuse.
- Rejected for science: replacing "associated with" (would turn correlation into causation), removing
  passive voice (standard in Methods), stripping hedges (calibrated uncertainty is required), removing en
  dashes (ranges), flagging "Table 2 compares" (papers describe their displays), flagging technical
  "robust" or "key".
- humanizer's own README says detectors still flag most of its output. v1.6 therefore promises no detector
  result. The honest route is specific text, owner revision (H28) and an accurate AI declaration.

## 6. Open gaps

| ID | Gap | Next step |
|---|---|---|
| G15 | Only one pilot; outcome confidence unmeasured | Validation protocol (v1.5 section 6); start with the owner's P1-P3 papers |
| G18 | Stock-phrase threshold (4 per 1,000 words) is a judgement, not calibrated | Measure on 20 published papers in the target field and 20 raw LLM drafts |
| G19 | Guide limits cannot be cross-checked when only a PDF is saved | Save a .txt/.html copy (warning shown) |
| G20 | Argument quality, scope fit and editorial taste are not machine-checkable | Independent review (C68, S8) and the owner |
| G11, G12, G13, G16 | carried over from v1.5 | unchanged |
