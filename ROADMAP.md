# Roadmap

## 1. Read-only configuration plan

- [x] Implement `Plan.ps1 -Profile TheCommandScarf` with JSON and text output. Load config files, one named profile and optional local site values. Resolve application names once and flag duplicate functions. Support an offline fixture with no administrator rights.
- [x] Define schemas and Pester tests. Reject invalid profiles, conflicting letters and unknown fields. Missing site values block dependent actions only. Prove that planning changes no files, services or policies.

## 1A. Profile editor GUI

Follow the [profile editor plan](docs/profile-editor.md). Start after milestone 1. Keep the planner usable without the GUI.

- [x] Define versioned per-PC setting overrides and test migration of the three existing profiles. Reuse the planner for validation and previews.
- [x] Build offline create, copy, edit, compare, save and reopen actions. Show inherited values and separate application installation from startup.
- [x] Add a file diff, selective commit and explicit push. Test unrelated staged work, offline operation, authentication failure and conflicting remote changes in disposable repositories.
- [x] Complete the acceptance tests in the plan. Document how to run the editor from a checkout and how to edit without Git.

## 1B. Profile editor usability and configuration management

- [x] Unify shared configuration under Default. Preserve explicit choices and review every affected computer before saving.
- [x] Edit Boolean choices directly. Support categories, inventory editing, section resets, promotion, expansion and persistent layout preferences.
- [x] Add editable help resources, coverage reporting, private local configuration and sanitized readiness checklists.
- [x] Verify local transactions, selective Git publication, redaction, legacy compatibility and desktop usability against disposable data.

## 2. Inventory and safe changes

- [ ] Capture OS build, policies, application versions, startup entries, services, tasks, storage IDs and backup health. Record idle CPU, memory, disk activity and audio latency before tuning.
- [ ] Implement preview, explicit apply, redacted logs, verification, rollback and restart recovery. Test a failed operation and a repeated run.
- [ ] Apply Windows preferences and update policies only where supported. Verify effective values after reboot. Check OneDrive folder locations and cloud-only files before removal. Preserve security and required services.

## 3. Applications and machine access

- [ ] Verify WinGet IDs, vendor signatures, portable checksums and update channels. Wait for App Installer registration. Install Python Install Manager and one stable x64 runtime. Compare normalized sys.executable from python and py in new PowerShell and cmd sessions. Resolve conflicting aliases without breaking virtual environments.
- [ ] Verify paths over 260 characters in supported applications. Test Sandbox isolation, KDE Connect phone transfers and fullscreen mouse switching. Check capture, Index VR, RÃ˜DECaster audio latency and OBS channel isolation.
- [ ] Validate S: by volume ID. Create only the intended authenticated share. Scope SSH, RDP with NLA and SMB to approved private peers. Verify inbound SSH and RDP after reboot before local login. Test outbound clients and B/L/N on all PCs, including self-mapping and NAS outages.

## 4. USB deployment and recovery

- [ ] Build from verified Microsoft media with manual disk selection and no embedded credentials. Verify UEFI boot, large image handling and installation with a second data disk attached.
- [ ] Sign a file manifest. Verify against an independently trusted key. Stage a versioned local copy with administrator-only write access. Check free space, preserve one previous release and recover from interrupted copies.
- [ ] Test full media rebuild and payload-only refresh. Remove USB and disconnect the network. Run local checks and reconstruct media from cache. Test file and bare-metal restoration before physical migration.

## 5. Maintenance

- [ ] Schedule local checks at idle and after build changes. Repair approved reversible settings only. Report new services, startup items and OneDrive return. Avoid interrupting VR or recording.
- [ ] Publish a redacted local report for Home Assistant. Add optional Discord summaries only for new or changed actionable findings. Test zero messages on healthy or unchanged runs. Keep tokens outside the repository.

## 6. Optional GPU experiment

- [ ] Add a removable, opt-in container on TheCommandScarf. No automatic startup or cloud fallback. Compare the RTX 5060 Ti 16 GB with ScarfServer using the same model digest, quantization, prompt set, context and backend versions.
- [ ] Record cold load time, warm first-token latency, tokens per second, peak VRAM, CPU offload, power and gaming frame times. Repeat runs and report medians. Verify teardown releases VRAM and removes only experiment-owned resources before deciding whether to move hardware.
