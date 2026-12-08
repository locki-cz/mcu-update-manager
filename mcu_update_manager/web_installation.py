"""Pure, reviewed transformations for the independent web panel installation."""
from __future__ import annotations

import json
import hashlib
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile

from .path_safety import contained_path

URL = '/server/mcu-update-manager/'
ORIGIN = 'https://github.com/locki-cz/mcu-update-manager.git'
SNIPPET = '/etc/nginx/snippets/mcu-update-manager.conf'
BEGIN = '# mcu-update-manager standalone begin'
END = '# mcu-update-manager standalone end'
# Material Design Icons mdiChip, matching the outline MCU symbol.
ICON = 'M6,4H8V2H10V4H14V2H16V4H18A2,2 0 0,1 20,6V8H22V10H20V14H22V16H20V18A2,2 0 0,1 18,20H16V22H14V20H10V22H8V20H6A2,2 0 0,1 4,18V16H2V14H4V10H2V8H4V6A2,2 0 0,1 6,4M6,6V18H18V6H6M8,8H16V16H8V8Z'


def navigation(text, remove=False):
    entries = json.loads(text) if text.strip() else []
    if not isinstance(entries, list) or any(not isinstance(item, dict) for item in entries):
        raise ValueError('navi.json must contain a list of navigation objects.')
    result = [item for item in entries if item.get('href') != URL]
    if not remove:
        result.append({'title': 'MCU Update Manager', 'href': URL, 'target': '_blank',
                       'position': 94, 'icon': ICON})
    return json.dumps(result, indent=2, ensure_ascii=False) + '\n'


def updater(text, repo):
    """Keep a single project updater. Static UI files live in this same checkout."""
    repo = str(repo)
    if not re.fullmatch(r'/[A-Za-z0-9_./-]+', repo):
        raise ValueError('Unsupported checkout path.')
    sections = re.split(r'(?m)(?=^[ \t]*\[)', text)
    kept = []
    for section in sections:
        header = section.splitlines()[0].strip().lower() if section.splitlines() else ''
        if header in {'[update_manager mcu-update-manager]', '[update_manager mcu_update_manager]'}:
            if not re.search(r'^origin:\s*' + re.escape(ORIGIN) + r'\s*$', section, re.M):
                raise ValueError('Existing project updater has an unknown origin.')
        elif header == '[update_manager mcu-update-manager-web]':
            if not re.search(r'^repo:\s*locki-cz/mcu-update-manager\s*$', section, re.M):
                raise ValueError('Existing web updater is not owned by this project.')
        else:
            kept.append(section)
    return ''.join(kept).rstrip() + ('\n\n[update_manager mcu-update-manager]\n'
        'type: git_repo\nchannel: dev\npath: ' + repo + '\norigin: ' + ORIGIN + '\n'
        'primary_branch: main\nmanaged_services:\n  moonraker\n  mcu-update-manager\n')


def unit_dependency(text, section, key, value):
    """Append one systemd relationship without rewriting unrelated directives."""
    pattern = re.compile(r'(?ms)^\[' + re.escape(section) + r'\]\n(.*?)(?=^\[|\Z)')
    matches = list(pattern.finditer(text))
    if len(matches) != 1:
        raise ValueError(f'Expected exactly one [{section}] section in the owned unit.')
    match = matches[0]
    body = match.group(1)
    active = set()
    for line in body.splitlines():
        if line.startswith(key + '='):
            items = line.split('=', 1)[1].split()
            if not items:
                active.clear()
            else:
                active.update(items)
    if value in active:
        return text
    updated = body.rstrip() + f'\n{key}={value}\n\n'
    return text[:match.start(1)] + updated + text[match.end(1):]


def project_alias(path, worker):
    """The updater's allowed project name must alias only our owned worker."""
    path = Path(path)
    if not path.exists() and not path.is_symlink():
        return False
    if not path.is_symlink() or path.resolve() != Path(worker).resolve():
        raise ValueError('mcu-update-manager.service is already owned by another installation.')
    return True


def _tokens(text):
    """Read nginx structure without interpreting braces inside comments/quotes."""
    index = 0
    while index < len(text):
        char = text[index]
        if char.isspace():
            index += 1
        elif char == '#':
            end = text.find('\n', index)
            index = len(text) if end < 0 else end + 1
        elif char in "\"'":
            quote = char
            start = index
            index += 1
            while index < len(text) and text[index] != quote:
                index += 2 if text[index] == '\\' else 1
            if index >= len(text):
                raise ValueError('Unterminated nginx string.')
            index += 1
            yield None, start
        elif char in '{};':
            yield char, index
            index += 1
        else:
            match = re.match(r'[^\s{};\"\'#]+', text[index:])
            if not match:
                raise ValueError('Unsupported nginx syntax.')
            yield match[0], index
            index += len(match[0])


