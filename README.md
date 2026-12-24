<p align="center"><img src="packaging/icons/ros.svg" width="120" alt="ROS logo"></p>

# Q1 Research OS

**A research framework and desktop app for AI coding agents (Antigravity, Claude Code, Codex, OpenCode, and any agent
that reads `AGENTS.md`). You write one clear research proposal and fix your manuscript `writing_profile`. Your AI
brain reads the stage context manifest first, searches literature, acquires hashed data, runs tested analyses, builds
figures, and drafts the paper. `rosctl` enforces 146 automated fail-closed gates and 31 mandatory human checks across
13 stages (including a protected human-only `human_review` stage and LaTeX-first submission), so only you approve
major decisions and only you submit.**

[![ci](https://github.com/Siam-449840/q1-research-os/actions/workflows/ci.yml/badge.svg)](https://github.com/Siam-449840/q1-research-os/actions/workflows/ci.yml)
[![release](https://img.shields.io/github/v/release/Siam-449840/q1-research-os?label=release)](https://github.com/Siam-449840/q1-research-os/releases/latest)
![license](https://img.shields.io/badge/license-MIT-blue)
![python](https://img.shields.io/badge/python-%E2%89%A53.9-blue)
![deps](https://img.shields.io/badge/runtime%20deps-none%20(stdlib)-brightgreen)

> **Honest promise.** No tool can guarantee that a journal accepts your paper. What Q1 Research OS removes are the
> avoidable, mechanical, and integrity reasons for desk rejection or retraction: invented references, unprovenanced
> numbers, data leakage, vacuous tests, silent scope creep, unseeded ML runs, caption/figure mismatches, academic
> language violations, and unverified LaTeX templates. It maps **166 known failure modes** to **177 controls**
> (**146 automated** + **31 human**) and was field-tested on a [real pilot study](docs/PILOT_2026-11.md).

---

## Contents

> **Quick paths.** Copy-paste prompts for every stage: [docs/WORKFLOW.md](docs/WORKFLOW.md) · বাংলা গাইড: [docs/GUIDE_BN.md](docs/GUIDE_BN.md)

**Part A — Understand it**
1. [What it is, in one picture](#1-what-it-is-in-one-picture)
2. [Who it is for, and what you still have to do](#2-who-it-is-for-and-what-you-still-have-to-do)
3. [Core safeguards (v4.1)](#3-core-safeguards-v41)

**Part B — Use it**
4. [Install (10 minutes)](#4-install-10-minutes)
5. [Your first project, step by step](#5-your-first-project-step-by-step)
6. [Writing the proposal and `writing_profile`](#6-writing-the-proposal-and-writing_profile)
7. [The 13 stages: what the AI does, what you do, what is checked](#7-the-13-stages)
8. [Working with Claude Code](#8-working-with-claude-code)
9. [Working with Antigravity, Codex, OpenCode and other agents](#9-working-with-antigravity-codex-opencode-and-other-agents)
10. [Every command, explained](#10-every-command-explained)
11. [Your approvals: the human checklist](#11-your-approvals-the-human-checklist)

**Part C — Trust it**
12. [How fabrication and mistakes are blocked](#12-how-fabrication-and-mistakes-are-blocked)
13. [Ledgers: the audit trail](#13-ledgers-the-audit-trail)
14. [Evidence: tests, mutation suite, pilot, platforms](#14-evidence-tests-mutation-suite-pilot-platforms)
15. [Honest limits](#15-honest-limits)

**Part D — Reference**
16. [Project folder layout](#16-project-folder-layout)
17. [Domain packs and adding your discipline](#17-domain-packs-and-adding-your-discipline)
18. [Troubleshooting](#18-troubleshooting)
19. [FAQ](#19-faq)
20. [Repository layout, contributing, citation, license](#20-repository-layout-contributing-citation-license)

---

## The Research Studio app (one window, full OS included)

`rosctl studio` (or opening the desktop app directly) launches **Q1 Research Studio** on your computer only
(`127.0.0.1`, token-protected). Installing the desktop app installs the **entire OS** — all 13 stages, all 177
controls, 166 error modes, 6 skills, 13 stage playbooks, 4 versioned brain prompt templates, 96 disciplines, Hermes
local learning, and the CLI (`"Q1 Research Studio" --help`) — with zero Python or git install required.

### Download the app (macOS, Windows, Linux)

Click your system to download the newest release.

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

**Updates are automatic from 4.1.2 on.** The macOS app and the installed Windows app check for a new release at each
launch, download and verify it (SHA-256), and install it when you quit; the next launch is the new version. Turn it
off with `rosctl config set auto_update off`. The Linux packages and the Windows portable .zip do not update
themselves: download them again. Apps older than 4.1.2 have no updater, so install 4.1.2 once by hand.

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
[section 4](#4-install-10-minutes). Maintainers: no manual release step. A merge to `main` that bumps `VERSION` in
`bin/rosbase.py` (plus `CITATION.cff` and `CHANGELOG.md`) builds all three on GitHub Actions, runs full bundle-parity
smoke checks, and publishes release `vVERSION`, so the download links above always serve `main`; a pull request that
changes app files under an already released `VERSION` fails CI (`packaging/release_guard.py`)
(`.github/workflows/release.yml`, `packaging/build.py`; signing guide: [packaging/SIGNING.md](packaging/SIGNING.md)).

| Give the work to your AI | Check the work, copy one message back |
|---|---|
| ![What to do now: choose your AI, copy the task, then check the work](docs/screenshots/01_give_the_work.jpg) | ![The open problems of the step and one button that copies the message for the AI](docs/screenshots/02_check_the_work.jpg) |
| **My approvals: only you, in a secure window** | **Settings: install what is missing with one button** |
| ![The approval that waits, the approvals already given, and those that come later](docs/screenshots/03_my_approvals.jpg) | ![The tools the OS uses, which are installed, and one install button](docs/screenshots/04_settings_tools.jpg) |

### Four AI brains, mandatory context step, quota failover & Hermes local learning

```mermaid
flowchart LR
  S[Research Studio] -->|rosctl context stage + versioned prompt| AG[Antigravity agy]
  S --> CC[Claude Code]
  S --> CX[Codex]
  S --> OC[OpenCode]
  CC & CX & OC -->|read manifest & quote verbatim C128| J[Logged work via rosctl run]
  J -->|429 / quota / usage limit| P[["Paused - Brain Quota Exhausted<br/>checkpoint saved atomically"]]
  P -->|Resume / Hot-switch| CC & CX & OC & AG
  J -->|finished| G[rosctl gate stage]
  G -->|researcher edits in human_review| H[Hermes local lessons C125<br/>scrubbed, human-accepted, pinned]
  H -->|injected into next prompts| S
```

- **Read-before-work (`C128`):** Every Studio task calls `rosctl context <stage>` to write a stage reading manifest
  (`.ros/context/<stage>_manifest.json` + `_brief.md` containing current blockers, `writing_profile`, and accepted
  Hermes lessons). The brain must summarize every manifest file with line refs and verbatim quotes before editing.
- **Quota failover:** Background runs hitting 429/usage limits save an atomic checkpoint outside the project; resume
  with the same brain or hot-switch (`rosctl brain resume --with codex`) using `core/prompts/resume_checkpoint.md`.
- **Hermes local learning (`C125`):** Repeated scrubbed researcher corrections in `~/.local/share/q1-research-os/lessons/`
  cluster into versioned rule proposals; only the human accepts, rejects, rolls back, or pins them per project so core
  rules never mutate mid-study.

### The 13 stages: from intake through protected Human Review to LaTeX-first Submission

```mermaid
flowchart LR
  I[0 · intake<br/>proposal + writing_profile] --> U[1 · understanding 🔒] --> L[2 · literature 🔒] --> P[3 · protocol 🔒<br/>frozen + journal guide]
  P --> D[4 · data<br/>hashed + cleaning truth] --> A[5 · analysis<br/>tested + seeded + scoped] --> R[6 · recompute<br/>independent check]
  R --> F[7 · figures<br/>units + palette + captions] --> M[8 · manuscript<br/>provenance + language C130] --> V[9 · review 🔒<br/>4 independent reviewers]
  V --> HR["10 · human_review 🔒<br/>human-only edits + AI suggestions<br/>sign-off: I ACCEPT FINAL MANUSCRIPT"]
  HR --> SUB["11 · submission 🔒<br/>LaTeX-first Aries EM 2025 / Word<br/>HARD STOP: OS never submits"]
  SUB --> REV["12 · revision<br/>Response to Reviewers C52/C96"]
```

---

# Part A — Understand it

## 1. What it is, in one picture

```mermaid
flowchart TB
  subgraph You["👤 You (the researcher)"]
    P[PROPOSAL.md + writing_profile<br/>your idea & language rules]
    A1{{6 stage approvals 🔒<br/>understanding · literature · protocol<br/>review · human_review · submission}}
  end
  subgraph Agent["🤖 AI brain (Claude Code / Antigravity / Codex / OpenCode)"]
    K[6 skills + 13 stage playbooks<br/>4 versioned prompt templates]
    W[context manifest · search · data · code · figures · draft]
  end
  subgraph Gatekeeper["🛡️ rosctl (code, not prompts)"]
    H[helpers that write<br/>records correctly]
    G[146 automated gates C01–C146<br/>+ 31 human checks H01–H31]
    L[(ledgers + STAGE_MANIFEST<br/>hash-chained audit trail)]
  end
  P --> K --> W --> H --> L --> G
  G -- "blocked: fix it" --> W
  G -- "needs human" --> A1
```

The research runs through **13 stages** (`intake` to `revision`) defined in [`core/STAGES.csv`](core/STAGES.csv).
Gates are **cumulative**: checking a later stage re-verifies every earlier stage so later edits never silently break
earlier guarantees. **7 stages** require human terminal approval (`understanding`, `literature`, `protocol`, `review`,
`human_review`, `submission`, `revision`), plus the `proposal` SHA-256 lock (`rosctl approve proposal`).

## 2. Who it is for, and what you still have to do

Q1 Research OS is built for **computational and secondary-data research** (statistics, ML, modelling,
empirical software engineering, remote sensing, bioinformatics, social science quantitative analysis). It ships with
deep packs for **agriculture** and **software-engineering**, a blank `_template`, and a **96-discipline** registry.

| The AI brain does | You do (and only you can) |
|---|---|
| reads stage context manifest (`rosctl context`) and playbooks | define the research question, hypotheses, and Stage 0 `writing_profile` |
| logged literature searches, DOI verification, legal full-text fetch | read the 3 closest papers yourself and explain the field (`understanding`) |
| protocol draft, journal guide capture, hashed data acquisition | approve `literature`, lock `PROPOSAL.md`, and freeze `protocol` |
| seeded, tested, scope-checked code + independent re-computation | judge scientific plausibility and arrange independent reviewers (`review`) |
| publication figures, canonical captions, evidence-bound draft | revise the final manuscript yourself in `human_review` and type `I ACCEPT FINAL MANUSCRIPT` |
| official-template LaTeX (Aries EM 2025) or Word pack + final audit | verify the journal, run institutional similarity check, approve `submission`, and **submit** |

## 3. Core safeguards (v4.1)

1. **Read before work (`C128`).** Every brain runs `rosctl context <stage>` and quotes verified lines from every file of the first reading before editing; the other files are listed with the reason to open them.
2. **Gates, not promises.** Every number, citation, test, caption, cleaning step, GRIM/CI statistic (`C136`), and academic-language rule is verified by deterministic Python code.
3. **End-to-end legal literature & provenance (`C133`–`C135`, `C138`–`C140`).** Built-in search across **9 legal open APIs** (`openalex`, `crossref`, `semantic_scholar`, `arxiv`, `pubmed`, `europe_pmc`, `dblp`, `hal`, `core`), co-citation snowballing, PRISMA 2020 screening ledger (`C133`), Crossref+OpenAlex retraction / preprint-upgrade / OpenReview checks (`C134`), 3-signal PDF integrity preflight & smart legal deposit (`C135`), Poppler figure extraction (`C139`), offline interactive citation graph + read-only derived Obsidian vault (`C140`), and a 5-minute `rosctl quick` explore mode (`C138`) that cannot leak into gated manuscripts.
4. **Researcher-fixed `writing_profile` (`C130`).** Author count (`single`/`multiple`), language (default English, or Bangla/other if journal requires), US/UK variant, style, and voice are set at Stage 0 and locked to the researcher after approval.
5. **No silent scope creep (`C129`) & multi-LLM eval (`C141`).** Unrequested boilerplate, orphan scripts, and unused dependencies are blocked; `rosctl eval` benchmarks deterministic, saved-replay, or opt-in live brains across 10 adversarial scenarios including a five-role blinded review.
6. **Protected `human_review` (`C126`, `H30`).** Between independent review and submission, AI write-access to the manuscript is locked; you edit directly, AI gives suggestions only, Hermes learns locally from scrubbed diffs (`C125`), and you freeze the final manuscript with `I ACCEPT FINAL MANUSCRIPT`.
7. **LaTeX-first official submission & double-blind audit (`C127`, `C137`).** Whenever a journal accepts LaTeX, `rosctl` verifies the official publisher template archive by SHA-256 (never inventing `.cls` files), enforces Aries Editorial Manager 2025 flat-folder rules, audits compile logs and double-blind residue (Markdown, `.tex`, DOCX XML, PDF `/Author`), and never submits automatically.

---

# Part B — Use it

## 4. Install (10 minutes)

**Non-programmers:** [Download the desktop app](#download-the-app-macos-windows-linux) — no Python, git, or terminal setup needed.
The steps below install from source (developers, Intel Macs, CLI workflows).

**Requirements:** Python 3.9+, git, and one AI brain ([Antigravity](https://antigravity.google),
[Claude Code](https://claude.com/claude-code), [Codex](https://developers.openai.com/codex), or
[OpenCode](https://opencode.ai)). [uv](https://docs.astral.sh/uv/getting-started/installation/) is optional for extra tools.

**macOS and Linux**

```bash
git clone https://github.com/Siam-449840/q1-research-os.git
cd q1-research-os
./install.sh                 # puts `rosctl` on your PATH (~/.local/bin)
rosctl studio --shortcut     # Desktop launcher for the app (Linux: .desktop entry)
rosctl studio                # opens Q1 Research Studio in your browser
```

**Windows (PowerShell)**

```powershell
git clone https://github.com/Siam-449840/q1-research-os.git
cd q1-research-os
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Shortcut
rosctl studio
```

Optional tools & preflight:

```bash
rosctl setup             # preflight + every tool with size, cost and login; installs nothing
rosctl setup --install   # after one confirmation: installs missing free tools, locks and verifies them
```

More detail: [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md).

## 5. Your first project, step by step

**Step 1 — Create the project** (one folder per paper):

```bash
rosctl init ~/research/my-paper --domain agriculture --track B   # 96 disciplines in `rosctl domain list`
cd ~/research/my-paper
```

**Step 2 — Fill `PROPOSAL.md` (including `### Writing Profile`).** See
[section 6](#6-writing-the-proposal-and-writing_profile) and the
[worked example](examples/agriculture-rice-yield-transfer/PROPOSAL.md). Check it anytime:

```bash
rosctl lint-proposal
rosctl writing-profile check
```

**Step 3 — Start your AI brain inside the project folder** (or use **What to do now** in Research Studio, which
automatically generates `.ros/context/<stage>_manifest.json` and builds a versioned prompt):

```text
Use the q1-pipeline skill. Run `rosctl context intake`, read every manifest file, save your context summary with
`rosctl context intake --save-from <file>`, then work through the stages using rosctl helpers. Stop at every human gate.
```

**Step 4 — Approve human gates yourself** in your own interactive terminal (never inside an AI session):

```bash
rosctl packet literature
rosctl approve literature   # then proposal, protocol, review, human_review, submission
```

**Step 5 — Final Human Review & Personal Submission.** In `human_review`, revise `manuscript/*.md` yourself, run
`rosctl human-review analyse`, sign off with `I ACCEPT FINAL MANUSCRIPT`, assemble the submission pack
(`rosctl export-latex --compile && rosctl build-pack`, or `rosctl export-docx && rosctl render`), approve
`submission`, and upload personally in the journal's browser portal.

> **Need a 5-minute exploratory search without setting up a full project?** Use `rosctl quick` (`C138`):
>
> ```bash
> rosctl quick search "spatial cross-validation" --source openalex --year-from 2020
> rosctl quick snowball 10.1111/ecog.02881 --direction both
> rosctl quick verify 10.1111/ecog.02881 10.1016/0022-1694(70)90255-6
> rosctl quick promote <quick_dir> --to ~/research/my-paper   # moves verified raw JSON into SEARCH_LOG.csv
> ```
>
> Exploratory outputs are stamped `UNGATED_EXPLORATORY` with a SHA-256 manifest and cannot bypass stage gates.

## 6. Writing the proposal and `writing_profile`

`PROPOSAL.md` has 15 sections (0–14) plus the mandatory Stage 0 **`### Writing Profile`** block inside `## 0. Metadata`
(also manageable via `rosctl writing-profile` and Research Studio):

| Field | Allowed values | Effect (`C130`) |
|---|---|---|
| `author_count` | `single (1)` / `multiple (N)` | `single` forbids `"we"`/`"our"` (no royal we); `multiple` allows `"we"` |
| `manuscript_language` | default `English`; `Bangla` / other only if journal requires it | selects English or Bangla academic ruleset |
| `english_variant` | `US` / `UK` (or `not applicable` if non-English) | blocks US/UK spelling mixing (`analyze`/`analyse`, `color`/`colour`) |
| `discipline_style` | `STEM` / `Social science (APA 7)` / `Humanities` / `journal-defined` | voice, citation, and bias-free language rules |
| `voice_preference` | `journal default` / `active "we" allowed` / `mostly passive` | Methods voice (`single` conflicts with `active "we"`) |
| Journal guide quotes | `guide_url` + 6 items (`language`, `US/UK`, `voice/person`, `tense`, `abbreviations`, `units`) | quoted from official guide or `"not specified in guide"`; journal change forces re-check |

Proposal approval blocks while any required field is empty. After `rosctl approve proposal`, only the human researcher
can modify `writing_profile` (`rosctl writing-profile set`), and every change is hash-logged in `STAGE_MANIFEST.jsonl`.
Full guide: [docs/PROPOSAL_GUIDE.md](docs/PROPOSAL_GUIDE.md).

## 7. The 13 stages

| # | Stage | The AI brain does | You do | `rosctl gate` checks |
|---|---|---|---|---|
| 0 | **intake** | runs `rosctl context intake`, lints/critiques `PROPOSAL.md` and `writing_profile` | author intent, hypotheses, and Stage 0 `writing_profile` | `C21`, `C22`, `C54`, `C67`, `C84`–`C86`, `C104`, `C128`, `C130` (`writing_profile`) |
| 1 | **understanding** 🔒 | teaches core concepts from verified DOIs, prepares examiner packet | write `## In my own words` (≥300 words), answer ≥5 Q&A, **approve** | `C81` (≥10 cited concepts, own words, ≥3 unknowns, independent examiner), `C97` |
| 2 | **literature** 🔒 | logged searches (9 built-in legal APIs, ≥10 queries, ≥3 sources), `snowball`, `screen`, `add-ref`, `fetch-text`/`deposit`, `extract-figures`, `graph`, `export-obsidian`, `zotero push`, closest works, gap hunt, pre-review | read 3 closest papers in full text, deposit paywalled PDFs legally (`access-help`), **approve** | `C01`–`C04`, `C06`, `C16`–`C20`, `C49`, `C68`, `C85`, `C88`, `C91`, `C100`, `C133`–`C135`, `C138`–`C140` |
| 3 | **protocol** 🔒 | saves official journal guide + exemplars, builds `JOURNAL_PROFILE.md` & `REQUIREMENTS.csv`, writes `PROTOCOL.md` (`A1..`) | approve `PROPOSAL.md` SHA-256 lock, then **approve protocol** (freezes SHA-256) | `C23`, `C24`, `C68`, `C72`, `C101`–`C103`, `C105`, `C107` |
| 4 | **data** | `rosctl fetch` / `add-data`, `DATA_CARD.md`, `SCHEMA.csv`, logged cleaning scripts | confirm licences, ethics approvals, and large downloads | `C25`–`C28`, `C58`, `C77`, `C78`, `C80`, `C123` (dict-collision & row-count truth) |
| 5 | **analysis** | pinned `requirements.txt`, seeded code, non-vacuous tests, logged `rosctl run`, gap hunt | check results are scientifically plausible | `C29`–`C36`, `C55`, `C64`, `C91`, `C122` (bootstrap/Holm/CV/outliers), `C129`, `C131`, `C132` |
| 6 | **recompute** | computes every hypothesis by an independent second method/library via `rosctl run` | decide if a genuine discrepancy appears | `C37`, `C65` (logged recomputation within tolerance) |
| 7 | **figures** | logged scripts, journal widths, ≥300 dpi, colour-blind palettes, units, canonical manifest captions | inspect every figure visually | `C45`, `C79`, `C92`, `C113`, `C121` (panels/units/legends/SVG overlaps) |
| 8 | **manuscript** | section-by-section draft obeying `writing_profile`, `sync-captions`, `provenance --apply` | review draft & academic-language warnings | `C05`, `C07`–`C15`, `C38`–`C44`, `C48`, `C59`–`C62`, `C66`, `C69`, `C70`, `C73`–`C75`, `C93`, `C106`, `C108`–`C112`, `C114`, `C116`, `C117`, `C119`, `C120`, `C124`, `C125`, `C129`, `C130`, `C132`, `C135`, `C136`, `C138` |
| 9 | **review** 🔒 | runs independent reviewers (editor, methods, domain, reproducibility; `stats` as a fifth), fixes major issues, optional `rosctl eval` | read reviews, perform random spot-checks (`C56`), **approve** | `C46`, `C47` (model diversity), `C71` (scorecard ≤ lowest `SCORE`), `C91`, `C141` (`eval-integrity`) |
| 10 | **human_review** 🔒 | writes bilingual `HUMAN_REVIEW_BRIEF.md`, runs `human-review analyse`, writes **suggestions ONLY** | edit `manuscript/*.md` personally in your editor, type `I ACCEPT FINAL MANUSCRIPT` (`H30`) | `C126` (blocks direct AI edits & post-freeze tampering), `C130`, `C136`, `C138`, `C125` (Hermes learning) |
| 11 | **submission** 🔒 | installs official LaTeX template (`C127`), builds Aries EM 2025 pack or polished DOCX, audits blind review (`C137`), runs `render` & `report` | verify journal, run similarity check, **approve**, **submit personally** | `C50`, `C51`, `C76`, `C94`, `C99`, `C115`, `C118`, `C124`, `C127`, `C129`, `C130`, `C132`, `C137`, `C138` |
| 12 | **revision** | logs changes (`rosctl change`), answers every comment, verifies verbatim `**Change**` quotes | decide disagreements & ambiguous comments (`C96`), read every change and `rosctl approve revision` (`H31`), resubmit personally | `C52` (every `**Change**` quote exists in manuscript), `C96` (clarification protocol) |

Copy-paste prompts: [docs/WORKFLOW.md](docs/WORKFLOW.md) · Stage playbooks: [`skills/q1-pipeline/stages/`](skills/q1-pipeline/stages/) · Approval checklist guide: [docs/PLAYBOOK.md](docs/PLAYBOOK.md).

## 8. Working with Claude Code

1. Open a terminal **inside the project folder** and run `claude` (or open that folder in the Claude app) so `.claude/settings.json` deny rules activate.
2. Claude Code reads `CLAUDE.md` and the **6 skills** in `.claude/skills/` automatically.
3. `.claude/settings.json` denies editing `data/raw/`, `.ros/`, `ledgers/STAGE_MANIFEST.jsonl`, `OUTPUT_MANIFEST.jsonl`, `RUN_LOG.csv`, `OWNER_METHOD.md`, `HUMAN_REVIEW_ROUNDS.csv`, and denies running human-only commands (`approve`, `human-review sign-off`, `writing-profile set`, `hermes accept-rule`, `track set`, `relock-tests`, `ack-injection`, `checklist remove`, `retain-run`, `rehash-data`, `knowledge accept/rollback`).

## 9. Working with Antigravity, Codex, OpenCode and other agents

- **Antigravity (`agy`):** Open the project folder as the workspace; reads `AGENTS.md` / `GEMINI.md` and `.agent/skills/` (`.agents/skills/`). Keep this OS outside `~/.gemini`: Antigravity closes that folder to the commands it runs and then asks for permission each time (`rosctl doctor` names it).
- **Codex & OpenCode:** Run inside the project folder; reads `AGENTS.md` and `.agents/skills/`.
- All three skill copies (`.claude/skills`, `.agents/skills`, `.agent/skills`) are generated identically from `skills/` (`tests/test_skills.py` verifies zero drift), and Research Studio places a `rosctl` shim first on every brain's `PATH` so all four brains execute the exact same `rosctl` gates.

## 10. Every command, explained

**Navigation & Context**

| Command | What it does |
|---|---|
| `rosctl init <dir> --domain D --track A\|B [--mode quantitative,primary-data]` | creates a project (never overwrites existing files), copies single-source skills to `.claude/skills`, `.agents/skills`, `.agent/skills`, and writes `.ros/state.json` |
| `rosctl context [STAGE] [--check] [--save-from FILE] [--run ID]` | builds `.ros/context/<stage>_manifest.json` + `_brief.md` (blockers, `writing_profile`, accepted Hermes lessons), saves `.ros/context/<stage>_<run>.md`, and verifies verbatim quotes (`C128`) |
| `rosctl status` | current stage, pending approvals, `STALE` stages, domain tier, and saved `BLOCKED` details |
| `rosctl next` | current blockers grouped by the exact command that fixes them |
| `rosctl gate [STAGE]` | runs cumulative checks up to `STAGE`; records pass in `STAGE_MANIFEST.jsonl` or clears stale later passes |
| `rosctl selftest [--live]` | runs every test of this copy again in throwaway projects (3-5 minutes); `--live` also asks each literature and dataset service one question |
| `rosctl doctor` | checks installed core and optional tools (`python3`, `git`, `pandoc`, `pdftotext`, `pdftoppm`, `latexmk`, etc.) |
| `rosctl studio [--project DIR] [--shortcut] [--port N] [--no-browser]` | app 1, **Q1 Research Studio** (`127.0.0.1`, token-protected): What to do now (one step at a time, copy and paste for your AI), All steps (EN/BN), My approvals (secure terminal), Settings, Help; under More: Checks, AI task (4 brains + quota failover + context manifest), All tools, Activity, Projects, Problem reports |
| `rosctl hermes status\|enable\|disable\|preview\|save --id ID\|list\|ui\|learn\|lessons\|proposals\|accept-rule\|reject-rule\|rollback-rule\|pin-rules` | app 2: opt-in scrubbed friction outbox plus always-on local learning (`~/.local/share/q1-research-os/lessons/`) with human-accepted, rollbackable, project-pinned rules (`C125`) |
| `rosctl maintainer [--inbox DIR]` | app 3 (for OS maintainers): clusters Hermes bundles and drafts regression tests without modifying projects |
| `rosctl setup [--discipline D] [--include-large] [--install [--yes]] [--verify]` | preflight, tool plan (size, cost, login), one-permission isolated install, lock, and drift check (`C98`) |
| `rosctl migrate` | upgrades v1/v2/v3 projects to the v4 13-stage registry (backs up old state, backfills `writing_profile`, adds `caption` column, syncs all 3 skill folders and deny rules) |
| `rosctl change [FILE ...] --reason "..."` | logs a deliberate requirement change in `CHANGE_LOG.csv` and resets only affected stages and later ones (`C83`) |
| `rosctl verify` | checks the hash chain of `ledgers/STAGE_MANIFEST.jsonl` and verifies every approval matches it (`C82`) |

**Helpers that write records correctly (use these instead of editing CSVs by hand)**

| Command | What it does | Refuses when |
|---|---|---|
| `rosctl writing-profile show\|check\|set [...]` | displays, verifies (`--strict-guide`), or updates Stage 0 `writing_profile` (`author_count`, `language`, `english_variant`, `discipline_style`, `voice`, journal guide quotes); post-approval `set` is human-only and logged (`C130`) | invalid/conflicting profile, or AI session after proposal approval |
| `rosctl search "<query>" [--source S] [--purpose P] [--year-from Y]` | searches built-in open APIs (`openalex`, `crossref`, `semantic_scholar`, `arxiv`, `pubmed`, `europe_pmc`, `dblp`, `hal`, `core`) or optional paper-search source, saves raw output, logs `SEARCH_LOG.csv` (`C16`–`C19`) | search fails or blocked source (nothing logged) |
| `rosctl quick search\|snowball\|verify\|promote [...]` | 5-minute lightweight exploratory mode outside any project (stamped `UNGATED_EXPLORATORY` + SHA-256 manifest; `promote` imports verified raw search JSON into a real project's `SEARCH_LOG.csv`, `C138`) | blocked source, duplicate promotion, tampered manifest, or unpromoted leak in gated folders |
| `rosctl snowball <DOI\|@citekey>... [--direction both\|citing\|references] [--limit N]` | forward/backward citation snowballing (OpenAlex + Semantic Scholar fallback) with co-citation counts, `refs.bib`/screening markers, raw JSON, and `SEARCH_LOG.csv` logging | invalid seed or all APIs fail |
| `rosctl screen init\|import\|show\|decide\|prisma\|check [...]` | structured literature screening ledger (`show`: the abstracts from OpenAlex) (`ledgers/SCREENING_LOG.csv`) with DOI+title dedup guard, mandatory exclusion reasons, and SHA-256-verified `literature/PRISMA_FLOW.md` (`C133`) | missing exclusion reason, pending records, or PRISMA count mismatch |
| `rosctl zotero ping\|list\|push [keys...] [--with-pdf]` | loopback-only Zotero 7 desktop Connector (`127.0.0.1:23119`) pushing verified `refs.bib` entries and optional local legal PDFs | unverified/retracted ref or Zotero desktop offline |
| `rosctl add-ref <DOI> [<DOI> ...]` | fetches official BibTeX, assigns citekey, verifies metadata, Crossref+OpenAlex retractions, superseded preprints, and OpenReview acceptance (`C01`–`C04`, `C134`) | DOI does not resolve |
| `rosctl fetch-text <citekey> ...` | legal full-text ladder (local PDF → Zotero → OpenAlex OA → Semantic Scholar → Europe PMC → HAL → Zenodo → Unpaywall → CORE → abstract) with `ACCESS:` + `VERSION:` + PDF preflight & content-mismatch checks (`C63`, `C100`, `C135`) | shadow library, mismatch/garbled PDF, or no legal text |
| `rosctl deposit <pdf_or_folder> [--key CITEKEY]` | verifies and legally deposits a researcher-obtained PDF (or scans a Downloads folder) into `literature/pdfs/` after `C135` preflight & DOI/title verification | mismatch, paywall stub, garbled/corrupt PDF, or ambiguous auto-match |
| `rosctl access-help <citekey> [--no-draft]` | prints official publisher DOI link, configured institutional proxy link (`institution_proxy_prefix`), Research4Life portal, and writes an author reprint request email draft | unknown citekey |
| `rosctl extract-figures <citekey> [--mode both\|embedded\|pages] [--pages SPEC] [--dpi N]` | extracts embedded figures (`pdfimages`) and/or page PNGs (`pdftoppm`) from `literature/pdfs/<key>.pdf` with pure-stdlib PNG IHDR dimensions & SHA-256 manifest (`C139`) | missing poppler, corrupt PDF, or invalid page/DPI range |
| `rosctl graph [--out PATH]` | builds offline zero-CDN XSS-safe interactive HTML5 Canvas citation graph + JSON provenance from Git ledgers (`C140`) | output path outside project root |
| `rosctl export-obsidian [--out DIR]` | exports a read-only derived Obsidian vault (`00_INDEX.md`, `papers/`, `concepts/`, `[[wikilinks]]`, YAML frontmatter, verbatim quotes, SHA-256 manifest; `C140`) | non-empty unmanaged folder, symlink, or protected project directory |
| `rosctl eval list\|run\|compare [...]` | multi-LLM behavioral integrity eval harness (10 adversarial scenarios across `deterministic`, saved `replay`, or explicit opt-in `--live` modes) with SHA-256-sealed scorecards (`C141`) | silent live LLM call, tampered scorecard, or failed scenario |
| `rosctl bridge export "<task>" [--file <path>]` / `rosctl bridge import <id> <zip>` / `rosctl bridge verify <id>` / `rosctl bridge list` | runs a task in Claude Science by file: a zip goes out, the answer comes back with its source, and its code runs again here ([steps](docs/CLAUDE_SCIENCE.md), `C143`) | file not public, no source, unsafe file name, or other numbers here |
| `rosctl search-data "<query>" [--source datacite\|zenodo\|dataverse\|omicsdi]` | queries DataCite, Zenodo, and Dataverse, saves raw answers and `DATA_CANDIDATES.csv` (`C103`); `--source omicsdi` finds gene, protein and microbe data (GEO, ArrayExpress, PRIDE, MetaboLights) | all sources fail |
| `rosctl journal discover "<journal>" [--type article\|review] [--years N]` / `rosctl journal save <url> --to guide\|exemplar --name <name>` / `rosctl journal suggest` | exact-match OpenAlex journal metadata + OA exemplars; saves guide/exemplar pages with SHA-256 provenance (`C107`); `suggest` drafts every journal rule with a real sentence of the saved guide, for you to check | non-exact name, 403/login, overwrite, shadow library |
| `rosctl track show` | displays proposal track (`A`/`B`) and any integrity conflict (`C104`) | — |
| `rosctl proposal status` | shows proposal track, suggestion severities, undecided BLOCKER/MAJOR rows, rounds, and SHA-256 lock (`C101`, `C102`) | exits 1 while protocol blocked |
| `rosctl config show\|set\|unset [key] [value]` | per-user external settings (`~/.config/q1-research-os/config.json`, never in repo; `show` masks secrets; leave the value of a key or e-mail away and it is asked for without being shown) | unknown key or invalid value |
| `rosctl fetch <URL> --id D1 --license "..." [--max-mb N]` | downloads dataset to read-only `data/raw/D1/`, hashes it, records `DATA_PROVENANCE.csv` (`C25`, `C26`) | missing licence, collision, > max-mb |
| `rosctl add-data <path> --id D1 --origin owner-collected --license "..." --source "..." --ethics "..."` | copies owner-collected or restricted data into read-only `data/raw/D1/`, hashes every file (`C77`, `C78`, `C80`) | missing ethics/source, public without URL, collision |
| `rosctl provenance [--apply]` | matches unprovenanced manuscript numbers to exact `results/` cells (`C39`, `C60`) | ambiguous (`CHOOSE`) or missing (`MISSING`) |
| `rosctl cite-number <value> <file> <locator> --at <place>` | validates locator & rounding and writes one `NUMBER_PROVENANCE.csv` row (`C39`, `C61`) | locator or rounding mismatch |
| `rosctl cite-claim <citekey> "<words of the source>" [--support ...] [--claim ...] [--at <place>]` | writes one `CLAIM_SUPPORT.csv` row for the sentence that cites the source (`C07`, `C08`) | words that are not in `literature/text/<citekey>.txt`, fewer than 4 words, or a source the manuscript never cites |
| `rosctl review-run <editor\|methods\|domain\|reproducibility\|stats> --brain claude\|codex\|opencode [--model M]` | runs one independent reviewer in a fresh, read-only session that sees only the paper, and records brain, model and session (`C46`, `C47`) |
| `rosctl log-ai --tool --model --purpose` | appends a record to `ledgers/AI_USAGE_LOG.csv` (`C43`) | — |
| `rosctl declare-ai` | HUMAN ONLY, from `human_review` on: shows the journal's AI rule word for word, the place and the usage log, so you write the AI declaration yourself; writes nothing (`C117`) | — |
| `rosctl cold-reader [--brain claude\|codex\|opencode [--model M]]`, `rosctl cold-reader --answer F --reader WHO` | a fresh reader sees only title, abstract and the Introduction's last paragraph and says what the study is about; without options it writes the text to paste into a new chat (`C146`) | question left open, report edited or text changed since |
| `rosctl argument-map` | writes the form of `manuscript/ARGUMENT_MAP.md` (gap, question, method, result, meaning, limit, each with evidence) before the paper is written; checks an existing one (`C144`) | no hypothesis in the protocol |
| `rosctl flowchart [--spec F] [--out F]` | draws study flowchart SVG from `manuscript/flowchart.json` via a logged run (`C116`) | — |
| `rosctl sync-captions` | renders canonical captions from `ledgers/FIGURE_MANIFEST.csv` into manuscript `![caption](...)` embeds (`C120`) | — |
| `rosctl brain status\|resume\|clear [--with antigravity\|claude\|codex\|opencode] [--print]` | inspects, resumes, hot-switches, or clears the atomic brain quota checkpoint | — |
| `rosctl run -- <command>` | runs analysis/test/figure script, logs `RUN_LOG.csv`, fingerprints outputs in `OUTPUT_MANIFEST.jsonl` (`C29`, `C30`) | failed run blocks gate (`C55`) |
| `rosctl hash <paths>` | prints `path,sha256,size` rows for manual provenance | — |
| `rosctl human-review brief\|analyse\|status\|sign-off` | `brief` writes bilingual EN+BN `HUMAN_REVIEW_BRIEF.md`; `analyse` diffs human edits + records Hermes lessons + re-runs gates + writes AI-suggestions-only `HUMAN_REVIEW_SUGGESTIONS_rN.md`; `status` shows rounds; `sign-off` (HUMAN ONLY) freezes manuscript (`C126`, `H30`) | AI session on `sign-off` or `--reset-baseline` |
| `rosctl template list\|fetch\|verify` | official publisher LaTeX template catalog (`elsarticle`, `sn-jnl`, `IEEEtran`, `mdpi`, `frontiers`, `plos`, `wiley`, `tandf`), SHA-256 install into `submission/template/` (`TEMPLATE_SOURCE.csv`), and verification (`C127`) | tampered or invented `.cls` |
| `rosctl export-latex [--template ID] [--compile] [--draft]` | exports checked main Markdown to official-template, Aries-EM-2025-compliant LaTeX + optional `latexmk`/`pdflatex` log audit (`C127`) | gate/audit fails (unless `--draft`), EM violation |
| `rosctl build-pack` | assembles flat `submission/out/pack/` with `UPLOAD_ORDER.txt`; your playbook lies beside it (never submits) | — |
| `rosctl export-docx [--draft] [--with-sources]` | builds polished `submission/out/manuscript.docx` with pandoc, CSL, and optional journal line numbers (`C76`, `C127`) | gate/final audit fails (unless `--draft`) |
| `rosctl render [--pdf PDF]` | converts DOCX → PDF → page PNGs and writes `submission/RENDER_REPORT.md` compliance matrix (`C94`) | missing poppler/LibreOffice or DOCX |
| `rosctl report` | runs final 5-dimension audit and writes `submission/FINAL_REPORT.md` (`C99`) | exits 1 while anything fails |
| `rosctl packet <stage>` | writes bilingual `review/PACKET_<stage>.md` required before every approval (`C97`) | non-approval stage; exits 1 if gate fails |
| `rosctl checklist list\|add [<stage>] [--text "..."]` | lists approval checklists/overrides or adds a project-specific verification item (`C95`) | < 6 words or hand-edited overrides CSV |

**Verification**

| Command | What it does |
|---|---|
| `rosctl domain list` / `rosctl domain init <discipline>` | lists all **96 disciplines** in `core/DISCIPLINES.csv` or initializes a pack (`C87`, `C88`) |
| `rosctl knowledge propose --target T --text X --source DOI` | proposes a source-backed pack/registry update; `rosctl knowledge list` shows proposals (`C89`); **Human only:** `accept` / `rollback` |
| `rosctl lesson "<text>" --evidence <file, @citekey or DOI>` | logs an evidence-backed project lesson in `ledgers/LESSONS.csv` (`C90`) |
| `rosctl import-proposal FILE` | converts `.docx`/`.pdf`/`.md`/`.txt` proposal, preserves original read-only, writes `IMPORT_REPORT.md` (`C86`) |
| `rosctl lint-proposal` | validates `PROPOSAL.md` + Stage 0 `writing_profile` (0–100 score; `C21`, `C67`, `C84`, `C85`, `C130`) |
| `rosctl verify-refs` | resolves every `refs.bib` DOI/URL against Crossref, OpenAlex, Semantic Scholar, and OpenReview (retractions, preprint upgrades, acceptance, balanced-paren DOIs; `C01`–`C04`, `C06`, `C134`) |
| `rosctl verify-deps` | verifies every declared package exists and is ≥90 days old (`C33`, `C34`) |
| `rosctl check <name>` | runs one verifier: `argument-map`, `abstract`, `cold-reader`, `refs`, `ai-declaration`, `attribution`, `bridge`, `numbers`, `citations`, `stats`, `stats-math`, `splits`, `recompute`, `review`, `manuscript`, `language`, `academic-language`, `writing-profile`, `code`, `analysis-hygiene`, `schema`, `outputs`, `output-hygiene`, `scope-creep`, `context`, `environment`, `ai-log`, `cleaning`, `cleaning-truth`, `quotes`, `metric-split`, `reviewers`, `permissions`, `journal`, `style`, `execution`, `readability`, `figure-text`, `captions`, `figure-consistency`, `stats-rigor`, `ledger-integrity`, `ref-completeness`, `hermes-rules`, `human-review-lock`, `latex-submission`, `screening`, `blind-review`, `quick-leak`, `extracted-figures`, `graph-sync`, `eval-integrity`. Add `--json` to `status`, `gate`, `next`, `context`, `writing-profile`, `screen`, `quick`, `deposit`, `access-help`, `extract-figures`, `graph`, `export-obsidian`, `eval`, or `check` |

**Human only (refused inside AI sessions, `C53`)**

| Command | What it does |
|---|---|
| `rosctl approve understanding\|literature\|protocol\|review\|human_review\|submission [--note]` | human terminal sign-off with bilingual packet, checklist confirmation, spot-checks (`review`), and exact phrase (`I ACCEPT FINAL MANUSCRIPT` at `human_review`) |
| `rosctl approve proposal [--note]` | binds `PROPOSAL.md` + `SUGGESTIONS.csv` SHA-256 and locks Stage 0 `writing_profile` (`C101`, `C130`) |
| `rosctl writing-profile set ...` | human-only update to `writing_profile` after proposal approval (logged in `STAGE_MANIFEST.jsonl`, `C130`) |
| `rosctl owner-key setup\|adopt\|show` | the key that signs your decisions: `setup` makes it once with a passphrase only you know, `adopt` signs decisions taken before signatures existed, `show` prints its fingerprint (`C53`, `C82`) |
| `rosctl track set A\|B --reason "..."` | switches proposal track (resets all passes and approvals, logged in hash chain, `C104`) |
| `rosctl checklist remove <id> --reason "..."` | drops an inapplicable checklist item (reason ≥8 words, logged and shown in every packet, `C95`) |
| `rosctl relock-tests --reason "..."` | accepts reviewed test changes after `analysis` lock (`C35`) |
| `rosctl ack-injection <file>` | confirms human inspection of a source flagged for prompt injection (`C49`) |
| `rosctl retain-run <folder> --reason "..." [--run-log TS] [--decision TS]` | keeps a failed/aborted run folder unchanged as a hashed, never-cited audit artifact (`RETAINED_RUNS.jsonl`) |
| `rosctl rehash-data <id> --reason "..."` | re-records a git-clone dataset hash after verifying git object integrity |
| `rosctl hermes accept-rule\|reject-rule\|rollback-rule\|pin-rules` | governs Hermes local learned rules and mid-study pinning (`C125`) |
| `rosctl knowledge accept\|rollback <ID>` | applies or byte-restores a shared domain-pack or registry proposal (`C89`) |

## 11. Your approvals: the human checklist

**Your signature.** Every decision that only you may take is signed with your own key. The first time, `rosctl` asks
you to choose a passphrase; after that you type it once per decision. No program knows it, so an AI that opens its own
terminal, leaves its process tree or writes the ledgers directly still cannot approve: the gate blocks any human
decision without your signature. Never give the passphrase to an AI.

*What this cannot stop:* a program running under your own user account could still replace this software, record your
keyboard, or make a new key and sign everything again (you would notice: your passphrase stops working and the
fingerprint changes, so write the fingerprint down). To close that too, run the AI under a separate user account.

Before every approval, `rosctl packet <stage>` generates bilingual `review/PACKET_<stage>.md` (decision, gate
evidence, open warnings/HYPOTHESIS/UNKNOWN items, likely reviewer questions, checklist, and overrides). `rosctl approve`
asks you to confirm **31 human checklist items** (`H01`–`H31`) across the **7 approval stages**:

- **understanding (`H29`):** You wrote `## In my own words` and answered the independent examiner yourself.
- **literature (`H01`–`H05`):** You read the 3 closest papers in full text and verified novelty rests on evidence.
- **protocol (`H06`–`H09`):** Design, experimental unit, power, constants, and model structure are scientifically sound.
- **review (`H10`–`H21`, `H27`):** Random spot-check of 3 numbers + 3 claims (`C56`), code audit of `PROTOCOL_EXECUTION`, no overstatement, honest limitations, full defense without AI.
- **human_review (`H30`):** You personally revised the manuscript in your editor, reviewed all suggestions, and typed `I ACCEPT FINAL MANUSCRIPT`.
- **submission (`H22`–`H26`, `H28`):** Ethics/funding/consent true, journal non-predatory, similarity check done, confidential data protected, AI disclosure accurate.
- **revision (`H31`):** You read every change since the journal's letter and the whole response, and the revised text is yours.

---

# Part C — Trust it

## 12. How fabrication and mistakes are blocked

Q1 Research OS maps **166 known failure modes** (`E1`–`E166`, [full matrix](docs/ERROR_CONTROL_MATRIX.md),
[v4 failure-mode hunt](docs/v4/NEW_FAILURE_MODES.md), [AST-pinned data-flow map](docs/DATA_FLOWS.md)) to **177 controls**: **146 automated** fail-closed checks
(`C01`–`C146`) and **31 human** checklist items (`H01`–`H31`). `tests/test_controls.py` fails CI if any error lacks a
control, or any control lacks a live implementation or passing test.

| Failure Class | Fail-Closed Enforcement |
|---|---|
| Skipped reading / fabricated quotes (`E137`) | `C128` (`rosctl context <stage>` + verbatim quote & line-ref spot-check) |
| Silent scope creep / over-engineering (`E138`, `E80`) | `C129` (blocks unrequested boilerplate, orphan scripts, unused packages) |
| Vacuous tests / unseeded ML / undeclared imports (`E139`–`E141`) | `C131` (AST test-assertion, `random_state=`, and import-vs-lockfile checks) |
| `NaN`/mock outputs / secrets / home paths / `UNKNOWN` markers (`E142`–`E144`) | `C132` (scans `results/`, `manuscript/tables/`, code, proposal, manuscript, submission) |
| Academic language, US/UK mixing, causal/stance inflation, Bangla গুরুচণ্ডালী (`E145`–`E150`) | `C130` (Stage 0 `writing_profile` + non-rewriting `file:line` EN/BN linter) |
| Invented / retracted / misquoted references (`E1`–`E10`) | `C01`–`C08`, `C62`, `C63`, `C69`, `C100`, `C124` |
| Unprovenanced numbers / wrong bootstrap / wrong Holm / vacuous CV (`E38`–`E48`, `RC-04`–`RC-08`) | `C37`–`C40`, `C60`, `C61`, `C64`, `C65`, `C122`, `C124` |
| Caption duplication / missing units / SVG overlaps / dict collisions (`RC-01`–`RC-03`, `RC-09`) | `C120`, `C121`, `C123` |
| AI editing during final review or inventing LaTeX `.cls` files (`RC-13`, `RC-14`) | `C126` (`human_review` lock + freeze), `C127` (official template SHA-256 + Aries EM 2025) |
| Undocumented screening exclusions / fabricated PRISMA 2020 counts (`E151`) | `C133` (`ledgers/SCREENING_LOG.csv` DOI+title dedup guard + SHA-256-checked `PRISMA_FLOW.md`) |
| Superseded preprints / Crossref retractions / rejected OpenReview / truncated DOIs (`E152`) | `C134` (dual Crossref+OpenAlex retraction, preprint upgrade, OpenReview acceptance, balanced-paren DOIs) |
| Wrong-paper OA redirects / paywall stubs / garbled or truncated PDFs (`E153`) | `C135` (3-signal PDF page-tree preflight + page-1 DOI/title mismatch & paywall-stub rejection) |
| GRIM-impossible integer means / inverted or non-containing CIs / impossible `df` (`E154`) | `C136` (exact-rational `Fraction` GRIM, CI containment, and `df ↔ N` verification) |
| Double-blind identity leaks in Markdown, LaTeX, DOCX XML, or PDF `/Author` (`E155`) | `C137` (`rosctl check blind-review` metadata/acknowledgement/tracked-change residue audit) |
| Reused/misnumbered captions & Hermes rule scope leaks (`E156`, `E157`) | `C120` (unique figure captions), `C125` (exact token scoping & journal-guide conflict suppression) |
| Unpromoted Quick Explore leaks, tampered PDF crops, stale graphs/vaults, forged evals (`E158`–`E161`) | `C138` (`quick-leak`), `C139` (`extracted-figures`), `C140` (`graph-sync`), `C141` (`eval-integrity`) |

## 13. Ledgers: the audit trail

| File | What it records | Written by |
|---|---|---|
| `.ros/context/<stage>_manifest.json` + `<stage>_<run>.md` | mandatory reading manifest & verbatim context summaries | `rosctl context` / brain |
| `ledgers/STAGE_MANIFEST.jsonl` | hash-chained passes, approvals, `writing_profile`, freeze & overrides | `rosctl` |
| `ledgers/SEARCH_LOG.csv` + `literature/search_raw/` | every literature query and raw JSON response | `rosctl search`, `rosctl quick promote` |
| `ledgers/SNOWBALL_CANDIDATES.csv` + `ledgers/SCREENING_LOG.csv` + `literature/PRISMA_FLOW.md` | co-citation snowball candidates, guarded deduplication, exclusion reasons & exact PRISMA 2020 flow | `rosctl snowball`, `rosctl screen` |
| `refs/refs.bib` + `ledgers/REFERENCE_VERIFICATION.csv` | verified references, Crossref+OpenAlex retractions, preprint upgrades & OpenReview status | `rosctl add-ref`, `verify-refs` |
| `literature/text/` + `literature/ACCESS_LOG.csv` + `literature/figures/*/FIGURE_EXTRACT_MANIFEST.csv` | legal source texts (`ACCESS:` + `VERSION:` + preflight) & SHA-256-manifested PDF figure crops | `rosctl fetch-text`, `deposit`, `extract-figures` |
| `literature/CITATION_GRAPH.{html,json}` + `literature/obsidian_vault/.obsidian-manifest.json` | derived offline citation graph & read-only Obsidian vault synced to Git ledger digests | `rosctl graph`, `rosctl export-obsidian` |
| `ledgers/CLAIM_SUPPORT.csv` | verbatim quote, exact `file:line`, and support level per citation | brain (checked by `C07`/`C08`/`C124`/`C130`) |
| `ledgers/DATA_PROVENANCE.csv` + `DATA_CLEANING_LOG.csv` | dataset hashes, licences, ethics, chained row counts | `rosctl fetch`/`add-data`, scripts |
| `ledgers/RUN_LOG.csv` + `OUTPUT_MANIFEST.jsonl` | every script execution and output file fingerprint | `rosctl run` |
| `ledgers/NUMBER_PROVENANCE.csv` + `RECOMPUTATION_AUDIT.csv` | manuscript number → results cell + independent second method | `rosctl provenance`, recompute scripts |
| `ledgers/FIGURE_MANIFEST.csv` | figure scripts, palettes, error bars, canonical SSOT captions | brain + `rosctl sync-captions` |
| `ledgers/AI_USAGE_LOG.csv` + `DECISION_LOG.csv` | AI tool disclosure and design rationale | `rosctl log-ai`, brain |
| `review/HUMAN_REVIEW_ROUNDS.csv` + `submission/TEMPLATE_SOURCE.csv` | human review edit rounds + official LaTeX template SHA-256 | `rosctl human-review`, `rosctl template` |
| `review/evals/*/EVAL_SCORECARD.json` | SHA-256-sealed multi-LLM behavioral integrity scorecards (`deterministic` / `replay` / opt-in `live`) | `rosctl eval run` |

## 14. Evidence: tests, mutation suite, pilot, platforms

- **Automated tests:** **1035 tests** (`python3 -m unittest discover -s tests`, covering unit, control, red-team, audit-hardening, skills consistency, versioned prompts, multi-brain parity, AST outbound data-flow audit, desktop/bundle completeness, and end-to-end fault injection).
- **Targeted mutation testing:** **1191 mutants** across **74 phases** (`python3 tests/mutation/run.py --workers 4`), executed against isolated clean git worktrees (`100%` kill rate required; `TIMEOUT` counts as failure; `tests/test_mutation_harness.py` verifies every target occurs exactly once).
- **Competitive audit & benchmark:** Full static audit of 9 peer research-agent repositories ([CAPABILITY_MATRIX.md](docs/competitors/CAPABILITY_MATRIX.md), [LICENCES.md](docs/competitors/LICENCES.md)) and live public-topic benchmark ([BENCHMARK.md](docs/competitors/BENCHMARK.md): **4/4** adversarial references caught fail-closed vs `0/4`–`1/4` in tested competitors, plus unique end-to-end number provenance, GRIM/CI math checks, and tamper-checked PRISMA 2020 screening).
- **Behavioral integrity eval:** `rosctl eval run --brain deterministic` passes **10/10** synthetic adversarial scenarios offline (`C141`); live multi-LLM runs are strictly opt-in (`--live`) and recorded transparently when executed.
- **Prompt & failure-mode evaluation:** Recorded deterministic strong-vs-weak brain transcripts on a temp copy of `examples/agriculture-rice-yield-transfer/` (`docs/v4/PROMPT_EVAL.md`, `docs/v4/NEW_FAILURE_MODES.md`, `docs/v4/VALIDATION_REPORT.md`).
- **Pilot study** ([docs/PILOT_2026-11.md](docs/PILOT_2026-11.md)): Cross-country cereal-yield study whose real defects (`RC-01`–`RC-14`) directly drove `C120`–`C127`. *(Time saved vs a manual baseline is **unverified**.)*
- **Four brains & desktop platforms:** Multi-brain instruction/skill/context/shim/gate parity is verified via `tests/test_v4_brains.py` (using recorded transcripts where external CLIs are absent; live CLI invocation on `claude`/`codex`/`opencode`/`agy` on this host is **unverified**). Desktop macOS/Windows/Linux builds + bundle-parity smoke checks run in GitHub Actions (`.github/workflows/release.yml`).

## 15. Honest limits

- **No acceptance guarantee.** Scientific significance, novelty, and editorial taste remain human judgments.
- **27 of 166 failure modes keep `high` residual risk** (semantic quote entailment, confounders, ecological fallacy, synthesis biases, subtle domain equations, manual out-of-band confidential leaks) — software assists via `H01`–`H30`, never replaces domain expertise.
- **No AI-detector guarantee.** `C74`/`C130` enforce formal academic register and remove chatbot residue; they never promise "undetectable" prose. Declare AI use accurately (`C117`, `H28`).
- **Unverified items are stated plainly.** Time saved vs manual workflows ("90–95%" — *unverified*), live external brain CLIs not installed on the verification host, and live `latexmk`/LibreOffice compilation on hosts lacking TeX/LibreOffice are reported honestly in `docs/v4/VALIDATION_REPORT.md`.

---

# Part D — Reference

## 16. Project folder layout

```text
my-paper/
├── PROPOSAL.md                          research brief + Stage 0 Writing Profile
├── AGENTS.md  CLAUDE.md  GEMINI.md      identical project constitution copies
├── .claude/settings.json                Claude Code deny/ask permission rules
├── .claude/skills/ .agents/skills/ .agent/skills/   6 single-sourced q1-* skills + 13 playbooks
├── .ros/                                state, context/ manifests & summaries, domain/, core/
├── literature/   SEARCH_PROTOCOL.md · search_raw/ · text/ · pdfs/ · figures/ · PRISMA_FLOW.md · CITATION_GRAPH.html · obsidian_vault/ · CLOSEST_WORK.csv · NOVELTY_VERDICT.md
├── protocol/     PROTOCOL.md (frozen SHA-256 at protocol; changes only under "## Deviations")
├── data/         raw/ (read-only, hashed) · processed/ · DATA_CARD.md · SCHEMA.csv
├── analysis/     scripts · tests/ (locked after analysis) · recompute/
├── results/      outputs of logged runs only · splits/
├── manuscript/   manuscript.md · figures/ · tables/
├── refs/         refs.bib
├── ledgers/      complete hash-chained & CSV audit trail (section 13)
├── review/       reviewer reports · scorecard · issues · evals/ · HUMAN_REVIEW_* · RESPONSE_TO_REVIEWERS.md
└── submission/   guide/ · exemplars/ · template/ · JOURNAL_PROFILE.md · REQUIREMENTS.csv · out/pack/
```

## 17. Domain packs and adding your discipline

Each pack ships six files in `.ros/domain/` (`DOMAIN.md`, `DATASETS.md`, `METHODS.md`, `PITFALLS.md`, `REPORTING.md`, `JOURNALS.md`).

| Tier | What you get | Disciplines |
|---|---|---|
| A: deep pack | hand-checked methods, datasets, pitfalls, reporting, journals | **agriculture**, **software-engineering** |
| B: registry | curated row in `core/DISCIPLINES.csv` with checked official source URL (`bin/check_discipline_urls.py`) | **96 disciplines** (`rosctl domain list`) |
| weak (project time) | skeleton from registry row; `literature` gate blocks until `METHODS`, `PITFALLS`, `REPORTING` cite verified `refs.bib` (`C88`) | every tier B discipline |

## 18. Troubleshooting

| Problem | Fix |
|---|---|
| `rosctl: command not found` | add `~/.local/bin` to PATH or use the Research Studio app shim |
| `approve` / `human-review sign-off` says REFUSED | run in your own interactive terminal app, never inside an AI session |
| `missing context summary` / `fabricated quote` (`C128`) | run `rosctl context <stage>`, read every listed file, save via `--save-from`, check with `--check` |
| `writing_profile` missing or journal changed (`C130`) | update `### Writing Profile` in `PROPOSAL.md` or run `rosctl writing-profile set ...` |
| `unrequested out-of-scope file` / `orphan script` (`C129`) | remove extra files/deps or propose in `review/SCOPE_PROPOSALS.md` / allowlist |
| `vacuous test` / `without a fixed random_state=` (`C131`) | write real assertions, pass explicit `random_state=`, declare imports in `requirements.txt` |
| `non-finite` / `leaked API_KEY` / `UNKNOWN — needs researcher` (`C132`) | fix computation NaNs, scrub secrets/home paths, resolve `UNKNOWN` markers with researcher |
| `not verified against a registry` / `no saved source text` | `rosctl verify-refs` / `rosctl fetch-text <citekey>` (or `rosctl access-help <key>` + `rosctl deposit <pdf>` for paywalled institutional copies) |
| `unpromoted exploratory quick-mode` (`C138`) | remove quick notes from project folders; import verified searches via `rosctl quick promote <quick_dir> --to .` |
| `CITATION_GRAPH` or `obsidian_vault` stale / edited (`C140`) | edit Git ledgers (`refs/`, `ledgers/`) and regenerate via `rosctl graph` / `rosctl export-obsidian` |
| Anything else | `rosctl next` groups every blocker with its exact fix command |

## 19. FAQ

**How much work does the AI do?** The brain executes searches, downloads, coding, tests, re-computation, figures, and
first-pass drafting under strict gates. You own the research question, Stage 0 `writing_profile`, reading key papers,
7 stage approvals + proposal lock, final `human_review` revision, and personal submission.

**Does it work offline and at zero cost?** All core gates, Studio, offline citation graph, Obsidian export, deterministic evals, Hermes local learning, and LaTeX/DOCX packaging work
100% offline with zero paid API keys. Online lookup commands (`search`, `quick`, `snowball`, `add-ref`, `fetch-text`, `verify-refs`,
`verify-deps`, `journal discover`) use free legal open registries (zero shadow libraries or scraping; see [docs/DATA_FLOWS.md](docs/DATA_FLOWS.md)).

**Are existing v3.x/v4.0 projects compatible?** Yes — run `rosctl migrate` to back up state and upgrade cleanly to the v4.1
13-stage registry (including `human_review`, `writing_profile` backfill, `caption` column, and synced skills).

## 20. Repository layout, contributing, citation, license

```text
q1-research-os/
├── bin/          rosctl · rosstages · roschecks · rosproposal · rosbase · rosqa · rosrefs · rosstats · rosauto
│                 rosjournal · rosfig · rosrender · rospacket · rossetup · rosapps · rosstudio · rosdesktop
│                 rosv4 · roshermes · roshuman · roslatex · roscontext · rosscope · roslang · rosprompts
│                 rossearch · rossnowball · rosscreen · roszotero · rosquick · rospdfimg · rosgraph · roseval
├── core/         CONSTITUTION.md · Q1_RUBRIC.md · STAGES.csv · CONTROLS.csv · ERROR_CONTROLS.csv
│                 DISCIPLINES.csv · GUIDELINES.csv · SUBMISSION_ELEMENTS.csv · SETUP_TOOLS.csv · prompts/ (5 templates)
├── skills/       6 skills (q1-pipeline + 13 playbooks · q1-proposal · q1-literature · q1-verify · q1-review · q1-write)
├── domains/      agriculture · software-engineering · _template (96 disciplines in core/DISCIPLINES.csv)
├── apps/         Research Studio, Hermes, and Maintainer web UIs
├── packaging/    PyInstaller spec, build.py (with bundle-parity smoke check), macOS/Windows/Linux installers
├── templates/    project skeleton copied by `rosctl init`
├── examples/     worked proposal (`agriculture-rice-yield-transfer`)
├── docs/         WORKFLOW · GUIDE_BN · SETUP_GUIDE · PLAYBOOK · PROPOSAL_GUIDE · ERROR_CONTROL_MATRIX · DATA_FLOWS · v4/ · competitors/
├── tests/        1035 automated tests + mutation/ (1191 mutants across 74 phases)
└── install.sh · install.ps1 · tools.lock · RELEASE_POLICY.md · CHANGELOG.md · CITATION.cff · LICENSE
```

- **Contributing:** [CONTRIBUTING.md](CONTRIBUTING.md). Never weaken a check to make a test pass; follow [RELEASE_POLICY.md](RELEASE_POLICY.md).
- **Citation:** [CITATION.cff](CITATION.cff); also declare Q1 Research OS in your manuscript's AI-use statement.
- **License:** MIT. Built on open-source work including K-Dense scientific-agent-skills, claude-scholar,
  PaperQA2, paper-search-mcp, refchecker, bibvet, zotero-mcp, OpenAlex, Crossref, and doi.org.
