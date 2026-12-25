# py-toolkit — Build Roadmap

Each item lands as one complete, tested change.

- [x] organize.py — sort a folder by file type, with --dry-run and clash-safe names
 - [x] dupfinder.py — find duplicate files by content hash
- [x] rename.py — batch rename with patterns (prefix, numbering, replace)
- [x] dirsize.py — biggest folders/files report for a directory tree
- [x] imgshrink.py — batch-resize images (Pillow-free: use stdlib where possible, note limits)
- [x] textstats.py — word/line/reading-time stats for text & markdown files
- [x] Unified `toolkit.py` menu launcher for all tools
- [x] Unit tests (unittest) for organize + dupfinder
- [x] README demos with real before/after terminal output
- [x] Launcher "did you mean?" hint for mistyped tool names (+ tests)

## Polish (after the roadmap above)

- [x] `toolkit.py --version` / `-V` flag (+ tests)
- [x] Unit tests (unittest) for rename.py — patterns, numbering, dry-run, clash safety
- [x] Unit tests (unittest) for dirsize.py — size formatting/parsing, bars, tree walk (hidden files, symlinks), report filtering
- [x] Unit tests (unittest) for textstats.py — markdown stripping, sentence/paragraph counts, reading time, top words, per-file stats, totals, file collection
- [x] Unit tests (unittest) for imgshrink.py — sizing, resampling, PNG/BMP round-trips (incl. filters, palette, 16-bit, top-down BMP), format detection, clash safety, dry-run/in-place
- [x] Interactive menu: a blank answer to a required folder/file prompt cancels back to the menu instead of running the tool with no arguments (+ tests)
- [x] Interactive menu asks textstats how many top words to show — blank keeps the default 5, a number passes `--top N` through (+ tests)
- [x] Direct mode accepts a tool's menu number — `toolkit.py 1 …` runs the same tool as picking 1 in the interactive menu (+ tests)
- [x] Interactive menu: a blank answer at the tool prompt quits cleanly instead of printing "no tool called ''" (+ tests)
- [x] Interactive prompts accept quoted paths with spaces — `"My Photos"` stays one argument instead of splitting on the space, with a plain-split fallback for unbalanced quotes (+ tests)
- [x] organize.py `--recursive` — tidy nested folders too, into the same top-level category folders; hidden files/folders skipped, files already in a category folder left alone, name clashes get a suffix (+ tests, launcher prompt)
- [x] dupfinder.py `--min-size` takes human sizes — `10KB` / `1.5MB` like dirsize.py (same parsing, so the tools agree), plain bytes still work, bad sizes fail with a clear error (+ tests, launcher prompt)
- [x] `toolkit.py --help` / `-h` prints the full usage — direct-mode examples, interactive-menu notes and the tool list from the module docstring — instead of just the menu and two lines (+ tests)
- [x] Interactive menu: Ctrl-C / Ctrl-D at a tool prompt cancels back to the menu instead of quitting the whole launcher (the menu prompt still quits cleanly) (+ tests)
- [x] organize.py `--prune` — with `--recursive`, folders left empty by the move are removed (deepest first, so nested empty chains collapse); the folder itself and the category folders are never removed, and a folder holding even a hidden file is left alone; dry-run and non-recursive runs prune nothing (+ tests, launcher prompt)
- [x] organize.py `--prune` without `--recursive` says so — "only removes folders with --recursive" — instead of silently doing nothing (+ tests)
- [x] Interactive menu asks textstats the reading speed — blank keeps the default 200 wpm, a number passes `--wpm N` through, like the top-words prompt (+ tests)
- [x] dupfinder.py `--move-to` refuses a destination inside the folder being scanned (including the scanned folder itself) — moved copies would be re-found as duplicates on the next run and shuffled again with a "(1)" suffix; it fails fast with a clear error and moves nothing (+ tests)
- [x] dupfinder.py skips hidden files and folders by default — it was the only tool that scanned them, while organize, rename and dirsize all leave hidden files alone; `--all` includes them, the same flag dirsize.py uses (+ tests, launcher prompt)
- [x] textstats.py skips hidden files and folders by default — it was the last tool still scanning them in folder scans, while organize, rename, dirsize and dupfinder all leave them alone; `--all` includes them, the same flag dupfinder.py and dirsize.py use; a file named directly on the command line is still collected (+ tests, launcher prompt)
- [x] Interactive menu asks dirsize whether to include hidden files and folders — it was the only tool with an `--all` flag the menu never offered, while dupfinder and textstats both ask; a "y" passes `--all` through (+ tests)
- [x] Interactive menu asks imgshrink for a height — it was the only size option the menu never offered, while `--width`, `--max` and `--scale` were all there; blank keeps it unset, a number passes `--height N` through (+ tests)
- [x] Interactive menu asks rename for the numbering start and width — they were the only rename options the menu never offered, while `--prefix`, `--replace` and `--numbering` were all there; blank keeps the defaults (1 and 3), numbers pass `--start N` / `--width W` through (+ tests)
- [x] Interactive menu asks dirsize how deep to go — it was the only size option the menu never offered, while `--top` and `--min-size` were both there; blank keeps the default 2, a number passes `--depth N` through (+ tests)
- [x] Interactive menu asks textstats whether to keep stopwords — it was the only top-words option the menu never offered, while `--top` and `--wpm` were both there; a "y" passes `--keep-stopwords` through, so common words (the, and, of) stay in the top-words list (+ tests)
- [x] Interactive menu asks dirsize whether to show only files or only folders — they were the only dirsize options the menu never offered, while `--top`, `--depth`, `--min-size` and `--all` were all there; "f" passes `--files-only`, "d" passes `--dirs-only`, blank shows both lists (+ tests)
- [x] Interactive menu asks imgshrink whether to scan subfolders too — `--recursive` was the option the menu never offered, so a folder of nested photos could only be shrunk from the command line; a "y" passes `--recursive` through, like the organize and textstats prompts (+ tests)
- [x] Interactive menu asks imgshrink whether to resize in place — `--in-place` was an option the menu never offered, so menu users could only ever get resized copies next to the original; a "y" passes `--in-place` through (combining it with an output folder still fails with imgshrink's own clear error) (+ tests)
- [x] Interactive menu asks imgshrink whether to overwrite an existing resized copy — `--force` was an option the menu never offered, so a second menu run over the same photos could only ever skip the copies already there; a "y" passes `--force` through (+ tests)
- [x] Interactive menu asks imgshrink for a suffix — `--suffix` was the last imgshrink option the menu never offered, so menu users always got the default "-small" copies; blank keeps that default, text passes `--suffix=TEXT` through (the "=" form, so a "-web" suffix is not read as an option) (+ tests)
- [x] Interactive menu asks textstats which extensions to include in folder scans — `--ext` was an option the menu never offered, so a folder of `.log` or `.csv` files could only be measured from the command line; blank keeps the default `.txt,.md,.markdown,.rst`, a comma-separated list passes `--ext` through (+ tests)
- [x] Interactive menu asks textstats whether to count markdown markup as written — `--raw` was the last textstats option the menu never offered, so menu users always got markup stripped before counting; a "y" passes `--raw` through (+ tests)
- [x] rename.py `--start`/`--width` without `--numbering` says so — "only apply with --numbering; no numbers were added" — instead of silently ignoring them (the interactive menu asks for both either way, so menu users who declined numbering but typed a start/width got no hint); explicit values are detected even when they equal the defaults (+ tests)
- [x] imgshrink.py `--suffix`/`--force` with `--in-place` says so — "only apply to resized copies; with --in-place the originals are overwritten" — instead of silently ignoring them (the interactive menu asks for both either way, so menu users who chose in-place plus a suffix or force got no hint); an explicit `--suffix` is detected even when it equals the default (+ tests)
- [x] dirsize.py `--depth` with `--files-only` says so — "--depth only limits the folder list; with --files-only it has no effect" — instead of silently ignoring it (the interactive menu asks for a depth either way, so menu users who picked files-only but typed a depth got no hint); an explicit `--depth` is detected even when it equals the default (+ tests)
- [x] textstats.py `--recursive`/`--all`/`--ext` with only file targets says so — "only apply to folder scans; every target is a file, so they were ignored" — instead of silently ignoring them (the interactive menu asks for all three either way, so menu users who named a file got no hint); the note goes to stderr so `--json` output stays parseable, and an explicit `--ext` is detected even when it equals the default (+ tests)
- [x] imgshrink.py `--recursive` with only file targets says so — "only applies to folder scans; every target is a file, so it was ignored" — instead of silently ignoring it (the interactive menu asks about subfolders either way, so menu users who named a file got no hint), the same note textstats.py gives for its folder-scan flags (+ tests)
- [x] textstats.py `--keep-stopwords` with `--top 0` says so — "only applies to the top-words list; with --top 0 no top words are shown, so it was ignored" — instead of silently ignoring it (the interactive menu asks for both either way, so menu users who set top words to 0 but asked to keep stopwords got no hint); the note goes to stderr so `--json` output stays parseable (+ tests)
- [x] organize.py `--dry-run` previews `--prune` too — with `--recursive --prune` it lists each folder the move would leave empty enough to remove (deepest first, a folder holding a hidden file is never listed, category folders including the `Other` catch-all are never pruned) and ends with "Would remove N empty folder(s).", instead of previewing only the moves and leaving the deletions a surprise (+ tests)
- [x] dupfinder.py `--dry-run` — previews the `--move-to` quarantine moves (including "(1)" clash names, with earlier planned destinations counting as taken) without moving anything or creating the quarantine folder, like organize/rename/imgshrink already offer; without `--move-to` it says it only previews `--move-to` moves instead of silently doing nothing (+ tests, launcher prompt)
- [x] rename.py refuses path separators in `--prefix` / `--replace` — a `--replace a:../evil` would have moved the file out of the folder instead of renaming it in place (and a `sub/` prefix silently counted every file as unchanged); both now fail fast with a clear error and rename nothing, and a separator in OLD is refused too since a stem can never contain one (+ tests)
- [x] rename.py skips a file whose new stem would be empty or start with '.' — `--replace a:` used to rename a.txt to the hidden file .txt (and an extensionless file to ' (1)'), after which every later run skipped it as hidden; such files are now left in place, reported as "would become a hidden file", and counted in the summary (+ tests)
- [x] organize.py `--recursive` leaves the `Other` folder alone — it skipped files already in a category folder by checking `CATEGORIES`, but the catch-all `Other` is not one of its keys, so every re-run re-collected Other's files and renamed each with a " (1)" clash suffix against itself; it now checks `CATEGORY_FOLDERS`, the same set pruning already used (+ tests)
