# MCU Update Manager

**v0.1.0 BETA - public testing, not a production-stable release.**
Supports **Klipper and Kalico**. Test on idle hardware with a recovery method ready.

![MCU Update Manager: automated MCU firmware updates for Klipper](docs/project-banner.png)

Discover, configure and update your printer's MCU firmware from Mainsail.

[How it works](docs/workflow.md) | [Installation and removal](docs/installation.md) | [Hardware profiles](profiles/README.md) | [Changelog](CHANGELOG.md)

[Hardware catalog](docs/hardware.md) | [Request or contribute hardware](CONTRIBUTING.md)

## Quick start

Run on the printer host over SSH, as your normal user, while the printer is idle:

```bash
cd ~ && git clone https://github.com/locki-cz/mcu-update-manager.git && bash ./mcu-update-manager/install.sh
```

Requires Mainsail **2.19.0** and the standard Klipper/Moonraker directory layout.
The installer checks Aldis and any used Cartographer dependencies, creates backups
and registers the backend for Moonraker updates. It does not flash firmware.
After installation, refresh Mainsail with **Ctrl+F5** and open **Machine > MCU Update Manager**.
For existing installations, custom paths and removal, see the [installation guide](docs/installation.md).

## Updates through Moonraker

A fresh installation registers **mcu_update_manager** in Mainsail's software
Update Manager automatically. This is separate from the MCU firmware panel.
Existing local test/archive installations are not automatically registered.

For an existing **clean Git checkout on main**, add the following to
moonraker.conf only if no equivalent section is already present:

```ini
[update_manager mcu_update_manager]
type: git_repo
channel: dev
path: ~/mcu-update-manager
origin: https://github.com/locki-cz/mcu-update-manager.git
primary_branch: main
managed_services: moonraker
```

Check the installation first:

```bash
git -C ~/mcu-update-manager status -sb
git -C ~/mcu-update-manager remote -v
```

If Git reports "not a git repository", do not add this entry yet. Migrate the
local test installation while preserving configuration, custom profiles and
device mappings. Do not clone over it or discard local changes. Check for
duplicate entries in included configuration files as well.

