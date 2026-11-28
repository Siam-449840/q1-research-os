# Reporting standards (empirical SE)

- **ACM SIGSOFT Empirical Standards**: pick the standard(s) for your study type (e.g. Repository
  Mining, Experiments, Benchmarking, Qualitative Surveys, Replication) and complete its checklist:
  https://github.com/acmsigsoft/EmpiricalStandards
- **Threats to validity** section structured as construct / internal / external / conclusion validity.
- **Replication package**: code, data (or exact collection scripts + dates), environment, README,
  license, archived with DOI (Zenodo / Software Heritage).
- **Artifact evaluation** guidelines of the target venue (badges: available, functional, reusable).
- For ML-based studies also apply **REFORMS** (https://reforms.cs.princeton.edu/).

## Minimum reporting items for any computational SE paper

- Sampling frame: query, date, inclusion and exclusion rules, counts at each step (flow diagram).
- Filters for bots, forks, mirrors and duplicates, with the number removed by each.
- Label provenance: heuristic or manual, validation sample, agreement statistic.
- Split design and why it matches how the result would be used (time-aware, cross-project).
- Tools, model versions and dates, prompts (for LLM studies), seeds and number of repeated runs.
- Effect sizes with uncertainty, and a multiplicity method when many projects or tools are compared.
- Baselines run under identical conditions and tuning budgets.
- Threats to validity by type (construct, internal, external, conclusion).
- Replication package with an archive DOI.
