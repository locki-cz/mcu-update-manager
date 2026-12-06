# Installation, updates and removal

## Scope

Install on the printer's Linux host as its normal user, not as root. The current
compiled UIs target Mainsail 2.19.0 and Fluidd 1.38.1. Fluidd requires real-printer
testing. Use an idle printer and do not start a
print or firmware update while changing the integration.

The fresh installer creates backups, a Moonraker component link/include and a
supervised `mcu-update-manager-worker` service so a Moonraker restart does not
terminate a firmware operation.
It preserves existing Aldis installations; when Aldis is absent it installs a
checksum-verified official release and uses Aldis's own permission/agent setup.
It does not flash boards, edit printer.cfg or restart Klipper.

The public name, software update entry and installation directory are
mcu-update-manager. The user configuration is
~/printer_data/config/mcu-update-manager/mcu-update-manager.cfg; the HTTP API
uses /machine/mcu-update-manager/. Only internal Python/Moonraker component
identifiers retain underscores, including [mcu_update_manager]. Do not rename
that section: Moonraker uses it to load the Python component.

## Fresh install

```bash
cd ~
git clone https://github.com/locki-cz/mcu-update-manager.git
cd mcu-update-manager
bash install.sh
```

Use a clean checkout on main with the official origin. This beta targets fresh
installations. Custom profiles and device mappings are stored outside Git.

The installer selects the detected frontend. If both are installed, choose one:

```bash
MCU_FRONTEND=fluidd bash install.sh
# or MCU_FRONTEND=mainsail bash install.sh
```

`FLUIDD_DIR` and `MAINSAIL_DIR` override the standard UI directories. Each release
bundle is checked against its SHA256, frontend identity and backend protocol.
Existing installations cannot be upgraded by the fresh installer or by updating
only the backend: v0.1.1 requires protocol-v2 UI/backend and the worker service
together. Review backups and the uninstall preview before a fresh installation;
never delete user profiles or device mappings to bypass a migration check.

If Cartographer is present in Aldis's runtime inventory or in Klipper's active
settings (including a disconnected configured probe), the final checks require
its plugin, firmware Git checkout and Moonraker update registrations. The firmware
checkout must have the official Cartographer3D origin. Existing legacy plugins
are checked separately and never silently migrated to the newer Python plugin.
Missing dependencies prevent the installer from declaring success; follow the
linked official setup instructions and rerun the dependency check:

```bash
python3 ~/mcu-update-manager/scripts/install_safety.py cartographer
```

These are checks, not permission to change probe firmware or migrate its config.
Cartographer is not required on printers that do not use it.

The UI asset is explicitly pinned in scripts/install.sh. Do not treat the latest
source checkout as proof that the published UI matches it. Test deployments and
release candidates are not automatically compatible with an older release asset.

## Moonraker updates

Fresh installation registers the MCU Manager backend automatically. For an
already reviewed Git installation the equivalent section is:

```ini
[update_manager mcu-update-manager]
type: git_repo
channel: dev
path: ~/mcu-update-manager
origin: https://github.com/locki-cz/mcu-update-manager.git
primary_branch: main
managed_services: moonraker
```

Add it only once. The dev channel follows main commits, not only release tags.
Apply updates while idle: they can restart Moonraker. These updates include
Python code, documentation and catalog profiles; they do not compile either UI
or install a newly required worker service. Review compatibility before updating
older installations.
Keep local hardware changes in custom profiles, not in tracked catalog files.

Aldis has a separate official executable update registration. Do not replace it
with a git_repo entry: its installed directory need not be a Git checkout.
Cartographer and other third-party projects keep their own update sections.

## Removal

```bash
cd ~/mcu-update-manager
bash uninstall.sh
# Review the preview before applying:
bash uninstall.sh --execute
```

Only the owned MCU Manager component symlink, include, worker service and update
registration are removed. A copied or foreign component is not deleted automatically.
The command refuses an unrecognized update registration, backs up moonraker.conf
and restarts Moonraker after removal. It preserves all dependencies, user profiles,
device mappings, artifacts, backups and this checkout.

The modified panel is compiled into the selected frontend. The uninstaller restores
its verified pre-install UI backup only when the owned installed files still match
their receipt; modified/newer UI files are not silently replaced. `config.json` is
preserved. For Fluidd, use `--frontend-dir ~/fluidd` in both preview and execution.
Legacy installs without a receipt need a separately reviewed UI restoration.
Do not restore an entire historical moonraker.conf just to uninstall the panel.

The uninstaller assumes standard ~/moonraker and ~/printer_data paths. Custom
layouts and split/include-based update registrations require manual review.

## Checks

```bash
systemctl is-active moonraker aldis mcu-update-manager-worker
curl -fsS 'http://127.0.0.1:7125/machine/mcu-update-manager/status?configured_only=true'
journalctl -u moonraker -n 80 --no-pager
```

A 404 usually means the component did not load. An old-looking panel can mean
the compiled UI was not deployed or the browser is still using its cached build.
Refresh the frontend with Ctrl+F5 after installing the matching UI.
