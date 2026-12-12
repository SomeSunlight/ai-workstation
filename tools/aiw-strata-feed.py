"""Run only under the isolated, pinned upstream Python environment."""
import json
from pathlib import Path
import sys

slot = Path.cwd()
checking = sys.argv[1:2] == ["--check"]
origin = Path(sys.argv[2]) if checking else slot
sys.path.insert(0, str(origin / "source/terminal"))
from strata_control import engine_component as ec, engine_update, feed, updater


def progress(event):
    if event.get("message"):
        print(event["message"], flush=True)


ctx = engine_update.build_context(slot / "components", emit=progress)
ctx.run_config = str(slot / "baseline.json")
ctx.allow_no_model_smoke = False
ctx.state_base = slot / "state"
if checking:
    current = json.loads((origin / "engine.json").read_bytes())
    report = updater.check(ctx, want_engine=True)
    offered = report["engine"]["offered"]
    if (not offered or not report["feed"]["key_id"] or report["feed"]["trusted_by"] != "built-in keys"
            or report["feed"]["sequence"] < current["feed"]["sequence"]):
        sys.exit("No compatible current signed offer.")
    with (slot / "offer.json").open("x", encoding="utf8") as out:
        json.dump(dict(package=offered, feed=report["feed"],
                       newer=feed.version_key(offered["version"]) > feed.version_key(current["version"])), out)
    sys.exit(0)
result = updater.run_update(ctx, control=False, want_engine=True)
if result["exit_code"] or not result["feed"]["key_id"]:
    sys.exit("Signed Strata engine update failed.")
step = next(r for r in result["results"] if r["component"] == "engine")
smoke = step.get("test_start", {})
if (smoke.get("mode") != "full" or smoke.get("generation_ready") is not True
        or smoke.get("model") != json.loads(Path(ctx.run_config).read_bytes())["model_name"]):
    sys.exit("Full model smoke missing. Free RAM and retry in a fresh slot.")
component = ec.resolve(ctx.components, full=True)
if component.local or component.shape or ec.verify_signature(component) != "verified":
    sys.exit("Expected a signed standard Strata engine.")
print("Verified engine", component.version, component.exe)
with (slot / "engine.json").open("x", encoding="utf8") as out:
    json.dump(dict(feed=result["feed"], version=component.version, exe=str(component.exe),
                   libs=ec.package_lib_dirs(component.exe.parent),
                   files={str(component.root / name): digest for name, digest, _ in component.files}),
              out, indent=2)
