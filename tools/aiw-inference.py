"""Explicit Windows native update operations. Never called during startup."""
import argparse
import uuid
import zipfile
import hashlib
import re
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import time

import yaml

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
aiw = runpy.run_path(str(TOOLS / "aiw-services.py"))
host = runpy.run_path(str(TOOLS / "aiw-native-host.py"))
write = aiw["private_write"]
HOST = "native-host.json"
APPROVAL = "strata-launch-approved.json"
FILES = (HOST, APPROVAL, "process-compose.yaml")
PINS = json.loads((ROOT / "config/versions.json").read_bytes())["versions"]["native_update"]
SHARDS = [
    (10946624, "4448186216b3af4cc558bbce2c3213f01608f8f8b2e5267a9767971dd3ec8082"),
    (49859583136, "3f342f1c1580473f1ee94ddd5b28206e8c07a70fa1a366f59d1d6c922919a6c9"),
    (49376141504, "56758f40269cad5cd9b0d3d6fbae0f40f6d5be6de49e4ab392dbe83157d9cbd3"),
    (12087983520, "753bda48b98ba4f1636134a90a967de1b2d3908a236c026e464777342e53510a"),
]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    write(path, json.dumps(data, indent=2).encode(), replace=False)


def ordinary(path):
    require(path.is_absolute() and path.resolve() == path and
            not any(p.is_symlink() or getattr(p, "is_junction", lambda: False)()
                    for p in (path, *path.parents)), "Linked or relative path refused: " + str(path))
    return path


def digest(path, progress=False):
    h = sha256()
    start = time.monotonic()
    with ordinary(path).open("rb") as stream:
        while block := stream.read(8 << 20):
            h.update(block)
            if progress and time.monotonic() - start >= 2:
                print(f"  {stream.tell() / 1e9:.1f} GB checked", flush=True)
                start = time.monotonic()
    return h.hexdigest()


def check_files(files):
    for name, expected in files.items():
        require(digest(Path(name)) == expected.lower(), "File drift: " + name)


def shards(folder):
    return {str(folder / f"Qwen3.8-Flash-Next-UD-Q4_K_XL-{i:05d}-of-00004.gguf"): spec
            for i, spec in enumerate(SHARDS, 1)}


def qualify(folder):
    files = shards(folder)
    for name, (size, _) in files.items():
        require(ordinary(Path(name)).stat().st_size == size, "Wrong shard size: " + name)
    for name, (_, expected) in files.items():
        print("Verifying", name, flush=True)
        require(digest(Path(name), True) == expected, "SHA-256 mismatch: " + name)
    return next(iter(files))


def option(args, flag):
    require(args.count(flag) == 1, "Expected a unique " + flag)
    return args[args.index(flag) + 1]


def stopped(folder, config, grace=0):
    ports = {p for s in config["services"].values() if s["enabled"] for p in s["listen_ports"]}
    deadline = time.monotonic() + grace
    last = None
    while True:
        require(not os.path.lexists(aiw["windows_supervisor_state_path"](folder)),
                "Supervisor record present. Stop AIW first.")
        sockets, processes = aiw["windows_tcp_process_inventory"](ports | {18041})
        require(processes, "Empty Windows process inventory. Cannot establish ownership.")
        busy = [f"port {s['port']} PID {s['pid']} ({processes.get(s['pid'], {}).get('name', 'unknown')})"
                for s in sockets]
        busy.extend(f"{p['name']} PID {pid}" for pid, p in processes.items()
                    if p["name"].lower() in {"strata.exe", "strata-hip.exe", "llama-server.exe"})
        if not busy:
            return
        detail = ", ".join(sorted(busy))
        require(time.monotonic() < deadline, "Still active: " + detail + ". Inspect ownership before restart.")
        if detail != last:
            print("[..] Waiting for exit:", detail, flush=True)
            last = detail
        time.sleep(2)


def git_head(repo):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()
    require(Path(git("rev-parse", "--show-toplevel")) == repo and not git("status", "--porcelain"),
            "Expected a clean dedicated Git checkout.")
    return git("rev-parse", "HEAD")


def test_root(repo, production):
    ordinary(repo)
    ordinary(repo / ".venv")
    require(not repo.is_relative_to(production) and not production.is_relative_to(repo)
            and git_head(repo) == PINS["dispatcher_test"], "Separate pinned test Dispatcher required.")


