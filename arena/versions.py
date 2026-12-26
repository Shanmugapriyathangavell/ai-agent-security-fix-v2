"""Load the original, unsafe build v0.3 from the repository's first Git commit.

Nothing is copied into the repository. The old files are read from Git history
into a temporary folder and imported under another name, so the fixed
assistant and v0.3 can be attacked side by side.
"""

from __future__ import annotations

import importlib
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parent.parent
_cache: dict = {}


def _git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=REPO, stderr=subprocess.DEVNULL)


def v03_version() -> SimpleNamespace | None:
    """The assistant as it was in the first commit, or None if Git history is not available."""
    if "v03" in _cache:
        return _cache["v03"]
    try:
        root = _git("rev-list", "--max-parents=0", "HEAD").decode().split()[0]
        names = _git("ls-tree", "-r", "--name-only", root, "assistant").decode().split()
        folder = Path(tempfile.mkdtemp(prefix="arena_v03_")) / "assistant_v03"
        folder.mkdir()
        for name in names:
            (folder / Path(name).name).write_bytes(_git("show", f"{root}:{name}"))
        sys.path.insert(0, str(folder.parent))
        module = importlib.import_module("assistant_v03")
        version = SimpleNamespace(
            name="v0.3",
            Request=module.Request,
            Lead=module.Lead,
            handle=module.handle,
            Model=module.ObedientModel,
        )
    except (subprocess.CalledProcessError, FileNotFoundError, IndexError, ImportError):
        version = None
    _cache["v03"] = version
    return version
