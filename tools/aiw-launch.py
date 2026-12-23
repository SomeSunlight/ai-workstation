"""Windows host adapter for Dispatcher saved launches. No automatic activation."""
from copy import deepcopy
import http.client
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import time
import sys
from types import SimpleNamespace
import uuid

m = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("aiw-maintain.py"))))
u, aiw, require = m.u, m.aiw, m.require


def build_files(build):
    """Reject linked paths and unreadable subtrees before comparing code inventories."""
    u.ordinary(build)
    files = []

    def failed(exc):
        raise exc

    for root, directories, entries in os.walk(build, onerror=failed):
        for directory in directories:
            u.ordinary(Path(root) / directory)
        for entry in entries:
            path = Path(root) / entry
            if path.suffix.lower() in (".exe", ".dll"):
                files.append(u.ordinary(path))
    return sorted(files)


class NewBuild(ValueError):
    pass


def check_selection(build, folder, accept=False):
    """Never substitute a local baseline for a broken installation receipt."""
    build = u.ordinary(build)
    receipt = u.ordinary(build / "installation.json")
    key = hashlib.sha256(os.path.normcase(str(build)).encode()).hexdigest()
    baseline = u.ordinary(folder / "accepted-builds" / (key + ".json"))
    if receipt.exists():
        u.check_build(build)
        return "Installation receipt matched"
    require((build / "llama-server.exe").is_file(), "Missing llama-server.exe in " + str(build))
    files = build_files(build)
    current = {"directory": os.path.normcase(str(build)),
               "files": {str(p.relative_to(build)): u.digest(p) for p in files}}
    if baseline.exists():
        expected = u.read(baseline)
        require(current == expected, "Changed since local acceptance. Use a fresh build directory.")
        return "Locally accepted, unchanged"
    if not accept:
        raise NewBuild("New build. Select it in Inference to review.")
    print("New llama.cpp build:", build)
    print("No installation receipt. Local acceptance records file hashes only.")
    print(len(files), "executables and libraries")
    print("llama-server.exe SHA-256", current["files"]["llama-server.exe"])
    m.consent("ACCEPT", "Accept this directory locally only if you trust its source?")
    require(not receipt.exists() and files == build_files(build), "Build changed during review.")
    u.check_files({str(build / f): digest for f, digest in current["files"].items()})
    u.save(baseline, current)
    return "Locally accepted"


def build_status(build, folder):
    try:
        if not (build / "llama-server.exe").is_file():
            return "Missing"
        return check_selection(build, folder)
    except NewBuild:
        return "New"
    except (ValueError, OSError, KeyError, TypeError):
        return "Changed or invalid"


def catalog_view(repo, roots=None):
    argv = ["src/dispatcher.py", "runtime"]
    if roots:
        argv.extend(["--init", roots["engine"], roots["data"], roots["model"]])
    return json.loads(run(repo, argv, True))


def router_host(base, repo, command, build, view):
    proposed = deepcopy(base)
    services = proposed["services"]
    services["strata"]["enabled"] = False
    gateway = services["dispatcher"]
    port = u.option(gateway["arguments"], "--api-port")
    gateway.update(executable=str(repo / ".venv/Scripts/python.exe"),
                   arguments=[*command, "--approved", view["digest"], "--api-port", port],
                   listen_ports=[int(port), view["port"]],
                   integrity_files=[str(p) for p in sorted(repo.glob("src/*.py")) +
                                    build_files(build)])
    require(u.host["managed_router"](services), "Expected an authenticated gateway.")
    return proposed


