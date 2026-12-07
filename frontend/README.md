# Frontend integrations

**Legacy development reference only.** v0.2.0 uses the independent `web/` app
and committed `ui/` distribution, not an embedded Machine/Settings panel.
The old Mainsail patch is archived under `legacy/`. The default installer adds
a sidebar entry through `.theme/navi.json` and one project Git updater.

The prebuilt beta frontend is based on Mainsail v2.19.0 (`5fb9e77f`). It is distributed as a release asset because the current Mainsail frontend does not load external panels at runtime.

`McuUpdateManagerPanel.vue` is shared by both frontends. `McuFrontendMixin.ts`
and `McuPanel.vue` adapt printer state, requests, notifications and panel layout.
The protocol gate and server-bound flash confirmation stay in the shared panel.

## Mainsail

`legacy/mainsail-v2.19.0.patch` registers the archived Machine panel and English/Czech messages.
Apply it to Mainsail v2.19.0, then copy `McuUpdateManagerPanel.vue`,
`McuFrontendMixin.ts`, `McuPanel.vue` and `mcu-helpers.ts` into
`src/components/panels/Machine/`. Install dependencies and build normally.
Review upstream changes before using a different version.

## Fluidd

Beta, pinned to **v1.38.1**, commit
`8823798fbd0e8dda5e1353b6beabef6024940717`. No upstream source tree is vendored.
The preparation script copies only our components and changes Settings/navigation.

```bash
git clone --branch v1.38.1 https://github.com/fluidd-core/fluidd.git ../fluidd-mcu-integration
python3 scripts/prepare_frontend.py --fluidd ../fluidd-mcu-integration --with-tests --legacy-embedded
cd ../fluidd-mcu-integration
pnpm install --frozen-lockfile
pnpm exec vitest run tests/unit/mcu-frontend.spec.ts
pnpm exec vue-tsc --project tsconfig.app.json --noEmit
pnpm build
cd ../mcu-update-manager
python3 scripts/frontend_bundle.py package ../fluidd-mcu-integration/dist --frontend fluidd --output /tmp/fluidd-mcu-beta.tar.gz
```

For a **fresh idle printer**, transfer the matching backend checkout and archive,
then run as the normal printer user (replace `HASH` with the printed SHA256):

```bash
MCU_FRONTEND=fluidd MCU_UI_ARCHIVE=/tmp/fluidd-mcu-beta.tar.gz MCU_UI_SHA256=HASH bash ~/mcu-update-manager/install.sh
```

Open **Settings > MCU Update Manager**. Fluidd's native Firmware panel retains
normal Aldis updates. Our basic view shows additional/legacy devices; Advanced
shows all devices, profiles and the DFU/BOOTSEL/Katapult wizard. Requests use the
authenticated connection to the currently selected printer, not a hardcoded host.
Only one selected frontend is modified. If both are installed, select explicitly;
`FLUIDD_DIR` overrides `~/fluidd`. The installer retains Aldis/Cartographer checks,
idle checks, backups, rollback and a receipt for restoring owned UI files.

```bash
bash ~/mcu-update-manager/uninstall.sh --frontend-dir ~/fluidd          # preview
bash ~/mcu-update-manager/uninstall.sh --frontend-dir ~/fluidd --execute
```

The normal fresh installer downloads the matching v0.1.3 beta release bundle;
the local-archive command above is for development builds. Upstream UI updates
can remove custom panels. Backend/profile updates via Moonraker do not rebuild
either frontend. Fluidd flashing still requires real-printer testing.

Validation: production build and application type-check passed; 10 Fluidd adapter
tests, 85 Mainsail frontend tests and backend regression tests passed. Desktop and
mobile panel/wizard rendering was checked with simulated data. Actual flashing
through Fluidd still needs an idle-printer hardware test. The complete upstream
test-project type-check reports unrelated Navigator/worker typing issues; the
application check above is the production-source check.

Both panels use the same Moonraker component. Browsers never directly access USB,
CAN or system services. No installation/build command flashes firmware.
