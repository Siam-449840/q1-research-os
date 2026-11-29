# protocol: Protocol and pre-registration freeze

Before anything else: `rosctl proposal status` must report a valid approval. The protocol gate blocks while PROPOSAL.md (or proposal/SUGGESTIONS.csv) differs by even one byte from what the owner approved with `rosctl approve proposal` [C101].

**Goal:** fix the confirmatory analysis BEFORE seeing results, so findings cannot be p-hacked or
HARKed (hypothesising after results are known). Reviewers trust pre-specified analyses.

## Steps

1. Draft `protocol/PROTOCOL.md` from `PROPOSAL.md` + the literature verdict. Fill every section of the template.
2. For each hypothesis write the full chain: statement → rival explanation → discriminating prediction →
   measurement → **Decision rule** → smallest effect size of interest. Label each analysis
   **confirmatory** or **exploratory**.
3. Validation design must respect the dependence structure (`.ros/domain/PITFALLS.md`): spatial,
   temporal, grouped or hierarchical data never get plain random K-fold for the headline result.
4. Specify: baselines and their tuning budget (equal effort), metrics, uncertainty method, multiplicity
   control, robustness/ablation list, missing-data rules, stopping rules for tuning, seeds.
5. Power / precision: if feasible, estimate whether the sample can detect the smallest effect of
   interest (simulation or analytic). If not feasible, say so and explain.
6. Pick the reporting guideline now (domain pack `REPORTING.md`) and make sure the protocol collects
   everything it requires.
7. Optional but strong: if the K-Dense `hypothesis-generation` skill is installed, run its
   `generate_preregistration_scaffold.py` / `validate_hypothesis_schema.py` / `check_falsification_controls.py`
   and fix what they report.
8. `git add protocol/PROTOCOL.md && git commit -m "protocol: draft for freeze"`, then `rosctl gate protocol`.

## Human gate

Stop. Explain the protocol to the owner in plain language: what will be tested, how, what counts as
support, and what is exploratory. The owner runs `rosctl approve protocol`. This records the SHA-256 of
everything above `## Deviations`; any later change there fails every subsequent gate.

## After the freeze

Changes go only into `## Deviations` as `YYYY-MM-DD | what | why | impact`, and every deviation is
reported in the manuscript's Methods.

Label every pre-registered analysis `A1`, `A2`, ... in the protocol (the protocol gate blocks an unfrozen protocol
without labels). After running them, give each a row in `ledgers/PROTOCOL_EXECUTION.csv`: `done` with the
results file and exact locator, or `deviation` explained under `## Deviations`. `rosctl check execution` (C59).

## v1.2 method requirements (enforced)

`rosctl` scans the protocol and blocks when a method is named without its safeguard: ANOVA without the
sum-of-squares type [E116] or assumption checks [E40]; post-hoc tests without error-rate control [E42,E43];
mixed models without stated fixed and random effects [E117]; log transforms without back-transformation and
zero handling [E118]; spatial/temporal/repeated data without a dependence strategy [E119]; block or factorial
designs without the experimental unit [E24,E25] and an interaction plan [E45]; power analysis without the
effect size and its source [E26]; Likert data without ordinal handling [E121]; human participants without
ethics/consent [E124]; causal questions without identification [E23,E27]; ML without seeds, repeated runs,
nested tuning, baselines and imbalance-aware metrics [E53-E57]; public benchmarks without a contamination
statement [E109]; genomics without pinned genome/annotation versions [E114]; repository mining without
bot/fork/duplicate filters [E123]. At `rosctl approve protocol` the owner confirms H06-H09.

## v1.5 requirement (enforced)

Before the human gate, get `review/PRE_REVIEW_protocol.md` from an independent reviewer (C68): design versus
question, validation versus dependence structure, baseline strength and tuning parity, confounders, the
A# analysis list and the decision rules. `Verdict: proceed` is required; fix and re-review otherwise.

## v1.6 requirement (enforced): fix the journal before writing

The manuscript is written for the primary target journal named in PROPOSAL.md (C67). Before the protocol gate:

1. Run `rosctl journal discover "<exact journal name>"` (C107): ISSN, publisher and homepage from OpenAlex, and
   recent open-access exemplars of the article type in `submission/EXEMPLARS.csv` (`--type review` for a review).
   Then save the journal's current guide. It is often several pages (author guidelines, editorial policies, AI
   policy, artwork); save each from the journal's own site with
   `rosctl journal save <url> --to guide --name <page>` into `submission/guide/`. A single
   `submission/GUIDE_FOR_AUTHORS.txt` or `.html` still works. A PDF is accepted, but its rules can be checked only
   through a text copy (`journal save` makes one with pdftotext). If the site blocks automated download, ask the
   owner to save the page from their own browser into `submission/guide/`. Save >= 2 exemplar articles too:
   `rosctl journal save <oa_url> --to exemplar --name <name>`.
2. Fill `submission/JOURNAL_PROFILE.md` from that guide (C72): word limits, abstract format, section order,
   reference style and CSL name, reference and display-item limits, keywords, highlights, figure widths in mm
   and the minimum figure font size in pt (the figures gate measures every figure against them), >= 2 exemplar
   papers (recent articles in the journal, by DOI) and a house-style summary. Every numeric limit must appear
   in the saved guide text, so a remembered limit fails the gate.
3. Read the exemplar papers in full and record their structure and tone in the profile.
4. Fill `submission/REQUIREMENTS.csv` (C105): one row per element of `core/SUBMISSION_ELEMENTS.csv` (35 elements,
   a seed checklist), with columns `rule_id,element,status,source,quote,evidence,checked_by`.
   - `required`, `optional`, `prohibited`: `source` is the saved guide page and `quote` is >= 3 words copied from it
     verbatim. Exemplars show practice, not rules, so they are never a source.
   - `not-applicable`: quote the guide where it excludes the element, or set `evidence` to
     `absent_in_guide_and_exemplars`. The gate then checks that no guide page and no saved exemplar names the
     element as a heading, a `Term:` label or a policy phrase ("... are required", "provide ..."). If one does,
     the element is not absent: record what the guide says.
   - Declarations the journal requires (author contributions with the 14 CRediT role names, AI disclosure, data
     and code availability, competing interests, funding, ethics) become manuscript sections; the manuscript gate
     checks them (C108).
