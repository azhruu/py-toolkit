#!/usr/bin/env python3
"""organize.py — tidy a folder by moving files into subfolders by type.

Usage:
    python organize.py <folder> [--dry-run] [--recursive] [--prune] [--all]

Categories: Images, Documents, Audio, Video, Archives, Code, Other.
Safe by default: never overwrites — name clashes get a numeric suffix.
With --recursive, files in subfolders are tidied too, into the same
top-level category folders (files already sitting in a category folder
are left alone); without it, only the top level is touched. With
--prune (and --recursive), folders left empty by the move are removed
— the folder itself and the category folders are never removed, and a
folder that still holds anything (even a hidden file) is left alone.
A --dry-run previews the pruning as well as the moves. Hidden files
and folders are left alone unless --all is given — the same flag
dupfinder, dirsize, textstats and imgshrink use — except version-
control folders (.git/.hg/.svn), which are never moved, --all or not:
tidying a repository must not dismantle it. If a file sits where a
category folder must go (a file named "Other", say), the run refuses
up front and moves nothing rather than crashing part-way through.
"""
import argparse
import shutil
import sys
from pathlib import Path

CATEGORIES = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".webp"},
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".md", ".odt", ".xls", ".xlsx", ".ppt", ".pptx", ".csv"},
    "Audio": {".mp3", ".wav", ".flac", ".ogg", ".m4a"},
    "Video": {".mp4", ".mkv", ".avi", ".mov", ".webm"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz"},
    "Code": {".py", ".js", ".java", ".c", ".cpp", ".html", ".css", ".json"},
}


# Every folder organize moves files into, including the catch-all:
# these are never pruned, even when empty.
CATEGORY_FOLDERS = set(CATEGORIES) | {"Other"}

# Never moved, even with --all: pulling files out of a repository's
# internals would break it, and no tidy-up wants that.
VCS_DIRS = {".git", ".hg", ".svn"}


def category_for(path: Path) -> str:
    for name, exts in CATEGORIES.items():
        if path.suffix.lower() in exts:
            return name
    return "Other"


def unique_dest(dest: Path) -> Path:
    if not dest.exists():
        return dest
    stem, suffix, parent = dest.stem, dest.suffix, dest.parent
    i = 1
    while True:
        candidate = parent / f"{stem} ({i}){suffix}"
        if not candidate.exists():
            return candidate
        i += 1


