#!/usr/bin/env bash
set -euo pipefail

REPO_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
MAINSAIL_DIR=${MAINSAIL_DIR:-$HOME/mainsail}
MOONRAKER_DIR=${MOONRAKER_DIR:-$HOME/moonraker}
MOONRAKER_CONF=${MOONRAKER_CONF:-$HOME/printer_data/config/moonraker.conf}
COMPONENT="$MOONRAKER_DIR/moonraker/components/mcu_update_manager.py"
RELEASE_TAG=v0.1.0
ASSET=mainsail-mcu-update-manager-v2.19.0.tar.gz
DOWNLOAD_URL="https://github.com/locki-cz/mcu-update-manager/releases/download/$RELEASE_TAG/$ASSET"
USER_CONFIG="$HOME/printer_data/config/mcu-update-manager/mcu-update-manager.cfg"
INCLUDE="[include $USER_CONFIG]"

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
if [[ "$installed_version" != 'v2.19.0' ]]; then
    printf 'This beta UI requires Mainsail v2.19.0; found: %s. Nothing was installed.\n' "${installed_version:-unknown}" >&2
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
if [[ -e "$USER_CONFIG" ]] || grep -Eiq '^[[:space:]]*\[(mcu_update_manager|update_manager[[:space:]]+mcu_update_manager)\]' "$MOONRAKER_CONF" || \
   grep -Eq '^[[:space:]]*\[(update_manager[[:space:]]+mcu-update-manager|include[[:space:]]+.*mcu[_-]update[_-]manager.*\.cfg)\]' "$MOONRAKER_CONF"; then
    echo 'Existing MCU Manager configuration found. Migration requires manual review; nothing was changed.' >&2
    exit 1
fi

agent_state=$(python3 "$REPO_DIR/scripts/install_safety.py")
if [[ "$agent_state" == 'absent' ]] && systemctl is-active --quiet aldis.service; then
    echo 'Aldis service is running but is not connected to Moonraker; cannot verify whether an update is active. Investigate before installing.' >&2
    exit 1
fi

tmp_dir=$(mktemp -d)
trap 'rm -rf -- "$tmp_dir"' EXIT
printf 'Downloading Mainsail v2.19.0 build...\n'
curl --fail --location --retry 2 --output "$tmp_dir/$ASSET" "$DOWNLOAD_URL"
printf '%s  %s\n' '2c29c15cea4f82316ff6a5746d9661558fc8f125d2a76ff97798c1eee89f33e6' "$tmp_dir/$ASSET" | sha256sum -c -
tar -tzf "$tmp_dir/$ASSET" > "$tmp_dir/contents.txt"
if ! grep -Eq '^\./?index\.html$' "$tmp_dir/contents.txt" || ! grep -q '/assets/' "$tmp_dir/contents.txt"; then
    echo 'Release archive is missing index.html or assets; nothing was installed.' >&2
    exit 1
fi
if grep -Eq '(^/|(^|/)\.\.(/|$)|(^|/)config\.json$)' "$tmp_dir/contents.txt"; then
    echo 'Release archive contains an unsafe path or config.json; nothing was installed.' >&2
    exit 1
fi

ALDIS_BIN="$HOME/aldis/aldis"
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
    sudo "$ALDIS_BIN" setup
fi
aldis_setup=$("$ALDIS_BIN" setup --check 2>&1) || { printf '%s\n' "$aldis_setup" >&2; exit 1; }
printf '%s\n' "$aldis_setup"
if ! grep -Fq 'host MCU install: ready' <<< "$aldis_setup"; then
    echo 'Aldis host MCU install permission could not be verified.' >&2
    exit 1
fi
if [[ -z "$aldis_service" || "$aldis_service" == 'not-found' ]]; then
    echo 'Installing the Aldis Moonraker agent service...'
    sudo "$ALDIS_BIN" setup --agent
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
tar -C "$(dirname "$MAINSAIL_DIR")" -czf "$backup_dir/mainsail-$stamp.tar.gz" "$(basename "$MAINSAIL_DIR")"
cp -p "$MOONRAKER_CONF" "$backup_dir/moonraker.conf"
if [[ -e "$COMPONENT" || -L "$COMPONENT" ]]; then
    cp -P "$COMPONENT" "$backup_dir/mcu_update_manager.py"
fi
printf 'Backups: %s\n' "$backup_dir"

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
printf '\n[update_manager mcu-update-manager]\ntype: git_repo\nchannel: dev\npath: ~/mcu-update-manager\norigin: https://github.com/locki-cz/mcu-update-manager.git\nprimary_branch: main\nmanaged_services: moonraker\n' >> "$MOONRAKER_CONF"
if "$new_aldis"; then
    printf '\n[update_manager aldis]\ntype: executable\nchannel: stable\nrepo: mjonuschat/aldis\npath: ~/aldis\nmanaged_services: aldis\n' >> "$MOONRAKER_CONF"
else
    echo 'Existing Aldis was not changed or automatically registered with Moonraker Update Manager.'
fi
tar --no-same-owner -xzf "$tmp_dir/$ASSET" -C "$MAINSAIL_DIR"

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
        echo 'Waiting for the Aldis agent to connect...'
        for agent_attempt in {1..20}; do
            if python3 "$REPO_DIR/scripts/install_safety.py" require-agent; then
                python3 "$REPO_DIR/scripts/install_safety.py" cartographer || {
                    echo 'MCU Manager was installed, but Cartographer dependencies need attention. See the checks above; installation is not marked complete.' >&2
                    exit 1
                }
                echo 'Installation complete. Refresh Mainsail with Ctrl+F5.'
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
