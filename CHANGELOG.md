# Changelog

## v0.1.0 Beta - 2026-12-05

Fresh-install naming: mcu-update-manager in the panel, software updates, user
configuration paths and API namespace. The beta UI and backend must be installed
together; old test builds are not compatible with this namespace.

### Added
- Add device reconnection instructions with board-specific or transport-aware guidance.
- STM32 application installation through a selected existing USB Katapult device,
  with processor and application-offset checks.
- Single available wizard choices are selected automatically without bypassing confirmation.
- Project-only uninstall preview and apply commands; dependencies and user data remain.
- Workflow, installation and Moonraker-update documentation.

### Fixed
- Discover unconfigured Klipper/Kalico devices, not just CAN bootloaders.
- Scan additional active CAN interfaces and preserve their interface in connection snippets.
- Distinguish application USB-CAN bridge settings from USB Katapult settings.
- Handle a completed DFU download followed by a leave error only with USB-port verification.
- Track the wizard's actual DFU operation and allow cancelling setup between writes.

### Release Status
- These changes are under printer testing; this is not a stable-release declaration.
- CAN Katapult and RP2040 application continuation in Add device remain incomplete.
- Backend/catalog Moonraker updates and compiled Mainsail UI are separate deliveries.
