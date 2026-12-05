# Contributing hardware and fixes

## Request support
Open an issue with the manufacturer, exact board revision, MCU marking and
desired USB/CAN/USB-CAN bridge operation. Include direct official documentation
or Esoterical links, known-good menuconfig settings, jumper instructions and
whether you own the hardware for testing. Clearly identify unknown values.
Do not post credentials or private printer configuration.

## Add a board through a pull request
1. Fork the repository and create a topic branch.
2. Add one YAML file per variant under profiles/<role>/<vendor>/<board_revision>/.
3. Give it a unique, stable ID; do not rename existing IDs or saved assignments.
4. Record Klipper and Katapult settings separately: CPU, oscillator, offsets,
   paired pins, bitrate and transport. Similar boards are not proof of these values.
5. Link documentation for the exact revision. Describe DFU/BOOTSEL entry and
   post-Katapult power-off, BOOT jumper removal, interface selection and discovery.
6. Preserve incomplete flags where settings are not verified; do not enable flash
   actions merely to make the profile look complete.
7. Run tests and regenerate the public inventory:

```bash
python3 -m unittest discover -s tests
python3 tools/hardware_list.py
```

In the PR state which hardware was tested and what remains untested. Include
sanitized logs and the final detected firmware where available. Firmware writes
must never be run as unattended unit tests.

Keep changes scoped and preserve third-party integrations and user data.
Frontend tests require the matching Mainsail integration environment described
in frontend/README.md.
