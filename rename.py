#!/usr/bin/env python3
"""rename.py — batch rename files with patterns.

Usage:
    python rename.py <folder> --prefix TEXT
    python rename.py <folder> --replace OLD:NEW [--replace OLD2:NEW2 ...]
    python rename.py <folder> --numbering [--start N] [--width W]
    python rename.py <folder> --prefix vacay- --replace " :_" --numbering

All three operations compose in one pass, in this order:
replace (on the stem, in the order given), then prefix, then numbering.
Numbering appends _001, _002, ... (zero-padded to --width) in sorted
filename order, starting at --start.

--start and --width only take effect with --numbering; given without
it, a note says so instead of silently ignoring them.
A --prefix or --replace containing a path separator ('/' or '\\')
is refused: it would turn the new name into a path, moving files
into a subfolder — or, with '../', out of the folder altogether —
instead of renaming them in place. A file whose new stem would be
empty or start with '.' is skipped and reported: '--replace a:' on
a.txt would otherwise rename it to the hidden file .txt (and an
extensionless file to a name like ' (1)'), after which every later
run would skip it as hidden.
Safe by default: --dry-run previews everything and moves nothing;
real runs never overwrite — a name clash gets a numeric suffix
("name (1).ext"), exactly like organize.py. Files whose new name
equals the old one are skipped. Hidden files are skipped unless
--all is given, the same flag organize, dupfinder, dirsize,
textstats and imgshrink use; rename was the last folder tool with
no way to rename a hidden file at all. With --all a file that is
already hidden may stay hidden (numbering .env gives .env_001),
but a visible file is still never renamed into a hidden one.
"""
import argparse
import sys
from pathlib import Path


def contains_separator(text: str) -> bool:
    """True if text holds a path separator ('/' or '\\', either OS)."""
    return "/" in text or "\\" in text


def parse_replace(spec: str) -> tuple[str, str]:
    if ":" not in spec:
        raise argparse.ArgumentTypeError(
            f"--replace expects OLD:NEW, got {spec!r}")
    old, new = spec.split(":", 1)
    if not old:
        raise argparse.ArgumentTypeError("--replace OLD must not be empty")
    if contains_separator(old) or contains_separator(new):
        # A separator in NEW would make the destination a path, so the
        # "rename" would move the file into a subfolder — or, with
        # '../', out of the folder being renamed. A separator in OLD
        # can never match a stem, so it would silently do nothing.
        raise argparse.ArgumentTypeError(
            "--replace must not contain path separators ('/' or '\\'): "
            "files are renamed in place, never moved")
    return old, new


def build_name(stem: str, prefix: str, replaces: list[tuple[str, str]],
               number: int | None, width: int) -> str:
    for old, new in replaces:
        stem = stem.replace(old, new)
    if prefix:
        stem = prefix + stem
    if number is not None:
        stem = f"{stem}_{number:0{width}d}"
    return stem


def unique_dest(dest: Path, planned: set[str], item: Path) -> Path:
    """Return a non-colliding destination, avoiding existing and planned names.

    A destination equal to the file itself is not a clash (unless an
    earlier file already claimed that name), so unchanged files stay put.
    """
    if dest.name not in planned and (dest == item or not dest.exists()):
        return dest
    stem, suffix, parent = dest.stem, dest.suffix, dest.parent
    i = 1
    while True:
        candidate = parent / f"{stem} ({i}){suffix}"
        if candidate.name not in planned and not candidate.exists():
            return candidate
        i += 1


