"""Install the bundled spatial custom nodes into Flowfile's user-defined nodes dir.

Usage:
    python custom_nodes/install.py [--dest DIR] [--force]

Without ``--dest`` it copies into the same directory Flowfile scans
(``FLOWFILE_MODE=docker`` -> ``$FLOWFILE_USER_DATA_DIR/user_defined_nodes``,
otherwise ``~/.flowfile/user_defined_nodes``), so it works both on a desktop
install and from inside the core container.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

SOURCE_DIR = Path(__file__).resolve().parent / "spatial"


def default_destination() -> Path:
    if os.environ.get("FLOWFILE_MODE", "").lower() in {"docker", "server"}:
        user_data = os.environ.get("FLOWFILE_USER_DATA_DIR", "/app/user_data")
        return Path(user_data) / "user_defined_nodes"
    storage = os.environ.get("FLOWFILE_STORAGE_DIR") or os.path.expanduser("~/.flowfile")
    return Path(storage) / "user_defined_nodes"


def install(dest: Path, force: bool = False) -> list[Path]:
    dest.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for source in sorted(SOURCE_DIR.glob("*.py")):
        target = dest / source.name
        if target.exists() and not force:
            print(f"skip   {target.name} (already present; use --force to overwrite)")
            continue
        shutil.copy2(source, target)
        written.append(target)
        print(f"wrote  {target}")
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, default=None, help="user_defined_nodes directory")
    parser.add_argument("--force", action="store_true", help="overwrite existing node files")
    args = parser.parse_args(argv)

    if not SOURCE_DIR.is_dir():
        print(f"source directory not found: {SOURCE_DIR}", file=sys.stderr)
        return 1

    dest = args.dest or default_destination()
    written = install(dest, force=args.force)
    print()
    print(f"{len(written)} node file(s) installed into {dest}")
    print("Reload them in the UI: Settings -> Extensions -> Custom Nodes -> Rescan")
    print("(API: POST /user_defined_components/rescan)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
