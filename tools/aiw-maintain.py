"""Guided Windows S08 maintenance. No invocation from ordinary startup."""
import argparse
from contextlib import contextmanager
import hashlib
import http.client
import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
import uuid

import yaml

tools = Path(__file__).resolve().parent
u = SimpleNamespace(**runpy.run_path(str(tools / "aiw-inference.py")))
require = u.require
aiw = u.aiw
ENGINE_EXIT_GRACE = 120


@contextmanager
def progress(label):
    print("[..]", label, flush=True)
    done = threading.Event()
    start = time.monotonic()

    def heartbeat():
        while not done.wait(10):
            print(f"[..] {label} ({time.monotonic() - start:.0f}s)", flush=True)

    thread = threading.Thread(target=heartbeat, daemon=True)
    thread.start()
    try:
        yield
    finally:
        done.set()
        thread.join()


def consent(word, text):
    # PowerShell line consumers only forward complete lines. Flush before reading.
    print(text, flush=True)
    while True:
        print(f"Type {word} to continue, or press Enter to cancel.", flush=True)
        try:
            answer = input().strip()
        except EOFError:
            raise SystemExit("Input closed. Maintenance cancelled.") from None
        if not answer:
            raise SystemExit("Maintenance cancelled by operator.")
        if answer == word:
            return
        print("No approval recorded. Please enter the exact word shown.", flush=True)


def fingerprints(folder):
    return {name: u.digest(folder / name) for name in u.FILES}


def snapshot(config):
    args = config["services"]["dispatcher"]["arguments"]
    path = u.ordinary(Path(u.option(args, "--snapshot")))
    plan = u.read(path / "plan.json")
    require(plan["plan_digest"] == u.option(args, "--digest"), "Unmatched live snapshot.")
    return path, plan


def check_database(prod, plan, through=None):
    path = u.instance_path(prod, plan) / "data/metrics.db"
    con = sqlite3.connect(u.ordinary(path).as_uri() + "?mode=ro", uri=True)
    try:
        con.execute("BEGIN")
        if through is None:
            through = con.execute("SELECT coalesce(max(request_id), 0) FROM v_engine_requests").fetchone()[0]
        rows = con.execute("""SELECT request_id, client_id, client_model, target_model, policy_mode, status_code
                             FROM v_engine_requests WHERE request_id <= ? ORDER BY request_id""", (through,))
        digest = hashlib.sha256()
        clients = set()
        count = 0
        for row in rows:
            count += 1
            digest.update(json.dumps(row).encode() + b"\n")
            if row[1] and row[-1] == 200:
                clients.add((row[1], row[2]))
        print("Production history:", count, "requests through", through,
              "successful client/role pairs:", len(clients), flush=True)
        return through, count, digest.hexdigest()
    finally:
        con.close()


def backup(repo, prod, plan, work):
    with progress("S06 online metrics backup and restore drill"):
        result = subprocess.check_output(
            ["uv", "run", "--frozen", "python", "scripts/metrics_backup.py", "create",
             "--instance", u.instance_path(prod, plan)], cwd=repo, env=u.dispatcher_env(), timeout=360)
        data = json.loads(result)
        require(data["restore_drill"] == "PASS", "Metrics restore drill failed.")
        u.save(work / "metrics.json", data)
        print("[OK] Verified backup", data["archive"])


def wait_ready(folder, candidate, production):
    deadline = time.monotonic() + 600
    services = u.host["load"](folder)["services"]
    ports = {p for s in services.values() if s["enabled"] for p in s["listen_ports"]}
    with progress("Waiting for AIW listeners and current S08 receipt"):
        while time.monotonic() < deadline:
            listeners, _ = aiw["windows_tcp_process_inventory"](ports)
            if ports == {s["port"] for s in listeners}:
                try:
                    u.verify(folder, candidate, production)
                    return
                except (ValueError, subprocess.CalledProcessError) as exc:
                    print("Still starting:", exc, flush=True)
            time.sleep(4)
    raise TimeoutError("Readiness timed out. Inspect AIW service logs.")


