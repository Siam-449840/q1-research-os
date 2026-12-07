# Stage 7 (`figures`): Script-Generated Publication Figures, Tables & Canonical Captions

## Goal
Generate every publication figure (`manuscript/figures/`) and table (`manuscript/tables/`) via logged scripts with journal-compliant dimensions, >= 300 dpi (rasters), colour-blind-safe palettes, axis/colourbar units, non-overlapping labels, zero `NaN`/placeholders, and complete canonical captions in `ledgers/FIGURE_MANIFEST.csv` (`C45`, `C79`, `C92`, `C113`, `C120`, `C121`, `C125`).

## Step-by-Step Procedure (One Action Per Step)

1. Generate and verify the stage reading manifest (`C128`):
   ```bash
   rosctl context figures
   # Read every manifest file (including submission/JOURNAL_PROFILE.md), write notes/ctx_figures.md
   rosctl context figures --save-from notes/ctx_figures.md
   rosctl context figures --check
   ```
   - **If `rosctl context figures --check` fails:** stop and fix the summary first.
2. Read the figure rules in `submission/JOURNAL_PROFILE.md`: allowed figure widths (mm), minimum font size (pt), file format (vector SVG/PDF + high-DPI PNG), and palette rules (`C92`).
3. Write one logged generating script per figure (or figure family) under `analysis/` and generate tables into `manuscript/tables/` and figures into `manuscript/figures/` ONLY via `rosctl run` (`C45`):
   ```bash
   rosctl run -- python3 analysis/05_figures.py
   ```
   - For the study flowchart (`C116`), write `manuscript/flowchart.json` and run `rosctl flowchart`.
   - Use ONLY colour-blind-safe palettes (Okabe-Ito hex codes, Tol, or `viridis`/`cividis`/`plasma`/`inferno`; NEVER `jet` or `rainbow`, `C92`).
   - Set font sizes >= journal minimum pt (`C92`); match journal column width (`figsize=(w_mm/25.4, h)`); save rasters at >= 300 dpi (`C79`).
   - Include units on EVERY axis and colourbar label; match legend count to plotted series; do NOT bake the full figure caption inside the figure canvas; replace raw `snake_case` variable names with human-readable labels (`C120`, `C121`, `C113`).
   - Verify no `NaN`, `Infinity`, `TODO`, or `TBD` appears in `manuscript/tables/*.csv` (`C132`).
   - **If a figure script fails:** stop and fix the code; never hand-edit PNG/SVG/PDF files.
4. Record every figure in `ledgers/FIGURE_MANIFEST.csv` with exact header:
   `figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars,caption`
   - `error_bars` MUST be one of `none|SD|SE|CI95|IQR|range|PI95` (`C45`).
   - `caption` is the **Single Source of Truth** (`C120`) and MUST stand alone: state the metric/variable, units/scale, sample/scenario count (`n`), every multi-panel letter `(a)`, `(b)`, ..., and symbol/colour/error-bar meaning.
5. Run the figure verifiers and stage gate:
   ```bash
   rosctl check figure-text
   rosctl check figure-consistency
   rosctl check output-hygiene
   rosctl gate figures
   ```
   - **If `check figure-text` warns that `pdftotext` is missing:** note it honestly in the checkpoint; install `poppler` via `rosctl setup` only with researcher confirmation.

## Worked Example

`ledgers/FIGURE_MANIFEST.csv`:
```csv
figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars,caption
manuscript/figures/fig1_cv_gap.svg,analysis/05_figures.py,results/metrics.json,LZO RMSE exceeds random CV,yes,,CI95,"Figure 1. District Boro yield RMSE (t/ha) across n = 64 districts comparing (a) random 5-fold CV (blue bars) and (b) leave-zone-out CV (orange bars); error bars show 95% block-bootstrap CI."
```

## Common Mistakes (From Real Evidence)

- **Captions baked into image canvas AND repeated in prose (pilot `RC-01`, `C120`):** Keep captions strictly in `FIGURE_MANIFEST.csv` and sync into Markdown via `rosctl sync-captions`.
- **Missing units on heat-map colourbars or overlapping SVG `<text>` boxes (Fig. 4 / Fig. 5 classes, `RC-03`, `C121`):** Always label colourbars with units and inspect SVG layout spacing.
- **Raw `snake_case` variable names or internal workflow words drawn in figures (`C113`, `C121`):** Map variable names to clean labels before plotting.
- **Wrong raster DPI or width off by > 5% from journal column widths (`C79`, `C92`):** Compute `figsize` directly from `w_mm / 25.4` and pass `dpi=600`.

## Done When

- `rosctl check figure-text`, `rosctl check figure-consistency`, and `rosctl check output-hygiene` exit `0`.
- `rosctl gate figures` prints `figures PASSED`.