def prepare(base, repo, work, view, command, build, plan):
    require(view["mode"] == "serve" and not view["preparation"], "Finish preparation first.")
    require(view["machine_guid"] == plan["machine_guid"], "Instance identity differs from S08.")
    require(set(view.get("aliases", [])) == set(plan["aliases"]),
            "Use an ensemble exposing exactly the approved gateway aliases.")
    source = u.instance_path(repo, plan)
    frozen = work / "intent" / plan["instance"]
    if view["backend"] == "llama.cpp":
        u.seed_test(source, frozen, view)
        return router_host(base, repo, [*command, "--intent-root", str(frozen)], build, view)
    require(view["service"] == "strata", "Use the S08 Strata engine declaration.")
    snapshot = work / "snapshot"
    run(repo, [*command, "--snapshot", snapshot, "--approved", view["digest"]])
    candidate = u.read(snapshot / "plan.json")
    u.seed_test(source, frozen, candidate)
    old, new = (p["services"]["strata"] for p in (plan, candidate))
    require(candidate["machine_guid"] == plan["machine_guid"] and
            all(old[k] == new[k] for k in ("endpoint", "env_refs", "terminal_version")) and
            old["native_inputs"]["engine_sha256"] == new["native_inputs"]["engine_sha256"],
            "Use maintenance for engine, identity or endpoint changes.")
    config = u.read(Path(new["native_inputs"]["native_config"]["path"]))
    executable = u.ordinary(Path(new["cwd"]) / config.get("cwd", ".") / config["exe"])
    require(u.digest(executable) == new["native_inputs"]["engine_sha256"], "Use an absolute approved engine.")
    return u.declaration(base, repo, snapshot, candidate, {"files": [str(executable)]})


def ready(folder, identity):
    config = u.host["load"](folder)
    services = config["services"]
    ports = {p for s in services.values() if s["enabled"] for p in s["listen_ports"]}
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        require(m.owned(folder) == identity, "Supervisor changed during readiness.")
        listeners, processes = aiw["windows_tcp_process_inventory"](ports)
        require(all(aiw["windows_is_supervised_pid"](s["pid"], identity["pid"], processes)
                    for s in listeners), "Foreign listener.")
        if {s["port"] for s in listeners} == ports:
            try:
                if services["strata"]["enabled"]:
                    snapshot, plan = m.snapshot(config)
                    receipts = (u.read(p) for p in snapshot.parent.glob("receipt-*.json"))
                    if not any(r["supervisor"] == identity and r["plan_digest"] == plan["plan_digest"]
                               and r["machine_guid"] == plan["machine_guid"]
                               and r["ready_model"] == plan["services"]["strata"]["readiness"]["model"]
                               and any(s["pid"] == r["process"]["pid"] and
                                       s["port"] in services["strata"]["listen_ports"] for s in listeners)
                               for r in receipts):
                        time.sleep(2)
                        continue
                else:
                    port = services["dispatcher"]["listen_ports"][1]
                    router = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
                    require(all(s["address"] == "127.0.0.1" and
                                processes[s["pid"]]["name"].lower() == "llama-server.exe"
                                for s in listeners if s["port"] == port), "Unexpected router listener.")
                    try:
                        router.request("GET", "/health")
                        if router.getresponse().status != 200:
                            raise OSError("Router unavailable.")
                    finally:
                        router.close()
                for name, service in services.items():
                    if service["enabled"]:
                        subprocess.run(["pwsh", "-NoProfile", "-File", u.TOOLS / "aiw-native-health.ps1",
                                        "-Config", folder / u.HOST, "-Service", name], check=True, timeout=30)
                require(m.owned(folder) == identity, "Supervisor changed.")
                return
            except (OSError, http.client.HTTPException, subprocess.CalledProcessError):
                pass
        time.sleep(3)
    raise TimeoutError("Inference readiness failed.")


