# Settings catalog v1

[planner/catalog.json](../planner/catalog.json) joins the [schema](../planner/schema.json), [English help](../resources/help/en-US/) and editor routes. It contains no desired values. Keep one record per setting. The JSON object key is the stable ID, configuration path, schema reference and help key. Change a label in help without changing the ID. A path rename needs a migration.

The installed planner validates the catalog on import. The installed editor reads the same files. An alternate data root supplies values only. Validation and rendering use different code because PowerShell must work without Qt or Python. A closed vocabulary of data types allows new ordinary settings to reuse the existing planner and widgets.

## Namespaces

| Prefix | Schema and value source | Editor |
| --- | --- | --- |
| windows, maintenance, network, media | Same schema branch and config file, then sparse profile settings | Reusable settings table |
| machine | Role fields of schema.profile, stored directly on the computer | Table with two-state role controls and a structured volume editor |
| volume | schema.volume under the optional computer storage object | Fields of the existing volume form |
| site | schema.site in ignored common and computer files | Private form. Prompt choices are per field |

Document versions, computer names and the add, exclude and loginOverrides containers belong to file and application management. The separate inventory defines application IDs. A setting that selects one installed application uses inventory true. This checks the effective selection without adding software. Application-specific dependencies and PowerToys checks remain in the planner.

## Metadata

The root has integer version 1, pages and settings. JSON order controls sidebar order. Each page key starts with a lowercase letter and contains only lowercase letters, digits and hyphens. Supply title and category. A unique optional shortcut from 1 to 9 binds Alt plus that digit. Applications, private, readiness, review and Git have dedicated widgets. Other pages must have settings. Category comes from the page. Section is local to a page.

| Setting property | Meaning |
| --- | --- |
| page, section, order | Required page ID, section label and nonnegative integer. Default table order is ascending with file order breaking ties. Click a column to sort. |
| units | Optional display text for a quantity. The schema owns its numeric limits. |
| storage | shared by default, computer for machine and volume, private for site |
| inherit | Defaults to true. Set false on fixed, computer and private fields. This describes editable computer overrides. A fixed policy still comes from the shared file. |
| scope | machine, user or unknown. This describes the planned effect separately from where a value is stored. |
| inventory | Optional Boolean for shared text values referencing a selected app ID |
| appliesWhen | A public Boolean ID. A false gate makes the setting not applicable and preserves its desired value. |
| requires, conflicts | Arrays of public Boolean IDs. When the declaring Boolean is true, all requirements must be true and all conflicts false. These are validation errors. |
| support | Unknown by default. Other states are Supported, Unsupported, Conditional and Not applicable. |
| editions, minBuild, maxBuild, hardware | Optional constraints on a Supported declaration. Supply exact edition names, inclusive positive integer bounds and required capability names. |
| administrator | required, review, none or unknown |
| restart, signOut | required, possible, none or unknown |
| risk | low, medium, high or unknown |
| reversibility, recovery | yes, no, limited or unknown, with optional plain text recovery notes |
| audit, drift | Optional Boolean eligibility and ignore, report or review. Absence makes no audit commitment. |
| deployment, verification | Independent values missing (default), planned or implemented. No providers ship in this milestone. |

Unknown requirements stay unknown. Catalog risk and review labels express project policy. Existing broad CLI restart and administrator summaries remain for older clients. They do not prove that any specific Windows action has been tested.

## Validation and target facts

[Catalog.ps1](../planner/Catalog.ps1) checks schema coverage, exact spelling, page and help references, required metadata, ranges, enum uniqueness, dependency targets and cycles. It rejects contradictory direct requirements, self references, unsafe expression syntax, unknown properties and storage mismatches. Shared dependencies cannot read computer fields. No dependency reads private values. Missing or orphaned setting and page help blocks planning. Run the help report for application and interface coverage too.

The schema accepts bool, fixed true or false, text, path, segment, computer, integer ranges such as 1..168, pipe-separated alternatives, fixed strings prefixed with =, list, empty, sandbox, hours, drives and volume. Private and nested rules include unc, nullable, reference, accounts, cidrs, folders and letter. See [value constraints](schema.md). An hours pair holds local start and end hours. Drives are one mapping. Lists and maps replace as a unit.

Only synthetic requests supply target facts. For example, pass the following request inside the requests array to Plan.ps1 -Workspace over stdin.

~~~json
{"template": true, "target": {"edition": "Lab", "build": 3, "hardware": ["Example"]}}
~~~

A known mismatch returns Unsupported. Missing evidence for a declared restriction returns Conditional. An empty supplied hardware list explicitly lacks all capabilities. The absence of a support declaration returns Unknown. The planner never infers the target from the local OS or desired edition. Inactive gates, absent volumes and computer-only settings on Default can return Not applicable. Compatibility is advisory and separate from readiness, dependency errors and provider availability. Verify future declarations against vendor documentation and disposable edition/build fixtures. Record evidence and test boundary cases before declaring support.

The public assessment maps each ID to source and compatibility. Private entries expose only their classification and applicability. The editor joins assessments to static notes. In a workspace batch, impactPrevious true requests previous and proposed public values against the immediately preceding plan. Supply both shared documents to include masked changes and inventory metadata. PowerShell computes this report. Saving a shared draft checks each computer separately.

## Worked example outside production

Use a temporary checkout. This example is fictional. It is the first of 500 options generated by [the scale test](../tests/catalog_scale.py).

1. In planner/schema.json add the following member under windows.

~~~json
"example000": "bool"
~~~

2. In config/windows.json add the corresponding shared value.

~~~json
"example000": false
~~~

3. In planner/catalog.json add a member to settings. The Lab restriction exists solely to exercise fixture handling.

~~~json
"windows.example000": {
  "page": "windows",
  "section": "Example",
  "order": 1000,
  "support": "Supported",
  "editions": ["Lab"],
  "minBuild": 2
}
~~~

4. In resources/help/en-US/windows.json add the matching record.

~~~json
"windows.example000": {
  "title": "Example option 0",
  "short": "Synthetic test preference.",
  "tooltip": "Use the test preference to measure catalog performance."
}
~~~

5. Restart the editor. Search for windows.example000 with Ctrl+K. Default shows an unchecked box. A computer initially shows a partial box and effective No. Check it and review the change. A version 2 computer with no other overrides now has this settings member.

~~~json
"settings": {"windows": {"example000": true}}
~~~

Run python -m editor.help and plan the fixture. With no target facts the result is Conditional. Lab build 3 returns Supported. A different edition returns Unsupported. No custom editor code is needed. Adding a required shared field to a distributed schema also requires updating existing shared data copies or providing a compatible migration.

## Extending the interface

- To add a page, define its ID, title and category in pages. Add title, short and tooltip under that ID in pages.json. Assign at least one setting. The editor builds the tree, route, search results and grid automatically.
- To add a category, give its first page a new category label. Equal labels group pages. Relabeling a group resets that group's local expansion preference.
- For a new structured type, add the rule to Assert-Rule and Assert-Shape. Supply one reusable form in editor/views.py and register it in ValueDialog construction and submission. Follow StorageForm for mapping and field focus. Keep cross-setting validation in PowerShell. Add parse, interaction, save, reopen and redaction tests.
- Future providers should register reviewed functions in trusted code against approved IDs. Validate the ID and typed input, check applicability, and separate inspection, execution and verification. Never interpret metadata as command text, module paths or provider names. An implementation label alone grants no authority.
