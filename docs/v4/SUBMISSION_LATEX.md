# LaTeX-First Submission, Official Templates & Aries Editorial Manager 2025 Compliance (v4.0)

## Policy: LaTeX-First (`C127`, `bin/roslatex.py`)
1. **Format Detection (`detect_submission_format`)**:
   Reads `submission/REQUIREMENTS.csv` and `submission/JOURNAL_PROFILE.md`:
   - If the journal accepts LaTeX (e.g., `LaTeX`, `.tex`, `elsarticle`, `sn-jnl`, `IEEEtran`, `Overleaf`), **LaTeX is mandatory** at `stage_submission`.
   - If the journal is explicitly Word-only (`Word only`, `DOCX only`, `LaTeX not accepted`), the upgraded Word (DOCX) path runs instead.
   - If the accepted format is not recorded, `rosctl check latex-submission` **fails** and names the line to add
     (`- Accepted formats: ...` in `JOURNAL_PROFILE.md`). Until v4.1.3 it passed without checking anything.
2. **Official Publisher Templates Only (`submission/template/` + `submission/TEMPLATE_SOURCE.csv`)**:
   - Catalog (`rosctl template list`): `elsarticle` (Elsevier / CTAN), `sn-jnl` (Springer Nature), `IEEEtran` (IEEE / CTAN), `mdpi`, `frontiers`, `plos`, `wiley`, `tandf`.
   - Install from an official downloaded archive or local pre-installed template cache:
     `rosctl template fetch elsarticle --from /path/to/elsarticle.zip`
   - Records `publisher,template_id,source_url,version,file,sha256,retrieved_utc` in `submission/TEMPLATE_SOURCE.csv`.
   - `verify_template_source()` (`rosctl template verify`) **hard-refuses** any unregistered, tampered, or hand-invented look-alike `.cls`/`.bst`/`.sty`/`.clo` file.
3. **Faithful Markdown -> LaTeX Conversion (`rosctl export-latex`)**:
   - Exports `submission/out/manuscript.tex` from checked `manuscript/*.md`, `submission/TITLE_PAGE.md`, `submission/HIGHLIGHTS.md`, `ledgers/FIGURE_MANIFEST.csv` (single-source captions), and `refs/refs.bib` (filtered to cited entries ONLY in `submission/out/references.bib`).
   - Supports `elsarticle` `\begin{frontmatter}` / `\begin{highlights}` / `\affiliation`, `booktabs` tables (`\toprule`/`\midrule`/`\bottomrule`), display & inline equations, flat vector figures (`\includegraphics[width=\linewidth]{flat_name.pdf}`), and strips internal `[Source: ...]` tags.
4. **Aries Editorial Manager / Production Manager Compliance (March 2025 LaTeX Guide)**:
   Verified directly against the March 2025 Aries Systems EM/PM LaTeX Guide (TeX Live 2024):
   - **Flat folder only:** zero subfolders inside the LaTeX submission directory; zero `/` or `..` inside `\includegraphics`.
   - **Reserved names blocked:** `CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9` (with or without extension).
   - **Filename hygiene:** letters, digits, `_`, `-`, and at most **one dot** (blocks `fig.1.eps` and spaces).
   - **Unique basenames:** no two submission files share the same stem with differing extensions (e.g., `fig1.pdf` + `fig1.png`).
   - **Graphics:** `.tif`/`.tiff` blocked in `\includegraphics`.
   - **Security/build:** shell-escape packages (`minted`, `\tikzexternalize`, `\write18`) blocked; requires `%!TEX TS-program = xelatex` on line 1 when `fontspec`/`xeCJK` is used, and `% !BIB TS-program = biber` when `biblatex` uses `backend=biber`.
   - **Upload sequence:** writes `UPLOAD_ORDER.txt` matching EM's 7-step upload order.
5. **Compiler & Log Verifier (`--compile`, `parse_latex_log`)**:
   - Runs `latexmk -norc -no-shell-escape -pdf -interaction=nonstopmode -halt-on-error` (or `-xelatex` when declared), blocks `.latexmkrc`/`latexmkrc` files, rejects leading-dash filenames, and scans `.tex`/`.cls`/`.sty` for `\write18`, `\ShellEscape`, `\input|`, and `\openin`/`\openout`.
   - If TeX Live / `latexmk` / `pdflatex` is not installed on the host, returns exit code `2` with an explicit install hint — **never fakes compilation**.
   - Strict `.log` verifier blocks any `! ` LaTeX error, unresolved reference/citation, `Overfull \hbox` exceeding `10.0pt`, stale `manuscript.log` (older than `manuscript.tex`), `manuscript.pdf` without `manuscript.log`, or missing `manuscript.log` when a TeX compiler is installed on the host.
   - Also blocks a missing character (TeX drops it and still exits 0), an overfull `\vbox`, and a table or figure taller
     than the page; LaTeX font warnings and BibTeX warnings are shown.
   - **The files you upload are what is tested:** `rosctl build-pack` compiles the pack alone in an empty folder, and every
     `.zip` with a `.tex` under `submission/out/` is unpacked, checked (no subfolders) and compiled by the gate.
   - **Not covered:** the LaTeX version of Overleaf or of the journal. Compile there too and read that log. (The one known
     case, the `\textsuperscript` font-size bug of LaTeX 2026-06-01, is worked around in every export.) Page layout needs eyes.
6. **Upgraded Word (DOCX) Path (`rosctl export-docx`)**:
   - Supports journal `submission/reference.docx` and CSL citation style, then runs `roslatex.polish_docx()` on `word/document.xml` to apply justified body paragraphs, centred titles/figures, and continuous line numbers whenever `REQUIREMENTS.csv` / `JOURNAL_PROFILE.md` calls for line numbers.
7. **Full Submission Pack (`rosctl build-pack`)**:
   - Assembles flat `submission/out/pack/` with `UPLOAD_ORDER.txt` and `HUMAN_SUBMISSION_PLAYBOOK.md`. **Q1 Research OS NEVER submits on the researcher's behalf.**
