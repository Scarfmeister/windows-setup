"""Read-only help catalogue and contributor coverage command. No Qt dependency."""
from pathlib import Path
import json
from .model import ROOT, read

RESOURCE = ROOT / "resources/help/en-US"
FILES = ("applications", "interface", "pages", "windows", "networking", "storage", "maintenance", "media")
PAGES = ("applications", "windows", "network", "maintenance", "media", "review", "git", "private", "readiness")
CONTROLS = ("Profile", "Save profile", "Save Default", "Save inventory", "Save private", "Save all",
            "Undo", "Redo", "Theme", "Set selected", "Reset startup", "Use default", "Promote",
            "Go to Default", "Compare", "Refresh", "Review commit", "Review outgoing", "Refresh preview",
            "Add", "Edit", "Duplicate", "Remove", "Categories", "Group", "Reset section", "Reset all",
            "Edit value", "Impact", "Export checklist", "Review changes", "Expand all", "Collapse all",
            "Install", "Startup", "Search", "Row display", "Category", "Profile selector", "Filters")
TEXT = {"title", "category", "short", "extended", "tooltip", "restart", "administrator"}
LISTS = {"benefits", "limitations", "dependencies", "related", "links"}


def valid(record):
    return isinstance(record, dict) and all(
        (k in TEXT and isinstance(v, str) and v.strip()) or
        (k in LISTS and isinstance(v, list) and all(isinstance(i, str) and i.strip() and
         (k != "links" or i.startswith("https://")) for i in v))
        for k, v in record.items())


def load(folder=RESOURCE):
    data, issues = {}, []
    for group in FILES:
        try:
            entries = read(folder / (group + ".json"))
        except (OSError, ValueError) as error:
            reason = "duplicate" if "Duplicate key" in str(error) else "invalid or missing"
            issues.append(f"{group} {reason} file")
            continue
        for key, record in entries.items():
            if not valid(record) or not key.strip():
                issues.append(f"Invalid {group}/{key}")
            else:
                data[group, key] = record
    return data, issues


DATA, _ = load()


def entry(group, key):
    return DATA.get((group, key), {})


def group_for(path):
    prefix = path.split(".")[0]
    if path == "machine.storage" or prefix == "volume":
        return "storage"
    if prefix in ("machine", "network", "site"):
        return "networking"
    return prefix


def hint(path):
    record = entry(group_for(path), path)
    return record.get("short") or f"Review {path} in the configuration reference."


def details(group, key):
    item = entry(group, key)
    pieces = [item.get(k) for k in ("title", "tooltip", "short", "extended")]
    for key in ("benefits", "limitations", "dependencies", "restart", "administrator", "related", "links"):
        value = item.get(key)
        if value:
            pieces.append(key.title() + "  " + (", ".join(value) if isinstance(value, list) else value))
    return "\n".join(dict.fromkeys(filter(None, pieces)))


def setting_ids(schema):
    def walk(prefix, obj):
        for key, value in obj.items():
            if key != "version":
                if isinstance(value, dict):
                    yield from walk(prefix + key + ".", value)
                else:
                    yield prefix + key
    for section in ("windows", "network", "maintenance", "media", "site"):
        yield from walk(section + ".", schema[section])
    yield from ("machine." + key for key in ("hostShare", "sshServer", "rdpHost", "storage", "localLlm"))
    yield from walk("volume.", schema["volume"])


def coverage(folder=RESOURCE, root=ROOT):
    data, issues = load(folder)
    expected = {
        "settings": [(group_for(path), path) for path in setting_ids(read(ROOT / "planner/schema.json"))],
        "applications": [("applications", key) for key in read(root / "config/applications.json")["apps"]],
        "pages": [("pages", key) for key in PAGES],
        "controls": [("interface", key) for key in CONTROLS],
    }
    stats = {}
    for section, keys in expected.items():
        missing = []
        for key in keys:
            record = data.pop(key, {})
            field = "tooltip" if section == "controls" else "short"
            if len(record.get(field, "").strip()) < 12:
                missing.append(key[1])
                issues.append(f"{section} / {key[1]} missing {field}" if record else f"Missing {section} / {key[1]}")
        stats[section] = [len(keys) - len(missing), len(keys)]
    issues.extend("Orphan " + "/".join(key) for key in data)
    return {"coverage": stats, "issues": issues}


if __name__ == "__main__":
    report = coverage()
    print(json.dumps(report, indent=2))
    raise SystemExit(int(bool(report["issues"])))
