#!/usr/bin/env python3
"""dupfinder.py — find duplicate files by content hash.

Usage:
    python dupfinder.py <folder> [--min-size SIZE] [--move-to <folder>]
                        [--dry-run] [--all]

--min-size takes a plain byte count or a human size like 10KB / 1.5MB
(the same parsing dirsize.py uses), so `--min-size 10MB` ignores
anything smaller than ten megabytes. Hidden files and folders are
skipped by default, like the rest of the toolkit — `--all` includes
them, the same flag dirsize.py uses.

How it works: files are first grouped by size (cheap), then only
same-size files are hashed (SHA-256, read in chunks), so big folders
stay fast. Zero-byte files are skipped — they waste no space.
Nothing is ever deleted: with --move-to, the extras of each duplicate
group are moved into a quarantine folder, keeping the first file.
The quarantine folder must be outside the folder being scanned —
inside it, the moved copies would be found again as duplicates on
the next run and shuffled around with a "(1)" suffix each time.
A --move-to path that already exists as a file is refused up front
too, instead of crashing when the quarantine folder is created.
`--dry-run` previews those moves (including the "(1)" clash names)
without moving anything or creating the quarantine folder, like the
preview organize.py, rename.py and imgshrink.py already offer.

Example output:
    Found 1 duplicate group, 2 extra file(s), 1.2 MB wasted.
"""
import argparse
import hashlib
import shutil
import sys
from pathlib import Path

CHUNK = 1024 * 1024

SIZE_SUFFIXES = {"b": 1, "k": 1024, "kb": 1024, "m": 1024 ** 2,
                 "mb": 1024 ** 2, "g": 1024 ** 3, "gb": 1024 ** 3,
                 "t": 1024 ** 4, "tb": 1024 ** 4}


def parse_size(text: str) -> int:
    """Parse '10MB', '500K', '1024' into bytes; raises ValueError.

    Same parsing as dirsize.py, so the two tools agree on what a
    human size means: an optional decimal number plus an optional
    unit suffix (B/KB/MB/GB/TB, case-insensitive, 'K' == 'KB')."""
    raw = text.strip().lower()
    digits = ""
    for ch in raw:
        if ch.isdigit() or ch == ".":
            digits += ch
        else:
            break
    suffix = raw[len(digits):].strip()
    if not digits:
        raise ValueError(f"bad size {text!r}: expected a number")
    if suffix and suffix not in SIZE_SUFFIXES:
        raise ValueError(f"bad size {text!r}: unknown suffix {suffix!r}")
    return int(float(digits) * SIZE_SUFFIXES.get(suffix, 1))


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def find_duplicates(folder: Path, min_size: int = 1,
                    include_hidden: bool = False) -> list[list[Path]]:
    """Return groups of files with identical content, largest waste first.

    Hidden files — and files inside hidden folders — are skipped
    unless include_hidden, matching organize.py, rename.py and
    dirsize.py (which all leave hidden files alone by default)."""
    by_size: dict[int, list[Path]] = {}
    for item in sorted(folder.rglob("*")):
        if not item.is_file() or item.is_symlink():
            continue
        if not include_hidden and any(
                part.startswith(".")
                for part in item.relative_to(folder).parts):
            continue
        try:
            size = item.stat().st_size
        except OSError:
            continue
        if size >= min_size:
            by_size.setdefault(size, []).append(item)

    groups: list[list[Path]] = []
    for size, candidates in by_size.items():
        if len(candidates) < 2:
            continue
        by_hash: dict[str, list[Path]] = {}
        for path in candidates:
            try:
                by_hash.setdefault(sha256_of(path), []).append(path)
            except OSError as exc:
                print(f"warning: could not read {path}: {exc}", file=sys.stderr)
        groups.extend(g for g in by_hash.values() if len(g) > 1)
    groups.sort(key=lambda g: g[0].stat().st_size * (len(g) - 1), reverse=True)
    return groups


