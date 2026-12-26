## This is a Beta

**The human steps were tested by a simulated researcher (a second AI session with a throw-away key), not by a real
researcher.** Nobody has yet taken a real paper from idea to submission with this version. Use it on a copy, or on a new project,
and read every result yourself.

An installed app does not update to a Beta by itself: you download it here on purpose.

### What was tested, and how

- The automated tests run on Linux (Python 3.9, 3.12, 3.13 and 3.14), macOS and Windows (3.12). Each check is also tested by breaking it on
  purpose (mutation tests).
- The app is built and started once on all three systems by the build itself. On a Mac it was also used by hand.
- The source install runs on empty Linux, macOS and Windows computers, in a folder with spaces and Bangla letters. There
  `rosctl setup --install` installs every missing tool, and those tools then make a Word file, a LaTeX PDF and page images.
- Approvals by an AI are refused by the code, and a forged approval is found by the gates.
- Five made-up test papers from five fields were started with real literature searches. A separate simulated researcher judged them
  and sent weak work back many times. They showed dozens of faults in the program, which were fixed at their cause.

### Not verified

- None of the five test papers has reached the end: they stand in the first stages (understanding, literature, proposal, protocol).
  The later stages were passed by the automated tests and by one earlier test paper, with older code.
- A real researcher's own approvals, answers and AI statement.
- The app on a real Windows or Linux desktop, used by a person.
- Codex and OpenCode as the assistant, and changing from Claude Code to one of them or to Antigravity in the middle of a stage.
- An answer from the real Claude Science; only made-up answers were used in the tests.
- Writing into a real Zotero library.
- The journals' official LaTeX templates, downloaded and filled in for a real submission.

### Known limits

- The program checks that numbers, sources and steps are recorded and agree. It cannot judge whether an idea is good, and it does
  not predict acceptance by any journal.
- An owner key protects against an AI that works in the project. It does not protect against a program that can read what you type:
  a separate user account for the AI is safer. Nor against a program that changes the installed copy of this OS itself, its
  subject packs included: `git status` in a source install shows such a change.
- Small models: what must be read before a stage fits in 12,000 tokens, but a whole stage does not always fit in a window of 32,000
  (a data stage peaked at 32,000, an analysis stage at 59,000). A stage can be stopped and continued; a small model still makes
  mistakes that only a person notices.
- An assistant that works in the background cannot ask you for permission. If its own settings do not let it work alone, the Studio says
  so, and you open it in its window.
- Some rules read words, not meaning: an ordinary word can call for a check that does not apply to your study, and nonsense that has
  the right form is found only by the reviewers and by you.
- Screening: the program does not notice that two papers of the same kind got opposite decisions, and background searches are counted in
  the same flow as those for your question. Read the list of excluded titles yourself. A paper without an abstract is easily lost: open its page
  before it is left out.
- The program does not notice that a text was changed after the outside review of it, nor whether a review with the right form makes sense.
  Read the review, and ask for a new one after larger changes.
- The program does not ask whether you, or the AI, had already seen results from the data before the hypotheses were written.
  Write that down yourself before the protocol is frozen.
- Some gaps are only warned about, not blocked: a deleted row of the search log, a run stopped by force right after it was written
  down, an unknown name of a language in the writing profile. Read the warnings before you approve.
- What you type as the reason for a "no" is saved as plain text once you confirm it. Never type your passphrase there.
- DBLP, Harvard Dataverse and OpenReview often turn programs away, and Semantic Scholar limits requests without a key. The program
  says so and logs nothing; use another source.

## Download

| Your computer | File | How to install |
|---|---|---|
| Mac (Apple silicon, M1 or later) | [Q1-Research-Studio-macos-arm64.dmg](https://github.com/Siam-449840/q1-research-os/releases/latest/download/Q1-Research-Studio-macos-arm64.dmg) | Open the .dmg and drag **Q1 Research Studio** to **Applications** |
| Windows 10/11 (64-bit) | [Q1-Research-Studio-windows-x64-setup.exe](https://github.com/Siam-449840/q1-research-os/releases/latest/download/Q1-Research-Studio-windows-x64-setup.exe) | Run the installer (no administrator needed) |
| Windows, no install | [Q1-Research-Studio-windows-x64-portable.zip](https://github.com/Siam-449840/q1-research-os/releases/latest/download/Q1-Research-Studio-windows-x64-portable.zip) | Unzip, then open `Q1 Research Studio.exe` |
| Ubuntu / Debian (64-bit) | [q1-research-studio_amd64.deb](https://github.com/Siam-449840/q1-research-os/releases/latest/download/q1-research-studio_amd64.deb) | `sudo apt install ./q1-research-studio_amd64.deb` |
| Other Linux (64-bit) | [Q1-Research-Studio-linux-x64.tar.gz](https://github.com/Siam-449840/q1-research-os/releases/latest/download/Q1-Research-Studio-linux-x64.tar.gz) | Unpack and run `./q1-research-studio` |

No Python, git or terminal is needed to start the app: it carries its own Python. The AI brains (Antigravity,
Claude Code, Codex, OpenCode) are separate programs; the Studio's Step 0 explains how to install and sign in to one.
The installed app also works as the `rosctl` command (`"Q1 Research Studio" --help`, or `q1-research-studio --help`
on Linux). Intel Macs: use the source install in the README (`./install.sh`).

The brains keep working the way they do in a terminal: the Studio opens each one in its own terminal window (or runs
it in the background) on your project, and gives it a `rosctl` command that runs this app. The Studio shows what they
did; you still connect and sign in to each brain in its own terminal.

## First launch on macOS and Windows

Unless this release says it is signed and notarized, the builds carry no Apple or Microsoft certificate, so your
computer warns you once. The app is not damaged; the warning only means it has no paid signing certificate.

- **macOS: "Apple could not verify "Q1 Research Studio" is free of malware"**: click **Done** (not *Move to
  Trash*), open **System Settings → Privacy & Security**, scroll to *"Q1 Research Studio" was blocked* and click
  **Open Anyway**, then enter your password. Once only. (On macOS 15 and newer right-click → Open no longer works.)
  Or, in Terminal: `xattr -dr com.apple.quarantine "/Applications/Q1 Research Studio.app"`
- **Windows SmartScreen: "Windows protected your PC"**: click **More info → Run anyway**.
- **Windows** without the Edge WebView2 runtime (rare on Windows 10/11) opens the Studio in your browser instead of
  its own window. Everything works the same.
- **Linux** opens the Studio in your browser; close the terminal window it starts to stop it.

Check a download against `SHA256SUMS.txt` (`shasum -a 256 <file>` on macOS/Linux, `certutil -hashfile <file> SHA256`
on Windows).

## What the app will never do

It never submits to a journal, never approves a gate for you (approvals open a separate terminal for you to type),
and never changes itself while it is running. The macOS app and the Windows installer version install a new release
when you quit; `rosctl config set auto_update off` stops that.
