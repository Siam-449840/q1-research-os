# Knowledge updates

Shared knowledge (the tier A domain packs in `domains/` and the registry `core/DISCIPLINES.csv`) changes only
through `rosctl knowledge`:

1. `rosctl knowledge propose --target domains/<pack>/<FILE>.md --text "..." --source <DOI or https URL>`
   (or `--target core/DISCIPLINES.csv --text "<one CSV row>"`). The source must resolve over HTTP; the proposal
   is saved in `proposals/` and nothing else changes.
2. The owner reads it (`rosctl knowledge list`, `proposals/K0001.json`) and runs `rosctl knowledge accept K0001`
   in their own terminal. The change is applied, the old bytes are kept in `history/`, `VERSION` goes up by one
   and `CHANGELOG.md` gets a line.
3. `rosctl knowledge rollback K0001` restores the exact earlier bytes (refused if the file changed after the
   accept: roll back the later change first).

Core rules (constitution, controls, stages, code, skills) are never a valid target: they change only through a
reviewed pull request. Commit `knowledge/` and the changed file with git after every accept or rollback.
