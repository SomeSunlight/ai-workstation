# AIW-Linux backup and recovery

**Already have a backup?** Keep the whole dated folder. Copy it to an
encrypted external drive, [check the copy](#check) and disconnect the drive.
You can do all of this while using your usual AIW-Linux.

| I want to… | Can my original stay installed? | Can it run? |
|---|---|---|
| [Make a backup](#save) | Yes | Stop it first |
| [Check a backup or a copy](#check) | Yes | Yes |
| [Try starting a restored copy](#practice) | Yes, on the original PC | Keep it off throughout the test |
| [Replace a lost installation](#replace) | Keep any surviving original isolated | No |

Use **PowerShell 7.4 or later on Windows**, in the ai-workstation folder
where you see `bootstrap`. Use your normal Windows account. You do not
need another checkout on this PC.

<a id="save"></a>
## Make a backup

1. Save your work. Finish Codex sessions and builds, stop containers and
   databases cleanly, run `sync` in Linux and close Linux terminals and editors.
2. In Windows, run `wsl.exe --list --verbose`. Wait for **AIW-Linux** to stop.
   Other distributions can keep running. If it stays running, check for open
   apps. Only after saving everything, you can force the remaining processes
   to exit with `wsl.exe --terminate AIW-Linux`.
3. Run these two lines. They create the backup folder if needed.

```powershell
New-Item -ItemType Directory -Force -Path "$HOME\Backups-WSL" | Out-Null
.\bootstrap\windows\AiwLinuxBackup.ps1 Backup "$HOME\Backups-WSL"
```

Wait for **Backup complete** and the folder path. The script has already
checked the new backup. You can start AIW-Linux again.

Use a private local NTFS drive with room for the Linux disk file plus at
least 1 GiB. To back up directly to an unlocked encrypted drive, replace
`$HOME\Backups-WSL` in both lines with, for example, `E:\Backups-WSL`.

### What to keep and where

In File Explorer, open `%USERPROFILE%\Backups-WSL` if you used the default
example. Each successful run creates a folder like this one.

```text
AIW-Linux-20261217-011000-1234567\
    disk.vhdx       Your Linux disk, including private data
    manifest.json   The size and SHA-256 fingerprint used to check that disk
```

**Copy the entire folder, unchanged.** Keep both files together and keep
the folder name. You do not need to put the manifest somewhere else.

- A local copy is convenient. It can disappear with your PC.
- Keep a second copy on an encrypted external drive. Check that copy
  before disconnecting it. Keep an older working backup too.
- Keep the Windows scripts and this guide available outside Linux. For
  offline recovery, save a trusted copy of the Windows project alongside
  the backup folders. Keep your drive recovery key somewhere else.

### Is it encrypted?

The script adds **no password or encryption**. Anyone who can read the
disk file may gain access to private keys, tokens, code and conversations.
Copying from an unlocked encrypted drive to a plain drive leaves the new
copy unprotected. The checksum detects accidental changes. Someone who
can replace both files could also replace the checksum.

On Windows Pro, Enterprise or Education, open **Manage BitLocker**. Select
the backup drive, choose **Turn on BitLocker** and follow the prompts.
Removable drives appear under **BitLocker To Go**. Setup requires administrator
access. Save the recovery key somewhere safe that you can reach after losing
the PC and the drive password. Wait for encryption to finish before copying.
Windows Home lacks this setup option. Use storage you already know is
encrypted. See [Microsoft’s BitLocker guide](https://support.microsoft.com/en-us/windows/security/encryption/bitlocker-drive-encryption).

<a id="check"></a>
## Check a backup without starting a copy

This works on your everyday PC, even while AIW-Linux is running. In File
Explorer, right-click the **dated folder** on the drive you want to check
and choose **Copy as path**. Run both lines and paste the path when asked.

```powershell
$backup = (Read-Host 'Paste the dated backup folder path').Trim('"')
.\bootstrap\windows\AiwLinuxBackup.ps1 Test $backup
```

**Integrity verified** means the script read the disk and its fingerprint
matches the manifest. No Linux installation was created or changed. You
can stop here for a routine check. Only a restore test shows whether Linux
boots and your work is usable.

<a id="practice"></a>
## Try a restore while keeping the original

**Can I try it in my usual Windows account?** No. The script refuses to
import if that account already has `AIW-Linux` or any name starting with
`AIW-Linux-`. Stopping it or choosing a different target name does not
remove this protection. **Never unregister your original to make room.**

Use a spare Windows 11 PC with current WSL 2 or an isolated Windows VM
where WSL 2 already works. A second physical PC is optional. A different
login on the same Windows installation does not isolate shared drives or
services. If you have no isolated target, use [Check](#check) for now.

1. Shut down the original workstation. On the test system, have the Windows
   project and backup available locally. Disconnect networking and shared
   storage before booting the copy. Both copies contain the same credentials
   and services may start automatically.
2. Run `wsl.exe --list --verbose` on the test system. Check for conflicting
   names. Other distributions such as Ubuntu-24.04 can stay installed.
3. Run the following on the **test system**. Paste the dated folder path.
   The script checks the backup again and creates a separate working disk.

```powershell
$backup = (Read-Host 'Paste the dated backup folder path').Trim('"')
$name = 'AIW-Linux-Recovery-01'
.\bootstrap\windows\AiwLinuxBackup.ps1 Restore $backup -Name $name -InstallLocation "$HOME\$name" -OriginalOffline
```

Continue with [Check the restored copy](#boot). When finished, **shut down
the test PC or VM** before using your original again. Leave the test copy
isolated. Do not use the desktop launcher for this test.

<a id="replace"></a>
## Replace a lost workstation

Use this **instead of** the practice restore. On the replacement Windows 11
PC, prepare current WSL 2, PowerShell 7.4+ and the Windows project. Unlock
your backup drive. Keep the old PC and any test copies offline. If the PC
was stolen, revoke exposed credentials before reconnecting the replacement.

Open PowerShell in the project folder. Disconnect networking and shared
storage. Choose the backup you want. This command uses the original name
so the Windows launcher can find it again.

```powershell
$backup = (Read-Host 'Paste the dated backup folder path').Trim('"')
$name = 'AIW-Linux'
.\bootstrap\windows\AiwLinuxBackup.ps1 Restore $backup -Name $name -InstallLocation "$HOME\$name" -OriginalOffline
```

For either restore, `-OriginalOffline` is your confirmation. It cannot stop
another machine. The new folder under your Windows home must not exist.
Allow space for another disk copy plus at least 1 GiB and room for growth.
Never open the backup itself as a writable working disk.

<a id="boot"></a>
## Check the restored copy

After **Import returned success**, stay in the same PowerShell window.
The first command lists registrations. The second starts the restored Linux.

```powershell
wsl.exe --list --verbose
wsl.exe -d $name -- id -un
wsl.exe -d $name -u root -- cat /etc/aiw-linux-project-install
wsl.exe -d $name -- ps -p 1 -o comm=
```

Look for version **2**, your usual Linux user (normally `aiw`),
`aiw-linux-greenfield-v1` and `systemd`. Stop if the identity differs.
For an unexpected user or startup setting, check
[Microsoft’s /etc/wsl.conf guide](https://learn.microsoft.com/en-us/windows/wsl/wsl-config).
Keep the identity file intact.

Open a shell with `wsl.exe -d $name`. Check a familiar project file,
run `podman ps -a` as your normal user and check a saved file in a persistent
OpenShell workspace. Check Codex settings without displaying credentials.
Type `exit` to return to PowerShell.

**Replacement only:** Review external drives, credentials and network
services before reconnecting. With the matching Windows project and Linux
revision, run `.\install-linux-workstation.ps1 -Action Verify`. If successful,
run `.\install-linux-workstation.ps1 -Action Shortcuts` to rebuild the launcher.

## What needs a separate backup?

The [WSL disk export](https://learn.microsoft.com/en-us/windows/wsl/basic-commands#export-a-distribution)
includes Linux home folders, settings, projects, Podman volumes and OpenShell
data **stored on that disk**. It cannot save running sessions. Files under
`/mnt/c`, other disks, network shares, Windows services, Windows credentials
and Windows settings need their own protection. Check where your projects
and container storage actually live. A link to an external file does not
bring that file into the backup.

## If something goes wrong

| What you see | What to do |
|---|---|
| Disk in use or `ERROR_SHARING_VIOLATION` | Leave Linux stopped. Close tools using the disk and retry the same command. The script waits up to 60 seconds for disk access. |
| A folder ending in `.incomplete` | Ignore it. Start a fresh backup. Never rename it to make it look complete. |
| Missing file or checksum mismatch | Copy the entire folder again from a trusted source or try an older verified backup. |
| Existing installation or failed import | Check `wsl.exe --list --verbose` and the destination folder. Leave existing data alone. Do not unregister anything to retry. |
