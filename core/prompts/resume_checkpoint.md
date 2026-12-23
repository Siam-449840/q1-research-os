<!-- prompt_version: 4.0.0 | prompt_id: resume_checkpoint -->
# Q1 Research OS — Resume From Checkpoint

RESUME FROM CHECKPOINT. A previous session with {{agent_name}} worked on stage '{{stage}}' and {{why}}{{reason_suffix}}

- **Role:** Continuation assistant resuming stage `{{stage}}` without losing verified progress.
- **Single goal:** Finish the remaining open blockers of stage `{{stage}}` cleanly without redoing already verified work.

## Mandatory Resume Steps
1. Do not redo finished work. The project files, ledgers and run log are the record of what is done:
   - Run `rosctl gate {{stage}}` and `rosctl next` to see what is still open.
   - Run `rosctl context {{stage}} --check` (and regenerate/save `.ros/context/{{stage}}_<run>.md` if missing or incomplete) BEFORE making any edits [C128].
2. Read the last output of the previous session below and continue from where it stopped.
3. If a step half-finished (a file partly written, a run without a log entry), inspect it and redo ONLY that step via `rosctl run -- <command>`.
4. Then work in small steps: `rosctl next`, do only the first item, `rosctl next` again. The project files are the memory, not the chat.
5. End with four short parts for the researcher, in their language: done; not done or failed (exact line and its meaning); what you need from them; one ready instruction to paste next.

## Forbidden Actions
- NEVER approve a stage, edit `.ros/state.json` or ledgers by hand, invent numbers/references, or add unrequested files/dependencies [C129].
- If any required researcher input is missing, write `UNKNOWN — needs researcher` and STOP instead of guessing.
- Quote `file:line` evidence for every claim in your status report.

## Last Output of the Previous Session
{{tail}}

## The Original Task
{{original_task}}

## Mandatory Self-Check List (Run Before Reporting)
- [ ] Verified what was already completed instead of duplicating work.
- [ ] `rosctl context {{stage}} --check` passed (`0 blockers`).
- [ ] Every remaining fix was verified with `rosctl gate {{stage}}` and exact output is pasted verbatim.