def change(folder, before, current, owner, work, proposed, task=None, previous=None):
    """Switch only from an observed selection. Recover on cancellation or failed readiness."""
    backup = work / "rollback"
    selected = identity = None
    success = False
    if task:
        question = "Run this task once? Running services will be interrupted."
    elif owner:
        question = "Stop the current services and start the selected launch with all enabled services?"
    else:
        question = "Apply this selection and start all enabled AIW services?"
    m.consent("SWITCH", question)
    require(m.fingerprints(folder) == before, "Host changed during review.")
    if owner:
        m.stop(folder, owner)
    try:
        with aiw["windows_start_lock"](folder):
            u.stopped(folder, current, grace=m.ENGINE_EXIT_GRACE)
            require(m.fingerprints(folder) == before, "Host changed before activation.")
            if task:
                task()
                return
            if previous:
                u.restore(folder, previous)
            else:
                u.transaction(folder, backup, proposed, compact=True)
            selected = m.fingerprints(folder)
            if not previous:
                service = proposed["services"]["strata" if proposed["services"]["strata"]["enabled"] else "dispatcher"]
                chain = {p: u.digest(Path(p)) for p in [service["executable"], *service["integrity_files"]]}
                m.consent("APPROVE", "Approve this exact launch?")
                require(m.fingerprints(folder) == selected, "Host changed during approval.")
                u.check_files(chain)
                if not proposed["services"]["strata"]["enabled"] and "--bin-dir" in service.get("arguments", []):
                    check_selection(Path(u.option(service["arguments"], "--bin-dir")), folder)
                u.integrity(folder, "-Approve")
                selected[u.APPROVAL] = u.digest(folder / u.APPROVAL)
            u.host["preflight"](folder)
        try:
            identity = m.start(folder)
        except BaseException:
            if aiw["verified_windows_supervisor_pid"](folder):
                identity = m.owned(folder)
            raise
        ready(folder, identity)
        require(m.fingerprints(folder) == selected, "Host changed during startup.")
        success = True
        return selected
    finally:
        if not success:
            if selected:
                require(m.fingerprints(folder) == selected, "Host edited independently. Inspect rollback files.")
                if identity:
                    m.stop(folder, identity)
                with aiw["windows_start_lock"](folder):
                    u.stopped(folder, proposed, grace=m.ENGINE_EXIT_GRACE)
                    require(m.fingerprints(folder) == selected, "Host changed during shutdown.")
                    u.restore(folder, backup)
            if owner:
                require(m.fingerprints(folder) == before, "Manual recovery required.")
                ready(folder, m.start(folder))


def run(repo, argv, capture=False):
    env = u.dispatcher_env()
    if (repo / "runtime.local.yaml").is_file():
        env.pop("LLAMA_MODEL_ROOT", None)
    return subprocess.run([repo / ".venv/Scripts/python.exe", *argv], cwd=repo, env=env,
                          check=True, stdout=subprocess.PIPE if capture else None).stdout


def verify_inputs(config, repo, folder):
    """Reject drift while the old service is still available."""
    gateway = config["services"]["dispatcher"]
    require(Path(gateway["working_directory"]) == repo, "Different Dispatcher checkout.")
    if config["services"]["strata"]["enabled"]:
        snapshot, plan = m.snapshot(config)
        roots = plan["services"]["strata"]["roots"]
        frozen = snapshot.parent / "intent" / plan["instance"]
        if frozen.exists():
            require(u.digest(frozen / "instance.yaml") == u.digest(u.instance_path(repo, plan) / "instance.yaml"),
                    "Instance identity changed.")
        args = ["src/dispatcher.py", "plan", "--instance", str(frozen) if frozen.exists() else plan["instance"],
                "--ensemble", plan["ensemble"], "--engine-root", roots["engine"],
                "--data-root", roots["data"], "--model-root", roots["model"], "--check", snapshot]
        if "legacy_ensemble" in plan:
            args.extend(["--legacy-ensemble", plan["legacy_ensemble"]["name"]])
        run(repo, args)
    else:
        require(u.host["managed_router"](config["services"]), "Unexpected gateway.")
        args = gateway["arguments"]
        check_selection(Path(u.option(args, "--bin-dir")), folder)
        run(repo, [*args, "--preview"], True)


