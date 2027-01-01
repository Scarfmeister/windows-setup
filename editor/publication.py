"""Safety boundary for public configuration, review text and exports."""
import re
from pathlib import Path
from .help import FILES, valid
from .model import target, decode
from .workspace import SHARED, local_file, contents

SHARED_PATHS = {f"config/{k}.json" for k in SHARED}
HELP_PATHS = {f"resources/help/en-US/{k}.json" for k in FILES}
SENSITIVE = re.compile(
    r'(?i)-----BEGIN [ A-Z]*PRIVATE KEY|(?:gh[pousr]_|github_pat_)[a-z0-9_]{15,}|'
    r'https?://[^/\s]*@|(?:token|password|secret|recoverykey|privatekey)["\x27 ]*[:=]|'
    r'\bref:[A-Za-z0-9_.-]+'
)


def public_path(root: Path, path: str) -> Path:
    if path in SHARED_PATHS or path in HELP_PATHS:
        file = root / path
        if file.resolve() == file and not file.is_symlink():
            return file
    elif re.fullmatch(r"profiles/[A-Za-z0-9-]{1,15}\.json", path):
        return target(root, Path(path).stem)
    raise ValueError("Unexpected path. Only approved configuration and help files can be published.")


def guard_public(root, text, drafts=()):
    """Prevent accidental copying of local values. No offending sample in diagnostics."""
    if SENSITIVE.search(text):
        raise ValueError("Potential credential or private reference. Review outside the editor.")
    try:
        files = [local_file(root, "site.json")]
        folder = local_file(root, "computers")
        files.extend(folder.glob("*.json"))
        objects = [decode(contents(p) or b"{}") for p in files] + list(drafts)
        for obj in objects:
            for key, field in obj.items():
                if key == "prompt":
                    continue
                for value in field if isinstance(field, list) else [field]:
                    if isinstance(value, str) and value and re.search(
                            r"(?<![\w])" + re.escape(value) + r"(?![\w])",
                            text.replace("\\\\", "\\"), re.I):
                        raise ValueError
    except (TypeError, ValueError, OSError):
        raise ValueError("Check local configuration and remove private data from public content.") from None


def check_blob(root, path, raw):
    try:
        data = decode(raw)
        guard_public(root, raw.decode("utf-8-sig"))
        if path in HELP_PATHS:
            if not all(k.strip() and valid(v) for k, v in data.items()):
                raise ValueError
        elif path.startswith("profiles/") and data.get("name") != Path(path).stem:
            raise ValueError
        return data
    except (ValueError, TypeError, OSError):
        raise ValueError("Invalid or potentially private public file. Inspect it outside publication review.") from None
