from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import json
import re
import subprocess
import time
from urllib.request import urlopen
from urllib.parse import urlsplit, urlunsplit


def redact_remote_url(value: str) -> str:
    text = value.strip()
    if "://" not in text:
        return text
    try:
        parsed = urlsplit(text)
        host = parsed.hostname or ""
        if ":" in host:
            host = f"[{host}]"
        if parsed.port:
            host += f":{parsed.port}"
        return urlunsplit((parsed.scheme, host, parsed.path, "", ""))
    except ValueError:
        return "[invalid remote URL redacted]"


def redact_git_message(value: str) -> str:
    return re.sub(r'''[A-Za-z][A-Za-z0-9+.-]*://[^\s<>"']+''', lambda match: redact_remote_url(match[0]), value)


@dataclass
class FirmwareRepoOptions:
    name: str
    path: str | None
    refresh: bool = False


def inspect_firmware_repo(options: FirmwareRepoOptions) -> dict[str, Any]:
    if not options.path:
        return {
            "name": options.name,
            "available": False,
            "status": "not_configured",
            "message": f"{options.name} path is not configured.",
        }

    root = Path(options.path).expanduser()
    if not root.exists():
        return {
            "name": options.name,
            "available": False,
            "status": "missing_path",
            "path": str(root),
            "message": f"{options.name} path does not exist: {root}",
        }

    if not (root / ".git").exists():
        return {
            "name": options.name,
            "available": False,
            "status": "not_git_repo",
            "path": str(root),
            "message": f"{options.name} path is not a git repository: {root}",
        }

    fetch_result = None
    if options.refresh:
        fetch_result = run_git(root, ["fetch", "--tags", "--prune"])

    describe = run_git(root, ["describe", "--tags", "--always", "--long", "--dirty"])
    branch = run_git(root, ["branch", "--show-current"])
    head = run_git(root, ["rev-parse", "--short=12", "HEAD"])
    full_head = run_git(root, ["rev-parse", "HEAD"])
    remote_url = run_git(root, ["config", "--get", "remote.origin.url"])
    upstream = run_git(root, ["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"])
    dirty = run_git(root, ["status", "--porcelain"])
    tracked_dirty = run_git(root, ["status", "--porcelain", "--untracked-files=no"])
    return_branch = find_return_branch(root)
    tracking = run_git(root, ["rev-parse", "--abbrev-ref", "--symbolic-full-name", f"{return_branch}@{{upstream}}"]) if return_branch else None

    update_info = update_status(root, upstream.stdout.strip() if upstream.ok else None)
    version_options = firmware_version_options(
        root=root,
        current_version=describe.stdout.strip() if describe.ok else None,
        current_head=head.stdout.strip() if head.ok else None,
        branch=branch.stdout.strip() if branch.ok else None,
        upstream=upstream.stdout.strip() if upstream.ok else tracking.stdout.strip() if tracking and tracking.ok else None,
        return_branch=return_branch,
    )

    return {
        "name": options.name,
        "available": True,
        "status": "ok",
        "path": str(root),
        "project": detect_project(options.name, remote_url.stdout, describe.stdout),
        "version": describe.stdout.strip() if describe.ok else None,
        "branch": branch.stdout.strip() if branch.ok else None,
        "head": head.stdout.strip() if head.ok else None,
        "full_head": full_head.stdout.strip() if full_head.ok else None,
        "remote": redact_remote_url(remote_url.stdout) if remote_url.ok else None,
        "upstream": upstream.stdout.strip() if upstream.ok else None,
        "return_branch": return_branch,
        "return_upstream": tracking.stdout.strip() if tracking and tracking.ok else None,
        "dirty": bool(dirty.stdout.strip()) if dirty.ok else None,
        "tracked_dirty": bool(tracked_dirty.stdout.strip()) if tracked_dirty.ok else None,
        "version_options": version_options,
        "update_check": {
            **update_info,
            "refreshed": options.refresh,
            "refresh_status": fetch_result.returncode if fetch_result else None,
            "refresh_error": redact_git_message(fetch_result.stderr.strip()) if fetch_result and not fetch_result.ok else None,
        },
    }


def inspect_firmware_sources(
    klipper_path: str | None,
    kalico_path: str | None,
    refresh: bool = False,
) -> dict[str, Any]:
    sources = [
        inspect_firmware_repo(FirmwareRepoOptions("klipper", klipper_path, refresh)),
        inspect_firmware_repo(FirmwareRepoOptions("kalico", kalico_path, refresh)),
    ]
    available = [source for source in sources if source.get("available")]
    active = available[0] if available else None

    return {
        "sources": sources,
        "active_source": active.get("name") if active else None,
        "default_project": active.get("project", active["name"]) if active else None,
        "version_options": active.get("version_options", []) if active else [],
        "update_available": any(
            source.get("update_check", {}).get("update_available") is True for source in available
        ),
    }


