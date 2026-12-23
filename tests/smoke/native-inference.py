"""Offline fixtures. No external process, real services, network or model needed."""
from contextlib import nullcontext
import hashlib
import json
import io
import zipfile
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

m = runpy.run_path(str(Path(__file__).resolve().parents[2] / "tools/aiw-inference.py"))
guide = runpy.run_path(str(Path(__file__).resolve().parents[2] / "tools/aiw-maintain.py"))
launch = runpy.run_path(str(Path(__file__).resolve().parents[2] / "tools/aiw-launch.py"))
g = m["main"].__globals__


class Update(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.before = {name: ("before " + name).encode() for name in m["FILES"]}
        for name, content in self.before.items():
            (self.root / name).write_bytes(content)

    def paths_menu(self, data, answers):
        collect = Mock(return_value=data)
        module = {"collect": collect, "local": Path}
        catalog = Mock(return_value={})
        with patch.object(runpy, "run_path", return_value=module), \
                patch.dict(launch["show_paths"].__globals__, catalog_view=catalog), \
                patch.dict(os.environ, SystemRoot=str(self.root)), \
                patch("subprocess.run") as editor, patch("os.startfile", create=True) as explorer, \
                patch("builtins.input", side_effect=answers), patch("sys.stdout", new_callable=io.StringIO) as output:
            launch["show_paths"](self.root)
        return output.getvalue(), catalog, editor, explorer, collect

    def test_paths_with_strata_snapshot(self):
        roots = dict(engine="terminal", data="configs", model="models",
                     engine_executable="strata.exe", config="native.json")
        host = {"dispatcher": {"directory": str(self.root)}, "snapshot_references": roots}
        data = {"configured": host, "observed": [], "errors": {}}
        for original in (None, dict(roots, data="original", config="original.json")):
            if original:
                data["original"] = {"snapshot_references": original}
            screen, init, editor, explorer, collect = self.paths_menu(data, ["i"])
            self.assertIn("First setup: press i", screen)
            self.assertIn("Create runtime.local.yaml", screen)
            self.assertNotIn("strata.exe", screen)
            self.assertNotIn("native.json", screen)
            self.assertNotIn("processes found", screen)
            init.assert_called_once_with(self.root, original or roots)
            editor.assert_called_once()
            self.assertEqual(editor.call_args.args[0][-1], self.root / "runtime.local.yaml")
            explorer.assert_not_called()
            collect.assert_called_once_with(self.root, [], details=False)

    def test_paths_edit_and_open_folder(self):
        host = {"dispatcher": {"directory": str(self.root), "runtime_file_present": True}}
        data = {"configured": host, "observed": [], "errors": {}}
        screen, catalog, editor, explorer, _ = self.paths_menu(data, ["e"])
        self.assertNotIn("First setup", screen)
        self.assertIn("Edit build and model paths", screen)
        editor.assert_called_once()
        catalog.assert_not_called()
        screen, _, editor, explorer, _ = self.paths_menu(data, ["f", "99", "1", ""])
        self.assertIn("AIW service settings:", screen)
        self.assertIn("Instances with launches, ensembles and profiles:", screen)
        explorer.assert_called_once_with(str(self.root), "explore")
        editor.assert_not_called()

    def test_paths_optional_diagnostics(self):
        host = {"snapshot_references": {"engine": "terminal", "config": "native.json"},
                "matches_snapshot": {"server": False}}
        data = {"configured": host, "observed": [], "errors": {}}
        screen, catalog, editor, _, _ = self.paths_menu(data, ["i", "d", "", ""])
        self.assertIn("Setup unavailable", screen)
        self.assertIn("Run configuration:\n     native.json", screen)
        self.assertIn("Server script: CHANGED", screen)
        self.assertIn("normal when services are stopped", screen)
        catalog.assert_not_called()
        editor.assert_not_called()

    def test_inference_first_screen(self):
        plan = dict(ensemble="reference", services={"strata": dict(backend="strata",
                    declared={"context": 8192}, readiness={"model": "example"})})
        for key, action in (("1", "n"), ("2", "s"), ("s", "s"), ("", "")):
            with patch("builtins.input", return_value=key), patch("sys.stdout", new_callable=io.StringIO) as output:
                self.assertEqual(launch["choose_action"]({}, plan, True), action)
            screen = output.getvalue()
            self.assertIn("1  Create a new start configuration", screen)
            self.assertIn("2  Edit, preview or start", screen)
            self.assertIn("Only the launch file is created", screen)
            self.assertNotIn("{", screen)
            self.assertIn("paths in menu 6", screen)
            self.assertNotIn("YAML", screen)

    def test_missing_host_has_a_short_message(self):
        with patch.dict(launch["aiw"], default_dir=lambda: self.root / "empty"):
            with self.assertRaisesRegex(SystemExit, "Inference unavailable.*native-host.json"):
                launch["cli"]()

    def test_run_shortcuts(self):
        import sys
        u, lifecycle = launch["u"], launch["m"]
        config = {"services": {"dispatcher": {"working_directory": str(self.root), "environment": {}}}}
        plan = {"ensemble": "original", "instance": "Lab", "aliases": ["agent"],
                "services": {"strata": {"roots": dict(engine="term", data="data", model="models")}}}
        file = self.root / "inference-selection.json"
        state = dict(active="daily", files=lifecycle.fingerprints(self.root))
        u.save(file, state)
        run, stop, start = Mock(return_value=b""), Mock(), Mock()
        ctx = launch["main"].__globals__
        with patch.dict(launch["aiw"], default_dir=lambda: self.root, windows_start_lock=lambda _: nullcontext(),
                        verified_windows_supervisor_pid=lambda _: 123), \
                patch.dict(u.host, load=lambda _: config), patch.object(u, "integrity") as integrity, \
                patch.multiple(lifecycle, snapshot=Mock(return_value=(None, plan)),
                               owned=Mock(return_value="running"), stop=stop, start=start), \
                patch.dict(ctx, ready=Mock(), verify_inputs=Mock(), run=run):
            with patch.object(sys, "argv", ["menu", "--choose-launch"]):
                launch["main"]()
                self.assertEqual(run.call_args.args[1][:4], ["src/dispatcher.py", "inference", "--instance", "Lab"])
                self.assertEqual(u.read(file), state)
            with patch.object(sys, "argv", ["menu", "--restore-tested"]):
                with self.assertRaisesRegex(ValueError, "No tested launch"):
                    launch["main"]()
            with patch.object(sys, "argv", ["menu", "--save-tested"]):
                with patch("builtins.input", return_value=""):
                    launch["main"]()
                self.assertEqual(u.read(file), state)
                integrity.assert_not_called()
                with patch("builtins.input", return_value="SAVE"):
                    launch["main"]()
                integrity.assert_called_once_with(self.root)
                ctx["ready"].assert_called_once_with(self.root, "running")
            saved = u.read(file)
            backup = Path(saved["saved"])
            self.assertEqual(saved["default"], "daily")
            self.assertEqual(u.read(backup.parent / "default.json"), saved)
            self.assertEqual(lifecycle.fingerprints(backup), state["files"])
            self.assertEqual(lifecycle.fingerprints(self.root), state["files"])
            stop.assert_not_called()
            start.assert_not_called()

    def test_save_tested_refuses_drift(self):
        lifecycle = launch["m"]
        state = dict(active="daily", files=lifecycle.fingerprints(self.root))
        file = self.root / "inference-selection.json"
        m["save"](file, state)
        with patch.dict(launch["aiw"], windows_start_lock=lambda _: nullcontext()), \
                patch.object(lifecycle, "owned", return_value="running"):
            for identity in (None, "replaced"):
                with self.assertRaises(ValueError):
                    launch["save_tested"](self.root, state, identity)
            (self.root / m["HOST"]).write_bytes(b"independent edit")
            with self.assertRaisesRegex(ValueError, "Selection changed"):
                launch["save_tested"](self.root, state, "running")
        self.assertEqual(m["read"](file), state)
        self.assertFalse((self.root / "launches").exists())

    def test_remember_only_explicit_serve(self):
        state = {"default": "daily"}
        for mode in ("bench", "eval", "serve"):
            launch["remember"](state, dict(name="test", mode=mode), mode != "serve")
            self.assertEqual(state["default"], "daily")
        launch["remember"](state, dict(name="test", mode="serve"), True)
        self.assertEqual(state["default"], "test")

    def test_default_recall_and_frozen_review(self):
        u, lifecycle = launch["u"], launch["m"]
        backup = self.root / "saved"
        before = lifecycle.fingerprints(self.root)
        launch["save_host"](self.root, backup, before)
        (self.root / u.HOST).write_bytes(b"temporary choice")
        u.restore(self.root, backup)
        self.assertEqual(before, lifecycle.fingerprints(self.root))
        (backup / u.APPROVAL).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            u.restore(self.root, backup)

        source = self.root / "instances/Lab/launches/daily.yaml"
        source.parent.mkdir(parents=True)
        source.write_bytes(b"mode: serve")
        view = dict(name="daily", backend="llama.cpp", machine_guid="lab", aliases=["a"],
                    mode="serve", preparation=None, sources={"instance/launches/daily.yaml": u.digest(source)})
        plan = dict(instance="Lab", aliases=["a"], machine_guid="lab")
        work = self.root / "candidate"
        with patch.dict(launch["prepare"].__globals__, router_host=Mock(return_value={})):
            launch["prepare"]({}, self.root, work, view, [], self.root, plan)
            source.write_bytes(b"edited")
            self.assertEqual((work / "intent/Lab/launches/daily.yaml").read_bytes(), b"mode: serve")
            with self.assertRaisesRegex(ValueError, "intent changed"):
                launch["prepare"]({}, self.root, work, view, [], self.root, plan)
            view["aliases"] = ["unexpected"]
            with self.assertRaisesRegex(ValueError, "aliases"):
                launch["prepare"]({}, self.root, work, view, [], self.root, plan)

    def test_restore_original_after_saving_another_default(self):
        u, lifecycle = launch["u"], launch["m"]
        base = self.root / "first/rollback"
        base.parent.mkdir()
        config = {"services": {"dispatcher": {"working_directory": str(self.root), "environment": {}}}}
        import json
        u.write(self.root / u.HOST, json.dumps(config).encode())
        original = lifecycle.fingerprints(self.root)
        launch["save_host"](self.root, base, original)
        u.save(base.parent / "selection.json", {"files": original})
        (self.root / u.APPROVAL).write_bytes(b"new approval")
        selection = self.root / "inference-selection.json"
        u.save(selection, dict(files=lifecycle.fingerprints(self.root), base=str(base),
                               base_digest=original[u.HOST], saved="other", default="custom"))
        plan = dict(ensemble="reference", services={"strata": dict(backend="strata", declared={},
                                                                  readiness={"model": "original"})})
        with patch.dict(launch["aiw"], default_dir=lambda: self.root, windows_start_lock=lambda _: nullcontext(),
                        verified_windows_supervisor_pid=lambda _: None, check_production_security_gate=Mock()), \
                patch.dict(u.host, load=lambda _: config, validate=Mock(), preflight=Mock()), \
                patch.multiple(lifecycle, snapshot=Mock(return_value=(None, plan)), backup=Mock(),
                               start=Mock(return_value="original"), consent=Mock()), \
                patch.multiple(u, stopped=Mock(), integrity=Mock()), patch("builtins.input", return_value="o"), \
                patch.dict(launch["main"].__globals__, ready=Mock(), verify_inputs=Mock()):
            launch["main"]()
        self.assertFalse(selection.exists())
        self.assertEqual(lifecycle.fingerprints(self.root), original)
        self.assertEqual(len(list(self.root.glob("launches/*/archived-selection.json"))), 1)

    def test_router_host(self):
        host = launch["u"].host
        original = host["template"]()
        for service in original["services"].values():
            service.update(enabled=True, executable=str(self.root / "python.exe"),
                           working_directory=str(self.root))
            service["readiness"]["url"] = "http://127.0.0.1:8001/health"
        original["services"]["dispatcher"].update(arguments=["--api-port", "8001"],
            environment={"DISPATCHER_CLIENT_CONFIG": "clients.json"})
        (self.root / "llama-server.exe").touch()
        candidate = launch["router_host"](original, self.root, ["src/dispatcher.py", "launch", "tiny"],
                                         self.root, {"digest": "ab", "port": 18041})
        self.assertTrue(original["services"]["strata"]["enabled"])
        self.assertFalse(candidate["services"]["strata"]["enabled"])
        self.assertEqual(original["services"]["caddy"], candidate["services"]["caddy"])
        self.assertEqual(original["services"]["dispatcher"]["environment"],
                         candidate["services"]["dispatcher"]["environment"])
        candidate["services"]["open-webui"]["enabled"] = False
        host["validate"](candidate, verify_paths=False)
        candidate["services"]["dispatcher"]["arguments"].remove("--approved")
        with self.assertRaises(host["ConfigurationError"]):
            host["validate"](candidate, verify_paths=False)

    def test_supervised_round_trip(self):
        u, lifecycle = launch["u"], launch["m"]
        exe = self.root / "llama-server.exe"
        exe.touch()
        proposed = dict(services=dict(strata={"enabled": False},
                                      dispatcher=dict(executable=str(exe), integrity_files=[])))
        before = lifecycle.fingerprints(self.root)
        for failure in ("cancel", "unready", "roundtrip"):
            work = self.root / failure
            work.mkdir()
            ready = Mock(side_effect=[TimeoutError(), None] if failure == "unready" else None)
            consent = Mock(side_effect=[None, SystemExit()] if failure == "cancel" else None)
            with patch.dict(u.host, render=Mock(), preflight=Mock()), patch.dict(
                    u.transaction.__globals__, integrity=Mock()), patch.dict(
                    launch["aiw"], windows_start_lock=lambda _: nullcontext()), patch.multiple(
                    lifecycle, stop=Mock(), start=Mock(return_value="new"), consent=consent), patch.multiple(
                    u, stopped=Mock(), integrity=Mock()), patch.dict(launch["change"].__globals__, ready=ready):
                args = (self.root, before, {}, "original", work, proposed)
                if failure == "roundtrip":
                    selected = launch["change"](*args)
                    self.assertNotEqual(before, selected)
                    launch["change"](self.root, selected, proposed, "new", self.root, {},
                                     previous=work / "rollback")
                else:
                    with self.assertRaises(SystemExit if failure == "cancel" else TimeoutError):
                        launch["change"](*args)
                self.assertEqual(lifecycle.fingerprints(self.root), before)
                self.assertTrue(ready.called)

    def test_consent_prints_complete_prompt_before_each_read(self):
        for word in ("MAINTAIN", "APPROVE", "TESTED", "PRODUCTION"):
            answers = iter(["y", word])
            output = io.StringIO()

            def respond():
                self.assertTrue(output.getvalue().endswith(
                    f"Type {word} to continue, or press Enter to cancel.\n"))
                return next(answers)

            with patch("sys.stdout", output), patch("builtins.input", side_effect=respond):
                guide["consent"](word, "Review")
            self.assertEqual(output.getvalue().count("Type " + word), 2)

    def test_consent_fails_closed_on_blank_or_eof(self):
        for data in ("\n", "", "y\n\n"):
            with patch("sys.stdin", io.StringIO(data)), patch("sys.stdout", io.StringIO()):
                with self.assertRaisesRegex(SystemExit, "cancelled"):
                    guide["consent"]("MAINTAIN", "Review")

    def test_nested_uv(self):
        with patch.dict(os.environ, VIRTUAL_ENV="outer", UV_PROJECT_ENVIRONMENT="other", UV_OFFLINE="1"):
            env = m["dispatcher_env"]()
            self.assertNotIn("VIRTUAL_ENV", env)
            self.assertNotIn("UV_PROJECT_ENVIRONMENT", env)
            self.assertEqual(env["UV_OFFLINE"], "1")
            self.assertEqual(os.environ["VIRTUAL_ENV"], "outer")

    def test_local_acceptance(self):
        build = self.root / "server_01"
        build.mkdir()
        server = build / "llama-server.exe"
        server.write_bytes(b"server")
        dll = build / "runtime.dll"
        dll.write_bytes(b"original")
        select, status = launch["check_selection"], launch["build_status"]
        self.assertEqual(status(build, self.root), "New")
        with patch("builtins.input", return_value=""), self.assertRaises(SystemExit):
            select(build, self.root, accept=True)
        self.assertFalse((self.root / "accepted-builds").exists())
        with patch("builtins.input", return_value="ACCEPT"):
            select(build, self.root, accept=True)
        self.assertEqual(status(build, self.root), "Locally accepted, unchanged")
        self.assertFalse((build / "installation.json").exists())
        dll.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Changed"):
            select(build, self.root, accept=True)
        dll.write_bytes(b"original")
        added = build / "new.DLL"
        added.touch()
        self.assertEqual(status(build, self.root), "Changed or invalid")
        added.unlink()
        receipt = build / "installation.json"
        receipt.write_text("invalid")
        with self.assertRaises(ValueError):
            select(build, self.root, accept=True)
        server.unlink()
        self.assertEqual(status(build, self.root), "Missing")

    def test_build_changes_during_acceptance(self):
        build = self.root / "server_02"
        build.mkdir()
        server = build / "llama-server.exe"
        server.touch()
        with patch.object(launch["m"], "consent", side_effect=lambda *_: server.write_bytes(b"edit")):
            with self.assertRaisesRegex(ValueError, "drift"):
                launch["check_selection"](build, self.root, accept=True)
        self.assertFalse((self.root / "accepted-builds").exists())

    def test_both_llama_receipts(self):
        build = self.root / "build"
        downloads = build / "_downloads"
        downloads.mkdir(parents=True)
        assets, files = [], []
        for name in ("llama-server.exe", "cuda.dll"):
            archive = downloads / (name + ".zip")
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr(name, b"tested")
            assets.append(dict(name=archive.name, sha256=m["digest"](archive)))
            (build / name).write_bytes(b"tested")
            files.append(dict(path=name, sha256=m["digest"](build / name)))
        receipt = build / "installation.json"
        m["save"](receipt, dict(release="b123", assets=assets))
        m["check_build"](build)
        (build / name).write_bytes(b"drift")
        with self.assertRaises(ValueError):
            m["check_build"](build)
        (build / name).write_bytes(b"tested")
        archive.write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            m["check_build"](build)
        for path in downloads.iterdir():
            path.unlink()
        receipt.unlink()
        m["save"](receipt, dict(files=files))
        m["check_build"](build)
        (build / "extra.dll").touch()
        with self.assertRaises(ValueError):
            m["check_build"](build)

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

    def test_wait_for_worker_exit_and_explain_blockers(self):
        busy = ([dict(port=18041, pid=7)], {7: dict(name="llama-server.exe")})
        free = ([], {1: dict(name="other.exe")})
        probe = Mock(side_effect=[busy, free, busy])
        with patch.dict(g["aiw"], windows_tcp_process_inventory=probe), patch("time.sleep"):
            m["stopped"](self.root, {"services": {}}, grace=120)
            with self.assertRaisesRegex(ValueError, "port 18041 PID 7 .*llama-server.exe"):
                m["stopped"](self.root, {"services": {}})

    def test_free_ports_do_not_imply_strata_exit(self):
        busy = ([], {18752: dict(name="strata.exe")})
        free = ([], {1: dict(name="other.exe")})
        probe = Mock(side_effect=[busy, free, busy])
        with patch.dict(g["aiw"], windows_tcp_process_inventory=probe), \
                patch("time.sleep") as sleep, patch("time.monotonic", side_effect=[0, 3, 10, 131]):
            m["stopped"](self.root, {"services": {}}, grace=120)
            sleep.assert_called_once_with(2)
            with self.assertRaisesRegex(ValueError, "strata.exe PID 18752"):
                m["stopped"](self.root, {"services": {}}, grace=120)

    def test_unload_only_the_live_owned_router(self):
        proc = Mock(pid=8)
        proc.poll.return_value = None
        probe = Mock(return_value=([dict(pid=7, address="127.0.0.1")], {}))
        with patch.dict(guide["aiw"], windows_tcp_process_inventory=probe), \
                patch("http.client.HTTPConnection") as connect:
            guide["unload_router"](proc)
            connect.assert_not_called()
            proc.pid = 7
            reply = connect.return_value.getresponse.return_value
            reply.status = 200
            reply.read.return_value = b'{"success":true}'
            guide["unload_router"](proc)
            connect.return_value.request.assert_called_once_with(
                "POST", "/models/unload", '{"model": "issue41"}', {"Content-Type": "application/json"})
            connect.return_value.close.assert_called_once()

    def test_empty_reasoning_is_not_a_successful_repetition(self):
        runner = self.root / "scripts/integrity"
        runner.mkdir(parents=True)
        (runner / "railway.yaml").write_text(
            "targets: {upstream: {url: 'http://127.0.0.1:18041', model: issue41}}\ncases: [{input: Test}]")

        def run(cmd, **kwargs):
            self.assertEqual(cmd[-2:], ["--stop-after", "1"])
            dest = self.root / "probe/data"
            dest.mkdir()
            (dest / "results.jsonl").write_text(
                '{"outcome":"truncated","actual":"","reasoning":"thinking"}\n' * 2)
            m["save"](dest / "summary.json", dict(status="completed", counts={"truncated": 2},
                                                  elapsed_s=1, observed_token_usage={}))
            return Mock(returncode=1)

        with patch("subprocess.run", run), self.assertRaisesRegex(ValueError, "incomplete"):
            guide["benchmark"](self.root, self.root, "probe", 2)
        self.assertIsNone(m["read"](self.root / "probe/result.json")["first_pair_equal"])

    def test_resume_refuses_different_selection(self):
        ctx = guide["resume_original"].__globals__
        previous = self.root / "original/snapshot"
        m["save"](previous.parent / "production/selected.json", {})
        with patch.dict(guide["u"].host, load=lambda folder: {}), \
                patch.dict(ctx, snapshot=lambda config: (previous, {}), start=Mock()), \
                self.assertRaisesRegex(ValueError, "unchanged promoted"):
            guide["resume_original"](self.root)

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


    def test_existing_client_rows_survive_new_requests(self):
        plan = dict(instance="example")
        data = self.root / "instances/example/data"
        data.mkdir(parents=True)
        db = sqlite3.connect(data / "metrics.db")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE v_engine_requests(request_id,client_id,client_model,target_model,policy_mode,status_code)")
        db.execute("INSERT INTO v_engine_requests VALUES (1,'a','role','model','default',200)")
        db.commit()
        history = guide["check_database"](self.root, plan)
        db.execute("INSERT INTO v_engine_requests VALUES (2,'b','role','model','default',200)")
        db.commit()
        guide["continuity"](self.root, plan, history)
        db.execute("UPDATE v_engine_requests SET client_id='b' WHERE request_id=1")
        db.commit()
        with self.assertRaisesRegex(ValueError, "history changed"):
            guide["continuity"](self.root, plan, history)

    def exercise_maintenance(self, action, cancel=None):
        from contextlib import nullcontext
        from types import SimpleNamespace
        from unittest.mock import Mock
        u = guide["u"]
        ctx = guide["maintain"].__globals__
        slot = self.root / "first"
        previous = slot / "original/snapshot"
        previous.mkdir(parents=True)
        prod = self.root / "prod"
        config = {"services": {"dispatcher": {"working_directory": str(prod)}}}
        engine = slot / "engine.json"
        exe = self.root / "exe"
        exe.write_bytes(b"engine")
        u.save(slot / "stage.json", {})
        u.save(engine, dict(version="1", files={}, exe=str(exe)))
        u.save(slot / "test.json", dict(prod=str(prod), repo="test"))
        native = {"engine_sha256": u.digest(exe), "native_config": {"path": str(engine)}}
        plan = {"services": {"strata": {"native_inputs": native}}}
        self.events = []
        self.shutdown = Mock()

        def prompt(word, _):
            self.events.append(word)
            if word == cancel:
                raise ValueError("cancel")

        def prepare(folder, new, config, repo, model, *_):
            if action == "clients":
                self.assertEqual(_[-1], 131072)
                u.save(new / model / "snapshot/plan.json", dict(instance="test", plan_digest="new",
                       services={"strata": {"declared": {"context": 131072}, "readiness": {"model": "q4"}}}))
                data = repo / "instances/test/data"
                data.mkdir(parents=True)
                with sqlite3.connect(data / "metrics.db") as db:
                    db.executescript("""
                        CREATE TABLE backend_config_snapshots(session_id, source, config_json);
                        INSERT INTO backend_config_snapshots VALUES(1,'aiw_process_receipt','{"plan_digest":"new"}');
                        CREATE TABLE v_engine_requests(session_id, client_id, client_model, target_model, status_code);
                        INSERT INTO v_engine_requests VALUES(1,'web','agent','q4',200),(2,'old','agent','old',200);
                    """)
                db.close()
            u.save(new / model / "review.json", {})

        def launch(folder, config, candidate, review, before, production, probe):
            self.events.append("production" if production else "trial")
            probe()

        with patch.dict(u.aiw, check_production_security_gate=Mock(), windows_start_lock=lambda folder: nullcontext()), \
                patch.dict(u.host, load=lambda folder: config, preflight=Mock()), \
                patch.multiple(u, verify=Mock(), stopped=self.shutdown, git_head=lambda p: u.PINS["strata_commit"],
                               check_build=Mock(), qualify=Mock(), prepare=prepare,
                               stage=lambda new, old: u.save(new / "engine.json", dict(version="2"))), \
                patch.dict(ctx, snapshot=lambda c: (previous, plan), owned=lambda f: 1,
                           check_database=lambda *a: (3, 7), fresh_test=Mock(), backup=Mock(),
                           offer=lambda *a: True, validate_offer=Mock(), consent=prompt, launch=launch,
                           stop=lambda *a: self.events.append("down"), start=lambda f: self.events.append("up"),
                           wait_ready=Mock(), upstream=lambda *a: self.events.append("llama"),
                           benchmark=lambda *a: self.events.append(a[2]) or {"counts": {"unscored_prose": 1}}):
            guide["maintain"](self.root, SimpleNamespace(action=action, gguf=self.root, build=self.root, count=1))

    def test_client_window_returns_without_benchmark_or_promotion(self):
        self.exercise_maintenance("clients")
        self.assertEqual(self.events, ["MAINTAIN", "down", "trial", "RETURN", "up"])
        report = guide["u"].read(next(self.root.glob("aiw-*/result.json")))
        self.assertEqual(report["status"], "review-required")
        self.assertEqual([r["client_id"] for r in report["routes"]], ["web"])

    def test_client_window_cancel_returns(self):
        with self.assertRaisesRegex(ValueError, "cancel"):
            self.exercise_maintenance("clients", "RETURN")
        self.assertEqual(self.events[-2:], ["RETURN", "up"])

    def test_q4_skips_baseline_and_never_promotes(self):
        self.exercise_maintenance("q4")
        self.assertEqual(self.shutdown.call_args_list[0].kwargs, {"grace": 120})
        self.assertEqual(self.events, ["MAINTAIN", "down", "llama", "trial", "strata-q4", "up"])

    def test_compare_never_promotes(self):
        self.exercise_maintenance("compare")
        self.assertEqual(self.events, ["MAINTAIN", "strata-original", "down", "llama", "trial", "strata-q4", "up"])

    def test_update_cancel_at_production_returns_to_baseline(self):
        with self.assertRaisesRegex(ValueError, "cancel"):
            self.exercise_maintenance("update", "PRODUCTION")
        self.assertEqual(self.events, ["MAINTAIN", "down", "trial", "strata-original", "TESTED", "PRODUCTION", "up"])

    def test_update_orders_trial_before_production(self):
        self.exercise_maintenance("update")
        self.assertEqual(self.events, ["MAINTAIN", "down", "trial", "strata-original", "TESTED", "PRODUCTION", "production"])

    def test_offer_changes_are_not_implicitly_accepted(self):
        feed = dict(sequence=7, source="vendor", key_id="key", channel="stable")
        preview = dict(package={"version": "0.1.74"}, feed=feed)
        guide["validate_offer"](dict(version="0.1.74", feed=feed), preview)
        for change in (dict(version="0.1.73", feed=feed),
                       dict(version="0.1.74", feed=dict(feed, sequence=8))):
            with self.assertRaises(ValueError):
                guide["validate_offer"](change, preview)

    def guided_launch(self, outcome, production=False):
        from contextlib import contextmanager
        from unittest.mock import Mock
        u = guide["u"]
        ctx = guide["launch"].__globals__
        before = guide["fingerprints"](self.root)
        candidate = self.root / "candidate"
        candidate.mkdir()
        directory = candidate / ("production" if production else "trial")
        engine = self.root / "exe"
        engine.write_bytes(b"binary")
        config = {"services": {"strata": {"executable": str(engine), "integrity_files": []}}}

        def select(*args, **kw):
            with patch.dict(g, integrity=Mock()), patch.dict(m["host"], render=Mock()):
                m["transaction"](self.root, directory, config)

        active = set()

        @contextmanager
        def track(label):
            active.add(label)
            try:
                yield
            finally:
                active.remove(label)

        def prompt(*args):
            self.assertEqual(active, {"startup lock"})
            if outcome == "cancel":
                raise ValueError("cancel")
            if outcome == "drift":
                engine.write_bytes(b"changed")

        def probe():
            if outcome == "failure":
                raise ValueError("failure")
            if outcome == "edit":
                (self.root / u.HOST).write_bytes(b"independent")

        self.start = Mock(return_value=1)
        self.stop = Mock()
        self.trial_check = Mock()
        with patch.dict(u.aiw, check_production_security_gate=Mock(), windows_start_lock=lambda folder: track("startup lock")), \
                patch.dict(u.host, load=lambda folder: config, preflight=Mock()), \
                patch.multiple(u, stopped=self.trial_check, select=select, verify=Mock(),
                               integrity=lambda folder, flag: (folder / u.APPROVAL).write_bytes(b"approved")), \
                patch.dict(ctx, progress=track, consent=prompt, start=self.start, stop=self.stop,
                           owned=lambda folder: 1, wait_ready=Mock()):
            guide["launch"](self.root, config, candidate, "review", before, production, probe)

    def test_guided_return(self):
        self.guided_launch("ok")
        self.stop.assert_called_once_with(self.root, 1)
        self.assertEqual(self.trial_check.call_args.kwargs, {"grace": 120})
        for name, raw in self.before.items():
            self.assertEqual((self.root / name).read_bytes(), raw)

    def test_cancel_or_drift_never_starts(self):
        for result in ("cancel", "drift"):
            with self.subTest(result=result), self.assertRaises(ValueError):
                self.guided_launch(result)
            self.start.assert_not_called()
            for name, raw in self.before.items():
                self.assertEqual((self.root / name).read_bytes(), raw)
            shutil.rmtree(self.root / "candidate")

    def test_failed_production_probe_restores_previous(self):
        with self.assertRaisesRegex(ValueError, "failure"):
            self.guided_launch("failure", True)
        self.stop.assert_called_once_with(self.root, 1)
        self.assertEqual(self.trial_check.call_args.kwargs, {"grace": 120})
        for name, raw in self.before.items():
            self.assertEqual((self.root / name).read_bytes(), raw)

    def test_changed_host_is_never_overwritten(self):
        with self.assertRaisesRegex(ValueError, "Independent"):
            self.guided_launch("edit")
        self.assertEqual((self.root / m["HOST"]).read_bytes(), b"independent")
        self.stop.assert_not_called()


class InventoryTests(unittest.TestCase):
    def test_inventory(self):
        inv = runpy.run_path(str(Path(__file__).resolve().parents[2] / "tools/aiw-inventory.py"))
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            slot = folder / "server_01"
            slot.mkdir()
            secret = "never-export"
            host = {"services": {"dispatcher": {"working_directory": str(folder),
                    "listen_ports": [8001], "arguments": ["--snapshot", str(folder), "--password", secret],
                    "environment": {"TOKEN": secret}}}}
            (folder / "native-host.json").write_text(json.dumps(host))
            (folder / "plan.json").write_text("{")
            image = str(folder / "python.exe")
            data = inv["collect"](folder, [folder], lambda: [
                dict(image=image, pid=5, ports=[8001]), dict(image=image, pid=6, ports=[])])
            self.assertEqual(len(data["observed"]), 1)
            self.assertEqual(data["observed"][0]["matching_ports_for"], ["dispatcher"])
            self.assertIn("configured", data["errors"])
            self.assertFalse(data["candidates"][0]["receipt_present"])
            self.assertNotIn(secret, inv["private_json"](data))
            self.assertNotIn(secret, inv["private_json"]({"path": "C:\\Users\\" + secret + "\\config"}))
            data = inv["collect"](folder, [], Mock(side_effect=PermissionError(secret)))
            self.assertEqual(data["errors"]["processes"], "PermissionError")
            self.assertNotIn(secret, inv["private_json"](data))


if __name__ == "__main__":
    unittest.main()
