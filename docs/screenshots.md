# Interface tour

## Routed Redesign (Unreleased)

Add Device now uses normal pages and reversible stages. These captures use local
read-only demo fixtures, not a live printer and not evidence of firmware success.
The fourth stage shows both application and Katapult parameters before the human
hardware check. Actual programming is tracked separately in Activity.

![Routed setup review on desktop](redesign-setup-desktop.png)

![Routed setup review on a narrow phone](redesign-setup-mobile.png)

## Earlier Standalone v0.2.0 Beta

These captures show the actual compiled application in **read-only demo mode**.
Devices and historical events are illustrative, not evidence of live flashing.
The app has its own Devices, Klipper / Kalico, History, Hardware profiles and Settings views.
Its Mainsail sidebar link is installed separately from the Machine page.

![Standalone device inventory and hardware inspector](standalone-devices.png)

![Standalone operation history](standalone-history.png)

## Klipper / Kalico Versions

Recent commits, releases and branches have separate lists. Select a revision to
see its full subject and the commits added/removed against the current checkout.
The actual host change still requires explicit confirmation and an idle printer.

![Host revision selection and change comparison in read-only demo mode](standalone-klipper.png)

## Archived Embedded Panel

The remaining images are older real screenshots from a test printer. Firmware versions,
available actions and detected hardware vary by installation. Ouroboros was
disconnected when these screenshots were taken.

## Basic view

The default Machine panel shows each configured MCU, its hardware profile and
update status. Update All is enabled only when eligible updates are available.
Opening Machine loads configured devices; use Scan to discover new hardware.

![Basic mcu-update-manager panel](mcu-update-manager.png)

## Advanced view

Advanced mode exposes board confirmations, connection identities, firmware
selection, Add device and custom hardware profiles. A confirmed profile is a
user-reviewed hardware choice, not automatic identification by DFU.

![Advanced mcu-update-manager panel](advanced-panel.png)

## Add device and initial flashing

Choose the exact manufacturer, board and revision. Follow the board instructions
and linked documentation, scan for the bootloader, then review the configuration.
Only a single available choice is selected automatically; flashing still requires
explicit confirmation.

The screenshot shows an Octopus STM32F446 profile and the Katapult installation
stage. The Klipper / Kalico settings apply to the following application step;
they are not flashed by the Katapult-only operation. No DFU device is selected
in this example.

![Add device wizard with DFU instructions and separate Katapult and Klipper settings](add-device-wizard.png)

After programming Katapult, disconnect power before moving jumpers. Remove a
BOOT jumper fitted specifically for DFU, or release a BOOTSEL button. Reconnect
through the interface selected for Katapult. In particular, USB Katapult uses
USB for the next write even when the final application is a USB-CAN bridge.

The STM32 USB Katapult continuation offers application installation after a new
scan and explicit serial-device selection. Cancel between stages prevents another
write. CAN Katapult and RP2040 continuation in this wizard remain incomplete;
see [workflow limits](workflow.md#known-limitations).

## Cartographer

The expanded Cartographer view provides vendor firmware selection, supported
protocol-switch actions and a copyable printer.cfg connection snippet. The
firmware is supplied by Cartographer, not compiled as a generic Klipper profile.
Review the model and firmware compatibility before using these actions.

![Cartographer firmware actions and CAN printer.cfg entry](cartographer-panel.png)

See [installation and updates](installation.md) and
[the firmware workflow](workflow.md) for setup and safety checks.
