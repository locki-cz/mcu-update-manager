# UX & Architecture Redesign

Working scope: v0.3.0. No version bump or release tag is authorized by the redesign
task. Publishing the tested changes to GitHub main was explicitly requested on
2026-12-11 for printer acceptance testing. No live-printer writes, flashing or
service restarts are authorized by publication alone.

## Baseline Audit

- Baseline: `50b6569`, v0.2.0 Beta.4; clean `main` before work.
- Vue 2.7 / Vuetify 2 standalone application, committed prebuilt `ui/`, one
  Moonraker Git updater. Official Mainsail/Fluidd are not patched by default.
- `web/scripts/prepare.mjs` copies the legacy `frontend/McuUpdateManagerPanel.vue`
  into the active web build. It owns discovery, profiles, wizard, host switches,
  Aldis calls, confirmation promises and operation polling, alongside old UI.
- Active standalone dialogs: hardware settings, connection, logs, login;
  shared dialogs: setup, custom profile, confirmation, single update, bulk update,
  operation. Mobile device details use a fixed overlay.
- Supported paths to preserve: configured/discovered USB/CAN, DFU/BOOTSEL,
  Katapult continuation, verified custom profiles, legacy updates, Aldis single /
  bulk / downgrade, saved-image rollback, host revisions/comparisons, Cartographer
  USB/CAN/DFU/conversion, history/export, profile issue drafts, auth and themes.
- Backend safety is authoritative: protocol checks, printer-idle checks, exact
  hardware identity, configuration/image/ELF/address checks, single-use expiring
  plans, locks, independent worker, operation journal and recovery acknowledgement.
- `scripts/prepare_frontend.py --legacy-embedded` still copies the embedded SFC;
  installer ownership fingerprints and restore receipts must remain available.
- Existing browser tests often seed private dialog booleans. Replace these with
  routed workflow tests; retain meaningful safety/unit/backend regressions.

## Milestones

- [x] M1: typed hash routing, normal browser history, shell and shared state;
  extract active firmware logic from the archived embedded presentation.
- [x] M2: overview, device list and routed detail, settings, inline connection,
  logs, login and responsive navigation.
- [x] M3: standalone setup/profile editor/review pages, retained initial hardware
  acknowledgement, invalidated stale reviews, safe draft restoration.
- [x] M4: activity/operation routes, authoritative restoration, history links,
  recovery handling and one compact running-operation link.
- [x] M5: remove active dialog/overlay CSS and adapters, regression/visual tests,
  production publication into `ui/`, installation tests and updated documentation.

## Acceptance Criteria

- No active `v-dialog`, fullscreen-dialog substitute or mobile device overlay.
- Deep links, Back/Forward and refresh work under `/server/mcu-update-manager/`.
- Entering a route never queues a firmware/source write or replays an old plan.
- Back/cancel/parameter changes clear acknowledgements and pending confirmations.
  Tokens and executable actions are never persisted or restored from storage.
- Operations survive navigation; reconnect/refresh uses backend state and does
  not start another operation. No unsupported flash cancellation control.
- Hardware confirmation and all existing supported actions remain reachable.
- Busy, offline, stale, unsupported and legacy-only bulk states explain blockers.
- Layout is tested at 320x568, 360x800, 390x844, 768x1024, 1280x720,
  1920x1080 and landscape, in both themes, using safe mock/demo fixtures.
- Unit tests, typecheck, backend/install tests and production build pass; browser
  results and visual inspection are recorded, not assumed.
- Existing data, source configurations, profile mappings, artifacts and history
  remain untouched. No release/version changes without maintainer approval.

## Progress / Handoff

M1-M5 implemented on `codex/ux-architecture-redesign`; no version bump or release.
The standalone build no longer generates/imports the archived embedded SFC.
FirmwareController is a non-rendered service instance, not a hidden UI component.
Views consume the shared WorkspaceStore/controller; the backend is unchanged.

Implemented workflow and architecture changes:

- Setup, custom profile, confirmation, single/bulk review and operation output
  are normal routed pages. No active `v-dialog` or fixed mobile detail remains.
- Back/route changes invalidate reviews and legacy tokens. Unknown device IDs
  never select the first device. Empty/reloaded review URLs cannot execute.
