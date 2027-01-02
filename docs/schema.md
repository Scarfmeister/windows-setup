# Configuration and inheritance

Use UTF-8 JSON objects. Keep keys and inventory references in their exact spelling. Duplicate keys, including case variants, are invalid. Arrays of names must contain unique nonempty strings. Unknown keys, fractional numbers, comments, trailing commas and nesting beyond 24 levels are invalid. Values are data only.

[The rule table](../planner/schema.json) is the declarative type schema for the PowerShell validator and the source of editor controls. Objects list their required fields. A leading question mark makes a field optional. A vertical bar separates enum values. An equals sign fixes a string. Two dots denote an inclusive integer range. The true and false rules fix a Boolean. The bool rule accepts either value. Empty requires an empty array.

The [catalog reference](settings-catalog.md) describes the version 1 catalog. It references each setting by its stable path and supplies navigation, dependencies, scope and compatibility metadata. It has its own version independent of the data files. The catalog adds no default values and requires no migration.

## Files

| Path | Version and meaning |
| --- | --- |
| config/applications.json | 1. The sole inventory. Keys in apps are stable IDs. Rename only with all references. |
| config/windows.json | 1. Edition, Explorer menu, long paths, PDF reader, startup, features, Sandbox, Python, PowerToys, privacy, removal review, protections and service policy. |
| config/network.json | 1. Clients, trusted scope, authentication, sign-in drives and share. |
| config/maintenance.json | 1. Updates, audits, review, enforcement, backup and reporting. |
| config/media.json | 1. Future media source, manual disk selection, payload and protected cache. |
| profiles/NAME.json | 1 or 2. File stem must match name. Use 1–15 ASCII letters, digits and interior hyphens. Avoid device names and all-numeric names. |
| local/site.json | Optional, unversioned private inputs. Use a subset of [the example](../examples/site.json). Never track it. |

## Default and local layers

Default maps to the existing shared files. The name is reserved case-insensitively. There is no Default.json and no template deployment target. The planner exposes template resolution only through the editor batch interface. Existing profile versions keep their semantics. UI Default corresponds to the legacy Inherit choice in the machine-readable application contract. An explicit choice equal to today's default remains explicit.

Optional [private data](private-configuration.md) uses local/site.json followed by local/computers/NAME.json. Both follow the partial site rule. The optional prompt list names deferred fields. backupCredential accepts a reference only. No passwords or keys are legal fields. Preferences are outside the planner.

## Profile contract

Version 1 requires version, name, add, exclude, loginOverrides, hostShare, sshServer, rdpHost, storage and localLlm. The hostShare, sshServer, rdpHost and localLlm flags are Booleans. Storage is null for no managed volume, or a complete object with letter, label, folders and format set to false. A volume ID belongs only in local site data. These machine fields are explicit. New roles start off.

Version 2 also requires settings. Start with an empty object to retain the v1 plan. Put sparse overrides under windows, network, maintenance or media. Omitted fields inherit. Section versions cannot be overridden. Objects merge recursively except network.drives, which replaces the complete map. Arrays replace in full, including empty arrays. Explicit false and zero are retained where valid. Null is valid only for storage and nullable private values. Delete an override to inherit. See [ReviewPC](../examples/ReviewPC.json).

Opening a v1 file leaves it intact. Editing a shared setting upgrades the draft to v2. Check the migration in File diff before saving. Machine and application edits alone preserve v1. To migrate manually, set version to 2 and add an empty settings object. Compare the two plans apart from version. Removing settings and reverting to 1 is lossless only when settings is empty.

## Applications

Each record requires core, login and method. Methods are winget, vendor, portable and steam. Optional fields are displayName, category, website, description, package, update, function, requires, startupSupported and settings. Existing keys stay stable. IDs begin with a letter or number, use at most 96 characters and may also contain interior spaces, dots, underscores, plus, hash, parentheses and hyphens. A missing display name falls back to the ID. Missing category uses Other. Category has no effect on selection. Websites are HTTPS without credentials, query or fragment. Descriptions may span lines. All additions are compatible with the existing version 1 inventory. No computer migration is required. The optional function field and overlaps array remain for legacy CLI consumers. The editor uses categories and no longer requests overlap labels. Requires names direct dependencies without selecting them. Settings can link the PowerToys module list to its application. IDs, package references and installation methods need verification before future deployment.

Start from core. Include add and subtract exclude. An ID in both lists is invalid. The planner emits each inventory entry once in file order. A missing override inherits login. An explicit Boolean overrides it even if equal to today's default. Unsupported or unselected applications have no effective login action. Clear incompatible overrides. Exclusion is never removal. The separate explicitUninstall list is review-only. No services are controlled by application login.

## Dependencies and constraints

- PDF reader and Python installer must name selected inventory entries. Sandbox names must resolve to local .wsb files. Preserve shared protections. Generic service disable lists are rejected.
- Local active hours use two different integers from 0 to 23. Overnight ranges are valid. Feature deferral is 0–365 days. File backup interval is 1–168 hours. Keep backup include and exclude disjoint.
- Use uppercase drive letters except C. A mapped letter cannot match managed storage. Each mapping references one of backupUNC, commandUNC or nasUNC. Duplicate target names or resolved destinations are errors. No checks touch live disks or network paths.
- Share ownership must agree with the shared profile name, hosting flag, storage letter and any supplied commandUNC. Coordinate changes to the shared owner outside this editor.
- Use explicit private IPv4 or unique-local IPv6 CIDRs and named accounts. Empty arrays leave dependent access unresolved. Wildcards and invalid scopes are errors. Missing UNC values block only the affected drives and backup. Missing storageVolumeId blocks storage. No site values are serialized into plans.
- Treat free text as public configuration. Never put credentials, private identifiers or private paths into tracked files.

## Output

The JSON plan contains profile, version, machine, settings, overrides, applications, selected, excluded, removalReview, overlaps, futureAdministrator, possibleRestart, errors, warnings, unresolved, readiness and assessment. Assessment adds a source and compatibility status per catalog ID. It never contains site values. Readiness contains status, remaining and sanitized requirement items. Each application includes its stored choices and effective selected and login Booleans. Comparison adds compare and differences with path, from and to. List mode returns profiles and diagnostics. Schema errors can return diagnostics alone. Reboot and administrator information describes future requirements only. Static validation cannot establish host readiness, package provenance or access.
