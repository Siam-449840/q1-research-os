# Research Proposal: <working title>

<!--
HOW TO USE THIS FILE
- This is the ONLY document the AI agent treats as your intent. Everything it does traces back here.
- Replace every <angle-bracket placeholder>. Delete these HTML comments if you like (they are ignored).
- Be concrete: numbers, names, URLs, decision rules. Vague input produces generic output.
- Check readiness at any time:  rosctl lint-proposal
- Full guidance and a worked example: docs/PROPOSAL_GUIDE.md and examples/
-->

## 0. Metadata

- **Working title:** <specific, contains the main variable, method and setting>
- **Discipline / subfield:** <e.g. Agriculture / Remote sensing of crop yield>
- **Domain pack:** <agriculture | software-engineering | _template | your-pack>
- **Research type:** <computational / secondary-data / modelling / meta-analysis / ...>
- **Proposal track:** <A | B>
- **Method source:** <agent | own>
- **Data source:** <public | own | both>
  <!-- Proposal track: the one chosen at `rosctl init --track` (`rosctl track show`). A = you have no proposal yet: you
  fill proposal/BRIEF.md, the literature stage runs first and the agent then drafts this file; every citation in its
  gap section is a [@citekey] with a verbatim quote. Track B = this is your proposal: an independent second
  literature review writes proposal/SUGGESTION_REPORT_rN.md and proposal/SUGGESTIONS.csv, you decide every BLOCKER
  and MAJOR row, and `rosctl approve proposal` binds this file's SHA-256 before protocol can start.
  Method source own = you already have a method: write it in protocol/OWNER_METHOD.md (>= 150 words). The agent
  implements it as written and may not change it; an edit makes your approvals stale until you approve again.
  Data source own = data you collected or hold under restriction: no URL needed, but say how it is collected, who owns
  it and the terms of use; the data stage uses `rosctl add-data`. both = your data plus public datasets. -->
- **Target journals (ranked):**
  1. <Journal A>: <why it fits: 1 line>
  2. <Journal B>: <why it fits>
  3. <Journal C>: <why it fits>
- **Primary target journal:** <Journal A>; guide for authors: <official https URL of its guide for authors>
  <!-- The agent writes for THIS journal: in protocol it downloads the guide to submission/GUIDE_FOR_AUTHORS.* and fills
  submission/JOURNAL_PROFILE.md (word limits, section order, abstract format, keywords, highlights, reference style,
  2+ exemplar papers). Changing the journal later is your decision and re-runs the manuscript checks. -->
- **Article type and limits:** <e.g. Research article, ≤ 8,000 words, abstract ≤ 250 words>
- **Owner(s):** <name(s), role>
- **Communication language (agent → owner):** <e.g. English | বাংলা>
- **Deadline / time budget:** <e.g. 10 weeks, 15 h/week>

### Writing Profile

<!-- Required before proposal approval (saved in .ros/state.json as `writing_profile`; human-only edit after approval).
Language defaults to English unless the target journal requires Bangla or another language.
Before writing starts, read the target journal's official author guide and quote each language rule below (or write "not specified in guide"). -->
- **Author count:** <single (1) | multiple (N)>
- **Manuscript language:** <English | Bangla | other journal-specified>
- **English variant:** <US | UK | not applicable>
- **Discipline style:** <STEM (IEEE/Vancouver/Nature/Elsevier) | Social science (APA 7) | Humanities (MLA/Chicago) | journal-defined>
- **Voice preference:** <journal default | active "we" allowed (two or more authors) | mostly passive>
- **Journal language guide URL:** <official https URL of the primary target journal's author guide>
- **Guide — language:** <quoted line from guide, or "not specified in guide">
- **Guide — US/UK English:** <quoted line from guide, or "not specified in guide">
- **Guide — voice and person:** <quoted line from guide, or "not specified in guide">
- **Guide — tense:** <quoted line from guide, or "not specified in guide">
- **Guide — abbreviations:** <quoted line from guide, or "not specified in guide">
- **Guide — units:** <quoted line from guide, or "not specified in guide">

## 1. Contribution Statement

<!-- ONE or two sentences, <= 60 words. Pattern: "This study shows/quantifies/develops X for Y using Z, which
matters because W." If you cannot write this, you are not ready to start. -->

<contribution sentence>

## 2. Problem and Significance

<!-- Who has the problem? What decision, cost, risk or scientific belief depends on solving it?
Give magnitudes ("affects N ha / N farmers / N USD / N% of variance"), each to be verified in literature. -->

<problem and significance>

## 3. State of Knowledge and Gap

<!-- What is established, what is contested, what is missing. Name the closest works you already know
(author, year, DOI): at least 5 by DOI or [@citekey], or the intake gate blocks. The agent verifies and expands
to >= 10 in literature.
Classify the gap: evidence gap | method gap | data/coverage gap | contradiction | transferability gap.
State the gap as something checkable: "No study has X under Y" will be tested in literature. -->

