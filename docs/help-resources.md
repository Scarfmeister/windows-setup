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

Use short for settings, applications and page introductions. Use tooltip for interface actions. A record may omit other fields. Missing resources fall back to configuration paths, inventory descriptions or button labels. Duplicate JSON keys invalidate the file. Invalid records are skipped.

Run **python -m editor.help** from the checkout. The command prints JSON and exits nonzero for gaps or invalid documents. It compares the schema, inventory, pages and registered common controls with the resource IDs. It checks for missing, malformed, duplicate and orphan entries. The minimum length for the required text is 12 characters. This measures presence and structure. Editorial accuracy, usefulness and coverage of individual dialog widgets still need human review.
