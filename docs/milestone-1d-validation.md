# Milestone 1D acceptance record

The baseline was commit 4a81b0c. Before editing, the planner resolved a disposable copy of config, profiles and sandbox without local data. The final comparison used the same inputs. The three computer plans came from Plan.ps1 -Format Json. Default used a template request through the workspace interface. Removing only the new top-level assessment from each final result gave exact equality for every pre-existing field, including warnings, errors, application metadata and readiness where present.

The matching SHA-256 fingerprints below use Python json.dumps(result, sort_keys=True, separators=(",", ":")).encode("ascii") on each plan without assessment. They document this comparison. Future intentional inventory or configuration changes will naturally change them.

| Plan | Matching digest |
| --- | --- |
| Default | 21311d79bf18d0d8431030be652e7ad411f24ed6d1926bce0ac5665a81ef7181 |
| TheCommandScarf | 92fe60152a6c0af1dc9feb117cd3c2d9da1e294e8ca060fb77cc17961783d284 |
| TheDeskScarf | e55825369c87f4bd200e406008a8a4e2b90c4dd10a2893bd889187e0ed805e05 |
| TheMobileScarf | 7190af086e6d787508fd08c103a09208aee9a4cdfeff3d7e68200921a90724d6 |

## Automated and visual checks

- Configuration check passed. All 89 settings, 42 application records, 17 pages and 40 registered common controls had help. No orphan entries were reported.
- All 26 Python and Qt tests passed, including disposable Git operations. All 11 Pester tests passed in each of Windows PowerShell 5.1 and PowerShell 7.
- Native Qt Windows captures used synthetic profiles and a device pixel ratio of 2.5. Tested 940x620, 1366x768, 1920x1080 and 3440x1440 logical windows with both themes across the session. Large windows were rendered using minimum sizes and captured from widgets. This does not verify physical multi-monitor transitions.
- The production catalog has no verified Windows support declarations. All 89 entries need compatibility review or a determination that the setting is independent of Windows. The Command profile returned 89 unknown. Desk and Mobile each returned 85 unknown and four inapplicable volume details. Default returned 80 unknown and nine inapplicable computer or volume fields.

## Scale fixture

Run the [development commands](development.md) to repeat these checks. A standalone run with 500 extra settings on General gave 589 total settings. The test changed schema, help, shared data and catalog only in the disposable checkout. It selected the last added setting through global search, changed it through a three-state checkbox, checked review output, and evaluated synthetic supported and unsupported targets.

| Measurement | Observed |
| --- | ---: |
| Startup through first preview, including imports and help coverage | 4301 ms |
| Navigation round trip, median of 3 | 74.9 ms |
| Global search, median of 10 | 1.6 ms |
| Filter and clear, median of 5 | 68.1 ms |
| Repeated edit through validated preview, median of 3 | 1496.7 ms |
| Profile switch | 614.1 ms |
| Cold PowerShell validation and resolution, median of 2 | 3687.1 ms |
| Peak editor process working set | 76.2 MiB |

These are single-machine measurements. The UI locks editing while a preview is in flight. The next optimization target is the cost of resolving both saved and proposed configurations for large drafts. Keep impact comparisons in PowerShell and avoid caching stale local input.
