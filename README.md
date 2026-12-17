# AI Workstation

**[Back up, verify or recover AIW-Linux (Windows PowerShell)](docs/aiw-linux-backup.md)**

> **Repository separation in progress — Issue #78.** This repository is becoming
> the **Windows host** of AI Workstation: native inference services and Dispatcher,
> DPAPI-managed secrets, Windows process supervision, WSL bootstrap and launchers.
> The independently versioned Linux agent workstation lives at
> [SomeSunlight/ai-workstation-linux](https://github.com/SomeSunlight/ai-workstation-linux)
> and owns Ubuntu/rootless Podman/NemoClaw/OpenShell/Hermes.
> During the staged migration, the existing monolithic Linux code remains here
> for rollback; the live WSL and all existing sandboxes remain untouched.
> The [AIW-Linux Windows bootstrap](docs/aiw-linux-greenfield.md) uses an explicit, reviewed **Linux Git commit pin**,
> never a synchronised Windows branch. See [the migration contract](docs/linux-repository-handoff.md).

**Reproducible infrastructure. Controlled agent autonomy.** AI Workstation began as a repeatable installer and operator for an AI-capable computer. It also provides **isolated, productive workstations for autonomous agents**: agents should have as much useful freedom as possible *inside* their own working environment, while AI Workstation enforces the boundaries around original projects, host installation and durable state. Prefer capable tools and externally enforced isolation over long instructions explaining restrictions to the agent. One agent-neutral project/session/environment workflow should serve Goose, Hermes and future agents through small runtime adapters.

**Current implementation:** AIW keeps durable configuration and originals under operator control; agent experiments belong in explicit disposable sandboxes, with reviewed promotion or file acceptance. The first **opt-in Goose sandbox preview** is documented in [Agent sandboxes](docs/agent-sandboxes.md). It provides ordinary Docker isolation, **not** a guarantee against hostile code, secrets exposure or network exfiltration; stronger profiles belong to [issue #59](https://github.com/SomeSunlight/ai-workstation/issues/59). Existing Goose sessions remain available unchanged.

> **OpenShell research result (November 2026):** The first WSL2 practical trial with OpenShell v0.1.8 successfully ran isolated Goose 1.59.0, strict policy, a separately brokered model connection and persistent Git work. This is a **candidate for the next agent runtime**, not yet an automatic replacement for the existing Compose Goose or AIW sandbox implementation. See the [tested operator commands](docs/openshell-hands-on.md), [integration roadmap #71](https://github.com/SomeSunlight/ai-workstation/issues/71), and [bounded research gate #69](https://github.com/SomeSunlight/ai-workstation/issues/69). Keep existing images, volumes and legacy fallbacks intact until an explicit migration decision. Docker Engine remains the container backend under OpenShell.

> **NemoClaw/Hermes pilot — erster realer End-to-End-Installationslauf erfolgreich (16. November 2026, Draft PR #79):** Eine dedizierte `AIW-Nemo`-Distribution unter **WSL 3.0.5 / Ubuntu 26.04.1**, **rootless Podman 5.7** aus Ubuntu-Paketen und **unveränderter upstream NemoClaw** betreiben bereits die OpenShell-Sandbox **`testsandbox01`** mit gesundem Hermes-Gateway, erfolgreich geprüfter **OpenRouter-Inferenz** und verifiziertem **Tavily-Egress**. Keine Docker-Desktop-Integration und kein paralleles AIW-Sandbox-Management. **Noch ausstehend:** erster freier Hermes-Tool-/Dateitest, Anschluss des lokalen Dispatchers ([Issue #80](https://github.com/SomeSunlight/ai-workstation/issues/80)) und eine zweite unabhängige Installation. NVIDIAs Preflight warnte, dass Ubuntu 26.04 als Host noch nicht formell qualifiziert ist; diese Einschränkung bleibt bestehen. [Praktischer Start und erster Test](docs/nemoclaw-operator.md) · [Architektur und Installationsbefund](docs/nemoclaw-podman.md) · [Issue #77](https://github.com/SomeSunlight/ai-workstation/issues/77) · [geplante Windows/Linux-Trennung #78](https://github.com/SomeSunlight/ai-workstation/issues/78). Der frühere Docker-WSL-Versuch bleibt unberührt in [Draft PR #76](https://github.com/SomeSunlight/ai-workstation/pull/76); andere bestehende WSL-/Goose-Installationen bleiben erhalten, bis eine ausdrückliche Ablösung beschlossen ist.

**Rebuild a complete AI-capable Linux workstation on a supported Windows laptop — without days of manual setup.** One repeatable PowerShell entry point handles Windows/WSL provisioning and hands off to automated Linux installation. Useful for a new computer, a hardware replacement, or a corporate laptop that has been completely reset.

The goal is a **fast, reproducible start-to-finish installation**, across supported hardware, with minimal Linux/Docker expertise:

1. **Windows bootstrap:** `install.ps1` checks/configures WSL 2, the Ubuntu distribution and Windows integration (including launchers), with guided elevation and restart handling where necessary.
2. **Inside WSL:** the Linux bootstrap and Ansible set up the host toolchain and Docker; AI Workstation installs its managed runtimes and provides the `aiw` command/menu for Goose and Open WebUI. Optional host-local `llama.cpp`/Llama Dispatcher setup is available separately.
3. **Daily operation:** choose tools from the menu or use the same `aiw ...` commands directly. Re-run the installer safely after interruption; the Git repository remains the reproducible installation specification.

You should not have to reconstruct a working Docker/WSL stack with dozens of ad hoc commands and LLM conversations after a laptop reset. **The installer rebuilds software, not deleted personal data:** restore secrets, user-owned workspaces, models and persistent volumes from their backups. Company security policies, Windows/WSL downloads, reboots and hardware-specific GPU prerequisites can still require attention; installation time varies.

### Native Ubuntu 24.04 (experimental)

The shared Linux bootstrap also has a **native Ubuntu 24.04** candidate path:
`./install.sh` on a systemd-based x86-64 Ubuntu host. Unlike Windows/WSL,
it does not require PowerShell, WSL, or penguin shortcuts. AI Workstation still
supports a **remote-only** configuration with no local GPU or model. A complete
native installation has **not yet passed real-host owner acceptance**; for
requirements, safe installation on a disposable Ubuntu machine, SSH browser
access, and limitations see [Native Linux guide](docs/native-linux.md).

### Two desktop shortcuts, one Ubuntu environment

| Windows shortcut | Opens the same WSL distribution in | Best for |
| --- | --- | --- |
| **Linux AI Workstation** | `/home/moresunlight/ai-workstation` | Managing/updating the installation or running `aiw` |
| **Linux Terminal** | `/home/moresunlight` | General Linux work outside the project |

![The Linux AI Workstation and Linux Terminal penguin shortcuts](https://github.com/user-attachments/assets/afb5b9c6-cfff-4bc4-ae28-86a557472a79)

Both penguins are created on the Desktop and in the Start Menu. **Clicking either one automatically starts the existing WSL/Ubuntu distribution if it is stopped**, then opens a Linux shell in the corresponding directory. No preparatory PowerShell command is needed. The shortcuts do **not** install a second distribution or automatically launch an AI application. The launcher runs through **PowerShell 7** (the same shell already required for installation), rather than the legacy Windows `cmd.exe` wrapper. This avoids a host-specific failure observed with `cmd.exe` and `call wsl.exe` even when the identical WSL command works in PowerShell. The launcher also shows the equivalent manual commands at the top of its window.

To start Linux manually from **Windows PowerShell**, use:

```powershell
wsl -d Ubuntu-24.04
wsl -d Ubuntu-24.04 --cd /home/moresunlight/ai-workstation
```

The first command opens Linux normally; the second enters the workstation checkout. If WSL fails after a Windows restart, try the plain first command and inspect `wsl --list --verbose`; a distribution listed as `Stopped` is installed and normally starts automatically. See [WSL shortcut troubleshooting](docs/troubleshooting.md#the-penguin-shortcut-cannot-start-wsl) and [Where to find it later](#where-to-find-it-later) for refreshing the links.

### Inside Linux: the AI Workstation front desk

Run `aiw` from the Linux shell to open the main menu:

```text
AI Workstation
==============
1) Standard tools (Goose / Open WebUI)
2) Local inference (llama.cpp / Llama Dispatcher)
3) Complete system status
4) Update installation
5) Command help
6) Configure AI Workstation (edit YAML settings)
7) Native services (Process Compose)
q) Exit
```

The menu evolves as new capabilities are added; the example above is a snapshot and is updated periodically.

### Native Windows `aiw` command

In a **native Windows PowerShell** opened in this checkout:

```powershell
.\aiw
```

This opens the **task-oriented native Windows workbench** with four areas:
**Run and monitor AI services**, **Set up or change this computer**, **Manage
application access keys**, and **Help and explanations**. The setup workflow
opens the private JSON file, checks it and prepares the Process Compose
configuration without starting live processes. For the same short
`aiw` command from **any** Windows directory, register a user-scoped command
once (no administrator rights or Windows service change):

```powershell
.\aiw register
```

Open a **new PowerShell terminal**, then simply run `aiw` (with no
`.\`). You can inspect or remove the registration through
`aiw command-status` / `aiw unregister`.
Registration adds an AIW-owned shim directory under
`%LOCALAPPDATA%\AIWorkstation\bin` to the **user** PATH only. It never modifies
PowerShell profiles, the machine PATH, WSL, existing AI services, or the native
host's Process Compose security gate. **WSL/Linux `aiw` is unchanged**.

### Native services and named inference clients (accepted first slice)

[PR #37](https://github.com/SomeSunlight/ai-workstation/pull/37)
introduced owner-tested, **opt-in** native Process Compose CLI/TUI
entrypoints: `aiw services` on WSL/Linux and
`aiw` (or `.\aiw` in a checkout) on native Windows. The owner
successfully tested Windows installation, client identity setup, a
harmless managed process and the native TUI. Distinct client identities
are user-chosen labels; original credentials remain protected locally
(DPAPI on Windows, restricted files on Linux), and the generated
S02 `clients.json` contains hashes **rather than portable API keys**.

Process Compose is the native service supervisor, and Docker Compose
remains the container runtime manager. These facilities work through
AI Workstation entrypoints without a second custom dashboard.
The project is intended to support native Windows services, Linux
under WSL and native Linux hosts; **full native Linux host installation
remains experimental**, not yet owner-accepted.

**Not automatically activated:** installing Process Compose or adding
client keys does not change an existing host gateway, native inference
services, or the active Dispatcher. [Issue #41](https://github.com/SomeSunlight/ai-workstation/issues/41)
tracks future *AI Workstation-managed Caddy* installation and the
separately reviewed multi-client authentication/ownership handoff;
[#39](https://github.com/SomeSunlight/ai-workstation/issues/39)
tracks isolated agent containers. The existing running gateway remains
untouched until that explicit operational acceptance gate. Read the
[operator guide](docs/native-services.md) for the portable workflow.

## Quick start

Clone the repository on Windows, then run the installer from PowerShell 7:

```powershell
git clone https://github.com/SomeSunlight/ai-workstation.git
cd ai-workstation
.\install.ps1
```

`Install` needs administrator rights for WSL setup and host-level changes. If
PowerShell is not already elevated, the installer opens a UAC prompt and starts
a separate elevated PowerShell window. Watch that elevated window; it stays open
after the installer finishes so progress, errors and the log path remain
visible.

The installer may request:

1. a Windows restart;
2. a Linux password for the `moresunlight` user;
3. the Linux sudo password during host installation.

The installer is designed to be rerun until everything is present. It does not
unregister or delete existing WSL distributions.

## Human-friendly entry point

After installation, every new WSL boot shows a short reminder:

```text
AI Workstation ready

  aiw              Open the interactive tool menu
  aiw status       Show the complete system status

Available tools: Goose, Open WebUI
```

Run one command to discover everything else:

```bash
aiw
```

The interactive menu provides Goose workspace selection, Open WebUI lifecycle
commands, status, update and help. Direct commands remain available for scripts,
documentation and troubleshooting.

## Learn the commands behind menu actions

The menu is a starting point, not a requirement. To learn the equivalent commands
you can run later yourself, choose **Configure AI Workstation (edit YAML settings)**
in the main `aiw` menu. Your Linux editor opens:

```text
~/.config/ai-workstation/config.yaml
```

Change the documented option to:

```yaml
# Show each actionable menu command and require explicit y/Y before running it.
menu_command_preview: true
```

After that, selecting an action shows its direct CLI equivalent, shell-quoted if
necessary, e.g. `aiw open-webui restart`, followed by `Continue? [y/N]`.
Press `y` to run it or `n`/Enter to cancel. Menus, editor access and direct
non-menu `aiw ...` invocations work normally. Existing operation-specific
confirmation prompts may still appear. The preview intentionally teaches the
public `aiw` command, not every internal Docker/Ansible subprocess.

The settings are private to your Linux user, survive WSL restarts, and are not
overwritten by installation updates. Set the option back to `false` to turn
the mode off. If no explicit editor is configured, Ubuntu's `sensible-editor`
is used; you can select your preferred editor via `select-editor` or
`VISUAL`/`EDITOR`.

## Update Open WebUI or Goose

Open a WSL terminal in **any directory** and run `aiw`. Choose:

```text
Standard tools -> Open WebUI / Goose -> Update application -> Latest stable official release
```

The menu shows the current selection and target version, asks before applying it,
and performs the Docker steps. Open WebUI data is backed up before the service is
recreated; Goose uses the new image in the next session. See
[Application updates](docs/container-updates.md) for details and recovery.

`aiw update` updates the workstation repository and host installation. Application
updates are separate; pulling an existing pinned image alone does not select a
new version.

## Check the current installation state

`Status` and `Verify` do not require an elevated PowerShell window for ordinary
use:

```powershell
.\install.ps1 -Action Status
.\install.ps1 -Action Verify
```

Inside Ubuntu:

```bash
aiw status
```

## Configure Goose's model connection

Open `aiw` → **Standard tools** → **Goose** → **Configure provider, model and extensions**.
This opens Goose's native configuration menu in its container without mounting a
project. Select a supported local/self-hosted or public provider and your model.
OpenRouter is an optional first test; it is not required.

```bash
aiw goose configure
aiw goose check
```

Goose keeps settings and credentials in its existing home volume. The launcher
does not override them with a public provider or import shared OpenRouter keys.
Advanced provider/subagent environment settings can be edited from the same menu
or with `aiw goose env`. See [Goose configuration](docs/goose-configuration.md)
for a local OpenAI-compatible API, main/subagent models, migration and
confidential-workflow boundaries.

## Configure Open WebUI's optional OpenRouter key

Run `aiw open-webui init`, then edit the Git-ignored `.env` file in the
workstation checkout and set:

```dotenv
OPENROUTER_API_KEY=replace-with-your-key
```

The `.env` file is ignored by Git and changed to mode `600` by `aiw`. Do not put
credentials in `.env.example`, Compose files, images or commits.

## Goose agent sandbox: recommended working mode

Use `aiw` → **Goose → Work safely in a sandbox**, or
`aiw goose sandbox menu`. The first screen is a **single cockpit** showing
your original project folders, all retained private sessions (titles and pending
changes), and your approved reusable environments. **Start a new safe session**
is the default action: choose a project, choose the already approved
`standard` environment (or a named one), give the session a memorable title,
and start Goose in a private copy.

The original project is not mounted in that agent container. Later you may
review its proposed changes without writing the original, or explicitly approve
a transfer using the existing CLI. Guided environment updates and rollback
are separate from project review. **Tidy up earlier test sessions** safely
discards selected sessions with no proposed project changes after one typed
approval, preserving the legacy Goose profile and reusable environments.
Sessions with pending project changes require individual inspection/disposal.
A full reset is not needed for a clean start.

[Agent sandbox operator guide](docs/agent-sandboxes.md) explains the workflow,
the `python-tools` r1/r2 example, and the security limitations. A Git-based
batch project review/merge remains a separate #64 PR.

## Goose: existing direct-workspace mode (legacy / advanced)

The older direct `aiw goose session` workflow is intentionally retained for
compatibility and recovery under **Goose → Existing Goose sessions and
configuration**. It is **not** the reviewed sandbox: it mounts one registered
original workspace **read-write**. The container is removed when the session
ends; Goose state/history remain in the original persistent `goose-home` volume.
Do not confuse this legacy direct mode with the new default sandbox.

The repository is registered automatically as the first workspace:

```text
ai-workstation -> /home/moresunlight/ai-workstation
```

Manage additional workspaces through the menu or direct commands:

```bash
aiw goose workspace add confluence-dump ~/projects/confluenceDumpWithPython
aiw goose workspace list
aiw goose workspace remove confluence-dump
```

For the **legacy** direct-workspace interface, start the advanced Goose menu:

```bash
aiw
```

Or directly:

```bash
aiw goose session ai-workstation
aiw goose session ai-workstation --resume
aiw goose run ai-workstation --text "Inspect this repository and summarize its architecture."
```

Before every interactive session, `aiw` prints the selected host path, the
container path, the access boundary and the most useful Goose slash commands.

Other Goose commands:

```bash
aiw goose init
aiw goose configure
aiw goose env
aiw goose check
aiw goose status
aiw goose pull
aiw goose update
aiw goose version
aiw goose help
```

## Open WebUI

Open WebUI runs as a persistent Docker service. No Linux desktop GUI is needed:
the Windows browser connects to the service through WSL localhost forwarding.
The default address is:

```text
http://localhost:3000
```

Start it through the interactive menu:

```bash
aiw
```

Choose:

```text
Open WebUI -> Start and open in Windows browser
```

Or use direct commands:

```bash
aiw open-webui init
aiw open-webui pull
aiw open-webui update
aiw open-webui up
aiw open-webui open
aiw open-webui status
aiw open-webui logs
aiw open-webui restart
aiw open-webui down
```

The service:

- uses the pinned official Open WebUI image;
- binds only to `127.0.0.1` on the WSL host;
- persists accounts, chats, settings and knowledge data in a named Docker volume;
- initially connects to OpenRouter through its `.env` API key;
- disables the unused Ollama connection for this phase;
- does not receive the Docker socket or a host workspace.

On the first browser visit, create the initial account. The first account becomes
the administrator. Configure later provider details and model visibility in the
Open WebUI Admin Panel; settings stored there can override environment defaults.

Stopping the service keeps all Open WebUI data:

```bash
aiw open-webui down
```

## Return after several weeks

Start `Linux AI Workstation` from the Windows Start Menu or Desktop to open the
project checkout; `Linux Terminal` opens the same Ubuntu at the home
directory. Both launch ordinary WSL shells. The WSL startup
hint reminds you that the only command you need to remember is:

```bash
aiw
```

To update the Git checkout and rerun the idempotent Linux installation:

```bash
aiw update
```

`aiw update` fetches/prunes the Linux checkout, keeps fast-forward-only update safety, and then reruns `install.sh`. If the current local review branch tracks an `origin` branch that was deleted after merge, the local branch is preserved and the installed checkout automatically returns to `main` / `origin/main`. Ansible configures the host; it does not update the repository.

## Where to find it later

After installation, start AI Workstation from Windows:

```text
Start Menu -> Linux AI Workstation
```

A Desktop shortcut with the same name is created as well. The shortcut opens the
correct WSL distribution directly inside:

```text
/home/moresunlight/ai-workstation
```

The installer also creates:

```text
Start Menu -> Linux Terminal
Desktop    -> Linux Terminal
```

This second shortcut opens:

```text
/home/moresunlight
```

Refresh only the Windows shortcuts without rerunning the Linux installation.
The refresh also removes older **AI Workstation** / **AI Workstation Terminal**
links when they can be identified as installer-created; other shortcuts are preserved:

```powershell
.\install.ps1 -Action Shortcuts
```

Fallback commands, if the shortcut is ever missing:

```powershell
wsl -l -v
wsl -d Ubuntu-24.04
wsl -d Ubuntu-24.04 --cd /home/moresunlight/ai-workstation
wsl -d Ubuntu-24.04 --cd /home/moresunlight
wsl --shutdown
```

## Daily foundation commands

```bash
aiw
aiw status
aiw verify
aiw update
```

## Rerun the installer

Windows side:

```powershell
.\install.ps1
```

Linux side:

```bash
cd ~/ai-workstation
./install.sh
```

Both entry points are idempotent and may be run again after an interruption.
Application runtimes are additive and do not change the working host foundation
roles unnecessarily.

## Clean-room installation

A second Ubuntu distribution can be used without modifying or unregistering the
working reference distribution:

```powershell
.\install.ps1 `
  -DistroName Ubuntu-24.04-Test `
  -InstallLocation C:\WSL\Ubuntu-24.04-Test
```

This creates a separate Windows shortcut named:

```text
Linux AI Workstation (Ubuntu-24.04-Test)
Linux Terminal (Ubuntu-24.04-Test)
```

See [Clean-room test](docs/clean-room-test.md).

## Local reset for a reinstall test

To test the installer again inside an existing WSL distribution, delete only the
Linux checkouts, not the distribution:

```bash
cd ~
rm -rf ai-workstation ai-workstation-next
```

Then run the Windows installer again from a Windows checkout. It will clone the
repository back into Linux.

## Repository layout

```text
install.ps1             Windows entry point
install.sh              Linux entry point
bin/aiw                 Interactive and scriptable operational CLI
bootstrap/windows/      WSL, Windows shortcuts and Windows implementation
bootstrap/linux/        Minimal Linux bootstrap
ansible/                Host configuration and verification
config/                 Central version definitions
containers/goose/       Goose runtime design notes
compose/goose.yml       Isolated Goose session runtime
compose/open-webui.yml  Persistent Open WebUI service
tests/                  Repository and runtime smoke tests
tools/                  Maintenance and release helpers
docs/                   Architecture and operating documentation
```

## Safety model

AI Workstation favors non-destructive host changes, local Docker control, tightly bounded application runtimes, and secrets outside Git and images. Maintained safety invariants are in [Project Context](CONTEXT.md); vulnerability reporting remains in [Security](SECURITY.md).

## Supported host

AI Workstation targets Windows with WSL 2 and Ubuntu. Exact supported Windows, PowerShell, Ubuntu and architecture values are maintained in [Project Context](CONTEXT.md).

## Documentation

- [Architecture](docs/architecture.md)
- [Repository setup](docs/repository-setup.md)
- [Clean-room test](docs/clean-room-test.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Application updates](docs/container-updates.md)
- [Security](SECURITY.md)

## License

MIT
