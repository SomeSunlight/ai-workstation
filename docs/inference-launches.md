# Windows Inference

Use **5 Inference** on an operator-approved isolated Windows test host with
an existing working S08 declaration, authenticated Dispatcher, configured
client registry, local approval and Process Compose security gate. The
Dispatcher checkout must contain the matching
[saved launch commands](https://github.com/SomeSunlight/Llama_Dispatcher/pull/48)
and a frozen, synced .venv. Keep the S08 instance identity. Use a separate
host and private services directory for tests. Never point a rehearsal at
production. No install, production migration or automatic merge is implied.

1. Set AIW_LLAMA_BIN to a staged numbered build with installation receipt.
   Set LLAMA_MODEL_ROOT to your GGUF directory if different from the S08
   model root. Strata uses the existing Terminal and data roots.
2. Choose **s**, then the launch number. Copy or edit the referenced YAML
   in Dispatcher. Refresh to discover new models. **a** shows native help.
   Check configured values separately from the observed supervisor.
3. Use an ensemble with exactly the existing public aliases. The managed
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
5. SAVE remembers a successful Serve choice in the private Inference menu.
   Skipping SAVE leaves the running host selected until another switch.
   Start and Restart operate on the installed host. **p** restores the
   previous approved selection. Use **d** to restore the saved default. Bench and Eval run once and return.
   Keep the private launches directory and inference-selection.json together.
   Before unrelated maintenance restore the original host and archive the
   selection file. Independent host changes block stale selections.

## Acceptance still required

Record the numbered llama.cpp build, qualified Strata Terminal 0.2.24 and
engine version. On the isolated host observe Strata, switch to llama.cpp,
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