def human(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024
    return f"{n:.1f} TB"


def main() -> int:
    parser = argparse.ArgumentParser(description="Find duplicate files by content hash.")
    parser.add_argument("folder", help="folder to scan (recursively)")
    parser.add_argument("--min-size", default="1",
                        help="ignore files smaller than this, e.g. 10MB (default: 1 byte)")
    parser.add_argument("--move-to", metavar="FOLDER",
                        help="move duplicate extras here instead of just listing them "
                        "(must be outside the scanned folder)")
    parser.add_argument("--dry-run", action="store_true",
                        help="preview the --move-to moves, move nothing")
    parser.add_argument("--all", action="store_true",
                        help="include hidden files and folders (skipped by default)")
    args = parser.parse_args()

    folder = Path(args.folder).expanduser()
    if not folder.is_dir():
        print(f"error: {folder} is not a folder", file=sys.stderr)
        return 1
    try:
        min_size = parse_size(args.min_size)
    except ValueError as exc:
        parser.error(str(exc))

    if args.move_to:
        # A quarantine folder inside the scanned folder would be
        # re-scanned on the next run: the moved copies are still
        # duplicates of the kept file, so they would be moved again
        # (with a "(1)" suffix) and shuffled on every run.
        dest_dir = Path(args.move_to).expanduser()
        if (dest_dir.exists() or dest_dir.is_symlink()) \
                and not dest_dir.is_dir():
            # An existing file (or a broken symlink) cannot become the
            # quarantine folder: mkdir(exist_ok=True) raised
            # FileExistsError and crashed with a traceback after the
            # report, and a --dry-run happily previewed moves into a
            # file. Refuse up front, before scanning, and move nothing.
            print(f"error: --move-to folder {dest_dir} exists and is "
                  "not a folder — pick a folder (or a new path) for "
                  "the quarantine", file=sys.stderr)
            return 1
        if dest_dir.resolve().is_relative_to(folder.resolve()):
            print(f"error: --move-to folder {dest_dir} is inside the folder "
                  "being scanned — pick a folder outside it, so moved "
                  "copies are not found again as duplicates",
                  file=sys.stderr)
            return 1

    groups = find_duplicates(folder, min_size, include_hidden=args.all)
    extras = sum(len(g) - 1 for g in groups)
    wasted = sum(g[0].stat().st_size * (len(g) - 1) for g in groups)

    for i, group in enumerate(groups, 1):
        print(f"\nGroup {i} ({len(group)} copies, {human(group[0].stat().st_size)} each):")
        for j, path in enumerate(group):
            tag = "keep" if j == 0 else "dup "
            print(f"  [{tag}] {path}")

    print(f"\nFound {len(groups)} duplicate group(s), "
          f"{extras} extra file(s), {human(wasted)} wasted.")

    if args.dry_run and not args.move_to:
        # Without --move-to dupfinder only reports, so a preview flag
        # has nothing to preview; say so instead of silently ignoring
        # it (the interactive menu asks either way).
        print("note: --dry-run only previews --move-to moves; without "
              "--move-to dupfinder only reports, so nothing would move "
              "anyway.")
    if args.move_to and groups:
        dest_dir = Path(args.move_to).expanduser()
        if not args.dry_run:
            dest_dir.mkdir(parents=True, exist_ok=True)
        moved = 0
        planned = set()
        for group in groups:
            for path in group[1:]:
                dest = dest_dir / path.name
                k = 1
                # In a dry run nothing lands on disk, so earlier
                # planned destinations count as taken too — otherwise
                # two same-named extras would both preview as the
                # plain name the real run gives only the first.
                while dest.exists() or dest in planned:
                    dest = dest_dir / f"{path.stem} ({k}){path.suffix}"
                    k += 1
                planned.add(dest)
                if args.dry_run:
                    print(f"would move: {path}  ->  {dest}")
                else:
                    shutil.move(str(path), str(dest))
                    print(f"moved: {path}  ->  {dest}")
                moved += 1
        if args.dry_run:
            print(f"Would move {moved} duplicate file(s) to {dest_dir}.")
        else:
            print(f"Moved {moved} duplicate file(s) to {dest_dir}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
