#!/usr/bin/env python3
"""Prepare a pinned Fluidd checkout using the shared MCU panel and host adapters."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess

FLUIDD_VERSION = '1.38.1'
FLUIDD_COMMIT = '8823798fbd0e8dda5e1353b6beabef6024940717'


def replace_once(text, old, new):
    if new in text:
        return text
    if text.count(old) != 1:
        raise ValueError('Upstream integration point does not match the supported Fluidd revision.')
    return text.replace(old, new, 1)


def prepare_fluidd(checkout: Path, repo: Path):
    checkout = checkout.resolve()
    head = subprocess.run(['git', '-C', str(checkout), 'rev-parse', 'HEAD'], check=True, capture_output=True, text=True).stdout.strip()
    if head != FLUIDD_COMMIT:
        raise ValueError(f'Fluidd {FLUIDD_VERSION} at {FLUIDD_COMMIT} is required; found {head}.')
    target = checkout / 'src/components/settings/mcu-update-manager'
    if target.is_symlink():
        raise ValueError('Refusing to overwrite an aliased integration directory.')
    target.mkdir(parents=True, exist_ok=True)
    for name in ('McuUpdateManagerPanel.vue', 'mcu-helpers.ts'):
        shutil.copy2(repo / 'frontend' / name, target / name)
    for file in (repo / 'frontend/fluidd').iterdir():
        if file.is_file() and file.suffix in {'.vue', '.ts', '.json'} and not file.name.endswith('.spec.ts'):
            shutil.copy2(file, target / file.name)
    settings = checkout / 'src/views/Settings.vue'
    text = settings.read_text(encoding='utf-8')
    text = replace_once(text, '        <firmware-settings v-if="supportsFirmware" />',
                        '        <firmware-settings v-if="supportsFirmware" />\n        <mcu-update-manager-settings v-if="supportsMcuUpdateManager" />')
    text = replace_once(text, "import FirmwareSettings from '@/components/settings/FirmwareSettings.vue'",
                        "import FirmwareSettings from '@/components/settings/FirmwareSettings.vue'\nimport McuUpdateManagerSettings from '@/components/settings/mcu-update-manager/McuUpdateManagerSettings.vue'")
    text = replace_once(text, '    FirmwareSettings,', '    FirmwareSettings,\n    McuUpdateManagerSettings,')
    getter = "  get supportsMcuUpdateManager(): boolean {\n    return this.$typedGetters['server/componentSupport']('mcu_update_manager')\n  }\n\n"
    text = replace_once(text, '  get supportsFirmware', getter + '  get supportsFirmware')
    settings.write_text(text, encoding='utf-8')
    navigation = checkout / 'src/components/layout/AppSettingsNav.vue'
    text = navigation.read_text(encoding='utf-8')
    anchor = "      { name: this.$t('app.firmware.title'), hash: '#firmware', visible: this.supportsFirmware }"
    text = replace_once(text, anchor, anchor + ",\n      { name: 'MCU Update Manager', hash: '#mcu-update-manager', visible: this.supportsMcuUpdateManager }")
    text = replace_once(text, '  get supportsFirmware', getter + '  get supportsFirmware')
    navigation.write_text(text, encoding='utf-8')
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fluidd', type=Path, required=True)
    parser.add_argument('--with-tests', action='store_true', help='Copy the adapter regression suite into the Fluidd checkout.')
    parser.add_argument('--legacy-embedded', action='store_true', help='Explicitly prepare the archived embedded panel, not the standalone application.')
    args = parser.parse_args()
    if not args.legacy_embedded:
        parser.error('Embedded frontend preparation is archived. Use the standalone installer, or explicitly pass --legacy-embedded for development.')
    target = prepare_fluidd(args.fluidd, Path(__file__).resolve().parents[1])
    if args.with_tests:
        tests = args.fluidd / 'tests/unit'
        tests.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(__file__).resolve().parents[1] / 'frontend/fluidd/McuFrontendMixin.spec.ts', tests / 'mcu-frontend.spec.ts')
    print(f'Fluidd {FLUIDD_VERSION} integration prepared in {target}. No printer files were changed.')


if __name__ == '__main__':
    main()
