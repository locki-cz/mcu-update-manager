"""Loopback-only, read-only static UI server. Moonraker authorizes every API action."""
from __future__ import annotations

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .path_safety import contained_path
from .web_installation import distribution_files


def public_file(root, request_path):
    path = unquote(urlsplit(request_path).path)
    if '\\' in path or '\x00' in path or any(part.startswith('.') for part in path.split('/') if part):
        raise ValueError('Invalid public asset path.')
    path = path.lstrip('/') or 'index.html'
    target = contained_path(root, Path(root) / path)
    if not target.is_file():
        raise ValueError('Public asset not found.')
    return target


class PublicUIHandler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        return str(public_file(self.directory, path))

    def send_head(self):
        try:
            public_file(self.directory, self.path)
        except (ValueError, OSError):
            self.send_error(404)
            return None
        return super().send_head()

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        super().end_headers()

    def log_message(self, _format, *_args):
        # Do not put query strings or credentials in the journal.
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--port', type=int, default=7143)
    args = parser.parse_args()
    root = args.root.absolute()
    distribution_files(root)
    server = ThreadingHTTPServer(('127.0.0.1', args.port), partial(PublicUIHandler, directory=str(root)))
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
