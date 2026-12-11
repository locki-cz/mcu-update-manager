# Boot Guidance Audit - 2026-12-11

- Checked all 181 catalog profiles and both instruction lists.
- 81 profiles contain local physical-entry steps. The other 100 do not have a
  complete local procedure; source links and the wizard's conditional fallback
  are not presented as revision-specific verified instructions.
- Replaced the unhelpful three-line STM32 entry text in 23 imported bridge
  profiles. They now mention BOOT/BOOT0 jumpers or BOOT buttons, safe power-off,
  the exact board guide and scanning again. They do not invent jumper locations
  or imply that every board uses the same boot control.
- Updated the generator so reimporting cannot restore that old text.
- Kept detailed EBB36 Gen2 USB/CAN selection, BOOT/RST and reconnection steps.
- Manta M8P V2.0 instructions now distinguish releasing BOOT from removing a
  jumper only if one was actually fitted. The manufacturer's page documents a
  BOOT button; do not universally require a jumper on this model.
- Removed the collapsed post-Katapult disclosure. Power-off, removal of any
  DFU BOOT jumper, button release and USB/CAN reconnection are visible before
  the write and again in the verified continuation step.
- Fixed the no-PyYAML fallback reader interpreting `0483:df11` inside a list
  sentence as a mapping. All catalog instruction items now load as text.

Sources remain linked from each board profile. Reference checks:
[Manta M8P V2.0 manufacturer guide](https://global.bttwiki.com/M8P-V2_0.html),
[Esoterical mainboard flashing guide](https://canbus.esoterical.online/mainboard_flashing).

This changes instructions and presentation only, not pin/offset settings,
automatic flash eligibility, confirmation requirements or hardware protections.
