# MCU Update Manager - Beta

**Public beta for Klipper and Kalico. Test while idle, back up first and verify
the board settings before flashing.**

![MCU Update Manager](https://raw.githubusercontent.com/locki-cz/mcu-update-manager/main/docs/project-banner.png)

**Aldis** builds and flashes updates for supported running MCUs using their
embedded build configuration and manages the Klipper service during updates.

**MCU Update Manager** adds the Mainsail GUI, discovery, custom profiles and a
guided initial setup for supported DFU/BOOTSEL and Katapult devices.

## Quick start

```bash
cd ~ && git clone https://github.com/locki-cz/mcu-update-manager.git && bash ./mcu-update-manager/install.sh
```

Requires **Mainsail 2.19.0**, Python 3.11+ and standard paths. Installation creates
backups, checks dependencies and registers backend/catalog Moonraker updates.
The compiled UI is updated separately; installation does not flash boards.

**Hardware confirmation:** you verify the exact board revision, MCU, clock,
offsets and USB/CAN pins before confirming a profile-based flash. The 181
profiles are starting configurations, not a substitute for this human check.
Confirmation does not bypass missing settings or unfinished flash workflows.
[Current workflow coverage](https://github.com/locki-cz/mcu-update-manager/blob/main/docs/workflow.md#known-limitations).

[Installation / removal](https://github.com/locki-cz/mcu-update-manager/blob/main/docs/installation.md) |
[Hardware](https://github.com/locki-cz/mcu-update-manager/blob/main/docs/hardware.md) |
[Screenshots](https://github.com/locki-cz/mcu-update-manager/blob/main/docs/screenshots.md) |
[Contribute](https://github.com/locki-cz/mcu-update-manager/blob/main/CONTRIBUTING.md) |
[Credits](https://github.com/locki-cz/mcu-update-manager/blob/main/docs/credits.md)