def owned(folder):
    pid = aiw["verified_windows_supervisor_pid"](folder)
    require(pid, "No verified running AIW supervisor.")
    identity = aiw["windows_process_identity"](pid)
    require(identity, "Cannot verify supervisor creation time.")
    return identity


def stop(folder, identity):
    require(identity and owned(folder) == identity, "Supervisor changed. Refusing to stop.")
    with progress("Stopping AIW-owned services"):
        aiw["native"](folder, "down", None)


def start(folder):
    with progress("Validating and starting AIW"):
        aiw["native"](folder, "check", None)
        aiw["native"](folder, "up", None)
    return owned(folder)


def benchmark(repo, work, name, count, folder=None):
    suite = yaml.safe_load((repo / "scripts/integrity/railway.yaml").read_bytes())
    target = "strata" if folder else "upstream"
    settings = suite["targets"][target]
    env = u.dispatcher_env()
    if folder:
        config = u.host["load"](folder)
        _, plan = snapshot(config)
        service = plan["services"]["strata"]
        require(service["endpoint"] == settings["url"] == "http://127.0.0.1:8080",
                "Only the reviewed local Strata endpoint is supported.")
        settings["model"] = service["readiness"]["model"]
        key = Path(config["services"]["strata"]["secret_environment"]["STRATA_API_KEY"])
        env["STRATA_NATIVE_KEY"] = aiw["windows_secret"]("Read", key)
        require(env["STRATA_NATIVE_KEY"], "Empty native DPAPI binding.")
    else:
        require(settings["url"] == "http://127.0.0.1:18041", "Unexpected router endpoint.")
    # First two exact repetitions distinguish reproducibility from prompt sensitivity.
    case = suite["cases"][0]
    focuses = ("Fahrleitung", "Traktion", "Bremsphysik", "Energieversorgung",
               "Betriebsführung", "Streckentopologie", "Sicherungstechnik", "Rekuperation")
    suite["cases"] = [dict(case, id=f"railway-{i+1:02}", input=case["input"] +
                          ("" if i < 2 else "\n\nVertiefe besonders das Thema " + focuses[i-2] + "."))
                      for i in range(count)]
    suite["timeout"] = 600
    out = work / name
    out.mkdir()
    fixture = out / "suite.yaml"
    fixture.write_text(yaml.safe_dump(suite, allow_unicode=True), encoding="utf8")
    with progress("Dispatcher #41 railway probe " + name):
        result = subprocess.run([sys.executable, "-B", "scripts/integrity/run.py", target,
                                 "--config", fixture, "--out", out, "--stop-after", "1" if not folder else "0"],
                                cwd=repo, env=env, timeout=count * 620 + 90)
    logs = list(out.glob("*/results.jsonl"))
    require(len(logs) == 1, f"{name}: no unique probe log (exit {result.returncode}).")
    rows = [json.loads(line) for line in logs[0].read_text(encoding="utf8").splitlines()]
    summary = u.read(logs[0].with_name("summary.json"))
    summary["distinct_answers"] = len({r.get("actual") for r in rows if r.get("actual")})
    summary["first_pair_equal"] = (rows[0]["actual"] == rows[1]["actual"] if len(rows) >= 2 and
                                   all((r.get("actual") or "").strip() for r in rows[:2]) else None)
    summary["model"] = settings["model"]
    summary["reasoning_responses"] = sum(bool(r.get("reasoning")) for r in rows)
    report = {k: summary[k] for k in ("model", "counts", "distinct_answers", "first_pair_equal", "reasoning_responses",
                                      "elapsed_s", "observed_token_usage")}
    report["output_words"] = [len((row.get("actual") or "").split()) for row in rows]
    print(name, json.dumps(report), flush=True)
    u.save(out / "result.json", report)
    require(len(rows) == count and summary["status"] == "completed" and
            not report["reasoning_responses"] and all(report["output_words"]) and
            all(r["outcome"] in {"unscored_prose", "script_alert"} for r in rows),
            f"{name}: incomplete, empty or reasoning response. See {out / 'result.json'}")
    return report


