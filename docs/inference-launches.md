# Windows Inference

## Daily use in Run and monitor (main menu 1)

- **L** lists the launches in your instance. Choose a number to preview.
  Press **s** in the preview to request a start with the enabled services,
  including the existing gateway and Caddy. Enter backs out. Use **L** again
  after editing a launch, profile, ensemble, engine or the paths in menu 6.
- **1** starts the current selection unchanged. The next normal start uses
  the last successful switch even if you skipped SAVE.
- **S** lets you record the running version after testing your clients.
  Type **SAVE** to replace the recovery choice. This checks readiness and
  saves the current private host and its approval without restarting.
  Pending file edits are excluded. Keep its external dependencies in place.
- **D** restores and starts the saved version after confirmation.

**SWITCH** authorizes the service interruption. **APPROVE** authorizes
the exact launch before startup. **SAVE** records your tested recovery
choice. You can press Enter at SAVE and use **1 → S** later.

## Optional inventory before changing anything

Download only `tools/aiw-inventory.py`. In its folder, under the normal
Windows account with an installed Python 3.11+ and uv, run once while
the usual host is running if possible.

```powershell
uv run --no-project --offline python .\aiw-inventory.py
```

The script writes a timestamped private JSON file beside itself or in the
temporary folder. Review before sending privately. It includes installation
paths, process IDs, port matches and partial errors. Keep it out of Git
and issues. It reads local declarations, snapshot references and selected
files, without executing installed engine code. Only immediate Strata and
server directories in C:\, C:\Services\AI, C:\Services\AI\server and C:\llama-cpp\server are
considered as candidates. Missing observations never prove disuse.
A matching hash only indicates agreement with the local snapshot.
Use **6 → f** to open folders or **6 → d** to check files and processes. Neither switches services.

## Try it on the existing Windows host

Use the existing AIW and Dispatcher checkouts during an operator-approved
maintenance window. Keep the original S08 host, client registry, Caddy,
instance and model files in place. Record both current Git revisions.
Update both checkouts together and run `uv sync --frozen` in Dispatcher
while services are stopped. Use the same Windows account and services
directory. Launch `.\aiw.cmd` from AIW. No second supervisor is needed.

**6 → i** creates the Dispatcher catalog once and opens it in Notepad.
Check the model and build directories. Strata paths come from the original
host snapshot. **6 → e** edits the catalog. No folder selection is required.
The original snapshot, observed listeners and next selection can differ.

**5 Inference → 1** creates the first launch. Type a fresh name
such as `daily_llama_cpp` or `daily_strata` and choose an existing ensemble by number.
Save the new launch reference and close the editor. The preview opens automatically. Use
**s** to start after preview. Confirm SWITCH and APPROVE only after
review. Skip SAVE for an experiment. Test the usual clients through
Caddy. After editing the launch or installation paths, use **1 → L** again.
**r** restarts the already approved version.

**Before returning to the old Git revisions**, use **5 → o** after
a successful switch. This restores the original host declaration, local
approval and Process Compose file, verifies readiness and archives the
selection. They are outside Git. Keep the original YAML and dependencies
unchanged. Stop services, restore both code revisions, sync Dispatcher
and start AIW normally. If a switch failed, check recovery before changing
code. Do not overwrite a changed private host or delete backup files.

## Local acceptance for existing llama.cpp builds

Menu **6 → d** shows missing, new, changed or accepted builds. For a new directory
with no installation receipt, select the launch in **1 → L** and review the path,
file count and server fingerprint. Type **ACCEPT** only if you trust the source.
Enter cancels. AIW saves a private baseline under `accepted-builds` in its
services directory. The build folder stays untouched. This decision persists
even if you cancel a later switch. It records local trust, without certifying
publisher identity or a successful model run.

AIW checks every EXE and DLL, including additions and removals. Keep each
version in its own directory. Select a fresh directory for an update.
An existing installation receipt must pass the normal checks. Invalid
receipts cannot use local acceptance. The separate supervised launch
approval still applies. Maintenance and Strata qualification stay unchanged.

## Other launches

1. Choose a model root and a numbered build in Dispatcher `runtime.local.yaml`.
   Optionally select a named `build` in the launch. Without the catalog,
   AIW_LLAMA_BIN and LLAMA_MODEL_ROOT remain available. Strata can select a named
   `installation`. A different engine or Terminal requires maintenance review.
   The native run config selects the engine executable.
2. Choose **5 → 2**, then the launch number. Use **t** for technical details. Copy or edit the referenced YAML
   in Dispatcher. Refresh to discover new models. **a** shows native help.
   Check configured values separately from the observed supervisor.
3. Include all existing public aliases. AIW filters extra roles in memory. The managed
   llama.cpp router must use 127.0.0.1 port 18041 and local files. Its
   process is a child of the authenticated loopback Dispatcher. The Strata
   service stays disabled during this selection. The direct Strata fallback
   is unavailable. Keep Caddy and the client registry unchanged.
4. Confirm SWITCH only after reviewing the pending preview. This interrupts
   all supervised services. AIW checks the installed build, runs the S06
   backup drill, saves the current host, renders the candidate while stopped
   and asks for APPROVE after showing hashes. Cancellation or readiness
   failure restores the previous files and resumes a previously running host.
   Foreign ownership, file drift or failed recovery require manual inspection.
5. SAVE stores a recovery choice for a successful Serve launch.
   Skipping SAVE leaves the running host selected until another switch.
   Start and Restart operate on the installed host. **p** restores the
   previous approved selection. Use **d** to restore the saved default. Bench and Eval run once and return.
   Keep the private launches directory and inference-selection.json together.
   Before unrelated maintenance use **o** to restore the original host. Independent host changes block stale selections.

## Acceptance still required

Record the numbered llama.cpp build, qualified Strata Terminal 0.2.24 and
engine version. During the maintenance window observe Strata, switch to llama.cpp,
check both protected aliases, unauthenticated refusal and per-client policy,
then use Previous and verify the fresh S08 receipt and the same clients.
Verify cancellation and a failed readiness recovery on disposable inputs.
The offline tests substitute the supervisor, approval and readiness calls.
They prove file restoration and selection logic only. No live test has been
performed for this change.

AIW keeps the reviewed instance YAML in private candidate directories.
Admission and restart recheck the original instance identity, reviewed
inputs and installed binaries. The live metrics database stays in the
original instance. Editing the working launch does not edit a saved
candidate. External run configs, binaries, model weights and shared
defaults remain references. Keep those inputs available for rollback.
A saved default includes the host declaration and approval. Restore it
explicitly with **d** even after several temporary selections.
