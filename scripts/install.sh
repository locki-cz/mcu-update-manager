#!/usr/bin/env bash
set -euo pipefail
umask 077

REPO_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
MAINSAIL_DIR=${MAINSAIL_DIR:-$HOME/mainsail}
MCU_BACKEND_ONLY=${MCU_BACKEND_ONLY:-0}
MCU_FRONTEND=${MCU_FRONTEND:-auto}
if [[ "$MCU_BACKEND_ONLY" == 1 ]]; then
    MCU_FRONTEND=standalone
    if [[ ! -f "$MAINSAIL_DIR/index.html" && -f "${FLUIDD_DIR:-$HOME/fluidd}/index.html" ]]; then
        MAINSAIL_DIR=${FLUIDD_DIR:-$HOME/fluidd}
    fi
fi
if [[ "$MCU_FRONTEND" == auto ]]; then
    if [[ -f "$MAINSAIL_DIR/index.html" && -f "${FLUIDD_DIR:-$HOME/fluidd}/index.html" ]]; then
        echo 'Both frontends found. Set MCU_FRONTEND=mainsail or MCU_FRONTEND=fluidd explicitly.' >&2
        exit 1
    elif [[ -f "${FLUIDD_DIR:-$HOME/fluidd}/index.html" ]]; then
        MCU_FRONTEND=fluidd
    else
        MCU_FRONTEND=mainsail
    fi
fi
case "$MCU_FRONTEND" in
    standalone) UI_VERSION=standalone ;;
    mainsail) UI_VERSION=v2.19.0 ;;
    fluidd) MAINSAIL_DIR=${FLUIDD_DIR:-$HOME/fluidd}; UI_VERSION=v1.38.1 ;;
    *) echo 'MCU_FRONTEND must be auto, mainsail or fluidd.' >&2; exit 1 ;;
esac
# MAINSAIL_DIR remains the internal UI-root variable for existing rollback receipts.
MOONRAKER_DIR=${MOONRAKER_DIR:-$HOME/moonraker}
MOONRAKER_CONF=${MOONRAKER_CONF:-$HOME/printer_data/config/moonraker.conf}
COMPONENT="$MOONRAKER_DIR/moonraker/components/mcu_update_manager.py"
RELEASE_TAG=v0.1.3
if [[ "$MCU_FRONTEND" == fluidd ]]; then
    ASSET=fluidd-mcu-update-manager-v1.38.1-v0.1.3.tar.gz
    UI_SHA256=b2e9b3ea7b02bcfaef8c05891fa029b37bbba68054624c703894539b0fb4ed72
else
    ASSET=mainsail-mcu-update-manager-v2.19.0-v0.1.3.tar.gz
    UI_SHA256=999c7907d2e6f93b4b343628e07c69261921d1653c43ffa0eae14939a1fc60ab
fi
DOWNLOAD_URL="https://github.com/locki-cz/mcu-update-manager/releases/download/$RELEASE_TAG/$ASSET"
USER_CONFIG="$HOME/printer_data/config/mcu-update-manager/mcu-update-manager.cfg"
UI_RECEIPT="$HOME/printer_data/config/mcu-update-manager/ui-installation.json"
INCLUDE="[include $USER_CONFIG]"

if [[ ! -d "$MAINSAIL_DIR" || ! -f "$MAINSAIL_DIR/index.html" || ! -f "$MOONRAKER_CONF" || ! -d "$MOONRAKER_DIR/moonraker/components" ]]; then
    echo 'Frontend/Moonraker paths have unexpected file types; nothing was installed.' >&2
    exit 1
fi

for path in "$MAINSAIL_DIR/index.html" "$MOONRAKER_CONF" "$MOONRAKER_DIR/moonraker/components" "$REPO_DIR/moonraker_component_entry.py"; do
    if [[ ! -e "$path" ]]; then
        printf 'Required path is missing: %s\n' "$path" >&2
        exit 1
    fi
done
if grep -Fqx '[include ~/mcu-update-manager/mcu-update-manager.cfg]' "$MOONRAKER_CONF"; then
    echo 'Existing tilde-based MCU Manager include requires manual review; no changes were made.' >&2
    exit 1
fi
if [[ "$REPO_DIR" != "$HOME/mcu-update-manager" ]]; then
    echo 'This beta requires a checkout at ~/mcu-update-manager.' >&2
    exit 1
