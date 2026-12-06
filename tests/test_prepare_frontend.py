import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

REPO = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location('prepare_frontend', REPO / 'scripts/prepare_frontend.py')
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)


def checkout(root):
    settings = root / 'src/views/Settings.vue'
    settings.parent.mkdir(parents=True)
    settings.write_text('        <firmware-settings v-if="supportsFirmware" />\n'
                        "import FirmwareSettings from '@/components/settings/FirmwareSettings.vue'\n"
                        '    FirmwareSettings,\n  get supportsFirmware(): boolean {}\n')
    nav = root / 'src/components/layout/AppSettingsNav.vue'
    nav.parent.mkdir(parents=True)
    nav.write_text("      { name: this.$t('app.firmware.title'), hash: '#firmware', visible: this.supportsFirmware }\n"
                   '  get supportsFirmware(): boolean {}\n')
    return settings, nav


def test_pinned_fluidd_preparation_is_idempotent_and_keeps_native_panel(tmp_path):
    settings, nav = checkout(tmp_path)
    with patch.object(prepare.subprocess, 'run', return_value=SimpleNamespace(stdout=prepare.FLUIDD_COMMIT)):
        target = prepare.prepare_fluidd(tmp_path, REPO)
        before = settings.read_text(), nav.read_text()
        prepare.prepare_fluidd(tmp_path, REPO)
    assert before == (settings.read_text(), nav.read_text())
    assert settings.read_text().count('<firmware-settings v-if="supportsFirmware" />') == 1
    assert settings.read_text().count('<mcu-update-manager-settings ') == 1
    assert (target / 'McuUpdateManagerPanel.vue').read_bytes() == (REPO / 'frontend/McuUpdateManagerPanel.vue').read_bytes()
    assert 'Vue.$socket.emit(' in (target / 'McuFrontendMixin.ts').read_text()
    assert not list(target.glob('*.spec.ts'))


def test_wrong_upstream_revision_is_rejected_without_writing(tmp_path):
    settings, _ = checkout(tmp_path)
    original = settings.read_bytes()
    with patch.object(prepare.subprocess, 'run', return_value=SimpleNamespace(stdout='different-commit')):
        with pytest.raises(ValueError, match='required'):
            prepare.prepare_fluidd(tmp_path, REPO)
    assert settings.read_bytes() == original
    assert not (tmp_path / 'src/components/settings').exists()
