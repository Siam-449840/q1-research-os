# Hermes v4.0 — Always-On Local Learning Agent

## Purpose
Hermes has two cleanly separated capabilities in Q1 Research OS v4.0:
1. **Opt-in friction outbox** (`bin/rosapps.py`): remains OFF by default until the researcher runs `rosctl hermes enable`. Used only when the researcher explicitly previews and saves a scrubbed bug report to a local outbox folder.
2. **Always-on local learning** (`bin/roshermes.py`, control **C125**): runs locally on the researcher's own machine and stores scrubbed lessons in `~/.local/share/q1-research-os/lessons/` (`$XDG_DATA_HOME/q1-research-os/lessons/`). **Nothing is ever transmitted over the network.**

## Privacy & Scrubbing Guarantees
- Every lesson passes through `rosapps.scrub()` plus absolute path stripping (`UNIX_ABS_RE`, `WIN_PATH_RE`) and `rosapps.residual_risks()`.
- Raw credentials (`PRIVATE_KEY`, `API_KEY`, `URL_CREDENTIALS`, `BEARER`) in guidance or regex inputs are **hard-refused** before storage.
- Quoted manuscript sentences are scrubbed into `<QUOTED_TEXT>` and concrete project filenames are reduced to generic areas (`manuscript`, `figures`, `analysis`, `submission`, etc.) so unpublished research text never leaks into the local cross-project lesson store.
- Optional regex `anti_pattern` values are validated by `validate_safe_pattern()` (max 240 chars, valid syntax, no nested quantifiers to prevent ReDoS, zero residual secrets).

## Lifecycle: Lesson -> Cluster -> Proposal -> Human Accept / Reject / Rollback
1. **Capture (`rosctl hermes learn` / Studio `/api/hermes/learn` / `human_review analyse`)**:
   Records a scrubbed lesson with `category`, `stage`, `discipline`, `journal`, `kind` (`lint` | `gate` | `playbook` | `template`), `guidance`, optional `anti_pattern`, and normalized `signature`.
2. **Cluster & Propose (`rosctl hermes proposals [--min-repeats N]`, default `N=2`)**:
   When a lesson signature repeats at least `min_repeats` times, Hermes generates or updates a versioned rule proposal (`HLR-<sig8>`) in `proposals.json`. Rejected or rolled-back proposals are not silently resurrected until at least `min_repeats` new occurrences arrive.
3. **Human-Only Accept or Rollback**:
   - `rosctl hermes accept-rule --rule-id <HLR-...>` (guarded by `approval_refusal` — refused inside AI sessions; opened in a secure terminal from Studio) promotes the rule to `rules.json`, bumps `rule_set_version`, and appends an audit record to `changelog.jsonl`.
   - `rosctl hermes reject-rule --rule-id <HLR-...>` declines a proposal.
   - `rosctl hermes rollback-rule --rule-id <HLR-...>` (human-only) removes the rule from active `rules.json`, bumps `rule_set_version`, and logs the rollback in `changelog.jsonl`.
4. **Mid-Study Stability (Project Pinning)**:
   Running `rosctl hermes pin-rules` (or Studio `POST /api/hermes/rules/pin`) writes an immutable snapshot of active rules into `.ros/hermes_rules_pin.json`. Once pinned, accepting new global rules later never mutates an in-progress study unless the researcher explicitly re-pins.
5. **Context-Aware Brain Injection & Gate Enforcement (`C125`)**:
   - Rules carry `(stage, discipline, journal)` scopes (`*` = universal). A Wiley or ecology rule will never fire on an Elsevier or CS study.
   - `rosstudio.agent_prompt()` automatically calls `roshermes.applicable_lessons_prompt()` so every connected brain (Antigravity, Claude Code, Codex, OpenCode) receives the researcher's accepted lessons for the active stage and domain.
   - `check_hermes_rules()` (`rosctl check hermes-rules`, wired into `stage_manuscript`) enforces accepted `gate` rules (blocking) and `lint` rules (warning) with `[C125]`.
