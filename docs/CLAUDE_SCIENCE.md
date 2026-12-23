# Using Claude Science with Q1 Research OS

Claude Science is a set of plugins for chats on claude.ai and in the Claude desktop app. Its plugins do not run in Claude
Code ([official FAQ](https://claude.com/docs/claude-science/migration-faq), read 2026-12-23). So the work travels as files:

1. `rosctl bridge export "<what to do>" --file data/processed/plots.csv` writes `bridge/B01/B01_task.zip`. Only files whose
   dataset is recorded as public go in; for any other file it tells you, and you decide yourself whether to attach it.
2. On claude.ai open a new chat, choose **Science** in the **+** menu, attach the zip and write:
   *Do the task in TASK.md and give me B01_answer.zip.*
3. `rosctl bridge import B01 ~/Downloads/B01_answer.zip` checks the answer: model, date, Python and package versions, the same
   task and data, safe file names, no text that tries to steer an AI. The answer is kept unchanged with its hash, the
   use is written to `ledgers/AI_USAGE_LOG.csv`, and only the code is put into `analysis/B01/`.
4. Read the code. It came from outside and is about to run on your computer.
5. `rosctl bridge verify B01` runs it here like every other analysis (`rosctl run`) and compares every value of every table.
   The same numbers: `results/B01/` can be used and cited like any other result. Other numbers: the analysis gate stays closed
   (`C143`) and `bridge/B01/COMPARE.md` shows where they differ.

The code must stay as it came: for a correction, ask for a new answer and import that, or keep your own version in another folder of
`analysis/`. The same numbers prove that the code repeats, not that its method is right or that nothing was typed in. That is
your reading in step 4.

The analysis must still be in your protocol, or be named there as a deviation. Pictures are not compared: look at them yourself.

## Which tool does what

| Task | In Q1 Research OS | Claude Science plugin | Use | Why |
| - | - | - | - | - |
| Find papers | `rosctl search` (9 sources, logged) | `sci-bio-literature`: PubMed, bioRxiv | rosctl | PubMed is one of the nine, Europe PMC there also holds bioRxiv preprints, and the search log is needed for PRISMA |
| Check a reference | `rosctl verify-refs` | `claude-science` paper check | rosctl | the gate reads its ledger |
| Find a dataset | `rosctl search-data` (DataCite, Zenodo, Dataverse) | `claude-science`: Zenodo | rosctl | raw answers are kept and logged |
| Find gene, protein or microbe data | `rosctl search-data --source omicsdi` | `sci-bio-omics-datasets` | rosctl; the plugin to explore | crop, soil and microbe studies need it, software studies do not |
| Look up one gene or protein | download the record with `rosctl fetch <url>` | `sci-bio-gene-protein-lookup` | the plugin to explore, then `rosctl fetch` | an identifier in the paper needs a stored source |
| Analysis code and figures | `rosctl run` | `claude-science` | either; the bridge brings it back | numbers count only after they were repeated here |
| Review | review stage | `claude-science` reviewer | rosctl | an outside opinion never replaces a gate or your approval |

For software engineering studies only the `claude-science` plugin is useful. The three `sci-bio` plugins are for life science.