fi
installed_version=$(tr -d '\r\n' < "$MAINSAIL_DIR/.version" 2>/dev/null || true)
if [[ "$MCU_BACKEND_ONLY" != 1 && "$installed_version" != "$UI_VERSION" ]]; then
    printf 'This beta UI requires %s %s; found: %s. Nothing was installed.\n' "$MCU_FRONTEND" "$UI_VERSION" "${installed_version:-unknown}" >&2
    exit 1
fi
for command in curl tar xz python3 readlink systemctl sudo sha256sum install; do
    command -v "$command" >/dev/null || { echo "Missing command: $command" >&2; exit 1; }
done

# Only a clean official checkout can be maintained safely by Moonraker.
command -v git >/dev/null || { echo 'Git is required.' >&2; exit 1; }
if [[ "$(git -C "$REPO_DIR" remote get-url origin)" != 'https://github.com/locki-cz/mcu-update-manager.git' ]] || \
   [[ "$(git -C "$REPO_DIR" symbolic-ref --quiet --short HEAD)" != 'main' ]] || \
   [[ -n "$(git -C "$REPO_DIR" status --porcelain --untracked-files=no)" ]]; then
    echo 'A clean official Git checkout on main is required for Moonraker updates. Existing files were not changed.' >&2
    exit 1
fi
if [[ -e "$USER_CONFIG" || -e "$UI_RECEIPT" ]] || grep -Eiq '^[[:space:]]*\[(mcu_update_manager|update_manager[[:space:]]+mcu_update_manager)\]' "$MOONRAKER_CONF" || \
   grep -Eq '^[[:space:]]*\[(update_manager[[:space:]]+mcu-update-manager|include[[:space:]]+.*mcu[_-]update[_-]manager.*\.cfg)\]' "$MOONRAKER_CONF"; then
    echo 'Existing MCU Manager configuration found. Migration requires manual review; nothing was changed.' >&2
    exit 1
fi
if [[ -e "$COMPONENT" || -L "$COMPONENT" ]]; then
    if [[ ! -L "$COMPONENT" || "$(readlink -f "$COMPONENT")" != "$REPO_DIR/moonraker_component_entry.py" ]]; then
        echo 'Existing Moonraker component is not owned by this checkout; nothing was changed.' >&2
        exit 1
    fi
fi
worker_state=$(systemctl show --property=LoadState --value mcu-update-manager-worker.service 2>/dev/null || true)
if [[ "$worker_state" != 'not-found' ]]; then
    echo 'Existing or unidentifiable worker service found; refusing to overwrite it.' >&2
    exit 1
fi

agent_state=$(python3 "$REPO_DIR/scripts/install_safety.py")
if [[ "$agent_state" == 'absent' ]] && systemctl is-active --quiet aldis.service; then
    echo 'Aldis service is running but is not connected to Moonraker; cannot verify whether an update is active. Investigate before installing.' >&2
    exit 1
fi

tmp_dir=$(mktemp -d)
trap 'rm -rf -- "$tmp_dir"' EXIT
if [[ "$MCU_BACKEND_ONLY" != 1 ]]; then
if [[ -n "${MCU_UI_ARCHIVE:-}" ]]; then
    [[ "${MCU_UI_SHA256:-}" =~ ^[a-f0-9]{64}$ ]] || { echo 'MCU_UI_SHA256 is required for a local bundle.' >&2; exit 1; }
    cp -- "$MCU_UI_ARCHIVE" "$tmp_dir/$ASSET"
    printf '%s  %s\n' "$MCU_UI_SHA256" "$tmp_dir/$ASSET" | sha256sum -c -
else
    printf 'Downloading %s %s beta build...\n' "$MCU_FRONTEND" "$UI_VERSION"
    curl --fail --location --retry 2 --output "$tmp_dir/$ASSET" "$DOWNLOAD_URL"
    printf '%s  %s\n' "$UI_SHA256" "$tmp_dir/$ASSET" | sha256sum -c -
fi
python3 "$REPO_DIR/scripts/frontend_bundle.py" verify "$tmp_dir/$ASSET" --frontend "$MCU_FRONTEND" --version "$UI_VERSION"
tar -tzf "$tmp_dir/$ASSET" > "$tmp_dir/contents.txt"
if ! grep -Eq '^\./?index\.html$' "$tmp_dir/contents.txt" || ! grep -q '/assets/' "$tmp_dir/contents.txt"; then
    echo 'Release archive is missing index.html or assets; nothing was installed.' >&2
    exit 1
