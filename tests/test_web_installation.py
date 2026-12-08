import io
import hashlib
import runpy
import json
import configparser
from pathlib import Path
import zipfile
from functools import partial
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread

import pytest

from mcu_update_manager.web_installation import (
    BEGIN, END, ORIGIN, SNIPPET, URL, distribution_files, extract_official_ui,
    navigation, nginx_site, snippet, updater, verify_embedded_ownership, unit_dependency, project_alias,
)
from mcu_update_manager.web_server import PublicUIHandler, public_file


def test_navigation_is_idempotent_and_preserves_other_projects():
    other = {'title': 'Wobblescope', 'href': '/wobblescope/', 'position': 95}
    text = navigation(json.dumps([other]))
    assert navigation(text) == text
    entries = json.loads(text)
    assert entries[0] == other
    assert entries[1]['href'] == URL
    assert entries[1]['target'] == '_blank'
    assert 90 < entries[1]['position'] < other['position']
    assert entries[1]['icon'].startswith('M')
    assert json.loads(navigation(text, remove=True)) == [other]


@pytest.mark.parametrize('bad', ['{}', 'null', '[null]', '[1]', 'not json'])
def test_invalid_navigation_is_not_overwritten(bad):
    with pytest.raises(ValueError):
        navigation(bad)


def test_single_updater_covers_backend_catalogue_ui_and_services():
    text = '[server]\nhost: 0.0.0.0\n\n[update_manager aldis]\ntype: executable\nrepo: mjonuschat/aldis\n'
    result = updater(text, '/home/pi/mcu-update-manager')
    assert updater(result, '/home/pi/mcu-update-manager') == result
    assert result.count('[update_manager mcu-update-manager]') == 1
    assert '[update_manager mcu-update-manager-web]' not in result
    parsed = configparser.RawConfigParser()
    parsed.read_string(result)
    managed = parsed['update_manager mcu-update-manager']['managed_services'].split()
    assert managed == ['moonraker', 'mcu-update-manager']
    assert all(value in {'moonraker', 'klipper', 'mcu-update-manager'} for value in managed)
    assert '[update_manager aldis]' in result
    assert 'type: git_repo' in result


def test_systemd_relationships_are_idempotent_and_preserve_stop_safety():
    unit = '[Unit]\nDescription=Worker\n\n[Service]\nTimeoutStopSec=infinity\n\n[Install]\nWantedBy=multi-user.target\n'
    aliased = unit_dependency(unit, 'Install', 'Alias', 'mcu-update-manager.service')
    linked = unit_dependency(aliased, 'Unit', 'Wants', 'mcu-update-manager-web.service')
    assert unit_dependency(linked, 'Install', 'Alias', 'mcu-update-manager.service') == linked
    assert unit_dependency(linked, 'Unit', 'Wants', 'mcu-update-manager-web.service') == linked
    assert 'TimeoutStopSec=infinity' in linked
    assert 'WantedBy=multi-user.target' in linked


def test_systemd_reset_does_not_remove_required_dependency():
    unit = '[Unit]\nPartOf=mcu-update-manager-worker.service\nPartOf=\n[Service]\nType=simple\n'
    result = unit_dependency(unit, 'Unit', 'PartOf', 'mcu-update-manager-worker.service')
    assert result.index('PartOf=\n') < result.rindex('PartOf=mcu-update-manager-worker.service')


def test_alias_never_overwrites_an_unowned_service(tmp_path):
    alias = tmp_path / 'mcu-update-manager.service'
    assert not project_alias(alias, tmp_path / 'worker.service')
    alias.write_text('a different service')
    with pytest.raises(ValueError, match='another installation'):
        project_alias(alias, tmp_path / 'worker.service')


def test_owned_old_registrations_are_consolidated():
    text = f'[update_manager mcu_update_manager]\norigin: {ORIGIN}\npath: ~/mcu-update-manager\n\n'
    text += '[update_manager mcu-update-manager-web]\nrepo: locki-cz/mcu-update-manager\ntype: web\n'
    result = updater(text, '/home/pi/mcu-update-manager')
    assert '[update_manager mcu_update_manager]' not in result
    assert '[update_manager mcu-update-manager-web]' not in result
    assert result.count('[update_manager mcu-update-manager]') == 1


