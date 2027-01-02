# Computer profile editor

The editor changes configuration files and performs explicit Git operations. No Windows changes or deployment run here. Follow [setup](../README.md) and launch Editor.cmd. Use Ctrl+O to select a trusted setup folder with config, profiles and sandbox. A plain folder works offline.

## Navigation and details

Expand a sidebar section by clicking the heading or using its disclosure arrow. **Ctrl+K** searches pages, paths, titles, sections, application names and categories, descriptions and tooltip text locally. Use the arrow keys and Enter to open a match. Escape dismisses the results. Selecting a field clears filters that would hide it. A computer-only result from Default returns to the most recent computer. Private searches use labels only. Search for a volume field to open the structured storage dialog.

**Alt+Left** and **Alt+Right** move through page history. **Alt+1** through **Alt+9** open Applications, General, Networking, Auditing and reporting, Setup media, Review changes, Git, Private configuration and Installation readiness respectively. **Ctrl+F** filters the active settings or application table.

Select a setting to see **Details**. Drag the divider to resize the panel or uncheck Details to hide it. The table moves secondary information into the panel at narrow widths. Expand rows to read long values and descriptions. The last page, sidebar groups and panel layout are local preferences. See the [catalog reference](settings-catalog.md) for the meaning of support and implementation labels.

## Default and computers

Default is first in the selector. It is a shared template backed by the five config files. It has no parent, deployment identity, private fields or machine roles. A computer retains its own name, storage layout, local model role and host settings. Switching keeps all drafts in memory. A warning protects drafts when closing or replacing the workspace.

| Checkbox | Computer | Default |
| --- | --- | --- |
| Partial | Follow Default, including future changes | Unavailable |
| Checked | Explicit Yes | Shared Yes |
| Empty | Explicit No | Shared No |

Click a checkbox or press Space. The Choice, Effective, Default and Source columns distinguish a matching explicit override from a shared choice. Fixed policies cannot be toggled. Machine-only fields have no shared parent. Double-click other values or press Enter. Edit lists one entry per line, update hours with two number controls, and mappings and volumes with labeled forms.

Use **Overrides only** to find all explicit settings. **Different from Default** compares effective values. Select multiple Boolean settings for bulk changes. **Use default** resets selected choices. **Reset section** resets shared choices on the current page, including filtered rows. **Reset section** and **Reset all** require confirmation and preserve machine fields. **Go to Default** keeps the current draft. **Promote** copies selected effective choices into Default and leaves the original overrides explicit. For apps, choose Install or Startup in the bulk selector before promotion.

Ctrl+N creates a computer. Ctrl+D duplicates. Ctrl+Shift+S saves a copy under a new name. Copies clear storage, share overrides and inbound roles. F2 prepares a rename. Resolve share ownership and private computer files separately before renaming. F5 reopens the active draft. Ctrl+I imports a uniquely named profile. Ctrl+E exports the public plan. Ctrl+Z and Ctrl+Y apply to the active computer or Default history. Private edits have separate local forms.

## Applications and inventory

On a computer, **Install** and **Startup** are independent. Yes adds a stable ID, No excludes it, and Default removes both overrides. Startup choices set or clear loginOverrides. An excluded app has no effective login action. Reset startup clears stale choices. Login does not control services. Select several rows and use Set selected for bulk changes.

On Default, use **Add** or **Duplicate**. Enter a unique display name. The editor generates a permanent ID, removes spaces and unsupported punctuation and adds a numeric suffix for collisions. Renaming an app keeps all references intact. Type a new category or use **Categories** to combine labels. Sort or group by category to compare similar apps. Keep [application help](help-resources.md) synchronized with inventory keys.

For **winget**, select **Find packages** to search the WinGet community source with the display name and internal ID. This optional lookup can contact the source. Select a matching ID or type one yourself. Check the publisher before saving. Search results do not overwrite manual input. Unavailable WinGet, truncated rows and unfamiliar output formats can require manual entry. Other install methods disable the field. Saving a change away from WinGet drops its package ID.

