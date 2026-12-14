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