- Setup vendor/profile/target choices survive session refresh. Identities, scan
  results, confirmations, plan tokens and completed-Katapult claims are excluded.
- Setup has four reversible stages; programming/verification is the Activity
  stage. Review-stage drafts return to discovery. A Katapult job ID is retained
  only as a hint and checked against successful backend profile/target/job data.
- USB Katapult reconnect instructions retain board-specific BOOT/jumper steps.
  Existing CAN Katapult/RP2040 application continuation is honestly unsupported,
  not unlocked by a checkbox. The previous supported USB path is preserved.
- Shared `ReviewPage` presents individual/bulk, host, initial bootloader/application,
  Cartographer and saved-image reviews without owning command execution.
- Device, wizard, review and operation state domains compose into a single Vue
  controller instance. No extra state library or external dependency was added.
- Activity restores the backend's latest job and has a stable operation link;
  restoration does not redirect an unrelated page. Navigation never cancels a job.
- Activity shows reported steps, per-device Aldis outcomes and retained historic
  results. Stale output cannot become the current job's verification result.
  Recovery acknowledgement is separately reviewed and never retries programming.
- Legacy bulk-update blockers explain the need for individual hardware-reviewed
  updates. Offline/printing/stale/worker blockers are persistent page notices.
- Existing embedded adapters remain only for the explicit migration/restore path;
  see `frontend/LEGACY.md`. Old active adapters and dialog/overlay CSS are removed.

Verification so far:

- TypeScript check passed; 41 unit tests passed.
- 224 browser tests passed across seven target viewports; dark/light layout,
  vendor controls, acknowledgement, cancellation, browser history and overflow.
- Backend/install suite: 283 passed, 5 platform skips, 685 subtests passed.
- Representative mobile/desktop screenshots inspected, including hardware review.
- Production assets generated using `pnpm run publish:ui`; no hand-edited bundle.
- Route-prefix/reloaded-review tests passed, including Back/Forward invalidation
  and draft restoration without restored hardware acknowledgement.
- Production bundle: `index-DH7aDk-a.js`, `index-DqnBKgca.css`.
  The existing large-chunk warning remains; no dependency was added.

### Final Stabilization

The final 224-case browser matrix passed, including keyboard activation/skip
navigation in the same seven sizes. Screenshots of the new desktop/mobile setup
review were inspected and are documented in `docs/screenshots.md`.

The routing redesign preserves confirmed-plan fingerprints, idle checks, hardware
identity, ELF/image/address validation, locks and recovery permissions. The later
Cartographer revision review adds explicit revision fields and write validation;
see `cartographer-revisions.md` for the vendor-specific rules and migration.
The implementation milestones are locally complete; release/hardware acceptance
is a separate explicit maintainer decision, not an automatic next operation.

### Release / Hardware Gate

Maintainer simplification requested on 2026-12-11: remove the top-level Overview
and Settings pages. Devices is now the canonical default; obsolete links redirect
there without changing device Overview tabs. Theme/sign-out controls move into
the header. The original M2 scope above records the completed baseline milestone,
not a requirement to keep pages subsequently removed by the maintainer.

Devices now groups Scan, Add device and Update all under its inventory. Setup
expands below that toolbar, retaining the existing deep link and browser history
without an extra navigation item. Manual discovery shows one radar/progress strip;
its scan waits for a pending background refresh and then runs full discovery.
BOOT/DFU entry guidance and the post-Katapult removal/reconnection steps are visible;
see `boot-guidance-audit.md` for catalog coverage and limitations.

- No real printer, MCU, power supply, USB/CAN hardware or service was modified.
  Actual flash/reconnect, board-specific jumpers and runtime readiness still need
  an explicitly authorized test on an idle printer before release approval.
- Reduced-viewport tests simulate mobile keyboard space; they are not a claim of
  testing native iOS/Android keyboards or every browser/device combination.
- Unsupported CAN Katapult/RP2040 continuation and unavailable historic jobs are
  not new capabilities. Do not promise universal automatic recovery or downgrade.
- Existing large-bundle warnings remain; no new dependencies were introduced.
- Version stays `0.2.0-beta.4` until an explicit maintainer release decision.
  Local generation of `ui/` is not publication to GitHub or deployment to a printer.