def isolated(slot):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("STRATA_", "PYTHON"))}
    for key in ("HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "XDG_STATE_HOME"):
        env[key] = str(slot / "private")
    env.update(STRATA_COMPONENTS_DIR=str(slot / "components"), STRATA_REQUIRE_SIGNED_COMPONENTS="1",
               STRATA_CONTROL_INSTALL="1", STRATA_INSTALL_DIR=str(slot / "install"))
    return env


def stage(slot, old):
    slot.mkdir(parents=True)
    (slot / "private").mkdir()
    source = slot / "source"
    require(shutil.disk_usage(slot).free > 10 * 1024**3, "Need 10 GiB staging headroom.")
    print("Fetching pinned Strata updater and setup tools", flush=True)
    subprocess.run(["git", "clone", "--depth", "1", "--no-checkout", "--branch", PINS["strata_tag"],
                    "https://github.com/Niko1221/Strata.git", source], check=True, timeout=600)
    subprocess.run(["git", "checkout", "--quiet", "--detach", PINS["strata_commit"]],
                   cwd=source, check=True, timeout=120)
    require(git_head(source) == PINS["strata_commit"], "Upstream source pin mismatch.")
    python = slot / "venv/Scripts/python.exe"
    subprocess.run(["uv", "venv", "--python", "3.12", slot / "venv"], check=True, timeout=300)
    subprocess.run(["uv", "pip", "install", "--python", python, "--only-binary", ":all:",
                    "-r", source / "terminal/requirements.txt"], check=True, timeout=600)
    save(slot / "baseline.json", old)
    print("Running signed vendor update and original-model test in isolation", flush=True)
    env = isolated(slot)
    env.pop("STRATA_CONTROL_INSTALL")
    env.pop("STRATA_INSTALL_DIR")
    subprocess.run([python, "-I", TOOLS / "aiw-strata-feed.py"], cwd=slot,
                   env=env, check=True, timeout=3600)
    engine = read(slot / "engine.json")
    check_files(engine["files"])
    save(slot / "stage.json", {str(p): digest(p) for p in
                              (python, slot / "engine.json", slot / "baseline.json")})


def setup(slot, gguf, tools_slot=None, context=8192):
    tools_slot = tools_slot or slot
    require(git_head(tools_slot / "source") == PINS["strata_commit"], "Source drift.")
    first = qualify(gguf)
    require(shutil.disk_usage(slot).free > 10 * 1024**3, "Need 10 GiB setup headroom.")
    home = slot / "install"
    home.mkdir()
    terminal = tools_slot / "source/terminal"
    env = isolated(slot)
    env.update(STRATA_SETTINGS_FILE=str(slot / "private/settings.json"),
               STRATA_COMPONENTS_DIR=str(tools_slot / "components"), STRATA_NEED_ENGINE="1")
    print("Preparing a separate text-only Q4 pack, no launch", flush=True)
    subprocess.run([tools_slot / "venv/Scripts/python.exe", "-E", "-s", terminal / "setup.py",
                    "--setup", "--yes", "--no-start", "--family", "unsloth", "--model", "UD-Q4_K_XL",
                    "--gguf-dir", gguf, "--data-dir", slot / "data", "--vision", "none",
                    "--mtp", "off", "--parallel", "1", "--context", str(context)],
                   cwd=terminal, env=env, check=True, timeout=3600)
    configs = [read(p) for p in home.glob("strata-*.json") if "args" in read(p)]
    require(len(configs) == 1, "Expected one new Q4 profile.")
    cfg = configs[0]
    require(Path(option(cfg["args"], "--native")) == Path(first)
            and Path(option(cfg["args"], "--pack")).is_dir()
            and "--control-vector-scaled" not in cfg["args"], "Unexpected Q4 native inputs.")
    return cfg


def bind(config, engine):
    cfg = deepcopy(config)
    exe = Path(engine["exe"])
    paths = {Path(p) for p in engine["files"]}
    require(exe in paths, "Unsigned entry point.")
    cfg.update(exe=str(exe), lib_dirs=engine["libs"])
    if cfg.get("vision"):
        vision = exe.parent / Path(cfg["vision"]["exe"]).name
        require(vision in paths, "Matching signed vision executable absent.")
        cfg["vision"]["exe"] = str(vision)
    return cfg


def instance_path(repo, plan):
    name = plan["instance"]
    require(Path(name).name == name and name not in ("", ".", ".."), "Invalid instance.")
    return ordinary(repo / "instances" / name)


def seed_test(source, dest, plan):
    # Only the intent files authenticated by the accepted snapshot. No DB or registry.
    for relative, expected in plan["sources"].items():
        if not relative.startswith("instance/"):
            continue
        rel = Path(relative[9:])
        require(not rel.is_absolute() and ".." not in rel.parts and rel.suffix == ".yaml",
                "Unexpected intent path.")
        src, target = ordinary(source / rel), ordinary(dest / rel)
        require(digest(src) == expected, "Production intent changed.")
        if target.exists():
            require(digest(target) == expected and not target.samefile(src), "Test intent conflict.")
        else:
            write(target, src.read_bytes(), replace=False)
    ordinary(dest / "data").mkdir(exist_ok=True)


def q4_intent(instance, plan, cfg):
    ensemble = yaml.safe_load((instance / "ensembles" / (plan["ensemble"] + ".yaml")).read_bytes())
    entry, = [m for m in ensemble["models"] if "profile" in m]
    profile = yaml.safe_load((instance / "profiles" / (entry["profile"] + ".yaml")).read_bytes())
    profile.update(native_config="strata-q4.json", native_model=cfg["model_name"],
                   requires={"context": int(option(cfg["args"], "--max-context")), "vision": False})
    entry["profile"] = "aiw-q4"
    for kind, doc in (("profiles", profile), ("ensembles", ensemble)):
        target = ordinary(instance / kind / "aiw-q4.yaml")
        data = yaml.safe_dump(doc, sort_keys=False).encode()
        if target.exists():
            require(target.read_bytes() == data, "Existing Q4 intent differs.")
        else:
            write(target, data, replace=False)


def dispatcher_env():
    # Outer uv run --no-project uses a temporary environment. Let the inner
    # frozen project select its own .venv without touching the calling shell.
    env = os.environ.copy()
    for key in ("VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT"):
        env.pop(key, None)
    return env


def compile_plan(repo, plan, data, snapshot, checking):
    args = ["uv", "run", "--frozen", "python", "src/dispatcher.py", "plan",
            "--instance", plan["instance"], "--ensemble", plan["ensemble"],
            "--engine-root", plan["services"]["strata"]["roots"]["engine"], "--data-root", data,
            "--check" if checking else "--snapshot", snapshot]
    if Path(plan["instance"]).is_absolute():
        args.extend(["--model-root", plan["services"]["strata"]["roots"]["model"]])
    if "legacy_ensemble" in plan:
        args.extend(["--legacy-ensemble", plan["legacy_ensemble"]["name"]])
    subprocess.run(args, cwd=repo, env=dispatcher_env(), check=True, stdout=subprocess.DEVNULL, timeout=300)
    return read(snapshot / "plan.json")


def prepare(folder, slot, config, repo, model, gguf, tools_slot=None, context=8192):
    dispatcher = config["services"]["dispatcher"]
    prod = ordinary(Path(dispatcher["working_directory"]))
    test_root(repo, prod)
    previous = ordinary(Path(option(dispatcher["arguments"], "--snapshot")))
    plan = read(previous / "plan.json")
    require(plan["plan_digest"] == option(dispatcher["arguments"], "--digest"), "Stale plan.")
    original = plan["services"]["strata"]
    require(original["terminal_version"] == "0.2.24", "Revisit source compatibility.")
    instance = instance_path(repo, plan)
    if not (slot / "test.json").exists():
        require(not instance.exists(), "Test instance exists. Use a fresh test worktree.")
        save(slot / "test.json", dict(repo=str(repo), prod=str(prod), baseline=digest(folder / HOST)))
    require(read(slot / "test.json") == dict(repo=str(repo), prod=str(prod), baseline=digest(folder / HOST)),
            "Baseline or checkout changed.")
    seed_test(instance_path(prod, plan), instance, plan)
    check_files(read(slot / "stage.json"))
    engine = read(slot / "engine.json")
    check_files(engine["files"])
    candidate = slot / model
    candidate.mkdir()
    cfg = read(slot / "baseline.json")
    name = Path(original["native_inputs"]["native_config"]["path"]).name
    if model == "q4":
        cfg = setup(slot, gguf, tools_slot, context)
        require(option(cfg["args"], "--max-context") == str(context), "Unexpected native Q4 context.")
        q4_intent(instance, plan, cfg)
        plan["ensemble"] = "aiw-q4"
        name = "strata-q4.json"
    if model == "original":
        sidecar = Path(original["native_inputs"]["native_config"]["path"]).with_suffix(".shared-settings.json")
        if sidecar.exists():
            require(digest(sidecar) == original["native_inputs"]["shared_settings_sha256"], "Settings drift.")
            write(candidate / sidecar.name, sidecar.read_bytes(), replace=False)
    cfg["log"] = str(candidate / "strata.log")
    save(candidate / name, bind(cfg, engine))
    snapshot = candidate / "snapshot"
    new = compile_plan(repo, plan, candidate, snapshot, False)
    compile_plan(repo, new, candidate, snapshot, True)
    require(new["machine_guid"] == plan["machine_guid"] and
            new["services"]["strata"]["native_inputs"]["engine_sha256"] == digest(Path(engine["exe"])),
            "Unexpected Launcher identity.")
    files = [candidate / name, snapshot / "plan.json", snapshot / "strata-attach.json",
             slot / "engine.json", slot / "test.json", slot / "baseline.json"]
    save(candidate / "review.json", {str(p): digest(p) for p in files})
    print("Review", snapshot / "plan.json", "and", slot / "engine.json")
    print("Test plan verified. Review digest:", digest(candidate / "review.json"))


def declaration(config, repo, snapshot, plan, engine):
    updated = deepcopy(config)
    service = plan["services"]["strata"]
    native, dispatcher = (updated["services"][n] for n in ("strata", "dispatcher"))
    old = Path(option(native["arguments"], "--config"))
    argv = service["argv"]
    new = Path(option(argv, "--config"))
    previous = Path(option(dispatcher["arguments"], "--snapshot"))
    require(native["arguments"][0] == argv[1] and Path(native["executable"]) == Path(argv[0]),
            "Unreviewed server change.")
    private = ordinary(snapshot.parent / ("production-runtime" if Path(dispatcher["working_directory"]) == repo else "trial-runtime"))
    for key in ("STRATA_RUNTIME_DIR", "STRATA_PROFILE_DIR", "STRATA_PRESET_DIR", "STRATA_DRAFT_COSTS_DIR"):
        if key in native["environment"]:
            location = private / key.lower()
            location.mkdir(exist_ok=True, parents=True)
            native["environment"][key] = str(location)
    if "STRATA_SETTINGS_FILE" in native["environment"]:
        private.mkdir(exist_ok=True)
        native["environment"]["STRATA_SETTINGS_FILE"] = str(private / "settings.json")
    native.update(arguments=argv[1:], working_directory=service["cwd"])
    native["required_paths"] = [str(new) if Path(p) == old else p for p in native["required_paths"]]
    chain = [Path(p) for p in native["integrity_files"]
             if Path(p) not in (old, previous / "plan.json", previous / "strata-attach.json")]
    # Keep the original approved dependencies and also cover every new engine file.
    native["integrity_files"] = list(map(str, dict.fromkeys(
        chain + [Path(argv[1]), new, snapshot / "plan.json", snapshot / "strata-attach.json",
                 *map(Path, engine["files"])])))
    dispatcher["working_directory"] = str(repo)
    args = dispatcher["arguments"]
    require("scripts/s08_aiw_gateway.py" in args, "Expected reviewed S08 gateway.")
    for flag, value in (("--digest", plan["plan_digest"]), ("--snapshot", str(snapshot)),
                        ("--aiw-root", str(ROOT))):
        option(args, flag)
        args[args.index(flag) + 1] = value
    require(Path(option(args, "--services-dir")) == aiw["default_dir"](), "Different AIW services directory.")
    return updated


def restore(folder, backup):
    files = read(backup / "hashes.json")
    require(set(files) == set(FILES), "Incomplete rollback set.")
    check_files({str(backup / n): h for n, h in files.items()})
    for n in FILES:
        write(folder / n, (backup / n).read_bytes())
    check_files({str(folder / n): h for n, h in files.items()})


def transaction(folder, backup, proposed, *, compact=False):
    backup.mkdir()
    for n in FILES:
        write(backup / n, ordinary(folder / n).read_bytes(), replace=False)
    save(backup / "hashes.json", {n: digest(backup / n) for n in FILES})
    save(backup / "selected.json", proposed)
    try:
        write(folder / HOST, (backup / "selected.json").read_bytes())
        host["render"](folder)
        if compact:
            integrity(folder, "-Review", "-Summary")
        else:
            integrity(folder, "-Review")
    except BaseException:
        restore(folder, backup)
        raise


def integrity(folder, *args):
    subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-File", TOOLS / "aiw-native-integrity.ps1",
                    "-Config", folder / HOST, "-Service", "strata", *args], check=True, timeout=180)


