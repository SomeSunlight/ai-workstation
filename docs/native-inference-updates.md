# Native inference update trial (#87)

Use PowerShell 7.4+ at the reviewed AIW Git checkout. Keep this checkout at
its reviewed path while a trial project refers to it. Keep normal traffic
paused during trials. Have a verified Dispatcher metrics backup, original
approval, private configuration and a recovery window before stopping.
Never publish contents of the private directories. Use a new short, local,
user-private slot outside all installations. Keep it after activation.

## Repeat maintenance after a promoted original-model trial

Use the AIW checkout referenced by the running S08 project. Keep the active
slot, its pinned updater and test checkout. Each maintenance run takes its
rollback baseline from the **currently running** production selection. Never
use the first promotion's rollback files for a later comparison.

| Windows setup | Operation |
| --- | --- |
| 15 | Preview and stage a numbered official llama.cpp build. Keep previous versions. |
| 16 | Inspect the current native host. |
| 17 | Check the signed Strata engine feed. No newer version ends the run before downtime. |
| 18 | Check a staged CUDA build, test one shared Q4 completion on loopback, return to Strata. |

### Temporary laptop client trial

Pause regular traffic. From the reviewed AIW checkout, resume the approved original
if stopped. Keep this console open throughout the trial.

```powershell
uv run --no-project --with PyYAML==6.0.3 python -u .\tools\aiw-maintain.py resume-original
if ($LASTEXITCODE) { throw 'Original host verification failed' }
uv run --no-project --with PyYAML==6.0.3 python -u .\tools\aiw-maintain.py clients --gguf 'C:\Strata-data\models\UD-Q4_K_XL'
```

Review MAINTAIN and APPROVE separately. This skips llama.cpp and railway probes.
The test requests 131072 tokens, one slot, text only and MTP off. Wait for READY.
Use the normal laptop gateway and aliases in fresh Open WebUI and Hermes sessions.
Repeat a previously problematic German task, check verbatim passages and a follow-up
with a read-only tool on disposable data. Finish all requests, then type RETURN on
the host. Enter cancels and invokes cleanup. Wait for verified original recovery.
If interrupted externally, follow the stopped trial recovery instructions below.
Review result.json routes for both clients, aliases, Q4 target and status.
An empty list or missing client leaves the test inconclusive. HTTP success cannot
establish output integrity or usable context length. No promotion is offered.

### Finish a client trial

At the RETURN prompt, finish client traffic, type RETURN once and leave the
console open through the report. No production approval is needed for return.
For the #87 baseline expect a successful exit, `history_preserved: true` and
`verified_production: 0.1.73`. The latter is an engine version. The script
checks the original host fingerprints, supervised listeners and matching
model receipt before recording recovery. The Q4 model and routes in the
report describe the trial. `review-required` leaves quality judgment to the
operator and is expected even if the original was restored successfully.
If recovery failed, retain the private run directory and follow the
interruption procedure below before changing checkouts. Never roll back
the original production engine to exit a client trial.

### Resume the original host and retry Q4 only

If an earlier run stopped before selecting a trial, use the following
commands one at a time. The first verifies a running original or starts
the unchanged, approved production selection after checking ownership and
free ports. It refuses a trial or edited selection. Investigate any listed
PID before proceeding. Never terminate an unidentified process.

```powershell
uv run --no-project --with PyYAML==6.0.3 python -u .\tools\aiw-maintain.py resume-original
uv run --no-project --with PyYAML==6.0.3 python -u .\tools\aiw-maintain.py q4 --build $Build --gguf $GGUF
```

After either supervised shutdown, the tool allows up to 120 seconds
for native workers to exit even if the service ports are already free.
A persistent blocker prevents the next selection. The report distinguishes
an incomplete trial from successful production recovery.

The second command skips the original benchmark, runs one railway prompt
per Q4 backend by default and returns to the original. Use --count for
additional repetitions. The compiled llama.cpp preset requests reasoning
off. The runner stops on its first failed llama.cpp check. AIW asks the
owned router to unload the model, terminates its isolated job and allows
up to 120 seconds for remaining workers and listeners to exit. Empty,
reasoning-bearing or truncated replies fail qualification. A failed
llama.cpp probe can still be followed by a separate Strata test after
the host is verified idle. Inspect both results and the return status.

### Full comparison

For the three-way comparison, start with production running. Pause other
traffic, including agents. Use the existing build and directory containing
all four shards. The run prints its private working directory and progress.

```powershell
uv run --no-project --with PyYAML==6.0.3 python .\tools\aiw-maintain.py compare --build $Build --gguf $GGUF
```

