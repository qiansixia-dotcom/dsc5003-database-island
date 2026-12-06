import json
import tempfile
import unittest
from pathlib import Path

from progress_store import ProgressConflict, ProgressStore


class ProgressStoreTests(unittest.TestCase):
    def test_restart_conflict_and_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            store = ProgressStore(folder)
            self.assertEqual(store.read(), {"revision": 0, "state": None})
            first = {"version": 1, "records": {"ra-project": {"attempts": 1}}, "bookmarks": []}
            store.write(first, 0)
            restarted = ProgressStore(folder)
            self.assertEqual(restarted.read()["state"], first)
            with self.assertRaises(ProgressConflict):
                restarted.write({"version": 1, "records": {}, "bookmarks": []}, 0)
            self.assertEqual(restarted.read()["state"], first)
            second = {**first, "notes": {"ra-project": "留两行，去掉重复"}}
            restarted.write(second, 1)
            previous = json.loads((Path(folder) / "learning-progress.previous.json").read_text())
            self.assertEqual(previous["state"], first)
            self.assertEqual(restarted.read()["state"], second)
            self.assertEqual(store.path.stat().st_mode & 0o777, 0o600)

    def test_corrupt_file_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            store = ProgressStore(folder)
            store.path.write_text("broken old progress")
            with self.assertRaises(ValueError):
                store.write({"version": 1, "records": {}, "bookmarks": []}, 0)
            self.assertEqual(store.path.read_text(), "broken old progress")

    def test_invalid_state_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            store = ProgressStore(folder)
            for state in [None, {}, {"version": 1, "records": [], "bookmarks": []}]:
                with self.assertRaises(ValueError):
                    store.write(state, 0)
            self.assertFalse(store.path.exists())


if __name__ == "__main__":
    unittest.main()