def unload_router(proc):
    # Let the upstream router release its model worker before the job is closed.
    sockets, _ = aiw["windows_tcp_process_inventory"]({18041})
    if proc.poll() is not None or not sockets or not all(
            s["pid"] == proc.pid and s["address"] == "127.0.0.1" for s in sockets):
        return
    conn = http.client.HTTPConnection("127.0.0.1", 18041, timeout=60)
    try:
        conn.request("POST", "/models/unload", json.dumps({"model": "issue41"}),
                     {"Content-Type": "application/json"})
        reply = conn.getresponse()
        if reply.status != 200 or json.loads(reply.read()).get("success") is not True:
            print("Router did not confirm unload. Closing contained job.", flush=True)
    except (OSError, http.client.HTTPException, ValueError):
        print("Router unload unavailable. Closing contained job.", flush=True)
    finally:
        conn.close()


def upstream(folder, config, repo, work, origin, build, gguf, count):
    # Use the reviewed Strata Windows job helper. Own only this router and its children.
    require(u.git_head(origin / "source") == u.PINS["strata_commit"], "Vendor source drift.")
    job = runpy.run_path(str(origin / "source/terminal/serve/winjob.py"))
    with aiw["windows_start_lock"](folder):
        u.stopped(folder, config)
        with progress("Checking CUDA files and compiling the shared Q4 preset"):
            cmd = u.llama_command(repo, build, gguf)
        u.stopped(folder, config)
        with (work / "router.log").open("xb") as log:
            proc = subprocess.Popen(cmd, cwd=build, creationflags=job["CREATE_SUSPENDED"],
                                    stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
            try:
                require(job["contain"](proc) and job["_resume"](proc.pid), "Cannot own test router.")
                with progress("Waiting for loopback llama.cpp router"):
                    deadline = time.monotonic() + 120
                    while time.monotonic() < deadline:
                        require(proc.poll() is None, "Router exited. See router.log.")
                        sockets, _ = aiw["windows_tcp_process_inventory"]({18041})
                        if sockets:
                            require(all(s["pid"] == proc.pid and s["address"] == "127.0.0.1"
                                        for s in sockets), "Foreign or public listener.")
                            break
                        time.sleep(2)
                    else:
                        raise TimeoutError("Router readiness timeout.")
                try:
                    return benchmark(repo, work, "llama-q4", count)
                finally:
                    with progress("Unloading Q4 from the owned llama.cpp router"):
                        unload_router(proc)
            finally:
                if not job["terminate"]() and proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=30)


def fresh_test(seed, repo, prod, plan, previous):
    with progress("Creating isolated Dispatcher checkout and validating current production intent"):
        u.test_root(seed, prod)
        subprocess.run(["git", "clone", "--local", "--no-hardlinks", "--no-checkout", seed, repo],
                       check=True, timeout=180)
        subprocess.run(["git", "checkout", "--quiet", "--detach", u.PINS["dispatcher_test"]],
                       cwd=repo, check=True, timeout=120)
        u.test_root(repo, prod)
        subprocess.run(["uv", "run", "--frozen", "python", "scripts/integrity/run.py", "--list"],
                       cwd=repo, env=u.dispatcher_env(), check=True, stdout=subprocess.DEVNULL, timeout=300)
        u.compile_plan(repo, {**plan, "instance": str(u.instance_path(prod, plan))},
                       previous.parent, previous, True)


def offer(work, origin):
    check = work / "preview"
    (check / "private").mkdir(parents=True)
    env = u.isolated(check)
    env.pop("STRATA_CONTROL_INSTALL")
    env.pop("STRATA_INSTALL_DIR")
    with progress("Reading signed upstream feed in an isolated directory"):
        subprocess.run([origin / "venv/Scripts/python.exe", "-I", tools / "aiw-strata-feed.py",
                        "--check", origin], env=env, cwd=check, check=True, timeout=180)
    result = u.read(check / "offer.json")
    print("Pinned updater:", u.PINS["strata_tag"], "Signed feed:", result["feed"])
    print("Offered package:", result["package"])
    if not result["newer"]:
        print("[OK] No newer engine. No download or service stop.")
        return None
    return result


