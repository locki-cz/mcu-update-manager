from pathlib import Path
import sys


def firmware_python() -> str:
    runtime = Path.home() / 'klippy-env/bin/python'
    return str(runtime) if runtime.is_file() else sys.executable