def nginx_site(text, remove=False):
    if text.count(BEGIN) != text.count(END) or text.count(BEGIN) > 1:
        raise ValueError('Incomplete or duplicate nginx ownership markers.')
    if BEGIN in text:
        start, end = text.index(BEGIN), text.index(END)
        if end < start:
            raise ValueError('Invalid nginx ownership marker order.')
        line_start = text.rfind('\n', 0, start) + 1
        line_end = text.find('\n', end)
        line_end = len(text) if line_end < 0 else line_end + 1
        owned = text[line_start:line_end]
        expected = f'    {BEGIN}\n    include {SNIPPET};\n    {END}\n'
        if owned != expected:
            raise ValueError('The owned nginx block was edited; review it manually.')
        text = text[:line_start] + text[line_end:]
    if remove:
        return text
    if URL in text or SNIPPET in text:
        raise ValueError('A conflicting unmarked MCU panel location exists.')
    tokens = list(_tokens(text))
    depth = 0
    servers = []
    server_depth = None
    for index, (token, offset) in enumerate(tokens):
        if token == '{':
            if index and tokens[index - 1][0] == 'server':
                if depth != 0:
                    raise ValueError('Expected a standalone nginx site, not a nested server block.')
                server_depth = depth
            depth += 1
        elif token == '}':
            depth -= 1
            if depth < 0:
                raise ValueError('Unbalanced nginx braces.')
            if server_depth == depth:
                servers.append(offset)
                server_depth = None
    if depth or len(servers) != 1:
        raise ValueError('Exactly one nginx server block per site is supported; specify a reviewed site.')
    offset = servers[0]
    line_start = text.rfind('\n', 0, offset) + 1
    if not text[line_start:offset].strip():
        offset = line_start
    return text[:offset] + f'    {BEGIN}\n    include {SNIPPET};\n    {END}\n' + text[offset:]


def snippet(root):
    if not re.fullmatch(r'/[A-Za-z0-9_./-]+', str(root)):
        raise ValueError('Unsupported static root path.')
    return (f'# Managed by mcu-update-manager standalone\n# Static root: {root}\n'
            f'location = {URL[:-1]} {{\n    absolute_redirect off;\n    return 301 {URL};\n}}\n'
            f'location ^~ {URL} {{\n    proxy_pass http://127.0.0.1:7143/;\n'
            '    proxy_set_header Host $host;\n    proxy_hide_header Cache-Control;\n'
            '    add_header Cache-Control "no-cache" always;\n}\n')


def distribution_files(root):
    root = Path(root)
    if root.is_symlink() or not (root / 'index.html').is_file():
        raise ValueError('Built standalone UI is missing; install a complete project revision.')
    files = []
    for path in root.rglob('*'):
        if path.is_symlink():
            raise ValueError('Static UI cannot contain symlinks.')
        if path.is_file():
            files.append(path)
    if len(files) > 5000 or sum(path.stat().st_size for path in files) > 30 * 1024 * 1024:
        raise ValueError('Unexpected standalone UI size.')
    if any(path.name == 'config.json' for path in files):
        raise ValueError('The static distribution must not contain printer configuration.')
    return files


def _verify_embedded_record(root, data):
    root = Path(root).resolve()
    files = data.get('files')
    if data.get('schema') != 1 or data.get('root') != str(root) or not isinstance(files, dict) or not 1 <= len(files) <= 10000 or 'index.html' not in files:
        raise ValueError('The old embedded UI has no matching ownership receipt; manual migration is required.')
    total = 0
    for name, digest in files.items():
        if not isinstance(name, str) or '\\' in name or not isinstance(digest, str) or not re.fullmatch(r'[a-f0-9]{64}', digest):
            raise ValueError('Invalid embedded UI ownership record.')
        target = contained_path(root, root / name)
        total += target.stat().st_size
        if total > 160 * 1024 * 1024 or hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise ValueError('Embedded UI was modified after installation; preserving other customizations requires a manual migration.')


def verify_embedded_ownership(root, receipt, known_builds=None):
    error = ValueError('The old embedded UI has no matching ownership receipt; manual migration is required.')
    if Path(receipt).is_file():
        try:
            _verify_embedded_record(root, json.loads(Path(receipt).read_text()))
            return 'receipt'
        except (OSError, ValueError) as failure:
            error = failure
    if known_builds is not None:
        # Explicit project-shipped manifests, never arbitrary untracked/user manifests.
        for name in ('mainsail-downgrade-safe-20261127.json',):
            path = Path(known_builds) / name
            if not path.is_file() or path.is_symlink() or path.stat().st_size > 2 * 1024 * 1024:
                continue
            data = json.loads(path.read_text())
            if data.get('frontend') != Path(root).name:
                continue
            try:
                _verify_embedded_record(root, {**data, 'root': str(Path(root).resolve())})
                return name
            except (OSError, ValueError):
                continue
    raise error


def extract_official_ui(archive, target):
    """Read a checksum-verified upstream ZIP, excluding private frontend config."""
    total, names = 0, set()
    with zipfile.ZipFile(archive) as source:
        members = source.infolist()
        if len(members) > 10000:
            raise ValueError('Unexpected upstream archive size.')
        for item in members:
            name = PurePosixPath(item.filename)
            original = item.orig_filename
            if (not name.parts or name.is_absolute() or '..' in name.parts or '\\' in original or '\x00' in original or
                    ':' in item.filename or stat.S_ISLNK(item.external_attr >> 16) or
                    item.filename in names):
                raise ValueError('Unsafe upstream UI archive.')
            names.add(item.filename)
            total += item.file_size
            if total > 160 * 1024 * 1024:
                raise ValueError('Unexpected upstream expanded size.')
        if 'index.html' not in names or not any(name.startswith('assets/') for name in names):
            raise ValueError('Upstream archive has no frontend entry point/assets.')
        for item in members:
            if item.is_dir() or PurePosixPath(item.filename).name == 'config.json':
                continue
            path = Path(target) / item.filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(source.read(item))
            path.chmod(0o644)