fi
if grep -Eq '(^/|(^|/)\.\.(/|$)|(^|/)config\.json$)' "$tmp_dir/contents.txt"; then
    echo 'Release archive contains an unsafe path or config.json; nothing was installed.' >&2
    exit 1
fi

fi
ALDIS_BIN="$HOME/aldis/aldis"
official_aldis_setup() {
    local archive="aldis-$(uname -m)-linux.tar.xz" digest
    case "$(uname -m)" in
        aarch64) digest=3c7445a341aa3a0a668da2a185dd44c6039c9c4dae91c69dd07abab091616334 ;;
        armv7l) digest=4a4675d02576c6026d8a7d99f69e82928e544d13908b2e5aba2c4cf851b18e3f ;;
        x86_64) digest=b00bf81f637f75992b04add072cebbfe25799dfd7d51a44787216e5b6ce3171c ;;
        *) echo 'Unsupported Aldis architecture.' >&2; return 1 ;;
    esac
    if [[ ! -f "$tmp_dir/$archive" ]]; then
        curl --fail --location --retry 2 --output "$tmp_dir/$archive" \
            "https://github.com/mjonuschat/aldis/releases/download/v0.5.3/$archive"
    fi
    # Copy first, then verify the private root-owned copy to prevent a source-file race.
    sudo bash -s -- "$tmp_dir/$archive" "$digest" "$@" <<'ROOT_SETUP'
set -euo pipefail
umask 077
root_tmp=$(mktemp -d /var/tmp/mcu-aldis-setup.XXXXXXXX)
trap 'rm -rf -- "$root_tmp"' EXIT
cp -- "$1" "$root_tmp/release.tar.xz"
printf '%s  %s\n' "$2" "$root_tmp/release.tar.xz" | sha256sum -c -
shift 2
mkdir "$root_tmp/release"
tar -xJf "$root_tmp/release.tar.xz" --strip-components=1 -C "$root_tmp/release"
test -f "$root_tmp/release/aldis" && test ! -L "$root_tmp/release/aldis"
"$root_tmp/release/aldis" setup "$@"
ROOT_SETUP
}
new_aldis=false
aldis_service=$(systemctl show --property=LoadState --value aldis.service 2>/dev/null) || {
    if [[ "$aldis_service" != 'not-found' ]]; then
        echo 'Could not inspect the Aldis systemd service; refusing to modify an unknown installation.' >&2
        exit 1
    fi
}
if [[ -z "$aldis_service" ]]; then
    echo 'Aldis systemd service state is empty; refusing to modify an unknown installation.' >&2
    exit 1
fi
if [[ ! -e "$ALDIS_BIN" && ! -L "$ALDIS_BIN" ]]; then
    if [[ -e "$HOME/aldis" || -L "$HOME/aldis" ]]; then
        echo 'Existing ~/aldis directory found without the expected executable; refusing to overwrite its files.' >&2
        exit 1
    fi
    if [[ -n "$aldis_service" && "$aldis_service" != 'not-found' ]]; then
        echo 'An Aldis service exists but ~/aldis/aldis is missing. Refusing to replace an existing custom installation.' >&2
        exit 1
    fi
    if grep -Eiq '^[[:space:]]*\[update_manager[[:space:]]+aldis\][[:space:]]*$' "$MOONRAKER_CONF"; then
        echo 'Existing Aldis Update Manager section found; review it before installing.' >&2
        exit 1
    fi
    case "$(uname -m)" in
        aarch64) aldis_sha=3c7445a341aa3a0a668da2a185dd44c6039c9c4dae91c69dd07abab091616334 ;;
        armv7l) aldis_sha=4a4675d02576c6026d8a7d99f69e82928e544d13908b2e5aba2c4cf851b18e3f ;;
        x86_64) aldis_sha=b00bf81f637f75992b04add072cebbfe25799dfd7d51a44787216e5b6ce3171c ;;
        *) echo "Unsupported Aldis architecture: $(uname -m)" >&2; exit 1 ;;
    esac
    aldis_archive="aldis-$(uname -m)-linux.tar.xz"
    printf 'Downloading official Aldis v0.5.3 for %s...\n' "$(uname -m)"
    curl --fail --location --retry 2 --output "$tmp_dir/$aldis_archive" \
        "https://github.com/mjonuschat/aldis/releases/download/v0.5.3/$aldis_archive"
    printf '%s  %s\n' "$aldis_sha" "$tmp_dir/$aldis_archive" | sha256sum -c -
    mkdir -p "$tmp_dir/aldis" "$HOME/aldis"
    tar -xJf "$tmp_dir/$aldis_archive" --strip-components=1 -C "$tmp_dir/aldis"
    [[ -f "$tmp_dir/aldis/aldis" && ! -L "$tmp_dir/aldis/aldis" ]] || { echo 'Aldis archive does not contain a regular binary.' >&2; exit 1; }
    aldis_asset="aldis-$(uname -m)-linux"
    install -m 755 "$tmp_dir/aldis/aldis" "$HOME/aldis/$aldis_asset"
    ln -s "$aldis_asset" "$ALDIS_BIN"
    python3 - "$HOME/aldis/release_info.json" "$aldis_asset" <<'PY'
