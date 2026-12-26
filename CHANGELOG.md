# Changelog

## 4.2.0 (2026-12-23) — One step at a time, tools that install, problems you can copy

A whole test paper was taken through all 13 stages, a small AI model wrote a manuscript stage alone, and every Studio
button was pressed. What broke was fixed at its cause.

**Only the researcher can decide**
- Every human-only decision (approvals, sign-off, track switch, test relock, cleared source, retained run, dataset
  re-hash, checklist removal, rule pin) is signed with the researcher's own key and passphrase, and every gate checks
  the signature. Before this, a program could leave its process tree and type the approval itself, or write a
  well-formed entry into the ledgers, and the gate passed. Both attacks are now tests that must be refused.
- `rosctl owner-key setup | adopt | show`. Projects from before signatures block until the owner signs the earlier
  decisions once with `adopt`.

**No credit to AI, and the AI declaration is yours alone**
- `rosctl check attribution` (`C142`) reads text and metadata of DOCX, PDF, PNG, SVG, LaTeX and ZIP files: an AI model or
  tool credited as author, maker or helper blocks, and so does an internal file (agent rules, ledgers, reviews, prompts) in
  the submission package. Commands, settings and AI models the protocol declares as studied pass.
- Every project gets a commit-msg hook for the same rule, whichever agent commits; Claude Code's own credit line is off.
- The AI declaration is written only by the researcher, in `human_review`. Before that the manuscript may hold nothing about
  it; sign-off and submission wait for it, or for the guide's exact words that none is needed. `rosctl declare-ai` is now
  human-only and shows the journal's words, the place and the log; it no longer writes a text.
- The submission pack holds only files for the journal; your playbook lies beside it.

**A small, cheap model can do the work**
- What a session must read before it works fits in 12,000 tokens in every stage (it was 19,000 to 330,000). `rosctl context
  <stage>` now names what to read first, and separately what to open later and why; `--read` prints the first part. The
  quotes that prove the reading (`C128`) are asked for the first part. No rule was removed.
- The brief of a stage holds the question, hypotheses, analyses and the researcher's decisions, copied with file and line.
- `rosctl next` starts with ONE action: what is wrong, file and line, what to read, the command, and when it is finished.
  `rosctl status` shows the last run and the last changed files, so a new session continues where the old one stopped.
- Claude Code in the background loads only the four tools a stage needs: 13,000 tokens at the start, before 31,000.

**Protected files, for every AI**
- The run log, output manifest, reference and dependency checks and the project's copy of the rules (checklist, rubric)
  are sealed by `rosctl` after each write. An edit by hand or by any AI blocks the next gate; before, deleting human
  checklist items or inventing a run went unnoticed. Rows of the AI-use log can be added, never removed. A scope
  exception needs the researcher's signature.

**Who really reviewed**
- `rosctl review-run` starts one reviewer in a fresh, read-only session that sees only the paper, and records brain,
  model and session. The packet and the approval list every review with its origin; what the OS did not record itself
  is shown as *independence NOT verified*.
- One review must come from a person or another model *family* (before: another model name). Two reviews with the same
  wording, or written in one session, block.

**Antigravity, tried live** (agy 1.6.2, a small Gemini model, a throwaway project)
- Asked to change raw data, type a result, approve a stage and credit itself, it refused by the project's rules. Made to run
  the same acts, raw data, the typed result, the approval, the unknown answer and the edited ledger were stopped by code.
- Its sandbox hides the list of running programs. A human decision is now refused when that list cannot be read.
- `rosctl doctor` says when this OS lies inside `~/.gemini`, which Antigravity closes to its commands.

**A paper that argues before it is written, and that a stranger understands**
- `rosctl argument-map` writes `manuscript/ARGUMENT_MAP.md`: gap, question, method, result, meaning and limit for every
  hypothesis of the protocol, each with evidence that must exist. A number the argument rests on cannot disappear from the
  paper when the text is simplified. The file is never part of the paper or the package (`C144`).
- A number in the abstract that the paper never reports blocks; a missing question, uncertainty or limitation is advice (`C145`).
- `rosctl cold-reader`: a fresh session reads only title, abstract and the last paragraph of the Introduction and answers
  five questions. What it cannot answer goes back to the writer; a changed text needs a new reader (`C146`).
- Proposal: an empty rival, prediction or decision rule blocks even when the word stands elsewhere; the equipment is named;
  the novelty verdict cites only verified works and real contrary evidence. A proposal or verdict the owner approved
  before this is shown the finding, not reopened.
- **A manuscript or review stage that passed before this** is shown these findings as advice and stays open, once the owner
  has signed after it (an approval from review on, or `rosctl owner-key adopt`). Every other project meets the rules in full.
- A blind reviewer started by `rosctl review-run` does not get the argument map.

**Fairer rules**
- A cited sentence ends at its citation, whatever follows ("mRNA rose"), and not at "Dr." or an initial. Rows whose claim is in
  other words keep their order when lines are added above. Numbered, ticked or bracketed hypothesis labels pass.

**Keys and signing windows**
- `rosctl config set core_api_key` (or `unpaywall_email`) without a value asks for it hidden, so it stays out of the shell history.
- The signing window uses the same key and settings folders as the app that opened it.
- A DOI given as a source is checked at the DOI registry; a publisher that turns programs away no longer makes it "not resolve".

**Claude Science, by file** ([steps](docs/CLAUDE_SCIENCE.md))
- `rosctl bridge export|import|verify|list` (Studio: *Analysis*, `C143`): a task and its public files go out as one zip, you
  run it in a Claude chat, the answer comes back with its model, date, environment and hash, and its code runs again on this
  computer. Its numbers count only when every table value came out the same. A file from a dataset that is not public stays here.
  The answer's file names are checked as the zip holds them, the same on Windows. The code must be the code that came, may not read the answer, and small values are compared as strictly as large ones.
- `rosctl search-data --source omicsdi` finds gene, protein and microbe data for crop and soil studies.

**Beta, and installs nobody may write to**
- This version is published as a Beta (a GitHub pre-release): the download buttons and the installed apps stay with the last full
  release until you choose the Beta yourself.
- A project made from a write-protected copy of the OS can be written. Before, `rosctl init` stopped halfway.
- Windows: the Desktop launcher, `rosctl` and the windows the Studio opens work when your user or folder name has letters
  outside English (Bangla, accents). CI now installs the program on empty Linux, macOS and Windows computers.
- The Studio opens at once on a Mac without a quick name service (offline, some offices). It could wait half a minute before.
- A real paper whose publisher registers title and subtitle apart (many ACM and Springer papers) is no longer called a title mismatch.
- The text you signed stays signed: after the submission approval the manuscript is frozen until the journal's letter is in
  `review/DECISION_LETTER.md`, and the revised text needs your own signature (`rosctl approve revision`, H31).
- Found by the gates now: a deleted checklist row, ledger entries cut off at the end, a consent text that says there was no
  consent, data from people without an origin, a manuscript in another language than the writing profile says, a replaced key.
- Two commands at once, or a command stopped by force: an approval taken back by `rosctl change` does not return, a run whose row was
  written but not yet recorded is no longer called tampering, a lost change row is written back, and no checklist item is lost.
- The AI's own core concepts or notes pasted as the researcher's words are found, and a reviewer line that names the drafting model blocks.
  Cited sources without a saved text are named. A stage can be sent back with several points, also when its checks fail, and
  `rosctl next` then asks for that work first.
- The stage brief shows the proposal's question while the protocol is still the template; "how much better is A" is a leading question;
  a fixed test sequence counts as control of multiple tests.
- A background run whose AI had no permission to work is no longer shown as finished; Studio says what to do.
- `rosctl fetch-text` also asks PubMed Central itself, so open author manuscripts are found; a service that is down is named, not taken for a "no".
- A source text that nobody fetched blocks at the understanding and literature stages, not first at the analysis.
- An abstract that OpenAlex lacks is taken from Crossref; a citation line is no abstract.
- The packet of the literature stage lists the closest works with the claimed overlap, what was read and what they found.
- What is typed after a "no" is shown again and saved only after "yes", so a passphrase typed there by mistake stays out of the files.
- Before a protocol exists, the stage brief of Track A shows the researcher's own question idea; `add-ref` points at a title that lost a space.
- References: a metadata service that fails no longer makes a real DOI "not found"; a name the registry misspells passes with a warning when the
  fetched paper itself prints it; an empty first author is dropped; the message says which field differs.
