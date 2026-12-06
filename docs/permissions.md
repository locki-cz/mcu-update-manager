# Permissions

Firmware operations run as the Moonraker user, not as root.
USB DFU and RP2040 BOOTSEL access must be provided by the official Aldis udev
rules and the user's device permissions. The manager does not run a compiled
RP2040 flashing utility with sudo. Missing USB access must be fixed before retrying.

The normal runtime service operations are limited to:

```text
sudo -n systemctl stop klipper
sudo -n systemctl start klipper
```

Use the official Aldis setup policy for Klipper service access. Do not grant
`NOPASSWD: ALL`, unrestricted Python, shells, Make, or a user-writable flasher.
The current beta assumes one Klipper service and the local Moonraker instance;
multi-instance isolation is still under audit and is not supported. The manager
verifies the configured source/configuration and the Klipper service MainPID
against Moonraker before approving firmware changes.

Installation requires interactive administrator permission to install service
definitions and refresh udev rules. Privileged Aldis setup uses a pinned official
archive, copied into a private root-owned directory and verified there before
execution. An existing `~/aldis/aldis` is never executed as root by this installer.
The persistent agent service executes that user binary only as the printer user.

Firmware changes remain unavailable when required permissions or device identity
cannot be established. Do not work around a blocked preflight with broader sudo
rules. Installer rollback still requires system-level failure-injection tests.

## Operation Worker

`mcu-update-manager-worker.service` runs as the printer user in a separate
systemd service. Moonraker only queues confirmed operations and reads their
journal; restarting Moonraker does not cancel the worker's child flasher.
The worker's `KillMode=mixed` and infinite stop timeout let an in-flight
operation finish on a normal stop/restart. Force-killing the worker or removing
power is not safe during a write. After an unexpected executor failure, inspect
the physical device and acknowledge recovery in the GUI. The old job is cancelled,
never replayed automatically; retrying requires a new confirmed plan.
