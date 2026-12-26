# Pitfalls (empirical SE)

1. **Time-travel leakage:** using future commits/releases to predict past events → time-aware splits.
2. **Toy or cherry-picked subjects** → justified, reproducible sampling; diverse projects; report the frame.
3. **Forks, bots and mirrors** inflating counts → filter and report the filters.
4. **Ignoring project clustering:** commits within projects are not independent → mixed models, per-project analysis.
5. **Construct validity:** e.g. "bug-fix commit" identified by keywords → validate the heuristic on a labelled sample, report precision/recall.
6. **Single-run randomised algorithms** (fuzzers, search, LLMs) → repeated runs + statistics.
7. **LLM benchmark contamination and moving model versions** → pin versions, date, contamination analysis.
8. **Tool comparison unfairness:** default settings for competitors vs tuned own tool.
9. **Unit tests ≠ scientific validity:** for research software, passing tests does not show the science is right; use differential/metamorphic testing against references.
10. **Ethics:** personal data of developers; mass contacting maintainers; responsible disclosure for vulnerabilities (the owner decides and sends).
11. **Duplicate and near-duplicate code across splits:** clones, forks and copied files land in both train and test → deduplicate before splitting (hash and clone detection) and report how many were removed.
12. **Noisy labels from heuristics:** SZZ-style bug-introducing commits and keyword-labelled issues contain errors → validate on a manually labelled sample and report agreement; run a sensitivity analysis with stricter labels.
13. **Class imbalance:** defects and vulnerabilities are rare → report precision, recall and MCC or effort-aware metrics, never accuracy alone; resample only inside training folds.
14. **Survivorship and selection bias:** studying only popular or still-active repositories → state the sampling frame and its bias; compare with a random sample where possible.
15. **Many projects, many tests:** per-project significance tests across hundreds of projects → control multiplicity (Holm or FDR) or use a single mixed model.
16. **Unrealistic evaluation settings:** within-version cross-validation for defect prediction, or tools given information they would not have in practice → evaluate in the setting the tool would be used (next release, unseen project).
17. **Labels cover only part of the history:** a dataset may hold issues from one date on, commits from much earlier → state from which date to which date labels were collected, and count that every training set holds enough positive labels known at that time.
