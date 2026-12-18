# Changelog

## Unreleased

### Native inference updates (#87)

- Stage verified llama.cpp builds and signed Strata engine updates explicitly.
- Exercise shared Q4 weights in isolated trials with reviewed activation,
  S08 verification, backup and rollback. The optional client window records
  routes and returns to the original model. See the [runbook](docs/native-inference-updates.md).

### AIW-Linux backup and recovery ([PR #95](https://github.com/SomeSunlight/ai-workstation/pull/95))

- Added [Windows PowerShell commands](docs/aiw-linux-backup.md) to back up
  a stopped AIW-Linux distribution, verify the VHDX with SHA-256 and import
  a separate working copy on an isolated target.

### AIW-Linux on Windows ([PR #92](https://github.com/SomeSunlight/ai-workstation/pull/92))

- Added a dedicated WSL2 installer and desktop launcher for AIW-Linux.
  The installer checks the distribution identity and pinned Linux revision
  before handing off to the Linux project.

### Accepted ContextCanon and Windows installer checkpoint (PR #42; 2026-11-03)

- Owner tested and accepted [PR #42](https://github.com/SomeSunlight/ai-workstation/pull/42), merged as `49e8d67246763b83502f58fb4f6628e0801c76fb`: generic English-language, platform-neutral project rules and concise, discoverable operator guidance.
- Preserve authored root Context and real compiler-generated ContextCanon official packages/child snapshots (compiler metadata `0.8.0`); matching ContextCanon CLI 0.10.0 (internal compiler 0.8.0) confirmed no drift on all nine Nodes and eight Parent/Child relations; issue #40 adds that read-only verification to ordinary CI.
- Improve native Windows installer staging on transient/persistent directory locks with guarded cleanup retries and fresh owned staging, without turning off security software or touching foreign files.
- Keep production service and gateway ownership unchanged. Prioritize the independently isolated agent Workbench (#39), with a separate reviewed Caddy/S02 migration (#41).

### Accepted native-services checkpoint (PR #37; 2026-11-03)

- Owner tested and accepted [PR #37](https://github.com/SomeSunlight/ai-workstation/pull/37), squash-merged as `da108899518d261a960edae9ff8867a6e57bb459`: native Windows/WSL/Linux Process Compose entrypoints, checksum-pinned installs and a harmless real Windows process/TUI lifecycle smoke.
- Introduce host-private Dispatcher S02 client IDs, DPAPI/permissions-protected original keys and generated hash-only client configuration, with distinct imported-credential migration tagging, numbered selection and a compact operator menu.
- Keep live inference services, Caddy and Docker services unchanged; production ownership remains blocked pending a verified patched Process Compose build and separate gateway/security review. Full native Ubuntu host installation is still experimental.

### Earlier accepted launcher checkpoint (Issue #29; PR #32 on 2026-10-14)
- Show the two Windows penguin launchers and current main `aiw` menu prominently in README, with manual PowerShell startup commands.
- Replace `cmd.exe` / `call wsl.exe` launcher with directly invoked PowerShell 7 after host-specific WSL launch failure; keep the installed scripts standalone and preserve both icons.
- Make both shortcuts preflight/start a stopped WSL distribution, require actual Linux execution evidence, retry one initial failure, and distinguish WSL start from working-directory/shell failures.
- Add mocked Windows cold-start/diagnostic tests and non-destructive WSL recovery guidance.
## 0.6.8
- Remove implicit cleanup of the old Goose Compose project from routine launch and shutdown.
- Keep the stable home as a normal Compose-managed volume; document an explicit one-time reset for old ownership labels without automatic migration or deletion.
- Verify that Goose lifecycle commands target only the current project and keep volume removal outside normal operation.

## 0.6.7
- Expose native Goose provider/model/extension configuration and connection checks from the menu without mounting a project.
- Remove forced OpenRouter routing and shared credential injection; keep native settings in the existing home volume and offer an optional protected Goose-only environment editor.
- Check routing before workspace mounts, preserve provider/model CLI overrides, and document migration, subagent defaults and outbound-network limits.
- Add behavior regression coverage and align runtime Contexts; refresh stale baseline frozen setup/troubleshooting resources with ContextCanon 0.7.3.

## 0.6.6
- Add guided application updates for Goose and Open WebUI, reachable through `aiw` from any WSL directory.
- Discover stable official releases, select exact version tags, and persist selections in the protected Git-ignored `.env` without changing repository defaults.
- Back up stopped Open WebUI data before recreation, verify service health, and retain recovery evidence on startup failure; Goose updates apply to new sessions.
- Add behavior and menu smoke checks to the release gate; distinguish application updates from repository/host installation updates.

## 0.6.5
- Move Intel SYCL guest-runtime provisioning from the historical Noble client repository to Intel's current Ubuntu 24.04 `intel-graphics` PPA.
- Migrate from obsolete `intel-level-zero-gpu` to `libze-intel-gpu1` and require at least the proven NEO 26.31 / Level Zero 1.32 generation.
- Keep oneAPI provisioning separate, record effective SYCL runtime provenance, and add regression smoke coverage for the package-source boundary.

## 0.6.4
- Recover `aiw update` safely when an installed review branch was deleted remotely after merge, preserving the local branch and returning the installation checkout to `main`.
- Add a smoke test that recreates the deleted-upstream Git state end to end.
- Advance the pinned Llama Dispatcher to the merged effective-runtime-provenance checkpoint `84efaa41684ff11a0fcb7266edf5cbf35efb7bad`.

## 0.6.2
- Route Windows shortcuts through generated `cmd.exe /k` launchers so WSL errors remain visible.
- Create a second `AI Workstation Terminal` shortcut that opens the Linux home directory.
- Document direct WSL fallback commands and the `wsl --shutdown` recovery path.


## 0.6.0

- Make `aiw` without arguments open an interactive, discoverable tool menu.
- Show a concise AI Workstation reminder once per WSL boot.
- Replace the persistent Goose utility container with short-lived containers that mount exactly one registered workspace.
- Add interactive Goose workspace registration, selection and quick command help.
- Add pinned Open WebUI `v0.11.0` with persistent data, OpenRouter defaults and a localhost-only browser port.
- Add `aiw open-webui` lifecycle, status, log and Windows-browser commands.
- Add smoke tests for menus, workspace isolation and Open WebUI layout.

## 0.5.1

- Resolve the real `bin/aiw` path before deriving the repository root, so the installed `~/.local/bin/aiw` symlink works correctly.
- Validate Git worktrees with `git rev-parse` instead of requiring `.git` to be a directory.
- Add a smoke test for invoking `aiw` through its installed symlink.
- Document that `aiw update`, not Ansible, performs the Linux-side Git pull.

## 0.5.0

- Add a pinned Docker Compose runtime for Goose `v1.44.0` with OpenRouter configuration from a Git-ignored `.env` file.
- Add `aiw goose init`, `status`, `pull`, `up`, `down`, `logs`, `session`, `run` and `version` commands.
- Persist Goose configuration, sessions, state and cache while keeping the container root filesystem read-only.
- Run Goose without the Docker socket, Linux capabilities or privilege escalation.
- Document first use, daily operation and recovery after a long pause.
- Add runtime smoke checks to CI without changing the working host foundation.

## 0.4.9

- Remove duplicated Windows-side Ubuntu release parsing from `Verify`.
- Let the Linux verifier be the single source of truth for Ubuntu, systemd, Python, uv, Ansible and Docker checks.
- Harden the Windows default-user check against null/scalar native WSL output.
## 0.4.8

- Fix `install.ps1 -Action Verify` when native WSL output is empty or scalar by normalizing command output before calling `.Trim()`.
- Add clearer errors when Windows cannot read the Ubuntu release or default Linux user from WSL.
## 0.4.7

- Prompt once for the Linux sudo password during `install.sh install` and pass it to Ansible through a temporary become-password file.
- Keep sudo alive using the same temporary credential path.
- Allow the Windows installer to drive the Linux host installation without Ansible failing on missing sudo input.

## 0.4.6

- Fix ansible-lint variable naming violations in the `project_directories` role.
- Replace deprecated injected Ansible fact usage in `bootstrap-verify.yml`.
## 0.4.5

- Normalize PowerShell here-string line endings before sending Bash snippets to WSL.
- Replace `echo` with `printf` for base64 payload transfer into WSL.

## 0.4.4

- Fix Windows installer path normalization for existing WSL distributions by replacing an invalid regular expression with explicit `StartsWith` / `Substring` logic.
## 0.4.3

- Fix `install.ps1 -Action Status` when WSL returns a single distribution name.
- Make Windows administrator/elevation behavior explicit in README and troubleshooting.
- Clarify that `Status` and `Verify` do not normally require an elevated shell.
## 0.4.2

- Keep the elevated Windows installer window open so progress and errors remain visible.
- Make the WSL update check explicitly visible as a potentially long-running step.
- Add a final Windows status hint after successful installation.
- Fix Ansible lint failures by using role-prefixed variables and moving the Docker APT refresh into a handler.
## 0.4.1

- Fix a PowerShell parser error in the WSL error message path by delimiting `${code}` before a colon.
- Keep the Windows installer startable under PowerShell 7.6.x.
## 0.4.0

- Add automatic Windows Desktop and Start Menu shortcuts for the WSL checkout.
- Add a standalone shortcut repair script.
- Document how to find the installed workstation after weeks away from the setup.
- Document safe local reinstall testing by deleting only Linux checkouts.
- Document WSL/GitHub lessons from the first prototype installation.
- Keep the installer idempotent and rerunnable on both Windows and Linux.
## 0.3.0

- Consolidate the prototype into a public English repository structure.
- Add Windows and Linux entry points.
- Add locked Ansible runtime, Docker Engine role and verification.
- Add clean-room test documentation.
