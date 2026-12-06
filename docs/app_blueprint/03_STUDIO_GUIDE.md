# The Research Studio: one window instead of two terminals

Date: 2026-12-05 (v3.1-b). Owner request: "make it as easy as possible; nothing should be left that you can only do
in a terminal; say what to do now and next, in both languages; English first; show me how to connect my AI".

Start it with `rosctl studio`, or with a double-click on the Desktop launcher that **Settings → Create shortcut**
writes. It opens the last project. With no project yet, it opens on **Projects**.

## 1. What the pilot logs show

These numbers come from the p2 pilot (`ledgers/STAGE_MANIFEST.jsonl`, `ledgers/RUN_LOG.csv`, `PILOT_FRICTION.md`),
which was read only:

| What the owner had to do in a terminal | How many times | Where it is now |
|---|---|---|
| Approvals: `rosctl approve understanding`, `literature`, `proposal`, `protocol` and `review`, some twice | 8 | **Approvals → Approve in secure window** |
| Keep failed runs: `rosctl retain-run ... --reason ...` | 5 | **Approvals → Other decisions → Keep a failed run as evidence** |
| Re-record dataset hashes: `rosctl rehash-data ...` | 2 | **Approvals → Other decisions** |
| Requirement changes: `rosctl change --reason ...` | 3 | **Tools → Everyday → Record a requirement change** |
| Track choice | 1 | **Projects → New project** (A or B, explained) |
| Logged runs: `rosctl run -- python analysis/...` | 361 | **Tools → Analysis → Run a script** (output in Activity) |
| Status, gate, next | many | **Home**, **Journey**, **Checks** |
| Keys and email: `rosctl config set ...` | per user | **Settings → Accounts and keys** |

The pilot used two terminals: one for the AI agent and one for the owner. Now the AI works in its own window,
opened from **AI assistant**, and the owner works in the Studio.

## 2. Where is what (page map)

| Page | What you do there | What breaks if it is missing |
|---|---|---|
| **Home** | See the one next step, who does it (you or the AI), and the buttons for it. You also see the 12-stage progress, what you do, what the AI does, "done when", "if you skip it", the last check and what comes next. | You do not know what to do next. This was the most common pilot question. |
| **Journey** | Each stage in plain words, its key files (Open / Show in folder), its problems, its playbook, and the actions Ask AI, Check and Approve. | Stages stay abstract: you cannot see why a stage exists or which files it judges. |
| **AI assistant** | Connect Antigravity, Claude Code, Codex or OpenCode; see install and sign-in status; resume or switch brain after a quota pause. Open the project in your tool and copy the task for the stage. CLI tools can also run it in the background. | The AI starts without the stage rules or the blockers and drifts. The pilot owner had to write these prompts by hand. |
| **Checks** | The last check's problems, grouped by what fixes them. Each group can be copied as a task for the AI. You can also run the check now, preview it, run the reader checks or run one verifier. | Problems arrive as a long terminal dump. |
| **Approvals** | Every approval, its checklist and review packet, and the secure window. Other owner-only decisions are here too. | An AI agent could approve if the app had a one-click approve, or the owner needs a terminal. |
| **Tools** | Every OS command as a form, grouped: everyday, proposal, literature, data, analysis, writing, records, setup. | Rare commands (add data, cite a number, journal discovery) need the terminal. |
| **Activity** | Live job output (drawer, Stop button), this session's jobs, and the run log in readable form. | You cannot see whether something is still running or what failed. |
| **Projects** | Create (name, folder, track A/B, field), open (native folder dialog), switch, recent list. | `rosctl init` and `cd` in a terminal. |
| **Settings** | Language, Hermes on/off, keys (kept outside every project), installed tools, install missing tools, Desktop shortcut, version. | Keys typed into shell files; no overview of tools. |
| **Help** | The five-step start, a glossary, the FAQ and how safety works, in English and Bangla. | Words such as gate, stale and provenance stay unexplained. |
| **Report a problem** | Hermes: a scrubbed description of a failure or your own words, shown in full before saving. Saved on this computer only. | Problems are never fed back into fixing the OS. |

