#!/usr/bin/env bash
set -euo pipefail
if [[ $(id -u) == 0 ]]; then
    echo 'Run as your normal printer user, not root.' >&2
    exit 1
fi
version=''
dry_run=false
arguments=()
while (( $# )); do
    case "$1" in
        --version)
            [[ $# -ge 2 && "$2" =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-[a-zA-Z0-9.]+)?$ ]] || { echo 'Invalid release tag.' >&2; exit 1; }
            version=$2; shift 2 ;;
        --dry-run) dry_run=true; arguments+=("$1"); shift ;;
        --replace-embedded) arguments+=("$1"); shift ;;
        --nginx-site)
            [[ $# -ge 2 ]] || { echo '--nginx-site needs a path.' >&2; exit 1; }
            arguments+=("$1" "$2"); shift 2 ;;
        --help|-h)
            echo 'Usage: install.sh [--version TAG] [--replace-embedded] [--nginx-site PATH] [--dry-run]'
            exit 0 ;;
        *) echo "Unknown option: $1" >&2; exit 1 ;;
    esac
done
source_path=${BASH_SOURCE[0]:-}
repo=''
if [[ -n "$source_path" && -f "$source_path" ]]; then
    candidate=$(cd -- "$(dirname -- "$source_path")" && pwd)
    if [[ -f "$candidate/scripts/install-panel.py" ]]; then repo=$candidate; fi
fi
if [[ -z "$repo" ]]; then
    repo="$HOME/mcu-update-manager"
    [[ ! -L "$repo" ]] || { echo 'A symlinked checkout requires manual review; nothing was changed.' >&2; exit 1; }
    curl -fsS --max-time 10 'http://127.0.0.1:7125/printer/objects/query?print_stats' | python3 -c '
import json, sys
state = json.load(sys.stdin)["result"]["status"]["print_stats"]["state"]
if state not in {"standby", "complete", "cancelled", "error"}:
    raise SystemExit("Printer is printing, paused or unknown; installation refused.")
'
    if [[ ! -e "$repo" ]]; then
        if "$dry_run"; then echo 'Clone the repository explicitly before running a read-only dry run.' >&2; exit 1; fi
        (umask 022; git clone --branch main https://github.com/locki-cz/mcu-update-manager.git "$repo")
        if [[ -n "$version" ]]; then
            git -C "$repo" fetch origin "refs/tags/$version:refs/tags/$version"
            git -C "$repo" switch -C main "$version"
            git -C "$repo" branch --set-upstream-to=origin/main main
        fi
    elif [[ ! -d "$repo/.git" ]]; then
        echo 'Existing ~/mcu-update-manager is not a Git checkout. Preserve/migrate it first; nothing was overwritten.' >&2
        exit 1
    else
        [[ $(git -C "$repo" remote get-url origin) == https://github.com/locki-cz/mcu-update-manager.git ]] || { echo 'Unknown checkout origin.' >&2; exit 1; }
        [[ $(git -C "$repo" symbolic-ref --quiet --short HEAD) == main ]] || { echo 'Checkout must be on main.' >&2; exit 1; }
        [[ -z $(git -C "$repo" status --porcelain --untracked-files=no) ]] || { echo 'Local changes were preserved; review before updating.' >&2; exit 1; }
        [[ -f "$repo/scripts/install_safety.py" ]] || { echo 'Older manual installation needs a reviewed migration; nothing was overwritten.' >&2; exit 1; }
        agent_state=$(python3 "$repo/scripts/install_safety.py")
        if [[ "$agent_state" == absent ]] && systemctl is-active --quiet aldis.service; then
            echo 'Aldis is active but disconnected; cannot verify that firmware operations are idle.' >&2
            exit 1
        fi
        if [[ -z "$version" ]] && ! "$dry_run"; then git -C "$repo" pull --ff-only origin main; fi
    fi
fi
if [[ -n "$version" ]]; then
    [[ $(git -C "$repo" rev-parse HEAD) == $(git -C "$repo" rev-parse "$version^{commit}") ]] || {
        echo 'Existing checkout is not at the requested release. No branch was reset; review the requested version.' >&2
        exit 1
    }
fi
python3 "$repo/scripts/install_safety.py" >/dev/null
installed=$(curl -fsS --max-time 10 http://127.0.0.1:7125/server/config | python3 -c '
import json, sys
print("yes" if "mcu_update_manager" in json.load(sys.stdin)["result"]["config"] else "no")
')
if [[ "$installed" == no && ! -e "$HOME/moonraker/moonraker/components/mcu_update_manager.py" && ! -L "$HOME/moonraker/moonraker/components/mcu_update_manager.py" && ! -e /etc/systemd/system/mcu-update-manager-worker.service ]]; then
    if [[ " ${arguments[*]} " == *' --dry-run '* ]]; then
        echo 'Fresh backend installation required; dry run did not install dependencies or change services.'
        exit 0
    fi
    MCU_BACKEND_ONLY=1 bash "$repo/scripts/install.sh"
fi
if "$dry_run"; then
    python3 "$repo/scripts/ensure-backend.py" --dry-run
    if [[ "$installed" == no ]]; then exit 0; fi
else
    python3 "$repo/scripts/ensure-backend.py"
fi
exec python3 "$repo/scripts/install-panel.py" "${arguments[@]}"
