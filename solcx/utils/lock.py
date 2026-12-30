import os
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any, Union

if sys.platform == "win32":
    import msvcrt

    OPEN_MODE = os.O_RDWR | os.O_CREAT | os.O_TRUNC
else:
    import fcntl

    NON_BLOCKING = fcntl.LOCK_EX | fcntl.LOCK_NB
    BLOCKING = fcntl.LOCK_EX

_locks: dict[str, Union["UnixLock", "WindowsLock"]] = {}
_base_lock = threading.Lock()


def get_process_lock(lock_id: str) -> Union["UnixLock", "WindowsLock"]:
    with _base_lock:
        if lock_id not in _locks:
            if sys.platform == "win32":
                _locks[lock_id] = WindowsLock(lock_id)
            else:
                _locks[lock_id] = UnixLock(lock_id)
        return _locks[lock_id]


def _lock_file_name(lock_id: str) -> str:
    if sys.platform == "win32":
        return f".solcx-lock-{lock_id}"

    # The temp dir is often shared (e.g. /tmp), so include the user id.
    # Otherwise a lock file left by one user blocks every other user.
    # Use the effective user id: it owns the files this process creates.
    return f".solcx-lock-{os.geteuid()}-{lock_id}"


class _ProcessLock:
    """
    Ensure an action is both thread-safe and process-safe.
    """

    def __init__(self, lock_id: str) -> None:
        self._lock = threading.Lock()
        self._lock_path = Path(tempfile.gettempdir()).joinpath(_lock_file_name(lock_id))
        self._lock_file = self._lock_path.open("w")


class UnixLock(_ProcessLock):
    def __enter__(self) -> None:
        self.acquire(True)

    def __exit__(self, *args: Any) -> None:
        self.release()

    def acquire(self, blocking: bool) -> bool:
        if sys.platform != "win32":
            if not self._lock.acquire(blocking):
                return False
            try:
                fcntl.flock(self._lock_file, BLOCKING if blocking else NON_BLOCKING)
            except BlockingIOError:
                self._lock.release()
                return False
            return True

        raise RuntimeError("UnixLock is not available on Windows.")

    def release(self) -> None:
        if sys.platform != "win32":
            fcntl.flock(self._lock_file, fcntl.LOCK_UN)
            self._lock.release()
            return

        raise RuntimeError("UnixLock is not available on Windows.")


class WindowsLock(_ProcessLock):
    def __enter__(self) -> None:
        self.acquire(True)

    def __exit__(self, *args: Any) -> None:
        self.release()

    def acquire(self, blocking: bool) -> bool:
        if sys.platform == "win32":
            if not self._lock.acquire(blocking):
                return False
            while True:
                try:
                    fd = os.open(self._lock_path, OPEN_MODE)
                    msvcrt.locking(fd, msvcrt.LK_LOCK if blocking else msvcrt.LK_NBLCK, 1)
                    self._fd = fd
                    return True
                except OSError:
                    if not blocking:
                        self._lock.release()
                        return False

        raise RuntimeError("WindowsLock is only available on Windows.")

    def release(self) -> None:
        if sys.platform == "win32":
            msvcrt.locking(self._fd, msvcrt.LK_UNLCK, 1)
            self._lock.release()
            return

        raise RuntimeError("WindowsLock is only available on Windows.")
