# Back up and recover AIW-Linux

Use ordinary **PowerShell 7.4+ on Windows 11** with current Store WSL.
Keep this Windows checkout (including both Aiw*Backup*.ps1 files) outside
the guest. Run from the repository root as the Windows account owning WSL.
Use trusted, private, encrypted local NTFS storage with room for the current
ext4.vhdx file plus at least 1 GiB. Leave extra room for growth and quotas.

## 1. Back up

**Stop AIW-Linux first.** Save work, stop agents, databases and containers
cleanly, run `sync` and close Linux shells and connected editors. If necessary,
check `wsl.exe --list --verbose`. Only after all work is saved and services
are stopped, the owner can force remaining processes to exit with
`wsl.exe --terminate AIW-Linux`. No global shutdown is needed.

From Windows, choose an existing backup folder and run one command.

```powershell
.\bootstrap\windows\AiwLinuxBackup.ps1 Backup "$HOME\Backups-WSL"
```

Leave AIW-Linux stopped until **Backup complete**. The tool never boots
the guest. It refuses a running guest, waits up to 60 seconds for Windows
to release the disk and verifies the result automatically. If you see
`ERROR_SHARING_VIOLATION`, keep the guest closed, check for disk tools
holding the file and repeat the same command. Leave .incomplete folders
alone. A stopped listing alone does not prove the disk is free.

Offline backups (schema 2) identify the exact AIW-Linux WSL2 registration
and its ext4.vhdx. They cannot inspect the Linux marker, workloads or mounts.
Check storage when configuring the workstation and verify the marker on
recovery. Older marker-checked backups (schema 1) remain readable.

## 2. Verify whenever needed

Use the exact folder printed on success. Keep its name when copying.

```powershell
$tool = '.\bootstrap\windows\AiwLinuxBackup.ps1'
$backup = 'E:\Backups\AIW-Linux-20261216-120000-1234567'
& $tool Test $backup
```

This checks completion, declared identity, format, size, VHDX signature
and SHA-256 against manifest.json. It cannot authenticate an attacker-modified
pair, inspect guest contents or prove recovery. Keep a separately protected
copy of the manifest and an offline backup. Never publish the disk. It can
contain tokens, private keys, code, conversations and deleted data.

## 3. Recover on an isolated Windows host

Disconnect networking and shared storage before first boot. Systemd can
start services immediately. Keep the original and all other copies offline
throughout. The tool refuses existing AIW-Linux and AIW-Linux-* registrations
for this Windows user. It cannot detect other accounts, names or machines.
Use a fresh host with WSL2 ready and an existing installation parent.
Run step 2, then choose **one** name.

```powershell
$name = 'AIW-Linux-Recovery-01'  # isolated rehearsal
# For machine loss only, instead set $name = 'AIW-Linux' before import.
& $tool Restore $backup -Name $name -InstallLocation "C:\WSL\$name" -OriginalOffline
wsl.exe --list --verbose
```

The command revalidates and imports a separate working copy. Never use
import-in-place on backup media. No launch, replacement or cleanup is automatic.
A rehearsal retains the original Linux identity and credentials. Keep it
isolated and powered off before returning to production. After machine loss,
retire or isolate the lost machine, revoke exposed credentials and restore
directly under the original name on a clean host. Reconcile keys, ports,
mounts and service endpoints before reconnecting.

## 4. Verify the restored workstation

On the isolated host, confirm WSL version 2 and the expected account
(default aiw), marker and PID 1. Substitute your installed user if needed.

```powershell
wsl.exe -d $name -- id -un
wsl.exe -d $name -u root -- cat /etc/aiw-linux-project-install
wsl.exe -d $name -- ps -p 1 -o comm=
wsl.exe -d $name -u aiw -- podman info --format '{{.Store.GraphRoot}}'
wsl.exe -d $name -u aiw -- podman ps -aq
```

Expect `aiw-linux-greenfield-v1` and `systemd`. Stop on a marker mismatch.
Check [imported default user and boot settings](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)
in /etc/wsl.conf if root or another init appears. Confirm [user] default
and [boot] systemd before a controlled restart. Verify rootless volumes,
repositories and a known persistent OpenShell workspace file through the
Linux operator. Confirm Codex configuration without displaying credentials.
Only the original name supports the guarded Windows launcher. With a matching
checkout and Linux revision, use `.\install-linux-workstation.ps1 -Action Verify`
and repair the desktop link with `.\install-linux-workstation.ps1 -Action Shortcuts`.
Do not change pins or overwrite markers to bypass a refusal.

## Scope and failures

[Microsoft WSL export and import with --vhd](https://learn.microsoft.com/en-us/windows/wsl/basic-commands#export-a-distribution)
cover the guest disk including homes, /etc, repositories, environments,
Podman layers and OpenShell state stored there. Before backup check
`findmnt -rn -o TARGET,FSTYPE`, the graph root above and bind sources for
projects and volumes. Follow symlinks to their actual storage. Back up
/mnt/c, other mounted disks, remote services, Windows launchers, DPAPI,
.wslconfig and native hosting separately. RAM and active sessions are lost.
[Issue #66](https://github.com/SomeSunlight/ai-workstation/issues/66) covers
selective portability. The ai-workstation-linux operator and recovery docs
should link here for WSL disaster recovery and identify custom storage paths.

On access or capacity errors choose a writable local disk. For missing identity
check account, registration and the expected ext4.vhdx layout. Never promote
an .incomplete directory. Retry with a fresh export or another verified copy
after a mismatch. Inspect failed imports and registrations before retrying.
Nothing is pruned automatically.

**Owner acceptance** — Record three separate results. Windows CI exercises
mock transfers only. On Windows record WSL version, export completion,
independent verification after copying and unchanged unrelated registrations.
Only a separate isolated import, boot and persistent workspace check proves
recovery. Record outcomes without private data.
