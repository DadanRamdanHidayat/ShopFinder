"""Menjalankan pipeline (Bronze -> Silver -> Gold -> Neon) dari dashboard admin.

Berjalan sebagai proses terpisah (`python -m pipeline.run --to-neon`), hanya satu pada satu waktu.
Status disimpan di memori proses web ini. Di paket portable (PyInstaller) fitur ini dimatikan karena
kode pipeline tidak ikut dikemas.
"""
import os
import subprocess
import sys
import threading
import time
from collections import deque

from common.paths import ROOT

_lock = threading.Lock()
_state = {"status": "idle", "started": None, "finished": None, "lines": deque(maxlen=60), "code": None}


def available():
    return not getattr(sys, "frozen", False) and os.path.isdir(os.path.join(ROOT, "pipeline"))


def snapshot():
    with _lock:
        return {"status": _state["status"], "started": _state["started"], "finished": _state["finished"],
                "code": _state["code"], "lines": list(_state["lines"]), "available": available()}


def _reader(proc):
    for line in proc.stdout:
        with _lock:
            _state["lines"].append(line.rstrip()[:300])
    code = proc.wait()
    with _lock:
        _state.update(status="ok" if code == 0 else "error", finished=time.time(), code=code)


def start(seed=42):
    """Mulai pipeline. Return False bila sudah ada yang berjalan."""
    if not available():
        raise RuntimeError("Pipeline tidak tersedia di versi portable.")
    with _lock:
        if _state["status"] == "running":
            return False
        _state.update(status="running", started=time.time(), finished=None, code=None)
        _state["lines"].clear()
        _state["lines"].append("Memulai pipeline (Bronze -> Silver -> Gold -> Neon)...")
    proc = subprocess.Popen([sys.executable, "-m", "pipeline.run", "--to-neon", "--seed", str(int(seed))],
                            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            env={**os.environ, "PYTHONUNBUFFERED": "1"})
    threading.Thread(target=_reader, args=(proc,), daemon=True).start()
    return True