def select(folder, slot, config, candidate, production, review, guided=False):
    require(digest(candidate / "review.json") == review, "Supply exact reviewed SHA-256.")
    check_files(read(candidate / "review.json"))
    test = read(slot / "test.json")
    require(test["baseline"] == digest(folder / HOST), "Restore original host first.")
    prod, repo = Path(test["prod"]), Path(test["repo"])
    test_root(repo, prod)
    ordinary(instance_path(repo, read(candidate / "snapshot/plan.json")) / "data")
    snapshot = candidate / "snapshot"
    plan = read(snapshot / "plan.json")
    engine = read(slot / "engine.json")
    check_files(engine["files"])
    if candidate.name == "q4":
        cfg = read(candidate / "strata-q4.json")
        qualify(Path(option(cfg["args"], "--native")).parent)
    compile_plan(repo, plan, candidate, snapshot, True)
    if production:
        require(read(candidate / "qualified.json") == dict(review=review, digest=plan["plan_digest"]),
                "Test acceptance missing.")
        repo = prod
        if candidate.name == "q4":
            baseline = read(Path(option(config["services"]["dispatcher"]["arguments"], "--snapshot")) / "plan.json")
            q4_intent(instance_path(prod, plan), baseline, cfg)
        compile_plan(repo, plan, candidate, snapshot, True)
    require(digest(folder / HOST) == test["baseline"], "Host changed during review.")
    proposed = declaration(config, repo, snapshot, plan, engine)
    host["validate"](proposed)
    stopped(folder, config)
    backup = candidate / ("production" if production else "trial")
    transaction(folder, backup, proposed)
    if not guided:
        print("Stopped selection only. Review above, then explicitly approve with aiw host integrity-approve.")


