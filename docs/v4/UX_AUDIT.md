# UX Audit — Studio, Hermes & Maintainer (v4.0)

## Scope & Methodology
Code-level and user-flow audit of all three local web apps (`apps/studio/`, `apps/hermes/`, `apps/maintainer/`) and their
HTTP route backends (`bin/rosstudio.py`, `bin/rosctl.py`, `bin/rosapps.py`), verified by:
- automated bilingual & security lint (`tests/test_studio.py`: 100% EN/BN key parity, zero `innerHTML`/`eval`),
- real loopback HTTP route tests (`tests/test_v4_apps_http.py`), and
- Playwright browser E2E specification (`tests/e2e/playwright_studio.spec.mjs`).

## Friction Points Found & Fixed

| ID | App & Location | Friction / Defect Found | Fix Implemented |
|---|---|---|---|
| UX-01 | Studio (`apps/studio/studio.js:23,28,109,114,485,512,525`) | Stage count hardcoded as `12` in Journey caption, EN/BN `stage_of` badge, progress ring (`ring(passed, 12)`), and `After this` next-stage lookup (`nextIdx < 12`). Adding `human_review` (13 stages) would silently hide `revision` from `After this` and misreport ring completion. | Switched ring & `After this` to dynamic `ov.stages.length`, updated EN/BN copy to 13 stages and `Stage {n} of {total}` (`{total}টির মধ্যে ধাপ {n}`). |
| UX-02 | Studio (`apps/studio/studio.js:498`) | At stage `human_review`, Home only showed generic `Give to AI` / `Check`, risking confusion about who edits directly. At `submission`, no direct LaTeX/pack buttons were surfaced. | Added dedicated stage-aware Home CTAs: for `human_review` (`Open Human Review brief`, `Analyse my edits`, `Sign off final manuscript` via secure window); for `submission` (`Build LaTeX`, `Build submission pack`, `Go to approval`). |
| UX-03 | Studio (`apps/studio/studio.js:809-835`) | No UI to inspect always-on Hermes Local Learning lessons, cluster rule proposals, pin rules mid-study, reject proposals, or open secure terminal for accept/rollback. | Added full bilingual (EN + BN) Hermes Local Learning card in the Hermes view wired to `/api/hermes/learning`, `/api/hermes/learn`, `/api/hermes/propose`, and human-only secure-window actions (`hermes-accept-rule`, `hermes-reject-rule`, `hermes-rollback-rule`, `hermes-pin-rules`) so rule mutation stays human-only. |
| UX-04 | Studio (`apps/studio/index.html`, `studio.js`) | Main region used generic `<div class="main">` without semantic `<main role="main">`; `#modal` lacked `role="dialog" aria-modal="true"`; `#toasts` lacked `role="status" aria-live="polite"`; pressing `Escape` did not close the activity drawer. | Added semantic `<main role="main">`, ARIA live regions and dialog attributes, and global `Escape` key handler to close the activity drawer. |
| UX-05 | Hermes (`apps/hermes/index.html`) | Only displayed the opt-in friction outbox; users running `rosctl hermes ui` could not record local lessons or inspect proposals. | Added bilingual Local Learning panel backed by `/api/learning`, `/api/learn`, `/api/propose` (keeping accept/reject/rollback strictly human-only in the researcher's terminal), plus `aria-live="polite"` status feedback (strictly text-only DOM, zero `innerHTML`). |
| UX-06 | Maintainer (`apps/maintainer/index.html`) | No search input to filter clusters by error code/stage/signature; `navigator.clipboard.writeText` had no fallback when blocked in non-HTTPS contexts. | Added real-time `#search` filter across signature, codes, stage, check, and example text; wrapped clipboard write in `try/catch` with helpful status fallback and `aria-live="polite"`. |
| UX-07 | Studio Catalog (`bin/rosstudio.py`) | New v4 CLI commands (`sync-captions`, `human-review`, `template`, `export-latex`, `build-pack`, `hermes accept-rule/rollback-rule/pin-rules`) needed first-class EN+BN forms and safe separation of human-only commands. | Added all job commands to `ACTIONS` and human-only sign-off / rule accept / rule rollback commands to `HUMAN_ACTIONS`, verified by `test_every_rosctl_command_is_reachable_from_the_app` and `test_the_job_catalog_holds_no_owner_only_command`. |

## Honest Verification Boundary
- **Verified in this session:** All Studio, Hermes, and Maintainer HTTP endpoints via real `127.0.0.1` loopback requests (`tests/test_v4_apps_http.py`), JS syntax check via `node --check apps/studio/studio.js`, bilingual `T.en`/`T.bn` key parity, and DOM XSS safety (`test_page_sets_text_only_never_html`).
- **Not executed live on this host:** Chromium Playwright E2E execution (`tests/e2e/playwright_studio.spec.mjs`) because `playwright` is not installed on this machine. Run locally with:
  ```bash
  npx --yes playwright test tests/e2e/playwright_studio.spec.mjs
  ```
