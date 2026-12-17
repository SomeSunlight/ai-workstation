# Greenfield AI Workstation Linux

Review candidate for Linux Issue #20 and Windows Issue #91. Use an existing
supported WSL platform; no global WSL update or restart is performed.
From the Windows repository candidate:

```powershell
pwsh -File .\install-linux-workstation.ps1
```

Default target: AIW-Linux, C:\WSL\AIW-Linux, non-root Linux user aiw.
The Ubuntu archive is hash-verified. Only this distribution may be created.
Unknown existing distributions or mismatched Git pins are refused.
The installer delegates host setup and verification to the immutable Linux pin,
then creates one AI Workstation Linux desktop launcher in the user's profile.
It does not configure or authenticate agents. No transcript records passwords.
Open the launcher, run `aiw` and follow the Linux operator guide.
No migration, unregister, reset, or production Windows service changes.
`-Action Status`, `-Action Verify` and `-Action Shortcuts` address only AIW-Linux.

Live WSL creation, authentication, sandbox isolation and reboot/session
persistence require owner acceptance. Do not merge automatically.

## Resume the December 15 interrupted acceptance install

Only for the already-created, installer-owned test distribution whose host
installation stopped at the sudo prompt. After updating the Windows PR checkout,
explicitly advance its clean Linux checkout to the corrected immutable pin.
This is a development retest, not a supported installed-product migration.
In PowerShell, open the dedicated Linux user shell:

```powershell
wsl -d AIW-Linux -u aiw --cd /home/aiw/ai-workstation-linux
```

In Linux, check the origin, cleanliness and ancestry before moving the pin:

```bash
test "$(git remote get-url origin)" = https://github.com/SomeSunlight/ai-workstation-linux.git &&
  test -z "$(git status --porcelain)" &&
  git fetch origin ae9bf8b8d9dc80c70e0d2004ba7d7a76e7a66caa &&
  git merge-base --is-ancestor HEAD ae9bf8b8d9dc80c70e0d2004ba7d7a76e7a66caa &&
  git checkout --detach ae9bf8b8d9dc80c70e0d2004ba7d7a76e7a66caa
```

Continue only on success. Exit the Linux shell and rerun the Windows installer.
The Linux password prompt is separate from monitored package operations.
No distro unregister, password-policy changes or reset are required.