After adding the section, restart Moonraker **while the printer and firmware
operations are idle**, then refresh Mainsail's Update Manager.
Updates track main commits on the dev channel and restart Moonraker.
They update the **backend and hardware catalog**, not the compiled Mainsail UI.
The [configuration example](moonraker-update.conf) and
[installation guide](docs/installation.md#moonraker-updates) describe the same setup.

Experimental Mainsail panel and Moonraker component for discovering and updating Klipper/Kalico MCUs connected over CAN or USB. The panel can match a device to a hardware profile, build firmware, flash supported devices, show operation progress and logs, and select older firmware versions. Cartographer and STM32 DFU have guided flows. **A profile appearing in the catalog does not mean that automatic flashing is supported for that board.**

![MCU Update Manager panel](docs/mcu-update-manager.png)

Example Basic view. Ouroboros was disconnected for this screenshot; its unknown
version is not an update failure. Device status and available actions depend on
the connected hardware. See the [screenshot tour](docs/screenshots.md) for
Advanced mode, initial flashing and Cartographer.

## How it works

The Mainsail panel sends requests to a Moonraker component on the printer host.
For supported running MCUs, the component uses the separate Aldis agent. Older
firmware and initial setup use explicitly confirmed hardware profiles and
Katapult/DFU tooling. No firmware is flashed merely by installing this project,
opening Machine, selecting a profile or scanning.

- **Machine opens:** load MCUs from printer.cfg without a full hardware scan.
- **Scan:** discover USB/DFU and CAN devices, including additional active interfaces such as can1.
- **Update:** review and confirm the target; build, flash and display the operation log.
- **Add device:** choose the exact hardware, enter DFU/BOOTSEL and install Katapult where supported.
- **USB Katapult continuation:** reconnect as instructed, select the exact USB serial and confirm the application profile. The backend checks the MCU and application offset before writing.
- **Finish:** add the displayed connection block to printer.cfg, restart Klipper while idle, then scan again. The project does not edit printer.cfg automatically.

**Current limits:** the new application-install continuation supports reviewed STM32
profiles with USB Katapult. CAN Katapult and RP2040 continuation in Add device are
not yet complete. A successful Katapult write is not a completed Klipper installation.
Programming verification is not proof that the new MCU is connected to Klipper.

## Before you install

- This is a **beta**. Flashing the wrong profile, pins, bootloader offset, or target can make a board inaccessible until you recover it in DFU/BOOTSEL. Check the exact board revision and have a recovery method ready.
- The prebuilt UI is based on **Mainsail v2.19.0**. It replaces the files in `~/mainsail`; it is not a runtime Mainsail plugin. A later Mainsail update can remove the panel. Do not use the UI package on a different Mainsail version without rebuilding it.
- The installer backs up Mainsail and Moonraker configuration. It does **not** flash firmware, change `printer.cfg`, or restart Klipper. Run it when the printer is idle.
- Standard paths are assumed: `~/mainsail`, `~/moonraker`, and `~/printer_data/config/moonraker.conf`. Review `scripts/install.sh` if your setup differs.
- Python 3.11 or newer, `git`, `curl`, `tar`, and `xz` are needed on the printer host. CAN/USB/DFU flashing additionally needs the relevant tools (such as Katapult and `dfu-util`).
- Supported current MCU updates use the Aldis Moonraker agent. Older firmware without embedded build configuration can use a reviewed, user-confirmed profile. Cartographer firmware is managed separately.
- Aldis 0.4.0 can fail to detect Katapult when a USB-CAN bridge re-enumerates. The [upstream fix](https://github.com/mjonuschat/aldis/pull/4) is included in the official 0.5.0 release. Existing installations are preserved; verify the installed binary before updating a bridge.
- Aldis is a separate executable, not vendored in MCU Update Manager. Installing or updating MCU Update Manager does not automatically update an existing Aldis binary. Development and test builds may report the same version as an older release.
- Aldis 0.5.1 and newer support an explicit firmware downgrade authorization. When Aldis reports a supported Klipper/Kalico MCU as newer than the running host, MCU Update Manager offers an individually confirmed downgrade to that host version. Selecting an older host revision alone never flashes MCUs; Update All does not authorize downgrades. Unsupported MCUs, unknown or incomparable versions, bootloader recovery, and vendor firmware require their own supported procedures.

## Install on a printer

### Aldis

The installer checks the [Aldis Moonraker agent](https://github.com/mjonuschat/aldis). When absent it downloads the official v0.5.3 build for the host architecture and verifies its pinned SHA-256 digest. A fresh installation uses the official executable asset naming and `release_info.json` layout and registers `[update_manager aldis]` so Moonraker can offer future Aldis releases. It checks the executable, configures missing udev and service permissions using Aldis's own `setup`, installs or starts the agent when needed, and verifies its Moonraker connection. Existing Aldis binaries, service configurations, and update-manager entries are not replaced or automatically migrated; review their registration separately.

The installer requires a reachable Moonraker and refuses to continue while printing, paused, or an Aldis or MCU Update Manager operation is running. If an existing Aldis service is running but its state cannot be verified, it stops with instructions rather than interrupting it. These checks cover the Moonraker at `127.0.0.1:7125`; on a multi-printer host, also ensure all other printers and services are idle. Do not start a print during installation. `sudo` is required for service and permission setup. Review the [Aldis setup documentation](https://github.com/mjonuschat/aldis#setup) before installation.

**USB-CAN bridge warning:** the official Aldis 0.4.0 release may leave a bridge in Katapult and Klipper stopped during an update. Upgrade to a verified build containing the fix, such as 0.5.0, and prepare recovery before updating a bridge.

### Install MCU Update Manager

On the printer, run:

```bash
cd ~
git clone https://github.com/locki-cz/mcu-update-manager.git
cd mcu-update-manager
bash scripts/install.sh
```

The installer also downloads the matching [beta release](https://github.com/locki-cz/mcu-update-manager/releases), backs up `~/mainsail`, installs the Moonraker component, adds an include to `moonraker.conf` if needed, restarts Moonraker, and verifies its API and the Aldis agent. Refresh Mainsail with Ctrl+F5 and open **Machine > MCU Update Manager**. Configured MCUs are loaded automatically; scan for additional USB, DFU and CAN devices with the button in the panel header.

If Katapult is not installed, the panel can still discover devices, but Katapult-based flashing will not be available. Do not confirm a profile until you have verified the exact board and revision.

For a fresh official `main` checkout, the installer also registers the backend as `[update_manager mcu_update_manager]` with Moonraker. Updates on the `dev` channel track commits on `main`, including the hardware profile catalog, and restart Moonraker. The checkout must remain clean; confirmed device mappings and the generated configuration are stored under `~/printer_data/config/mcu_update_manager/`, outside Git. Existing installations are not automatically migrated: preserve and review their configuration and device mappings first.

Updating this Git repository does **not** rebuild or update the modified Mainsail frontend. The installer currently installs the separately published beta UI for Mainsail 2.19.0; it may differ from the latest backend. A Mainsail update can also replace it. Review backend and UI compatibility before applying updates, and do not update while a print or firmware operation is in progress.

## Uninstall only this project

Preview first:

```bash
cd ~/mcu-update-manager
bash uninstall.sh
bash uninstall.sh --execute
```

The second command checks that firmware operations are idle, backs up Moonraker's
configuration and removes only this project's owned include, update registration
and component symlink. Aldis, Katapult, Cartographer, printer.cfg, custom profiles,
firmware files and backups are preserved. Removing the compiled Mainsail panel
requires restoring the pre-install UI backup separately; do not restore an old
moonraker.conf over unrelated configuration changes. See [removal details](docs/installation.md#removal).

## Verify or troubleshoot

```bash
curl -fsS http://127.0.0.1:7125/machine/mcu_update_manager/status
systemctl is-active moonraker
journalctl -u moonraker -n 80 --no-pager
```

The API response should contain `devices` (possibly empty before discovery). A 404 means the Moonraker component did not load. Check its error in the journal. The Moonraker entry should link to `~/mcu-update-manager/moonraker_component_entry.py`, **not** directly to `mcu_update_manager/moonraker_component.py`; the installer handles this. If the status endpoint works but a newer frontend reports empty hardware menus, check `/machine/mcu_update_manager/profile/options`. A 404 there means Moonraker is still loading an older component; update the checkout and restart Moonraker.

The installer prints the backup directory it created. To restore the previous Mainsail UI, extract its `mainsail-*.tar.gz` backup into your home directory. Restore the corresponding `moonraker.conf` and component backup only if you also want to remove the backend integration, then restart Moonraker.

## Hardware profiles and source

Profiles are YAML files under [`profiles/`](profiles/README.md), grouped into `mainboard`, `toolhead`, `cartographer`, and `beacon`. New installations store confirmed device-to-profile assignments in `~/printer_data/config/mcu_update_manager/devices.yaml`; older installations may use a different location. Many catalog entries are discovery-only placeholders; only profiles with complete build and flash settings can be used automatically.

### Custom hardware profiles

Use **Custom hardware profile** in the Machine panel to create a profile from scratch, or expand a device and choose **Copy profile**. A saved custom profile has its own ID and can be edited later. Catalog profiles are read-only. The form checks names against both catalogs without regard to case, and checks the chip, transport, update method, and matching Klipper/Katapult offsets. Saving a profile does not confirm a device, compile, or flash anything.

User profiles are stored under `~/printer_data/config/mcu_update_manager/profiles/`, outside this Git checkout, and survive `git pull`. Set `custom_profile_dir` in `mcu_update_manager.cfg` to use another location. These `.yaml` files contain JSON-formatted YAML so the built-in parser can read them even when PyYAML is unavailable. The branch currently supports only the processor and pin combinations understood by its automatic configuration generator; unsupported hardware still needs a reviewed catalog profile or manual firmware setup.

The `v0.1.0` beta release includes the custom-profile editor for Mainsail v2.19.0. The template list contains Klipper build profiles, not vendor firmware profiles such as Cartographer. Do not deploy or update during a print.

The Moonraker component lives in [`mcu_update_manager/`](mcu_update_manager/) and registers `/machine/mcu_update_manager/*` endpoints. The UI is currently compiled into a Mainsail 2.19.0 build. [`frontend/`](frontend/README.md) contains the panel source and integration patch so the modified frontend can be inspected and rebuilt. This is **not** an official Mainsail plugin and is not affiliated with the Mainsail team.

## Thanks and sources

This project stands on the work, documentation and ideas of many people. A big thank you to all contributors and maintainers; without their work this project would not be possible. Links below distinguish the projects and references we have used from the code maintained here. None of these projects is affiliated with or endorses MCU Update Manager.

- [Mainsail](https://github.com/mainsail-crew/mainsail), [Moonraker](https://github.com/Arksine/moonraker), [Klipper](https://github.com/Klipper3d/klipper) and [Kalico](https://github.com/KalicoCrew/kalico), for the host, API and firmware foundations.
- [Aldis](https://github.com/mjonuschat/aldis) and [Katapult](https://github.com/Arksine/katapult), for MCU update and bootloader tooling.
- [Esoterical's CAN bus guide](https://canbus.esoterical.online/) and [USB flashing guide](https://usb.esoterical.online/), for hardware configuration and flashing documentation.
- [Cartographer firmware](https://github.com/Cartographer3D/cartographer_firmware) and [Cartographer documentation](https://docs.cartographer3d.com/), for vendor firmware and probe guidance.
- [Mellow documentation](https://mellow-3d.github.io/), [FYSETC documentation](https://wiki.fysetc.com/) and [FYSETC ERB](https://github.com/FYSETC/FYSETC-ERB), [BIGTREETECH documentation](https://global.bttwiki.com/), and [Isik's Tech Ouroboros guide](https://docs.isiks.tech/Ouroboros/Firmware-Setup/), for hardware information.
- [Klipper-EZFlash](https://github.com/Klipper-EZFlash/klipper-ezflash), [update_klipper_and_mcus](https://github.com/fbeauKmi/update_klipper_and_mcus), and [AFC-Klipper-Add-On](https://github.com/ArmoredTurtle/AFC-Klipper-Add-On), for workflow and integration inspiration.

This project and the modified Mainsail frontend are distributed under GPL-3.0; see the upstream projects for their respective licenses and credits.