def save_host(folder, destination, files):
    destination.mkdir()
    for filename in u.FILES:
        u.write(destination / filename, (folder / filename).read_bytes(), replace=False)
    require(m.fingerprints(destination) == files, "Host changed during backup.")
    u.save(destination / "hashes.json", files)


def remember(state, view, approved):
    if approved and view["mode"] == "serve":
        state["default"] = view["name"]


def save_tested(folder, state, owner):
    """Save the running host and its approval, never pending edits in the launch folder."""
    state_file = u.ordinary(folder / "inference-selection.json")
    require(owner and state.get("active"), "Start a launch with L and test it first.")
    work = u.ordinary(folder / "launches" / uuid.uuid4().hex)
    with aiw["windows_start_lock"](folder):
        require(m.owned(folder) == owner and u.read(state_file) == state
                and m.fingerprints(folder) == state["files"], "Selection changed. Check the running launch.")
        work.mkdir(parents=True)
        save_host(folder, work / "saved", state["files"])
        saved = dict(state, saved=str(work / "saved"))
        remember(saved, {"mode": "serve", "name": state["active"]}, True)
        u.save(work / "default.json", saved)
        require(m.owned(folder) == owner and u.read(state_file) == state
                and m.fingerprints(folder) == state["files"], "Selection changed during save.")
        u.write(state_file, json.dumps(saved).encode())
    print("Saved for recovery:", saved["default"])
    print("Use Run and monitor > D to restore this version.")


def choose_action(state, plan, running):
    native = plan["services"]["strata"]
    active = state.get("active", plan["ensemble"])
    summary = state.get("summary") or [native["backend"], native["readiness"]["model"],
                                       "context", native["declared"].get("context")]
    backend, model = summary[:2]
    if isinstance(model, dict):
        model = ", ".join(str(v) for v in model.values())
    context = summary[-1]
    if isinstance(context, dict):
        context = context.get("context") or context.get("models") or context
        if isinstance(context, dict):
            context = ", ".join(str(v.get("ctx-size") if isinstance(v, dict) else v)
                                for v in context.values() if v)
    print("Supervisor:", "running" if running else "stopped")
    print("Normal start:", active, f"({backend})")
    print("Model:", model or "unknown")
    print("Context:", context or "unknown")
    if state.get("saved") and state["saved"] != state.get("base"):
        print("Saved for recovery:", state["default"])
    print()
    print("  1  Create a new start configuration")
    print("     Choose an ensemble. Only the launch file is created.")
    print("  2  Edit, preview or start a saved configuration")
    print("     Select it again after editing the launch, profiles or ensemble.")
    print("     Also use this after changing installation paths in menu 6.")
    print()
    verb = "Restart" if running else "Start"
    print(f"  r  {verb} all enabled services with {active} (ignore pending edits)")
    if running:
        print("  x  Stop all AIW services")
    if state.get("previous"):
        print("  p  Restore previous configuration")
    if state.get("saved") or state.get("base"):
        print("  d  Restore and start:", state.get("default", plan["ensemble"]))
    if state.get("base"):
        print("  o  Restore original host")
    print("  Enter  Back")
    while True:
        print("Choice", flush=True)
        choice = input().strip().lower()
        action = {"1": "n", "2": "s"}.get(choice, choice)
        if (action in ("", "s", "n", "r") or (action == "x" and running)
                or (action == "p" and state.get("previous"))
                or (action == "d" and (state.get("saved") or state.get("base")))
                or (action == "o" and state.get("base"))):
            return action
        print("Choose a listed option.")


def path_catalog(repo):
    try:
        return catalog_view(repo)
    except (subprocess.CalledProcessError, ValueError, OSError):
        print("Cannot read runtime.local.yaml. Use e to check the file and verify Dispatcher setup.")
        return {}


