"""File transactions and the shared PowerShell planner boundary."""
from __future__ import annotations

import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from threading import Timer
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def unique(pairs: list) -> dict:
    result = {}
    seen = set()
    for key, value in pairs:
        if key.casefold() in seen:
            raise ValueError(f"Duplicate key {key}")
        seen.add(key.casefold())
        result[key] = value
    return result


def decode(raw: bytes) -> dict:
    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    return data


def read(path: Path) -> dict:
    return decode(path.read_bytes())


def inputs(root: Path) -> tuple:
    """Only compare fingerprints. Never pass private values to widgets or logs."""
    files = sorted((root / "config").glob("*.json")) + [root / "local/site.json"]
    return tuple((p.name, hashlib.sha256(p.read_bytes()).digest() if p.exists() else None)
                 for p in files)


def planner_command(root):
    shell = shutil.which("pwsh") or shutil.which("powershell")
    if not shell:
        raise ValueError("Install PowerShell or make Windows PowerShell available on PATH.")
    return [shell, "-NoLogo", "-NoProfile", "-NonInteractive", "-File",
            str(ROOT / "Plan.ps1"), "-Root", str(root), "-Format", "Json"]


def planner_stamp():
    files = [ROOT / "Plan.ps1", *(ROOT / "planner").glob("*.*"), *(ROOT / "resources/help/en-US").glob("*.json")]
    return tuple((p, p.stat().st_mtime_ns, p.stat().st_size) for p in sorted(files))


class PreviewSession:
    """One serialized preview worker per window. No profile or site result cache."""

    def __init__(self, root):
        self.root = root
        self.stamp = planner_stamp()
        self.process = None

    def close(self):
        child, self.process = self.process, None
        if child:
            child.stdin.close()
            try:
                child.wait(timeout=1)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
            child.stdout.close()

    def resolve(self, requests):
        if planner_stamp() != self.stamp:
            self.close()
            raise ValueError("Planner resources changed. Restart the editor before continuing.")
        if self.process is None:
            self.process = subprocess.Popen(planner_command(self.root) + ["-Workspace", "-Session"],
                                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                            creationflags=HIDDEN)
        child = self.process
        timeout = Timer(35, child.kill)
        timeout.start()
        try:
            payload = json.dumps({"requests": requests}, allow_nan=False).encode("ascii") + b"\n"
            child.stdin.write(payload)
            child.stdin.flush()
            result = decode(child.stdout.readline())
            if len(result.get("plans", [])) == len(requests):
                return result["plans"]
        except (OSError, ValueError):
            pass
        finally:
            timeout.cancel()
        self.close()
        raise ValueError("Preview failed or timed out. Check the PowerShell host and retry.")


def plan(root: Path, profile: dict | str | bytes, compare: str = "", *, workspace=False) -> dict:
    command = planner_command(root)
    data = b""
    if workspace:
        command.append("-Workspace")
        data = json.dumps(profile, allow_nan=False).encode("ascii")
    elif isinstance(profile, str):
        command.extend(["-Profile", profile])
    else:
        command.append("-FromStdin")
        data = profile if isinstance(profile, bytes) else json.dumps(profile).encode("ascii")
    if compare:
        command.extend(["-Compare", compare])
    result = subprocess.run(command, input=data, capture_output=True, timeout=35, creationflags=HIDDEN)
    if result.returncode not in (0, 2) or not result.stdout:
        raise ValueError("Planner unavailable. Check the PowerShell console and script policy.")
    return decode(result.stdout)


def validate(root: Path, raw: bytes) -> dict:
    data = decode(raw)
    result = plan(root, data)
    if result["errors"]:
        raise ValueError("\n".join(result["errors"]))
    return result


def names(root: Path) -> list[str]:
    directory = root / "profiles"
    if directory.resolve() != directory or not directory.is_dir():
        raise ValueError("Expected a local profiles folder without links")
    return sorted((p.stem for p in directory.glob("*.json")), key=str.casefold)


def target(root: Path, name: str) -> Path:
    if not isinstance(name, str) or not name.isascii() or not name.replace("-", "").isalnum() or len(name) > 15:
        raise ValueError("Use 1–15 ASCII letters, digits or hyphens for a computer name.")
    if name.casefold() == "default":
        raise ValueError("Default is a shared template, never a computer.")
    path = root / "profiles" / (name + ".json")
    if path.resolve() != path or path.is_symlink():
        raise ValueError("Profile links are unsafe")
    return path


def new_profile(name: str) -> dict:
    return dict(version=2, name=name, add=[], exclude=[], loginOverrides={}, hostShare=False,
                sshServer=False, rdpHost=False, storage=None, localLlm=False, settings={})


def duplicate(data: dict, name: str) -> dict:
    copy = deepcopy(data)
    copy.update(name=name, storage=None, hostShare=False, sshServer=False, rdpHost=False)
    network = copy.get("settings", {}).get("network", {})
    network.pop("share", None)
    return copy


