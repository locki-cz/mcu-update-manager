from __future__ import annotations

from pathlib import Path
from typing import Any
import subprocess


KATAPULT_REPO = "https://github.com/Arksine/katapult.git"


def katapult_install_plan(path: str) -> dict[str, Any]:
    target = Path(path).expanduser()
    return {
        "action": "install_katapult",
        "repo": KATAPULT_REPO,
        "path": str(target),
        "commands": [
            f"git clone {KATAPULT_REPO} {target}",
        ],
        "requires_confirmation": True,
    }


def install_katapult(path: str) -> dict[str, Any]:
    plan = katapult_install_plan(path)
    target = Path(path).expanduser()

    if target.exists() or target.is_symlink():
        valid = katapult_checkout_ready(target)
        return {
            **plan,
            "executed": False,
            "status": "ok" if valid else "blocked",
            "message": f"Existing Katapult checkout verified: {target}" if valid else f"Existing path is not a usable Katapult checkout; it was not overwritten: {target}",
        }

    result = subprocess.run(
        ["git", "clone", KATAPULT_REPO, str(target)],
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
    )

    return {
        **plan,
        "executed": True,
        "status": "ok" if result.returncode == 0 and katapult_checkout_ready(target) else "failed",
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def katapult_checkout_ready(target: Path) -> bool:
    if not target.is_dir() or target.is_symlink() or not (target / 'scripts/flashtool.py').is_file() or not (target / 'Makefile').is_file():
        return False
    result = subprocess.run(['git', '-C', str(target), 'rev-parse', '--verify', 'HEAD'],
                            capture_output=True, text=True, timeout=10, check=False)
    return result.returncode == 0
