"""Bind hard-coded service operations to the printer instance they actually control."""

from pathlib import Path
import re
import subprocess
from .firmware_source import moonraker_info


def verify_instance(moonraker_url, printer_cfg, source_paths):
    info = moonraker_info(moonraker_url)
    root = Path(str(info.get('klipper_path') or '')).expanduser().resolve()
    configured = [Path(value).expanduser().resolve() for value in source_paths]
    if root not in configured or not info.get('config_file') or Path(info['config_file']).resolve() != Path(printer_cfg).expanduser().resolve():
        raise ValueError('Moonraker source or printer configuration does not match this manager instance.')
    pid = subprocess.run(['systemctl', 'show', '--property=MainPID', '--value', 'klipper'], capture_output=True, text=True, timeout=10, check=False)
    process_id = str(info.get('process_id') or '')
    if pid.returncode or not process_id.isdigit() or int(process_id) <= 0 or pid.stdout.strip() != process_id:
        raise ValueError('The klipper service is not the printer process reported by Moonraker. Multi-instance flashing is not supported.')
    available = []
    for candidate in configured:
        head = subprocess.run(['git', '-C', str(candidate), 'rev-parse', '--verify', 'HEAD'], capture_output=True, text=True, timeout=10, check=False)
        if head.returncode == 0:
            available.append(candidate)
    if not available or available[0] != root:
        raise ValueError('The automatically selected source is not the running host source. Correct the configured source paths before flashing.')
    version = str(info.get('software_version') or '')
    if not version or version.startswith('-') or not re.fullmatch(r'[A-Za-z0-9_.+-]+', version):
        raise ValueError('The running host version is not an identifiable Git revision.')
    resolved = subprocess.run(['git', '-C', str(root), 'rev-parse', '--verify', '--end-of-options', f'{version}^{{commit}}'], capture_output=True, text=True, timeout=10, check=False)
    head = subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD'], capture_output=True, text=True, timeout=10, check=False)
    if resolved.returncode or head.returncode or resolved.stdout.strip() != head.stdout.strip():
        raise ValueError('The checked-out source does not match the running Klipper/Kalico host. Restart the host after selecting the source version.')
    return {'source': str(root), 'commit': head.stdout.strip(), 'process_id': info['process_id'], 'config_file': info['config_file']}
