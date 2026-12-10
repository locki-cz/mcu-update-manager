# Installation, Updates and Removal

Development note: the routed UX redesign is tracked in
[UX & Architecture Redesign](ux-architecture-redesign.md). It retains the same
installer, backend protocol, single Moonraker updater and prebuilt `ui/` delivery.
It does not require rebuilding or modifying Mainsail/Fluidd. Do not treat this
unreleased development branch as a new release.

## Install

Run on an **idle printer** as its normal user, not root:

```bash
curl -fsSL https://raw.githubusercontent.com/locki-cz/mcu-update-manager/main/install.sh | bash -s -- --replace-embedded
```

The installer uses a clean official Git checkout at `~/mcu-update-manager`.
It refuses local tracked changes, detached branches, non-Git manual directories,
printing/paused printers and active firmware operations. It never resets an
existing branch, deletes user profiles, flashes firmware or restarts Klipper.

A fresh installation checks/installs Aldis and the backend worker before adding
the web panel. Existing dependencies are preserved. If Cartographer is used,
its existing plugin, official firmware checkout and update registrations are
checked; missing dependencies stop completion. Legacy plugins are not silently
migrated. Install the missing official dependencies before retrying.

For a tagged version on a fresh checkout:

```bash
curl -fsSL https://raw.githubusercontent.com/locki-cz/mcu-update-manager/main/install.sh | bash -s -- --version v0.2.0-beta --replace-embedded
```

For an existing checkout, `--version` requires that the checked-out commit already
matches that tag. It does not reset local branches to force a downgrade.

## Navigation

After Ctrl+F5, open **MCU Update Manager** in the Mainsail sidebar. It opens a new tab.
The installer merges its entry into `printer_data/config/.theme/navi.json`
without removing Wobblescope, Phase Correction or other entries.

The address is `/server/mcu-update-manager/` on the frontend's existing host and
port. This avoids Mainsail's PWA page-navigation fallback. The installer configures
enabled standard nginx sites named `mainsail` and `fluidd`. For a custom, reviewed
single-server site:

```bash
bash ~/mcu-update-manager/install.sh --nginx-site /etc/nginx/sites-available/mainsail --replace-embedded
```

Stock Fluidd does not expose Mainsail's custom navigation hook. Open the same
address directly or bookmark it; this does not add a patched Fluidd Settings
panel. Installing Fluidd itself is separate from installing this application.

The static UI service runs as the normal user on **127.0.0.1:7143**, behind nginx.
It serves only the public `ui/` directory, with no directory listing, writes,
hidden files or escaping symlinks. Moonraker still authorizes API requests and
the backend still checks printing, physical targets and confirmed flash plans.
No Node.js is needed on the printer, and no home/config permissions are widened.

## Remove the Old Embedded Panel

With `--replace-embedded`, migration checks the old UI ownership receipt or an
explicitly supported legacy-build manifest, including every recorded file hash,
before touching it. It then backs up the whole old frontend
and restores the same checksum-pinned official Mainsail 2.19.0 / Fluidd 1.38.1
files. This removes our compiled Machine/Settings panel while preserving
`config.json`. Backups go to `~/mcu-update-manager-backups/standalone-*/`.

If no receipt or exact supported legacy build matches, another extension changed compiled UI files, the
frontend version differs or the nginx layout is ambiguous, migration stops for
manual review. Do not delete the receipt or configuration to bypass checks.

The old Mainsail patch remains in `frontend/legacy/`; shared workflow source and
old frontend adapters remain available for development. They are not installed
into Machine by default.

A disabled backend can be reattached using a validated configuration copied to
the user config directory. Missing obsolete includes stay disabled. Existing
settings/device mappings are preserved; an unknown component or worker is not
overwritten. Backend activation has its own backup/rollback before GUI migration.

## One Moonraker Update

The installer automatically adds **one** project registration:

```ini
[update_manager mcu-update-manager]
type: git_repo
channel: dev
path: ~/mcu-update-manager
origin: https://github.com/locki-cz/mcu-update-manager.git
primary_branch: main
managed_services:
  moonraker
  mcu-update-manager
```

The project service name is a systemd alias for the owned worker. The worker
starts the static web service, which follows worker restarts with `PartOf`;
an unrelated web-service failure does not restart the worker. Moonraker therefore
manages only its own service and the allowed project name, not unsupported
arbitrary service names. Re-run the installer once when upgrading from Beta.0
to create the alias and replace its invalid comma-separated list.

After the one-time setup, update **mcu-update-manager** in the standard Update
Manager. The same Git revision contains backend code, profiles and prebuilt
public GUI files in `ui/`. There is no separate GUI updater, no printer-side
compilation and no replacement of Mainsail/Fluidd on subsequent updates.

Update only while the printer and firmware operations are idle. Managed project
services may restart. The dev channel follows main commits, not just release
tags. Aldis and Cartographer keep their own official dependency update sections.

Keep custom hardware changes in user profiles, not tracked catalogue files.
For frontend development see [the build instructions](../web/README.md).

## Uninstall

```bash
cd ~/mcu-update-manager
bash uninstall.sh
# Review the preview first:
bash uninstall.sh --execute
```

The project-only uninstaller removes owned navigation/nginx integration, its
static service, worker, component link/include and project updater. It keeps
Aldis, Cartographer, Katapult, printer.cfg, user profiles, device mappings,
artifacts, backups and the checkout. It does not reinstall the old Machine panel.

## Checks

```bash
systemctl is-active moonraker aldis mcu-update-manager-worker mcu-update-manager-web
curl -fsS http://127.0.0.1:7143/ >/dev/null
curl -fsS 'http://127.0.0.1:7125/machine/mcu-update-manager/protocol'
curl -fsS 'http://127.0.0.1:7125/machine/mcu-update-manager/status?configured_only=true'
```

A missing component/worker, unsupported configuration or dependency is a reason
to investigate, not to bypass safety checks. This is beta software: automated
tests do not replace real-printer/systemd validation.