import json
import sys

with open(sys.argv[1], 'x', encoding='utf-8') as file:
    json.dump({'project_name': 'aldis', 'project_owner': 'mjonuschat',
               'version': 'v0.5.3', 'asset_name': sys.argv[2]}, file, indent=2)
    file.write('\n')
PY
    new_aldis=true
else
    echo 'Existing Aldis installation found; preserving its binary and configuration.'
fi
if [[ ! -x "$ALDIS_BIN" ]] || ! "$ALDIS_BIN" --version; then
    echo 'The existing Aldis binary is not executable or does not run; it was not replaced.' >&2
    exit 1
fi
if ! aldis_setup=$("$ALDIS_BIN" setup --check 2>&1) || ! grep -Fq 'host MCU install: ready' <<< "$aldis_setup"; then
    printf '%s\n' "$aldis_setup"
    echo 'Configuring Aldis udev rules and restricted service permissions...'
    official_aldis_setup
fi
aldis_setup=$("$ALDIS_BIN" setup --check 2>&1) || { printf '%s\n' "$aldis_setup" >&2; exit 1; }
printf '%s\n' "$aldis_setup"
if ! grep -Fq 'host MCU install: ready' <<< "$aldis_setup"; then
    echo 'Aldis host MCU install permission could not be verified.' >&2
    exit 1
fi
if [[ -z "$aldis_service" || "$aldis_service" == 'not-found' ]]; then
    echo 'Installing the Aldis Moonraker agent service...'
    official_aldis_setup
    agent_user=$(id -un)
    if [[ ! "$agent_user" =~ ^[a-zA-Z_][a-zA-Z0-9_-]*$ || ! "$ALDIS_BIN" =~ ^/[a-zA-Z0-9_./-]+$ ]]; then
        echo 'Unsupported user name or Aldis service path.' >&2
        exit 1
    fi
    sudo install -m 644 /dev/stdin /etc/systemd/system/aldis.service <<AGENT_UNIT
[Unit]
Description=aldis Moonraker agent
After=moonraker.service
Wants=moonraker.service

[Service]
Type=simple
User=$agent_user
ExecStart="$ALDIS_BIN" agent --moonraker http://127.0.0.1:7125
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
AGENT_UNIT
    python3 - "$HOME/printer_data/moonraker.asvc" <<'ASVC'
from pathlib import Path
import sys
path = Path(sys.argv[1])
lines = path.read_text().splitlines() if path.exists() else []
if 'aldis' not in lines:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join([*lines, 'aldis']) + '\n')
ASVC
    sudo systemctl daemon-reload
    sudo systemctl enable --now aldis.service
elif ! systemctl is-active --quiet aldis.service; then
    echo 'Starting the existing Aldis service without replacing its configuration...'
    sudo systemctl start aldis.service
fi
systemctl is-active --quiet aldis.service || { echo 'Aldis service is not active.' >&2; exit 1; }
echo 'Existing Aldis binaries are preserved. Aldis 0.4.0 predates the USB-CAN bridge fix in 0.5.0; verify the installed binary before updating a bridge.'

