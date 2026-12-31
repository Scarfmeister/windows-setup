"""Read-only consistency checks for the initial Windows setup inventory."""
import json
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate key {key}")
        result[key] = value
    return result


def check(condition, label):
    if not condition:
        raise ValueError(label)


data = {p.stem: json.loads(p.read_text(encoding="utf-8"), object_pairs_hook=unique)
        for folder in ("config", "profiles", "examples")
        for p in (ROOT / folder).glob("*.json")}
apps = data["applications"]["apps"]
core = {name for name, app in apps.items() if app["core"]}
net = data["network"]
example = data["ReviewPC"]
check(example["version"] == 2 and example["name"] == "ReviewPC", "Example profile")
check(example["settings"]["maintenance"]["updates"]["featureDeferralDays"] == 0, "Zero override")
check(example["loginOverrides"]["Discord"] is False, "False override")
check(set(example["add"] + example["exclude"]) <= apps.keys(), "Example references")
check(set(net["drives"]) == {"B", "L", "N"}, "Drive letters")
check(set(net["drives"].values()) <= data["site"].keys(), "Site fields")
for name in ("TheCommandScarf", "TheDeskScarf", "TheMobileScarf"):
    profile = data[name]
    check(name == profile["name"] and len(name) <= 15, name)
    add, exclude = set(profile["add"]), set(profile["exclude"])
    check((add | exclude) <= apps.keys() and not add & exclude, name)
    selected = (core | add) - exclude
    check(profile["loginOverrides"].keys() <= selected, name)
    check(profile["hostShare"] == (name == net["share"]["owner"]), name)
    if profile["hostShare"]:
        check(profile["storage"]["letter"] == "S" and not profile["storage"]["format"], name)
        check(profile["sshServer"] and profile["rdpHost"], name)
        check("Pear Desktop" not in selected and "Python Install Manager" in selected, name)
    print(name, len(selected), "applications")
for name in data["windows"]["sandbox"]["profiles"]:
    xml = ElementTree.parse(ROOT / "sandbox" / f"{name}.wsb")
    check(xml.findtext("Networking") == ("Disable" if name == "Isolated" else "Enable"), name)
    check(xml.findtext("ClipboardRedirection") == ("Enable" if name == "Development" else "Disable"), name)
    folders = xml.findall("MappedFolders/MappedFolder")
    check(len(folders) == int(name != "Internet"), name)
    if folders:
        check(folders[0].findtext("ReadOnly") == str(name == "Isolated").lower(), name)
print("Configuration checks passed.")
