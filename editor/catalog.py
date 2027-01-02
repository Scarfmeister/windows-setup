"""Presentation of the installed catalog joined to planner assessments."""
from html import escape
from .help import SETTINGS, entry, group_for, example
from .views import display


def summary(path, assessment):
    meta = SETTINGS[path]
    status = assessment.get(path, {})
    lines = [
        ("Scope", meta.get("scope", "unknown")), ("Compatibility", status.get("compatibility", "Unknown")),
        ("Administrator", meta.get("administrator", "unknown")), ("Restart", meta.get("restart", "unknown")),
        ("Sign out", meta.get("signOut")), ("Risk", meta.get("risk", "unknown")),
        ("Reversible", meta.get("reversibility", "unknown")), ("Recovery", meta.get("recovery")),
        ("Requires", meta.get("requires")), ("Conflicts", meta.get("conflicts")),
        ("Applies when", meta.get("appliesWhen")), ("Inventory", "Selected app required" if meta.get("inventory") else None),
        ("Editions", meta.get("editions")), ("Minimum build", meta.get("minBuild")),
        ("Maximum build", meta.get("maxBuild")), ("Hardware", meta.get("hardware")),
        ("Audit", meta.get("audit")), ("Drift", meta.get("drift")),
        ("Deployment", meta.get("deployment", "missing")), ("Verification", meta.get("verification", "missing")),
    ]
    return "   ·   ".join(f"{key}  {display(value)}" for key, value in lines if value is not None)


def detail_html(path, assessment, values):
    record = entry(group_for(path), path)
    meta = SETTINGS[path]
    blocks = [f"<h3>{escape(record.get('title', path))}</h3>", escape(path),
              f"<p>{escape(meta['section'])} &nbsp; / &nbsp; {escape(meta.get('storage', 'shared'))}</p>"]
    for key in ("short", "extended", "tooltip"):
        if record.get(key):
            blocks.append(f"<p>{escape(record[key])}</p>")
    if example(path):
        blocks.append("<p>" + escape(example(path)).replace("\n", "<br>") + "</p>")
    for key, value in values:
        blocks.append(f"<b>{escape(key)}</b> &nbsp; {escape(value).replace(chr(10), '<br>')}<br>")
    for key in ("benefits", "limitations", "dependencies", "related", "administrator", "restart", "links"):
        value = record.get(key)
        if value:
            items = value if isinstance(value, list) else [value]
            blocks.append(f"<p><b>{key.title()}</b><br>" + "<br>".join(map(escape, items)) + "</p>")
    blocks.append("<h4>Planning only</h4>" + escape(summary(path, assessment)).replace("   ·   ", "<br>"))
    return "".join(blocks)


def review_text(name, changes, assessment):
    sections = ["Desired changes only. Windows has not been modified."]
    for change in changes:
        path = change["path"]
        if path in SETTINGS:
            title = entry(group_for(path), path).get("title", path)
            sections.append(f"{name}   /   {title}   /   {path}   /   {change['source']}\n"
                            f"{display(change['previous'])} → {display(change['proposed'])}\n" +
                            summary(path, assessment))
    return "\n\n".join(sections) if len(sections) > 1 else sections[0] + "\nNo catalog settings changed."
