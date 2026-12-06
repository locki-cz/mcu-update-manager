from __future__ import annotations

from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from mcu_update_manager.firmware_source import compare_revisions, switch_firmware_ref
from mcu_update_manager.build_firmware import prepare_selected_source


class FirmwareSourceTest(unittest.TestCase):
    def test_moving_tag_cannot_change_reviewed_checkout(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = init_repo(Path(directory))
            selected = git(repo, "rev-parse", "HEAD")
            git(repo, "tag", "selected")
            (repo / "file.txt").write_text("second\n", encoding="utf-8")
            git(repo, "commit", "-am", "second")
            def service(action):
                if action == "stop":
                    git(repo, "tag", "-f", "selected", "HEAD")
            with patch("mcu_update_manager.firmware_source.verify_host_preflight"), \
                 patch("mcu_update_manager.firmware_source.verify_running_host", return_value={"state": "ready"}), \
                 patch("mcu_update_manager.firmware_source.service_command", side_effect=service):
                result = switch_firmware_ref(firmware_ref="selected", klipper_path=str(repo), kalico_path=None,
                                             execute=True, restart_host=True)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(git(repo, "rev-parse", "HEAD"), selected)

    def test_building_old_ref_uses_detached_worktree(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo = Path(temp_dir) / "repo"
            repo.mkdir()
            init_repo(repo)
            old_head = git(repo, "rev-parse", "HEAD")
            (repo / "file.txt").write_text("second\n", encoding="utf-8")
            git(repo, "add", "file.txt")
            git(repo, "commit", "-m", "second")
            current_head = git(repo, "rev-parse", "HEAD")
            worktree = Path(temp_dir) / "old-source"
            prepare_selected_source(repo, old_head, worktree, Path(temp_dir) / "build.log")
            self.assertEqual(git(repo, "rev-parse", "HEAD"), current_head)
            self.assertEqual((worktree / "file.txt").read_text(), "first\n")
            git(repo, "worktree", "remove", "--force", str(worktree))

    def test_switch_firmware_ref_checks_out_tag(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo = init_repo(Path(temp_dir))
            first_head = git(repo, "rev-parse", "HEAD")
            git(repo, "tag", "v1.0.0")
            (repo / "file.txt").write_text("second\n", encoding="utf-8")
            git(repo, "add", "file.txt")
            git(repo, "commit", "-m", "second")

            result = switch_firmware_ref(
                firmware_ref="v1.0.0",
                klipper_path=str(repo),
                kalico_path=None,
                execute=True,
            )

            self.assertEqual(result["status"], "ok")
            self.assertEqual(git(repo, "rev-parse", "HEAD"), first_head)

    def test_switch_firmware_ref_blocks_dirty_checkout(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo = init_repo(Path(temp_dir))
            git(repo, "tag", "v1.0.0")
            (repo / "file.txt").write_text("dirty\n", encoding="utf-8")

            result = switch_firmware_ref(
                firmware_ref="v1.0.0",
                klipper_path=str(repo),
                kalico_path=None,
                execute=True,
            )

            self.assertEqual(result["status"], "blocked")

    def test_switch_firmware_ref_preserves_untracked_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo = init_repo(Path(temp_dir))
            old_head = git(repo, "rev-parse", "HEAD")
            (repo / "file.txt").write_text("second\n", encoding="utf-8")
            git(repo, "add", "file.txt")
            git(repo, "commit", "-m", "second")
            (repo / "local-custom.cfg").write_text("custom\n", encoding="utf-8")
            result = switch_firmware_ref(
                firmware_ref=old_head, klipper_path=str(repo), kalico_path=None, execute=True,
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual((repo / "local-custom.cfg").read_text(), "custom\n")

    def test_return_to_local_branch_preserves_untracked_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo = init_repo(Path(temp_dir))
            git(repo, "branch", "-M", "main")
            git(repo, "checkout", "--detach")
            (repo / "local-custom.cfg").write_text("custom\n", encoding="utf-8")
            with patch("mcu_update_manager.firmware_source.verify_host_preflight"), \
                 patch("mcu_update_manager.firmware_source.service_command") as service, \
                 patch("mcu_update_manager.firmware_source.verify_running_host", return_value={"state": "ready"}):
                result = switch_firmware_ref(firmware_ref="return_to_main_branch", klipper_path=str(repo), kalico_path=None, execute=True, restart_host=True)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(git(repo, "branch", "--show-current"), "main")
            self.assertEqual((repo / "local-custom.cfg").read_text(), "custom\n")
            self.assertEqual([call.args[0] for call in service.call_args_list], ["stop", "start"])

    def test_invalid_ref_is_blocked_without_stopping_host(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo = init_repo(Path(temp_dir))
            with patch("mcu_update_manager.firmware_source.verify_host_preflight"), \
                 patch("mcu_update_manager.firmware_source.service_command") as service:
                result = switch_firmware_ref(firmware_ref="nonexistent-ref", klipper_path=str(repo), kalico_path=None, execute=True, restart_host=True)
            self.assertEqual(result["status"], "blocked")
            service.assert_not_called()

    def test_compare_lists_removed_and_added_commits(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo = init_repo(Path(temp_dir))
            base = git(repo, "rev-parse", "HEAD")
            git(repo, "checkout", "-b", "other")
            (repo / "file.txt").write_text("other\n", encoding="utf-8")
            git(repo, "commit", "-am", "other change")
            other = git(repo, "rev-parse", "HEAD")
            git(repo, "checkout", "--detach", base)
            (repo / "file.txt").write_text("current\n", encoding="utf-8")
            git(repo, "commit", "-am", "current change")
            comparison = compare_revisions(repo, other)
            self.assertEqual(comparison["removed"]["count"], 1)
            self.assertIn("current change", comparison["removed"]["commits"][0])
            self.assertEqual(comparison["added"]["count"], 1)
            self.assertIn("other change", comparison["added"]["commits"][0])

    def test_changed_preview_blocks_before_stopping_host(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo = init_repo(Path(temp_dir))
            with patch("mcu_update_manager.firmware_source.service_command") as service:
                result = switch_firmware_ref(firmware_ref="HEAD", klipper_path=str(repo), kalico_path=None,
                                             execute=True, restart_host=True, expected_current="wrong", expected_selected="wrong")
            self.assertEqual(result["status"], "blocked")
            service.assert_not_called()


def init_repo(path: Path) -> Path:
    git(path, "init")
    git(path, "config", "user.email", "test@example.invalid")
    git(path, "config", "user.name", "mcu-update-manager Test")
    (path / "file.txt").write_text("first\n", encoding="utf-8")
    git(path, "add", "file.txt")
    git(path, "commit", "-m", "first")
    return path


def git(path: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=str(path),
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


if __name__ == "__main__":
    unittest.main()