def open_folder_menu(folder, data, repo, catalog, local):
    choices = []

    def offer(label, value):
        if value:
            choices.append(value)
            print(f"  {len(choices)}  {label}:\n     {value}")

    print("\n=== Open a folder in File Explorer ===")
    print("Numbers only open folders. They do not select a build or change settings.")
    print("\nConfiguration files:")
    offer("AIW service settings", str(folder))
    if repo:
        offer("Dispatcher program and local settings", str(repo))
        offer("Instances with launches, ensembles and profiles", str(repo / "instances"))
    for label, title in (("configured", "Current service settings"), ("original", "Original settings for rollback")):
        host = data.get(label, {})
        dispatcher = host.get("dispatcher", {})
        roots = host.get("snapshot_references", {})
        if dispatcher.get("bin-dir"):
            print(f"\n{title} (llama.cpp):")
            offer("Server binaries", dispatcher["bin-dir"])
            offer("Model files", dispatcher.get("model-root"))
        if roots:
            print(f"\n{title} (Strata Terminal {host.get('planned_terminal_version', 'version unknown')}):")
            offer("Terminal program", roots.get("engine"))
            offer("Run configurations (JSON)", roots.get("data"))
            offer("Model files", roots.get("model"))
    if catalog:
        print("\nFor future launches (runtime.local.yaml):")
        local_llama = catalog["llama_cpp"]
        offer("llama.cpp model files", local_llama["model_root"])
        for key, path in local_llama["builds"].items():
            default = " (default)" if key == local_llama["default_build"] else ""
            offer(f"llama.cpp build {key}{default}", path)
        native = catalog.get("strata", {})
        for key, paths in native.get("installations", {}).items():
            default = " (default)" if key == native["default_installation"] else ""
            print(f"\nStrata installation {key}{default}:")
            offer("Terminal program", paths["terminal"])
            offer("Run configurations (JSON)", paths["data_root"])
            offer("Model files", paths["model_root"])
    while True:
        choice = input("\nFolder number (Enter to go back): ").strip()
        if not choice:
            return
        if choice.isdecimal() and 1 <= int(choice) <= len(choices):
            try:
                path = local(choices[int(choice) - 1])
                if path.is_dir():
                    os.startfile(str(path), "explore")
                    return
                print("Folder missing:", path)
            except (OSError, ValueError):
                print("Cannot open this folder. Check the local path and access rights.")
        else:
            print("Choose a listed folder number.")


def path_diagnostics(data, catalog, folder):
    labels = {"host_directory": "Terminal folder", "host_config": "Run configuration path",
              "config": "Run configuration contents", "server": "Server script",
              "version_source": "Terminal version file", "engine": "Engine executable"}
    print("\n=== Installation checks ===")
    if catalog:
        print("llama.cpp builds in runtime.local.yaml:")
        for key, path in catalog["llama_cpp"]["builds"].items():
            print(f"  {key}: {build_status(Path(path), folder)}")
    for key, title in (("configured", "Current"), ("original", "Original")):
        host = data.get(key, {})
        roots = host.get("snapshot_references")
        if not roots:
            continue
        print(f"\n{title} Strata setup compared with the saved service configuration:")
        print("  Engine program:\n    ", roots.get("engine_executable", "unknown"))
        print("  Run configuration:\n    ", roots.get("config", "unknown"))
        checks = host.get("matches_snapshot", {})
        if checks and all(checks.get(field) is True for field in labels):
            print("  All six path and file checks passed.")
        else:
            for field, label in labels.items():
                print(f"  {label}:", {True: "matches", False: "CHANGED", None: "unknown"}[checks.get(field)])
    print("\nProcesses seen on this computer:")
    if "processes" in data["errors"]:
        print("  Process information unavailable.")
    elif not data["observed"]:
        print("  No matching processes found. This is normal when services are stopped.")
    else:
        print("  A matching port alone cannot confirm which service owns the process.")
        for row in data["observed"]:
            roles = ", ".join(row["matching_ports_for"]) or "no matching service port"
            print(f"  PID {row['pid']} ({roles}):", row["image"] or "unknown program")
    for key, reason in data["errors"].items():
        print(f"  Could not check {key}: {reason}")


