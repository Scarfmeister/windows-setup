"""Drafts, planner-backed impact reports and recoverable multi-file saves."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from .model import Document, HIDDEN, atomic, decode, difference, names, plan, target

SHARED = ("applications", "windows", "network", "maintenance", "media")
DEFAULT = "Default"


def encode(value, original=b""):
    text = json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    return text.replace("\n", "\r\n" if b"\r\n" in original else "\n").encode()


def local_file(root, relative, *, writing=False):
    path = root / "local" / relative
    if path.resolve() != path or path.is_symlink() or not path.is_relative_to(root / "local"):
        raise ValueError("Private files require a local directory without links.")
    if writing and (root / ".git").exists():
        try:
            def git(*args):
                return subprocess.run(["git", *args], cwd=root, capture_output=True,
                                      timeout=8, creationflags=HIDDEN).returncode
            rel = path.relative_to(root).as_posix()
            if git("check-ignore", "-q", "--", rel) or git("ls-files", "--error-unmatch", "--", rel) != 1:
                raise ValueError("Private save blocked. Ensure /local/ is ignored and untracked.")
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError("Cannot verify Git exclusion of private files.") from None
    return path


def contents(path):
    if path.resolve() != path or path.is_symlink():
        raise ValueError("Linked configuration paths are unsafe.")
    return path.read_bytes() if path.exists() else None


def transaction(changes, verify):
    """Compare all baselines, then replace each file atomically. Roll back on failure."""
    done = []
    def replace(path, old, new):
        def check(tmp):
            if contents(path) != old or tmp.read_bytes() != new:
                raise ValueError("External modification. Review the files again.")
        if new is None:
            if contents(path) != old:
                raise ValueError("Source changed during rename.")
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic(path, new, check, old is not None)
    verify()
    try:
        for path, (old, new) in changes.items():
            replace(path, old, new)
            done.append(path)
    except Exception:
        failed = False
        for path in reversed(done):
            old, new = changes[path]
            try:
                replace(path, new, old)
            except Exception:
                failed = True
        if failed:
            raise ValueError("Rollback interrupted by a conflicting edit. Inspect saved files before retrying.") from None
        raise ValueError("Save cancelled. Check permissions and external edits. Previous contents restored.") from None


def shared_app(data, ident, record):
    apps = data["settings"]["applications"]["apps"]
    if record is None:
        del apps[ident]
    else:
        if any(key != ident and key.casefold() == ident.casefold() for key in apps):
            raise ValueError("Duplicate application ID.")
        apps[ident] = record


def shared_choices(data, ids, field, choice):
    if choice not in ("Yes", "No"):
        raise ValueError("Default has no parent.")
    for ident in ids:
        data["settings"]["applications"]["apps"][ident]["core" if field == "Install" else "login"] = choice == "Yes"


def reset(data, section=None):
    if section in (None, "applications"):
        data.update(add=[], exclude=[], loginOverrides={})
    if section is None and "settings" in data:
        data["settings"] = {}
    elif section:
        data.get("settings", {}).pop(section, None)


def resolve(root, requests):
    result = plan(root, {"requests": requests}, workspace=True)
    if len(result.get("plans", [])) != len(requests):
        raise ValueError("Planner could not validate the draft.")
    return result["plans"]


def app_references(app_id, shared, profiles):
    refs = []
    for name, pc in profiles.items():
        for key in ("add", "exclude", "loginOverrides"):
            if app_id in pc[key]:
                refs.append(f"{name} / {key}")
    for name, cfg in [(DEFAULT, shared)] + [(k, p.get("settings", {})) for k, p in profiles.items()]:
        windows = cfg.get("windows", {})
        if windows.get("pdfReader") == app_id or windows.get("python", {}).get("installer") == app_id:
            refs.append(f"{name} / Windows")
    catalog = shared["applications"]
    for key, record in catalog["apps"].items():
        if app_id in record.get("requires", []):
            refs.append(f"{key} / requires")
    if app_id in catalog["explicitUninstall"]:
        refs.append("Removal review")
    return refs


def changed_leaves(old, new, prefix=""):
    for key in sorted(old.keys() | new.keys()):
        a, b = old.get(key), new.get(key)
        path = prefix + key
        if a == b:
            continue
        if isinstance(a, dict) and isinstance(b, dict) and key != "drives":
            yield from changed_leaves(a, b, path + ".")
        else:
            yield path, a, b


def impact(name, before, after, old, new):
    """Compare resolved results and retain masked changes, even for equal overrides."""
    if not before.get("settings") or not after.get("settings"):
        return
    for path, _, _ in changed_leaves({k: old[k] for k in SHARED[1:]}, {k: new[k] for k in SHARED[1:]}):
        a, b = before["settings"], after["settings"]
        for part in path.split("."):
            a, b = a[part], b[part]
        yield name, path, a, b, "Override" if path in after["overrides"] else DEFAULT
    left = {r["id"]: r for r in before["applications"]}
    right = {r["id"]: r for r in after["applications"]}
    for ident in sorted(left.keys() | right.keys()):
        a, b = left.get(ident, {}), right.get(ident, {})
        for field, effective, default in (("install", "selected", "core"), ("startup", "login", "defaultLogin")):
            if a.get(default) != b.get(default) or a.get(effective) != b.get(effective):
                source = DEFAULT if b.get(field, "Inherit") == "Inherit" else "Override"
                if field == "startup" and b and not b["selected"]:
                    source += " / not selected"
                yield name, f"{ident} / {field}", a.get(effective), b.get(effective), source
        first = old["applications"]["apps"].get(ident, {})
        second = new["applications"]["apps"].get(ident, {})
        for key in sorted((first.keys() | second.keys()) - {"core", "login"}):
            if first.get(key) != second.get(key):
                yield name, f"{ident} / {key}", first.get(key), second.get(key), "Shared metadata"


class Defaults(Document):
    def __init__(self, root):
        self.files = {key: root / "config" / f"{key}.json" for key in SHARED}
        self.raws = {key: contents(p) for key, p in self.files.items()}
        settings = {key: decode(raw) for key, raw in self.raws.items()}
        super().__init__(root, dict(name=DEFAULT, version=2, settings=settings), root / "config")

    @property
    def changed(self):
        return [k for k in SHARED if self.saved["settings"][k] != self.data["settings"][k]]

    def diff(self):
        return "".join(difference(self.raws[k], encode(self.data["settings"][k], self.raws[k]),
                                  f"config/{k}.json", f"config/{k}.json") for k in self.changed)

    def save(self, reviewed=None):
        raise ValueError("Use a reviewed shared save.")


class Workspace:
    def __init__(self, root):
        self.root = root
        self.default = Defaults(root)
        self.docs = []
        self.private = {}
        self.private_raw = {}

    @property
    def shared(self):
        return self.default.data["settings"]

    @property
    def private_dirty(self):
        return [key for key, data in self.private.items()
                if data != decode(self.private_raw[key] or b"{}")]

    @property
    def dirty(self):
        return bool(self.default.dirty or self.private_dirty or any(d.dirty for d in self.docs))

    def local(self, key):
        if key not in self.private:
            try:
                raw = contents(local_file(self.root, key))
                self.private[key] = decode(raw or b"{}")
                self.private_raw[key] = raw
            except Exception:
                raise ValueError("Invalid private document. Check local JSON outside the editor.") from None
        return self.private[key]

    def get(self, name):
        if name == DEFAULT:
            return self.default
        for doc in self.docs:
            if doc.data["name"] == name:
                return doc
        return Document.open(self.root, name)

    def profiles(self, drafts=False):
        pcs = {n: Document.open(self.root, n).data for n in names(self.root)}
        if drafts:
            for doc in self.docs:
                if doc.dirty:
                    if doc.path:
                        pcs.pop(doc.path.stem, None)
                    pcs[doc.data["name"]] = doc.data
        return pcs

    def request(self, doc):
        if doc is self.default:
            return dict(template=True, shared=self.shared)
        name = doc.data["name"]
        return dict(pc=doc.data, shared=self.shared, site=self.private.get("site.json"),
                    computer=self.private.get(f"computers/{name}.json"))

    def prepare(self, mode, active=None):
        return SaveReview(self, mode, active)


class SaveReview:
    def __init__(self, ws, mode, active):
        self.ws = ws
        self.changes = {}
        self.baselines = {}
        self.diff = ""
        self.rows = []
        self.errors = []
        self.keys = [k for k in ws.default.changed if mode in ("all", "default") or
                     (mode == "inventory" and k == "applications")]
        self.locals = ws.private_dirty if mode in ("all", "private") else []
        self.docs = [d for d in ws.docs if d.dirty and (mode == "all" or (mode == "profile" and active is d))]
        old = ws.default.saved["settings"]
        shared = dict(old)
        for key, file in ws.default.files.items():
            raw = ws.default.raws[key]
            self.baselines[file] = raw
            if key in self.keys:
                shared[key] = ws.shared[key]
                self.add(file, raw, encode(shared[key], raw))
        self.names = names(ws.root)
        pcs = ws.profiles()
        for name in self.names:
            path = target(ws.root, name)
            self.baselines[path] = contents(path)
            if decode(self.baselines[path]) != pcs[name]:
                raise ValueError("Profile changed while preparing review.")
        for doc in self.docs:
            dest = doc.destination()
            if doc.read_only or (doc.path and self.baselines.get(doc.path) != doc.raw):
                raise ValueError("External edit or unsupported profile. Reopen before saving.")
            if doc.path:
                pcs.pop(doc.path.stem)
            if dest in self.changes:
                raise ValueError("Duplicate destination.")
            pcs[dest.stem] = doc.data
            self.add(dest, doc.raw if dest == doc.path else None, doc.render())
            if doc.path and dest != doc.path:
                private = local_file(ws.root, f"computers/{doc.path.stem}.json")
                if private.exists() or f"computers/{doc.path.stem}.json" in ws.private_dirty:
                    raise ValueError("Rename blocked. Move the computer's private configuration separately first.")
                self.add(doc.path, doc.raw, None)
        for key in self.locals:
            file = local_file(ws.root, key, writing=True)
            self.changes[file] = ws.private_raw[key], encode(ws.private[key])
            self.diff += f"Private local changes   {key}   (contents hidden)\n"
        if not self.changes:
            raise ValueError("No pending changes for this save action.")
        for key in ["site.json"] + [f"computers/{n}.json" for n in pcs]:
            file = local_file(ws.root, key)
            self.baselines[file] = ws.private_raw[key] if key in ws.private_raw else contents(file)
        self.verify()
        requests = []
        if self.keys:
            requests.append(dict(template=True, shared=shared))
        for name, pc in pcs.items():
            if self.keys:
                requests.append(dict(pc=pc, names=list(pcs), shared=old))
            scoped = f"computers/{name}.json"
            requests.append(dict(pc=pc, names=list(pcs), shared=shared,
                                 site=ws.private.get("site.json") if "site.json" in self.locals else None,
                                 computer=ws.private.get(scoped) if scoped in self.locals else None))
        results = iter(resolve(ws.root, requests))
        if self.keys:
            self.errors.extend(next(results)["errors"])
        for name in pcs:
            before = next(results) if self.keys else None
            after = next(results)
            self.errors.extend(f"{name} / {error}" for error in after["errors"])
            if before:
                self.rows.extend(impact(name, before, after, old, shared))
        if not pcs or any(k.startswith("computers/") and Path(k).stem not in pcs for k in self.locals):
            self.errors.append("Save the computer profile before saving its private fields.")

    def add(self, file, raw, updated):
        from .publication import guard_public
        guard_public(self.ws.root, (updated or b"").decode("utf-8-sig"), self.ws.private.values())
        path = file.relative_to(self.ws.root).as_posix()
        self.changes[file] = raw, updated
        self.diff += difference(raw or b"", updated or b"", path if raw else "/dev/null",
                                path if updated else "/dev/null")

    def verify(self):
        for key in self.locals:
            local_file(self.ws.root, key, writing=True)
        if self.names != names(self.ws.root):
            raise ValueError("Profile list changed. Review again.")
        for path, raw in self.baselines.items():
            if contents(path) != raw:
                raise ValueError("External configuration change. Reopen before saving.")
        for path, (raw, _) in self.changes.items():
            if contents(path) != raw:
                raise ValueError("External edit. Reopen before saving.")

    def save(self):
        if self.errors:
            raise ValueError("\n".join(self.errors))
        transaction(self.changes, self.verify)
        ws = self.ws
        for key in self.keys:
            ws.default.raws[key] = self.changes[ws.default.files[key]][1]
            ws.default.saved["settings"][key] = decode(ws.default.raws[key])
        for key in self.locals:
            ws.private_raw[key] = self.changes[local_file(ws.root, key)][1]
        for doc in self.docs:
            dest = target(ws.root, doc.data["name"])
            doc.__init__(ws.root, doc.data, dest, self.changes[dest][1])
