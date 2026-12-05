# MCU Update Manager v0.1.0 - Beta

**Public beta for testing. Not a production-stable release.**
Supports Klipper and Kalico through a Mainsail panel, a Moonraker component
and the official Aldis agent. Back up your printer and verify exact board
settings before flashing. Do not install or update during a print.

![MCU Update Manager](https://raw.githubusercontent.com/locki-cz/mcu-update-manager/main/docs/project-banner.png)

## What is included
- Basic and Advanced views, live operation logs and confirmed hardware profiles.
- Discovery of additional USB/DFU and CAN devices, including active can1 interfaces.
- 181 catalog profiles, including distinct processor and transport variants.
- Custom hardware profiles with supported paired-pin choices.
- Guided Katapult installation and reconnection instructions.
- STM32 application installation through selected USB Katapult with MCU/offset checks.
- Cartographer vendor-firmware integration and conditional installation checks.
- Project-only uninstall preview: third-party tools and user data are preserved.

## Install
```bash
cd ~
git clone https://github.com/locki-cz/mcu-update-manager.git
cd mcu-update-manager
bash install.sh
```

Fresh installation requires standard paths and Mainsail 2.19.0. It checks Aldis,
installs it when absent using a verified official asset, configures permissions,
backs up the UI/configuration and verifies the API and agent. Existing custom
installations are preserved and may require reviewed migration.

## Updates and removal
Moonraker's MCU Manager entry updates the backend and hardware catalog from main.
The compiled Mainsail UI is a separate release asset; backend updates do not
rebuild it. Upstream Mainsail updates can replace this panel.

```bash
bash ~/mcu-update-manager/uninstall.sh            # preview
bash ~/mcu-update-manager/uninstall.sh --execute  # remove owned integration
```

See the README and docs/installation.md for the full scope and UI restoration.

## Beta limits
- A catalog entry does not guarantee automatic flashing or hardware testing.
- The new application continuation supports reviewed STM32 USB Katapult profiles.
  CAN Katapult and RP2040 continuation in Add device remain incomplete.
- A completed write is not proof of the final Klipper connection. Add the provided
  connection snippet to printer.cfg manually and verify the runtime state.
- The UI is compiled for Mainsail 2.19.0, not an official runtime plugin.
- Downgrades require explicit authorization; not every firmware is supported.
- Cartographer dependency checks do not silently migrate its plugin or flash it.

[Screenshots](https://github.com/locki-cz/mcu-update-manager/blob/main/docs/screenshots.md) |
[Hardware catalog](https://github.com/locki-cz/mcu-update-manager/blob/main/docs/hardware.md) |
[Contributing hardware](https://github.com/locki-cz/mcu-update-manager/blob/main/CONTRIBUTING.md)

Thank you to Mainsail, Moonraker, Klipper, Kalico, Aldis, Katapult, Cartographer,
Esoterical, Klipper-EZFlash and the hardware manufacturers and contributors.
Their work makes this project possible; see the README for sources and credits.