def validate_offer(new, preview):
    require(new["version"] == preview["package"]["version"] and
            all(new["feed"][key] == preview["feed"][key] for key in ("sequence", "key_id", "source", "channel")),
            "Signed offer changed. Review again.")


def launch(folder, config, candidate, review, before, production, probe):
    backup_dir = candidate / ("production" if production else "trial")
    selection = identity = None
    keep = False
    try:
        with aiw["windows_start_lock"](folder):
            with progress("Validating stopped selection"):
                u.stopped(folder, config)
                require(fingerprints(folder) == before, "Host changed before selection.")
                u.select(folder, candidate.parent, config, candidate, production, review, guided=True)
                selection = fingerprints(folder)
                require(u.read(backup_dir / "hashes.json") == before, "Rollback set changed.")
                native = u.host["load"](folder)["services"]["strata"]
                chain = {p: u.digest(Path(p)) for p in [native["executable"], *native["integrity_files"]]}
            # Join the progress thread before reading input, retaining the startup lock.
            consent("APPROVE", "Trust the displayed launch and hashes for " + backup_dir.name + "?")
            with progress("Rechecking and approving the reviewed launch"):
                require(fingerprints(folder) == selection, "Host changed during approval.")
                u.check_files(chain)
                u.stopped(folder, config)
                u.integrity(folder, "-Approve")
                selection[u.APPROVAL] = u.digest(folder / u.APPROVAL)
                u.host["preflight"](folder)
        try:
            identity = start(folder)
        except BaseException:
            if aiw["verified_windows_supervisor_pid"](folder):
                identity = owned(folder)
            raise
        wait_ready(folder, candidate, production)
        probe()
        u.verify(folder, candidate, production)
        require(fingerprints(folder) == selection and owned(folder) == identity, "Live selection changed.")
        keep = production
    finally:
        if selection and not keep:
            require(fingerprints(folder) == selection, "Independent host edits. Inspect " + str(backup_dir))
            if identity:
                stop(folder, identity)
            with aiw["windows_start_lock"](folder), progress("Checking trial shutdown before restoring selection"):
                u.stopped(folder, config, grace=ENGINE_EXIT_GRACE if identity else 0)
                require(fingerprints(folder) == selection and u.read(backup_dir / "hashes.json") == before,
                        "Selection or backup changed. Manual recovery required.")
                u.restore(folder, backup_dir)


def client_trial(repo, candidate, report):
    plan = u.read(candidate / "snapshot/plan.json")
    service = plan["services"]["strata"]
    report["model"] = service["readiness"]["model"]
    report["configured_context"] = service["declared"]["context"]
    print("[READY] Test Dispatcher:", report["model"], "configured context:", report["configured_context"],
          flush=True)
    consent("RETURN", "Test Hermes and Open WebUI now. Finish all requests before returning to the original.")
    path = u.instance_path(repo, plan) / "data/metrics.db"
    con = sqlite3.connect(u.ordinary(path).as_uri() + "?mode=ro", uri=True)
    try:
        con.row_factory = sqlite3.Row
        report["routes"] = [dict(row) for row in con.execute("""
            SELECT client_id, client_model, target_model, status_code, count(*) AS requests
            FROM v_engine_requests WHERE session_id IN (
                SELECT session_id FROM backend_config_snapshots WHERE source='aiw_process_receipt'
                AND json_extract(config_json, '$.plan_digest') = ?)
            GROUP BY client_id, client_model, target_model, status_code
        """, (plan["plan_digest"],))]
    finally:
        con.close()
    print("Review client routes and output quality separately. No automatic acceptance.", flush=True)


