# Cartographer Hardware Revisions

Hardware settings requires the physical revision, independently of firmware version
and USB/CAN transport. Confirmation is saved against the exact discovered identity;
existing generic confirmations need a one-time revision review. No revision is
inferred from a configured accelerometer, a generic STM32 USB name or firmware 6.x.

| Hardware | Official firmware family | Accelerometer / limitation |
| --- | --- | --- |
| V2 | v3 (`v2-v3` directory) | Keep its original USB/CAN hardware protocol |
| V3 | v3 (`v2-v3` directory) | ADXL345 in the current setup guide; legacy variants exist |
| V4 / V4.0 | v4 | ADXL345 |
| V4.1 | v4 | ADXL345 |
| V4.2 | v4 | LIS2DW; firmware 6.3.0 minimum |
| V1 / RP2040 | Legacy archive | Not supported by this updater |

The firmware dropdown comes from the official `firmware_list.csv`. V4.1 and V4.2
are physical revisions, not separate catalog families. V4.2 incompatible versions
are filtered and rejected again by the backend, including DFU writes. Firmware and
configured accelerometer are displayed separately from the manually confirmed model.
The tool does not rewrite the probe or accelerometer configuration.

## Upstream Review

Reviewed `fw_update.sh` and `web_flasher.py`: both select by firmware family,
protocol, bitrate, Full/Lite variant and CSV version. The web flasher also handles
generic Klipper USB naming used by firmware 6.3.0 and requires human probe identity
confirmation. A generic STM32G431 name alone must never identify a Cartographer.
Their V3/V4 detection is not proof of a physical V4 subrevision.

We reuse the official catalog, not execute these update scripts. Their optional
report upload and automatic plugin installation are not part of this change.
Cartographer retains its own update workflow and stays outside Update All MCU.

Sources:
- [Official firmware catalog and update scripts](https://github.com/Cartographer3D/cartographer_firmware)
- [Identify probe hardware](https://docs.cartographer3d.com/cartographer-probe/which-version/)
- [Accelerometer configuration and V4.2 minimum firmware](https://docs.cartographer3d.com/cartographer-probe/installation-and-setup/software-configuration/klipper-setup/)
- [Legacy firmware and V2 hardware limitations](https://docs.cartographer3d.com/original-plugin/firmware-archive/manual-methods/firmware-update/)