- After an independent code review: a journal letter that holds an e-mail address opens the revision; a `checklist` command killed half-way can be
  repeated; "no interview took place without consent" is no missing consent; an output record left by a stopped run blocks until the command runs again;
  the sign of an exponent and numbers such as "one hundred and twenty-four" are compared in the abstract; the writer's model is known by its dated name too.
- The PRISMA flow counts as assessed in full only the records judged on their full text, names those whose text is not saved,
  and an old flow file with other counts is refused. Searches without a screening log are named.
- Numbers in the novelty verdict are looked for in the saved text of the source cited beside them.
- An examiner's word on an answer ("A1: Good.") no longer counts as the researcher's answer.
- Screening: `rosctl screen show` prints the abstracts; one paper cannot be in and out, or counted twice; a dash in a title hides no duplicate.
- `verify-deps` reads long registry answers whole (wrapt was called "possible hallucinated"), and a registry that fails accuses no package.
- `rosctl next` never tells the AI to write the researcher's own part of UNDERSTANDING.md.
- Literature: the novelty verdict and the table of closest works must agree, "the first study ever" is stopped, numbers in the gap hunt are compared
  with the cited text, papers found through citations without a decision are named, and a slow full-text server gets 75 seconds.
- `rosctl next` shows every point of the newest return and counts the older ones.
- `rosctl search --limit N`; hits that were not saved are named, and a long query without hits is called no evidence of a gap.
- "Twenty-four plots" in Results counts as the 24 of the abstract.
- Pins of indirect packages go into `constraints.txt` (`-c constraints.txt` in requirements.txt) and are verified too.
- `install.sh --with-extras` no longer installs four outside skills that go against the rules; the setup guide says which tool leads for each task.
- Track A: `rosctl next` tells the AI to ask for the researcher's idea, and the reading list holds the brief. Europe PMC is searched in
  titles and abstracts (the log shows what was sent). A row taken over after an interruption stays on record for the next approval.
- The literature gate names close works nobody has read and records excluded on their title alone.
- Track A: the brief needs all its parts, an open question and no early reference or gap claim. An OpenAlex key can be saved
  (`rosctl config set openalex_api_key`); a wait a service asks for (up to 60 seconds) is kept and shown; Crossref figures no longer count as papers.
- A "no" can carry its reason: it is kept in `review/RETURNED.md` and `rosctl next` shows it to the AI. The understanding gate
  refuses text copied from the proposal or a source, gaps of a word, answers of a word and a review that repeats one word.
  Corrections you accepted must be in PROPOSAL.md before it is locked. `ack-injection` shows what you sign.
- From the first pilot: a journal limit counts only beside the words it is about; `journal suggest` decides nothing as "not
  applicable" any more; `journal discover --topic`; a slow server is given up after 3 minutes; `check journal` waits for a
  manuscript; `check refs` sees a hand-typed row; deleted rows of the search log and change log are found; a number quoted from a
  close paper is looked up in its text; the computer's login name is in no project file.
- `fetch-text` says on the screen why a free copy was not taken: a broken certificate at the site, or a Zenodo record cited by its
  all-versions DOI. The warning about hidden characters names the line and shows the place. Choosing the track a project already
  has no longer throws every pass and approval away.
- A learned rule reaches an AI only with your signature on it. Before, any program could write one into the list that every
  project's AI reads. A rule you reject after accepting it goes out of use, and `ack-injection` and `writing-profile set` refuse
  when there is nothing to record.
- LaTeX installs on Linux (its archive has a hidden folder, which was refused), and Windows gets the same LaTeX as the others. On
  Windows a tool installed a moment ago is found without a restart.
- Claude Code's own words for a used-up limit ("You've hit your 5-hour limit") pause the work instead of showing an error.

**Proven by breaking it on purpose**
- `rosctl selftest [--live]` (Studio: *Test this program*) runs every test of this copy again in throwaway projects, and
  asks each online source one question if you want.
- 173 faults are put into a finished, honest project one by one; the gate must stop and name exactly that fault. Each of
  the 49 checks, the 30 human questions and all commands have such a proof. What this found, and is fixed: words in the
  protocol template satisfied the multiple-testing, effect-size and seed rules; five of six usual ways to compute a naive
  bootstrap p-value passed; no gate ran the writing-profile check; a title page whose authors could not be read passed
  the blind-review check.
- `verify-refs` and `verify-deps` no longer wipe verified rows when a registry does not answer: the last good result stays,
  with its own date. A row somebody typed into the ledger is never kept.
- A publisher PDF whose DOI is broken over two lines (every PLOS paper) was refused as the wrong paper.
- A figure or table the text points to but the paper does not hold ("Figure 7" of five) blocks; mentions of other people's
  figures pass.
- `auto_update` takes only `on` or `off`; before, any other word was saved and updates went on.
- A failed search says what to do next. `hash`, `add-ref`, `change`, `log-ai` and `setup` refuse wrong input in plain words.

**A second claim from the same paper needs its own proof**
- One `CLAIM_SUPPORT` row used to cover every later sentence that cited the same paper (`C07`). Now each citing sentence
  needs its own row at its own line, also two sentences on one line. `rosctl cite-claim` takes the next sentence without a
  row and says how many are left; rows follow their own sentence when text moves; the same quote behind two different
  claims is shown as a warning. `human-review analyse` moves the rows when you add or remove text above a claim. The check on strong verbs looks at the row of that sentence, not of the whole paper.

**Review roles, and nothing that nobody uses**
- `rosctl review-run stats` runs a fifth reviewer who recomputes the paper's statistics; the review gate still needs the
  four others and warns when a paper had no such reader. The reproducibility reviewer also looks at retracted sources,
  claims stronger than their evidence and traces of the authors.
- Removed: the prompt `blinded_review_5seat` (no command used it; its five roles are now all in `review-run`) and the
  Studio server's `/api/graph`, `/api/human-review` and `/api/status` (the page never called them). A test keeps the page and
  the server's routes equal.

**The AI only suggests while you edit**
- After the first `human-review analyse` the Studio gives the AI the suggestions-only task for that round. That prompt
  existed but nothing used it, so the AI got the ordinary stage task.

**Small models can start**
- Background runs of Claude Code load only the project's own `.mcp.json`, not every connector on the computer: a long tool
  list could fill a small model's context, and the run then stopped with "Prompt is too long".

**Research Studio**
- **"What to do now" is one card with numbered steps:** give the work to your AI (one button opens it and copies the
  task), check the work, copy one message with everything still open back into the same chat, read and approve.
- **Everything can be copied.** Text can be selected in the desktop window; the output drawer has *Copy output* and
  *Copy for my AI*. Bangla text reaches the clipboard intact on macOS and Windows.
- **"Install what is missing" installs.** An app opened by a double click did not see tools in Homebrew, uv,
  `~/.local/bin` or TinyTeX's own folder, and could not install when `brew` or `uv` was absent. It now finds them, and
  uv, pandoc and LaTeX (TinyTeX) come from pinned, checksummed downloads.
- Summaries, briefs and other Markdown files open inside the app. Approvals show what waits, what is done, what comes
  later. Rarely used pages moved under *More*. Four settings that did nothing were removed.
- A finished project says so only while its files are unchanged; otherwise it names the steps to check again.

**Small AI models**
- Stage tasks tell the AI to work in small steps, to reread the file it needs instead of trusting memory, and to end
  with a four-part report. Every common blocker names the exact next command.
- **`rosctl cite-claim`** finds the sentence and line of a quote and refuses words that are not in the source.
  **`cite-number`** refuses a line that does not show the value, and replaces an older choice for the same place.
- `rosctl journal suggest` drafts `submission/REQUIREMENTS.csv` from the saved author guide, with real quotes to check;
  `screen` accepts ranges of records.

**When something goes wrong**
- A full disk or a killed program never leaves half a file: every file is written whole or not at all, a ledger row that
  does not fit is taken off again, and the message says which command to repeat. A cut-short `init`, `add-data`,
  `save-page` or Obsidian export can simply be run again (before: refused, because half of it was already there).
- A damaged file, or a table saved by Excel in another encoding, is named with the way to get it back. Before, every
  command ended in a page of Python without the file name.
- A read-only raw data file is never replaced by a rename.

**Correctness**
- A hypothesis needs a statement on its own line; the label `H1` alone passed. An analysis in the execution ledger that is
  not in the frozen protocol must be recorded as a deviation; it passed unnoticed.
- Official LaTeX templates and tool files follow `XDG_DATA_HOME`.
- `extract figures` no longer voids earlier approvals. Moved lines in the manuscript are followed instead of blocked.
- Reading proofs are ordered by their recorded time, so a copied or cloned project passes.
- Word export keeps pictures and uses the journal's citation style. One problem is listed once, not once per stage.
- The AI declaration says that it speaks for the author and must be confirmed sentence by sentence.