def collect_files(folder: Path, recursive: bool,
                  include_hidden: bool = False) -> list[Path]:
    """Files to organize, in a stable order. Top level only by default;
    with `recursive`, the whole tree. Hidden files — and, when recursing,
    files inside hidden folders — are skipped unless `include_hidden`,
    as are files already sitting in one of the category folders
    (re-running organize must not churn them). Version-control folders
    are skipped either way."""
    if not recursive:
        return [p for p in sorted(folder.iterdir())
                if p.is_file() and p.name not in VCS_DIRS
                and (include_hidden or not p.name.startswith("."))]
    files = []
    for p in sorted(folder.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(folder)
        if any(part in VCS_DIRS for part in rel.parts):
            continue
        if not include_hidden and any(part.startswith(".") for part in rel.parts):
            continue
        if rel.parts[0] in CATEGORY_FOLDERS:
            # Already organized — leave it where it is. CATEGORY_FOLDERS
            # includes the "Other" catch-all: checking CATEGORIES alone
            # re-collected Other's files on every run and renamed each
            # one with a " (1)" clash suffix against itself.
            continue
        files.append(p)
    return files


def prune_empty_folders(folder: Path) -> int:
    """Remove folders left empty under `folder`, deepest first.

    Only truly empty folders go — rmdir fails on anything else, so a
    folder holding even a hidden file survives. The folder itself and
    the top-level category folders are never removed. Returns how many
    folders were removed."""
    removed = 0
    dirs = sorted((p for p in folder.rglob("*") if p.is_dir()),
                  key=lambda p: len(p.parts), reverse=True)
    for d in dirs:
        if d.parent == folder and d.name in CATEGORY_FOLDERS:
            continue  # a category folder stays even when empty
        if d.name in VCS_DIRS:
            continue  # nor does a version-control folder, even empty
        try:
            d.rmdir()
            removed += 1
        except OSError:
            pass  # not empty (or unreadable) — leave it alone
    return removed


def folders_that_would_be_pruned(folder: Path, moved) -> list[Path]:
    """Folders a --prune run would remove, for a --dry-run preview.

    A folder goes only if everything in it is either a file being
    moved away or a subfolder that would itself be pruned — so a
    folder holding a hidden file (never moved) or anything else that
    stays survives, exactly as in prune_empty_folders. The folder
    itself and the top-level category folders never go. Deepest
    first, matching the order a real prune removes them in.
    """
    moved = set(moved)
    dirs = sorted((p for p in folder.rglob("*") if p.is_dir()),
                  key=lambda p: (-len(p.parts), str(p)))
    would_prune = set()
    for d in dirs:
        if d.parent == folder and d.name in CATEGORY_FOLDERS:
            continue  # a category folder stays even when empty
        if d.name in VCS_DIRS:
            continue  # nor does a version-control folder, even empty
        if d.is_symlink():
            continue  # rmdir cannot remove a symlink either
        try:
            entries = list(d.iterdir())
        except OSError:
            continue  # unreadable — a real prune would leave it alone
        if all(entry in moved or entry in would_prune for entry in entries):
            would_prune.add(d)
    return [d for d in dirs if d in would_prune]


def organize(folder: Path, dry_run: bool = False, recursive: bool = False,
             prune: bool = False, include_hidden: bool = False) -> int:
    if not folder.is_dir():
        print(f"error: {folder} is not a folder", file=sys.stderr)
        return 1
    items = collect_files(folder, recursive, include_hidden)
    for cat in sorted({category_for(item) for item in items}):
        target_dir = folder / cat
        if (target_dir.exists() or target_dir.is_symlink()) \
                and not target_dir.is_dir():
            # A file (or broken symlink) sitting where a category
            # folder must go — a file named "Other", say — made
            # mkdir(exist_ok=True) raise FileExistsError mid-run,
            # after "moved:" had already printed for it and possibly
            # after earlier files had moved, while --dry-run happily
            # previewed the impossible moves. Whether it crashed at
            # all was sort-order luck (a blocker that happened to be
            # moved away first let the run succeed). Refuse up front,
            # like dupfinder refuses a --move-to file, move nothing.
            print(f"error: {target_dir} exists and is not a folder — "
                  f"rename or remove it so the {cat} folder can be "
                  "created", file=sys.stderr)
            return 1
    moved = 0
    for item in items:
        cat = category_for(item)
        target_dir = folder / cat
        dest = unique_dest(target_dir / item.name)
        action = "would move" if dry_run else "moved"
        print(f"{action}: {item.relative_to(folder)}  ->  {cat}/{dest.name}")
        if not dry_run:
            target_dir.mkdir(exist_ok=True)
            shutil.move(str(item), str(dest))
        moved += 1
    pruned = 0
    preview = []
    if prune and recursive and dry_run:
        # Preview the pruning too, not just the moves: which folders
        # the move would leave empty enough to remove.
        preview = folders_that_would_be_pruned(folder, items)
        for d in preview:
            print(f"would remove empty folder: {d.relative_to(folder)}")
    elif prune and recursive:
        pruned = prune_empty_folders(folder)
    print(f"\n{'Would move' if dry_run else 'Moved'} {moved} file(s).")
    if pruned:
        print(f"Removed {pruned} empty folder(s).")
    if prune and recursive and dry_run:
        print(f"Would remove {len(preview)} empty folder(s).")
    if prune and not recursive:
        # --prune on its own is a silent no-op without this: say so,
        # so a user who asked for pruning isn't left wondering why
        # their empty folders are still there.
        print("note: --prune only removes folders with --recursive; nothing was pruned.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Organize a folder's files by type.")
    parser.add_argument("folder", help="folder to organize")
    parser.add_argument("--dry-run", action="store_true", help="preview only, move nothing")
    parser.add_argument("--recursive", "-r", action="store_true",
                        help="organize files in subfolders too, into the top-level category folders")
    parser.add_argument("--prune", action="store_true",
                        help="with --recursive, remove folders left empty by the move")
    parser.add_argument("--all", action="store_true",
                        help="include hidden files and folders "
                             "(version-control folders are still left alone)")
    args = parser.parse_args()
    return organize(Path(args.folder).expanduser(), dry_run=args.dry_run,
                    recursive=args.recursive, prune=args.prune,
                    include_hidden=args.all)


if __name__ == "__main__":
    raise SystemExit(main())
