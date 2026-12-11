"""Offline fixtures. No external process, real services, network or model needed."""
import hashlib
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

m = runpy.run_path(str(Path(__file__).resolve().parents[2] / "tools/aiw-inference.py"))
g = m["main"].__globals__


class Update(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.before = {name: ("before " + name).encode() for name in m["FILES"]}
        for name, content in self.before.items():
            (self.root / name).write_bytes(content)

    def test_rollback(self):
        backup = self.root / "trial"
        with patch.dict(g["host"], render=lambda folder: None), patch.dict(g, integrity=lambda *a: None):
            m["transaction"](self.root, backup, {"candidate": True})
        (self.root / m["APPROVAL"]).write_bytes(b"new")
        m["restore"](self.root, backup)
        for name, content in self.before.items():
            self.assertEqual((self.root / name).read_bytes(), content)
        (backup / m["APPROVAL"]).write_bytes(b"changed")
        (self.root / m["HOST"]).write_bytes(b"selected")
        with self.assertRaises(ValueError):
            m["restore"](self.root, backup)
        self.assertEqual((self.root / m["HOST"]).read_bytes(), b"selected")

    def test_render_failure(self):
        def fail(folder):
            (folder / m["FILES"][-1]).write_bytes(b"partial")
            raise RuntimeError()
        with patch.dict(g["host"], render=fail), self.assertRaises(RuntimeError):
            m["transaction"](self.root, self.root / "trial", {})
        for name, content in self.before.items():
            self.assertEqual((self.root / name).read_bytes(), content)

    def test_foreign_listener_or_manual_engine(self):
        for result in [([{"port": 8080}], {}), ([], {2: {"name": "STRATA.EXE"}}), ([], {})]:
            with patch.dict(g["aiw"], windows_tcp_process_inventory=lambda ports: result), self.assertRaises(ValueError):
                m["stopped"](self.root, {"services": {}})
        record = g["aiw"]["windows_supervisor_state_path"](self.root)
        record.parent.mkdir()
        record.touch()
        with self.assertRaises(ValueError):
            m["stopped"](self.root, {"services": {}})

    def test_pins_and_drift(self):
        self.assertEqual(sum(n for n, _ in m["SHARDS"]), 111334654784)
        self.assertEqual(m["PINS"]["q4_revision"], "38bb39ee97821de2c9009abb7e93950eec396e66")
        spec = [(1, hashlib.sha256(b"x").hexdigest())] * 4
        with patch.dict(g, SHARDS=spec):
            paths = list(map(Path, m["shards"](self.root)))
            for p in paths:
                p.write_bytes(b"x")
            self.assertEqual(m["qualify"](self.root), str(paths[0]))
            paths[-1].write_bytes(b"y")
            with self.assertRaises(ValueError):
                m["qualify"](self.root)

    def test_isolation(self):
        with patch.dict(os.environ, STRATA_API_KEY="secret", STRATA_UPDATE_TRUSTED_KEYS="override"):
            env = m["isolated"](self.root)
        self.assertNotIn("STRATA_API_KEY", env)
        self.assertNotIn("STRATA_UPDATE_TRUSTED_KEYS", env)
        self.assertEqual(env["STRATA_REQUIRE_SIGNED_COMPONENTS"], "1")
        self.assertTrue(Path(env["LOCALAPPDATA"]).is_relative_to(self.root))
        with self.assertRaises(ValueError):
            m["test_root"](self.root, self.root)

    def test_only_intent_is_seeded(self):
        target = self.root / "test"
        (self.root / "instance.yaml").write_bytes(b"intent")
        (self.root / "metrics.db").write_bytes(b"history")
        plan = {"sources": {"instance/instance.yaml": hashlib.sha256(b"intent").hexdigest()}}
        m["seed_test"](self.root, target, plan)
        self.assertFalse((target / "data/metrics.db").exists())
        (target / "instance.yaml").write_bytes(b"private")
        with self.assertRaises(ValueError):
            m["seed_test"](self.root, target, plan)
        self.assertEqual((target / "instance.yaml").read_bytes(), b"private")

    def test_unsigned_or_changed_component(self):
        exe = self.root / "engine.exe"
        exe.write_bytes(b"ok")
        engine = dict(exe=str(exe), libs=[], files={str(exe): m["digest"](exe)})
        cfg = {"exe": "old"}
        self.assertEqual(m["bind"](cfg, engine)["exe"], str(exe))
        self.assertEqual(cfg["exe"], "old")
        with self.assertRaises(ValueError):
            m["bind"]({"vision": {"exe": "unlisted.exe"}}, engine)
        exe.write_bytes(b"drift")
        with self.assertRaises(ValueError):
            m["check_files"](engine["files"])


if __name__ == "__main__":
    unittest.main()
