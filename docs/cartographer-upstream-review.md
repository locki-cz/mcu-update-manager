# Cartographer Upstream Review

Checked 2026-12-08 against Cartographer3D/cartographer_firmware `4678981`.

## Changes

- [6.3.0 / LIS2DW support](https://github.com/Cartographer3D/cartographer_firmware/commit/38830da65feb3b96f8a49bea0b7010a19f644680) adds V4 USB/CAN 1M Full/Lite application images to the CSV catalogue.
- [SimpleAF support](https://github.com/Cartographer3D/cartographer_firmware/commit/82ce5e5) adds Buildroot paths/environment handling to `fw_update.sh`; USB firmware filtering follows the Full/Lite preference.
- [v4_switch.sh update](https://github.com/Cartographer3D/cartographer_firmware/commit/82cfb860d2bfc81c2b2c103c26253516a6398b16) changes its hard-coded application from 6.0.0 to 6.2.0. It does not automatically select 6.3.0. MCU Manager continues selecting files through `firmware_list.csv` and checks `min_plugin_version`.
- The new 6.3.0 CSV entries have a stale 6.2.0 `filename` field, but their `filepath` points to 6.3.0 images. MCU Manager uses the contained `filepath`, not that filename label, when selecting an image.

## Hardware Display

[Official configuration instructions](https://docs.cartographer3d.com/cartographer-probe/installation-and-setup/software-configuration/klipper-setup/) distinguish V4.0/V4.1 ADXL345 from V4.2 LIS2DW; V4.2 requires firmware 6.3.0. Older V3 probes also exist with different accelerometers. Generation alone is not a sensor identification.

- Probe generation and an explicitly reported subrevision come from the firmware identity. Firmware 6.3.0 alone does not establish hardware V4.2.
- The accelerometer display reads active `[adxl345]` / `[lis2dw]` sections, including included files, only when `cs_pin` or `i2c_mcu` points to that probe MCU. It does not identify an EBB accelerometer as part of the probe.
- This is labelled **Accelerometer (config)**, not physical verification. Missing or conflicting configuration is reported instead of guessed. Compiled support for both sensor drivers does not prove which sensor is fitted.
- This metadata does not change board profiles, pins, firmware selection or flash-safety requirements. DFU images are only offered when present in the official catalogue; the new application images do not imply that combined DFU images of the same version exist.
