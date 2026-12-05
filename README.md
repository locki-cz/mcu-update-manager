# MCU Update Manager

![MCU Update Manager](docs/project-banner.png)

Discover and update **Klipper / Kalico** MCU firmware from Mainsail.
USB, CAN, custom profiles, guided setup and Cartographer support.

**Aldis** is the printer-side updater. For supported running MCUs, it reads their
embedded build configuration, builds matching firmware from the host source and
flashes it over USB/CAN, managing the Klipper service during the update.

**MCU Update Manager** is the Mainsail GUI with a Moonraker backend. It adds
device discovery, hardware profiles and a flashing wizard for supported
DFU/BOOTSEL devices and Katapult setup, including reconnection instructions.

**Beta: testing and feedback welcome.** Verify board settings before flashing.
Keep backups and a recovery method ready.

## Quick start

Run over SSH on an **idle printer**, as your normal user:

```bash
cd ~ && git clone https://github.com/locki-cz/mcu-update-manager.git && bash ./mcu-update-manager/install.sh
```

Requires **Mainsail 2.19.0**, Python 3.11+ and standard Klipper/Moonraker paths.
The installer checks Aldis, installs it if absent, checks used Cartographer
dependencies, creates backups and registers Moonraker updates. It does not flash
firmware. [Existing/custom installations](docs/installation.md) need reviewed migration.

Refresh with **Ctrl+F5**, then open **Machine > MCU Update Manager**.

![MCU panel](docs/mcu-update-manager.png)

[More screenshots](docs/screenshots.md) | [How it works](docs/workflow.md)

## Use

- **Update:** review and confirm updates for supported devices.
- **Scan:** find new USB/DFU and CAN devices, including additional CAN interfaces.
- **Advanced:** choose firmware versions, add devices or create custom profiles.
- **Add device:** follow board instructions; add the resulting connection block
  to printer.cfg and restart Klipper while idle.

Machine opens with configured devices only. A scan finds unconfigured devices.

## Updates through Moonraker

Installation automatically adds **mcu-update-manager** to the software Update
Manager. It updates the **backend and hardware catalog** from main, not the
compiled Mainsail panel. Apply updates only while idle.

[Existing-install configuration](docs/installation.md#moonraker-updates)

## Hardware and confirmation

[181 catalog profiles](docs/hardware.md) | [Request hardware / submit a PR](CONTRIBUTING.md)

Profiles are intended to work with the board variants they describe. Many use
settings from manufacturer documentation, Esoterical guides and EZFlash references;
each profile links to its sources.

**Confirmation is the final sanity check.** Review the board revision, MCU,
clock, bootloader offset and USB/CAN pins before proceeding. This helps catch
revision differences and shows what will actually be built and flashed, rather
than hiding the process behind repeated Next clicks. A DFU ID alone cannot
identify the board.

As the beta matures, more checks may be automated. For now, this brief review is
an intentional safeguard. Custom profiles cover supported setting differences;
confirmation does not bypass missing settings or unfinished flashing methods.
[Current workflow coverage](docs/workflow.md#known-limitations).

The panel replaces Mainsail UI files; an upstream Mainsail update can remove it.

## Uninstall

```bash
bash ~/mcu-update-manager/uninstall.sh            # preview
bash ~/mcu-update-manager/uninstall.sh --execute  # remove our backend integration
```

Dependencies and user data remain. Restore the pre-install Mainsail backup
separately to remove the compiled panel. [Full instructions](docs/installation.md#removal).

## Thanks

Built on Mainsail, Moonraker, Klipper, Kalico, Aldis, Katapult, Cartographer,
Esoterical, Klipper-EZFlash and hardware contributors.
[Credits and sources](docs/credits.md) | [GPL-3.0](LICENSE) | [Changelog](CHANGELOG.md)