For simultaneous console and timestamped file output, run this alternative
from the same directory. Keep the terminal interactive. Prompts appear on
their own lines. A typo repeats the prompt. Blank input or closed input
cancels the operation. Keep logs private.

```powershell
$Log = Join-Path $env:LOCALAPPDATA ("aiw-maintenance-{0:yyyyMMdd-HHmmss}.log" -f (Get-Date))
Write-Host "Log file: $Log"
uv run --no-project --with PyYAML==6.0.3 python -u .\tools\aiw-maintain.py compare --build $Build --gguf $GGUF 2>&1 |
    ForEach-Object {
        $line = "{0:yyyy-MM-dd HH:mm:ss.fff} | {1}" -f (Get-Date), $_
        Write-Host $line
        Add-Content -LiteralPath $Log -Value $line -Encoding utf8
    }
```

1. Check ownership, receipt, signed component file hashes and current intent.
   Clone the pinned test code locally, compile against production read-only
   and run S06 online backup with a restore drill. Review the paths.
2. Type **MAINTAIN** to authorize probes, downtime, temporary selection
   and automatic return. Comparison measures the original first, then
   llama.cpp Q4 in a dedicated Windows job, then Strata Q4 on the test
   Dispatcher. The legacy compiler emits a preset. No public legacy API runs.
3. The progress timer pauses for input. Services remain stopped while you
   review the launch chain. Type **APPROVE** only for the expected
   paths and hashes. Enter cancels and requests return to the previous host.
   The comparison cannot promote Q4. Allow the terminal to finish recovery.
4. Check **verified_production** in the printed result.json and compare it
   with **baseline**. Require **history_preserved** as well. The tool compares
   prior request IDs and their client, role, target, policy and status fields,
   allowing new rows. A missing verification needs local inspection. Each
   backend gets ten railway requests by default (override with --count 1
   for a smoke test). Two identical inputs precede eight variations.
   Temperature zero and seed 42 are requested, reasoning disabled on both engines.
   Effective settings are unverified. Compare counts, first-pair equality,
   words, elapsed time and reported usage. A completed probe can include
   script alerts. Prose still needs factual review. Keep raw
   responses, router.log and metrics.json private.

Option 17 uses the pinned vendor check in a new private directory. Review
the signed package and space requirements. MAINTAIN permits staging and the
vendor's full-model smoke. The tested server remains at Terminal 0.2.24.
At **TESTED**, exercise the client checks below while the trial runs.
The tool restores the old selection before asking **PRODUCTION**. Review
the production launch separately before APPROVE. Failed checks attempt
recovery only under verified ownership with unchanged private files.
After success, repeat the client checks in production. Merge is separate.

After power loss or hard interruption, inspect status and the printed
run directory. Stop only the AIW-owned supervisor. If a trial selection
was made, use the rollback commands below with the **new run's** slot
subdirectory and model q4 (clients, q4 or compare) or original (update). Use --production
only for a production selection from that same run. If still on the
unchanged baseline, check and start it directly. Resolve independent edits
or foreign processes before continuing. Keep all previous slots referenced
by host approvals. After merge, switch the same AIW checkout to the
reviewed main revision during a stopped window, retaining its absolute path.

## First installation and manual recovery

### Inspect without stopping