<state of knowledge, known closest works, gap type and gap statement>

## 4. Research Questions and Hypotheses

<!-- 1-3 RQs. For EVERY hypothesis give all five lines. A hypothesis without a rival explanation and a
decision rule cannot be falsified, and reviewers will notice. -->

**RQ1:** <question>

- **H1:** <directional, testable statement>
  - **Rival explanation:** <what else could produce the same pattern>
  - **Discriminating prediction:** <what we would observe if H1 is true but the rival is false>
  - **Measurement:** <variable, unit, dataset, aggregation>
  - **Decision rule:** <e.g. "supported if the 95% CI of ΔRMSE excludes 0 and ΔRMSE ≤ −5%">
  - **Smallest effect size of interest:** <e.g. 5% RMSE reduction; justify>

## 5. Data Sources

<!-- Every dataset: URL, version or access date, license, coverage, unit of analysis, known issues,
access status. Prefer data you have ALREADY opened. Unverified data access is the #1 cause of stalled
projects. -->

| ID | Dataset | URL | Version / date | License | Coverage (space, time) | Unit | Known issues | Access status |
|---|---|---|---|---|---|---|---|---|
| D1 | <name> | <dataset URL> | <v / date> | <license> | <coverage> | <unit> | <issues> | <downloaded / API / request> |

## 6. Methods and Validation

<!-- Primary analysis; baselines (strongest published + simple reference); validation strategy that
matches the dependence structure of your data (spatial, temporal, grouped); uncertainty quantification;
robustness/sensitivity/ablation plan; software stack. -->

- **Primary analysis:** <model / estimator / pipeline>
- **Baselines:** <strongest published method>; <simple reference baseline>
- **Validation strategy:** <e.g. leave-one-region-out and leave-one-year-out cross-validation>
- **Uncertainty:** <bootstrap CIs / Bayesian posterior intervals / ensemble spread>
- **Robustness and sensitivity:** <alternative specifications, ablations, sensitivity to key choices>
- **Multiplicity:** <Holm / FDR / hierarchical testing, or "single confirmatory test">
- **Sample size:** <power, precision or minimum detectable effect; simulation is fine>
- **Software and compute:** <Python/R, key libraries, hardware limits>

## 7. Expected Results and Planned Figures

<!-- Figure-first thinking: list the figures that would make the paper, each with the ONE message it
must carry. Also say which result would falsify your hypotheses and what you would publish then. -->

- **Fig. 1:** <message>
- **Fig. 2:** <message>
- **Fig. 3:** <message>
- **If hypotheses fail:** <what the null/negative result paper would say and why it still matters>

## 8. Threats to Validity

- <threat 1 (construct / internal / external / conclusion)>: <mitigation>
- <threat 2>: <mitigation>
- <threat 3>: <mitigation>

## 9. Ethics, Licensing and Data Sharing

<!-- Human/animal data? Personal or location-sensitive data? License compatibility? What will be shared
(code license, processed data, archive DOI)? Journal AI-use policy? -->

<ethics, licensing and sharing plan>

## 10. Definition of Done

<!-- Objective conditions. Example: "All rosctl gate checks intake-submission pass; manuscript <= 8,000 words; all
figures reproducible with one command; Zenodo-ready archive built." -->

<definition of done>

## 11. Constraints and Resources

<!-- Budget (e.g. zero-cost only), paid APIs allowed?, hardware (RAM/GPU/disk), max download size,
tools you must or must not use, institutional access (library, Turnitin). -->

<constraints>

## 12. Decisions Reserved for the Owner

<!-- What the agent must ALWAYS ask you before doing. Approvals for understanding, literature, proposal, protocol, review and submission are always yours. -->

- <e.g. any download > 2 GB>
- <e.g. adding a new dataset or changing the primary outcome>
- <e.g. choosing the final target journal>

## 13. Feasibility and Timeline

<!-- Why this is doable with your time, skills, data access and compute. Then >= 3 milestones, each with a week,
month or date, e.g. "- Week 3: literature approved". -->

<feasibility argument>

- <Week N>: <milestone>
- <Week N>: <milestone>
- <Week N>: <milestone>

## 14. Risk Register

<!-- What could stop or bias the study (data access, ethics delay, method fails, compute, supervisor time).
Likelihood and impact: low / medium / high. -->

| Risk | Likelihood | Impact | Mitigation | Trigger to act |
|---|---|---|---|---|
| <risk 1> | <low/medium/high> | <low/medium/high> | <mitigation> | <trigger> |
| <risk 2> | <...> | <...> | <...> | <...> |
| <risk 3> | <...> | <...> | <...> | <...> |
