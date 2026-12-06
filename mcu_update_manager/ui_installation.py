"""Owned-file receipts and reversible restoration of the pre-install Mainsail UI."""

from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import tarfile
import tempfile

from .io_utils import atomic_write_json
from .path_safety import contained_path


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def relative_name(name):
    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts or '..' in path.parts or '\\' in name:
        raise ValueError('Unsafe UI archive path.')
    return path


def make_ui_readable(root, names):
    """Publish only owned static UI files; never widen config or parent permissions."""
    root = Path(root).resolve()
    targets = []
    directories = {root}
    for name in names:
        relative = relative_name(name)
        if relative.name == 'config.json':
            raise ValueError('The UI distribution must not own config.json.')
        target = contained_path(root, root / str(relative))
        if not target.is_file():
            raise ValueError('An installed UI file is missing.')
        targets.append(target)
        for parent in target.parents:
            if parent == root:
                break
            directories.add(parent)
    for directory in directories:
        directory.chmod(0o755)
    for target in targets:
        target.chmod(0o644)


def record_ui_installation(root, backup, distribution, receipt):
    root = Path(root)
    files = {}
    with tarfile.open(distribution, 'r:gz') as archive:
        for member in archive.getmembers():
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError('UI distribution contains non-regular files.')
            relative = relative_name(member.name)
            if relative.as_posix() == 'config.json':
                raise ValueError('The UI distribution must not own config.json.')
            target = contained_path(root, root / str(relative))
            files[str(relative)] = sha256(target)
    if 'index.html' not in files:
        raise ValueError('UI distribution has no index.html.')
    make_ui_readable(root, files)
    atomic_write_json(receipt, {'schema': 1, 'root': str(root.resolve()), 'archive_root': root.name,
                               'backup': str(Path(backup).resolve()), 'backup_sha256': sha256(backup),
                               'files': files})


def prepare_ui_restore(receipt, root, backup_root):
    root = Path(root).expanduser().resolve()
    data = json.loads(Path(receipt).read_text())
    if data.get('schema') != 1 or data.get('root') != str(root):
        raise ValueError('UI installation receipt belongs to a different directory.')
    files = data.get('files')
    if not isinstance(files, dict) or not files or len(files) > 10000 or 'index.html' not in files:
        raise ValueError('Invalid owned-file UI receipt.')
    for relative, digest in files.items():
        target = contained_path(root, root / str(relative_name(relative)))
        if not target.is_file() or sha256(target) != digest:
            raise ValueError('Installed UI files changed after installation; refusing to overwrite newer/user changes.')
    backup = contained_path(backup_root, data.get('backup', ''))
    if not data.get('backup_sha256') or sha256(backup) != data['backup_sha256']:
        raise ValueError('UI backup changed or is missing.')
    replacements = {}
    modes = {}
    total = 0
    with tarfile.open(backup, 'r:gz') as archive:
        for member in archive.getmembers():
            parts = relative_name(member.name).parts
            if parts[0] != data.get('archive_root'):
                raise ValueError('UI backup has an unexpected root directory.')
            if len(parts) == 1 or member.isdir():
                continue
            relative = PurePosixPath(*parts[1:]).as_posix()
            if relative == 'config.json':
                continue
            if not member.isfile() or member.size > 32 * 1024 * 1024:
                raise ValueError('UI backup contains an unsupported file.')
            total += member.size
            if total > 128 * 1024 * 1024:
                raise ValueError('UI backup exceeds the restoration size limit.')
            target = contained_path(root, root / relative)
            if target in replacements:
                raise ValueError('UI backup contains duplicate file paths.')
            replacements[target] = archive.extractfile(member).read()
            modes[target] = member.mode & 0o777
    if root / 'index.html' not in replacements:
        raise ValueError('UI backup has no index.html.')
    for relative in files:
        target = contained_path(root, root / relative)
        replacements.setdefault(target, None)
    before = {path: path.read_bytes() if path.is_file() else None for path in replacements}
    before_modes = {path: path.stat().st_mode & 0o777 for path in replacements if path.is_file()}
    return {'replacements': replacements, 'before': before, 'modes': modes, 'before_modes': before_modes}


def write_files(files, modes=None):
    for target, content in files.items():
        if content is None:
            target.unlink(missing_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(dir=target.parent, prefix='.mcu-ui-')
        temporary = Path(name)
        try:
            with os.fdopen(fd, 'wb') as output:
                output.write(content)
                output.flush()
                os.fsync(output.fileno())
            temporary.chmod((modes or {}).get(target, 0o644))
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)


def restore_ui(plan):
    try:
        write_files(plan['replacements'], plan['modes'])
    except Exception:
        write_files(plan['before'], plan['before_modes'])
        raise