Set the following variables once. The test repo must be a clean, separate
checkout of the commit in config/versions.json (Dispatcher PR #46).
Inspection may synchronize its locked uv environment. It never starts a
model. Point GGUF at the folder containing the four files directly.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$TestRepo = Read-Host 'Absolute test Dispatcher path'
$GGUF = Read-Host 'Absolute UD-Q4_K_XL shard directory'
$Slot = Read-Host 'New private candidate directory'
function Invoke-InferenceUpdate {
    uv run --no-project --with PyYAML==6.0.3 python .\tools\aiw-inference.py @args
}
Invoke-InferenceUpdate inspect --test $TestRepo --gguf $GGUF
```

With an existing numbered CUDA slot, add `--build $Build` to inspect. This checks the local installation receipt and payload without launching the server. For Dispatcher #46 installations keep both ZIPs under `_downloads`. Their stored digests and decompressed entries are checked locally. Nested uv calls use the Dispatcher project environment.

An existing same-name instance in the test repo must stay intact. In that
case use a fresh detached worktree and inspect it again.

```powershell
$Fresh = Read-Host 'Unused absolute test worktree path'
git -C $TestRepo worktree add --detach $Fresh 1416f14d814adad890a3c1903ed17689f6ab7585
$TestRepo = $Fresh
Invoke-InferenceUpdate inspect --test $TestRepo
```

## Signed engine and original model

**Wait for explicit permission for downtime.** Stop manual engines through
their owners. Resolve any busy port or stale ownership record before continuing.
Use the actual reviewed checkout's Services.ps1 for the entire trial.

```powershell
function Invoke-TrialHost { & .\bootstrap\windows\Services.ps1 @args }
Invoke-TrialHost status
Invoke-TrialHost down
Invoke-TrialHost ports
Invoke-InferenceUpdate stage --slot $Slot --test $TestRepo --confirm
$Model = 'original'
Invoke-InferenceUpdate prepare --slot $Slot --test $TestRepo --model $Model --confirm
```

Stage fetches the pinned v0.2.29 source and binary Python dependencies,
uses upstream signed component installation and requires the original model
to answer a vendor test token. The temporary test loads weights. An engine
version probe alone fails this gate. Review engine.json, the new config,
snapshot/plan.json and review.json, including engine version, executable,
hashes and aliases. A failed stage stays private for diagnosis. Retry with
a new slot. The existing Terminal 0.2.24 server remains the S08 entrypoint.

## Trial selection and acceptance

**Obtain explicit selection approval.** Use the displayed digest. Selection
replaces the stopped AIW host configuration and renders the project. It
preserves the original files under the model's trial directory. It does
not approve the new launch. The test Dispatcher receives the original
declarative inputs and GUID in its own instance with a separate database.
Existing client registrations, DPAPI paths, Caddy and WebUI data paths remain
in effect. A trial uses the normal service ports and can receive real traffic.

```powershell
$Review = Read-Host 'Reviewed SHA-256'
Invoke-InferenceUpdate select --slot $Slot --model $Model --review $Review --confirm
Invoke-TrialHost host integrity-review
```

After checking all paths and hashes, approve explicitly.

```powershell
Invoke-TrialHost host integrity-approve
Invoke-TrialHost check
Invoke-TrialHost up
Invoke-TrialHost status
Invoke-InferenceUpdate verify --slot $Slot --model $Model --confirm
```

Check the actual model, engine version, context and slots. Verify a real
request from each registered client, Caddy 401 without credentials and
200 with a valid client, both role policies and the expected client IDs in
the test metrics database. Verify the existing WebUI account and history.
Health probes and an S08 receipt alone cannot prove these observations.

## Roll back after each trial or failed start

Stop any owned services if started. A render or review exception restores
the three files automatically. For interruption, failed approval or failed
health use the following while stopped. The rollback checks saved hashes
and restores the original host JSON, approval and rendered project. No
instance, model or history is removed. If private files were independently
edited, inspect them before restoring. Recheck the old services after startup.

```powershell
Invoke-TrialHost down
Invoke-InferenceUpdate rollback --slot $Slot --model $Model --confirm
Invoke-TrialHost check
```

Restart with `Invoke-TrialHost up` and check status, original model and
clients for the rollback rehearsal. Stop again before the next trial.

## Q4 and llama.cpp

While stopped, use the same slot and the original host configuration.
The setup uses the four pinned GGUF shards in place, with an independent
pack and text-only 8192-token profile, one slot and MTP off. Upstream may
write verification marks beside the GGUF. No model files are removed by AIW.

```powershell
$Model = 'q4'
Invoke-InferenceUpdate prepare --slot $Slot --test $TestRepo --model $Model --gguf $GGUF --confirm
```

Repeat trial selection, acceptance and rollback with the new digest. For
llama.cpp use setup option 15 or the documented Windows installer. Use an
already staged slot when available. With both services stopped, test the
same shard through the PR #46 legacy ensemble compiler and loopback router.
The legacy Dispatcher HTTP server binds all interfaces, so only its
compile-only mode is used. LaunchPlan v1 is Strata-only in this revision.

```powershell
$Build = Read-Host 'Numbered llama.cpp slot containing installation.json'
Invoke-InferenceUpdate llama --slot $Slot --test $TestRepo --gguf $GGUF --build $Build --confirm
```

From a second terminal at the test repo, run
`uv run --frozen python scripts/integrity/run.py upstream --quick`.
Confirm a real completion from issue41 on port 18041. Stop the foreground
router with Ctrl+C and verify free ports. Loading a preset alone does not
prove that the CUDA build supports these weights.

## Production is a separate decision

Only after the chosen trial, client evidence, rollback and explicit owner
approval, repeat select and verify with **--production** and the same
review digest. Use the same integrity review, approval and startup sequence.
The production compiler must reproduce the identical snapshot. Q4 adds
two new private aiw-q4.yaml intent files to the production instance, never
overwriting differing declarations. Rollback with **--production** restores
the previous selection and retains those inactive files. Verify the original
machine GUID, prior metrics and new client rows in the production database.
Keep both checkouts and candidate files until recovery has been proven.
Merge approval is independent.
