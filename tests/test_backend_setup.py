from pathlib import Path
import runpy

import pytest


@pytest.fixture
def backend(monkeypatch):
    repo = Path(__file__).parents[1]
    monkeypatch.syspath_prepend(str(repo / 'scripts'))
    return runpy.run_path(str(repo / 'scripts/ensure-backend.py'))


def test_loader_comparison_accepts_old_docstring_but_not_other_code(backend):
    original = '"""old name"""\nfrom pathlib import Path\nrepo = Path.home() / "mcu-update-manager"\n'
    renamed = original.replace('old name', 'new name')
    assert backend['same_loader'](original, renamed)
    assert not backend['same_loader'](original + '\nprint("other")\n', renamed)


def test_old_disabled_missing_include_is_not_reactivated(backend):
    original = '# TEMP MCU RECOVERY: [include /home/pi/mcu-update-manager/mcu_update_manager.cfg]\n'
    path = '/home/pi/printer_data/config/mcu-update-manager/mcu-update-manager.cfg'
    result = backend['attach_include'](original, path)
    assert result.startswith(original)
    assert result.count('[include ' + path + ']') == 1
    assert backend['attach_include'](result, path) == result


def test_existing_user_configuration_wins_over_catalogue_defaults(tmp_path, backend):
    home = tmp_path / 'home'
    repo = home / 'mcu-update-manager'
    repo.mkdir(parents=True)
    default = f'[mcu_update_manager]\nrepo_path: {repo}\ncan_bitrate: 1000000\n'
    (repo / 'mcu-update-manager.cfg').write_text(default)
    custom = home / 'printer_data/config/mcu-update-manager/mcu-update-manager.cfg'
    custom.parent.mkdir(parents=True)
    custom.write_text(default.replace('1000000', '500000'))
    source, text = backend['select_config'](home, repo)
    assert source == custom
    assert '500000' in text


def test_foreign_configuration_is_not_silently_ignored(tmp_path, backend):
    repo = tmp_path / 'mcu-update-manager'
    repo.mkdir()
    (repo / 'mcu-update-manager.cfg').write_text('[mcu_update_manager]\nrepo_path: /some/other/checkout\n')
    with pytest.raises(ValueError):
        backend['select_config'](tmp_path, repo)
