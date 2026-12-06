#!/usr/bin/env python3
"""Package and check explicitly identified frontend beta distributions."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile

VERSIONS = {'fluidd': 'v1.38.1', 'mainsail': 'v2.19.0'}
MANIFEST = 'mcu-frontend.json'


def verify(archive, frontend, version):
    with tarfile.open(archive, 'r:gz') as source:
        names = set()
        total = 0
        for member in source.getmembers():
            path = PurePosixPath(member.name)
            name = str(path)
            if (path.is_absolute() or '..' in path.parts or '\\' in member.name
                    or ':' in member.name or not (member.isfile() or member.isdir())
                    or path.name == 'config.json' or name in names):
                raise ValueError(f'Unsafe frontend archive member: {member.name}')
            names.add(name)
            total += member.size
            if total > 128 * 1024 * 1024:
                raise ValueError('Frontend bundle exceeds the size limit.')
        if 'index.html' not in names or not any(name.startswith('assets/') for name in names):
            raise ValueError('Frontend bundle is incomplete.')
        item = next((m for m in source.getmembers() if str(PurePosixPath(m.name)) == MANIFEST), None)
        if item is None or not item.isfile() or item.size > 4096:
            raise ValueError('Frontend bundle manifest is missing or invalid.')
        metadata = json.load(source.extractfile(item))
        if metadata != {'frontend': frontend, 'version': version, 'api_version': 2}:
            raise ValueError('Frontend bundle does not match the selected UI or backend protocol.')


def package(dist, output, frontend):
    if not (dist / 'index.html').is_file() or not (dist / 'assets').is_dir():
        raise ValueError('Build the production frontend first.')
    files = sorted(dist.rglob('*'))
    def public_static_mode(member):
        member.mode = 0o755 if member.isdir() else 0o644
        member.uid = member.gid = 0
        member.uname = member.gname = ''
        return member
    with tarfile.open(output, 'w:gz') as archive:
        for file in files:
            if file.is_symlink():
                raise ValueError('Symlinks are not allowed in a frontend build.')
            if file.is_dir():
                archive.add(file, arcname='./' + file.relative_to(dist).as_posix(), recursive=False, filter=public_static_mode)
            if file.is_file() and file.name not in {'config.json', MANIFEST}:
                archive.add(file, arcname='./' + file.relative_to(dist).as_posix(), recursive=False, filter=public_static_mode)
        data = json.dumps({'frontend': frontend, 'version': VERSIONS[frontend], 'api_version': 2}).encode()
        member = tarfile.TarInfo('./' + MANIFEST)
        member.size, member.mode = len(data), 0o644
        archive.addfile(member, io.BytesIO(data))
    verify(output, frontend, VERSIONS[frontend])
    print(hashlib.sha256(output.read_bytes()).hexdigest(), output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['package', 'verify'])
    parser.add_argument('path', type=Path)
    parser.add_argument('--frontend', required=True, choices=VERSIONS)
    parser.add_argument('--version')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.action == 'package':
        if args.output is None:
            parser.error('--output is required when packaging')
        package(args.path, args.output, args.frontend)
    else:
        verify(args.path, args.frontend, args.version or VERSIONS[args.frontend])
        print('Frontend bundle identity and protocol: OK')


if __name__ == '__main__':
    main()