def test_foreign_updater_is_not_replaced():
    with pytest.raises(ValueError, match='origin'):
        updater('[update_manager mcu-update-manager]\norigin: https://example.org/other.git\n', '/home/pi/mcu-update-manager')


@pytest.mark.parametrize('closing', ['}', '  }'])
def test_nginx_merge_is_idempotent_and_preserves_quoted_braces(closing):
    original = 'upstream moonraker { server 127.0.0.1:7125; }\nserver {\n    # } ignored\n    set $x "{;}";\n    location / { try_files $uri /index.html; }\n' + closing + '\n'
    result = nginx_site(original)
    assert result.count(BEGIN) == 1
    assert f'include {SNIPPET};' in result
    assert nginx_site(result) == result
    assert nginx_site(result, remove=True) == original


@pytest.mark.parametrize('bad', ['server {}\nserver {}', 'server {', BEGIN, f'{END}\n{BEGIN}', 'http { server {} }'])
def test_ambiguous_nginx_is_rejected(bad):
    with pytest.raises(ValueError):
        nginx_site(bad)


def test_edited_owned_nginx_block_is_not_silently_removed():
    text = nginx_site('server {\n}\n').replace(f'include {SNIPPET};', 'include /etc/nginx/foreign.conf;')
    with pytest.raises(ValueError, match='edited'):
        nginx_site(text)


def test_static_route_uses_loopback_without_exposing_other_printer_files():
    result = snippet('/home/pi/mcu-update-manager/ui')
    assert 'location ^~ /server/mcu-update-manager/' in result
    assert 'proxy_pass http://127.0.0.1:7143/' in result
    assert 'alias /home/pi/' not in result


def test_public_server_only_reads_contained_non_hidden_files(tmp_path):
    (tmp_path / 'index.html').write_text('index')
    assert public_file(tmp_path, '/') == tmp_path / 'index.html'
    assert public_file(tmp_path, '/index.html?secret=ignored') == tmp_path / 'index.html'
    for path in ['/../secret', '/%2e%2e/secret', '/.git/config', '/a\\b', '/%00', '/assets/']:
        with pytest.raises(ValueError):
            public_file(tmp_path, path)


def test_static_symlink_is_rejected(tmp_path):
    if not hasattr(Path, 'symlink_to'):
        pytest.skip('symlinks unsupported')
    target = tmp_path / 'index.html'
    try:
        target.symlink_to(tmp_path / 'private')
    except OSError:
        pytest.skip('symlink permission unavailable')
    with pytest.raises(ValueError):
        public_file(tmp_path, '/index.html')


@pytest.mark.parametrize('bad', ['../private', '/absolute', 'x\\y', 'x:y'])
def test_upstream_zip_traversal_is_rejected(tmp_path, bad):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        archive.writestr('index.html', 'index')
        archive.writestr('assets/main.js', 'script')
        archive.writestr('x_y' if '\\' in bad else bad, 'bad')
    if '\\' in bad:
        data = io.BytesIO(data.getvalue().replace(b'x_y', bad.encode()))
    data.seek(0)
    with pytest.raises(ValueError, match='Unsafe'):
        extract_official_ui(data, tmp_path)


def test_official_restore_does_not_replace_private_frontend_config(tmp_path):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        archive.writestr('index.html', 'index')
        archive.writestr('assets/main.js', 'script')
        archive.writestr('config.json', 'overwrite')
    data.seek(0)
    (tmp_path / 'config.json').write_text('private')
    extract_official_ui(data, tmp_path)
    assert (tmp_path / 'config.json').read_text() == 'private'
    (tmp_path / 'config.json').unlink()
    assert len(distribution_files(tmp_path)) == 2