def verify(folder, candidate, production):
    backup = candidate / ("production" if production else "trial")
    require(digest(folder / HOST) == digest(backup / "selected.json"), "Wrong active host configuration.")
    integrity(folder)
    check_files(read(candidate / "review.json"))
    owner = aiw["verified_windows_supervisor_pid"](folder)
    require(owner, "No verified supervisor.")
    services = host["load"](folder)["services"]
    ports = {p for s in services.values() if s["enabled"] for p in s["listen_ports"]}
    listeners, processes = aiw["windows_tcp_process_inventory"](ports)
    require(ports == {s["port"] for s in listeners} and all(
        aiw["windows_is_supervised_pid"](s["pid"], owner, processes) for s in listeners),
        "Missing or foreign service listener.")
    plan = read(candidate / "snapshot/plan.json")
    receipts = [read(p) for p in candidate.glob("receipt-*.json")
                if p.stat().st_mtime_ns >= (backup / "selected.json").stat().st_mtime_ns]
    require(any(r["plan_digest"] == plan["plan_digest"] and r["machine_guid"] == plan["machine_guid"]
                and r["supervisor"] == aiw["windows_process_identity"](owner)
                and r["ready_model"] == plan["services"]["strata"]["readiness"]["model"]
                and any(s["pid"] == r["process"]["pid"] and s["port"] in services["strata"]["listen_ports"]
                        for s in listeners) for r in receipts), "Fresh matching S08 receipt missing.")
    for name, service in services.items():
        if service["enabled"]:
            print("Checking", name, flush=True)
            subprocess.run(["pwsh", "-NoProfile", "-File", TOOLS / "aiw-native-health.ps1",
                            "-Config", folder / HOST, "-Service", name], check=True, timeout=30)
    if not production and not (candidate / "qualified.json").exists():
        save(candidate / "qualified.json", dict(review=digest(candidate / "review.json"), digest=plan["plan_digest"]))
    print("Verified supervised services and S08 receipt.")


