"""Coordinate firmware operations with the local aldis agent."""

from contextlib import contextmanager
import os
import stat
from pathlib import Path


class OperationLockError(RuntimeError):
    pass


@contextmanager
def aldis_operation_lock(path: str = "/tmp/aldis.lock"):
    try:
        import fcntl
    except ImportError as exc:
        raise RuntimeError("Firmware operations require Linux file locking.") from exc
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        try:
            fd = os.open(path, flags)
        except FileNotFoundError:
            try:
                fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o644)
                try:
                    os.fchmod(fd, 0o644)
                except BaseException:
                    os.close(fd)
                    raise
            except FileExistsError:
                fd = os.open(path, flags)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise OSError("Firmware lock must be a regular file, not a pipe or device.")
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BaseException:
            os.close(fd)
            raise
    except BlockingIOError as exc:
        raise OperationLockError("Another firmware operation is running (aldis lock is held).") from exc
    except OSError as exc:
        raise OperationLockError(f"Cannot acquire firmware operation lock {Path(path)}: {exc}") from exc
    try:
        yield
    finally:
        os.close(fd)
