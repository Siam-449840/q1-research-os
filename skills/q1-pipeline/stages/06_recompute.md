# Stage 6 (`recompute`): Independent Re-Computation Audit

## Goal
Verify every headline statistic and hypothesis test in `protocol/PROTOCOL.md` by re-computing it from the data with an independent second library, algorithm, or fresh script and logging exact tolerance checks in `ledgers/RECOMPUTATION_AUDIT.csv` (`C37`, `C65`, `E38`, `E51`).

## Step-by-Step Procedure (One Action Per Step)

1. Generate and verify the stage reading manifest (`C128`):
   ```bash
   rosctl context recompute
   # Read every manifest file, write notes/ctx_recompute.md with L<n> + verbatim quotes
   rosctl context recompute --save-from notes/ctx_recompute.md
   rosctl context recompute --check
   ```
   - **If `rosctl context recompute --check` fails:** stop and fix the summary first.
2. Identify every hypothesis (`H1`, `H2`, ...) and primary metric from `protocol/PROTOCOL.md` and `results/`.
3. Write an independent re-computation script under `analysis/recompute/` (for example, `analysis/recompute/recompute_all.py`):
   - It MUST use a genuinely different implementation or statistical library from the primary script (e.g., `scipy.stats` / `pingouin` / closed-form normal equations vs `statsmodels` / `scikit-learn`; NEVER copy-paste or import the primary computation function).
   - It MUST read raw/processed data and primary `results/` directly and write `ledgers/RECOMPUTATION_AUDIT.csv` cleanly on every full run (NEVER type rows by hand, `C65`).
   - Exact `ledgers/RECOMPUTATION_AUDIT.csv` header:
     `stat_id,hypothesis_id,description,primary_value,primary_method,independent_value,independent_method,abs_tolerance,rel_tolerance,status`
   - Pass fixed `random_state=` if resampling (`C131`), and declare any extra library in `requirements.txt` (`C33`, `C131`).
   - A bootstrap or permutation limit is random: re-compute it from the SAME planned resamples (same seed and block draws) with your own code for the statistic, or from new draws with `rel_tolerance` below 5 % and the reason in `independent_method`.
4. Execute the re-computation script ONLY via `rosctl run` (`C65`):
   ```bash
   rosctl run -- python3 analysis/recompute/recompute_all.py
   ```
   - **If the script exits non-zero or any row writes `status = MISMATCH`:** STOP immediately (`C37`, `C55`). Investigate which implementation has the bug, fix the root cause (recording a protocol deviation only if needed), re-run both primary and independent scripts, and NEVER widen `abs_tolerance`/`rel_tolerance` to conceal a real discrepancy.
5. Run the recompute verifiers and stage gate:
   ```bash
   rosctl check recompute
   rosctl check outputs
   rosctl gate recompute
   ```

## Worked Example

```bash
rosctl run -- python3 analysis/recompute/recompute_all.py
rosctl check recompute
rosctl gate recompute
```
Valid row in `ledgers/RECOMPUTATION_AUDIT.csv`:
```csv
stat_id,hypothesis_id,description,primary_value,primary_method,independent_value,independent_method,abs_tolerance,rel_tolerance,status
s1,H1,Leave-zone-out RMSE (t/ha),0.4123,sklearn OLS (analysis/02_models.py),0.4123,numpy lstsq normal equations (analysis/recompute/recompute_all.py),1e-6,1e-4,match
```

## Common Mistakes (From Real Evidence)

- **Hand-typing `ledgers/RECOMPUTATION_AUDIT.csv` (`C65`, `E81`):** Blocked because `OUTPUT_MANIFEST.jsonl` checks that a logged `rosctl run` script produced the file.
- **Re-running the exact same function (`primary_method == independent_method`, `C37`):** Blocked; the independent method must differ genuinely.
- **Forgetting to cover one hypothesis `H#` from `PROTOCOL.md` (`C37`):** Every pre-registered hypothesis must have at least one matching audit row.
- **Appending duplicate rows across repeated runs:** Always open `ledgers/RECOMPUTATION_AUDIT.csv` in `"w"` mode inside the recompute script so old mismatched rows do not linger.

## Done When

- `rosctl check recompute` and `rosctl check outputs` both exit `0`.
- `rosctl gate recompute` prints `recompute PASSED`.
