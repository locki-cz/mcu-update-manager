# Standalone Panel

The root installer registers this independent application in Mainsail navigation
and nginx. A single `mcu-update-manager` Git updater covers backend, profiles and
the committed public files in `ui/`. The printer does not need Node.js or rebuild
Mainsail/Fluidd. Real-printer testing is still required for this beta.

Devices groups Scan, Add device and Update all below the inventory. Add device
expands setup on that page; the existing `#/add-device` link still opens that
expanded state. Manual discovery has a radar icon and indeterminate progress;
background refreshes do not repeatedly show it. DFU boot controls and the
post-Katapult reconnection steps are visible in setup, not hidden in a disclosure.

## Local Preview

```bash
cd web
pnpm install --frozen-lockfile
pnpm run dev
```

Open `http://127.0.0.1:5190/?demo=1` for the **read-only illustrative demo**.
It does not connect to a printer or send firmware commands. No demo event is
written to real history.

```bash
pnpm test
pnpm run typecheck
pnpm run build
pnpm run publish:ui
```

Production files are generated in `dist/`; `publish:ui` also replaces the owned
public `../ui/` output, including third-party licenses. Commit this output with
source changes. CI checks that it matches a fresh build. Active application state
and firmware orchestration live in `src/stores/` and `src/services/`; routed pages
live in `src/views/`. The embedded `frontend/` SFC is archived for explicit legacy
migration and is no longer copied into the standalone build.

Hash routes work below `/server/mcu-update-manager/`, for example
`#/devices/ebb/hardware` and `#/activity/<job-id>`. Opening a route never queues
a firmware action. Review links without an in-memory plan cannot execute.
Devices is the default page. The removed top-level Overview and Settings links
redirect there; device Overview tabs remain available. Theme and sign-out controls
are compact header buttons, not a separate settings page.
Setup choices are session-only; confirmation bits, device identities and tokens
are not restored. A saved job ID is only a lookup hint: Katapult continuation
requires matching successful backend job/profile/target evidence and a new scan.
Progress is displayed only on the Activity page.

The unreleased routed redesign and its test/release boundaries are documented in
[`docs/ux-architecture-redesign.md`](../docs/ux-architecture-redesign.md).

State domains (`DeviceState`, `WizardState`, `ReviewState`, `OperationState`) are
composed into one controller instance using the existing Vue class mixins. They
are not parallel stores or copies of the legacy engine. `FirmwareTransport`
owns Moonraker access; the controller orchestrates existing API workflows.
`ReviewPage` is shared presentation and never executes an API call itself.

## Connection and Safety

The real application expects same-origin Moonraker HTTP/WebSocket routes and a
matching protocol-v2 backend with its supervised worker. It supports Moonraker
login and keeps its own credentials in session storage, separated by API prefix.
It does not read Mainsail/Fluidd tokens or put credentials in URLs.

Firmware commands retain the shared wizard, human hardware review, backend idle
checks and single-use confirmed flash plans. Unknown or stale printer state
blocks actions. History contains recorded operations and observed Aldis runs;
earlier updates and missing timestamps cannot be reconstructed automatically.
Rollback remains subject to available artifacts and normal compatibility checks.

The old embedded frontend/adapters remain available for development. The archived
Mainsail patch is in `frontend/legacy/`. The default installer does not inject a
panel into Machine. With `--replace-embedded`, a detected supported old patched
frontend is backed up and restored to its same official upstream version.
