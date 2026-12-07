---
name: q1-verify
description: Run all machine-checked scientific verification audits for Q1 Research OS (references, numbers, citations, stats rigor, cleaning truth, analysis/output hygiene, academic language, captions, ledger integrity, independent recomputation, and LaTeX compliance). Use in data, analysis, recompute, figures, manuscript, review, and submission stages.
---

# Scientific Verification Toolkit (`data` -> `submission`)

Verification is performed ONLY by deterministic scripts, independent second implementations, and registry checks — never by re-reading your own prose and declaring it correct (`E76`, `E89`).

## Step-by-Step Verification Runbook (One Action Per Step)

1. Run `rosctl context <stage>`, read the manifest files, save `.ros/context/<stage>_<run>.md`, and confirm `rosctl context <stage> --check` passes (`C128`).
2. Run the stage-relevant verifiers individually to isolate defects cleanly:
   ```bash
   # Literature & references
   rosctl verify-refs                    # NETWORK: resolves DOIs/URLs -> REFERENCE_VERIFICATION.csv
   rosctl check refs                     # C01-C04, C06
   rosctl check citations                # C05, C07, C08, C62, C69

   # Data & analysis integrity
   rosctl check schema                   # C27
   rosctl check cleaning                 # C58
   rosctl check cleaning-truth           # C123 (dict collisions + exact row counts)
   rosctl check code                     # C31, C32, C64
   rosctl check analysis-hygiene         # C131 (vacuous tests, unseeded ML, undeclared imports)
   rosctl check splits                   # C36
   rosctl check environment              # C33, C34
   rosctl check outputs                  # C30, C63, C65
   rosctl check output-hygiene           # C132 (NaN/mock outputs, secrets/home paths, UNKNOWN markers)
   rosctl check scope-creep              # C129 (unrequested boilerplate, orphan scripts, unused deps)
   rosctl check stats-rigor              # C122 (bootstrap (k+1)/(B+1), Holm, CV, outliers, CIs)
   rosctl check recompute                # C37

   # Figures, manuscript & submission
   rosctl check figure-text              # C113
   rosctl check captions                 # C120
   rosctl check figure-consistency       # C121
   rosctl check numbers                  # C39, C60, C61
   rosctl check metric-split             # C40
   rosctl check execution                # C59
   rosctl check stats                    # C38
   rosctl check language                 # C09-C15
   rosctl check academic-language        # C130 (writing_profile + EN/BN academic rules)
   rosctl check style                    # C74, C75
   rosctl check readability              # C109, C112, C114, C119
   rosctl check ledger-integrity         # C124 (unique IDs, exact CLAIM_SUPPORT line match)
   rosctl check ref-completeness         # C124 (rendered References, uncited bib, dangling [Source:])
   rosctl check journal                  # C72, C73, C105
   rosctl check ai-log                   # C43
   rosctl check hermes-rules             # C125
   rosctl check human-review-lock        # C126
   rosctl check latex-submission         # C127
   rosctl check permissions              # C54
   ```
   - **If ANY check fails:** stop, inspect the exact `file:line` blocker, fix the root cause in code/data/manuscript (NEVER weaken a test or hand-edit a ledger to silence a check), and re-run.
3. For independent recomputation (`recompute` stage, `C37`, `C65`), run a separate script under `analysis/recompute/` via `rosctl run -- python3 analysis/recompute/compare.py` that overwrites `ledgers/RECOMPUTATION_AUDIT.csv` with exact columns:
   `stat_id,hypothesis_id,description,primary_value,primary_method,independent_value,independent_method,abs_tolerance,rel_tolerance,status`
   - **If `status` is `MISMATCH`:** stop immediately and debug the mathematical discrepancy; never widen tolerance to hide a bug.
4. Run `rosctl verify` to confirm `ledgers/STAGE_MANIFEST.jsonl` has an unbroken hash chain (`C82`).
5. Optional external citation audit (when installed; run `--help` first):
   ```bash
   bibvet refs/refs.bib
   academic-refchecker --paper manuscript/manuscript.md
   ```
   Save outputs to `review/refcheck_report.txt`.

## Worked Example: Independent Recomputation Writer

```python
import csv, math
from pathlib import Path

HEADER = ["stat_id", "hypothesis_id", "description", "primary_value", "primary_method",
          "independent_value", "independent_method", "abs_tolerance", "rel_tolerance", "status"]

def make_row(stat_id, hyp, desc, p_val, p_meth, i_val, i_meth, atol=1e-6, rtol=1e-3):
    ok = math.isclose(p_val, i_val, rel_tol=rtol, abs_tol=atol)
    return [stat_id, hyp, desc, p_val, p_meth, i_val, i_meth, atol, rtol, "match" if ok else "MISMATCH"]

with Path("ledgers/RECOMPUTATION_AUDIT.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(HEADER)
    w.writerow(make_row("s1", "H1", "LZO RMSE", 0.412, "sklearn OLS", 0.412, "numpy lstsq"))
```

## Common Mistakes (From Real Evidence)

- **Typing `RECOMPUTATION_AUDIT.csv` by hand (`C65`):** Blocked because `OUTPUT_MANIFEST.jsonl` requires a logged `rosctl run` script to write it.
- **Writing `assert True` or empty `pass` tests (`E139`, `C131`):** Blocked by AST test-quality inspection before `tests_lock`.
- **Leaving `NaN` or `TODO` inside `results/*.json` or `manuscript/tables/*.csv` (`E142`, `C132`):** Blocked by `check_output_hygiene`.
- **Duplicate `number_id` or off-by-one `CLAIM_SUPPORT.csv` lines (pilot `RC-10`, `C124`):** Blocked by `check_ledger_integrity`.

## Done When

- Every applicable `rosctl check <name>` exits `0`.
- `rosctl verify` exits `0` with `chain intact`.
- `rosctl gate <stage>` passes with `0 blockers`.
