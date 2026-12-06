# data: Data acquisition and provenance

**Goal:** every byte of input data is legally obtained, documented, hashed and read-only, so anyone can
reproduce the study and nobody (including you) can silently change the inputs.

## Steps

0. **Discovery (only if the protocol's datasets are insufficient or unavailable).** Search, in order:
   `.ros/domain/DATASETS.md`; official portals named there; research-data repositories with open
   APIs (Zenodo `https://zenodo.org/api/records?q=...`, Harvard Dataverse
   `https://dataverse.harvard.edu/api/search?q=...`, Figshare, Dryad, PANGAEA); and "data papers" in
   journals such as Scientific Data or Earth System Science Data (via `q1-literature`). For each
   candidate record: coverage, unit, license, size, version, and whether independent validation data
   exist. Write candidates to `ledgers/DECISION_LOG.csv`; adding or replacing a dataset needs the
   owner's approval (PROPOSAL §12) and a `## Deviations` entry.
1. For each dataset in the protocol, write a download script in `analysis/` (e.g.
   `analysis/00_get_<dataset>.py`). Prefer official APIs and documented bulk endpoints. Respect rate
   limits and terms of use. Never scrape publisher or login-protected sites.
2. Run each with `rosctl run -- python analysis/00_get_<dataset>.py`. Save into `data/raw/<dataset_id>/`.
   If a download fails, STOP and report: do not substitute another dataset without owner approval.
3. Check the size limit in `PROPOSAL.md` §11 before large downloads; ask if it would be exceeded.
4. Hash: `rosctl hash data/raw/<dataset_id>` (prints one folder-level hash row covering every file inside
   the folder, C78; or pass an individual file path) and copy the row into `ledgers/DATA_PROVENANCE.csv`, with
   source URL, version/access date and license.
5. Make raw data read-only on disk (`chmod -R a-w data/raw/<dataset_id>`).
6. Write `data/DATA_CARD.md`: coverage, units, variables, known issues, license, leakage risks.
7. **Data sanity report** (exploratory, not confirmatory): `analysis/01_data_audit.py` writes
   `results/data_audit/` (row counts, missingness, ranges, duplicates, outliers, unit checks,
   spatial/temporal coverage maps). Look for impossible values (negative yields, rainfall > records,
   dates out of season). Record issues in DATA_CARD.
8. `rosctl gate data`.

## Failure modes

- Manually downloaded files with no script and no access date.
- Editing a raw CSV "to fix a typo" (do it in processing code instead).
- Ignoring licenses that forbid redistribution (then share code + access steps, not the data).

## v1.2 requirements (enforced)

- `data/SCHEMA.csv` (`file,column,type,unit,min,max,date_format,coded_numeric,notes`) for every analysed
  column: units mandatory for continuous/count, date formats mandatory, plausible min/max. `rosctl` scans the
  files for out-of-range values (e.g. kg/ha vs t/ha), decimal commas, Bengali digits, wrong date formats and
  spreadsheet-mangled IDs [E33,E110-E112].
- Personal data (names, phones, e-mails, NIDs) in raw files requires `data/ETHICS.md` (>= 80 words) [E37,E124].
- Anything in `data/processed/` requires `ledgers/DATA_CLEANING_LOG.csv` (`rows_in`, `rows_out`, `rule`,
  `script`): no silent cleaning [E34].

## Fast path (v1.3)

`rosctl fetch <URL> --id <D#> --license "<license text from the source page>" [--max-mb N]` downloads into
`data/raw/<D#>/`, hashes the file, adds the DATA_PROVENANCE row, logs the run and makes the file read-only.
Use download scripts (via `rosctl run`) only for multi-file or API-paginated sources.

## Your own or restricted data (v2 P0, enforced)

Data that has no public URL (your field trial, survey, lab measurements, or a collaborator's data under an
agreement) is added with:

`rosctl add-data <file-or-folder> --id <D#> --origin owner-collected|restricted --license "<terms>" --source "<campaign, instrument or agreement reference>" --ethics "approval <committee ref>" | "exempt: <reason>" | "not applicable: <reason>"`

It copies the data into `data/raw/<D#>/` (the original is not touched), hashes it, writes the provenance row
with `origin` and `ethics`, logs the run and makes the files read-only. Own data also needs
`data/COLLECTION_PROTOCOL.md` (>= 150 words: who, when, where, instrument, sampling, consent, quality control)
(C77). Never invent a URL for data that has none.

A dataset folder is hashed over every file it contains, so a changed, added or removed file fails data (C78).
`rosctl hash <folder>` prints the folder hash.