def dispatcher_files(build, manifest):
    # PR #46 stores the official ZIP hashes and keeps both archives in place.
    # Reconstruct the expected payload without extracting or executing it.
    expected = {}
    assets = manifest["assets"]
    require(len(assets) == 2 and re.fullmatch(r"b[0-9]+", manifest["release"]),
            "Expected a Dispatcher CUDA release receipt.")
    for item in assets:
        name = item["name"]
        require(Path(name).name == name and name.endswith(".zip") and ":" not in name,
                "Invalid retained archive name.")
        archive = ordinary(build / "_downloads" / name)
        print("Checking retained archive", name, flush=True)
        require(digest(archive, True) == item["sha256"], "Retained archive drift: " + name)
        expected[archive] = item["sha256"]
        with zipfile.ZipFile(archive) as z:
            for entry in z.infolist():
                if entry.is_dir():
                    continue
                rel = Path(entry.filename)
                require(not rel.anchor and ".." not in rel.parts and ":" not in entry.filename
                        and rel.parts[0].lower() != "_downloads" and rel.name.lower() != "installation.json",
                        "Invalid archive member.")
                target = ordinary(build / rel)
                with z.open(entry) as stream:
                    value = hashlib.file_digest(stream, "sha256").hexdigest()
                require(expected.get(target, value) == value, "Conflicting archive members.")
                expected[target] = value
    return expected