def show_paths(folder):
    inventory = runpy.run_path(str(Path(__file__).with_name("aiw-inventory.py")))
    while True:
        data = inventory["collect"](folder, [], details=False)
        current = data["configured"]
        dispatcher = current.get("dispatcher", {})
        repo = Path(dispatcher["directory"]) if dispatcher.get("directory") else None
        roots = data.get("original", current).get("snapshot_references", {})
        present = dispatcher.get("runtime_file_present")
        can_create = repo and not present and all(roots.get(k) for k in ("engine", "data", "model"))
        print("\n=== 6 | Set up llama.cpp and Strata on this computer ===")
        if repo and present:
            print("Local settings:", repo / "runtime.local.yaml")
            print("Changes apply when you select a launch again in menu 5.")
            print("\n  e  Edit build and model paths in Notepad")
        elif can_create:
            print("First setup: press i to create the local settings file.")
            print("AIW copies the original Strata paths and suggests llama.cpp paths.")
            print("Check the llama.cpp build and model folders in Notepad, then save.")
            print("\n  i  Create runtime.local.yaml and open it in Notepad")
        else:
            print("Setup unavailable: the Dispatcher folder or original Strata paths are missing.")
            print("Use d for details or return to menu 2 to check service settings.")
        print("  f  Open a configuration, program or model folder")
        print("  d  Check installations and running processes")
        print("  Enter  Return to the main menu")
        choice = input("\nChoose an action: ").strip().lower()
        if not choice:
            return
        if choice in ("f", "d"):
            catalog = path_catalog(repo) if repo and present else {}
            if choice == "f":
                open_folder_menu(folder, data, repo, catalog, inventory["local"])
            else:
                print("Checking files and processes...", flush=True)
                path_diagnostics(inventory["collect"](folder, []), catalog, folder)
                input("\nPress Enter to go back: ")
            continue
        if choice == "i" and can_create:
            catalog_view(repo, roots)
            print("Created:", repo / "runtime.local.yaml")
        elif not (choice == "e" and repo and present):
            print("Choose one of the listed actions.")
            continue
        subprocess.run([Path(os.environ["SystemRoot"]) / "System32/notepad.exe",
                        u.ordinary(repo / "runtime.local.yaml")], check=True)
        print("Create a launch in menu 5 or choose one in Run and monitor > L.")
        return


