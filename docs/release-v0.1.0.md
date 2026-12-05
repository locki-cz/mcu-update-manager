# mcu-update-manager - Beta

**Public beta for Klipper and Kalico. Test while idle, back up first and verify
the board settings before flashing.**

![mcu-update-manager](https://raw.githubusercontent.com/locki-cz/mcu-update-manager/main/docs/project-banner.png)

**Aldis** builds and flashes updates for supported running MCUs using their
embedded build configuration and manages the Klipper service during updates.

**mcu-update-manager** adds the Mainsail GUI, discovery, custom profiles and a
guided initial setup for supported DFU/BOOTSEL and Katapult devices.

## Quick start

```bash
cd ~ && git clone https://github.com/locki-cz/mcu-update-manager.git && bash ./mcu-update-manager/install.sh
```

Requires **Mainsail 2.19.0**, Python 3.11+ and standard paths. Installation creates
backups, checks dependencies and registers backend/catalog Moonraker updates.
The compiled UI is updated separately; installation does not flash boards.

**Hardware profiles:** intended to work with their specified board variants,
with many settings sourced from manufacturers, Esoterical and EZFlash references.
The final confirmation is a sanity check of the revision, MCU, clock, offsets
and pins, and shows what will actually be flashed. More checks may be automated
as the beta matures; missing settings or unfinished workflows remain blocked.
[Current workflow coverage](https://github.com/locki-cz/mcu-update-manager/blob/main/docs/workflow.md#known-limitations).

[Installation / removal](https://github.com/locki-cz/mcu-update-manager/blob/main/docs/installation.md) |
[Hardware](https://github.com/locki-cz/mcu-update-manager/blob/main/docs/hardware.md) |
[Screenshots](https://github.com/locki-cz/mcu-update-manager/blob/main/docs/screenshots.md) |
[Contribute](https://github.com/locki-cz/mcu-update-manager/blob/main/CONTRIBUTING.md) |
[Credits](https://github.com/locki-cz/mcu-update-manager/blob/main/docs/credits.md)
