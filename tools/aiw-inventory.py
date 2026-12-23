"""Standalone, offline Windows inventory. Only the private JSON report is written."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


def local(value):
    if not isinstance(value, str) or not value or value.startswith(("//", "\\\\")):
        raise ValueError("Expected local path")
    path = Path(value)
    if not path.is_absolute() or ".." in path.parts or ":" in value[2:]:
        raise ValueError("Expected absolute path")
    if os.name == "nt":
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(path.anchor) != 3:
            raise ValueError("Expected fixed disk")
    for part in (*reversed(path.parents), path):
        if part.is_symlink() or getattr(part, "is_junction", lambda: False)():
            raise ValueError("Indirect path")
    return path


def read(path):
    with local(str(path)).open("rb") as source:
        data = source.read(4194305)
    if len(data) > 4194304:
        raise ValueError("Oversized configuration")
    return json.loads(data.decode("utf-8-sig"))


def option(args, flag):
    for i, arg in enumerate(args):
        if arg == flag:
            return args[i + 1]
        if arg.startswith(flag + "="):
            return arg[len(flag) + 1:]
    return None


def observed():
    # Do not collect command lines, environment or arbitrary process names.
    script = r"""
$ErrorActionPreference = 'Stop'
$ports = Get-NetTCPConnection -State Listen
$rows = foreach ($p in Get-CimInstance Win32_Process) {
    if ($p.Name -match '^(python(w)?|llama-server|strata[\w.-]*|process-compose|caddy)\.exe$') {
        @{pid=$p.ProcessId; image=$p.ExecutablePath
          ports=@(($ports | Where-Object OwningProcess -eq $p.ProcessId).LocalPort)}
    }
}
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
ConvertTo-Json -InputObject @($rows) -Compress
"""
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    return json.loads(subprocess.check_output(
        [str(shell), "-NoProfile", "-NonInteractive", "-Command", script],
        stderr=subprocess.DEVNULL, timeout=30))


def collect(folder, search, probe=observed, *, details=True):
    result = {"schema": 1, "errors": {}, "configured": {}, "observed": [], "candidates": []}

    def attempt(label, fn):
        try:
            return fn()
        except Exception as exc:
            result["errors"][label] = type(exc).__name__

    def inspect_host(base, key):
        out = result[key] = {}
        services = read(base / "native-host.json")["services"]
        for role in ("dispatcher", "strata"):
            if role not in services:
                continue
            service = services[role]
            info = out[role] = {"enabled": service.get("enabled", True) is True}
            ports = service.get("listen_ports", [])
            info["ports"] = [p for p in ports if type(p) is int and 0 < p <= 65535]
            args = service.get("arguments", [])
            paths = {"directory": service.get("working_directory"), "executable": service.get("executable")}
            for flag in ("snapshot", "aiw-root", "bin-dir", "model-root", "config"):
                paths[flag] = option(args, "--" + flag)
            for var in ("STRATA_RUNTIME_DIR", "STRATA_SETTINGS_FILE", "STRATA_COMPONENTS_DIR"):
                paths[var] = service.get("environment", {}).get(var)
            for field, raw in paths.items():
                if raw:
                    path = attempt(key + "." + role + "." + field, lambda: local(raw))
                    if path:
                        info[field] = str(path)
        gateway = out["dispatcher"]
        if "directory" in gateway:
            runtime = Path(gateway["directory"]) / "runtime.local.yaml"
            gateway["runtime_file_present"] = local(str(runtime)).is_file()
        if "snapshot" not in gateway:
            return
        plan = read(Path(gateway["snapshot"]) / "plan.json")
        native = plan["services"]["strata"]
        refs = out["snapshot_references"] = {}
        for field in ("engine", "data", "model"):
            refs[field] = str(local(native["roots"][field]))
        if re.fullmatch(r"[0-9.]{1,32}", native.get("terminal_version", "")):
            out["planned_terminal_version"] = native["terminal_version"]
        terminal = Path(refs["engine"])
        if not details:
            return
        expected = native["native_inputs"]
        config = local(expected["native_config"]["path"])
        refs["config"] = str(config)
        checks = out["matches_snapshot"] = {}
        declared = out.get("strata", {})
        for field, expected_path in (("directory", terminal), ("config", config)):
            if field in declared:
                checks["host_" + field] = Path(declared[field]) == expected_path

        def matches(path, digest):
            checksum = hashlib.sha256()
            with local(str(path)).open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    checksum.update(block)
            return checksum.hexdigest() == digest

        for field, path, digest in [
            ("config", config, expected["native_config"]["sha256"]),
            ("server", terminal / "serve/server.py", expected["server_sha256"]),
            ("version_source", terminal / "strata_cli/__init__.py", expected["version_source_sha256"]),
        ]:
            checks[field] = attempt(key + "." + field, lambda: matches(path, digest))
        if checks["config"]:
            doc = read(config)
            exe = local(str(terminal / doc.get("cwd", ".") / doc["exe"]))
            refs["engine_executable"] = str(exe)
            checks["engine"] = attempt(key + ".engine", lambda: matches(exe, expected["engine_sha256"]))

    def selection():
        state = read(folder / "inference-selection.json")
        if state.get("base"):
            inspect_host(local(state["base"]), "original")

    def candidates(root):
        for item in root.iterdir():
            if not item.name.lower().startswith(("strata", "server_")):
                continue
            directory = attempt("candidate_" + str(len(result["candidates"])), lambda: local(str(item)))
            if not directory:
                continue
            if not directory.is_dir():
                continue
            row = {"directory": str(directory)}
            result["candidates"].append(row)
            if item.name.lower().startswith("server_"):
                row["receipt_present"] = local(str(directory / "installation.json")).is_file()
                row["server_present"] = local(str(directory / "llama-server.exe")).is_file()
                continue
            for source in (directory, directory / "Terminal", directory / "Strata-Terminal"):
                metadata = local(str(source / "strata_cli/__init__.py"))
                if metadata.is_file():
                    with metadata.open("rb") as stream:
                        version = re.search(rb"""^PRODUCT_VERSION\s*=\s*['"]([0-9.]+)['"]""", stream.read(65536), re.M)
                    if version:
                        row["terminal_version"] = version[1].decode()
                    break

    result["services"] = str(folder)
    attempt("configured", lambda: inspect_host(folder, "configured"))
    if attempt("selection_exists", lambda: local(str(folder / "inference-selection.json")).is_file()):
        attempt("original", selection)
    if not details:
        return result
    for index, root in enumerate(search):
        attempt("search_" + str(index), lambda: candidates(local(str(root))))
    for row in attempt("processes", probe) or []:
        ports = [p for p in row["ports"] if type(p) is int]
        roles = [role for role in ("dispatcher", "strata")
                 if set(ports).intersection(result["configured"].get(role, {}).get("ports", []))]
        if roles or re.match(r"^(strata|llama-server|process-compose|caddy)", Path(row["image"] or "").name, re.I):
            result["observed"].append({"image": row["image"], "pid": row["pid"],
                                       "matching_ports_for": roles})
    return result


def inventory(folder):
    return collect(folder, [Path("C:/"), Path("C:/Services/AI"), Path("C:/llama-cpp/server"), Path("C:/Services/AI/server")])


def private_json(report):
    data = json.dumps(report, ensure_ascii=False, indent=2)
    return re.sub(r'(?i)([a-z]:\\\\users\\\\)[^"\\]+', r'\1<user>', data)


def main():
    try:
        folder = local(os.getenv("AIW_SERVICES_DIR") or str(
            Path(os.environ["LOCALAPPDATA"]) / "AIWorkstation/services"))
        report = inventory(folder)
    except Exception as exc:
        report = {"errors": {"inventory": type(exc).__name__}}
    for directory in (Path(__file__).absolute().parent, Path(tempfile.gettempdir())):
        try:
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            target = directory / f"aiw-inventory-{stamp}.json"
            with target.open("x", encoding="utf-8") as stream:
                stream.write(private_json(report))
            print("Private report:", target)
            return
        except OSError:
            continue
    raise SystemExit("Cannot write report. Move this script to a writable folder.")


if __name__ == "__main__":
    main()