def rename(folder: Path, prefix: str, replaces: list[tuple[str, str]],
           numbering: bool, start: int, width: int,
           dry_run: bool = False,
           numbering_options_given: bool = False,
           include_hidden: bool = False) -> int:
    if not folder.is_dir():
        print(f"error: {folder} is not a folder", file=sys.stderr)
        return 1
    if contains_separator(prefix) or any(
            contains_separator(old) or contains_separator(new)
            for old, new in replaces):
        # Same guard as parse_replace, for direct callers: a separator
        # would turn the new name into a path and move the file out of
        # this folder instead of renaming it in place.
        print("error: --prefix and --replace must not contain path "
              "separators ('/' or '\\'): files are renamed in place, "
              "never moved", file=sys.stderr)
        return 1
    files = [p for p in sorted(folder.iterdir())
             if p.is_file()
             and (include_hidden or not p.name.startswith("."))]
    planned: set[str] = set()
    renamed = skipped = hidden = 0
    number = start if numbering else None
    for item in files:
        stem = build_name(item.stem, prefix, replaces, number, width)
        if number is not None:
            number += 1
        if not stem or stem in (".", "..") or (
                stem.startswith(".")
                and not item.name.startswith(".")):
            # An empty stem renames a.txt to the hidden file .txt
            # (and an extensionless file to ' (1)'); a leading '.'
            # hides it just the same. Either way the file would
            # vanish from every later run, which skips hidden files,
            # so leave it where it is and say why. A file that is
            # already hidden (only reached with --all) may stay
            # hidden, though: numbering .env to .env_001 is exactly
            # what --all was asked for. '.'/'..' are never a name.
            print(f"skipped: {item.name}  ->  {stem}{item.suffix} "
                  "would become a hidden file")
            hidden += 1
            continue
        dest = unique_dest(folder / f"{stem}{item.suffix}", planned, item)
        planned.add(dest.name)
        if dest.name == item.name:
            skipped += 1
            continue
        action = "would rename" if dry_run else "renamed"
        print(f"{action}: {item.name}  ->  {dest.name}")
        if not dry_run:
            item.rename(dest)
        renamed += 1
    print(f"\n{'Would rename' if dry_run else 'Renamed'} {renamed} file(s)"
          + (f", {skipped} unchanged" if skipped else "")
          + (f", {hidden} skipped (would become hidden)" if hidden else "")
          + ".")
    if numbering_options_given and not numbering:
        # --start/--width on their own are a silent no-op without this:
        # say so, so a user who set them isn't left wondering why no
        # numbers appeared (the menu asks for them either way).
        print("note: --start and --width only apply with --numbering; "
              "no numbers were added.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Batch rename files by prefix, replacement, and/or numbering.")
    parser.add_argument("folder", help="folder whose files to rename (top level only)")
    parser.add_argument("--prefix", default="", help="text to prepend to each stem")
    parser.add_argument("--replace", metavar="OLD:NEW", type=parse_replace,
                        action="append", default=[],
                        help="replace OLD with NEW in each stem (repeatable)")
    parser.add_argument("--numbering", action="store_true",
                        help="append _001, _002, ... in sorted filename order")
    parser.add_argument("--start", type=int, default=None,
                        help="first number when --numbering (default: 1)")
    parser.add_argument("--width", type=int, default=None,
                        help="zero-padding width when --numbering (default: 3)")
    parser.add_argument("--dry-run", action="store_true",
                        help="preview only, rename nothing")
    parser.add_argument("--all", action="store_true",
                        help="include hidden files")
    args = parser.parse_args()
    if not args.prefix and not args.replace and not args.numbering:
        parser.error("nothing to do: give --prefix, --replace, or --numbering")
    if contains_separator(args.prefix):
        parser.error("--prefix must not contain path separators "
                     "('/' or '\\'): files are renamed in place, "
                     "never moved")
    start = 1 if args.start is None else args.start
    width = 3 if args.width is None else args.width
    if start < 0 or width < 1:
        parser.error("--start must be >= 0 and --width must be >= 1")
    return rename(Path(args.folder).expanduser(), args.prefix, args.replace,
                  args.numbering, start, width, dry_run=args.dry_run,
                  numbering_options_given=args.start is not None
                  or args.width is not None,
                  include_hidden=args.all)


if __name__ == "__main__":
    raise SystemExit(main())