python3 "$REPO_DIR/scripts/install_safety.py" >/dev/null
stamp=$(date +%Y%m%d-%H%M%S)
backup_dir="$HOME/mcu-update-manager-backups/$stamp"
mkdir -p "$backup_dir"
if [[ "$MCU_BACKEND_ONLY" != 1 ]]; then
    tar -C "$(dirname "$MAINSAIL_DIR")" -czf "$backup_dir/mainsail-$stamp.tar.gz" "$(basename "$MAINSAIL_DIR")"
fi
cp -p "$MOONRAKER_CONF" "$backup_dir/moonraker.conf"
if [[ -f "$HOME/printer_data/moonraker.asvc" ]]; then
    cp -p "$HOME/printer_data/moonraker.asvc" "$backup_dir/moonraker.asvc"
fi
if [[ -e "$COMPONENT" || -L "$COMPONENT" ]]; then
    cp -P "$COMPONENT" "$backup_dir/mcu_update_manager.py"
fi
printf 'Backups: %s\n' "$backup_dir"

project_changed=false
worker_created=false
finish_install() {
    local status=$?
    if (( status != 0 )) && "$project_changed"; then
        set +e
        if "$worker_created"; then
            sudo -n systemctl disable --now mcu-update-manager-worker.service
            sudo -n rm -f /etc/systemd/system/mcu-update-manager-worker.service
            sudo -n systemctl daemon-reload
        fi
        echo 'Installation failed. Restoring the previous MCU integration and frontend UI...' >&2
        cp -p "$backup_dir/moonraker.conf" "$MOONRAKER_CONF"
        if [[ -f "$backup_dir/moonraker.asvc" ]]; then
            cp -p "$backup_dir/moonraker.asvc" "$HOME/printer_data/moonraker.asvc"
        fi
        if [[ -e "$backup_dir/mcu_update_manager.py" || -L "$backup_dir/mcu_update_manager.py" ]]; then
            cp -P --remove-destination "$backup_dir/mcu_update_manager.py" "$COMPONENT"
        elif [[ -L "$COMPONENT" && "$(readlink -f "$COMPONENT")" == "$REPO_DIR/moonraker_component_entry.py" ]]; then
            rm -f -- "$COMPONENT"
        fi
        if [[ -f "$backup_dir/mainsail-$stamp.tar.gz" ]]; then
            tar --no-same-owner --same-permissions -xzf "$backup_dir/mainsail-$stamp.tar.gz" -C "$(dirname "$MAINSAIL_DIR")"
        fi
        rm -f -- "$USER_CONFIG"
        rm -f -- "$UI_RECEIPT"
        sudo -n systemctl restart moonraker
        echo "Recovery attempted; inspect services and backup: $backup_dir. Installed dependencies were preserved." >&2
    fi
    rm -rf -- "$tmp_dir"
    return "$status"
}
trap finish_install EXIT
project_changed=true

worker_user=$(id -un)
worker_python="$HOME/moonraker-env/bin/python"
if [[ ! "$worker_user" =~ ^[a-zA-Z_][a-zA-Z0-9_-]*$ || ! "$worker_python" =~ ^/[a-zA-Z0-9_./-]+$ || ! -x "$worker_python" ]]; then
    echo 'Worker runtime/user path is not supported.' >&2
    exit 1
fi
sudo install -m 644 /dev/stdin /etc/systemd/system/mcu-update-manager-worker.service <<WORKER_UNIT
# Managed by mcu-update-manager
[Unit]
Description=mcu-update-manager operation worker
After=moonraker.service

[Service]
Type=simple
User=$worker_user
WorkingDirectory=$REPO_DIR
UMask=0077
ExecStart=$worker_python -m mcu_update_manager.worker --journal $REPO_DIR/cache/operation.json
Restart=on-failure
RestartSec=5
KillMode=mixed
TimeoutStopSec=infinity

[Install]
WantedBy=multi-user.target
WORKER_UNIT
worker_created=true
sudo systemctl daemon-reload
sudo systemctl enable --now mcu-update-manager-worker.service
systemctl is-active --quiet mcu-update-manager-worker.service
python3 - "$HOME/printer_data/moonraker.asvc" <<'WORKER_ASVC'
from pathlib import Path
import sys
path = Path(sys.argv[1])
lines = path.read_text().splitlines() if path.exists() else []
if 'mcu-update-manager-worker' not in lines:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join([*lines, 'mcu-update-manager-worker']) + '\n')
WORKER_ASVC

