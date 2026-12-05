MCU Update Manager hardware profiles
====================================

Profiles are grouped by device role:

- `mainboard/` - printer controller boards, including USB-CAN bridge boards.
- `toolhead/` - CAN or USB toolhead boards such as EBB, SB, SHT, H36.
- `cartographer/` - Cartographer probe firmware profiles, managed from the
  Cartographer firmware repository instead of Klipper/Kalico builds.
- `beacon/` - reserved for Beacon vendor-managed firmware profiles.

Each YAML file contains one profile. Within a role, files are organized by
vendor and board or revision, for example:

```text
mainboard/bigtreetech/manta_m8p_v20/
  esoterical_bigtreetech_manta_m8p_v20_usb_can_bridge.yaml
  esoterical_usb_mainboard_bigtreetech_manta_m8p_v20.yaml
toolhead/bigtreetech/ebb36_gen2/
  btt_ebb36_gen2_can.yaml
  btt_ebb36_gen2_usb.yaml
```

Some existing hardware is represented by both an incomplete catalog entry and
a more specific profile. These remain separate so existing profile IDs and
confirmed assignments do not change. Read the profile's `family` field as well
as its directory: existing accessory and MMU profiles remain under their
original role directories. Profiles are not interchangeable merely because
they share a directory.

Contributing a profile
----------------------

1. Add a separate `.yaml` file under the appropriate role, vendor, and board
   directory. Use a unique, stable `id`; do not rename IDs of existing profiles.
2. Include the precise board revision, supported transport and sources. Add
   physical bootloader-entry steps only when verified against the actual board.
3. Record Klipper and Katapult settings separately. Do not assume all boards
   have Katapult, or that USB, CAN and USB-CAN bridge variants are equivalent.
4. Keep incomplete or unverified entries marked as such; a listed profile does
   not imply that firmware can be built or flashed safely.
5. Run `python3 -m unittest discover -s tests -q` and describe the sources and
   hardware tests in the pull request.

Files produced by `tools/generate_esoterical_catalog.py` and
`tools/generate_profiles_from_extracted.py` are previews under
`generated/profile-previews/`. Review and merge the relevant information into
individual profiles; do not copy the aggregate catalogs into `profiles/`, as
that would duplicate IDs.

Profiles previously stored together have been split into separate files.
Their contents and IDs are unchanged, but the profile file digest changes for
those entries. Existing built artifacts bound to an old shared-file digest must
be rebuilt before flashing; this is an intentional safety check.

Profile sections
----------------

- `match` identifies an already configured MCU from Klipper runtime, transport,
  MCU section name, and optional printer.cfg pin fingerprints.
- `build` describes the Klipper/Kalico firmware menuconfig target.
- `bootloader` describes the Katapult target to build before initial flashing.
- `initial_flash` describes first-time bootloader installation, normally DFU for
  STM32 boards or BOOTSEL for RP2040 boards.
- `update` describes the regular update path after Katapult or a vendor
  bootloader is already installed.
- `flash` is the current action selector used by the backend.

The loader reads YAML files recursively, so keeping profiles in these
subdirectories does not change existing profile IDs or saved confirmations.
