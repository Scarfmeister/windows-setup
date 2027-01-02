# Writing editor help

Edit [resources/help/en-US](../resources/help/en-US/) in the editor checkout. Use UTF-8 JSON. Each file is an object keyed by stable identifier. Help changes require no Python or PowerShell changes. Restart the editor after editing. An external data folder supplies configuration only.

| File | Key convention |
| --- | --- |
| applications.json | Exact inventory ID, independent of the display name |
| windows.json | windows.* setting path |
| networking.json | network.*, site.* and machine role paths |
| storage.json | machine.storage and volume.* paths |
| maintenance.json | maintenance.* paths |
| media.json | media.* paths |
| pages.json | Stable page keys, such as applications and readiness |
| interface.json | Registered control IDs such as Save profile and Set selected |

For a new application, add one record using its stable key. Retire that record when removing the application. Use the following pattern for a setting.

~~~json
{
  "windows.sandbox.enabled": {
    "title": "Sandbox / Enabled",
    "category": "Windows features",
    "short": "Include Windows Sandbox in the plan.",
    "extended": "Review mapped folders before using a launch file.",
    "tooltip": "Check virtualization support before deployment.",
    "benefits": ["Use the project's Sandbox launch files."],
    "limitations": ["This planner does not enable Windows features."],
    "dependencies": ["Virtualization support"],
    "restart": "A restart may be needed.",
    "administrator": "Future machine change.",
    "related": ["windows.sandbox.profiles"],
    "links": []
  }
}
~~~

Use plain strings for title, category, short, extended, tooltip, restart and administrator. Use string arrays for benefits, limitations, dependencies, related and links. Links are optional HTTPS references. They display as text. No code or web content is loaded. Omit unsupported claims and unknown details. Do not include real account names, addresses, tokens or site examples.

Use short for settings, applications and page introductions. Use tooltip for interface actions. [Catalog](settings-catalog.md) settings and pages require title and short. Use the exact path or page ID, independent of its display title. Include a distinct tooltip for every shipped entry. Duplicate keys invalidate a file. Planner validation rejects missing and orphaned page or setting references. Optional application and interface text can fall back to inventory descriptions or button labels.

Run **python -m editor.help** from the checkout. The command prints JSON and exits nonzero for gaps or invalid documents. It compares the catalog, inventory, pages and registered common controls with the resource IDs. It checks for missing, malformed, duplicate and orphan entries. The minimum length for the required text is 12 characters. This measures presence and structure. Editorial accuracy, usefulness and coverage of individual dialog widgets still need human review.

## Check the text in context

The application table uses the inventory description first. Keep it aligned with the short help for the bundled catalog. Hover over the name for usage advice. The description cell also shows this advice when the two summaries match. A custom description keeps its own text.

For example, describe KDE Connect as a way to transfer files between a paired phone and a PC. Use the tooltip to explain when to start it at sign-in. For a setting, explain the effect in the summary and put an example, constraint or decision in the tooltip. Private fields must never show stored credentials in help.

Run `python -m unittest discover -s tests -p test_help_text.py` to check the bundled summaries and rendered details without Qt.

## Field examples

Edit [examples.json](../resources/help/en-US/examples.json) to change the examples in the editor. Use the stable setting path, an app field such as `app.package`, or a dialog field such as `profile.name`. Use `\n` between list entries and escape each Windows backslash as `\\`. Use only synthetic paths, accounts and credential references. Never include a real secret.

Empty text fields show example text. Hover over a filled field to see its example. The setting dialog and details panel also show examples for numeric values and lists. Only the user's input becomes a setting. Close and reopen the editor after changing examples.

Run `python -m unittest discover -s tests -p test_examples.py` with the editor dependencies installed.