def switch_firmware_ref(
    *,
    firmware_ref: str,
    klipper_path: str | None,
    kalico_path: str | None,
    allow_dirty: bool = False,
    execute: bool = False,
    restart_host: bool = False,
    moonraker_url: str = "http://127.0.0.1:7125",
    expected_current: str | None = None,
    expected_selected: str | None = None,
) -> dict[str, Any]:
    sources = inspect_firmware_sources(klipper_path=klipper_path, kalico_path=kalico_path, refresh=True)
    active_name = sources.get("active_source")
    active = None
    for source in sources.get("sources", []):
        if source.get("name") == active_name and source.get("available"):
            active = source
            break

    if not active:
        raise ValueError("No available Klipper/Kalico git repository was found.")

    root = Path(str(active["path"])).expanduser()
    target = resolve_checkout_ref(active, firmware_ref)
    dirty = bool(active.get("dirty"))
    tracked_dirty = bool(active.get("tracked_dirty"))
    result: dict[str, Any] = {
        "action": "switch_firmware_ref",
        "execute": execute,
        "status": "planned",
        "project": active.get("project"),
        "repository": {
            "name": active.get("name"),
            "path": str(root),
            "current_version": active.get("version"),
            "current_head": active.get("head"),
            "dirty": dirty,
            "tracked_dirty": tracked_dirty,
        },
        "target": target,
        "restart_host": restart_host,
        "commands_preview": [f"git -C {root} checkout {target['checkout_ref']}"],
    }

    if tracked_dirty and not allow_dirty:
        result["status"] = "blocked"
        result["message"] = "Repository has modified tracked files. Commit, stash, or allow dirty checkout before switching versions."
        return result

    if not execute:
        result["comparison"] = compare_revisions(root, str(target["checkout_ref"]))
        return result

    try:
        now = compare_revisions(root, str(target["checkout_ref"]))
        if expected_current or expected_selected:
            if now["current"] != expected_current or now["selected"] != expected_selected:
                raise ValueError("The source or selected revision changed after confirmation. Review the changes again.")
        selected_commit = now["selected"]
        result["target"]["commit"] = selected_commit
        if restart_host:
            verify_host_preflight(root, moonraker_url)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        result.update(status="blocked", message=str(exc))
        return result

    checkout_error = None
    start_error = None
    stop_requested = False
    try:
        if restart_host:
            stop_requested = True
            service_command("stop")
        checkout_target = str(target["checkout_ref"]) if target.get("kind") == "branch" else selected_commit
        checkout = run_git(root, ["checkout", checkout_target])
        if not checkout.ok:
            checkout_error = checkout.stderr.strip() or checkout.stdout.strip() or "Git checkout failed"
        elif run_git(root, ["rev-parse", "HEAD"]).stdout.strip() != selected_commit:
            # A local branch may have moved during checkout. Restore the reviewed commit.
            restored = run_git(root, ["checkout", "--detach", selected_commit])
            checkout_error = ("The selected branch moved during checkout; restored the reviewed commit in detached mode."
                              if restored.ok else "The selected branch moved and the reviewed commit could not be restored.")
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        checkout_error = str(exc)
    finally:
        if stop_requested:
            try:
                final_head = run_git(root, ["rev-parse", "HEAD"])
                final_dirty = run_git(root, ["status", "--porcelain", "--untracked-files=no"])
                if (not final_head.ok or final_head.stdout.strip() not in {now["current"], selected_commit}
                        or not final_dirty.ok or final_dirty.stdout.strip()):
                    raise ValueError("The source changed unexpectedly. Klipper was left stopped; inspect the repository before starting it.")
                service_command("start")
            except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
                start_error = str(exc)
    if checkout_error or start_error:
        result["status"] = "failed"
        result["error"] = "; ".join(filter(None, [checkout_error, f"Failed to start Klipper: {start_error}" if start_error else None]))
        return result

    refreshed = inspect_firmware_repo(FirmwareRepoOptions(str(active["name"]), str(root), refresh=False))
    result["status"] = "ok"
    result["repository_after"] = {
        "version": refreshed.get("version"),
        "head": refreshed.get("head"),
        "full_head": refreshed.get("full_head"),
        "branch": refreshed.get("branch"),
        "dirty": refreshed.get("dirty"),
    }
    if restart_host:
        try:
            result["host"] = verify_running_host(root, moonraker_url)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            result["status"] = "failed"
            result["error"] = f"Source checkout changed, but host restart or verification failed: {exc}"
    return result