def setting(data: dict, path: str, value, reset: bool = False) -> None:
    keys = path.split(".")
    if keys[0] != "machine":
        data["version"] = 2
        data = data.setdefault("settings", {})
    else:
        keys.pop(0)
    parents = []
    for key in keys[:-1]:
        parents.append((data, key))
        data = data.setdefault(key, {})
    if reset:
        data.pop(keys[-1], None)
        for parent, key in reversed(parents):
            if not parent[key]:
                del parent[key]
    else:
        data[keys[-1]] = value


def preference(data: dict, ids: list[str], field: str, choice: str) -> None:
    for app in ids:
        if field == "Install":
            for key, option in (("add", "Yes"), ("exclude", "No")):
                if choice == option and app not in data[key]:
                    data[key].append(app)
                elif choice != option and app in data[key]:
                    data[key].remove(app)
        elif choice in ("Inherit", "Use default", "Default"):
            data["loginOverrides"].pop(app, None)
        else:
            data["loginOverrides"][app] = choice == "Yes"


def difference(before: bytes, after: bytes, old: str, new: str) -> str:
    lines = difflib.unified_diff(before.decode().splitlines(True), after.decode().splitlines(True),
                                 fromfile=old, tofile=new)
    return "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
                   for line in lines)


def atomic(path: Path, content: bytes, check, replace: bool) -> None:
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        except Exception:
            stream.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        check(tmp)
        if replace:
            os.replace(tmp, path)
        elif os.name == "nt":
            os.rename(tmp, path)
        else:
            os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


class Document:
    def __init__(self, root: Path, data: dict, path: Path | None = None, raw: bytes = b""):
        self.root, self.path, self.raw = root, path, raw
        self.saved = deepcopy(data)
        self.data = deepcopy(data)
        self.read_only = data.get("version") not in (1, 2)
        self.undo: list[dict] = []
        self.redo: list[dict] = []

    @classmethod
    def open(cls, root: Path, name: str) -> Document:
        if name not in names(root):
            raise ValueError("Missing profile")
        path = target(root, name)
        raw = path.read_bytes()
        data = decode(raw)
        if data.get("name") != name:
            raise ValueError("Computer name must match file name")
        return cls(root, data, path, raw)

    @property
    def dirty(self) -> bool:
        return self.path is None or self.data != self.saved

    def edit(self, change, *args) -> None:
        if self.read_only:
            raise ValueError("Unsupported version. Read only.")
        updated = deepcopy(self.data)
        change(updated, *args)
        if updated != self.data:
            self.undo.append(self.data)
            self.data = updated
            self.redo.clear()

    def history(self, forward: bool) -> None:
        source, dest = (self.redo, self.undo) if forward else (self.undo, self.redo)
        if source:
            dest.append(self.data)
            self.data = source.pop()

    def render(self) -> bytes:
        if not self.dirty:
            return self.raw
        newline = "\r\n" if b"\r\n" in self.raw else "\n"
        text = json.dumps(self.data, indent=2, ensure_ascii=False) + "\n"
        return text.replace("\n", newline).encode()

    def diff(self) -> str:
        return difference(self.raw, self.render(), self.path.name if self.path else "/dev/null",
                          self.data["name"] + ".json")

    def destination(self) -> Path:
        name = self.data["name"]
        dest = target(self.root, name)
        if self.path is None or self.path.stem != name:
            if name.casefold() in {s.casefold() for s in names(self.root)}:
                raise ValueError("Name already exists. Choose a unique computer name.")
        return dest

    def save(self, reviewed: tuple | None = None) -> None:
        if self.read_only:
            raise ValueError("Unsupported profile version")
        dest = self.destination()
        old = self.path
        rename = old and old != dest
        content = self.render()

        def check(tmp: Path):
            validate(self.root, tmp.read_bytes())
            if reviewed is not None and reviewed != inputs(self.root):
                raise ValueError("Shared or private inputs changed. Refresh the preview before saving.")
            if rename:
                owner = read(self.root / "config/network.json")["share"]["owner"]
                for name in names(self.root):
                    network = read(target(self.root, name)).get("settings", {}).get("network", {})
                    if old.stem in (owner, network.get("share", {}).get("owner")):
                        raise ValueError("Share owner referenced. Update shared references before renaming.")
            if old and (target(self.root, old.stem).read_bytes() != self.raw):
                raise ValueError("External edit detected. Reopen or save a copy.")
            self.destination()

        atomic(dest, content, check, old == dest)
        if rename:
            try:
                if old.read_bytes() != self.raw:
                    raise ValueError("Source changed during rename")
                old.unlink()
            except Exception:
                if dest.read_bytes() == content:
                    dest.unlink()
                raise
        self.__init__(self.root, self.data, dest, content)
