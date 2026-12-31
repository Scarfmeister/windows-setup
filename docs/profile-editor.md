# Computer profile editor

**Status** — Planned for [milestone 1A](../ROADMAP.md). The editor changes configuration files only. It never applies settings to the running PC or starts a deployment.

## Main workflow

1. Open a local setup folder. List profiles from the profiles directory. Offer **New from core**, **Copy** and **Edit**. A new profile inherits shared defaults. A copy requires a unique computer name. Clear machine-specific storage IDs and require review of inbound access and share ownership.
2. Edit a profile. Show its name, unsaved changes and validation status at all times. Include search, filters for overrides and a **Reset to inherited** action. Warn before discarding edits.
3. Select **Preview**. Show the effective configuration and changes from the saved profile. Compare with another PC to identify different startup choices or duplicate tools. Distinguish desired configuration from observed machine state.
4. Select **Save** to write locally. **Commit** records selected saved changes in local Git history. **Push** sends reviewed commits to the selected remote branch. Each action works independently of the next.

## Editor layout

| Area | Controls |
| --- | --- |
| Profiles | Create, copy, select, compare and reopen. Show the active folder and branch. |
| Applications | One searchable inventory. Show app name, installation method, install choice, start at sign-in choice, effective values and source. Filter by installed plan, startup, changed or conflicting entries. |
| Windows | Long paths, context menu, PDF reader, privacy, optional features, Sandbox and PowerToys. Explain dependencies and restart requirements. |
| Network and storage | SSH and RDP clients and hosts, share ownership, storage letter and B/L/N mappings. Show missing private inputs without exposing their values. |
| Maintenance | Update preferences, active hours, backups, check intervals, enforcement and notification preferences. |
| Review | Effective changes by setting, validation errors with links to controls, exact file diff and Git status. |

## Application example

To install Discord without launching it at sign-in on TheCommandScarf, leave installation at **Inherit (installed)** and set startup to **Off**. On TheDeskScarf, choose **On** for startup. Neither action changes the shared inventory.

| Control | Inherit | Yes | No |
| --- | --- | --- | --- |
| Install | Remove from both add and exclude | Add to add and clear exclude | Add to exclude and clear add |
| Start at sign-in | Remove loginOverrides entry | Set entry to true | Set entry to false |

When an app is excluded, disable startup controls and flag incompatible overrides for resolution. Exclusion never requests an uninstall. Keep required services separate from user startup. Flag unsupported startup controls. Show an explicit override even when it equals today's default.

## Data and implementation

- Use the milestone 1 planner and schemas for all defaults, dependencies and validation. Keep the UI separate from Windows-specific operations. Select the UI framework after testing local use on Windows and development from Linux.
- Read existing version 1 profiles without rewriting them. Before adding new settings, define a versioned, allowlisted settings override object. Missing keys inherit shared values. Preserve explicit false and zero values. Show a migration diff before saving. Open unsupported versions read-only.
- Keep shared defaults read-only in the first release. A later shared editor must show all affected computers before save. Never copy local site data into a tracked profile.
- Validate the profile name and restrict output to a file within profiles. Block collisions regardless of case. Check for external edits before saving. Write a temporary file, validate it, then replace atomically. Preserve the original on failure. Avoid changes to unrelated keys or formatting.
- Run on demand as a standard user. Require no background service. Support local save and preview without a network or Git checkout. Explain disabled Git actions on USB or cached copies.

## Git controls

- Show the repository, current branch, remote destination and changed paths. Use the installed Git client and its credential helper. Keep tokens out of files, logs and displayed URLs.
- Commit only selected, reviewed profile paths with a user-editable message. Preserve unrelated staged and unstaged changes. Block conflicts and partially staged target files. Never stage the whole working tree.
- Show every outgoing commit and its changed paths before push, including earlier local commits. Block unexpected private files. Require an explicit destination and confirmation. Never force-push, auto-merge, discard work or silently publish on save.
- Keep the local commit on network or authentication failure. Offer retry. If the remote has advanced, explain how to reconcile in Git and refresh the preview.

## Acceptance tests

- [ ] Load all three profiles and verify that GUI and command-line plans match. Open and close without changes. Confirm a clean Git diff.
- [ ] Copy a profile, change long paths and Discord startup, save offline and reopen. Confirm that the source profile and common defaults are unchanged.
- [ ] Change an inherited default in a fixture. Verify that inherited fields follow it and explicit overrides persist. Reset an override and verify inheritance.
- [ ] Reject a duplicate name, invalid setting, conflicting drive and external file change without data loss. Show useful errors for missing private inputs.
- [ ] In a disposable repository, stage an unrelated file. Commit only the new profile. Verify that the unrelated file remains staged. Push to a temporary local remote and compare commits.
- [ ] Simulate a rejected push and verify that the saved file and local commit survive. Verify that no action modifies Windows or starts a scheduled task.