mkdir -p "$(dirname "$USER_CONFIG")"
sed "s|^devices_path:.*|devices_path: $HOME/printer_data/config/mcu-update-manager/devices.yaml|" \
    "$REPO_DIR/mcu-update-manager.cfg" > "$USER_CONFIG"

# Keep the entry point linked to the checkout so backend updates cannot leave a stale copy in Moonraker.
ln -sfn "$REPO_DIR/moonraker_component_entry.py" "$COMPONENT"
if [[ "$(readlink -f "$COMPONENT")" != "$REPO_DIR/moonraker_component_entry.py" ]]; then
    echo 'Moonraker entry does not resolve to this checkout; refusing to continue.' >&2
    exit 1
fi
if ! grep -Fqx "$INCLUDE" "$MOONRAKER_CONF"; then
    printf '\n%s\n' "$INCLUDE" >> "$MOONRAKER_CONF"
fi
echo 'Registering mcu-update-manager for automatic backend and catalog updates...'
printf '\n[update_manager mcu-update-manager]\ntype: git_repo\nchannel: dev\npath: ~/mcu-update-manager\norigin: https://github.com/locki-cz/mcu-update-manager.git\nprimary_branch: main\nmanaged_services: moonraker, mcu-update-manager-worker\n' >> "$MOONRAKER_CONF"
if "$new_aldis"; then
    printf '\n[update_manager aldis]\ntype: executable\nchannel: stable\nrepo: mjonuschat/aldis\npath: ~/aldis\nmanaged_services: aldis\n' >> "$MOONRAKER_CONF"
else
    echo 'Existing Aldis was not changed or automatically registered with Moonraker Update Manager.'
fi
if [[ "$MCU_BACKEND_ONLY" != 1 ]]; then
tar --no-same-owner -xzf "$tmp_dir/$ASSET" -C "$MAINSAIL_DIR"
(cd "$REPO_DIR"; "$worker_python" - "$MAINSAIL_DIR" "$backup_dir/mainsail-$stamp.tar.gz" "$tmp_dir/$ASSET" "$UI_RECEIPT" <<'UI_RECEIPT_RECORD'
import sys
from mcu_update_manager.ui_installation import record_ui_installation
record_ui_installation(*sys.argv[1:])
UI_RECEIPT_RECORD
)
fi

sudo systemctl restart moonraker
printf 'Waiting for Moonraker API...\n'
for attempt in {1..20}; do
    if curl --fail --silent --show-error --max-time 30 \
        'http://127.0.0.1:7125/machine/mcu-update-manager/status?configured_only=true' \
        -o "$tmp_dir/status.json" 2>/dev/null; then
        python3 - "$tmp_dir/status.json" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as status_file:
    data = json.load(status_file)
result = data.get("result", data)
if not isinstance(result, dict) or "devices" not in result:
    raise SystemExit("MCU API returned an unexpected response")
print("mcu-update-manager API OK; detected devices:", len(result["devices"]))
PY
        python3 "$REPO_DIR/scripts/install_safety.py" registration
        curl --fail --silent --show-error --max-time 10 'http://127.0.0.1:7125/machine/mcu-update-manager/protocol' -o "$tmp_dir/protocol.json"
        python3 - "$tmp_dir/protocol.json" <<'WORKER_CHECK'
import json
import sys
with open(sys.argv[1]) as file:
    response = json.load(file)
data = response.get('result', response)
if data.get('api_version') != 2 or data.get('worker_ready') is not True:
    raise SystemExit('The supervised worker is not ready; installation is incomplete.')
WORKER_CHECK
        echo 'Waiting for the Aldis agent to connect...'
        for agent_attempt in {1..20}; do
            if python3 "$REPO_DIR/scripts/install_safety.py" require-agent; then
                python3 "$REPO_DIR/scripts/install_safety.py" cartographer || {
                    echo 'MCU Manager was installed, but Cartographer dependencies need attention. See the checks above; installation is not marked complete.' >&2
                    exit 1
                }
                echo "Installation complete. Refresh $MCU_FRONTEND with Ctrl+F5."
                exit 0
            fi
            sleep 2
        done
        echo 'Aldis did not connect to Moonraker or its status could not be verified. Check: journalctl -u aldis -n 80 --no-pager' >&2
        exit 1
    fi
    sleep 2
done
echo 'Moonraker did not expose the MCU API. Check: journalctl -u moonraker -n 80 --no-pager' >&2
exit 1