def moonraker_info(base_url: str) -> dict[str, Any]:
    with urlopen(base_url.rstrip("/") + "/printer/info", timeout=5) as response:
        payload = json.load(response)
    info = payload.get("result")
    if not isinstance(info, dict):
        raise ValueError("Moonraker returned invalid printer info")
    return info


def verify_host_preflight(root: Path, base_url: str) -> None:
    from .dfu_flash import require_idle_printer
    require_idle_printer(base_url)
    info = moonraker_info(base_url)
    host_path = info.get("klipper_path")
    if not host_path or Path(str(host_path)).expanduser().resolve() != root.resolve():
        raise ValueError("The selected repository is not the running Klipper host source.")
    status = subprocess.run(["systemctl", "is-active", "klipper"], capture_output=True, text=True, timeout=15, check=False)
    if status.returncode != 0 or status.stdout.strip() != "active":
        raise ValueError("Klipper service is not active; refusing to change the running host.")
    pid = subprocess.run(["systemctl", "show", "--property=MainPID", "--value", "klipper"], capture_output=True, text=True, timeout=15, check=False)
    if pid.returncode or not str(info.get("process_id") or "").isdigit() or pid.stdout.strip() != str(info["process_id"]):
        raise ValueError("The Klipper service does not match Moonraker's running host; refusing to restart it.")


def service_command(action: str) -> None:
    result = subprocess.run(["sudo", "-n", "systemctl", action, "klipper"], capture_output=True, text=True, timeout=60, check=False)
    if result.returncode:
        raise RuntimeError(f"Could not {action} Klipper: {(result.stderr or result.stdout).strip()}")


def verify_running_host(root: Path, base_url: str, timeout: int = 45) -> dict[str, Any]:
    head = run_git(root, ["rev-parse", "HEAD"])
    describe = run_git(root, ["describe", "--tags", "--always", "--long"])
    if not head.ok or not describe.ok:
        raise RuntimeError("Could not identify the selected host revision")
    deadline = time.monotonic() + timeout
    last_error = "host did not report its version"
    while time.monotonic() < deadline:
        try:
            info = moonraker_info(base_url)
            version = str(info.get("software_version") or "")
            match = re.search(r"-g([0-9a-f]{7,40})(?:-dirty)?$", version, re.IGNORECASE)
            matches = bool(match and head.stdout.strip().lower().startswith(match.group(1).lower())) or version == describe.stdout.strip()
            if matches and Path(str(info.get("klipper_path") or "")).resolve() == root.resolve():
                return {"status": "verified", "version": version, "state": info.get("state"), "message": info.get("state_message")}
            last_error = f"running host reports {version or 'unknown version'}"
        except (OSError, ValueError, AttributeError, TypeError) as exc:
            last_error = str(exc)
        time.sleep(1)
    raise RuntimeError(f"Could not verify the selected host revision: {last_error}")


def resolve_checkout_ref(active: dict[str, Any], firmware_ref: str) -> dict[str, Any]:
    if firmware_ref == "previous_artifact":
        raise ValueError("previous_artifact is a firmware artifact selection, not a git repository version.")

    if firmware_ref == "current":
        return {
            "kind": "current",
            "requested": firmware_ref,
            "checkout_ref": active.get("full_head") or active.get("head") or "HEAD",
        }

    if firmware_ref == "latest":
        raise ValueError("Switch to the local tracking branch first, then use the Mainsail update manager to update it.")

    if firmware_ref == "return_to_main_branch":
        branch = active.get("return_branch")
        if not branch:
            raise ValueError("Cannot determine the local tracking branch. Select a branch manually.")
        return {"kind": "branch", "requested": firmware_ref, "checkout_ref": branch,
                "label": f"Return to {branch} (local branch)"}

    for option in active.get("version_options", []):
        if option.get("value") == firmware_ref:
            return {
                "kind": option.get("kind"),
                "requested": firmware_ref,
                "checkout_ref": option.get("ref") or option.get("value"),
                "label": option.get("label"),
            }

    return {
        "kind": "ref",
        "requested": firmware_ref,
        "checkout_ref": firmware_ref,
    }


