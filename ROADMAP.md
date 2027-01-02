# Roadmap

[GitHub issues](https://github.com/Scarfmeister/windows-setup/issues) track assignments and open work. Use the linked issue as the Codex brief. Record validation before closing it. The checklists below define acceptance criteria.

Open follow-ups cover [large preview latency](https://github.com/Scarfmeister/windows-setup/issues/14), [native WinGet search validation](https://github.com/Scarfmeister/windows-setup/issues/15) and [missing package IDs](https://github.com/Scarfmeister/windows-setup/issues/16).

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

## 1D. Settings catalog and editor navigation

Milestones 1D through 1L define and validate plans. Keep Windows unchanged. Use fixtures for machine state. Only 1F adds optional read-only collection before milestone 2. In each milestone, update schema documentation, help, examples and tests together.

- [x] Define a versioned settings catalog keyed by stable paths. Cover the current planner settings, machine roles, storage and private fields. Reference existing schema rules for type, allowed values and fixed policies. Keep shared values in config and sparse overrides in profiles. Keep application records in the single inventory.
- [x] Define metadata for page, section, order, help ID, scope, inheritance, dependencies, edition and build support, risk, elevation, restart, reversibility, audit behavior and implementation status. Distinguish unknown, unsupported and unimplemented. Use declarative data only. Reject duplicate IDs, invalid references, cycles and conflicting rules.
- [x] Use the same catalog in the PowerShell planner and Qt editor. Keep the planner authoritative for resolution, validation, impact and readiness. Preserve existing CLI output contracts, private data redaction and version 1 and 2 behavior. Never create a Default profile file.
- [x] Replace positional page routing with stable IDs. Group existing pages in collapsible navigation. Add global search by title, path, category, description and application name. Open the matching field without losing drafts. Show Default, explicit choice, effective value and source. Keep machine-only and fixed controls distinct.
- [x] Make Review explain support, dependencies, risk, scope, restart, elevation and recovery limits. Use fixture targets for edition and build checks. Do not assume the editor host is the deployment target.
- [x] Prove parity for all three profiles and Default before and after the change. Test a catalog-driven fixture setting without per-setting UI code, invalid catalogs, search navigation, overrides, reset, promotion, save/reopen, redaction, keyboard access and both themes. Document how to add a setting.

[Catalog reference](docs/settings-catalog.md) and [acceptance results](docs/milestone-1d-validation.md).

## 1E. Built-in apps, privacy and OneDrive

[Track issue #1](https://github.com/Scarfmeister/windows-setup/issues/1)

- [ ] Separate Windows components from the third-party inventory. Model keep, review, remove and protect per package. Distinguish advertised shortcuts, existing users, new-user provisioning and reinstallation. Identify dependencies, supported removal methods and recovery limits.
- [ ] Replace cleanup text lists with typed preferences for advertising, suggestions, diagnostic data, feedback, search, cloud sync, AI features and background permissions. Distinguish packaged and desktop apps. Preserve camera, microphone and capture access where required. Mark edition and build restrictions.
- [ ] Separate OneDrive sign-in startup, storage policy, folder backup, redirection, removal and recurrence checks. Block removal plans for unverified local copies, active sync or online-only files. Require review if the client returns.
- [ ] Test protected dependencies, partial user coverage, unavailable features and old list migration. Preserve unknown entries for review. Never turn an old review entry into approval to remove software.

## 1F. Services, startup and scheduled tasks

[Track issue #2](https://github.com/Scarfmeister/windows-setup/issues/2)

- [ ] Model services, sign-in entries, scheduled tasks and application preferences separately. Include publisher, source, dependencies, trigger or delayed start, task conditions, consequences, protection and restoration details.
- [ ] Add optional read-only inventory with explicit invocation, standard-user access and sanitized export. Mark inaccessible data unknown. Use fixtures for automated tests. Keep live collection outside ordinary planning.
- [ ] Show conflicts between application startup and other launch mechanisms. Protect security, servicing, recovery, remote access, drivers, audio and backup dependencies. Test that bulk actions cannot bypass protection and unknown entries default to review.

## 1G. Windows Update and application updates

[Track issue #3](https://github.com/Scarfmeister/windows-setup/issues/3)

- [ ] Model quality, feature, preview, driver, firmware, Store and application updates separately. Include deferrals, target releases, Delivery Optimization, bandwidth and notification preferences. Preserve automatic security intelligence updates.
- [ ] Separate Windows deadlines and active hours from project maintenance windows and restart approval. Include missed windows, wake behavior, temporary pauses and reminders. Flag conflicting or unsupported policies.
- [ ] Support per-app automatic, scheduled, notify, manual, pinned and vendor-managed choices. Test overnight hours, pending restarts, active games, VR, recording, remote sessions, backups and manual maintenance locks. Never promise control of external restarts.

## 1H. Desktop, notifications, power and indexing

[Track issue #4](https://github.com/Scarfmeister/windows-setup/issues/4)

- [ ] Add Explorer visibility and navigation, default apps, taskbar, theme, lock screen, notifications, priority alerts and full-screen suppression. Preserve the standard Windows 11 context menu and long paths.
- [ ] Separate AC and battery plans for display, sleep, hibernation, wake timers, USB and network power. Flag sleep conflicts with required remote availability and recording.
- [ ] Separate Windows content indexing from Everything filename indexing. Review exclusions for games, repositories, caches and backups. Test laptop inheritance and explicit desktop overrides.

## 1I. Gaming, graphics, displays and audio

[Track issue #5](https://github.com/Scarfmeister/windows-setup/issues/5)

- [ ] Model Game Mode, capture, overlays, GPU preferences, scheduling, HDR, variable refresh and per-game exceptions. Mark settings that need benchmarking.
- [ ] Define desktop, gaming, recording, VR, VR recording and remote session layouts. Include display identity, position, resolution, refresh, scaling, cloning, capture output and audio endpoints. Include headset mirroring and optional Stream Deck selection.
- [ ] Test missing monitors, GPU output limits, unavailable audio devices and conflicting layouts with fixtures. Preserve a recovery layout. Defer device switching and latency measurements to milestone 3.

## 1J. Networking, storage and recovery

[Track issue #6](https://github.com/Scarfmeister/windows-setup/issues/6)

- [ ] Expand SSH, RDP, account access, firewall scope, share and filesystem permissions, drive reconnection and NAS outage handling. Keep keys and credentials outside tracked data. Test least privilege and pre-login availability.
- [ ] Preserve B/L/N mappings including self-mapping. Verify the intended S volume by ID in fixtures. Model known folders, development and game libraries, temporary files, free space and cleanup exclusions. Never infer permission to move data.
- [ ] Model backup tools, file and image schedules, retention, encryption references, snapshots, independent copies, restore tests and failure alerts. Define local, Home Assistant and Discord report preferences. Test offline targets, missed backups and duplicate alert suppression.

## 1K. Application package metadata and verification

[Track issue #7](https://github.com/Scarfmeister/windows-setup/issues/7)

- [ ] Research each inventory entry. Record verified source, package ID where applicable, architecture, scope, installer type, silent support, location, dependencies, detection, startup mechanism, update owner, uninstall method, backup paths and restart needs.
- [ ] Record source references and verification date. Distinguish verified metadata from a tested installation. Flag missing, obsolete, ambiguous or conflicting packages. Check portable integrity and vendor provenance.
- [ ] Generate a per-profile gap report. Test missing WinGet IDs, unsupported architectures, duplicate package ownership and unavailable offline installers without installing software.

## 1L. Setup media and final readiness

[Track issue #8](https://github.com/Scarfmeister/windows-setup/issues/8)

- [ ] Model language, keyboard, region, time zone, edition, naming, account prompts, privacy, drivers, cache capacity, ISO verification, release version, resume, cleanup, logs and recovery media. Keep disk selection manual.
- [ ] Preview full USB creation, payload-only refresh and Windows media refresh. Include a protected local copy, independent verification, previous release and offline recovery. Keep secrets out of public exports and answer files.
- [ ] Distinguish configuration completeness, deployment resource availability and actual machine verification. Report blockers, deferred inputs, warnings and unknown checks separately. Never claim machine verification from profile data alone.
- [ ] Validate all computer profiles with synthetic private data, missing media, offline sources and incompatible targets. Confirm no disk writes or deployment actions. Record remaining hardware checks for milestones 2 through 5.

## 2. Inventory and safe changes

[Track issue #9](https://github.com/Scarfmeister/windows-setup/issues/9)

- [ ] Capture OS build, policies, application versions, startup entries, services, tasks, storage IDs and backup health. Record idle CPU, memory, disk activity and audio latency before tuning.
- [ ] Implement preview, explicit apply, redacted logs, verification, rollback and restart recovery. Test a failed operation and a repeated run.
- [ ] Apply Windows preferences and update policies only where supported. Verify effective values after reboot. Check OneDrive folder locations and cloud-only files before removal. Preserve security and required services.

## 3. Applications and machine access

[Track issue #10](https://github.com/Scarfmeister/windows-setup/issues/10)

- [ ] Verify WinGet IDs, vendor signatures, portable checksums and update channels. Wait for App Installer registration. Install Python Install Manager and one stable x64 runtime. Compare normalized sys.executable from python and py in new PowerShell and cmd sessions. Resolve conflicting aliases without breaking virtual environments.
- [ ] Verify paths over 260 characters in supported applications. Test Sandbox isolation, KDE Connect phone transfers and fullscreen mouse switching. Check capture, Index VR, RÃ˜DECaster audio latency and OBS channel isolation.
- [ ] Validate S: by volume ID. Create only the intended authenticated share. Scope SSH, RDP with NLA and SMB to approved private peers. Verify inbound SSH and RDP after reboot before local login. Test outbound clients and B/L/N on all PCs, including self-mapping and NAS outages.

## 4. USB deployment and recovery

[Track issue #11](https://github.com/Scarfmeister/windows-setup/issues/11)

- [ ] Build from verified Microsoft media with manual disk selection and no embedded credentials. Verify UEFI boot, large image handling and installation with a second data disk attached.
- [ ] Sign a file manifest. Verify against an independently trusted key. Stage a versioned local copy with administrator-only write access. Check free space, preserve one previous release and recover from interrupted copies.
- [ ] Test full media rebuild and payload-only refresh. Remove USB and disconnect the network. Run local checks and reconstruct media from cache. Test file and bare-metal restoration before physical migration.

## 5. Maintenance

[Track issue #12](https://github.com/Scarfmeister/windows-setup/issues/12)

- [ ] Schedule local checks at idle and after build changes. Repair approved reversible settings only. Report new services, startup items and OneDrive return. Avoid interrupting VR or recording.
- [ ] Publish a redacted local report for Home Assistant. Add optional Discord summaries only for new or changed actionable findings. Test zero messages on healthy or unchanged runs. Keep tokens outside the repository.

## 6. Optional GPU experiment

[Track issue #13](https://github.com/Scarfmeister/windows-setup/issues/13)

- [ ] Add a removable, opt-in container on TheCommandScarf. No automatic startup or cloud fallback. Compare the RTX 5060 Ti 16 GB with ScarfServer using the same model digest, quantization, prompt set, context and backend versions.
- [ ] Record cold load time, warm first-token latency, tokens per second, peak VRAM, CPU offload, power and gaming frame times. Repeat runs and report medians. Verify teardown releases VRAM and removes only experiment-owned resources before deciding whether to move hardware.
