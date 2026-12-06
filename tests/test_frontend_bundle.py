import importlib.util
import io
import json
from pathlib import Path
import tarfile

import pytest

spec = importlib.util.spec_from_file_location('frontend_bundle', Path(__file__).parents[1] / 'scripts/frontend_bundle.py')
bundle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bundle)


def test_fluidd_bundle_identity_and_no_user_config(tmp_path):
    dist = tmp_path / 'dist'
    (dist / 'assets').mkdir(parents=True)
    (dist / 'index.html').write_text('index')
    (dist / 'assets/app.js').write_text('app')
    (dist / 'config.json').write_text('private printer settings')
    output = tmp_path / 'ui.tar.gz'
    bundle.package(dist, output, 'fluidd')
    bundle.verify(output, 'fluidd', 'v1.38.1')
    with tarfile.open(output) as source:
        assert not any(m.name.endswith('config.json') for m in source.getmembers())
        for member in source.getmembers():
            assert member.mode == (0o755 if member.isdir() else 0o644)
        assert any(m.isdir() and m.name.endswith('assets') for m in source.getmembers())
    with pytest.raises(ValueError, match='does not match'):
        bundle.verify(output, 'mainsail', 'v2.19.0')
    with pytest.raises(ValueError, match='does not match'):
        bundle.verify(output, 'fluidd', 'v1.38.2')


@pytest.mark.parametrize('bad_name,kind', [('..\\escape', 'file'), ('../escape', 'file'), ('/escape', 'file'),
                                        ('assets/link', 'link'), ('config.json', 'file')])
def test_unsafe_bundle_is_rejected(tmp_path, bad_name, kind):
    output = tmp_path / 'bad.tar.gz'
    with tarfile.open(output, 'w:gz') as archive:
        item = tarfile.TarInfo(bad_name)
        if kind == 'link':
            item.type = tarfile.SYMTYPE
            item.linkname = 'outside'
        archive.addfile(item, io.BytesIO())
    with pytest.raises(ValueError, match='Unsafe'):
        bundle.verify(output, 'fluidd', 'v1.38.1')