def firmware_version_options(
    root: Path,
    current_version: str | None,
    current_head: str | None,
    branch: str | None,
    upstream: str | None,
    return_branch: str | None = None,
) -> list[dict[str, Any]]:
    options: list[dict[str, Any]] = []
    options.append(
        {
            "kind": "current",
            "value": "current",
            "label": f"Current ({current_version or current_head or 'unknown'})",
            "ref": current_head,
        }
    )

    if return_branch and not branch:
        options.append({"kind": "branch", "value": "return_to_main_branch", "label": f"Return to {return_branch} (local branch)", "ref": return_branch})

    if branch:
        options.append(
            {
                "kind": "branch",
                "value": branch,
                "label": f"Branch {branch}",
                "ref": branch,
            }
        )

    for commit, label, subject in list_recent_revisions(root, upstream or "HEAD"):
        options.append({"kind": "commit", "value": commit, "version": label, "label": f"{label} · {subject}" if subject else label, "ref": commit, "subject": subject})

    for tag in list_recent_tags(root):
        options.append(
            {
                "kind": "tag",
                "value": tag,
                "label": tag,
                "ref": tag,
            }
        )

    options.append(
        {
            "kind": "previous_artifact",
            "value": "previous_artifact",
            "label": "Previous built firmware artifact",
            "ref": None,
            "available": False,
        }
    )
    return dedupe_version_options(options)


def find_return_branch(root: Path) -> str | None:
    remote = run_git(root, ["symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"])
    default = remote.stdout.strip().removeprefix("origin/") if remote.ok else ""
    candidates = list(dict.fromkeys([default, "main", "master"]))
    for name in candidates:
        if name and run_git(root, ["show-ref", "--verify", "--quiet", f"refs/heads/{name}"]).ok:
            return name
    return None


def list_recent_revisions(root: Path, ref: str, limit: int = 30) -> list[tuple[str, str, str]]:
    history = run_git(root, ["log", f"--max-count={limit}", "--format=%H%x09%s", ref])
    if not history.ok:
        return []
    revisions = []
    for line in history.stdout.splitlines():
        commit, _, subject = line.partition("\t")
        commit = commit.strip()
        if not commit:
            continue
        description = run_git(root, ["describe", "--tags", "--always", "--long", commit])
        revisions.append((commit, description.stdout.strip() if description.ok else commit[:12], subject.strip()))
    return revisions


def compare_revisions(root: Path, target: str, limit: int = 20) -> dict[str, Any]:
    resolved = run_git(root, ["rev-parse", "--verify", "--end-of-options", f"{target}^{{commit}}"])
    head = run_git(root, ["rev-parse", "--verify", "HEAD^{commit}"])
    if not resolved.ok or not head.ok:
        raise ValueError("Cannot compare the selected revision with the current host.")
    current, selected = head.stdout.strip(), resolved.stdout.strip()
    comparison: dict[str, Any] = {"current": current, "selected": selected}
    for name, revision_range in (("removed", f"{selected}..{current}"), ("added", f"{current}..{selected}")):
        count = run_git(root, ["rev-list", "--count", revision_range])
        log = run_git(root, ["log", f"--max-count={limit}", "--format=%h%x09%s", revision_range])
        if not count.ok or not log.ok or not count.stdout.strip().isdigit():
            raise ValueError("Could not retrieve the changes between the selected revisions.")
        comparison[name] = {"count": int(count.stdout.strip()), "commits": [line.replace("\t", " ", 1) for line in log.stdout.splitlines()]}
    return comparison


def list_recent_tags(root: Path, limit: int = 20) -> list[str]:
    result = run_git(
        root,
        [
            "for-each-ref",
            "--sort=-creatordate",
            f"--count={limit}",
            "--format=%(refname:short)",
            "refs/tags",
        ],
    )
    if not result.ok:
        return []

    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def dedupe_version_options(options: list[dict[str, Any]]) -> list[dict[str, Any]]:
    deduped: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for option in options:
        key = (str(option.get("kind")), str(option.get("value")))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(option)

    return deduped


def update_status(root: Path, upstream: str | None) -> dict[str, Any]:
    if not upstream:
        return {
            "available": False,
            "status": "no_upstream",
            "message": "No upstream tracking branch is configured.",
        }

    result = run_git(root, ["rev-list", "--left-right", "--count", f"HEAD...{upstream}"])
    if not result.ok:
        return {
            "available": False,
            "status": "failed",
            "message": result.stderr.strip() or result.stdout.strip(),
        }

    parts = result.stdout.strip().split()
    ahead = int(parts[0]) if len(parts) > 0 and parts[0].isdigit() else 0
    behind = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0

    return {
        "available": True,
        "status": "ok",
        "ahead": ahead,
        "behind": behind,
        "update_available": behind > 0,
    }


def detect_project(name: str, remote: str, describe: str) -> str:
    text = f"{name} {remote} {describe}".lower()
    if "kalico" in text:
        return "kalico"
    if "klipper" in text:
        return "klipper"
    return name


def run_git(root: Path, args: list[str]) -> "GitResult":
    result = subprocess.run(
        ["git", *args],
        cwd=str(root),
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
    )
    return GitResult(result.returncode, result.stdout, result.stderr)


@dataclass
class GitResult:
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0