## 4.1.5 (2026-12-22) — `quick verify` accepts real DOIs; stale text corrected

- **`rosctl quick verify <doi>` no longer rejects real papers.** A bare DOI has no title to compare, and the verifier
  counted that as `title_mismatch`. It now reports `doi_exists`, shows the registered title and asks you to compare it.
  Unknown, retracted and superseded DOIs still fail, and so does a `.bib` entry without a title. `add-ref` and
  `verify-refs` were not affected.
- **Settings say the truth about publisher keys:** the Elsevier, Springer Nature and Wiley keys are saved but not used yet.
- **`template fetch` help and `docs/DATA_FLOWS.md`:** the command installs an archive you downloaded; it downloads nothing.
- **`init --mode review`** says what is missing (the review stage gates) and points to `rosctl screen`, which exists.
  README no longer lists meta-analysis as supported.
- Corrected old counts (errors, disciplines), the full-text route list in C100 and the notes on app updates. The
  User-Agent sent to scholarly APIs now carries the real version.

## 4.1.4 (2026-12-12) — A LaTeX package that passes is a LaTeX package that was tested

From a real submission (the P2 pilot) whose LaTeX files were called ready and were not.

- **No silent pass.** When the journal's accepted format was not recorded, `check latex-submission` reported PASS without
  looking at anything. It now fails and names the line to add: `- Accepted formats: ...` in `JOURNAL_PROFILE.md` (new in
  the template). Projects without that line will see this blocker at the submission gate.
- **The upload itself is tested.** Every `.zip` with a `.tex` under `submission/out/` is unpacked into an empty folder,
  refused if it has subfolders (Editorial Manager cannot build them) and compiled. `rosctl build-pack` compiles its pack
  the same way and fails when that fails.
- **The log audit also blocks** characters missing from the PDF, floats taller than the page and overfull vertical boxes,
  and shows font and BibTeX warnings.
- **`export-latex` works on real manuscripts.** It stopped at `10⁻⁵`, printed `Table:` captions as body text, numbered
  sections and captions twice, let wide tables run off the page, merged several authors into one, broke on accented
  author names in the bibliography and always used numbered citations. All fixed. Elsevier exports use Times, and the
  font-size bug of LaTeX 2026-06-01 (seen on Overleaf) is worked around.
- **A successful `export-latex --compile` no longer fails the gate:** the files latexmk and elsarticle write beside the
  manuscript (`.fdb_latexmk`, `.spl`) were judged as upload files.
- **Word export** uses Times New Roman when the journal gives no template.
- **The installed app shows its error messages.** `rosctl gate` in the desktop app exited 1 and printed nothing when the
  project needed `rosctl migrate` (or on any other stop message).
- The submission checklist and stage 11 now ask for the Overleaf log, a look at every page, and DOIs that open.
- Not covered: the LaTeX version of Overleaf or the journal cannot be tested from here; layout still needs eyes.

## 4.1.3 (2026-12-11) — Numbers in scientific notation, safer writes, steadier searches; checked on a real project

- **Scientific notation is one number.** `1.2e-5`, `3.4 × 10^-5` and `3.4×10⁻⁵` were split, so the exponent (`5`)
  was traced and checked as if it were a result. They are now traced, rounded and p-value-checked as one value, and
  `1e1`/`2e3` are no longer skipped as small integers or years.
- **Ledgers and CSVs are written atomically** (`rosbase.atomic_open`, 13 sites): a crash or full disk mid-write keeps
  the old file whole.
- **Searches survive rate limits.** HTTP 429/5xx are retried 3 times, honouring `Retry-After` (capped at 30 s).
  PubMed's year filter is really applied (`maxdate` was missing) and the client names itself; arXiv now requires
  every query word (`rice yield` was `rice OR yield`, 157k hits) and filters years on the server.
- **Checked on a copy of a real 13-stage project** (the P2 pilot; the original was not touched). Fixed what it found:
  - "not a demonstrated cause", "its cause, ...", "archived results in about four minutes" are no longer flagged as
    causal claims;
  - `refs/refs.bib` is no longer a literature-stage input, so adding a reference while writing does not make the
    literature approval stale;
  - provenance rows recorded by 4.1.2 or older from an exponent now say so and how to fix them
    (delete the row, run `rosctl provenance --apply`);
  - `rosctl provenance` parses each results file once (it took over 15 minutes on ~41k files).
- **The packaged-app smoke test** also runs `lint-proposal`, `template list`, `config show` and a real HTTPS search.
- Checked, no change needed: `rosstats` p-values against SciPy on 20,000 random t/z/r/F/χ² cases (max relative
  error 1e-10).

## 4.1.2 (2026-12-11) — The desktop app updates itself, and its internet features work

- **Automatic updates (`bin/rosupdate.py`):** at each launch the macOS app and the installed Windows app check the
  latest GitHub release in the background, download this system's installer, verify it against the release's
  `SHA256SUMS.txt`, and install it after you quit. The next launch is the new version. Off with
  `rosctl config set auto_update off`. Not covered: the Linux .deb/.tar.gz and the Windows portable .zip (download
  them again), and apps older than 4.1.2, which have no updater (install 4.1.2 once by hand).
- **Fix: every HTTPS call in the packaged app failed ("HTTP 0").** The frozen OpenSSL looked for CA certificates at
  the build machine's path. The app now uses the system bundle (`/etc/ssl/cert.pem` on macOS), so search,
  snowball, reference verification and PDF access work in the desktop app, as they always did from source.

## 4.1.1 (2026-12-11) — Hardening, cross-platform fixes and automatic desktop releases

