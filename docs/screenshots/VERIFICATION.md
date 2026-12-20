# Phase 7 Dashboard/Graph Browser Verification

- Browser: Chromium (Playwright) headless, 1440x1000
- Views verified: Research dashboard (full running experiment, pilot, Phase 6.1 preliminary), question drawer, light/dark theme, pause/resume controls, repository intelligence map, and the Phase 6.3 Research validation view.
- Pause/resume verified through the dashboard controls and the full experiment status.
- Page errors: none
- Full experiment status at check: {"state":"running","completed_pairs":71,"expected_pairs":900,"eta_seconds":18144.2,"complete":false,"final_state":"running"}
- Pause flag removed after the check so the background runner resumes.

## Final complete-dashboard check (after backend restart and database restore)

- Backend `/evaluation/dashboard?experiment=phase6.2`: complete, 900/900, 0 errors, 20 held-out question IDs, split counts 80 development / 20 held-out, 9 suite/config pairs, frozen index ok, no pause.
- Frontend: 900/900 pairs, complete, 20 held-out questions / 180 held-out rows, 8 config names / 9 suite/config pairs, 500 rows loaded (table display cap; aggregates cover all 900), no page errors.
- Live `workspace/codeforge.db` SHA256 `c5879c2c3b0517a5b64f7cd3974e2fe8ed0818b9b138cff70672d95ac24343a1`, matching the pre-test backup and frozen DB.
- Screenshots: 01-11 from the running/pause/graph verification; `12-final-complete-dashboard.png` from the final complete check; `13-phase63-validation.png` from the Phase 6.3 check.

## Phase 6.3 Research validation browser check

- Browser: Chromium (Playwright) headless, 1440x1000.
- View verified: Research validation (saved-answer claim verification, dataset quality, performance, paired statistics, and human review queue).
- Queue rows rendered in the first page: 25; summary/quality/statistical sections present: yes; pending-review context present: yes.
- Page errors: none.
- Screenshot: `13-phase63-validation.png`.
