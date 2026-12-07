# Stage 5 (`analysis`): Tested, Logged, Reproducible Analysis Pipeline

## Goal
Implement and run ONLY the pre-registered analyses (`A1`, `A2`, ...) in pinned environments, with real unit/split tests, fixed random seeds, leakage-free splits, rigorous resampling/multiplicity formulas, zero NaN/mock/secret leaks, and zero scope creep (`C29`–`C36`, `C55`, `C64`, `C91`, `C122`, `C125`, `C129`, `C131`, `C132`).

## Step-by-Step Procedure (One Action Per Step)

1. Generate and verify the stage reading manifest (`C128`):
   ```bash
   rosctl context analysis
   # Read every manifest file, write notes/ctx_analysis.md with L<n> + verbatim quotes
   rosctl context analysis --save-from notes/ctx_analysis.md
   rosctl context analysis --check
   ```
   - **If `rosctl context analysis --check` fails:** stop and fix the summary first.
2. Pin every third-party package in `requirements.txt` (exact `==` versions) and verify packages are real and >= 90 days old (`C33`, `C34`, `E105`):
   ```bash
   rosctl verify-deps
   rosctl check environment
   ```
   - Every third-party package imported in `analysis/*.py` MUST be declared in `requirements.txt` (`C131`, `E141`), and every declared package MUST be actually used or justified (`C129`, `E138`).
   - **If `verify-deps` flags a missing or brand-new package:** stop and report to the researcher; never install unverified packages.
3. Write analysis scripts under `analysis/` and orchestration script `analysis/run_all.sh` implementing ONLY the analyses in `protocol/PROTOCOL.md`:
   - Pass explicit `random_state=<int>` to every stochastic estimator and shuffled CV splitter (`KFold(shuffle=True)`, `train_test_split`, `RandomForest*`, `XGB*`, `LGBM*`, etc., `C131`, `E140`).
   - Use `(k + 1) / (B + 1)` for bootstrap/permutation p-values — NEVER `np.mean(boot <= 0)` (`C122`, pilot `RC-04`).
   - Verify distinct CV/control arms are genuinely distinct (never compute a no-op `train_cap` equal to standard fold size, `C122`, pilot `RC-06`).
   - Wrap numeric-coded categoricals in `C(...)` / `factor(...)` in statistical formulas (`C32`).
   - Zero synthetic fallbacks, bare/silent `except: pass`, or suppressed warnings (`C31`); every script writing to `results/` MUST read actual data/upstream files (`C64`).
   - Zero hardcoded API keys, tokens, or local `/Users/...` or `/home/...` paths (`C132`, `E143`).
   - Do NOT create unrequested dashboards, web servers, Dockerfiles, or orphan scripts (`C129`, `E138`); record optional ideas in `review/SCOPE_PROPOSALS.md`.
4. Write real, non-vacuous tests in `analysis/tests/test_*.py` (`C131`, `E139`):
   - Every `test_*` function MUST contain genuine domain/split/invariant assertions (NEVER `assert True`, empty `pass`, or `@unittest.skip`).
5. Save fold split manifests to `results/splits/<design>.csv` (`fold,split,group` — or write `results/splits/NOT_APPLICABLE.md` with justification if no data splitting exists, `C36`), and write each step's outputs to `results/<step>/` with ZERO `NaN`, `Infinity`, `TODO`, or `MOCK` values (`C132`, `E142`).
6. Run EVERY analysis script and the test suite ONLY through `rosctl run` (`C29`, `C30`, `C55`):
   ```bash
   rosctl run -- python3 analysis/01_model.py
   rosctl run -- python3 -m unittest discover -s analysis/tests
   ```
   - **If ANY run exits non-zero:** STOP immediately (`C55`); fix the root cause in code and re-run. Never mock output or hide a failure.
7. Write `review/GAP_HUNT_analysis.md` covering all 7 categories with valid evidence labels (`C91`).
8. Run all analysis verifiers and the stage gate:
   ```bash
   rosctl check splits
   rosctl check code
   rosctl check analysis-hygiene
   rosctl check stats-rigor
   rosctl check outputs
   rosctl check output-hygiene
   rosctl check scope-creep
   rosctl gate analysis
   ```
   Passing `rosctl gate analysis` locks `analysis/tests/` (`C35`).

## Worked Example

```bash
rosctl run -- python3 analysis/model.py
rosctl run -- python3 -m unittest discover -s analysis/tests
rosctl check analysis-hygiene
rosctl check output-hygiene
rosctl check scope-creep
rosctl gate analysis
```

## Common Mistakes (From Real Evidence)

- **Naive bootstrap `np.mean(gap <= 0)` returning `0.0` (pilot `RC-04`, `C122`):** Always use `(np.sum(gap <= 0) + 1) / (len(gap) + 1)`.
- **Vacuous `assert True` / `pass` tests before `tests_lock` (`E139`, `C131`):** Blocked by AST inspection.
- **Unseeded `KFold(shuffle=True)` or `RandomForestRegressor()` (`E140`, `C131`):** Blocked unless fixed `random_state=` is passed.
- **Undeclared third-party imports or extra unused packages (`E141`, `C131`, `C129`):** Keep `requirements.txt` and `analysis/*.py` imports in 1-to-1 sync.
- **Forward/temporal split omitting trailing panel years (pilot `RC-08`, `C122`):** Cover the full data period or document the cutoff under `protocol/PROTOCOL.md` `## Deviations`.

## Done When

- `rosctl check analysis-hygiene`, `rosctl check output-hygiene`, `rosctl check scope-creep`, and `rosctl check stats-rigor` all exit `0`.
- `rosctl gate analysis` prints `analysis PASSED` and locks test files.