def test_embedded_customizations_are_not_silently_overwritten(tmp_path):
    root = tmp_path / 'mainsail'
    root.mkdir()
    (root / 'index.html').write_bytes(b'owned')
    receipt = tmp_path / 'receipt.json'
    receipt.write_text(json.dumps({'schema': 1, 'root': str(root.resolve()),
                                  'files': {'index.html': hashlib.sha256(b'owned').hexdigest()}}))
    verify_embedded_ownership(root, receipt)
    (root / 'index.html').write_bytes(b'other extension installed')
    with pytest.raises(ValueError, match='customizations'):
        verify_embedded_ownership(root, receipt)


def test_known_legacy_build_requires_all_file_hashes_not_just_the_index(tmp_path):
    root = tmp_path / 'mainsail'
    root.mkdir()
    (root / 'index.html').write_bytes(b'old index')
    (root / 'app.js').write_bytes(b'old app')
    known = tmp_path / 'known'
    known.mkdir()
    (known / 'mainsail-downgrade-safe-20261127.json').write_text(json.dumps({
        'schema': 1, 'frontend': 'mainsail', 'files': {
            'index.html': hashlib.sha256(b'old index').hexdigest(),
            'app.js': hashlib.sha256(b'old app').hexdigest()}}))
    missing = tmp_path / 'no-receipt.json'
    assert verify_embedded_ownership(root, missing, known).endswith('.json')
    (root / 'app.js').write_bytes(b'other compiled customization')
    with pytest.raises(ValueError):
        verify_embedded_ownership(root, missing, known)


def test_http_ui_is_read_only_without_listing_or_private_files(tmp_path):
    (tmp_path / 'index.html').write_bytes(b'<title>MCU Update Manager</title>')
    (tmp_path / 'assets').mkdir()
    (tmp_path / '.secret').write_text('private')
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(PublicUIHandler, directory=str(tmp_path)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = HTTPConnection(*server.server_address, timeout=5)
    try:
        connection.request('GET', '/')
        response = connection.getresponse()
        assert response.status == 200
        assert response.getheader('Cache-Control') == 'no-store'
        assert b'MCU Update Manager' in response.read()
        for path in ['/assets/', '/.secret', '/%2e%2e/private']:
            connection.request('GET', path)
            response = connection.getresponse()
            assert response.status == 404
            response.read()
        connection.request('POST', '/index.html', body='overwrite')
        response = connection.getresponse()
        assert response.status == 501
        response.read()
        assert b'overwrite' not in (tmp_path / 'index.html').read_bytes()
    finally:
        connection.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_installer_file_changes_roll_back_with_original_contents(tmp_path, monkeypatch):
    repo = Path(__file__).parents[1]
    monkeypatch.syspath_prepend(str(repo / 'scripts'))
    installer = runpy.run_path(str(repo / 'scripts/install-panel.py'))
    backup = tmp_path / 'backup'
    backup.mkdir()
    changes = installer['Changes'](backup)
    config = tmp_path / 'config.json'
    config.write_bytes(b'original private settings')
    created = tmp_path / 'new.json'
    changes.write(config, b'new content')
    changes.write(created, b'created')
    changes.remove(config)
    changes.rollback()
    assert config.read_bytes() == b'original private settings'
    assert not created.exists()


def test_embedded_detection_follows_lazy_routes_not_stale_assets(tmp_path, monkeypatch):
    repo = Path(__file__).parents[1]
    monkeypatch.syspath_prepend(str(repo / 'scripts'))
    installer = runpy.run_path(str(repo / 'scripts/install-panel.py'))
    (tmp_path / 'assets').mkdir()
    (tmp_path / 'index.html').write_text('<script type="module" src="/assets/index.js"></script>')
    main = tmp_path / 'assets/index.js'
    main.write_text('const Machine = () => import("./Machine.js")')
    (tmp_path / 'assets/Machine.js').write_text('const css = "mcu-update-manager-list"')
    assert installer['old_panel'](tmp_path)
    main.write_text('const app = "official upstream"')
    assert not installer['old_panel'](tmp_path)