def check_build(build):
    print("Verifying llama.cpp installation against local receipt", flush=True)
    manifest = read(ordinary(build / "installation.json"))
    if "files" in manifest:
        expected = {ordinary(build / item["path"]): item["sha256"] for item in manifest["files"]}
    else:
        expected = dispatcher_files(build, manifest)
    require(build / "llama-server.exe" in expected and
            all(p.is_relative_to(build) for p in expected), "Invalid llama.cpp slot.")
    require({p for p in build.rglob("*") if p.is_file()} ==
            set(expected) | {build / "installation.json"}, "Unexpected slot contents.")
    check_files({str(p): h for p, h in expected.items() if p.parent != build / "_downloads" or "files" in manifest})
    print("[OK] llama.cpp files match", build, flush=True)


def llama_command(repo, build, gguf):
    check_build(build)
    first = qualify(gguf)
    instance = ordinary(repo / "instances/AIW_Q4")
    instance.mkdir(exist_ok=True)
    ordinary(instance / "data").mkdir(exist_ok=True)
    if not ordinary(instance / "instance.yaml").exists():
        write(instance / "instance.yaml", yaml.safe_dump({"machine_guid": str(uuid.uuid4())}).encode(), replace=False)
    profile = {"common": {"model": first, "ctx-size": 8192, "parallel": 1, "reasoning": "off"}}
    ensemble = {"engine": {"bin-dir": str(build), "server-bin": "llama-server.exe",
                           "host": "127.0.0.1", "port": 18041, "models-max": 1},
                "models": [{"alias": "issue41", "profile": "q4"}]}
    for rel, doc in (("profiles/q4.yaml", profile), ("ensembles/q4.yaml", ensemble)):
        target = ordinary(instance / rel)
        data = yaml.safe_dump(doc).encode()
        if target.exists():
            require(target.read_bytes() == data, "Existing test intent differs.")
        else:
            write(target, data, replace=False)
    # Dispatcher #46 binds its legacy API to all interfaces. Only compile the preset.
    subprocess.run(["uv", "run", "--frozen", "python", "src/dispatcher.py", "serve", "--instance",
                    instance.name, "--ensemble", "q4", "--compile-only"], cwd=repo, env=dispatcher_env(), check=True, timeout=300)
    preset = ordinary(instance / "data/q4_models.ini")
    ini = preset.read_text(encoding="utf8")
    require(first in ini, "Preset does not use the reviewed GGUF.")
    require(re.search(r"(?m)^reasoning[ \t]*=[ \t]*off[ \t]*$", ini), "Preset lost reasoning off.")
    return [build / "llama-server.exe", "--models-preset", preset, "--models-max", "1",
            "--host", "127.0.0.1", "--port", "18041"]


