import multiprocessing as mp
import os
import sys
import tempfile
import threading

import pytest

import solcx
from solcx.utils import lock


class ThreadWrap:
    def __init__(self, fn, *args, **kwargs):
        self.exc = None
        self.t = threading.Thread(target=self.wrap, args=(fn,) + args, kwargs=kwargs)
        self.t.start()

    def wrap(self, fn, *args, **kwargs):
        try:
            fn(*args, **kwargs)
        except Exception as e:
            self.exc = e

    def join(self):
        self.t.join()
        if self.exc is not None:
            raise self.exc


@pytest.mark.skipif("'--no-install' in sys.argv")
def test_threadlock(nosolc):
    threads = [ThreadWrap(solcx.install_solc, "0.6.9") for i in range(4)]
    for t in threads:
        t.join()


@pytest.mark.skipif("'--no-install' in sys.argv")
def test_processlock(nosolc):
    # have to use a context here to prevent a conflict with tqdm
    ctx = mp.get_context("spawn")
    threads = [ctx.Process(target=solcx.install_solc, args=("0.6.9",)) for i in range(4)]
    for t in threads:
        t.start()
    solcx.install_solc("0.6.9")
    for t in threads:
        t.join()
        assert t.exitcode == 0


@pytest.mark.skipif(sys.platform == "win32", reason="Windows temp dirs are already per user")
@pytest.mark.skipif(sys.platform != "win32" and os.geteuid() == 0, reason="root can write any file")
def test_lock_ignores_lock_file_of_other_user(tmp_path, monkeypatch):
    # Simulate a lock file left behind by another user in a shared temp dir.
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(lock, "_locks", {})
    other_users_lock = tmp_path / ".solcx-lock-9.9.9"
    other_users_lock.touch()
    other_users_lock.chmod(0o444)

    process_lock = lock.get_process_lock("9.9.9")
    assert process_lock.acquire(False)
    process_lock.release()
