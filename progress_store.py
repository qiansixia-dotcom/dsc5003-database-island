import json
import os
import tempfile
import threading
from pathlib import Path


class ProgressConflict(Exception):
    def __init__(self, current):
        self.current = current


class ProgressStore:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.path = self.folder / "learning-progress.json"
        self.lock = threading.Lock()

    def read(self):
        with self.lock:
            return self._read()

    def _read(self):
        if not self.path.exists():
            return {"revision": 0, "state": None}
        current = json.loads(self.path.read_text())
        if not isinstance(current, dict) or not isinstance(current.get("revision"), int) or not isinstance(current.get("state"), dict):
            raise ValueError("本地记录文件异常；未覆盖旧文件，请先检查备份。")
        return current

    def write(self, state, revision):
        if not isinstance(state, dict) or state.get("version") != 1 or not isinstance(state.get("records"), dict) or not isinstance(state.get("bookmarks"), list):
            raise ValueError("不是本站的学习记录格式。")
        with self.lock:
            current = self._read()
            if revision != current["revision"]:
                raise ProgressConflict(current)
            updated = {"revision": current["revision"] + 1, "state": state}
            self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
            if current["state"] is not None:
                self._atomic_write(self.folder / "learning-progress.previous.json", current)
            self._atomic_write(self.path, updated)
            return {"revision": updated["revision"]}

    def _atomic_write(self, target, content):
        descriptor, temporary = tempfile.mkstemp(prefix=".progress-", dir=self.folder)
        try:
            with os.fdopen(descriptor, "w") as stream:
                json.dump(content, stream, ensure_ascii=False, allow_nan=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