def maintain(folder, args):
    config = u.host["load"](folder)
    previous, plan = snapshot(config)
    current = previous.parent
    origin = current.parent
    require(previous.name == "snapshot" and current.name == "original", "Expected promoted original slot.")
    owner = owned(folder)
    before = fingerprints(folder)
    aiw["check_production_security_gate"](folder, folder / "process-compose.yaml", "up", None)
    u.verify(folder, current, True)
    u.check_files(u.read(origin / "stage.json"))
    engine = u.read(origin / "engine.json")
    u.check_files(engine["files"])
    native = plan["services"]["strata"]["native_inputs"]
    old = u.read(Path(native["native_config"]["path"]))
    require(u.digest(Path(engine["exe"])) == native["engine_sha256"] and
            Path(old["exe"]) == Path(engine["exe"]), "Different active engine.")
    test = u.read(origin / "test.json")
    prod = u.ordinary(Path(test["prod"]))
    require(prod == Path(config["services"]["dispatcher"]["working_directory"]), "Production path changed.")
    history = check_database(prod, plan)
    base = origin.parent.parent if origin.name == "slot" else origin.parent
    work = u.ordinary(base / ("aiw-" + uuid.uuid4().hex[:10]))
    repo, slot = work / "test", work / "slot"
    print("Current engine:", engine["version"], "Private run:", work, flush=True)
    work.mkdir()
    require(u.git_head(origin / "source") == u.PINS["strata_commit"], "Vendor source drift.")
    update = args.action == "update"
    if update:
        print("Active hashes:", native, "Free bytes:", shutil.disk_usage(work).free)
        preview = offer(work, origin)
        if not preview:
            return
        print("Stage engine and pinned tools in", slot, "Keep current files for recovery:", current)
    fresh_test(Path(test["repo"]), repo, prod, plan, previous)
    clients = args.action == "clients"
    if clients:
        with progress("Checking shared GGUF for Strata client trial"):
            u.qualify(args.gguf)
    elif not update:
        with progress("Checking existing llama.cpp installation and shared GGUF before downtime"):
            u.check_build(args.build)
            u.qualify(args.gguf)
    backup(repo, prod, plan, work)
    consent("MAINTAIN", "Pause traffic. Allow AIW downtime, " +
            ("signed download and staging, " if update else "local model tests, ") +
            "temporary test selection and automatic return?")
    report = {"action": args.action, "baseline": engine["version"], "status": "incomplete",
              "prior_requests": history[1]}
    if not update:
        if not clients:
            report["llama_slot"] = args.build.name
        report["q4_revision"] = u.PINS["q4_revision"]
    if args.action == "compare":
        report["strata-original"] = benchmark(repo, work, "strata-original", args.count, folder)
    require(fingerprints(folder) == before, "Host changed during preparation.")
    stop(folder, owner)
    promoted = False
    try:
        with aiw["windows_start_lock"](folder):
            # The supervisor can release all listeners before the native worker exits.
            with progress("Checking production engine shutdown"):
                u.stopped(folder, config, grace=ENGINE_EXIT_GRACE)
            u.host["preflight"](folder)
            require(fingerprints(folder) == before, "Host changed during shutdown.")
            if update:
                with progress("Staging and smoke-testing signed Strata engine"):
                    u.stage(slot, old)
                new = u.read(slot / "engine.json")
                validate_offer(new, preview)
                report["candidate"] = new["version"]
            elif args.action in ("compare", "q4", "clients"):
                (slot / "private").mkdir(parents=True)
                u.save(slot / "baseline.json", old)
                u.save(slot / "engine.json", engine)
                u.save(slot / "stage.json", {str(p): u.digest(p) for p in
                                            (slot / "baseline.json", slot / "engine.json")})
        if not update and not clients:
            try:
                report["llama-q4"] = upstream(folder, config, repo, work, origin, args.build, args.gguf, args.count)
            except (ValueError, TimeoutError, subprocess.SubprocessError) as exc:
                if args.action == "llama":
                    raise
                print("llama.cpp probe failed:", exc, flush=True)
                report["llama_error"] = type(exc).__name__
                partial = work / "llama-q4/result.json"
                if partial.is_file():
                    report["llama-q4"] = u.read(partial)
                # The next phase independently requires a stopped host and free ports.
            # Windows may release the model worker and its sockets after the router exits.
            with aiw["windows_start_lock"](folder), progress("Checking router and model worker shutdown"):
                u.stopped(folder, config, grace=ENGINE_EXIT_GRACE)
            if args.action == "llama":
                report["status"] = "probed"
                return
        model = "original" if update else "q4"
        candidate = slot / model
        with aiw["windows_start_lock"](folder), progress("Preparing isolated Strata " + model):
            u.stopped(folder, config)
            u.prepare(folder, slot, config, repo, model, args.gguf, None if update else origin,
                      131072 if clients else 8192)
        review = u.digest(candidate / "review.json")

        def probe():
            if clients:
                return client_trial(repo, candidate, report)
            name = "strata-" + model
            report[name] = benchmark(repo, work, name, args.count, folder)
            if update:
                require(report[name]["counts"] == {"unscored_prose": args.count}, "Probe needs review.")
                consent("TESTED", "Confirm client IDs, both roles, 401/200, WebUI history and runtime in trial.")

        launch(folder, config, candidate, review, before, False, probe)
        require(fingerprints(folder) == before, "Trial rollback mismatch.")
        if update:
            consent("PRODUCTION", f"Activate tested engine {new['version']} on production? Review {review}")
            launch(folder, config, candidate, review, before, True, lambda: continuity(prod, plan, history))
            promoted = True
        require("llama_error" not in report, "Incomplete comparison. Inspect router.log and probe results.")
        report["status"] = "review-required" if clients else "probed"
    except Exception as exc:
        print(f"[FAIL] Maintenance interrupted before return check: {exc}", flush=True)
        raise
    finally:
        try:
            if not promoted:
                require(fingerprints(folder) == before, "Host changed. Inspect rollback files in " + str(slot))
                with aiw["windows_start_lock"](folder), progress("Checking original host before return"):
                    u.stopped(folder, config, grace=30)
                    u.host["preflight"](folder)
                start(folder)
                wait_ready(folder, current, True)
                continuity(prod, plan, history)
            report["history_preserved"] = True
            report["verified_production"] = report["candidate"] if promoted else engine["version"]
        finally:
            u.save(work / "result.json", report)
            print(json.dumps(report, indent=2), flush=True)
            print("Report:", work / "result.json")


