"""Explicit path-scoped Git operations. No network access until outgoing review."""
from dataclasses import dataclass
from pathlib import Path
import os
import re
import subprocess

from .model import HIDDEN, difference, target, validate


@dataclass(frozen=True)
class Review:
    head: str
    paths: tuple[str, ...]
    diff: str
    contents: tuple[bytes | None, ...]


@dataclass(frozen=True)
class Outgoing:
    remote: str
    branch: str
    destination: str
    head: str
    base: str
    history: str


def profile_path(root: Path, path: str) -> Path:
    if not re.fullmatch(r"profiles/[A-Za-z0-9-]{1,15}\.json", path):
        raise ValueError("Only reviewed profiles can be published. Unexpected path: " + path)
    return target(root, Path(path).stem)


class Repository:
    def __init__(self, root: Path):
        self.root = root
        if not (root / ".git").exists():
            raise ValueError("No .git metadata. Local planning and saving remain available.")
        if Path(self.run("rev-parse", "--show-toplevel").strip()).resolve() != root:
            raise ValueError("Open the repository root.")

    def run(self, *args: str, binary=False):
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
        try:
            proc = subprocess.run(["git", *args], cwd=self.root, env=env, capture_output=True,
                                  stdin=subprocess.DEVNULL, creationflags=HIDDEN, timeout=60)
        except FileNotFoundError:
            raise ValueError("Git unavailable. Local editing still works.") from None
        except subprocess.TimeoutExpired:
            raise ValueError("Git timed out. Check connectivity and refresh before retrying.") from None
        if proc.returncode:
            error = proc.stderr.lower()
            if b"auth" in error or b"permission denied" in error or b"username" in error:
                raise ValueError("Authentication failed. Check Git credentials externally and retry.")
            if b"reject" in error or b"non-fast-forward" in error or b"fetch first" in error:
                raise ValueError("Push rejected. Fetch and reconcile in Git, then refresh.")
            if args[0] in ("push", "ls-remote"):
                raise ValueError("Remote unavailable. Check connection and authentication. Local commits retained.")
            raise ValueError(f"Git {args[0]} failed. Check branch, author identity and repository state in Git.")
        return proc.stdout if binary else proc.stdout.decode("utf-8", "replace")

    def status(self) -> dict[str, str]:
        raw = self.run("status", "--porcelain=v1", "-z", "--no-renames", "-uall")
        return {item[3:]: item[:2] for item in raw.split("\0") if item}

    def branch(self) -> str:
        return self.run("branch", "--show-current").strip()

    def remotes(self) -> list[str]:
        return self.run("remote").splitlines()

    def destination(self, remote: str) -> str:
        if remote not in self.remotes() or remote.startswith("-"):
            raise ValueError("Select a configured remote.")
        urls = self.run("remote", "get-url", "--push", "--all", remote).splitlines()
        if len(urls) != 1 or re.search(r"://[^/]*@|[?#]|^ext::", urls[0]):
            raise ValueError("Use one remote URL without embedded credentials, query or fragment.")
        return urls[0]

    def review(self, paths: list[str]) -> Review:
        if not paths:
            raise ValueError("Select saved profile files first.")
        status = self.status()
        if self.run("ls-files", "-u"):
            raise ValueError("Resolve conflicts in Git before committing.")
        head = self.run("rev-parse", "HEAD").strip()
        contents, patches = [], []
        for path in paths:
            file = profile_path(self.root, path)
            state = status.get(path, "")
            if not state or (state != "??" and state.strip() == state):
                raise ValueError(f"{path} changed or partially staged. Reconcile in Git first.")
            content = file.read_bytes() if file.exists() else None
            if content is not None:
                if validate(self.root, content)["profile"] != file.stem:
                    raise ValueError("File name mismatch")
            contents.append(content)
            if state == "??":
                patches.append(difference(b"", content, "/dev/null", path))
            else:
                patches.append(self.run("diff", "--no-ext-diff", "--no-textconv", "HEAD", "--", path))
        return Review(head, tuple(paths), "".join(patches), tuple(contents))

    def commit(self, review: Review, message: str) -> None:
        if not message.strip() or review != self.review(list(review.paths)):
            raise ValueError("Missing commit message or files changed. Review again.")
        # --only isolates the selected paths even with unrelated staged changes.
        # Only new files need an index entry. Existing paths (including
        # deletions) are taken from the working tree by git commit --only.
        new = [p for p in review.paths if self.status().get(p) == "??"]
        if new:
            self.run("add", "--intent-to-add", "--", *new)
        self.run("commit", "--only", "-m", message, "--", *review.paths)

    def outgoing(self, remote: str, branch: str) -> Outgoing:
        dest = self.destination(remote)
        if not branch or branch.startswith("-"):
            raise ValueError("Specify a destination branch.")
        self.run("check-ref-format", "--branch", branch)
        ref = "refs/heads/" + branch
        head = self.run("rev-parse", "HEAD").strip()
        advertised = self.run("ls-remote", "--refs", "--", dest, ref).split()
        base = advertised[0] if advertised else ""
        if base:
            try:
                self.run("merge-base", "--is-ancestor", base, head)
            except ValueError:
                raise ValueError("Remote advanced. Fetch and reconcile in Git, then review again.") from None
        revisions = [head]
        if base:
            revisions.append("^" + base)
        else:
            # A new branch can share history already published on other heads.
            for line in self.run("ls-remote", "--heads", "--", dest).splitlines():
                sha = line.split()[0]
                try:
                    self.run("cat-file", "-e", sha + "^{commit}")
                except ValueError:
                    continue
                revisions.append("^" + sha)
        commits = self.run("rev-list", "--reverse", *revisions).splitlines()
        if not commits:
            raise ValueError("No outgoing commits.")
        sections = []
        for sha in commits:
            paths = self.run("diff-tree", "--root", "-m", "--no-commit-id", "--no-renames",
                             "--name-only", "-r", "-z", sha).strip("\0").split("\0")
            title = self.run("show", "-s", "--format=%h %s", sha).strip()
            sections.append(title + "\n    " + "\n    ".join(paths))
            for path in set(filter(None, paths)):
                profile_path(self.root, path)
                entry = self.run("ls-tree", sha, "--", path)
                if entry:
                    if not entry.startswith("100644 "):
                        raise ValueError("Refusing executable or linked profile")
                    blob = self.run("show", f"{sha}:{path}", binary=True)
                    if validate(self.root, blob)["profile"] != Path(path).stem:
                        raise ValueError("Outgoing profile name mismatch")
        return Outgoing(remote, branch, dest, head, base, "\n".join(sections))

    def push(self, reviewed: Outgoing) -> None:
        if reviewed != self.outgoing(reviewed.remote, reviewed.branch):
            raise ValueError("Destination or history changed. Review again.")
        self.run("push", "--no-follow-tags", "--", reviewed.destination,
                 reviewed.head + ":refs/heads/" + reviewed.branch)
