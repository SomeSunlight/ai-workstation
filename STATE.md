# AI Workstation Current State

## Active work — local runtime and remote inventory

[Dispatcher #49](https://github.com/SomeSunlight/Llama_Dispatcher/issues/49) and [AIW #100](https://github.com/SomeSunlight/ai-workstation/issues/100) continue on `feature/47-inference-launches` in [Dispatcher #48](https://github.com/SomeSunlight/Llama_Dispatcher/pull/48) and [AIW #99](https://github.com/SomeSunlight/ai-workstation/pull/99). Starting review heads were b06f736 and 14381fb. Check PLAN first. Never reset a newer review head to these starting revisions.

The private inventory was received and reconciled. Do not request another report or commit host data.
The observed native engine matched the snapshot. Its executable comes from native JSON.
Terminal, data and model paths can be initialized once in Dispatcher via AIW menu 6.
The owner corrected the llama.cpp example path after the inventory. Its receipt and files
are unverified until checked locally. Only the operator can accept a receipt-free build.
Local acceptance never overrides invalid receipts or changes the Strata maintenance gate.

Menu 6 now guides first setup (i) or editing (e). Explorer shortcuts (f) and diagnostics (d) are optional. No repeat inventory is needed.

Resume with the paired PR checks and operator acceptance on the existing Windows host.
Use menu 6 for paths and menu 5 to create or edit launches. In Run and monitor,
L selects a launch, S saves the tested running version without restarting and D restores it.
Normal startup keeps the current selection. Strata help supports the Terminal Python entry
point and the installed CLI. The optional lookup stays inside the menu on failure. Check existing clients
through Caddy and restore the original host before reverting Git revisions. No host changes,
new local approvals, GPU runs or automatic merges occurred in the development sandbox.

## Dispatcher #47 review candidate

Based on main 173b3e9 including #98. See [Windows Inference](docs/inference-launches.md). Offline review only. See the local runtime work above. Real client checks remain open.

## 2026-12-18 — Native inference updates (#87, PR #90)

The owner chose the existing IQ3_S selection with signed Strata engine 0.1.73
and Terminal 0.2.24. Q4 showed no clear quality gain. The owner observed
memory pressure and sluggish scrolling. No measured attribution to GPU or
host memory is available. No change to sampling defaults or client aliases.

The laptop Open WebUI trial requested 131072 tokens, text only, MTP off,
one slot. A German answer switched languages. Native Strata chat also showed
this symptom. One temperature-zero response contained no Han characters
but retained a factor-of-ten error. See [observations and limits](https://github.com/SomeSunlight/Llama_Dispatcher/issues/41#issuecomment-7824913083).
No Q4 Hermes test after the WSL rebuild. No claim of full context utilization.
The owner deferred further experiments and [interactive Dispatcher design](https://github.com/SomeSunlight/Llama_Dispatcher/issues/47).

The final client window is temporary. Finish with RETURN and check the
[recovery report](docs/native-inference-updates.md#finish-a-client-trial).
The final return and routes await local confirmation. Earlier verified
returns are separate evidence. Keep the AIW checkout path and referenced
private slots. A Git merge alone does not switch models or update a host.

### Earlier qualification

The owner ran the comparison at 25cafcf. All ten original IQ3_S responses
completed. The b13171 Q4 router returned reasoning only and hit the 4096
token cap ten times. A busy host check blocked both Strata Q4 preparation
and restart before any new selection. The log does not identify the PID.
On 2026-12-16 resume-original succeeded. In the following Q4 retry at
e1a281a the supervisor released its ports while the Strata worker was
still exiting. The immediate check aborted before either probe. Recovery
verified all four services, the original 0.1.73 selection and 523 prior
request rows. Both supervised stop paths now wait for worker exit.
The 2026-12-16 retry at 733593c completed one railway prompt per Q4
backend. Both returned visible prose with no reasoning field content or
script alerts. llama.cpp b13171 returned 2777 completion tokens in 179.906 s
and Strata 0.1.73 returned 2978 in 60.547 s. These are request timings,
including any lazy loading, with no factual or spelling score. The trial
used 8192 context, text only and no MTP. The original production model,
four services and all 523 prior request rows were verified after return.
The approval timer continued printing during input. Progress now ends
before interactive consent while the startup lock remains held.
The underlying language integrity investigation remains Dispatcher #41.

The [operator checkpoint](https://github.com/SomeSunlight/ai-workstation/pull/90#issuecomment-7641131860)
records the original-model trial, client checks, previous selection restore
and production move to signed engine 0.1.73. The owner confirmed a Hermes reply.
Keep this promoted IQ3_S host as the recovery baseline. Guided maintenance
starts from its current receipt and uses a fresh test clone. Existing CUDA
b13171 and shared shards are qualified for the short trial. Review the
actual answers and long-context suitability before any further cutover.

The pinned test Dispatcher was 1416f14 (PR #46). Keep the production checkout
independent. The isolated v0.2.29 updater does not replace Terminal 0.2.24.

## Accepted AIW-Linux backup and recovery (#93)

The owner squash-merged [PR #95](https://github.com/SomeSunlight/ai-workstation/pull/95)
as `c39b9a39e8a0963d8275200ec30bae90614fbd0c`. The owner created a live
backup of the stopped distribution and verified its integrity. See the
[Windows guide](docs/aiw-linux-backup.md) for storage and recovery steps.

A live restore and boot remain untested. The current tool refuses an existing
AIW-Linux registration. [Issue #97](https://github.com/SomeSunlight/ai-workstation/issues/97)
tracks same-PC rehearsal with mandatory mutual exclusion and a read-only
menu. Configuration export (#96) and repository separation (#94) remain separate.

## Accepted AIW-Linux bootstrap (#91)

The owner squash-merged [PR #92](https://github.com/SomeSunlight/ai-workstation/pull/92)
as `f5b5819bfd74ed3791a0c3e25e06b8ec305e129d` after successful workstation use.
The [Windows bootstrap](docs/aiw-linux-greenfield.md) installs the dedicated
AIW-Linux WSL2 distribution and a single desktop launcher. The installer
checks the greenfield identity and the exact Linux revision in
[config/linux-project.json](config/linux-project.json). The accepted pin
remains `ae9bf8b8d9dc80c70e0d2004ba7d7a76e7a66caa`. Linux PR #21 landed
at a different revision. Changing the pin requires separate review.

## Historical #64 operator UX branch (2026-11-12)

PR #60 has been squash-merged to `main`; #64 is being implemented in independent
reviewable slices. First branch `feat/64-sandbox-operator-ux` now adds a **single operator cockpit**
with projects, sessions and environments together, a recommended fresh-session
path, contextual revision actions, and explicit no-changes session cleanup.
Legacy direct Goose remains accessible under a clearly advanced label.
The existing sandbox isolation/approval engine is retained. No service start/stop or private Goose
volume migration was performed by the author; the existing Goose/Windows services
remain entirely under operator control. Git-based batch project merge is a distinct
follow-up, not silently substituted for the current explicit selected-path apply.

**Earlier CI verified:** [Validate #43172594030](https://github.com/SomeSunlight/ai-workstation/actions/runs/43172594030)
passed Linux/ContextCanon, Windows and disposable real Docker for the earlier
menu. The revised integrated cockpit passed Linux/ContextCanon, Windows and real Docker
[Validate #43253533626](https://github.com/SomeSunlight/ai-workstation/actions/runs/43253533626);
the owner's real WSL acceptance is still pending; a real Windows
crash/restart durability test is expressly **unchecked** until a naturally occurring
incident supplies evidence. See `PLAN.md` and #64.

---

## WSL operator acceptance — #59 PR 1 (historical pre-merge checkpoint; #60 now merged)

The opt-in Goose adapter on branch `feat/59-sandbox-lifecycle-pr1` passed the **owner's actual WSL functional trial**: backed-up Goose migration, pinned standard sandbox, existing `aiw` launcher resolving the checked-out branch, working selected Dispatcher model, isolated project file edits and explicit review/apply. A named `python-tools` image derived from private `uv tool` installs was upgraded from r1 to r2 (`black==25.1.0`) then rolled back to r1. Existing live services were not changed by the PR author; PR #60 has since been squash-merged. Earlier pinned ContextCanon generation/check (nine OK) and Ubuntu/Windows/real-Docker CI are documented in PR #60. Closing fixes for Dockerfile lint, Goose read-only version probe and confirmation messaging passed final CI before #60 merged.

Operator UX follow-up [#64](https://github.com/SomeSunlight/ai-workstation/issues/64) covers human-editable session titles, menu selections and environment revision management, plus Git-backed batch review/conflict-aware project merge. These remain outside PR #60. Full history/extension continuity and post-reboot durability are not comprehensively verified. Ordinary Docker bridge networking and agent-accessible provider credentials are **not** PR 2's adversarial security boundary.

---


## Accepted PR #42 baseline (2026-11-03)

[AI Workstation PR #42](https://github.com/SomeSunlight/ai-workstation/pull/42)
was owner-tested ("tested successfully") and merged into `main` on
2026-11-03 as `49e8d67246763b83502f58fb4f6628e0801c76fb`
(final PR head `a02eb558d333a1695ecdfdec64ae31b76daedadf`).
It carries the accepted post-#37 PLAN/STATE/README/CHANGELOG checkpoint,
two concise project-specific rules in authored `CONTEXT.src.md`, and
compiler-generated root and child Official Context packages
(compiler metadata `0.8.0`). Those rules require general-purpose,
English-language behavior and a compact, self-explaining operator UX.
It also accepts the bounded Windows installer staging retry/fresh-root
fix (#43), with owner testing and successful Ubuntu/Windows CI
[run #41637116958](https://github.com/SomeSunlight/ai-workstation/actions/runs/41637116958).

Independent post-merge verification under issue #40 used the matching
ContextCanon **CLI 0.10.0** (internal compiler **0.8.0**, SHA
`786c50957c4c06f9209ebacfa021609b592c0b07`). In Linux
[workflow #41641727621](https://github.com/SomeSunlight/ai-workstation/actions/runs/41641727621),
`contextcanon build --all .` made **no changes** across all nine Nodes;
`contextcanon check --all .` reported **nine OK** and all eight
Parent/Child relationships current. The first attempted check with an older
CLI 0.8.0/internal compiler 0.6.0 falsely reported nine-node drift.
That incompatible generated candidate was rejected and removed from the
current review tree; inherited Development Workflow rules are intact.
The correctly pinned, read-only CI gate and post-merge context closure
were accepted in [PR #44](https://github.com/SomeSunlight/ai-workstation/pull/44),
squash-merged into `main` on 2026-11-03 as
`0a54b6c9393b8f4b06c7deb20b473ad305af81e1`; [issue #40](https://github.com/SomeSunlight/ai-workstation/issues/40)
is closed. Neither #42 nor #44 migrated live Caddy/Dispatcher/Strata
or container services.

**Active priority: [issue #41](https://github.com/SomeSunlight/ai-workstation/issues/41).**
Native Windows host AI Workstation must eventually manage the existing
Caddy + S02 Dispatcher + native Strata **and existing native-host Open WebUI**
using one approved Process Compose supervisor and a reversible replacement
of the private PowerShell starter. Keep the native-host Open WebUI instance and give it its **own**
S02 application credential; laptop/WSL Goose and Open WebUI keep their
separate Docker Compose setup and **different** S02 credentials. Protected
home-network Caddy access and the legacy shared key must remain intact
until an owner-approved staged cutover. A review-stage operator runbook
is proposed in [docs/gateway-client-migration.md](docs/gateway-client-migration.md).

**Current #41 draft implementation:** [PR #45](https://github.com/SomeSunlight/ai-workstation/pull/45)
adds a private Windows host input for Strata/Dispatcher/Caddy plus optional existing native Open WebUI, and a native Process Compose
renderer, DPAPI-only native child launch and authenticated readiness probes,
no-double-owner listening-port preflight, and a task-oriented native
Windows workbench (**Run and monitor**, **Set up**, **Application keys**, **Help**).
First-time setup and native-host inspection/validation are read-only; the
workbench can open the machine-local JSON, apply its edited settings via
automatic Process Compose rendering + dry-run, check occupied ports and
offer to open the live monitor/logs when starting. The
[native-host operations guide](docs/native-host-operations.md) includes
nested, explicit Windows executable/argument rules and safe host tests. The generated
project has an explicit Strata → Dispatcher → Caddy → optional native Open WebUI healthy-start dependency. Existing WebUI data roots and Strata JSON configurations are verified before enabling a live start.
Actual program paths, launch arguments, private credentials and host secrets
must be configured only on the operator's host. CI verified the real pinned
Windows native Process Compose **configuration dry-run with four processes**,
Windows collision/drift/security-gate refusals and existing Linux release
checks. **The production hold remains active**: no live native service has
been adopted or started, no patched supervisor has been qualified, and
Speedy real child-tree stop/reboot tests are not yet complete. After those
gates, the required first real acceptance test must Start/Status/Logs/TUI/Stop
all four configured native services via AIW alone and restore them by AIW Start after reboot;
the existing private PowerShell starter is rollback only.

**Current Dispatcher distinction:** the staging S03 attach-to-Strata trial uses a separate invocation from the previously model-loading native Dispatcher ensemble; do not replace the accepted existing instance prematurely. Local owner-specific paths and a corrected private JSON are not in public Git. The revised workbench has Windows runner regression coverage for guided setup, task navigation and original-key-to-digest actions. The separate native Windows `aiw` shell command remains available, with no WSL impact.

**Speedy native first-client success and quiet readiness (2026-11-06):** Owner verified that AI Workstation starts Strata, attached Dispatcher, Caddy and native Open WebUI together, can inspect logs via the TUI, and records individual client IDs for Goose WSL, WSL Open WebUI and native WebUI in `instances/Speedy_S03_Stage/data/metrics.db`; the normal HTTPS gateway behaves correctly for 401/200. Long-running 5-second `/v1/models` probes were identified as our own AIW readiness checks and created misleading request logs. AIW review branch now offers a private `host quiet-probes` dry-run/apply and original JSON backup, uses local Strata/Dispatcher `/health`, a TLS-only Caddy readiness check with genuine certificate validation (no HTTP request), and retains successful real-client and error logs. Dispatcher [PR #30](https://github.com/SomeSunlight/Llama_Dispatcher/pull/30) includes selective Uvicorn healthy-probe suppression. The owner has not yet tested the new quiet-health settings on Speedy; currently running production stack should remain unchanged until a controlled stop/re-render/start. Owner asks to import the older `Speedy_Win` ensemble 3090 and preserve historical measurements. Public user-owned `SomeSunlight/Llama_Dispatcher_Speedy_Win` repo includes four aliases (sparringpartner, agent, context_king, uncensored) with a stable machine GUID. Draft [PR #32](https://github.com/SomeSunlight/Llama_Dispatcher/pull/32) snapshots that instance and the historical SQLite via backup into the reviewed checkout without copying legacy code or touching the active Stage DB; S04/S06 schema-aware combination and S07 engine-independent LaunchPlan still require accepted review.

**Speedy owner live attempt #1 — failure under too-short Strata readiness (2026-11-05):** After importing three separate S02 client keys and preparing native gateway config, the owner started all four native services through AIW and attached to Process Compose. TUI showed `strata: Failed` after roughly 16 seconds of loading vision encoder/model weights (`readiness check fail - exit status 1`), with all remaining `dispatcher/caddy/open-webui: Skipped`. This is a premature readiness-deadline explanation, **not proof of a corrupt model**; an incorrect health URL/status or true Strata failure remains possible if it fails after the longer wait. Four transient console windows also flashed; old code used a `DETACHED_PROCESS` console-less supervisor. On review branch, renderer now allows ~300s cold start for Strata, preserves per-service rotated local logs, and UI offers saved logs even after failure. Supervisor launcher uses a hidden separate Windows console, expected to avoid child console windows; actual Windows Terminal host verification still required. User's three individual keys are saved in KeePass but **not yet configured inside** Goose and both Open WebUI instances; these are to be connected only after Dispatcher/Caddy S02 gateway passes the live auth check. No automatic WebUI database edits are allowed. Controlled next step: owner-confirmed `aiw down` and free-port check, update/re-render/dry-run, then one supervised restart with logs and per-client verification. Updated official host guide is not yet operator-reviewed.

**First live start requires individual S02 keys (2026-11-04):** Owner requested that Goose in WSL, Open WebUI in WSL and native-host Open WebUI all get *different* credentials before exercising the native four-service manager. The existing Caddy single-token matcher and the S03 starter's auto-generated shared-only registry would otherwise reject or misattribute them. The separate [Dispatcher draft PR #30](https://github.com/SomeSunlight/Llama_Dispatcher/pull/30) retains an existing validated digest-only registry when explicitly configured and provides a strict, reversible, **offline-only** Caddy stage which delegates `/v1/*` authorization to S02 while preserving the independent legacy `/strata/v1/*` gate. The [AIW individual-client guide](docs/gateway-client-migration.md) specifies secure Windows DPAPI generation, protected transfer to WSL/Goose and existing WebUI Admin connections, and three distinct SQLite client-id verification. All native services remain operator-controlled and were not started during staging. Follow-up native Workbench UX tuning recorded as issue #46.

**Reviewed Windows supervisor pilot (2026-11-04):** User authorized progressing to the first real Speedy start while retaining reversible process ownership. The official Process Compose v1.124.0 build is still gated; the latest release does not remove the Go 1.27.0 security-build concern. In an isolated Windows CI run [#41833439667](https://github.com/SomeSunlight/ai-workstation/actions/runs/41833439667), pinned upstream source `f471d83a5dfa4779d589d0a73182b6d6e22736b2` compiled with **Go 1.27.3**; its SHA-256 is `7b966884a41987173ab6d342947376b799ea633492122f624f18f5328475b701`, repeated across independent CI builds. A real nested Windows Process Compose → parent PowerShell → child TCP listener test passed full `down` parent/child termination and port release. An **explicit, checksum-pinned pilot installation** was added to the Windows setup UI, separate from the official binary, with private opt-in and fail-closed checks of exact installed bytes. The general production hold remains true; only AIW-generated native-host projects can qualify for this Windows-only pilot. The Windows pilot install/smoke/rejection CI and the first **real-host** lifecycle/reboot test remain separate acceptance gates. The private legacy PowerShell launcher and its configs are untouched; no live service changed during CI.

Additional native-host Goose/Hermes Docker containers [#39](https://github.com/SomeSunlight/ai-workstation/issues/39)
are deferred: not needed for this deployment. The Process Compose production
hold is unchanged and still active.

## Accepted repository baseline

PR #2 was squash-merged to `main` as `db65575c415f18a8c81db6e1bfcb32a50a56fb32`. Issue #1 is complete.

This baseline contains nine authored ContextCanon Nodes: the root plus eight nested Nodes. Canonical Node names use explicit `ctx:node name` metadata.

PR #6 was squash-merged to `main` as `76ebf7675188d3159bc6e1cea4146fdf0ee8dcb9`. It establishes the accepted host-local inference **infrastructure checkpoint**. Llama Dispatcher PR #6 subsequently added explicit effective llama.cpp runtime provenance and was squash-merged as `84efaa41684ff11a0fcb7266edf5cbf35efb7bad`; AI Workstation now pins that accepted Dispatcher checkpoint.

The earlier accepted PR #20 checkpoint is `f72973e764560a4102b7291495fa0fb93effe434`. PR #13 (`1505a8dcce7b5bc94489913b20a5371ba7357d9a`) accepts deleted-review-branch update recovery. PR #18 (`420fe61d2cd98d7e438169ea629cb1581b6d676d`) accepts current Intel NEO provisioning after the real ThinkPad setup/idempotence test. PR #20 removes the legacy repository permission normalizer; tracked executable modes remain Git-owned.

PR #22 remains an accepted baseline, squash-merged as `e4f6ee86e746241ea6630bb759b971b7e47012b7` on 2026-10-07 after the owner reported installation testing complete and approved merging. Exact review head `f4c5ca304a2ccaf98934befa1f8662a7f0c3071a` passed Validate run `37532821370` and the repeated release check. Goose/Open WebUI application updates are menu-accessible and select stable image versions independently from workstation updates. Open WebUI updates include a stopped-volume backup.

PR #24 (merged as `9bd87860571b972cf33a41a49e213a55ee22dfae`) removed forced OpenRouter injection for Goose in favor of native provider/model configuration and protected Goose-only environment settings.

PR #28 was owner-tested successfully on Windows/WSL and squash-merged on 2026-10-09 as `f0a8b553d22b903c3431fa36aea433e7f5654dbc`. It accepts recovery-first onboarding, dual Linux launcher names, and an opt-in YAML-backed menu command preview.

**Accepted host-platform checkpoint:** PR #36 was owner-accepted and squash-merged on 2026-11-01 as `13eb053becde1a66de9d275e25cbe1fb716062ab`. It adds the WSL/native-Ubuntu 24.04 host-mode first slice and shared Linux host preflight without a full real native-host acceptance. The previous accepted Windows/WSL launcher checkpoint was PR #32 (`b33949ccd72352a26c305d46f60b643d6a60adad`, 2026-10-14). The normal supported production path remains Windows 11 + WSL2; native Ubuntu 24.04 remains experimental until a real dedicated systemd host test.

## Accepted native-services and client-identity checkpoint (2026-11-03)

[AI Workstation PR #37](https://github.com/SomeSunlight/ai-workstation/pull/37)
was **owner-tested and squash-merged** into `main` on 2026-11-03 as
`da108899518d261a960edae9ff8867a6e57bb459`.
The owner exercised the native Windows Process Compose CLI lifecycle:
private initialization, pinned checksum-verified binary install,
configuration validation, named client/DPAPI key registration,
harmless `aiw-smoke` **start → status → logs → TUI → stop**, all
successful. Independent Ubuntu/Windows CI also exercised real native
Process Compose `up/status/logs/down` and double-start/unknown-stop
refusal. This is acceptance of **the first safe operator tooling slice**,
not acceptance of real production process ownership.

**Architectural responsibilities:** AI Workstation installs/configures
software and offers platform entrypoints; Process Compose owns only
native host processes (Windows binary on Windows, Linux binary inside
WSL or on native Linux); Docker Compose independently owns agent and
container lifecycles. Client IDs and credentials are operator-selected,
host-local; generated `clients.json` holds only S02 token hashes.
Native Windows Process Compose requires AIW's headless OS launcher
because upstream v1.124.0 has **no `--detached`** on Windows.
Native Linux full installation remains **experimental** until #33 real
host acceptance; CLI compatibility tests do not imply full host support.

**Production hold:** official Process Compose v1.124.0 Linux AMD64 build
reports Go 1.27.0, before the Go 1.27.2 `html/template` fixes.
This alone does not prove exploitable Process Compose code paths.
AIW's explicit launch guard remains
`production_adoption_blocked: true`; native *production* service
takeover must wait for a verified patched build and separate review.

**Not yet adopted:** the existing native Caddy, Strata, Dispatcher
and Open WebUI host services remain controlled by their current owner
setup. AI Workstation does **not yet** install or manage the live Caddy
gateway. The legacy shared `home-gateway` bearer still exists until
the owner-approved S02/Caddy trust boundary change; generating new
per-client secrets does **not** activate them in the running services.
Next gateway work is tracked in
[#41](https://github.com/SomeSunlight/ai-workstation/issues/41)
(alongside #34); the independent Docker agent Workbench is
[#39](https://github.com/SomeSunlight/ai-workstation/issues/39).
Multiple explicit Goose mounts remain [#38](https://github.com/SomeSunlight/ai-workstation/issues/38).
No manual Caddy cutover or secret redistribution is implied by this merge.

## Accepted local-inference infrastructure

Local inference is optional. When enabled, `llama.cpp` and Llama Dispatcher run directly on the WSL/Linux host rather than in containers; remote-only AI Workstations remain valid.

AI Workstation now owns reproducible llama.cpp source/build slots, exact build provenance and selection, the generic pinned Dispatcher checkout, machine-local model/instance/ensemble selection, and managed systemd lifecycle. Dispatcher instances under `instances/<name>` remain user-owned independent Git repositories and keep their runtime databases/generated router state local.

The real ThinkPad acceptance run completed the managed path end-to-end:

`AI Workstation service → Dispatcher → llama.cpp router → child llama-server → real model response`.

This checkpoint accepts the infrastructure, **not a final GPU backend or placement decision**. Current backend evidence is:

- Intel SYCL/Level Zero under WSL is now functionally stable with the current Intel guest runtime generation: NEO 26.31 plus oneAPI 2025.3.3 runs the Meteor Lake iGPU at full model offload.
- The decisive fix was the guest-runtime migration from the old 24.39 generation to 26.31; updating only the Windows host driver improved the OpenCL control path but did not remove the earlier Level Zero allocation failure.
- Both the pinned llama.cpp baseline and v0.4.1 completed real Level Zero inference. On the Gemma 4 26B-A4B MoE profile, a representative v0.4.1 run reached about 3.79 tok/s generation; performance remains modest but backend stability is no longer the blocking question.
- The earlier multi-minute first-request observation was not representative of the later 26B-A4B experience; subsequent first responses can arrive quickly.
- SYCL through OpenCL remains a diagnostic control rather than the preferred architecture.
- WSL hardware Vulkan is now proven through a side-by-side user-local Mesa 26.2.3 DZN build. DZN exposes the Intel Arc Pro iGPU explicitly under WSL and real llama.cpp inference runs through it.
- DZN is not accepted as the normal laptop backend yet. Gemma 4 26B-A4B with Flash Attention produces repeated `<unused49>` corruption on both tested llama.cpp revisions; the FA-off/F16-V workaround is correct but memory-prohibitive.
- Qwen 3.6 35B-A3B produces coherent output through DZN + Flash Attention, proving the backend is not generically broken, but current throughput is unexpectedly low and memory pressure is high.
- Large GGUF loading from `/mnt/c` failed on the DZN path with `read error: Bad address`; moving the same model to the native WSL filesystem fixed loading and made model startup visibly faster. SYCL loading also benefited from native WSL model storage.

Issue #8 is complete as a successful but performance-limited SYCL/Level Zero acceptance result. Issue #9 is complete as a successful hardware-Vulkan enablement experiment with a negative backend-selection result for now. Issue #14 provisioning is implemented and accepted through PR #18.

## Accepted ContextCanon maintenance state

The root `ai-workstation` Node uses Development Workflow `0.3.0-draft`. The Source update was reviewed and accepted with ContextCanon 0.7.3, then all eight semantic Parent/Child relationships were reviewed and propagated top-down.

The resulting Context was rebuilt, and the project owner verified `contextcanon check --all .` as `ok` for the root and all eight Child Nodes. Repeating the completed maintenance flow is idempotent.

`contextcanon.yaml` is the visible project-level Source discovery configuration; accepted Source and Parent package identities remain pinned locally in the consuming Nodes.

## Scope of this State file

This file records accepted checkpoints only. Broader operational state for Goose, Open WebUI, provider recovery and still-unresolved backend/placement decisions remains in `PLAN.md` or the linked Issues until separately reviewed and accepted.

## Native Linux status (not yet accepted)

Issue [#33](https://github.com/SomeSunlight/ai-workstation/issues/33) is **partially implemented**: [PR #36](https://github.com/SomeSunlight/ai-workstation/pull/36) merged the shared host-mode and preflight improvements into `main` on 2026-11-01. A complete Ubuntu 24.04 native systemd installation, idempotent rerun, Goose/Open WebUI operation and rollback have **not** been tested on real native Linux, so this platform is **not yet accepted as supported**. No rental/cloud setup is needed for current Speedy/Dispatcher work.

## Next planned work

Issue [#40](https://github.com/SomeSunlight/ai-workstation/issues/40)
now concerns only post-#42 independent ContextCanon verification and
documentation closure. The next **product work** is
[#39](https://github.com/SomeSunlight/ai-workstation/issues/39):
isolated Goose/Hermes containers and a usable host-local Workbench,
starting with an explicit Windows Docker/prerequisite and secret review.
Only subsequently address [#41](https://github.com/SomeSunlight/ai-workstation/issues/41):
reproducible Caddy installation, safe native process ownership and
independently authenticated S02 gateway clients. A patched Process Compose build, reversible process
ownership handoff, real-host tests and owner approval are required
**before any live Caddy/Strata/Dispatcher migration**. The current
working Caddy → authenticated Dispatcher → native Strata gateway is
the operational baseline and rollback. Real native Ubuntu host
validation remains deferred (#33). Reusable operator UX guidance
is proposed independently in
[ContextCanon #126](https://github.com/SomeSunlight/context-canon/issues/126);
its pinned parent Context is unchanged.

For laptop inference, treat Issue #8 as the accepted SYCL/Level Zero baseline and Issue #9 as the completed DZN/Vulkan evidence package; treat Issue #14 / PR #18 as the accepted provisioning checkpoint. The detailed backend findings and representative measurements are preserved in `runtimes/local-inference/TUNING.md`.
