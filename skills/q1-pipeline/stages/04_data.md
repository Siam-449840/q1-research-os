# Stage 4 (`data`): Data Acquisition, Hashing, Schema & Cleaning Truth

## Goal
Acquire all datasets into read-only `data/raw/<dataset_id>/`, record cryptographic SHA-256 provenance, validate units/types/ranges/dates, check PII/ethics compliance, and verify every processed dataset's row counts and cleaning script against raw inputs (`C25`–`C28`, `C58`, `C77`, `C78`, `C80`, `C123`).

## Step-by-Step Procedure (One Action Per Step)

1. Generate and verify the stage reading manifest (`C128`):
   ```bash
   rosctl context data
   # Read every manifest file, write notes/ctx_data.md with L<n> + verbatim quotes
   rosctl context data --save-from notes/ctx_data.md
   rosctl context data --check
   ```
   - **If `rosctl context data --check` fails:** stop and fix the summary first.
2. Acquire datasets without ever modifying raw files afterward (`C25`, `C26`, `C77`, `C78`):
   - **Public URL dataset:**
     ```bash
     rosctl fetch <URL> --id D1 --license "<license from source page>" --name "<short name>"
     ```
   - **Owner-collected or restricted dataset:**
     ```bash
     rosctl add-data <local_path> --id D2 --origin owner-collected --license "<terms>" --source "<campaign/instrument>" --ethics "approval <committee ref>"
     ```
     (For `owner-collected`, also write `data/COLLECTION_PROTOCOL.md` >= 150 words; for `primary-data` mode or PII columns, write `data/ETHICS.md` documenting approval/exemption and consent, `C28`, `C80`.)
   - **If download fails or a URL requires authentication:** stop and report the exact failure; ask the researcher to download the file and supply its local path for `rosctl add-data`.
   - Exact `ledgers/DATA_PROVENANCE.csv` header: `dataset_id,name,source_url,version_or_access_date,license,path,sha256,size_bytes,notes,origin,ethics`.
3. Write `data/DATA_CARD.md` (>= 120 words: source, units, spatial/temporal coverage, missingness, known caveats) and `data/SCHEMA.csv` with exact header:
   `file,column,type,unit,min,max,date_format,coded_numeric,notes`
   `type` is one of `categorical`, `continuous`, `count`, `date`, `id`, `text`. Run `rosctl check schema` (`C27`).
4. Run a logged audit/cleaning script ONLY via `rosctl run` writing audit summaries to `results/data_audit/` and cleaned outputs to `data/processed/` (NEVER edit `data/raw/`):
   ```bash
   rosctl run -- python3 analysis/01_clean.py
   ```
   - When joining/indexing CSV rows in Python, NEVER use an unguarded dict comprehension over potentially duplicate or empty keys — assert key uniqueness and explicitly filter empty/aggregate rows first (`C123`).
5. Record every sequential cleaning transformation in `ledgers/DATA_CLEANING_LOG.csv` with exact header:
   `step,input_file,output_file,rule,rows_in,rows_out,script,notes`
   - Initial `rows_in` MUST equal the exact raw CSV row count, sequential steps MUST chain (`rows_out == next rows_in`), final `rows_out` MUST equal the processed CSV row count, and every row drop MUST state a non-empty rule (`C58`, `C123`).
6. Run the data verifiers and stage gate:
   ```bash
   rosctl check schema
   rosctl check cleaning
   rosctl check cleaning-truth
   rosctl gate data
   ```
   - **If any check fails:** fix the cleaning script or schema mismatch and re-run via `rosctl run`; never edit `data/raw/` or fake row counts.

## Worked Example

```bash
rosctl fetch https://example.org/plots.csv --id D1 --license "CC-BY-4.0" --name "yield plots"
rosctl check schema
rosctl run -- python3 analysis/01_clean.py
rosctl check cleaning-truth
rosctl gate data
```

## Common Mistakes (From Real Evidence)

- **Unguarded dict-key collision during cleaning (pilot `RC-09`, `C123`):** Building `{(r["Code"], int(r["Year"])): r}` silently collapsed ~1,962 empty-`Code` aggregate rows before the filter step; guard empty/duplicate keys explicitly and log exact `rows_in`/`rows_out`.
- **Silent Excel dates, decimal commas, or Bengali numerals (`C27`, `E111`, `E112`):** Always declare `date_format` and `unit` in `data/SCHEMA.csv` and run `rosctl check schema`.
- **Modifying a file inside `data/raw/` (`C25`, `C78`, `E104`):** Instantly breaks raw SHA-256 verification; write all cleaned files to `data/processed/`.

## Done When

- `rosctl check schema`, `rosctl check cleaning`, and `rosctl check cleaning-truth` exit `0`.
- `rosctl gate data` prints `data PASSED`.