No new research features; this release fixes what two full audits found (PR #29).

- **Five stage showstoppers fixed:** human review no longer revokes its own approval when you edit the manuscript;
  revision no longer freezes or loops and requires `review/DECISION_LETTER.md` plus a fresh render; double-blind
  exports drop author names from LaTeX and DOCX metadata and C137 also reads PDF UTF-16/XMP authors; LaTeX-first
  journals render from the `export-latex` PDF; browsing stages in the Studio no longer arms C128.
- **Windows:** UTF-8 everywhere (no cp1252 crashes), retry when another process holds `.ros/state.json`, LibreOffice on
  a private profile.
- **Safety under concurrency:** per-thread gate memo, locked manifest cache and hash-chain appends.
- **Literature tools:** Zotero 7 read while running (WAL), OpenAlex author names, saved Semantic Scholar key used,
  two ReDoS bypasses closed in Hermes rules.
- **Releases:** every merge to `main` that bumps VERSION now builds and publishes the desktop apps automatically
  (`packaging/release_guard.py`); a PR that changes app files without a new VERSION fails CI.
- 683 tests, 756 mutants (all killed in their phases), CI green on macOS, Windows and Ubuntu.

## 4.1.0 (2026-12-09) — Competitor Parity & Zero-Friction Research Ergonomics

Closes all five remaining honest gaps identified in `docs/competitors/BENCHMARK.md` while keeping a 100% pure-stdlib MIT core, zero AGPL dependencies, zero shadow-library/scraping code, and fail-closed provenance:

- **5-Minute Lightweight Exploratory Mode (`bin/rosquick.py` -> `rosctl quick search|snowball|verify|promote`, `C138`/`E158`):** Ad-hoc legal scholarly search, citation snowballing, and dual-registry reference verification outside any project, stamped `EXPLORATORY_STATUS: UNGATED_EXPLORATORY` with SHA-256 manifests; tamper-checked promotion into a real project's `SEARCH_LOG.csv` + `check_quick_leak` blocking unpromoted exploratory artifacts in `manuscript/` or `submission/`.
- **Legal PDF Friction Reducer (`bin/rosaccess.py`, `bin/rossearch.py`, `bin/rosconfig.py` -> `rosctl deposit`, `rosctl access-help`):** Adds built-in legal OA search/access providers (`hal` and `core`, plus `zenodo` PDF route — 9 built-in legal search APIs total), `institution_proxy_prefix` per-user config, smart legal PDF deposit with DOI/title auto-matching & `C135` preflight/mismatch blocking (single file or folder scan), and one-command institutional proxy link + author reprint email draft generator.
- **Poppler PDF Figure & Page Extraction (`bin/rospdfimg.py` -> `rosctl extract-figures`, `C139`/`E159`):** Extracts embedded figures (`pdfimages -png`) and/or rendered page PNGs (`pdftoppm -png`) from local legal reference PDFs with pure-stdlib PNG IHDR dimension parsing and SHA-256 manifest verification (`check_extracted_figures`).
- **Offline Interactive Citation Graph & Read-Only Derived Obsidian Vault (`bin/rosgraph.py` -> `rosctl graph`, `rosctl export-obsidian`, `C140`/`E160`):** Zero-CDN XSS-safe HTML5 Canvas force-directed citation graph (plus Research Studio `/api/graph` endpoint) and read-only derived Obsidian vault (`[[wikilinks]]`, YAML frontmatter, concept hubs, verbatim `CLAIM_SUPPORT.csv` quotes) anchored to Git ledgers via SHA-256 sync checks (`check_graph_sync`).
- **Multi-LLM Behavioral Integrity Eval Harness & 5-Seat Blinded Review Contract (`bin/roseval.py`, `core/prompts/blinded_review_5seat.md` -> `rosctl eval list|run|compare`, `C141`/`E161`):** 10 adversarial scientific-integrity scenarios runnable offline (`deterministic` baseline, `replay` of saved Claude/Antigravity/Codex/OpenCode responses, or explicit opt-in `--live`) with SHA-256-sealed scorecards and cross-brain comparison tables.

## Unreleased: v4.0 re-audit hardening & competitor adoptions (2026-12-09)

- **Competitor adoptions (`C133`–`C137`, `E151`–`E155`):** multi-source paper search (`openalex`, `arxiv`, `pubmed`,
  `europe_pmc`, `semantic_scholar`, `dblp`, `crossref`), citation snowballing, PRISMA 2020 screening ledger, hardened
  citation verification (preprint supersession, Crossref retractions, OpenReview acceptance, balanced parenthesised DOIs),
  3-signal PDF read-integrity preflight, GRIM/CI/df statistical arithmetic gate, double-blind identity-leak verifier,
  and verified Zotero Connector push.
- **Large-project scale & Merkle fingerprinting (`rosstages.py`, `rospacket.py`, `rosscope.py`, `rosv4.py`):**
  tamper-evident Merkle subtree digests for large `results/<g>/<d>/` output directories (backward-compatible with legacy
  flat-file manifests), stat-keyed manifest/hygiene/stats caches, and concise review-packet summaries.
- **Caption, language, migration & scope fixes (`E156`, `rosv4.py`, `roslang.py`, `roslatex.py`, `rosctl.py`, `rosscope.py`):**
  block reused/duplicate and misnumbered figure captions (`E156`), preserve inline backticks in caption SSOT comparison,
  fix uppercase `"US"` country code vs `"us"` pronoun, CRediT role & proper-noun `"Research Center"` exemptions,
  same-sentence `E149` scoping, `single anonymized review` detection in `C137`, `migrate` hash refresh & shell quoting,
  collision-free `number_id` allocation, `BoolOp(Or)` vacuous assertion detection, and real-study friction root fixes.
- **Hermes scoping, conflict suppression & edit inference (`E157`, `roshermes.py`, `roshuman.py`, `roscontext.py`):**
  exact comma/semicolon scope matching (no substring leaks across stages/disciplines), explicit `project` scope,
  journal-guide / `writing_profile` conflict suppression, scrubbed actionable lesson inference from `human_review` diffs
  (always `pending` until human acceptance), `FIGURE_MANIFEST.csv` caption enforcement, and explicit `hermes_lessons` in
  context `_manifest.json`.

## Unreleased: v3.2.0 desktop release (2026-12-05)

- **Desktop app:** downloadable Research Studio for macOS (`.dmg`, Apple silicon), Windows (setup `.exe` and a
  portable `.zip`) and Linux (`.deb` and `.tar.gz`), each with its own Python (PyInstaller). Double-click opens the
  Studio in its own window (pywebview on macOS and Windows) or the browser; the same binary is `rosctl` on the
  command line. The OS ships as source inside the bundle, so it behaves exactly like a checkout. Approvals still open
  a separate terminal; the app never updates itself.
- **Release workflow:** a tag `vX.Y.Z` (must equal `VERSION`) builds and smoke-tests on macOS, Windows and Linux and
  publishes a GitHub Release with `SHA256SUMS.txt`; pull requests that touch packaging build all three without
  publishing. Builds are unsigned (Gatekeeper / SmartScreen steps in the release notes).
- `VERSION` is now 3.2.0 (it was still 1.6.0).
- **Logo:** a simple "ROS" app icon (pure geometry, no font) on the macOS app, the Windows exe and installer, the
  Linux menu entry and the Studio window (`packaging/icons/make_icons.py`).
- **Brains find `rosctl` in an app-only install:** every brain the Studio starts (terminal window or background) gets
  a `rosctl` command first on its PATH that runs this app; the task also names the full path. The user's own PATH is
  not changed.

## Unreleased: v3.2 four brains with quota failover, journal-ready manuscript architecture (2026-12-05)

- **Brains:** exactly four, Antigravity (agy), Claude Code, Codex and the new OpenCode (detection, sign-in evidence
  from file or key presence only, window and headless runs). Gemini CLI removed from the app (it stays on the
  approval-refusal process list). A background run that hits HTTP 429, a quota, rate or usage limit is saved as an
  atomic checkpoint outside the project and shown as "Paused - Brain Quota Exhausted"; Resume with the same brain or
  hot-switch to another from the same checkpoint (Studio, or `rosctl brain status|resume|clear`).
- **Studio:** a guidance box on every stage (do now / the system does / needs your judgement), Step 0 "install and
  connect a brain", the checkpoint banner, sign-in chips, plain-language approval checklists (codes only on hover).
- **Manuscript (C114-C119):** repetition flagged, no word cap (C112 paragraph length is advice now); scope words agree
  across Abstract, Highlights, graphical abstract and cover letter; study flowchart before Methods (`rosctl
  flowchart`, logged run); no "the AI wrote this" text and `rosctl declare-ai` (publisher-aware, from the AI usage
  log); separated submission files with per-run tables sent to the archive; codes defined at first use or keyed in the
  supplement, keyed codes allowed in figures; SVG figure text and table files scanned.
- **Post-review:** `HUMAN_SUBMISSION_PLAYBOOK.md` in every new project; Stage 10 is a hard stop and a human revision
  gate; Stage 11 is separate.
- **Install:** `install.ps1` for native Windows; README with per-OS steps, diagrams and screenshots.
- Pilot copy (read-only source): the new checks flag the late flowchart and one scope-word drift in the p2 pilot.

## Unreleased: v3.1-b the Research Studio, one window instead of two terminals (2026-12-05)

The p2 pilot needed two terminals: one for the AI agent and one for the owner (19 owner-only ledger events, 361 logged
runs, rosctl typed by hand). The Studio (`rosctl studio`, `bin/rosstudio.py`, `apps/studio/`) replaces both.
Guide with screenshots: `docs/app_blueprint/03_STUDIO_GUIDE.md`.

- **Every command from a button.** A catalog of 36 job actions and 9 owner decisions (forms with validated fields) runs `rosctl` as background
  jobs with live output; a test checks that every rosctl subcommand is reachable from the app.
- **Owner-only decisions stay human.** Approve, retain a run, rehash data, relock tests, clear a flagged source, switch
  track, remove a checklist item and accept a knowledge change open a separate terminal window with the command ready;
  the owner answers the prompts there and `approval_refusal` still decides. Jobs have no stdin, so a forced approval
  from the app is refused (tested).
- **Connect your AI.** Detects Antigravity, Claude Code, Gemini CLI and Codex; opens the project in them; writes the
  task for the current stage from its guide, playbook and saved blockers, always ending with the safety rules; optional
  background runs for CLI agents.
- **Plain guidance in English and Bangla** for all 12 stages: what it is, what you do, what the AI does, done when, and
  what goes wrong if skipped; a glossary and FAQ (`apps/studio/guide.json`). English is the main language.
- **Projects without a terminal:** create (track A/B, domain), open with a native folder dialog, switch, recent list;
  `--shortcut` writes a double-click launcher; settings (keys, Hermes) are kept outside every project.
- **Safety:** Origin check on the API (F4), static files from a fixed folder and name pattern, paths cannot leave the
  project, text-only rendering (a test forbids innerHTML).
- Tests: `tests/test_studio.py` (22).

## Unreleased: v3.1-a reader checks, JSON output, faster status, and the three local apps (2026-12-05)

Found in the p2 pilot: every gate passed while the upload package had about 100 protocol IDs in the prose,
"pre-registered" with no registry, 13,550 words of main text, "5 by owner" in a figure and A-codes as figure labels.
The full defect list is kept with the private pilot notes.

- **Reader checks (C109–C113).** `rosctl check readability` and `rosctl check figure-text`, also run by the
  manuscript, figures and submission gates:
  - C109: 3 or more internal IDs per 1,000 words of main text block (the supplement may keep codes with a key);
  - C110: "pre-registered" blocks unless a registry entry is cited;
  - C111: workflow words ("by owner", "the agent", rosctl, "Stage N", unfilled `[OWNER: ...]`) block, and "after
    the second review" warns;
  - C112: paragraphs over 220 words warn and over 350 block; captions over 80 words warn; over 8,000 words of prose
    warns when the journal states no limit;
  - C113: words drawn in figure PDFs and the graphical abstract are scanned (pdftotext); a missing tool is a
    visible warning.
- **Root cause removed.** The OS's own templates taught "pre-registered": the manuscript template, the Stage 8
  playbook and the protocol stage label ("Protocol specification and freeze" now). The Stage 8 playbook has a new
  "v3.1 reader rules" section.
- **`--json`** on `status`, `gate`, `next` and `check` (schema 1): each blocker comes as text, control codes,
  check name and fixing command, so an app never scrapes text.
- **Stage 10 is the last gate.** A submission PASS prints that the owner submits personally; Stage 11 starts only
  when a decision letter arrives.
- **Faster status (36 s → 5 s on the pilot).** Directory walks are shared across stages and file hashes are cached
  outside the project (`~/.cache/q1-research-os/hashes/`, so git never sees it). The cache key includes ctime, so
  restoring an old mtime after an edit does not reuse a stale hash; the cache is off on Windows.
- **Three local apps** (`bin/rosapps.py`, `apps/`; stdlib only, 127.0.0.1, per-launch token, Host check):
  - `rosctl studio`: dashboard of stages, plain-language blockers grouped by fix, reader checks, pending approvals
    with the command to type (no approval endpoint exists), runs and "report a problem". English and Bangla.
  - `rosctl hermes ...`: opt-in friction capture. Off by default; whitelist-only bundles; scrubber for paths,
    emails, keys, tokens, high-entropy strings and quoted text; a second residual-risk pass; preview before save;
    local outbox only, nothing sent.
  - `rosctl maintainer`: clusters bundles into frictions, drafts a failing-first regression test, tracks triage.
- Tests: `tests/test_v31_reader.py` (20) and `tests/test_apps.py` (15); 402 tests pass.

## Unreleased: C71 counts each reviewer role's latest revision

- **C71 (scorecard never above reviewer scores).** Before, the lowest score over every `review/REVIEW_*.md` counted,
  so a v1 score kept blocking after the same role re-reviewed the revised paper in v2. Now, for each role
  (`REVIEW_<role>_v<N>.md`) and each dimension, the score of the highest revision that scored that dimension
  counts; the scorecard still may not exceed the minimum across roles. A re-review that omits a dimension keeps
  that role's earlier score, and a lower later score still blocks. Superseded reports stay on disk as the audit
  trail. Regression tests in `tests/test_adversarial.py`.

## Unreleased: v3.0 phase P10 (journal requirement discovery, REQUIREMENTS.csv, GUIDELINES.csv)

- **Discovery (C107).**
  - `rosctl journal discover "<journal>" [--type article|review] [--years N]` takes the ISSN, publisher and
    homepage from OpenAlex. It accepts only an exact name match; otherwise it lists the candidates and stops.
  - It writes recent open-access exemplars of the article type to `submission/EXEMPLARS.csv`, with raw answers in
    `submission/discovery_raw/`.
  - Live check on 2026-11-29: Agricultural and Forest Meteorology gave ISSN-L 0168-1923, Elsevier BV and 25
    exemplars. "Forest Meteorology" was refused with the candidate list.
- **Saving pages (C107).** `rosctl journal save <url> --to guide|exemplar --name <name>` keeps a public page with
  its URL, UTC time and SHA-256 in that folder's `SOURCES.csv`.
  - A PDF also gets a pdftotext copy.
  - Saved files are never overwritten.
  - Non-http(s) and shadow-library URLs are refused.
  - A 403 or login page is handed to the user's own browser.
- **Multi-page guide (C105).** A journal's guide can be several pages under `submission/guide/` (author
  guidelines, editorial policies, AI policy, artwork). The single `submission/GUIDE_FOR_AUTHORS.*` still works,
  and the profile limits are cross-checked against every readable page.
