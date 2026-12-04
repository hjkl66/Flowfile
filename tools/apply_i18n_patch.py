"""Merge an exported i18n patch back into the locale catalogues.

The translation manager (设置 → 工作区 → 语言文案) lets you try a wording live and
then export its edits as `i18n-overrides.json`:

    {"zh": {"dataDock.fetchData": "获取数据"}, "gb": {"dataDock.fetchData": "Fetch data"}}

Run this to write those values into the shipped catalogues:

    python tools/apply_i18n_patch.py ~/Downloads/i18n-overrides.json
    python tools/apply_i18n_patch.py patch.json --check   # report only, write nothing

Existing keys are updated where they sit, so the files keep their order and the
diff stays readable; a key the file does not carry yet is appended to its
namespace (created if needed).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

LOCALES_DIR = Path(__file__).resolve().parent.parent / "flowfile_frontend/src/renderer/app/i18n/locales"


def set_path(tree: dict, dotted: str, value: str) -> bool:
    """Write `value` at `dotted`; return True when the key is new."""
    parts = dotted.split(".")
    cursor = tree
    for part in parts[:-1]:
        nxt = cursor.get(part)
        if not isinstance(nxt, dict):
            nxt = cursor[part] = {}
        cursor = nxt
    created = parts[-1] not in cursor
    cursor[parts[-1]] = value
    return created


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("patch", type=Path, help="the i18n-overrides.json exported by the manager")
    parser.add_argument("--check", action="store_true", help="report what would change and write nothing")
    args = parser.parse_args(argv)

    patch = json.loads(args.patch.read_text(encoding="utf-8"))
    if not isinstance(patch, dict):
        print("patch must be an object keyed by locale", file=sys.stderr)
        return 2

    total_updated = total_added = 0
    for locale, entries in patch.items():
        path = LOCALES_DIR / f"{locale}.json"
        if not path.exists():
            print(f"skip {locale}: no {path.name}", file=sys.stderr)
            continue
        if not isinstance(entries, dict):
            print(f"skip {locale}: expected an object of dotted keys", file=sys.stderr)
            continue

        tree = json.loads(path.read_text(encoding="utf-8"))
        updated = added = 0
        for dotted, value in entries.items():
            if not isinstance(value, str):
                print(f"skip {locale}:{dotted}: value is not a string", file=sys.stderr)
                continue
            if set_path(tree, dotted, value):
                added += 1
            else:
                updated += 1

        if not args.check:
            path.write_text(json.dumps(tree, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        total_updated += updated
        total_added += added
        verb = "would update" if args.check else "updated"
        print(f"{locale}: {verb} {updated}, {'would add' if args.check else 'added'} {added} ({path.name})")

    suffix = " (check only, nothing written)" if args.check else ""
    print(f"done: {total_updated} updated, {total_added} added{suffix}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
