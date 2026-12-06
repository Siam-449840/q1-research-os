---
name: q1-write
description: Write and revise the manuscript for ONE target journal - its sections, limits, abstract format, reference style and tone taken from submission/JOURNAL_PROFILE.md and its exemplar papers - with every claim bound to evidence, then a science-aware pass that removes generic LLM prose, then the Word export for the supervisor or the journal. Use in manuscript, when the user says "write the paper", "write the discussion", "make it read like a person wrote it", "humanize", "format for <journal>", "export to Word/docx", or when `rosctl check style` or `rosctl check journal` fails.
---

# Journal-targeted writing

The constitution (`AGENTS.md` / `CLAUDE.md` / `GEMINI.md`) overrides this skill. The manuscript playbook
(`q1-pipeline/stages/08_manuscript.md`) defines the evidence rules; this skill defines how to write well
within them.

## 1. Before the first sentence

Read in full (not skimmed):

1. `submission/JOURNAL_PROFILE.md`: section names and order, word limits, abstract format, keywords,
   highlights, reference style, house style. These are the journal's rules, copied from its guide in protocol.
2. The exemplar papers listed in the profile (saved under `submission/exemplars/` with
   `rosctl journal save <url> --to exemplar --name <paper>`; full text in `literature/text/` if also cited). Write down in the profile's "Structure and tone" section how they
   state the gap, report results and place limitations. Model the manuscript on them, not on a generic
   template.
3. `literature/NOVELTY_VERDICT.md`, `protocol/PROTOCOL.md`, `ledgers/PROTOCOL_EXECUTION.csv`, the results
   files and `ledgers/FIGURE_MANIFEST.csv`.
4. Optional but the strongest humanising input: `VOICE_SAMPLE.md` in the project root, 500+ words the owner
   wrote themselves (a thesis chapter or report). Match its sentence length, word choice and transitions.
   Keep it out of `manuscript/`: it is not part of the paper.

## 2. Section loop (repeat for every section, in the manuscript writing order)

1. **Plan:** list the section's claims as bullets, each with its source: `[Source: results/...]`,
   `[@citekey]` or the protocol line. A claim without a source is deleted, not softened.
2. **Draft** at most about 800 words, using the journal's heading text exactly as in `Section order`.
3. **Bind:** `rosctl provenance --apply`, add CLAIM_SUPPORT rows, then run
   `rosctl check numbers`, `check citations`, `check stats`, `check language`, `check style`, `check journal`.
4. **Revise** with section 4 below, then re-run the checks. Never finish a section with open blockers.
5. **Embed figures** where the text first cites them: `![Fig. 2. <caption that states the finding>](figures/<file>)`.
   The Word export shows only embedded figures.

## 3. Applying the journal profile

| Profile field | How to apply it |
|---|---|
| Section order | Use these headings, in this order, at `##` level; put Limitations where the exemplars put it |
| Main text / abstract word limit | Stay under the limit; under half the main-text limit usually means missing depth (warning) |
| Abstract format | Structured: one labelled sentence group per label, labels exactly as listed |
| Keywords | On a `**Keywords:**` line, `;`-separated, not repeating title words |
| Highlights | `submission/HIGHLIGHTS.md`, one finding per bullet, within the character limit |
| Reference style | Keep `[@citekey]` in Markdown; the export renders the journal's style from the CSL name |
| Max references / display items | Cut the weakest, never merge figures to dodge the count |
| House style | Spelling, tense (past for what was done, present for established facts), SI units, statements |

## 4. Revision pass: remove generic LLM prose, keep scientific conventions

Adapted for science from humanizer (MIT, see `THIRD_PARTY_NOTICES.md`). Read the section once, mark the
patterns below, then rewrite whole sentences around their specific claim. Do not patch words one by one.

**Remove (the manuscript gate blocks these):**