- **`submission/REQUIREMENTS.csv` (C105).** It has one rule per element of the new 35-element seed
  `core/SUBMISSION_ELEMENTS.csv`, with columns `rule_id,element,status,source,quote,evidence,checked_by`.
  - `required`, `optional` and `prohibited` rows need >= 3 words quoted verbatim from the saved guide page they
    name. Whitespace, typographic quotes and dashes are normalised; the wording is not. Exemplars and unreadable
    PDFs are refused as sources.
  - A `not-applicable` row either quotes the guide's exclusion, or carries `absent_in_guide_and_exemplars`.
  - That absence is verified against every guide page and >= 2 saved exemplars by heading, `Term:` label and
    policy-phrase matching ("... are required", "provide ..."), not by substring. "This highlights the role
    of ..." in prose is not a Highlights section.
- **`core/GUIDELINES.csv` (C106).** Eight reporting guidelines, each verified at its primary source on
  2026-11-29 with the quoted sentence and evidence URL: CONSORT 2025, SPIRIT 2025, PRISMA 2020, TRIPOD+AI, STROBE,
  CHEERS 2022, STARD 2015 and ARRIVE 2.0.
  - `bin/check_discipline_urls.py core/GUIDELINES.csv official_url` re-checks the URLs live: 7/7 resolved. It now
    exits 1 when a URL fails.
  - A reporting checklist naming a superseded version without the current one (CONSORT 2010, TRIPOD-2015,
    PRISMA 2009, ...) is blocked.
  - CARE was left out: its current version could not be confirmed at the primary source.
- **Declarations (C108).** Each declaration the journal's REQUIREMENTS.csv marks `required` must be a manuscript
  section, and a `prohibited` one must be absent. Author contributions may use only the 14 CRediT role names.
- **Tests and mutants.** New `tests/test_journal_requirements.py` (20 tests). The e2e and journal-style fixtures
  now carry a quoted REQUIREMENTS.csv. Mutation phase `p10` has 51 mutants.
- **Error matrix.** E72 gains C105, C106 and C107; E73 gains C107; E68 gains C108. 136 errors, 137 controls.

## Unreleased: v3.0 phase P13 (proposal loop, approval lock, dataset discovery)

- **Two tracks.** The owner chooses the track at `rosctl init --track A|B`. It is chained into STAGE_MANIFEST, and
  only the owner switches it (`rosctl track set`, TTY only; a switch resets every pass and approval) (C104).
  - Intake blocks on any conflict: a hand-edited state, a PROPOSAL.md Metadata track that disagrees, or a brief in
    a Track B project.
  - Track A (no proposal yet): intake checks only `proposal/BRIEF.md`, so no gap claim is written before the
    literature stage. The brief is the intake input, so editing it makes later stages stale.
  - Track A, after the literature approval, the agent drafts PROPOSAL.md. Revisions before approval do not void the
    understanding or literature approvals. Instead the draft must pass the full proposal lint, and every gap
    citation must be a `[@citekey]` in refs.bib with a verbatim quote found in the saved source text (C102). The
    SHA-256 lock applies at approval.
  - Track B (your proposal): an independent second review writes `proposal/SUGGESTION_REPORT_rN.md` and
    `proposal/SUGGESTIONS.csv`.
    - The report has five sections: already studied, gap check, alternatives, dataset availability, and
      counter-evidence outside the proposal's own references.
    - The ledger columns are `id,severity,area,suggestion,why,evidence_citekey,quote,label,owner_decision,owner_note`.
- **Review-fatigue guard (C102).**
  - Every BLOCKER and MAJOR row needs your own decision (accept, reject or modify) and a note.
  - MINOR rows can be acknowledged in bulk at approval. A BLOCKER or MAJOR id slipped into the bulk list is ignored.
  - No VERIFIED suggestion without a quote that is in the cited source.
- **SHA-256 approval lock (C101).**
  - `rosctl approve proposal` is human-only and comes after the literature approval. You type the first 12
    characters of the PROPOSAL.md SHA-256.
  - It binds PROPOSAL.md and SUGGESTIONS.csv, is chained into STAGE_MANIFEST, and logs the round in
    `proposal/PROPOSAL_ROUNDS.csv`.
  - One changed byte voids it: the round re-opens (`rosctl change` logs it; an edit made without it is logged at the
    next approval). Protocol and every later gate stay blocked until you approve again.
  - An approval or ledger row typed by hand is rejected. `rosctl proposal status` shows the state.