## 3. How the AI assistant ("your brain") is connected

1. **Detection.** The Studio looks for each tool's command (`claude`, `codex`, `opencode`, `antigravity`/`agy`) and,
   on macOS, its app (`Antigravity IDE.app`, `Claude.app`, `Codex.app`, `OpenCode.app`). It also shows whether the project has the
   rule files each tool reads (AGENTS.md, CLAUDE.md, GEMINI.md) and the skills folder.
2. **Open project.**
   - Antigravity opens the project folder, and the task is put on your clipboard to paste into the agent panel.
   - Claude Code, Codex and OpenCode start in their own terminal window, inside the project, with the task already
     typed. The task goes through a temporary file, never the command line.
3. **The task.** It is built from the stage guide, the playbook path and the saved blockers. It always ends with the
   rules:
   - never approve or edit ledgers;
   - log runs with `rosctl run`;
   - stop on failure;
   - finish with `rosctl gate <stage>`;
   - send the owner to Approvals.

   You can edit the task and add your own note.
4. **Background run (optional).** For CLI tools, `claude -p`, `codex exec` or `opencode run` runs as a job; a quota or rate-limit stop is saved as a checkpoint (Paused - Brain Quota Exhausted) that you resume with the same brain or another. Its output
   appears in Activity, and it uses the permissions you set in that tool.

## 4. Why approval is not one click

An AI agent can click buttons on a web page. The OS proves that a human decided because the decision is typed in an
interactive terminal that no agent started. The Studio keeps that check:

- the owner-only button opens a new terminal window with the command ready;
- the owner answers the checklist there and types the sentence;
- `approval_refusal` still checks for a TTY, agent environment markers and the agent process tree;
- app jobs have no stdin, so even a forced `rosctl approve` from the app is refused (`tests/test_studio.py`).

## 5. Safety of the local app

- It binds to 127.0.0.1, uses a random token per launch (the API accepts it only in a header) and refuses a foreign
  Host header.
- **Origin check:** another web page cannot call the API.
- Static files come only from the app folder, with a fixed name pattern.
- File paths cannot leave the project.
- Page text is set as text only; a test forbids innerHTML.
- Jobs come from a fixed catalog with validated fields. "Run a script" accepts only python, Rscript, bash, sh, uv
  or julia.
- Settings, recent projects and launcher scripts live in `~/.config` and `~/.cache`, never in a project.

## 6. Screenshots

Public screenshots, taken on a demo project (no research data), are in [`docs/screenshots/`](../screenshots/) and in
the README: the dashboard with the guidance box and the brain-quota banner, connecting a brain, the Stage 10
submission workbench and the Approvals page. Screenshots taken on the private pilot stay on the owner's computer.

## 7. Known limits (honest)

- **Speed.** Opening a page that needs "stale" stages re-fingerprints the inputs: about 4 s on the 3.7 GB pilot. It
  is reused for 20 s. "Check this stage" on a late stage takes about a minute (a known speed limit).
- **Platforms.** The secure window and the AI windows were tested by hand on macOS only. Windows (`cmd start`) and
  Linux (x-terminal-emulator, gnome-terminal, konsole, xterm) are implemented but not yet run on those systems.
- **Background AI runs.** These depend on each tool's own permission settings. Without them, the agent may stop to
  ask for permission, and the job then ends.
- **Clipboard.** The Antigravity clipboard step uses pbcopy (macOS), clip (Windows) or xclip (Linux).
- **Desktop app.** Since v3.2.0, `packaging/q1studio.spec` + `apps/desktop/launcher.py` package the Studio as a
  standalone PyInstaller + `pywebview` desktop app (falling back to the system browser when `pywebview` is unavailable).
  `rosctl studio` continues to launch the same local web server directly.
