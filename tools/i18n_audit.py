"""Audit the zh/gb catalogues against the keys the UI actually asks for.

Two gaps show up in 设置 → 语言文案:

* ``待翻译`` — gb carries a key zh does not (the Chinese UI falls back to English).
* ``仅中文`` — zh carries a key gb does not, so the English UI has to invent a
  label from the key itself (``humanizeKey`` in i18n/index.ts).

This script puts every such key in one of three buckets by scanning the source
for ``t("…")`` call sites (a ``t(`nodeMeta.${x}.title`)`` prefix counts as a
wildcard, so nothing dynamic is mistaken for dead):

    used / english-missing   referenced by the UI, no English original -> fillable
    used / chinese-missing   referenced by the UI, no Chinese text     -> needs a translator
    unused                   no call site at all                       -> prunable

Usage:
    python tools/i18n_audit.py                  # report only
    python tools/i18n_audit.py --csv out.csv    # one row per key, for review
    python tools/i18n_audit.py --fill-english   # write humanized stubs into gb.json
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCALES = ROOT / "flowfile_frontend/src/renderer/app/i18n/locales"
UNUSED_JSON = ROOT / "flowfile_frontend/src/renderer/app/i18n/unused-keys.json"
SOURCE = ROOT / "flowfile_frontend/src/renderer/app"

# t("a.b") / te('a.b') / tm(`a.b`) — static call sites.
STATIC_KEY = re.compile(r"\b(?:t|te|tm)\(\s*[\"']([A-Za-z0-9_.]+)[\"']")
# `nodeMeta.${item}.title`, `aiSettings.${tab}.label` — a dynamic tail, so every
# key under that prefix has to count as reachable.
DYNAMIC_PREFIX = re.compile(r"`([A-Za-z0-9_.]+)\.\$\{")
# A key is often carried by data, not by a t() call: `sidebarKey: "aiSettings.agent"`,
# `{ displayName: "menu.project" }`, a computed `titleKey`. Any dotted string
# literal therefore counts as referenced — over-counting a live key is safe,
# deleting a live one is not.
LITERAL_KEY = re.compile(r"[\"']([a-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+)[\"']")


def flatten(tree: dict, prefix: str = "", out: dict[str, str] | None = None) -> dict[str, str]:
    out = {} if out is None else out
    for key, value in tree.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, str):
            out[path] = value
        elif isinstance(value, dict):
            flatten(value, path, out)
    return out


def set_path(tree: dict, dotted: str, value: str) -> None:
    parts = dotted.split(".")
    cursor = tree
    for part in parts[:-1]:
        nxt = cursor.get(part)
        if not isinstance(nxt, dict):
            nxt = cursor[part] = {}
        cursor = nxt
    cursor[parts[-1]] = value


def humanize(key: str) -> str:
    """Mirror of the runtime fallback in i18n/index.ts, so baking a stub never
    changes what the English UI already renders."""
    leaf = key.split(".")[-1]
    words = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", leaf)
    words = re.sub(r"[_-]+", " ", words).strip()
    return words[:1].upper() + words[1:] if words else key



def drop_path(tree: dict, dotted: str) -> bool:
    """Delete `dotted` from `tree`; True when a leaf was actually removed."""
    parts = dotted.split(".")
    cursor: dict = tree
    for part in parts[:-1]:
        nxt = cursor.get(part)
        if not isinstance(nxt, dict):
            return False
        cursor = nxt
    return cursor.pop(parts[-1], None) is not None


def drop_empty_parents(tree: dict) -> int:
    """Remove namespaces left empty by a prune; returns how many went."""
    removed = 0
    for key in list(tree):
        value = tree[key]
        if isinstance(value, dict):
            removed += drop_empty_parents(value)
            if not value:
                del tree[key]
                removed += 1
    return removed


def collect_usage() -> tuple[set[str], list[str]]:
    used: set[str] = set()
    prefixes: list[str] = []
    for path in SOURCE.rglob("*"):
        if path.suffix not in {".vue", ".ts"} or path.name.endswith(".test.ts"):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        used.update(STATIC_KEY.findall(text))
        used.update(LITERAL_KEY.findall(text))
        prefixes.extend(p for p in DYNAMIC_PREFIX.findall(text) if p)
    return used, prefixes


def is_used(key: str, used: set[str], prefixes: list[str]) -> bool:
    if key in used:
        return True
    # A dynamic call `t(`ns.${x}`)` may ask for any child of `ns`.
    return any(key.startswith(prefix.rstrip(".") + ".") for prefix in prefixes)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--csv", type=Path, help="write every key with its status to this CSV")
    parser.add_argument("--fill-english", action="store_true", help="write humanized English stubs into gb.json")
    parser.add_argument(
        "--prune",
        action="store_true",
        help="delete every dead key from zh.json (gb.json is upstream-owned and is left alone)",
    )
    parser.add_argument(
        "--write-unused",
        nargs="?",
        const=UNUSED_JSON,
        type=Path,
        help="write the unreferenced keys for the translation manager (default: %(const)s)",
    )
    args = parser.parse_args(argv)

    gb = json.loads((LOCALES / "gb.json").read_text(encoding="utf-8"))
    zh = json.loads((LOCALES / "zh.json").read_text(encoding="utf-8"))
    flat_gb, flat_zh = flatten(gb), flatten(zh)

    keys = sorted(set(flat_gb) | set(flat_zh))
    used, prefixes = collect_usage()

    buckets = {"english_missing": [], "chinese_missing": [], "unused": [], "ok": []}
    for key in keys:
        en, cn = flat_gb.get(key), flat_zh.get(key)
        if not is_used(key, used, prefixes):
            buckets["unused"].append(key)
        elif en is None:
            buckets["english_missing"].append(key)
        elif cn is None:
            buckets["chinese_missing"].append(key)
        else:
            buckets["ok"].append(key)

    print(f"keys: {len(keys)}  (gb {len(flat_gb)}, zh {len(flat_zh)})")
    for name, label in (
        ("ok", "两边都有"),
        ("english_missing", "有中文、缺英文（会被 humanize）"),
        ("chinese_missing", "有英文、缺中文（中文界面回落英文）"),
        ("unused", "源码里没有调用点（可能是历史死键）"),
    ):
        print(f"  {label}: {len(buckets[name])}")

    if args.csv:
        with args.csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["key", "status", "english", "chinese"])
            for name in ("ok", "english_missing", "chinese_missing", "unused"):
                for key in buckets[name]:
                    writer.writerow([key, name, flat_gb.get(key, ""), flat_zh.get(key, "")])
        print(f"csv: {args.csv}")

    if args.fill_english:
        filled = 0
        for key in buckets["english_missing"]:
            set_path(gb, key, humanize(key))
            filled += 1
        if filled:
            (LOCALES / "gb.json").write_text(
                json.dumps(gb, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        print(f"filled {filled} English stubs into gb.json")

    if args.prune:
        # zh.json is this fork's own catalogue, so pruning it never collides with
        # an upstream merge; gb.json is upstream's file and is deliberately left
        # untouched even when a key there looks dead.
        dropped = 0
        for key in buckets["unused"]:
            if drop_path(zh, key):
                dropped += 1
        dropped += drop_empty_parents(zh)
        (LOCALES / "zh.json").write_text(
            json.dumps(zh, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"pruned {dropped} keys from zh.json")

    if args.write_unused:
        args.write_unused.write_text(
            json.dumps({"keys": buckets["unused"]}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"unused keys -> {args.write_unused} ({len(buckets['unused'])})")

    if buckets["unused"]:
        print("\n未使用的键（前 10 个）:")
        for key in buckets["unused"][:10]:
            print("  ", key)
    if buckets["chinese_missing"]:
        print("\n缺中文的键（前 10 个）:")
        for key in buckets["chinese_missing"][:10]:
            print("  ", key)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(__import__("sys").argv[1:]))