def continuity(prod, plan, history):
    require(check_database(prod, plan, history[0]) == history, "Production client history changed.")
    print("[OK] Existing client, role, model, policy and status rows preserved.")


def resume_original(folder):
    # No selection, rollback or new approval. Only the already promoted host is eligible.
    config = u.host["load"](folder)
    previous, plan = snapshot(config)
    current = previous.parent
    require(previous.name == "snapshot" and current.name == "original" and
            u.digest(folder / u.HOST) == u.digest(current / "production/selected.json"),
            "Expected unchanged promoted original host. Inspect selection before starting.")
    if aiw["verified_windows_supervisor_pid"](folder):
        u.verify(folder, current, True)
        return
    with aiw["windows_start_lock"](folder):
        u.stopped(folder, config)
        u.check_files(u.read(current / "review.json"))
        u.host["preflight"](folder)
        require(config == u.host["load"](folder), "Selection changed during recovery.")
    print("Starting approved original model:", plan["services"]["strata"]["readiness"]["model"], flush=True)
    start(folder)
    wait_ready(folder, current, True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["update", "compare", "llama", "q4", "clients", "resume-original"])
    parser.add_argument("--build", type=Path)
    parser.add_argument("--gguf", type=Path)
    parser.add_argument("--count", type=int, choices=range(1, 11))
    args = parser.parse_args()
    require(os.name == "nt", "Windows only.")
    folder = u.ordinary(aiw["default_dir"]())
    if args.action == "resume-original":
        return resume_original(folder)
    if args.action == "clients":
        if not args.gguf or args.build or args.count:
            parser.error("Use clients --gguf DIRECTORY only.")
    elif args.action != "update" and not (args.build and args.gguf):
        parser.error("Specify --build and --gguf for Q4.")
    args.count = args.count or (10 if args.action == "compare" else 1)
    maintain(folder, args)


if __name__ == "__main__":
    main()