- Chatbot residue: "Certainly!", "I hope this helps", "Here is the revised ...", "As an AI ...".
- Knowledge-limit text: "as of my last training update", "while specific details are limited".
- Truncation: "omitted for brevity", "the rest remains unchanged", "similarly for the other models", a line
  that is only "..." (C75). Write the content in full.
- Staged run-ups: "Let's dive into", "Here's the thing".
- Stock LLM phrasing at density (>= 4 per 1,000 words): delve, tapestry, testament to, showcase, pivotal,
  intricate, meticulous, underscore, plays a crucial role, sheds light on, paves the way, opens new avenues,
  it is worth noting that. Each hit is listed as a warning; replace it with the specific claim.

**Rewrite when you see them (reviewers notice):**

- "Not just X, but Y" contrasts that answer no one: state Y.
- One-line closers that repeat the paragraph ("This highlights the importance of validation."): cut, or
  replace with the consequence the reader does not yet know.
- Inflated significance ("a pivotal moment for food security"): keep the fact, drop the significance.
- Forced triads: keep three items only when there are three.
- Em dashes as universal connectors: use a comma, colon, parentheses or a full stop.
- Unnamed authority ("experts argue"): name and cite the source, or cut the claim.
- Bold labels on every list item; Title Case headings unless the journal uses them.

**Keep (humanizer would change these; science needs them):**

- "associated with" / "correlated with" for non-causal designs. Replacing them with causal verbs is a
  reporting error (E48), not a style fix.
- Passive voice where the actor is irrelevant (Methods); active voice where it is clearer.
- Hedges matched to the evidence ("suggest", "is consistent with"). Remove only stacked hedges that report
  no real uncertainty.
- Technical terms: robust (standard errors, regression), significant (statistical only), key (covariate),
  en dashes in ranges (2001–2020), minus signs, units.
- "Table 2 compares ..." and "Fig. 3 shows ...": papers describe their own displays.
- Signposting the journal expects (structured abstract labels, "In this study we ...").

## 5. Human authorship and AI disclosure (be honest with the owner)

- No tool reliably makes text pass AI detectors, and detectors misclassify human writing too; humanizer's
  own README says detectors still flag most of its output. Do not promise "undetectable" text.
- Major publishers' policies (Elsevier, Springer Nature, Wiley, Taylor & Francis, as of 2024-2025) allow
  AI-assisted writing when it is declared; AI cannot be an author; the authors are responsible for every
  sentence. Check the target journal's current AI policy (H23); it can be stricter. Undisclosed use and
  fabricated content are what get papers rejected or retracted.
- Therefore the goal is: specific, evidence-bound text in the journal's style, revised by the owner, and an
  accurate AI declaration (`ledgers/AI_USAGE_LOG.csv` → the Generative AI section). At submission the owner confirms
  H28: they revised every section in their own words and can explain every sentence and number without the AI.
- Ask the owner to rewrite at least the Introduction's gap paragraph and the Discussion's interpretation in
  their own words. These parts carry the argument, and reviewers judge expertise from them.

## 6. Effort contract

Follow constitution section 7. In short: read whole files, write whole sections, never trade completeness
for length, run the checks after every chunk, and paste the gate output instead of claiming success.

## 7. Word export

- Supervisor copy: `rosctl export-docx --draft --with-sources` (marked DRAFT; evidence bindings visible).
- Final copy: `rosctl export-docx` writes a marked `submission/out/manuscript_DRAFT.docx` if the manuscript gate
  or `final_audit` (Stage 9 review, C99) has not passed; once both pass, it writes `submission/out/manuscript.docx`.
- Journal formatting: references use `submission/style.csl` (downloaded automatically from the CSL repository
  when the profile says `Reference style: ... (CSL: <name>)`); page styles use `submission/reference.docx`
  if the journal provides a Word template (open it, save it as reference.docx).
- Check the .docx yourself: figures present, citations rendered, no `@citekey` or `[Source:` left (final
  copy), headings in the journal's order.
