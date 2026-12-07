<p align="center"><img src="packaging/icons/ros.svg" width="120" alt="ROS logo"></p>

# Q1 Research OS

**A research framework and desktop-style app for AI coding agents (Antigravity, Claude Code, Codex, OpenCode, and
any agent that reads `AGENTS.md`). You write one clear research proposal. The AI agent does most of the work: searching the
literature, downloading data, writing and running analysis code, making figures, drafting the paper. A
built-in checker called `rosctl` blocks every step until the work is real, traceable and honest, and only
you can approve the big decisions.**

[![ci](https://github.com/Siam-449840/q1-research-os/actions/workflows/ci.yml/badge.svg)](https://github.com/Siam-449840/q1-research-os/actions/workflows/ci.yml)
![license](https://img.shields.io/badge/license-MIT-blue)
![python](https://img.shields.io/badge/python-%E2%89%A53.9-blue)
![deps](https://img.shields.io/badge/runtime%20deps-none%20(stdlib)-brightgreen)

> **Honest promise.** No tool can guarantee that a journal accepts your paper. What this framework does is
> remove the avoidable reasons for rejection: invented references, numbers nobody computed, data leakage,
> statistical mistakes, overclaiming, irreproducible code. It was tested against a list of **136 known
> failure modes** of AI-assisted research and on a [real pilot study](docs/PILOT_2026-11.md).

---

## Contents

> **Quick paths.** Copy-paste prompts for every stage: [docs/WORKFLOW.md](docs/WORKFLOW.md) · বাংলা গাইড: [docs/GUIDE_BN.md](docs/GUIDE_BN.md)

**Part A — Understand it**
1. [What it is, in one picture](#1-what-it-is-in-one-picture)
2. [Who it is for, and what you still have to do](#2-who-it-is-for-and-what-you-still-have-to-do)
3. [Five ideas you need](#3-five-ideas-you-need)

**Part B — Use it**
4. [Install (10 minutes)](#4-install-10-minutes)
5. [Your first project, step by step](#5-your-first-project-step-by-step)
6. [Writing the proposal](#6-writing-the-proposal)
7. [The 12 stages: what the AI does, what you do, what is checked](#7-the-12-stages)
8. [Working with Claude Code](#8-working-with-claude-code)
9. [Working with Antigravity and other agents](#9-working-with-antigravity-and-other-agents)
10. [Every command, explained](#10-every-command-explained)
11. [Your approvals: the human checklist](#11-your-approvals-the-human-checklist)

**Part C — Trust it**
12. [How fabrication and mistakes are blocked](#12-how-fabrication-and-mistakes-are-blocked)
13. [Ledgers: the audit trail](#13-ledgers-the-audit-trail)
14. [Evidence: tests, pilot, platforms](#14-evidence-tests-pilot-platforms)
15. [Honest limits](#15-honest-limits)

**Part D — Reference**
16. [Project folder layout](#16-project-folder-layout)
17. [Domain packs and adding your discipline](#17-domain-packs-and-adding-your-discipline)
18. [Troubleshooting](#18-troubleshooting)
19. [FAQ](#19-faq)
20. [Repository layout, contributing, citation, license](#20-repository-layout-contributing-citation-license)

---

## The Research Studio app (one window, no terminal)

`rosctl studio` (or a double-click on the Desktop launcher) opens the **Research Studio** on this computer only. Every
OS command is a button or a form; owner-only approvals open a small secure window; English first, Bangla for every
stage.

### Download the app (macOS, Windows, Linux)

Click your system to download the newest version. The app carries its own Python, so you need no Python, git or
terminal to start it.

<p align="center">
  <a href="https://github.com/Siam-449840/q1-research-os/releases/latest/download/Q1-Research-Studio-macos-arm64.dmg"><img alt="Download for macOS (.dmg)" src="https://img.shields.io/badge/Download-macOS%20.dmg-000000?style=for-the-badge&logo=apple&logoColor=white"></a>
  <a href="https://github.com/Siam-449840/q1-research-os/releases/latest/download/Q1-Research-Studio-windows-x64-setup.exe"><img alt="Download for Windows (.exe)" src="https://img.shields.io/badge/Download-Windows%20.exe-0078D4?style=for-the-badge&logo=windows&logoColor=white"></a>
  <a href="https://github.com/Siam-449840/q1-research-os/releases/latest/download/q1-research-studio_amd64.deb"><img alt="Download for Linux (.deb)" src="https://img.shields.io/badge/Download-Linux%20.deb-E95420?style=for-the-badge&logo=ubuntu&logoColor=white"></a>
</p>

| Your computer | Download (one click) | Install |
|---|---|---|
| Mac (Apple silicon, M1 or later) | [Q1-Research-Studio-macos-arm64.dmg](https://github.com/Siam-449840/q1-research-os/releases/latest/download/Q1-Research-Studio-macos-arm64.dmg) | open it, drag the app to Applications |
| Windows 10/11 (64-bit) | [Q1-Research-Studio-windows-x64-setup.exe](https://github.com/Siam-449840/q1-research-os/releases/latest/download/Q1-Research-Studio-windows-x64-setup.exe) · [portable .zip](https://github.com/Siam-449840/q1-research-os/releases/latest/download/Q1-Research-Studio-windows-x64-portable.zip) | run the installer, no administrator needed |
| Ubuntu / Debian (64-bit) | [q1-research-studio_amd64.deb](https://github.com/Siam-449840/q1-research-os/releases/latest/download/q1-research-studio_amd64.deb) · [.tar.gz for other Linux](https://github.com/Siam-449840/q1-research-os/releases/latest/download/Q1-Research-Studio-linux-x64.tar.gz) | `sudo apt install ./q1-research-studio_amd64.deb` |

All files, checksums and older versions: [Releases](https://github.com/Siam-449840/q1-research-os/releases).

**First launch: the app is not signed by Apple or Microsoft yet**, so your computer warns you once. It is not damaged
and contains no malware; the warning only means the developer has no paid signing certificate yet.

- **macOS: "Apple could not verify "Q1 Research Studio" is free of malware"**. Click **Done** (not *Move to Trash*).
  Open **System Settings → Privacy & Security**, scroll down to *"Q1 Research Studio" was blocked* and click
  **Open Anyway**, then enter your Mac password. From then on the app opens normally. (On macOS 15 and newer, right-click →
  Open no longer works for this.) Or, in Terminal, once:
  `xattr -dr com.apple.quarantine "/Applications/Q1 Research Studio.app"`
- **Windows: "Windows protected your PC"** (SmartScreen). Click **More info → Run anyway**.
- **Linux**: no warning. The `.deb` installs with `apt`; the `.tar.gz` runs as it is.

Check each file against `SHA256SUMS.txt` in the release. Intel Macs and developers use the source install in
[section 4](#4-install-10-minutes). Maintainers: a tag `vX.Y.Z` equal to `VERSION` in `bin/rosbase.py` builds all
three on GitHub Actions and publishes the release (`.github/workflows/release.yml`, `packaging/build.py`); adding an
Apple Developer ID and a Windows certificate as repository secrets signs the builds and removes the warnings
([packaging/SIGNING.md](packaging/SIGNING.md)).

| Dashboard with the stage guidance box | Connect a brain |
|---|---|
| ![Dashboard: next step, guidance box (do now / the system does / needs your judgement), brain quota pause banner](docs/screenshots/01_dashboard_guidance.jpg) | ![AI assistant: the four brains, installed and signed-in status, the task for the stage](docs/screenshots/02_connect_brain.jpg) |
| **Submission package workbench (Stage 10)** | **Approvals: only you, in a secure window** |
| ![Stage 10 guidance: what you do, what the AI does, what needs your judgement](docs/screenshots/03_submission_workbench.jpg) | ![Approvals page with plain-language checklists](docs/screenshots/04_approvals_secure_window.jpg) |

### Four AI brains, with quota failover

```mermaid
flowchart LR
  S[Research Studio] -->|Open project + task| AG[Antigravity agy]
  S --> CC[Claude Code]
  S --> CX[Codex]
  S --> OC[OpenCode]
  CC & CX & OC -->|background run| J[Job output]
  J -->|429 / quota / usage limit| P[["Paused - Brain Quota Exhausted<br/>checkpoint saved atomically"]]
  P -->|Resume| CC
  P -->|Hot-switch| CX & OC & AG
  J -->|finished| G[rosctl gate stage]
```

A background run that hits a rate limit, quota or usage limit is marked **Paused - Brain Quota Exhausted**. The
checkpoint (stage, brain, task, last output) is written atomically outside the project; the project files and
ledgers stay the record of what is done. **Resume** with the same brain or **switch** to another: the new brain gets
the same task plus "do not redo finished work; run `rosctl gate` and continue from the last output". In a
terminal: `rosctl brain status`, `rosctl brain resume --with codex`. A brain working in its own window cannot be
watched; you can still switch from the same checkpoint.

### Stage 0 to 11, and what happens after review

```mermaid
flowchart LR
  B0[0 · Install and connect a brain] --> I[intake] --> U[understanding 🔒] --> L[literature 🔒] --> P[protocol 🔒]
  P --> D[data] --> A[analysis] --> R[recompute] --> F[figures] --> M[manuscript] --> V[independent review 🔒]
  V --> S10["10 · Submission packaging 🔒<br/>separate files + HUMAN_SUBMISSION_PLAYBOOK.md<br/>HARD STOP: the OS never submits"]
  S10 --> H["Human revision gate<br/>you rewrite in your own voice, similarity check,<br/>Zenodo DOI, portal metadata, you press Submit"]
  H --> S11["11 · Journal revision<br/>Response to Reviewers, targeted re-runs"]
```

The manuscript rules that reach the journal (v3.2): main manuscript, compact supplement, figures (vector + PNG) and
the submission pack stay separate files, and per-run tables go to the replication archive (C118); a low-text study
flowchart sits right before Methods (C116, `rosctl flowchart`); scope words agree across Abstract, Highlights,
graphical abstract and cover letter (C115); codes are defined or keyed (C119); repetition is flagged without any word
cap (C114); and the AI declaration says what the tools assisted with, never "the AI wrote this" (C117,
`rosctl declare-ai`).

---

# Part A — Understand it

## 1. What it is, in one picture

```mermaid
flowchart TB
  subgraph You["👤 You (the researcher)"]
    P[PROPOSAL.md<br/>your research idea]
    A0{{approve understanding<br/>you know the field}}
    A1{{approve literature<br/>novelty}}
    A2{{approve protocol<br/>design frozen}}
    A8{{approve review<br/>independent review}}
    A9{{approve submission<br/>+ you submit}}
  end
  subgraph Agent["🤖 AI agent (Claude Code / Antigravity / ...)"]
    K[q1-pipeline skill<br/>+ 12 stage playbooks]
    W[search · download · code · run · draft]
  end
  subgraph Gatekeeper["🛡️ rosctl (code, not prompts)"]
    H[helpers that write<br/>records correctly]
    G[gates intake…revision<br/>block until it is real]
    L[(ledgers<br/>the audit trail)]
  end
  P --> K --> W --> H --> L --> G
  G -- "blocked: fix it" --> W
  G -- "needs a human" --> A0 & A1 & A2 & A8 & A9
```

The research goes through **12 stages** (intake to revision), listed in [`core/STAGES.csv`](core/STAGES.csv). At
the end of each stage `rosctl gate <stage>` checks the work. If anything is missing, invented or inconsistent,
the stage stays blocked and `rosctl next` tells the agent exactly which command fixes it. Five stages can only be
approved by you, typing in your own terminal.

```mermaid
flowchart LR
  intake[intake<br/>proposal] --> understanding[understanding<br/>you can explain the field]
  understanding -->|you approve| literature[literature<br/>& novelty]
  literature -->|you approve| protocol[protocol<br/>frozen]
  protocol -->|you approve| data[data]
  data --> analysis[analysis]
  analysis --> recompute[recompute independent<br/>re-computation]
  recompute --> figures[figures]
  figures --> manuscript[manuscript]
  manuscript --> review[review independent<br/>review]
  review -->|you approve| submission[submission<br/>package]
  submission -->|you submit| revision[revision]
```

## 2. Who it is for, and what you still have to do

It is for anyone doing **computational or secondary-data research** (statistics, machine learning,
modelling, meta-analysis, data mining) who wants an AI agent to do the heavy lifting without losing
scientific integrity. It works for beginners because every stage tells the agent what to do and tells you
what to check. It ships with a deep **agriculture** pack and a **software-engineering** pack, and a template
for any other discipline.

| The AI agent does | You do (and only you can) |
|---|---|
| literature searches, reference collection and verification | choose the research question and hypotheses |
| downloading data, documenting and hashing it | read the 3 closest papers yourself |
| teaching you the field's core concepts from verified sources | explain the field in your own words and pass an examiner (understanding) |
| writing, testing and running the analysis code | approve novelty (literature) and freeze the design (protocol) |
| independent re-computation of key numbers | arrange independent reviewers (review) |
| figures, tables and a full manuscript draft | revise the text, interpret the results |
| traceability records for every number and citation | verify the journal, run the similarity check, **submit** |

## 3. Five ideas you need

1. **The proposal is the steering wheel.** Everything the agent does traces back to `PROPOSAL.md`.
2. **Gates, not promises.** The agent cannot "say" it did something; `rosctl gate` checks the files.
3. **Everything leaves a record.** Searches, downloads, runs, numbers and citations are written to
   *ledgers* (CSV files) so anyone can audit them later.
4. **Second opinions are independent.** Key results are computed twice by different code; the paper is
   reviewed by someone other than the AI that wrote it.
5. **Big decisions are human.** `rosctl approve` refuses to run inside an AI session and asks you a short
   checklist of things only a human can confirm.

---

# Part B — Use it

## 4. Install (10 minutes)

**Just want the app?** [Download it](#download-the-app-macos-windows-linux) instead: no Python or git needed. The
steps below install from source (developers, Intel Macs, command-line use).

**You need:** Python 3.9 or newer, git, and one AI brain: [Antigravity](https://antigravity.google),
[Claude Code](https://claude.com/claude-code), [Codex](https://developers.openai.com/codex) or
[OpenCode](https://opencode.ai). [uv](https://docs.astral.sh/uv/getting-started/installation/) is needed only for the
optional tools.

**macOS and Linux**

```bash
git clone https://github.com/Siam-449840/q1-research-os.git
cd q1-research-os
./install.sh                 # puts `rosctl` on your PATH (~/.local/bin)
rosctl studio --shortcut     # Desktop launcher for the app (Linux: an application entry)
rosctl studio                # opens the Research Studio in your browser
```

**Windows (PowerShell)**

```powershell
git clone https://github.com/Siam-449840/q1-research-os.git
cd q1-research-os
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Shortcut   # rosctl on PATH + Desktop launcher
rosctl studio                                                    # in a new terminal
```

Windows Subsystem for Linux (WSL2) users can follow the macOS/Linux steps instead. The secure approval window and
the brain windows were tested by hand on macOS; the Windows and Linux paths are implemented and covered by unit
tests but not yet tried by hand on those systems.

**Then, in the Studio:** Projects → New project → AI assistant → Open project. Optional tools:

```bash
rosctl setup             # preflight + every tool with size, cost and login; installs nothing
rosctl setup --install   # after you agree: installs the missing tools once, locks and verifies them
```

If `rosctl` is "command not found", add `export PATH="$HOME/.local/bin:$PATH"` to `~/.zshrc` (or `~/.bashrc`)
and open a new terminal.

**Optional extras:**

```bash
./install.sh --with-tools     # literature tools: paper-search, PaperQA2, refchecker, bibvet, zotero-mcp
./install.sh --with-extras    # 29 curated scientific skills (statistics, writing, review, ...), pinned versions
./install.sh --global-skills  # make the q1-* skills available in every Claude Code project
```

After `--with-extras`, add the line it prints (`export ROS_EXTRA_SKILLS=...`) to your shell profile.
More detail: [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md).

## 5. Your first project, step by step

**Step 1 — Create the project** (one folder per paper):

```bash
rosctl init ~/research/my-paper --domain agriculture     # or any id from `rosctl domain list` (96 disciplines)
cd ~/research/my-paper
```

**Step 2 — Write `PROPOSAL.md`.** Open the file; replace every `<placeholder>`. Read
[section 6](#6-writing-the-proposal) and the [worked example](examples/agriculture-rice-yield-transfer/PROPOSAL.md).
Check it as often as you like:

```bash
rosctl lint-proposal        # aim for no blockers and a score of 90+
```

**Step 3 — Start the agent inside the project folder** and give it the start prompt:

```
Use the q1-pipeline skill. Read AGENTS.md and PROPOSAL.md, run `rosctl status`, and work through the
stages. Use the rosctl helpers instead of writing ledger rows by hand. Stop at every human gate and give
me the checkpoint in my communication language.
```

**Step 4 — Let it work; read the checkpoints.** After every stage the agent reports *Done / Verified /
Not verified / Needs you*. Read "Not verified" first.

**Step 5 — Approve the gates yourself** when asked, in your own terminal (not the agent's):

```bash
rosctl approve understanding   # then literature, protocol, review, submission when the agent says the checks pass
```

**Step 6 — Revise, then submit personally.** The agent prepares the cover letter, checklist and archive;
you verify the journal, run your institution's similarity check and submit.

At any time:

```bash
rosctl status     # where am I?
rosctl next       # what is blocking, and which command fixes it?
```

## 6. Writing the proposal

The proposal has 15 sections (0–14). The most important rules:

1. **One-sentence contribution.** "We show that ___, which matters because ___."
2. **Neutral, testable questions.** Not "Why does X increase yield?" but "What is the effect of X on yield?"
   (`rosctl` blocks questions that assume their answer).
3. **Each hypothesis has five lines:** rival explanation, discriminating prediction, measurement,
   **decision rule** (what result counts as support), smallest effect that matters.
4. **Data you have opened:** URL, version, licence, coverage, unit, access.
5. **Validation that matches your data:** spatial, temporal or grouped data need grouped validation.
6. **Strong baselines, planned figures, threats to validity, what you will publish if it fails.**
7. **Section 12 lists what the agent must always ask you.**

Full guide with weak-to-strong examples: [docs/PROPOSAL_GUIDE.md](docs/PROPOSAL_GUIDE.md).

## 7. The 12 stages

| Stage | The AI agent does | You do | `rosctl gate` checks |
|---|---|---|---|
| **Intake** | lints and critiques the proposal, suggests sharper framings | write it, accept or reject edits | no placeholders; gap backed by ≥5 cited prior works (DOI/citekey) and classified; falsifiable hypotheses with decision rule and smallest effect size; primary target journal with its guide-for-authors URL; data with URL, licence and access status; validation, baselines, uncertainty and multiplicity plans; sample-size justification; null-result plan; ≥3 mitigated threats; ≥3 planned figures; neutral questions; agent permission file intact |
| **Understanding** | teaches the core concepts from verified sources, asks check questions, fills the cited concept list | write "In my own words", answer an independent examiner's questions, **approve understanding** | >= 10 cited core concepts (in refs.bib), >= 300 words in your own words, >= 3 honest unknowns, examiner file with >= 5 answered questions from an independent reviewer and `Verdict: proceed` |
| **Literature** | `rosctl search` (logged, raw output kept), counter-evidence and grey/regional searches, `rosctl add-ref` (verified references), `rosctl fetch-text`, closest-work table, novelty verdict, independent pre-review | read the 3 closest papers, **approve literature** | `review/PRE_REVIEW_literature.md` from an independent reviewer with `Verdict: proceed`; ≥10 queries over ≥3 sources, counter-evidence and grey-literature searches, every reference exists, title and metadata match, not retracted, verdict with contrary evidence and search limitations, no prompt injection in sources |
| **Protocol** | drafts the pre-registered analysis plan, gets an independent design pre-review, saves the journal's guide and fills the journal profile | check it tests what you care about, **approve protocol** (freezes it) | `review/PRE_REVIEW_protocol.md` with `Verdict: proceed`; `submission/JOURNAL_PROFILE.md` built from the saved guide for authors (limits must appear in the guide, 2+ exemplar papers); every analysis labelled A1, A2, ...; all sections, decision rules, 24 method rules (e.g. ANOVA needs sum-of-squares type, ML needs seeds and baselines, causal questions need identification) |
| **Data** | `rosctl fetch` (download, hash, provenance, read-only), data card, schema, cleaning log | confirm licences and large downloads | hashes match, licences recorded, units/ranges/dates valid, personal data needs an ethics note, every cleaning step logged |
| **Analysis** | pinned environment, `rosctl verify-deps`, tested leakage-free code, runs via `rosctl run` | check results are plausible | logged successful runs and tests, split manifest shows no leakage, no fake-data fallbacks or silenced errors, results scripts read data (never typed results), outputs produced by logged runs and not stale, tests locked |
| **recompute** Re-computation | computes key statistics a second, independent way | — | every hypothesis covered, values agree within tolerance, audit written by a logged run |
| **Figures** | one script per figure, colour-blind safe | judge each figure's message | script exists, produced by a logged run, error-bar type declared, ≥300 dpi for raster |
| **Manuscript** | drafts for the target journal in the right order (`q1-write` skill); `rosctl provenance --apply`, `rosctl cite-number`, `rosctl log-ai`; `rosctl export-docx --draft` for your supervisor | revise voice and interpretation in your own words | every number traced to an exact cell (including `p < .001`), citations only as `[@citekey]` and verified with a matching quote from fetched text, overlapping closest works read in full text, every pre-registered analysis executed or declared, reporting checklist completed, p-values recomputed, misleading language blocked, all hypotheses reported, limitations specific, AI use declared; the journal's section order and limits met; no chatbot residue, truncated sections or dense stock LLM phrasing |
| **Review** | independent reviewer panel (editor, methods, domain, reproducibility) and fixes | read reviews, answer checklist, spot-check samples, **approve review** | four reports, at least one reviewer not the drafting model, scorecard taken from reviewers' `SCORE` lines (never higher), all 15 rubric scores ≥4 with evidence, no open major issue |
| **Submission** | cover letter, `rosctl export-docx` (Word file in the journal's citation style), checklist, archive | verify journal, similarity check, confirm you revised the text yourself, **approve submission**, **submit** | checklist ticked, guide for authors downloaded, journal verified by you |
| **Revision** | response to reviewers, new analyses | decide disagreements, submit | every comment answered, every claimed change really in the manuscript |

Copy-paste prompt and expected output for each stage: [docs/WORKFLOW.md](docs/WORKFLOW.md).
Agent-facing details for each stage: [`skills/q1-pipeline/stages/`](skills/q1-pipeline/stages/).
What to check before each approval: [docs/PLAYBOOK.md](docs/PLAYBOOK.md).

## 8. Working with Claude Code

1. Open a terminal **in the project folder** and run `claude` (or open that folder in the Claude desktop app).
   This matters: Claude Code applies the project's permission rules (`.claude/settings.json`) only when the
   session starts in that folder. Started from a parent folder, it still reads the rules and skills but
   the protection against editing raw data and self-approval is not active.
2. Claude Code reads `CLAUDE.md` and finds the six skills in `.claude/skills/` automatically.
3. Optional literature servers: `cp .mcp.json.example .mcp.json` (needs `./install.sh --with-tools`).
4. Use the start prompt from section 5.

What the permission file does: it denies the agent editing `data/raw/`, `.ros/` and the ledgers that
`rosctl` writes, denies `rosctl approve`, `relock-tests` and `ack-injection`, and asks you before any
package installation or `git push`.

## 9. Working with Antigravity and other agents

**Antigravity:** open the project folder as the workspace. It reads `AGENTS.md` / `GEMINI.md` and the
skills in `.agents/skills/`. Antigravity also loads any global plugin rules you have installed; the project
constitution says it wins on conflict. Add the optional MCP servers in Antigravity's settings with the
same commands as `.mcp.json.example`. Start prompt:

```
Follow AGENTS.md, including section 7 (effort contract). Use the q1-pipeline skill in .agents/skills (and
q1-write for the manuscript). Start with `rosctl status` and continue from the current stage, using the
rosctl helpers; stop at each human gate with a checkpoint.
```

In Antigravity's model picker, choose the strongest model and its highest thinking level for literature, protocol, manuscript and
review. The effort contract and the gates make low effort visible: truncated sections, unread sources and
unchecked numbers fail the gate.

**Codex, OpenCode, Cursor and others:** point the agent at `AGENTS.md` and
`.agents/skills/q1-pipeline/SKILL.md`. The gates are enforced by `rosctl`, not by the agent.

Because all state is in files, you can switch agents at any time, for example draft with one and
review with another (which is exactly what review needs).

## 10. Every command, explained

**Navigation**

| Command | What it does |
|---|---|
| `rosctl init <dir> --domain D --track A\|B [--mode quantitative,primary-data]` | `--track`: A = no proposal yet (you start from `proposal/BRIEF.md`; the literature stage comes before the proposal), B = you have a proposal (an independent review suggests changes). Then: create a project (never overwrites existing files); `primary-data` = you collect data from people or animals (ethics approval and consent enforced) |
| `rosctl status` | which stage you are in, pending approvals, STALE stages whose inputs changed, and the saved BLOCKED reason with how to resume |
| `rosctl next` | current blockers grouped by the exact command that fixes them |
| `rosctl gate [STAGE]` | run all checks up to that stage; record a pass or clear stale passes |
| `rosctl doctor` | check installed tools |
| `rosctl studio [--project DIR] [--shortcut] [--port N] [--no-browser]` | app 1, the **Research Studio**: the one window a researcher needs (this computer only, token-protected). Home says the next step and who does it; Journey explains all 12 stages in English and Bangla; AI assistant connects Antigravity, Claude Code, Codex or OpenCode, shows install and sign-in status, writes the task for the stage, and pauses on a brain's quota exhaustion with Resume / Switch brain; Checks, Approvals, Tools (every command as a form), Activity (live job output and the run log), Projects, Settings, Help and Report a problem. Owner-only decisions open a separate terminal window where you type the confirmation, so the app itself never approves. `--shortcut` writes a double-click Desktop launcher. Guide with screenshots: `docs/app_blueprint/03_STUDIO_GUIDE.md` |
| `rosctl hermes status\|enable\|disable\|preview\|save --id ID\|list\|ui\|learn\|lessons\|proposals\|accept-rule\|reject-rule\|rollback-rule\|pin-rules` | app 2: opt-in friction capture outbox (off by default, scrubbed & previewed) plus always-on local learning (`~/.local/share/q1-research-os/lessons/`) that turns repeated scrubbed edits into versioned, context-aware rule proposals (human-accepted, rollbackable, project-pinned). Nothing is ever sent |
| `rosctl maintainer [--inbox DIR]` | app 3, for the OS maintainer: clusters Hermes bundles into frictions, drafts a failing-first regression test, tracks triage in `TRIAGE.csv`. It never changes the OS or a project |
| `rosctl setup [--discipline D] [--include-large] [--install [--yes]] [--verify]` | preflight (OS, Python, RAM, disk), every tool with install method, size and how it is known, cost and login, and a separate list of what needs an account, a key or money; `--install` installs the missing tools after one confirmation (uv tools isolated), writes `~/.local/share/q1-research-os/SETUP_LOCK.json` and verifies each tool; `--verify` reports changes since the lock |
| `rosctl migrate` | convert a v1.x (S0–S10) or v2/v3.x project to the v4 13-stage registry (including `human_review`, `FIGURE_MANIFEST.csv` captions, and v4 deny rules); backs up the previous state first |
| `rosctl change [FILE ...] --reason "..."` | a requirement changed (new journal, new data, narrower question): finds what changed, resets only the affected stage and every later one, logs it in `ledgers/CHANGE_LOG.csv`, says where to redo from. The protocol freeze is kept |
| `rosctl verify` | proof the OS was used: checks the hash chain of `ledgers/STAGE_MANIFEST.jsonl` and that every approval matches it |

**Helpers that write records correctly (use these instead of editing CSV files)**

| Command | What it does | Refuses when |
|---|---|---|
| `rosctl search "<query>" [--source S] [--purpose P] [--year-from Y]` | searches OpenAlex (built in) or any paper-search source, saves the raw result, logs it; `--purpose` = `main`, `counter-evidence`, `grey/regional`, `snowball` | the search fails (nothing is logged) |
| `rosctl add-ref <DOI> [<DOI> ...]` | gets the official BibTeX, gives it a stable citekey, verifies it immediately | the DOI does not resolve (never added) |
| `rosctl fetch-text <citekey> ...` | climbs a legal full-text ladder and saves the source text with an honest `ACCESS:` line: your PDF in `literature/pdfs/<key>.pdf`, your local Zotero library (if configured), OpenAlex open-access locations (publisher, repository or preprint; the text's `VERSION:` line says preprint, accepted, published or unknown, and a registry's own term is marked source-reported), Semantic Scholar, Europe PMC full text, Unpaywall and CORE (each only if you configured an email or key), otherwise the abstract. Shadow libraries are refused. Every attempt goes to `literature/ACCESS_LOG.csv`, emails and keys redacted; when no legal copy is found it prints the next human steps (your institution's login, Research4Life if eligible, asking the author) | no text is legally available |
| `rosctl search-data "<query>" [--source datacite\|zenodo\|dataverse]` | finds candidate datasets in DataCite, Zenodo and a Dataverse installation (Harvard by default; yours with `rosctl config set dataverse_url https://...`), keeps every raw answer in `data/search_raw/`, logs each source in `ledgers/DATA_SEARCH_LOG.csv` and lists candidates with their licence in `data/DATA_CANDIDATES.csv`; when nothing is found it prints how to plan your own data collection. A candidate is a lead: read its licence on the landing page before `rosctl fetch` | every source fails (each failure is still logged) |
| `rosctl journal discover "<journal>" [--type article\|review] [--years N]` / `rosctl journal save <url> --to guide\|exemplar --name <name>` | `discover`: the journal's ISSN, publisher and homepage from OpenAlex (only for an exact name match) and recent open-access exemplar articles of that type in `submission/EXEMPLARS.csv`, raw answers in `submission/discovery_raw/`. `save`: keeps one public guide page (author guidelines, editorial policies, AI policy, artwork) in `submission/guide/` or an exemplar in `submission/exemplars/`, with its URL, time and SHA-256 in that folder's `SOURCES.csv` (a PDF also gets a text copy). The rules then go into `submission/REQUIREMENTS.csv`, each quoted verbatim from a saved page or verified absent from the guide and the exemplars | the name is not an exact match (candidates listed); a page is blocked or needs a login (save it from your own browser); the file exists; a non-http(s) or shadow-library URL |
| `rosctl track show` | the project's proposal track and any conflict (hand-edited state, a PROPOSAL.md Metadata line naming the other track, a brief in a Track B project) | — |
| `rosctl proposal status` | the proposal loop: track (A = drafted from the literature, B = your proposal with a suggestion report), suggestion counts by severity, BLOCKER/MAJOR rows you have not decided, rounds in `proposal/PROPOSAL_ROUNDS.csv`, and whether your approval still matches PROPOSAL.md byte for byte | exits 1 while protocol would be blocked |
| `rosctl config show\|set\|unset [key] [value]` | per-user settings that never enter a project or the repository: `unpaywall_email`, `core_api_key`, `zotero_data_dir`, `dataverse_url` and reserved publisher TDM keys. Stored in `~/.config/q1-research-os/config.json` (only you can read it; `$XDG_CONFIG_HOME` respected); each key can also come from an environment variable (`ROS_UNPAYWALL_EMAIL`, `CORE_API_KEY`, `ROS_ZOTERO_DATA_DIR`, …). `show` masks secrets | unknown key or invalid value |
| `rosctl fetch <URL> --id D1 --license "..." [--max-mb N]` | downloads into `data/raw/D1/`, hashes it, records provenance, makes it read-only | licence missing, file exists, file too large |
| `rosctl add-data <path> --id D1 --origin owner-collected --license "..." --source "..." --ethics "..."` | adds YOUR OWN or restricted data (no URL needed): copies it into `data/raw/D1/`, hashes the file or the whole folder, records origin and ethics, makes it read-only | ethics or source missing, a "public" dataset without URL, target exists |
| `rosctl provenance [--apply]` | finds which results cell each manuscript number came from; `--apply` records only unambiguous matches | ambiguous (`CHOOSE`) or no source (`MISSING`) |
| `rosctl cite-number <value> <file> <locator> --at <place>` | records a chosen number source after checking it | locator or rounding does not match |
| `rosctl log-ai --tool --model --purpose` | records AI assistance for the disclosure statement | — |
| `rosctl declare-ai [--publisher P] [--authors N]` | writes `submission/AI_DECLARATION.md`: an accurate statement from the AI usage log, worded and placed for the journal's publisher (Elsevier, Springer Nature, IEEE, PLOS, Wiley, Taylor & Francis, MDPI, Frontiers or generic). It names the tasks the tools assisted with and never says the AI wrote the work (C117) | — |
| `rosctl flowchart [--spec F] [--out F]` | draws the study flowchart (inputs → design and controls → analysis → verification → outputs) as an SVG from `manuscript/flowchart.json`, through a logged run; it goes right before Methods (C116) | — |
| `rosctl sync-captions` | renders canonical captions from `ledgers/FIGURE_MANIFEST.csv` into manuscript `![caption](...)` embeds so every figure caption has a single source of truth (C120) | — |
| `rosctl brain status\|resume\|clear [--with antigravity\|claude\|codex\|opencode] [--print]` | the AI brain checkpoint: whether the last background run finished, stopped, or paused because the brain's quota ran out (`Paused - Brain Quota Exhausted`); resume with the same brain or switch to another from the same checkpoint | — |
| `rosctl run -- <command>` | runs your analysis and logs it (time, commit, exit code, outputs) | — (a failed run blocks the gate) |
| `rosctl hash <paths>` | prints file hashes for manual provenance | — |
| `rosctl export-docx [--draft] [--with-sources]` | builds `submission/out/manuscript.docx` with pandoc: journal citation style (CSL), figures, your Word template if `submission/reference.docx` exists; `--draft` marks a review copy, `--with-sources` keeps evidence tags for a supervisor | the manuscript gate or the final audit (methodology, statistics, ethics, originality, reviewer) fails (unless `--draft`); pandoc is missing |
| `rosctl report` | writes `submission/FINAL_REPORT.md`: passed, failed, unverified (gate warnings, open HYPOTHESIS/UNKNOWN gap-hunt items) and human-action items (pending or outdated approvals, every checklist override, submitting yourself), including the final audit and the render check | exits 1 while anything fails |
| `rosctl render [--pdf PDF]` | converts `submission/out/manuscript.docx` to PDF with LibreOffice (or takes a PDF you saved from Word), renders every page to an image with poppler and writes `submission/RENDER_REPORT.md`: a compliance matrix and a check of every page | poppler or LibreOffice is missing (BLOCKED); no Word file yet |
| `rosctl packet <stage>` | writes `review/PACKET_<stage>.md` for the owner before an approval: decision, evidence, open risks, likely reviewer questions with an answer template, checklist and overrides (English and Bangla) | the stage needs no approval (exit 2); exits 1 while the gate fails, but still writes the packet |
| `rosctl checklist list\|add [<stage>] [--text "..."]` | shows the approval checklists and overrides; adds a project item | the item is under 6 words or the stage needs no approval; the overrides file was edited by hand |

**Verification**

| Command | What it does |
|---|---|
| `rosctl domain list` / `rosctl domain init <discipline>` | the 96-discipline registry; install a pack into a project still on the blank template (tier A = deep pack, otherwise a weak skeleton the literature gate makes you fill from verified references) |
| `rosctl knowledge propose --target T --text X --source DOI` | propose a change to a domain pack or the registry (source must resolve; nothing changes yet); `rosctl knowledge list` shows proposals and their status. **Human only:** `rosctl knowledge accept K0001` / `rollback K0001` |
| `rosctl lesson "<text>" --evidence <file, @citekey or DOI>` | keep a verified lesson in `ledgers/LESSONS.csv` |
| `rosctl import-proposal FILE` | bring in your proposal (.docx, .pdf, .md, .txt): original kept read-only, report of found and missing sections; never overwrites your PROPOSAL.md |
| `rosctl lint-proposal` | check the proposal (0–100 readiness score) |
| `rosctl verify-refs` | re-verify every reference against registries (doi.org, OpenAlex retraction status) |
| `rosctl verify-deps` | check every declared package exists and is not brand new (anti-"slopsquatting") |
| `rosctl check <name>` | run one check: `refs`, `numbers`, `citations`, `stats`, `splits`, `recompute`, `review`, `manuscript`, `language`, `code`, `schema`, `outputs`, `environment`, `ai-log`, `cleaning`, `quotes`, `metric-split`, `reviewers`, `permissions`, `journal`, `style`, `execution`, `readability` (internal IDs, length, leak words), `figure-text` (words drawn in figure PDFs), `captions` (single source of truth & standalone completeness), `figure-consistency` (panels, axis units, legend-series parity, SVG text overlaps), `stats-rigor` (bootstrap smoothing, Holm bounds, vacuous CV controls, outliers, temporal coverage), `cleaning-truth` (dict-key collisions & row-count verification), `ledger-integrity` (unique IDs & exact claim lines), `ref-completeness` (cited refs, rendered References, no dangling `[Source:]`), `hermes-rules` (accepted local Hermes learned lint/gate rules), `human-review-lock` (human-only edit & freeze lock during/after `human_review`), `latex-submission` (LaTeX-first requirement, official template SHA-256 provenance, Aries EM 2025 compliance & compile log checks). Add `--json` to `status`, `gate`, `next` or `check` for machine-readable output |
| `rosctl human-review brief\|analyse\|status\|sign-off` | stage `human_review` workflow: `brief` writes bilingual EN+BN `review/HUMAN_REVIEW_BRIEF.md`, `analyse` diffs human edits + teaches Hermes locally + re-runs gates + writes AI-suggestions-only `HUMAN_REVIEW_SUGGESTIONS_rN.md`, `status` shows rounds & freeze hash, `sign-off` (HUMAN ONLY) freezes the accepted manuscript after typing `I ACCEPT FINAL MANUSCRIPT` |
| `rosctl template list\|fetch\|verify` | official publisher LaTeX template catalog (`elsarticle`, `sn-jnl`, `IEEEtran`, `mdpi`, `frontiers`, `plos`, `wiley`, `tandf`), local archive installation into `submission/template/` with SHA-256 provenance in `submission/TEMPLATE_SOURCE.csv`, and tampering/invented-class verification (`C127`) |
| `rosctl export-latex [--template ID] [--compile] [--draft]` | convert checked Markdown manuscript into official-template, Aries-EM-2025-compliant LaTeX (flat folder, cited-only `references.bib`, `booktabs`, manifest captions, flat vector figures) and optionally compile + audit `.log` (`C127`) |
| `rosctl build-pack` | assemble the complete flat submission pack under `submission/out/pack/` with `UPLOAD_ORDER.txt` and `HUMAN_SUBMISSION_PLAYBOOK.md` (never submits) |

**Human only (refused inside AI sessions)**

| Command | What it does |
|---|---|
| `rosctl approve understanding\|literature\|protocol\|review\|submission [--note]` | your approval, with a short checklist; needs a current review packet; protocol freezes the protocol; review shows a random spot-check |
| `rosctl track set A\|B --reason "..."` | choose or switch the proposal track; a switch resets every pass and approval and is logged in the hash chain |
| `rosctl approve proposal [--note]` | after the literature approval: you acknowledge the undecided MINOR suggestions in one step (BLOCKER and MAJOR rows need your own decision and note first) and type the first 12 characters of the PROPOSAL.md SHA-256. One changed byte later voids the approval and opens a new round; protocol waits for it |
| `rosctl checklist remove <id> --reason "..."` | drop a checklist item that does not apply to this project (reason of >= 8 words; logged and shown in every packet) |
| `rosctl relock-tests --reason "..."` | accept changed tests after analysis |
| `rosctl ack-injection <file>` | confirm you inspected a source flagged for hidden instructions |
| `rosctl retain-run <folder> --reason "..." [--run-log TS] [--decision TS]` | keep a failed or aborted run folder unchanged (Rule 8): hashes every file, records the RUN_LOG row (exit code) or the DECISION_LOG entry and your reason in the hash-chained `ledgers/RETAINED_RUNS.jsonl`; its files are then a warning, and block again if a byte changes, a file disappears or one is cited |
| `rosctl rehash-data <id> --reason "..."` | re-record the hash of a git-clone dataset after git bookkeeping changed it, only after git shows HEAD as recorded, no file differing from HEAD and a connected object store; old and new hashes go to DATA_PROVENANCE notes and STAGE_MANIFEST |

## 11. Your approvals: the human checklist

Before each approval the agent runs `rosctl packet <stage>` and gives you `review/PACKET_<stage>.md`: what you are
deciding, the evidence, the risks still open and the questions a journal reviewer is likely to ask, in English and
Bangla. Read it first; `rosctl approve` refuses while it is missing or out of date. You can add project items to a
checklist (`rosctl checklist add <stage> --text "..."`) or remove one with a written reason; every change is
logged and shown in every packet.

`rosctl approve` asks you to type `yes` to a short list of things only a human can confirm (29 items in
total), for example:

- **understanding:** "I wrote 'In my own words' myself, answered the examiner's questions without AI help, and can explain the core concepts, main methods and open debates of my topic."
- **literature:** "I read the three closest papers in full text myself." "Novelty rests on evidence, not on missing search hits."
- **protocol:** "Every protocol constant (doses, varieties, seasons, units) comes from cited official sources."
- **review:** "No overstatement: no may→does, lab→field, correlation→causation." "I can explain and defend every analysis myself." Plus a random sample of 3 numbers and 3 claims you must check against the source.
- **submission:** "Ethics, funding and data-availability statements are true." "No confidential material was sent to AI services that policy forbids." "I revised every section in my own words and can explain every sentence and number without the AI."

Typing `yes` means you take responsibility. The checklist is only as strong as your honesty.

---

# Part C — Trust it

## 12. How fabrication and mistakes are blocked

The framework maps **136 known failure modes** of AI-assisted research to concrete controls
([full matrix](docs/ERROR_CONTROL_MATRIX.md)): 119 automated, fail-closed checks and 29 human checklist
items (148 total). A test fails if any of the 136 lacks a control. Examples:

| Risk | What stops it |
|---|---|
| Invented or wrong references | every reference resolved at doi.org; title, year and first author must match; retracted papers blocked |
| Citing a paper for something it does not say | the quote must be found in the saved source text; reviewers and your spot-check confirm meaning |
| An approval kept after its evidence changed | every approval stores the hashes of what you judged in a hash-chained manifest; any change blocks the gates until `rosctl change` resets the affected stages and you approve again |
| Numbers nobody computed | every number in the paper must be a correct rounding of one exact cell of a results file produced by a logged run |
| Results changed after the fact | outputs are fingerprinted per run; stale or hand-edited files block; tests are locked after analysis |
| Data leakage | split manifests must show no group (site, year, country) in both training and test |
| Statistical mistakes | p-values recomputed from the reported statistics; ANOVA, mixed-model, ML and causal designs must state their safeguards |
| Fake data when a file is missing | analysis code with synthetic-data generators or silenced errors is blocked |
| Hallucinated software packages | packages verified on PyPI/CRAN before installation |
| Misleading language | "proves", "highly significant", unhedged "first study", ± without SD/SE are blocked |
| Hidden instructions in PDFs | sources scanned; flagged files blocked until you inspect them |
| The AI approving its own work | approvals refused in AI sessions; independent reviewers required |

## 13. Ledgers: the audit trail

| File | What it records | Written by |
|---|---|---|
| `ledgers/SEARCH_LOG.csv` + `literature/search_raw/` | every search and its raw result | `rosctl search` |
| `refs/refs.bib` + `ledgers/REFERENCE_VERIFICATION.csv` | references and their registry check | `rosctl add-ref`, `verify-refs` |
| `literature/text/` | source texts with ACCESS line | `rosctl fetch-text` |
| `literature/CLOSEST_WORK.csv` | the 10+ closest studies and their overlap | agent |
| `ledgers/CLAIM_SUPPORT.csv` | for each citation: location, quote, support level | agent |
| `ledgers/DATA_PROVENANCE.csv` | each dataset: URL, licence, hash | `rosctl fetch` |
| `data/SCHEMA.csv`, `ledgers/DATA_CLEANING_LOG.csv` | units, ranges, cleaning steps | agent / scripts |
| `ledgers/RUN_LOG.csv`, `ledgers/OUTPUT_MANIFEST.jsonl` | every run and the files it produced | `rosctl run` |
| `ledgers/NUMBER_PROVENANCE.csv` | each manuscript number → results cell | `rosctl provenance`, `cite-number` |
| `ledgers/RECOMPUTATION_AUDIT.csv` | key numbers computed twice | analysis scripts |
| `ledgers/AI_USAGE_LOG.csv` | AI tools, models, dates, purposes | `rosctl log-ai` |
| `ledgers/DEPENDENCY_VERIFICATION.csv` | package checks | `rosctl verify-deps` |
| `ledgers/DECISION_LOG.csv` | every choice between alternatives | agent |
| `review/` | reviewer reports, scorecard, issues, responses | reviewers |
| `submission/JOURNAL_CHECK.csv` | journal facts you verified | you |

If an editor questions a result, these files are your answer.

## 14. Evidence: tests, pilot, platforms

- **Tests:** 496 automated tests (unit, control, red-team, audit-hardening, end-to-end with fault injection and a real Word
  export), green in CI on Python 3.9, 3.12, 3.13 and 3.14 (pandoc installed, so the export tests run). Targeted mutation testing (`python3 tests/mutation/run.py`):
  477 mutants across 17 phases (v1.5–v3.2 checks), each run against a clean worktree of the commit; a release needs every
  mutant killed, with no target skipped (a CI test keeps every target locatable).
- **Pilot study** ([report](docs/PILOT_2026-11.md)): a real cross-country cereal-yield question run from
  proposal to manuscript draft in about 48 minutes of agent time. Helpers wrote 80+ records that previously
  had to be hand-written; the data-schema check caught a genuine error in public FAO data; the pilot also
  found and fixed three framework bugs. The human gates (literature, protocol, review, submission) were left for the owner, by design.
- **Claude Code:** rules (`CLAUDE.md`) and the six skills were loaded and invoked at runtime; the approval
  guard refused. Project permissions apply only when Claude Code is started inside the project folder.
- **Antigravity (`agy` CLI):** rules and the six skills discovered; the agent named the correct helper
  commands and the prompt-injection rule. Running commands from headless Antigravity was not verified.

## 15. Honest limits

- **No acceptance guarantee.** Significance, timing and reviewers are outside anyone's control.
- **Meaning is judged by people.** Whether a cited passage truly supports a claim, or whether a method fits the
  question, is checked by reviewers and by your checklist, not by code. 30 of the 136 risks keep a high
  residual risk for this reason (see the matrix).
- **Pattern-based checks have gaps:** numbers written as words, non-standard statistics notation, new kinds
  of hidden instructions.
- **Local files can be forged by someone with full shell access.** The protection is agent permissions and
  the rules, not cryptography.
- **Time saved has not been measured against a manual baseline.** The pilot measured agent time only.
- **Computational research only.** Field and lab data collection are outside the scope.
- **No AI-detector guarantee.** The style check removes generic LLM prose; it does not make text
  "undetectable", and no tool can promise that. Declare AI use; revise the text yourself (H28).
- **Journal rules are only as good as the saved guide.** Limits are cross-checked against the guide's text;
  scope fit and editorial taste remain human judgements.

---

# Part D — Reference

## 16. Project folder layout

```
my-paper/
├── PROPOSAL.md                          your research brief
├── AGENTS.md  CLAUDE.md  GEMINI.md      the rules every agent follows (identical copies)
├── .claude/settings.json                Claude Code permission rules
├── .claude/skills/ .agents/skills/ .agent/skills/   the six q1-* skills (+ optional extras)
├── .ros/                                state, domain pack, rubric, controls (rosctl only)
├── literature/   SEARCH_PROTOCOL.md · search_raw/ · text/ · CLOSEST_WORK.csv · NOVELTY_VERDICT.md · pdfs/
├── protocol/     PROTOCOL.md (frozen at protocol; changes only under "Deviations")
├── data/         raw/ (read-only, hashed) · processed/ · DATA_CARD.md · SCHEMA.csv
├── analysis/     scripts · tests/ · recompute/
├── results/      outputs of logged runs only · splits/
├── manuscript/   manuscript.md · figures/ · tables/
├── refs/         refs.bib
├── ledgers/      the audit trail (section 13)
├── review/       reviewer reports · scorecard · issues · response letter
└── submission/   cover letter · checklist · journal check · guide for authors
```

## 17. Domain packs and adding your discipline

Each pack has six files copied into `.ros/domain/`: `DOMAIN.md` (subfields, what makes work Q1, search
vocabulary), `DATASETS.md`, `METHODS.md` (expected baselines), `PITFALLS.md`, `REPORTING.md` (reporting
guidelines such as TRIPOD+AI, STROBE, PRISMA 2020), `JOURNALS.md` (no quartile claims: verify yourself).

Coverage has three tiers, and every `rosctl status` and `rosctl gate` prints the project's tier:

| Tier | What you get | Disciplines |
|---|---|---|
| A: deep pack | hand-checked methods, datasets, pitfalls, reporting, journals | **agriculture** (13 subfields), **software-engineering** |
| B: registry | one row in `core/DISCIPLINES.csv`: reporting guidelines, main databases, typical design risks, a source URL | 96 disciplines (`rosctl domain list`) |
| weak (project time) | `rosctl init --domain <id>` or `rosctl domain init <id>` builds a skeleton from the registry row; the literature gate blocks until METHODS, PITFALLS and REPORTING are filled and cite only references in `refs.bib` | every tier B discipline |

Honest limits of the registry: guideline and database names are pointers written by the maintainers
(INFERRED), not hand-checked per discipline. Only the source URLs were machine-checked
(`python3 bin/check_discipline_urls.py` records the HTTP status and date per row; on 2026-11-28, 65 of 86
distinct URLs answered 200–399 and 21 answered 403, which means the server is up but refuses automated
clients). Confirm everything at the literature stage.

Improving shared knowledge: `rosctl knowledge propose` records a proposal (target: a tier A pack file or the
registry; core rules can never be targeted) only if its DOI/URL source resolves. The owner reviews it and runs
`rosctl knowledge accept K0001` (human only), which applies it, bumps `knowledge/VERSION` and logs it in
`knowledge/CHANGELOG.md`; `rosctl knowledge rollback K0001` restores the exact earlier bytes. Commit the result
with git. To add a new deep pack: copy `domains/_template/` to `domains/<your-field>/`, fill the six files with
real, checkable information, set its registry tier to A, and open a pull request.

## 18. Troubleshooting

| Problem | Fix |
|---|---|
| `rosctl: command not found` | add `~/.local/bin` to PATH, open a new terminal |
| `approve` says REFUSED | run it in your own terminal app, not the agent's |
| "not verified against a registry" | `rosctl verify-refs` (needs internet) |
| "no saved source text" | `rosctl fetch-text <citekey>` |
| "has no row in NUMBER_PROVENANCE" | `rosctl provenance --apply`, then `cite-number` for `CHOOSE` items |
| "not produced by a logged run" / "STALE" | regenerate with `rosctl run -- <script>` |
| "PROTOCOL.md changed after freeze" | restore it; record changes only under "Deviations" |
| "sha256 mismatch" | raw data changed; restore it from the source |
| "dependency not verified" | `rosctl verify-deps` before installing |
| "possible prompt injection" | read the file yourself, then `rosctl ack-injection <file>` |
| Agent edits raw data despite permissions | start Claude Code inside the project folder |
| Anything else | `rosctl next` groups every blocker with its fix |

More: [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md#7-troubleshooting).

## 19. FAQ

**How much work does the AI really do?** In the pilot, the agent did all searching, downloading, coding,
re-computation, figures and drafting, and the helpers wrote the records. The remaining human work is the
research question, reading key papers, five stage approvals plus the proposal lock, arranging independent review and submitting.
"Hours saved" against a manual baseline has not been measured yet.

**Can I use it for my discipline?** Yes, the pipeline is discipline-agnostic. Pick your discipline from
`rosctl domain list`; if it has no deep pack, the project gets a weak skeleton and the literature gate makes the
agent fill it from verified references.

**Does it work offline?** The gates work offline. Searching, adding references, downloading and verifying
need internet.

**Can I skip a stage?** No. Gates are cumulative. If a check truly does not apply, record why in
`ledgers/DECISION_LOG.csv` and open an issue.

**Is my data sent anywhere?** Only to the services you call (OpenAlex, doi.org, Crossref, PyPI, data
sources). Never upload confidential data or manuscripts to AI services your institution or journal forbids.

## 20. Repository layout, contributing, citation, license

```
q1-research-os/
├── bin/          rosctl.py (commands, CLI) · rosstages.py (stage gates) · roschecks.py (number, citation, review checks)
│                 rosproposal.py (proposal lint) · rosbase.py (constants, utilities) · rosqa.py (content checks)
│                 rosrefs.py (references, packages) · rosstats.py (p-values) · rosauto.py (helpers)
│                 rosjournal.py (journal profile, export) · rosfig.py (figure size, palette, fonts)
│                 rosrender.py (page render) · rospacket.py (review packets, final audit and report) · rossetup.py (setup) · gen_matrix_doc.py
├── core/         CONSTITUTION.md · Q1_RUBRIC.md · CONTROLS.csv · ERROR_CONTROLS.csv
├── skills/       q1-pipeline (+ stages intake…revision) · q1-proposal · q1-literature · q1-verify · q1-review · q1-write
├── domains/      agriculture · software-engineering · _template (deep packs; 96 disciplines in core/DISCIPLINES.csv)
├── knowledge/    proposals, version and changelog for pack/registry updates (`rosctl knowledge`)
├── templates/    the project skeleton copied by `rosctl init`
├── examples/     worked proposal
├── docs/         WORKFLOW · GUIDE_BN · SETUP_GUIDE · PLAYBOOK · PROPOSAL_GUIDE · ERROR_CONTROL_MATRIX · PILOT_2026-11
├── tests/        496 tests (incl. red-team & audit-hardening; mutation/ holds the 477-mutant harness)
├── install.sh · tools.lock · RELEASE_POLICY.md · CHANGELOG.md · CITATION.cff · LICENSE
```

- **Contributing:** [CONTRIBUTING.md](CONTRIBUTING.md). Never weaken a check to make something pass;
  open an issue about the false positive instead. Releases follow [RELEASE_POLICY.md](RELEASE_POLICY.md).
- **Citation:** [CITATION.cff](CITATION.cff); also declare the framework in your AI-use statement.
- **License:** MIT. Built on open-source work including K-Dense scientific-agent-skills, claude-scholar,
  PaperQA2, paper-search-mcp, refchecker, bibvet, zotero-mcp, OpenAlex, Crossref and doi.org.