Choose **Requires** to add an existing app to the dependency list. **Remove** drops only the requirement. Select required apps separately in each affected profile.

Choose **Automatic**, **Check at app launch** or **Manual** for vendor and portable apps. WinGet adds **WinGet** as an update option. Steam always uses **Handled by Steam**. Leave an unknown method unspecified until verified. The update choice documents intended behavior. It does not configure the app or start it at Windows sign-in.

Use **Remove** only to retire a shared inventory record. Review and clear dependent profile and inventory references explicitly first. Review impact before saving. Excluding an application changes one computer's desired selection. Removing a record changes availability across computers. Neither operation uninstalls software.

Use Ctrl+F to search the current table. Alt+1 through Alt+9 navigate the sidebar. Click a column header to sort. Group creates collapsible category headers. Turn grouping off to sort across categories. Use Ctrl+L or Toggle row for individual expansion. Choose Compact, Comfortable or Expanded and drag column borders as needed. Theme, density and grouping are saved locally when closing.

## Review and save

Use **Planning notes** in Review and the shared impact dialog to see changed settings, masked overrides, scope, compatibility, risk, recovery limits and missing providers. No Windows action has run. Use Review to inspect public diffs, validation, explicit choices and resolved settings. Compare includes Default and other computer drafts. Use **Impact** to preview shared changes against saved computer files. The table includes old and proposed effective values, overrides and shared metadata. Effective changes only hides masked or metadata-only rows. Save all evaluates the proposed computer drafts together with the new shared values.

Ctrl+S saves the current public scope. **Save Default** includes shared settings and inventory. **Save inventory** isolates the catalog. **Save profile** writes one computer. **Save private** writes pending site and computer inputs. **Save all** includes all drafts. Use it for dependent changes. Individual saves validate against the other saved files. Operations check for external changes and block invalid combinations. Files use two-space UTF-8 JSON and preserve existing CRLF endings. Shared-only saves leave computer files untouched.

See [private inputs and readiness](private-configuration.md) for deferred fields and checklist export.

## Git controls

Refresh reads local status. The sidebar uses locally cached remote references. Select saved public paths, including both sides of a rename. Review commit validates the selected configuration over HEAD and shows the diff. Enter a message and confirm Commit locally. Resolve conflicts or partial staging outside the editor. Unrelated staged and unstaged files remain untouched.

Choose the destination and branch. Review outgoing checks published history and lists each outgoing commit and changed path. Confirm Push listed commits separately. No automatic merge, force or discard occurs. A failed push retains local history. Reconcile upstream changes externally and refresh before retrying. Git handles its own authentication. The editor permits computer profiles, the five shared JSON files and the eight approved en-US help files. Use separate review for code, media and other paths.

## Milestone 1B verification

The automated suite exercises two-state and three-state choices, explicit matching overrides, category grouping, 300 wrapped rows, private exclusion, prompt and reference redaction, readiness states, transactional rollback, Git path selection and saved defaults. See [development](development.md) for the commands and synthetic native screenshot walkthrough.

## Acceptance tests

- [x] Load all three profiles and verify that GUI and command-line plans match. Open and close without changes. Confirm a clean Git diff.
- [x] Copy a profile, change long paths and Discord startup, save offline and reopen. Confirm that the source profile and common defaults are unchanged.
- [x] Change an inherited default in a fixture. Verify that inherited fields follow it and explicit overrides persist. Reset an override and verify inheritance.
- [x] Reject a duplicate name, invalid setting, conflicting drive and external file change without data loss. Show useful errors for missing private inputs.
- [x] In a disposable repository, stage an unrelated file. Commit only the new profile. Verify that the unrelated file remains staged. Push to a temporary local remote and compare commits.
- [x] Simulate a rejected push and verify that the saved file and local commit survive. Verify that no action modifies Windows or starts a scheduled task.