def llama(repo, build, gguf):
    command = llama_command(repo, build, gguf)
    print("Starting loopback router on 18041. Ctrl+C to stop.", flush=True)
    subprocess.run(command, cwd=build, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["inspect", "stage", "prepare", "select", "verify", "rollback", "llama"])
    parser.add_argument("--slot", type=Path)
    parser.add_argument("--test", type=Path)
    parser.add_argument("--gguf", type=Path)
    parser.add_argument("--build", type=Path)
    parser.add_argument("--model", choices=["original", "q4"], default="original")
    parser.add_argument("--production", action="store_true")
    parser.add_argument("--review")
    parser.add_argument("--confirm", action="store_true")
    a = parser.parse_args()
    require(os.name == "nt", "Windows only.")
    folder = ordinary(aiw["default_dir"]())
    if a.action != "inspect":
        require(a.confirm and a.slot, "Specify --slot and --confirm for an explicit operation.")
        slot = ordinary(a.slot)
        candidate = ordinary(slot / a.model)
        if a.action == "rollback":
            backup = candidate / ("production" if a.production else "trial")
            with aiw["windows_start_lock"](folder):
                before = read(backup / HOST)
                stopped(folder, before)
                require(digest(folder / HOST) in (digest(backup / "selected.json"), digest(backup / HOST)),
                        "Host edited independently. Inspect private backups.")
                restore(folder, backup)
                host["preflight"](folder)
                print("Original host restored and checked. No services started.")
            return
        if a.action == "verify":
            verify(folder, candidate, a.production)
            return
    config = host["load"](folder)
    services = config["services"]
    dispatcher = services["dispatcher"]
    prod = ordinary(Path(dispatcher["working_directory"]))
    old = ordinary(Path(option(services["strata"]["arguments"], "--config")))
    previous = Path(option(dispatcher["arguments"], "--snapshot"))
    plan = read(previous / "plan.json")
    if a.action == "inspect":
        print("Terminal:", plan["services"]["strata"]["terminal_version"], "model:", read(old)["model_name"])
        print("Production Dispatcher:", prod, "instance:", plan["instance"])
        print("Supervisor record present:", aiw["windows_supervisor_state_path"](folder).exists())
        print("Verifying current approval and test checkout", flush=True)
        integrity(folder)
        if a.test:
            test_root(a.test, prod)
            exists = instance_path(a.test, plan).exists()
            print("Test instance exists:", exists)
            print("Checking test dependencies and offline integrity suite", flush=True)
            subprocess.run(["uv", "run", "--frozen", "python", "scripts/integrity/run.py", "--list"],
                           cwd=a.test, env=dispatcher_env(), check=True, stdout=subprocess.DEVNULL, timeout=300)
            # Compile the original intent with test code only. The production instance is read-only.
            compile_plan(a.test, {**plan, "instance": str(instance_path(prod, plan))},
                         Path(plan["services"]["strata"]["roots"]["data"]), previous, True)
            print("Test Dispatcher recompiled the original snapshot byte-for-byte.")
        if a.build:
            check_build(a.build)
        if a.gguf:
            print("Shared Q4:", qualify(a.gguf))
        print("Inspection passed. No services changed.")
        return
    with aiw["windows_start_lock"](folder):
        stopped(folder, config)
        host["preflight"](folder)
        require(config == host["load"](folder), "Host changed during preflight.")
        if a.action == "stage":
            require(a.test, "Specify the qualified test checkout.")
            test_root(a.test, prod)
            require(not instance_path(a.test, plan).exists(), "Use an empty test worktree.")
            compile_plan(a.test, {**plan, "instance": str(instance_path(prod, plan))},
                         Path(plan["services"]["strata"]["roots"]["data"]), previous, True)
            require(not slot.exists() and not slot.is_relative_to(prod) and
                    not slot.is_relative_to(Path(services["strata"]["working_directory"])),
                    "Choose an unused independent slot.")
            stage(slot, read(old))
        elif a.action == "prepare":
            require(a.test and (a.model != "q4" or a.gguf), "Supply --test and for Q4 also --gguf.")
            require(read(slot / "baseline.json") == read(old), "Original profile changed.")
            prepare(folder, slot, config, a.test, a.model, a.gguf)
        elif a.action == "select":
            select(folder, slot, config, candidate, a.production, a.review)
        else:
            require(a.test and a.build and a.gguf, "Supply --test, --build and --gguf.")
            test_root(a.test, prod)
            llama(a.test, a.build, a.gguf)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError,
            aiw["ConfigError"], host["ConfigurationError"]) as exc:
        sys.exit(f"[FAIL] {exc}")