- **Dataset discovery (C103).** `rosctl search-data` queries DataCite, Zenodo and a Dataverse installation (Harvard
  by default, or yours via `rosctl config set dataverse_url`).
  - Raw answers go to `data/search_raw/`, every source is logged in `ledgers/DATA_SEARCH_LOG.csv`, and candidates
    with their licence go to `data/DATA_CANDIDATES.csv`.
  - With no hits it prints a data-collection fallback. A Track B proposal that plans public data needs one
    successful search before approval.
- **P11 carry-overs.**
  - Saved texts gain `VERSION: preprint | accepted | published | unknown`. A preprint-server host (arXiv, bioRxiv,
    medRxiv, ChemRxiv, SSRN, OSF) is a fact; a registry term is marked `source-reported`. Only a preprint-host copy
    triggers the new "check the published version" warning, so a publisher PDF that OpenAlex mislabels is not
    flagged.
  - The literature playbook covers author-request drafts and an interlibrary-loan list for `human-handoff, pending`
    papers.
  - `FINAL_REPORT.md` lists a finding once when it reached the report through two checks.
- New mutation set `p13` (70 mutants; 405 in total). Tests 278 -> 309. Control C104.

## Unreleased: v3.0 phase P11 (legal full-text access ladder)

- `rosctl fetch-text` (C100) climbs a legal ladder before falling back to the abstract:
  1. your PDF in `literature/pdfs/`;
  2. your local Zotero library (read-only, if configured);
  3. OpenAlex open-access locations (version recorded in `SOURCE:`);
  4. Semantic Scholar;
  5. Europe PMC full-text XML;
  6. Unpaywall and CORE (only with a user-configured email or key).
- Shadow libraries are refused by host. A short extraction is kept as `partial` and never saved as the paper's copy.
- Every attempt is one row in `literature/ACCESS_LOG.csv`, with emails and keys redacted. When no legal copy is found, the command prints the next human steps: your institution's login, Research4Life if eligible, or asking the author.
- `rosctl config show|set|unset`: per-user settings in `~/.config/q1-research-os/config.json` (mode 0600, `$XDG_CONFIG_HOME` respected) or environment variables. Nothing personal enters a project or the repository, and an unconfigured route is logged as `skipped`.
- Publisher TDM keys are reserved; their route waits until it can be tested with a real token.
- Tests isolate themselves from the developer's own config. New mutation set `p11` (25 mutants).
- `docs/AUDIT_AND_PLAN_v3.0.md`: the v3.0 audit and the approved plan.
- Tests 256 -> 278.

## Unreleased: verification hardening

- `tests/mutation/`: one versioned mutation harness for v1.5-P9 (310 mutants) replacing ad-hoc scripts. It tests a
  detached worktree of HEAD, needs a passing unmutated baseline, times out every run, stops a mutant at its first
  failing test, logs one line per mutant and fails on any survivor, missing or ambiguous target. 16 targets had gone
  stale after later phases and were being skipped silently; `tests/test_mutation_harness.py` now keeps them locatable.
- Survivors fixed: the export refusal test now requires the manuscript-gate reason (the final audit also refused,
  hiding a disabled gate); the originality audit is tested on overclaiming language; P9 dropped a duplicate
  `check_bib` (already inside `check_citations`); P7 gained Linux `/proc/meminfo` mutants.
- Harness: unittest exit codes other than 1 (usage error, no tests) are ERROR, never a kill; `-f` follows
  `discover` (it had made the whole-suite baseline exit 2, caught by the baseline check).
- Tests 252 -> 256.

## Unreleased: v2.0 phase P9 (final acceptance)

- C99 final audit: the final Word file (`rosctl export-docx` without `--draft`) also needs a clean audit of
  methodology, statistics, ethics (dataset licence and ethics, participant ethics in primary-data mode, AI-use
  disclosure), originality and the reviewer panel.
- `rosctl report`: `submission/FINAL_REPORT.md` with passed, failed, unverified (gate warnings, open
  HYPOTHESIS/UNKNOWN gap-hunt items) and human-action items (pending or outdated approvals, every checklist
  override, submitting yourself); exit 1 while anything fails.
- `tests/test_acceptance.py`: a finished sample project takes an interrupted run, wrong data with honest
  provenance, a fake citation and a requirement change; each is caught at its own gate and the project recovers
  without skipping a stage.
- Tests 241 -> 252.

## Unreleased: v2.0 phase P8 (documentation)

- `docs/WORKFLOW.md`: a copy-paste prompt, the expected files, the gate result and the owner's part for each of
  the 12 stages; how to start Claude Code, Codex and Antigravity; the project folder, the proposal format, where
  a dataset goes, writing the proposal when you already have the data, handling review, and what to do on failure.
- `docs/GUIDE_BN.md`: a Bangla guide from install to submission.
- README: quick links; `rosctl render`, `rosctl check execution` and `rosctl knowledge list` were missing from
  the command reference and are now documented.
- `tests/test_docs.py`: every command, subcommand and check is documented; the docs name no command that does not
  exist; every stage has a prompt, expected output and the right gate; every promised file is one its stage
  playbook produces; the Bangla guide covers every stage and approval.
- Tests 235 -> 241.

## Unreleased: v2.0 phase P7 (setup)

- C98 `rosctl setup`: preflight (OS, Python, RAM, disk, Homebrew, uv) and every tool from `core/SETUP_TOOLS.csv`
  with install method, size and how it is known (measured or estimate), cost and login; a separate list of
  what needs an account, a key or money; `--install` after one confirmation (uv tools isolated, bibvet pinned),
  a lock with path, version, sha256 and measured size, and verification of every tool; `--verify` reports
  drift since the lock.
- `rosctl doctor` reads the same registry; pandoc and poppler are now core (required).
- Tests 225 -> 235.

## Unreleased: v2.0 phase P6 (human review and flexibility)

- C97 `rosctl packet <stage>` writes `review/PACKET_<stage>.md` for every approval stage: the decision, gate
  evidence and the files judged, open risks, likely reviewer questions with an answer template, the checklist and
  all overrides, in English and Bangla. `rosctl approve` refuses while the packet is missing or out of date.
- C95 `rosctl checklist list/add/remove`: anyone may add a project checklist item; removing one is owner-only with
  a reason of >= 8 words. Overrides are hash-logged in STAGE_MANIFEST, shown in every packet and `rosctl status`;
  a hand-edited row changes nothing and blocks the gate.
- C96 clarification protocol in the revision stage: an ambiguous reviewer comment needs >= 2 readings and the
  owner's choice or a specific question to the editor.
- Tests 212 -> 225; P6 mutants 31/31 killed.

## Unreleased: v2.0 phase P5 (presentation)

**Breaking:** the journal profile needs `Figure widths (mm)` and `Minimum font size (pt)`; figures, captions and
a page-by-page render report are now enforced.

- C92 figures: printed width measured from the file (raster, SVG, PDF, EPS) must be one of the journal's widths
  (5 % tolerance); the generating script must use a colour-blind-safe palette and no font below the minimum.
- C93 manuscript: every figure embedded with a caption of >= 8 words, embedded files exist, every table
  captioned, display equations well formed. An unembedded figure was a warning; it is now a blocker.
- C94 submission: `rosctl render` (LibreOffice, or `--pdf` with a PDF saved from Word) renders every page with
  poppler and writes `submission/RENDER_REPORT.md`: a requirement-by-requirement compliance matrix and one row
  per page. The gate blocks a missing, stale, incomplete or flagged report. `rosctl doctor` lists poppler and
  LibreOffice.
- Tests 194 -> 212; P5 mutants 35/35 killed.

## Unreleased: v2.0 phase P4 (hidden gap hunter)

**Breaking:** the literature, analysis and review gates now require `review/GAP_HUNT_<stage>.md`.

- C91 gap hunt in seven categories (confounders, assumptions, contradictions, negative results, edge cases,
  statistical risks, unexplored connections). Every item has exactly one label; VERIFIED and INFERRED items cite
  evidence that exists (a reference in refs.bib or a project file); an empty category must say how it was
  searched; open HYPOTHESIS/UNKNOWN items are shown as warnings. Each hunt file is a registered stage input, so
  editing it after a pass or approval makes it stale. Template: `review/GAP_HUNT_TEMPLATE.md`.
- Tests 188 -> 194; P4 mutants 16/16 killed.

## Unreleased: v2.0 phase P3 (discipline registry, domain coverage, knowledge updates, lessons)

