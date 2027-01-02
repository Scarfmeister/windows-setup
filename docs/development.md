# Development and validation

Run from a trusted checkout as a standard user. Use the [README setup](../README.md). The launcher uses the ignored build environment. To see exceptions in a console or open another data folder, run the module directly.

~~~powershell
.\build\venv\Scripts\python.exe -m editor
.\build\venv\Scripts\python.exe -m editor "D:\Fixture"
~~~

## Design

The planner uses native PowerShell. Plan.ps1 formats the response and sets the exit code. Planner.psm1 resolves a profile. Validation.ps1 validates JSON before duplicate keys can disappear during conversion. The schema table supplies types, enums and ranges. The planner has no application or Windows inspection backend.

The editor uses PySide6 Essentials and Python. Qt supplies sortable multi-selection tables, native keyboard handling, scaling, dialogs and offscreen tests. WPF would integrate well with Windows but constrain Linux development. A web UI adds browser and local transport lifecycle management. Tk has fewer dependencies but needs more custom table work. Qt has a larger installation footprint. It runs only while open. Linux requires pwsh and a Qt display environment. Linux has not been validated here.

editor/model.py sends ASCII-escaped JSON drafts over stdin to the bundled Plan.ps1. It prefers pwsh and falls back to powershell. The selected setup folder contributes data only. No Python resolution engine exists. editor/window.py coordinates worker threads and review. editor/views.py supplies reusable controls. editor/repository.py invokes the installed Git client using argument lists. editor/gitview.py keeps publication independent of saving.

See the [settings catalog reference](settings-catalog.md) for the schema join, synthetic targets and a worked example. The editor owns a serialized PowerShell preview session over anonymous stdin/stdout pipes. Each line is one JSON batch. Closing stdin ends the process. Only the loaded code and catalog are reused. Every preview resolves fresh values. Restart after editing installed planner or resource files. Saves and publication validation use separate planner invocations. No service, listener or external search is required.

## Tests

Use Pester 3.4.0 for the commands below. Run the unqualified Invoke-Pester command in a PowerShell 7 session with Pester available.

~~~powershell
python tests/check.py
powershell.exe -NoProfile -Command "Invoke-Pester ./tests -EnableExit"
.\build\venv\Scripts\python.exe -m unittest discover -s tests -v
Invoke-Pester ./tests -EnableExit
python -m editor.help
.\build\venv\Scripts\python.exe tests/catalog_scale.py
~~~

Pester copies configuration to TestDrive. It checks repeated plans, snapshots file contents, guards against mutation commands, checks migration and validates error and JSON contracts. Qt tests use the offscreen platform. Set $env:EDITOR_SCREENSHOTS='1' before running to save captures under build/screens. Git tests require local Git subprocess transport. They use disposable repositories, local paths and fixture identities. Authentication errors are simulated. No test requires a GitHub account or a live Windows deployment.

For manual acceptance, open a disposable copy of config, profiles and sandbox. Exercise both themes and several display scales. Check Ctrl+K, Alt+Left, Alt+Right, Alt+1 through Alt+9, Ctrl+F, multi-select, Ctrl+Z, Ctrl+Y, Ctrl+S and F5. Check Review before saving. Compare the source and common files afterward. Use a disposable clone with a local bare remote for Git write testing.

The scale test adds 500 hypothetical Booleans to a temporary checkout and launches the real editor offscreen. It reports startup, page round trip, global and page search, repeated edit, switch and cold planner timings. It measures peak editor working set on Windows, excluding the child PowerShell process. Treat timings as local observations. Run without parallel suites for a clearer comparison.

## Troubleshooting

- Missing Qt or launcher failure. Recreate build\venv using a supported 64-bit Python and install the pinned requirements. Use the console command for diagnostics.
- Blocked scripts. Use a trusted checkout and a PowerShell host permitted by local policy. Do not relax machine policy for this tool.
- Invalid input. Follow Review messages. Undo an invalid draft if no effective preview is available. For a malformed file, fix the JSON externally and reopen. A missing local site file is normal.
- Stale save. Reopen after external profile edits or save a copy. Use Refresh preview for changed shared defaults. Avoid concurrent writers during replacement. A rename creates the destination before removing the old file. A crash can leave both names.
- Git unavailable. Local editing works without metadata. Open the checkout root to enable Git. Configure an author identity separately if local commits fail. Check the installed credential helper outside the editor. Refresh after reconciling changes manually. Review outgoing again to retry.
- Publishing is restricted to profiles, the approved shared configuration files and the en-US help allowlist. A development branch with code changes must go through separate code review. Never use the editor to publish deployment media or private data.

## Shared editor validation

Run python -m editor.help for coverage. Use the virtual environment Python to run tests/capture_editor.py for a native Windows session with temporary synthetic computers. Images go to build/milestone-1d. No production private inputs are used.

The editor passes structured batches through Plan.ps1 -Workspace. Each request uses the same Resolve-Plan routine as the CLI. Only the template skips machine roles. The Python workspace stores separate drafts, builds file diffs and presents PowerShell impact reports. Private inputs stay in memory until a local save. Public Git selection validation uses committed content plus the selected files. No unselected working change can satisfy a required reference.

The transaction verifies file baselines, writes temporary files and replaces each destination atomically. A reported write failure triggers reverse-order restoration if destinations are still unchanged. This is process-level rollback. Sudden power loss or competing writers can require manual recovery. Check the working tree before retrying and keep separate protected backups of private inputs.

### Before deployment

Before milestone 2, check mixed-monitor scaling, establish disposable VM baselines, define observed-state and redaction contracts, and test idempotence and recovery. Keep Windows inspection, application and verification outside the planner.
