"""Validate persisted artifact paths and digests before any flash-side effects."""

from pathlib import Path
import hashlib
import json

from .path_safety import contained_path, device_directory


def artifact_path(path, device_root, artifact_root):
    for root in (artifact_root, device_root):
        try:
            return contained_path(root, path)
        except ValueError:
            continue
    raise ValueError('Artifact path escapes configured artifact/device directories.')


def validate_manifest(path, device_id, build_root, artifact_root, sources):
    root = device_directory(build_root, device_id)
    if not path:
        raise ValueError('A verified artifact manifest is required before flashing.')
    manifest_path = contained_path(root, path)
    manifest = json.loads(manifest_path.read_text())
    source = manifest.get('firmware_source', {}).get('path')
    if not source or Path(source).expanduser().resolve() not in {Path(value).expanduser().resolve() for value in sources}:
        raise ValueError('Artifact source is not one of the configured firmware repositories.')
    artifact = manifest.get('artifact', {})
    for file_key, hash_key in (('path', 'sha256'), ('elf_path', 'elf_sha256')):
        if not artifact.get(file_key) or not artifact.get(hash_key):
            raise ValueError('Artifact binary/ELF metadata is incomplete; rebuild the selected firmware.')
        file = artifact_path(Path(artifact[file_key]).expanduser(), root, artifact_root)
        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != artifact[hash_key]:
            raise ValueError('Artifact binary/ELF changed or is missing; rebuild before flashing.')
    if manifest.get('device', {}).get('id') != device_id or not manifest.get('profile', {}).get('digest'):
        raise ValueError('Artifact device/profile identity is incomplete or does not match.')
    return manifest