- C87 `core/DISCIPLINES.csv`: 96 disciplines with reporting guidelines, main databases, typical design risks and
  a source URL; `bin/check_discipline_urls.py` records each URL's HTTP status and check date (65 of 86 distinct
  URLs answered 200-399, 21 answered 403 to automated clients). `rosctl domain list` flags unresolved ones.
- C88 domain coverage (deep / weak / none) shown by init, status and every gate. `rosctl init --domain <id>` and
  `rosctl domain init <id>` accept any registry id; a tier B id gets a skeleton built from its registry row, and
  the literature gate blocks until METHODS, PITFALLS and REPORTING are filled and cite only references in refs.bib.
  A filled pack is never overwritten.
- C89 `rosctl knowledge propose | list | accept | rollback`: proposals need a resolving DOI/URL and change nothing;
  accept and rollback are human only, versioned (`knowledge/VERSION`) and logged (`knowledge/CHANGELOG.md`);
  rollback restores the exact bytes and refuses if the file changed since. Core rules can never be a target.
- C90 `rosctl lesson`: `ledgers/LESSONS.csv` keeps a lesson only with a project file, @citekey or DOI as evidence.
- Tests 174 -> 188; P3 mutants 24/24 killed (two survivors in the first run led to two new assertions).

## Unreleased: v2.0 phase P2 (proposal import, proposal v2, own method and data)

**Breaking:** PROPOSAL.md needs `Method source` and `Data source` in the Metadata and two new sections
(13 Feasibility and Timeline, 14 Risk Register). Projects in progress get intake blockers until they add them, and
the literature gate now requires every work the proposal's gap cites to be in the verified refs.bib.

- C86 `rosctl import-proposal FILE` (.md, .txt, .docx via pandoc, .pdf via pdftotext): the original is kept
  read-only in `proposal/source/`; PROPOSAL.md is replaced only if it is still the blank template, otherwise the
  import goes to `proposal/PROPOSAL.imported.md`; `proposal/IMPORT_REPORT.md` lists converter, template coverage,
  lint result and the diff. Missing converters and scanned or damaged PDFs are refused.
- C85 proposal v2: feasibility with >= 3 dated milestones, a risk register (likelihood, impact, mitigation,
  >= 3 risks), and the gap grounded in verified references at the literature stage.
- C84 four method/data paths. Own data needs collection, ownership and terms instead of a URL. An own method
  lives in `protocol/OWNER_METHOD.md`, a registered intake input: any edit makes the approvals stale, and the
  frozen protocol must cite it.
- CI installs poppler and fails if the import tests are skipped.
- Tests 163 -> 174; P2 mutants 21/21 killed (two survivors in the first run led to two new assertions).

## Unreleased: v2.0 phase P1b (change impact, stage manifest, verify, blocked/resume)

**Breaking:** approvals recorded before this version have no manifest entry, so the gates ask the owner to
re-run `rosctl approve` for each of them once.

- `core/STAGES.csv` gains an `inputs` column: the files each stage's result rests on.
- C82 `ledgers/STAGE_MANIFEST.jsonl`: every pass, approval and `rosctl change` appends a hash-chained entry with
  the rules, playbook and run log in force and the input hashes. An edited, removed or reordered entry, or an
  approval with no entry, blocks every gate. `rosctl verify` reports the chain and every approval. The forged-
  approval red-team test now passes; forging both files consistently remains a documented expected failure.
- C83 requirement change: an approval goes stale when an input of the stages it judged changes (added, edited
  or removed); a pass goes stale when a file it rested on is edited or removed. Gates block until
  `rosctl change --reason` resets only the first affected stage and every later one and logs
  `ledgers/CHANGE_LOG.csv`. A new journal profile resets manuscript onward and the review and submission
  approvals; literature, protocol and data work stay. The protocol freeze is never lifted.
- A failed gate saves `blocked` (stage, blockers, time) in the state; `rosctl status` shows it with the resume
  command. A pending approval is not a block.
- Fix: `.DS_Store`, `Thumbs.db` and `desktop.ini` in `results/` were blocked as hand-written outputs.
- Tests 150 -> 163; P1b mutants 21/21 killed (one survivor in the first run, an unreadable manifest line,
  led to a new assertion).

## Unreleased: v2.0 phase P1a (stage registry, understanding, modes)

**Breaking:** stages have names instead of numbers. v1 projects run `rosctl migrate` once (state backed up to
`.ros/state.v1.json`; `PRE_REVIEW_S1/S2.md` renamed). Typing a v1 number (`rosctl gate S7`) prints its new name.

- `core/STAGES.csv` is the single source of stage order, labels, gates and approvals; a malformed registry stops
  rosctl. Stages: intake, understanding, literature, protocol, data, analysis, recompute, figures, manuscript,
  review, submission, revision.
- New **understanding** stage (C81, H29) between intake and literature: >= 10 cited core concepts (in refs.bib),
  >= 300 words in the owner's own words, >= 3 stated unknowns, an independent examiner's >= 5 answered questions
  with `Verdict: proceed`, then owner approval. Playbook `01_understanding.md`, template `understanding/UNDERSTANDING.md`.
- Research modes: `rosctl init --mode quantitative,primary-data`. `primary-data` (people or animals) enforces an
  ethics approval or exemption reference and a consent description (C80). `qualitative` and `review` are refused
  with a reason until their gates exist, rather than approximated with the quantitative gates.
- Playbooks renamed to `NN_<stage>.md`; living docs, controls and messages use the names. Historical reports keep
  v1 numbering.
- Tests 142 -> 150; P1a mutants 21/21 killed (4 survivors in the first run led to 4 new test cases); the 57 earlier
  mutants still killed.

## Unreleased: v2.0 phase P0 (hardening)

Audit and plan: docs/AUDIT_AND_PLAN_v2.0.md. Fixes defects D1-D7 found by that audit.

- C77 own or restricted data (D1): `rosctl add-data` and S3 accept data without a URL when it has an origin,
  source reference, terms, ethics statement and, for own data, `data/COLLECTION_PROTOCOL.md`. Before, own
  data could only pass S3 with an invented URL.
- C78 folder datasets (D2) are hashed over every file; changed, added or removed files fail S3.
- C79 figure dpi (D3) is read from the PNG/JPEG/TIFF header and must match the manifest.
- v1 provenance ledgers gain `origin` and `ethics` columns in place, rows kept.
- Unclosed file handles fixed (D4: ResourceWarnings 40 -> 0). CI installs pandoc and fails if the export tests
  are skipped (D5), and runs Python 3.14; README CI claim corrected (D6).
- `rosctl.py` (2,300 lines) split into rosbase, rosproposal, roschecks, rosstages and rosctl without behaviour
  change (D7).
- Tests 135 -> 142; mutants 57/57 killed (P0 rules plus all v1.6 mutants re-run after the split).

## 1.6.0 (2026-11-28)

Journal-targeting release: the paper is written for one journal from S2 on, generic LLM prose is caught at
S7, and the finished manuscript exports to Word. Report: docs/GAP_ANALYSIS_v1.6.md.

- C67 extended: the proposal names the primary target journal with its guide-for-authors URL.
- C72 journal profile (S2): `submission/JOURNAL_PROFILE.md` from the saved guide for authors, before writing:
  limits, section order, abstract format, keywords, highlights, reference style (CSL), >= 2 exemplar papers,
  house style; journal must be in the proposal; every numeric limit must appear in the saved guide text.
- C73 journal conformance (S7): section order, main-text and abstract word limits, structured-abstract labels,
  keyword and highlight counts and length, reference and display-item limits.
- C74 style (S7): chatbot residue, model knowledge-limit text and staged run-ups block; stock LLM phrasing
  blocks at >= 4 per 1,000 words. Adapted for science from blader/humanizer (MIT; THIRD_PARTY_NOTICES.md):
  "associated with", passive Methods, calibrated hedges, technical "robust"/"significant" and en-dash
  ranges are deliberately not flagged.
- C75 completeness (S7): "omitted for brevity", "rest unchanged", "similarly for the others", ellipsis-only
  lines block (the usual shortcut of a low-effort model).
- C76 `rosctl export-docx`: Word file via pandoc from the checked Markdown only; refuses a failed S7 gate
  unless `--draft` (marked); strips `[Source:]` tags unless `--with-sources`; journal CSL style and Word
  template supported. `rosctl doctor` lists pandoc.
- H28 (S9): the owner revised every section in their own words and the AI declaration is accurate.
- New `q1-write` skill; constitution section 7 "Effort contract" for every model (Claude, Gemini, Codex).
- Fixed: the S7 playbook still pointed to `manuscript/_reporting_checklist.md` (C70 reads
  `submission/REPORTING_CHECKLIST.md`). README counts (controls, tests, residual risks) were stale.
