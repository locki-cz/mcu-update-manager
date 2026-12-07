# Firmware workflows

## Architecture

```mermaid
flowchart TD
    UI[Mainsail / Fluidd panel] --> API[Moonraker component]
    API --> Agent[Aldis agent: supported running firmware]
    API --> Profiles[Confirmed hardware profile]
    Profiles --> Worker[Supervised operation worker]
    Worker --> Build[Klipper / Kalico / Katapult build]
    Build --> Tools[DFU or Katapult flashing]
    Tools --> Verify[Programming verification]
    Verify --> Config[User adds MCU connection to printer.cfg]
    Config --> Runtime[Klipper reconnects: runtime version and chip available]
```

The browser never directly accesses USB, CAN or system services. MCU Update
Manager does not modify Aldis or maintain a private firmware fork.

## Existing firmware

Update the host separately through Moonraker. Check devices, review host and
device versions, then update supported MCUs through Aldis. Older firmware that
does not expose its build configuration needs a user-confirmed hardware profile.
Update All does not automatically authorize downgrades.

## New board

Select the manufacturer, board revision and processor variant. A generic STM32
DFU identity does not identify a board. Review the build settings and board
documentation before confirming. Custom profiles use the supported hardware
choices rather than arbitrary pin combinations.

This is an intentional **human hardware-identification check**, not a claim that
discovery recognized the exact board. Confirm what is physically connected before
the first write: board/revision, MCU, clock, bootloader/application offset and
USB/CAN pins. A trustworthy source guide does not identify the user's hardware.
Once compatible running firmware exposes its build configuration, Aldis can use
that configuration for subsequent supported updates; do not approve a mismatched
initial profile just to get through the wizard.

After Katapult is written, the wizard shows reconnection instructions. Disconnect
power before moving jumpers; remove only a BOOT jumper installed for DFU. Do not
confuse it with a USB power or USB/CAN selection jumper. Boards using BOOTSEL
buttons do not require removing a boot jumper.

USB Katapult requires USB for the application write, even if the resulting
Klipper firmware is a USB-CAN bridge. A CAN Katapult build instead reconnects
through its configured CAN bus. Cancel between steps prevents further writes;
it does not undo a completed write. Do not disconnect during programming.

## Discovery and final connection

Opening Machine uses a fast configured-only view. A full Scan queries active
CAN interfaces, including can1, and exposes unconfigured Klipper/Kalico nodes.
The scan does not infer a board model from its UUID. Review and confirm the profile.

A second USB-CAN adapter can create a second CAN interface. Use the interface
actually reported by discovery, not an assumed can0. Add the connection block
to printer.cfg manually with a unique section name, restart Klipper while idle,
and verify the MCU's runtime state.

## Known limitations

- Supported discovery, build, flash and progress workflows run in the browser after
  installation. Installation, recovery and unsupported paths can still require SSH;
  physical BOOT/jumper/cable actions cannot be automated by the web UI.
- Mainsail/Fluidd integration uses compiled panels, not upstream runtime plugins.
- Moonraker updates the backend/catalog, not the compiled UI.
- Initial STM32 USB Katapult application continuation exists; CAN Katapult and
  RP2040 continuation in this wizard remain incomplete.
- A DFU leave error is accepted only after a complete download and detection of
  USB Katapult on the selected physical port. Otherwise reconnect and verify;
  do not immediately repeat a destructive DFU write.
- USB programming completion verifies the write, not the final CAN connection.
- Host versions, dependency versions and permissions must remain compatible.