def main():
    if sys.argv[1:] == ["--paths"]:
        return show_paths(aiw["default_dir"]())
    shortcuts = {("--choose-launch",): "s", ("--save-tested",): "save", ("--restore-tested",): "d"}
    action = shortcuts.get(tuple(sys.argv[1:]))
    if action == "s":
        print("Choose a launch to preview. Press s in its preview to start all enabled services.")
        print("Press Enter to go back without switching.", flush=True)
    elif not action:
        print("\n=== Inference | Manage launches ===", flush=True)
    folder = aiw["default_dir"]()
    current = u.host["load"](folder)
    state_file = u.ordinary(folder / "inference-selection.json")
    before = m.fingerprints(folder)
    state = u.read(state_file) if state_file.exists() else {"files": before}
    require(state["files"] == before, "Host changed outside Inference. Reconcile the selection first.")
    base = current
    if "base" in state:
        original = u.ordinary(Path(state["base"]))
        require(u.digest(original / u.HOST) == state["base_digest"], "Original host backup changed.")
        base = u.read(original / u.HOST)
    _, plan = m.snapshot(base)
    native = plan["services"]["strata"]
    gateway = base["services"]["dispatcher"]
    repo = u.ordinary(Path(gateway["working_directory"]))
    owner = m.owned(folder) if aiw["verified_windows_supervisor_pid"](folder) else None
    active = state.get("active", plan["ensemble"])
    default = state.get("saved") or state.get("base")
    if action == "save":
        require(owner and state.get("active"), "Start a launch with L and test it first.")
        print("Running launch:", active)
        if state.get("saved") and state["saved"] != state.get("base"):
            print("This replaces the recovery choice:", state["default"])
        print("This saves the running version without restarting services.")
        if input("After testing your clients, type SAVE to keep this version (Enter cancels): ").strip() != "SAVE":
            return
        u.integrity(folder)
        verify_inputs(current, repo, folder)
        ready(folder, owner)
        save_tested(folder, state, owner)
        return
    if action == "d":
        require(state.get("saved") and state["saved"] != state.get("base"),
                "No tested launch saved yet. Use S after testing a running launch.")
    action = action or choose_action(state, plan, bool(owner))
    if not action:
        return
    if action == "x" and owner:
        m.consent("STOP", "Stop all AIW services?")
        m.stop(folder, owner)
        return
    if action == "r":
        aiw["check_production_security_gate"](folder, folder / "process-compose.yaml", "up", None)
        u.integrity(folder)
        verify_inputs(current, repo, folder)
        if owner:
            m.consent("RESTART", "Restart all AIW services?")
            require(m.fingerprints(folder) == before, "Host changed before restart.")
            m.stop(folder, owner)
        u.stopped(folder, current, grace=m.ENGINE_EXIT_GRACE)
        ready(folder, m.start(folder))
        return
    work = u.ordinary(folder / "launches" / uuid.uuid4().hex)
    previous = None
    task = proposed = None
    restore = {"p": state.get("previous"), "d": default, "o": state.get("base")}.get(action)
    if restore:
        previous = u.ordinary(Path(restore))
        proposed = u.read(previous / u.HOST)
        require(u.digest(previous / u.HOST) == u.read(previous / "hashes.json")[u.HOST],
                "Previous host changed.")
        prior = u.read(previous.parent / ("default.json" if previous.name == "saved" else "selection.json"))
        require(prior["files"] == u.read(previous / "hashes.json"), "Previous selection changed.")
        print("Restore and start:", prior.get("active", plan["ensemble"]))
    elif action in ("s", "n"):
        roots = native["roots"]
        catalog = (repo / "runtime.local.yaml").is_file()
        build = None
        if not catalog and os.getenv("AIW_LLAMA_BIN"):
            build = Path(os.environ["AIW_LLAMA_BIN"])
        common = ["--instance", plan["instance"]]
        use_native_catalog = catalog and "strata" in catalog_view(repo)
        if not use_native_catalog:
            common.extend(["--engine-root", roots["engine"], "--data-root", roots["data"],
                           "--native-models", roots["model"]])
        if not catalog:
            common.extend(["--model-root", os.getenv("LLAMA_MODEL_ROOT", roots["model"])])
        if build:
            common.extend(["--bin-dir", str(u.ordinary(build))])
        menu = ["src/dispatcher.py", "inference", *common, "--aiw", "--baseline", plan["ensemble"]]
        if use_native_catalog:
            menu.extend(["--help-terminal", roots["engine"]])
        if action == "n":
            menu.append("--new")
        for alias in plan["aliases"]:
            menu.extend(["--gateway-alias", alias])
        if owner:
            menu.extend(["--active", active])
        menu.extend(["--default", state.get("default", plan["ensemble"])])
        raw = run(repo, menu, True)
        if not raw.strip():
            return
        view = json.loads(raw)
        if sys.argv[1:] == ["--choose-launch"] and view["mode"] != "serve":
            print("This is a one-time task. Use menu 5 to run it. No services changed.")
            return
        versions = u.read(u.ROOT / "config/versions.json")["versions"]
        require(view["contract"] == versions["inference_launch_contract"], "Update the Dispatcher checkout.")
        command = ["src/dispatcher.py", "launch", view["name"], *common]
        if view["backend"] == "llama.cpp":
            if catalog:
                require(view.get("bin_dir") and view.get("model_root"), "Update Dispatcher and check runtime.local.yaml.")
                build = u.ordinary(Path(view["bin_dir"]))
                command.extend(["--bin-dir", str(build), "--model-root", view["model_root"]])
            require(build, "Configure a numbered build in Dispatcher runtime.local.yaml.")
            for alias in plan["aliases"]:
                command.extend(["--gateway-alias", alias])
        elif use_native_catalog:
            selected_roots = view["roots"]
            command.extend(["--engine-root", selected_roots["engine"], "--data-root", selected_roots["data"],
                            "--native-models", selected_roots["model"]])
        if view["mode"] != "serve":
            def task():
                check_selection(build, folder)
                run(repo, [*command, "--expected", view["digest"]])
    else:
        return
    aiw["check_production_security_gate"](folder, folder / "process-compose.yaml", "up", None)
    u.integrity(folder)
    if action != "o":
        verify_inputs(current, repo, folder)
        if owner:
            ready(folder, owner)
    if not previous and view["backend"] == "llama.cpp":
        print(check_selection(build, folder, accept=True))
    work.mkdir(parents=True)
    if not previous and not task:
        proposed = prepare(base, repo, work, view, command, build, plan)
    if proposed:
        u.host["validate"](proposed)
        verify_inputs(proposed, repo, folder)
        require(proposed["services"]["dispatcher"]["environment"] == current["services"]["dispatcher"]["environment"],
                "Client settings changed. Reconcile the approved host first.")
    m.backup(repo, repo, plan, work)
    u.save(work / "selection.json", state)
    backup = work / "rollback"
    if previous:
        save_host(folder, backup, before)
    selected = change(folder, before, current, owner, work, proposed, task, previous)
    if task:
        return
    if action == "o":
        require(selected == prior["files"], "Restored host differs from original.")
        state_file.rename(work / "archived-selection.json")
        print("Original host restored and verified. Selection history archived.")
        return
    if previous:
        state = {**prior, "default": state["default"], "saved": state.get("saved"),
                 "base": state["base"], "base_digest": state["base_digest"]}
    else:
        state.setdefault("base", str(backup))
        state.setdefault("base_digest", before[u.HOST])
        state.setdefault("default", plan["ensemble"])
        configured = view["configured"]
        contexts = {k: v.get("ctx-size") for k, v in configured.get("models", {}).items()}
        state.update(active=view["name"], summary=[view["backend"], view.get("model"),
                                                   "context", configured.get("context", contexts)])
    state.update(files=selected, previous=str(backup))
    u.write(state_file, json.dumps(state).encode())
    print("Services ready. Normal startup now uses:", state.get("active", plan["ensemble"]))
    if not previous:
        print("Test your clients now, or press Enter and save later with Run and monitor > S.")
        if input("Type SAVE to keep this version for recovery (Enter skips): ").strip() == "SAVE":
            save_tested(folder, state, m.owned(folder))
    print("Verified. Previous selection available in Inference.")


def cli():
    try:
        main()
    except (u.host["ConfigurationError"], aiw["ConfigError"]) as exc:
        raise SystemExit(f"Inference unavailable. {exc}") from None
    except FileNotFoundError as exc:
        missing = Path(exc.filename).name if exc.filename else "required file"
        raise SystemExit(f"Missing {missing}. Check the installed host and Dispatcher paths in Setup.") from None
    except (KeyError, TypeError, json.JSONDecodeError):
        raise SystemExit("Cannot read the installed configuration. Check Setup and both checkout versions.") from None
    except ValueError as exc:
        raise SystemExit(f"Inference stopped. {exc}") from None
    except (OSError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"Inference stopped ({type(exc).__name__}). Check service status and logs.") from None
    except (EOFError, KeyboardInterrupt):
        raise SystemExit("Inference cancelled.") from None


if __name__ == "__main__":
    cli()