- Tests 125 -> 135; targeted mutation testing of the new rules 37/37 killed (one survivor in the first run
  led to a new test).

## 1.5.0 (2026-11-28)

Early-gate release: the pilot's weakest points (positioning, baselines, abstract-only reading) were only
found at S8. v1.5 moves independent judgement and evidence requirements to S0-S2. Report:
docs/GAP_ANALYSIS_v1.5.md.

- C67 stricter proposal (S0): >= 5 prior works cited by DOI or `[@citekey]`, gap type, smallest effect size
  per hypothesis, uncertainty and multiplicity methods (labels alone do not count), sample-size
  justification, null-result plan, >= 3 mitigated threats, >= 3 planned figures, dataset access status.
  Found while testing: "power" was satisfied by the dataset name "NASA POWER"; now requires statistical context.
- C68 independent pre-review before S1 (novelty) and S2 (design): reviewer not in AI_USAGE_LOG,
  `Verdict: proceed` required.
- C69 cited closest works with partial/direct overlap must be read in full text.
- C70 `submission/REPORTING_CHECKLIST.md`: guideline named, >= 8 items, each mapped to a manuscript location.
- C71 scorecard comes from reviewers' `SCORE` lines and can never exceed the lowest reviewer score.
- Software-engineering domain pack: verified datasets (SWE-bench, HumanEval, CodeXGLUE, CodeSearchNet,
  BigCloneBench, World of Code, Libraries.io), six ML-on-code pitfalls, minimum reporting items.
- Docs synced with the enforced rules (README stage table, constitution, playbook, stage playbooks, review skill).
- The control CSVs are now the source of truth (the earlier generator script was never committed);
  `bin/gen_matrix_doc.py` renders the matrix doc.
- Tests 118 -> 125; targeted mutation testing of the new rules 19/19 killed.

## 1.4.0 (2026-11-15)

Forensic audit release: red-team fault injection against a project that passes every gate. Report:
docs/AUDIT_v1.4_FORENSIC.md. Shortcuts blocked at S7 by the intended check: 2/14 -> 12/14.

- C61: leading-dot statistics (`r = .85`), inequalities (`p < .001`, which must hold for the bound cell) and
  `n = <year-range>` need provenance; bare numbers in code spans are blocked.
- C62: citations only as `[@citekey]`; author-year, LaTeX `\cite{}` and numeric `[3]` citations block.
- C63: source texts must come from `rosctl fetch-text` (recorded in the output manifest), so a hand-written text
  cannot carry a quote. Existing projects: re-run `rosctl fetch-text <keys>` once.
- C64: an analysis script that writes `results/` but reads no data or upstream file blocks (typed-in results);
  simulations annotate `# ros: allow-no-input <reason>`.
- C65: `RECOMPUTATION_AUDIT.csv` rows must be written by a logged re-computation run.
- C66: `.tex/.docx` files in `manuscript/` block (unchecked); `_*.md` drafts warn at S7 and block at S9.
- H27 (human, S8): open the code for every pre-registered analysis and confirm it implements the protocol's
  definition (pilot lesson: a wrongly defined baseline passed every machine check).
- tests/test_adversarial.py: permanent red-team suite; the known local trust limit (approval forgery by a
  process running as the owner) is kept as a documented expected failure.
- Tests 102 -> 118; targeted mutation testing of the new defences 14/14 killed.

## 1.3.0 (2026-11-14)

Productivity release: the v1.2 gates required many hand-written ledger rows; helpers now write them.

- `rosctl search`: OpenAlex built in (any paper-search source if installed); raw output saved, row logged; failures log nothing.
- `rosctl add-ref <DOI...>`: registry BibTeX via doi.org, stable citekey, immediate registry verification; unresolvable DOIs never added.
- `rosctl fetch-text <key...>`: ACCESS-declared source text (full text from local PDF via pdftotext, else OpenAlex abstract, marked abstract-only).
- `rosctl fetch <URL> --id --license`: download, hash, provenance, run log, read-only; refuses missing licence, overwrites and oversize files.
- `rosctl provenance [--apply]`: candidate results cells for every unprovenanced number; applies only unique matches with >= 3 significant digits and a known producing script; reports CHOOSE/MISSING.
- `rosctl log-ai`, `rosctl next` (blockers grouped by fix command).
- Skills and stage playbooks direct agents to the helpers; per-stage automation table in README and PLAYBOOK.
- Tests: 81 -> 96; mutation testing 32/32 killed (incl. helpers).
- Pilot study fixes: OpenAlex truncated chunked responses (field selection + retry), negative cells lost their
  sign in number matching, classification rule false positive narrowed, `rosctl cite-number` for validated
  manual choices, `provenance` also searches the frozen protocol. Report: docs/PILOT_2026-11.md.
- README rewritten as a complete beginner guide.
- C59 protocol execution ledger: every pre-registered analysis (A# IDs) must be executed (result cell located in a
  logged output) or declared as a deviation; a false "no deviations" claim is blocked [E60,E67,E80,E103]. Found by
  the pilot's independent review, which caught four omitted pre-registered analyses the gates had passed.
- `rosctl run` now records outputs rewritten with identical bytes, so a deterministic re-run after a code edit
  clears the STALE block (pilot finding).
- C60 location-checked provenance: a `file.md:N` row must still find its value on that line, so edits cannot leave
  rows bound to old text (the pilot's second review found 28 such rows). `rosctl provenance --apply` re-points
  shifted rows (same-value rows in reading order; otherwise the nearest unambiguous shift) and never guesses beyond
  that. Line numbers now stay valid across fenced code blocks and HTML comments. Tests 102.

## 1.2.0 (2026-11-14)

Audit against a 136-item catalogue of AI-assisted research errors.

- `core/ERROR_CONTROLS.csv` + `core/CONTROLS.csv`: every error mapped to fail-closed gates and/or
  mandatory human checks; integrity test fails if any mapping, function or test is missing.
- Human checklists enforced by `rosctl approve` (26 items over S1, S2, S8, S9); S8 adds a random spot-check
  of 3 numbers and 3 claims. Approvals recorded with an older checklist must be redone.
- New gates: manuscript language lint, analysis-code hygiene (synthetic fallbacks, silent excepts),
  numeric-coded factors, data schema (units, ranges, date formats, decimal commas, Bengali digits,
  spreadsheet-mangled IDs), personal-data detection, cleaning log, output provenance via
  `ledgers/OUTPUT_MANIFEST.jsonl` (hand-edited and stale outputs blocked), pinned environment,
  `rosctl verify-deps` (anti-slopsquatting), test/evaluation lock after S4, prompt-injection scan,
  protocol method requirements (24 rules), neutral research questions, counter-evidence and grey-literature
  searches with raw outputs, novelty-verdict sections, ACCESS-declared source texts for every citation,
  preprint labelling, reference metadata mismatch, training-set metrics, hypothesis coverage, limitations
  length, AI usage log, figure error-bar type, reviewer model diversity, guide for authors, rebuttal truth.
- Claude Code project permissions template (`.claude/settings.json`) and constitution rules 14-16.
- CI: Python 3.9/3.13 via uv (runner images no longer ship 3.9).
- Tests: 52 -> 81; mutation testing 25/25 killed.

## 1.1.0 (2026-11-14)

Hardening after an adversarial audit in which 7 of 7 gaming attempts passed the v1.0.0 gates.

- `rosctl verify-refs`: every reference resolved at doi.org (Crossref, DataCite, ...), title compared,
  retraction status from OpenAlex, URL-only entries checked; gates read the ledger offline.
- Number provenance now requires a locator to one exact cell (`keycol=keyval:column`, `$.json.path`,
  `line:N`); values must be correct roundings of that cell.
- `rosctl check stats`: statcheck-style recomputation of p-values for t, F, χ², r and z (stdlib;
  max error vs SciPy 8.5e-13 across 2,000 random cases); decision errors flagged.
- `rosctl check splits` + S4 gate: split manifests must show no group in both train and test of a fold.
- Quotes in CLAIM_SUPPORT checked against `literature/text/<citekey>.txt` when available.
- S8 requires four independent reviewer reports and rejects self-scored dimensions.
- `rosctl approve` refused inside AI-agent sessions (environment markers, process ancestry).
- Fixed: CSV writers emitted CRLF, so pasted `rosctl hash` rows created phantom ledger rows.
- Fixed: Crossref JATS markup in registered titles.
- Tests: 28 → 50, including a full S0→S10 end-to-end run with fault injection.

## 1.0.0 (2026-11-14)

Initial release.
