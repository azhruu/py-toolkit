#!/usr/bin/env python3
"""toolkit.py — one front door for every tool in py-toolkit.

Interactive menu (no arguments):

    python toolkit.py

Pick a tool by number, answer a few prompts, and it runs — with the
same flags the standalone script takes. Paths with spaces can be
quoted in a prompt ("My Photos") so they stay one argument. After a
tool finishes you can run another one or quit (`q` / `0`, or just
press Enter at the menu). Leaving a
required folder or file blank cancels that tool and takes you back to
the menu, instead of running it with no arguments. Ctrl-C / Ctrl-D at
a prompt does the same.

Direct mode (arguments are passed straight through to the tool):

    python toolkit.py organize ~/Downloads --dry-run
    python toolkit.py 1 ~/Downloads --dry-run   # same tool, by menu number
    python toolkit.py organize ~/Downloads --recursive
    python toolkit.py organize ~/Downloads --recursive --prune
    python toolkit.py dupfinder ~/Downloads --min-size 1024
    python toolkit.py rename ~/Photos --prefix vacay- --numbering
    python toolkit.py dirsize ~/Downloads --top 5
    python toolkit.py imgshrink photo.png --width 800
    python toolkit.py textstats notes.md --json

    python toolkit.py --list            # show the menu and exit
    python toolkit.py --version         # show the toolkit version and exit
    python toolkit.py organize --help   # that tool's own --help

A mistyped tool name gets a "did you mean …?" hint instead of a bare error.

The launcher never changes what a tool does: it just finds the script
next to itself and runs it with your Python, forwarding its exit code.
"""
import difflib
import shlex
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

__version__ = "1.3.5"

# name -> (script, one-line description)
TOOLS = {
    "organize": ("organize.py", "Sort a messy folder into subfolders by file type"),
    "dupfinder": ("dupfinder.py", "Find duplicate files by content hash, report wasted space"),
    "rename": ("rename.py", "Batch-rename files: --prefix, --replace, --numbering"),
    "dirsize": ("dirsize.py", "Biggest folders & files in a tree, with bars"),
    "imgshrink": ("imgshrink.py", "Batch-resize images (stdlib only: PNG/BMP)"),
    "textstats": ("textstats.py", "Word/line/reading-time stats for text & markdown"),
}

# Interactive prompts per tool: (question, flag or None, default).
# A flag of None means the answer is a positional argument; an empty
# answer skips that prompt. A yes/no prompt adds the flag when "y".
PROMPTS = {
    "organize": [
        ("Folder to organize", None, ""),
        ("Preview only, move nothing? [y/N]", "--dry-run", "n"),
        ("Organize subfolders too? [y/N]", "--recursive", "n"),
        ("Remove folders left empty? [y/N]", "--prune", "n"),
        ("Include hidden files and folders? [y/N]", "--all", "n"),
    ],
    "dupfinder": [
        ("Folder to scan (recursively)", None, ""),
        ("Minimum file size (blank = 1 byte, e.g. 10MB)", "--min-size", ""),
        ("Move duplicates to folder (blank = report only)", "--move-to", ""),
        ("Preview only, move nothing? [y/N]", "--dry-run", "n"),
        ("Include hidden files and folders? [y/N]", "--all", "n"),
    ],
    "rename": [
        ("Folder whose files to rename", None, ""),
        ("Prefix to add (blank = none)", "--prefix", ""),
        ("Replace OLD:NEW, comma-separated (blank = none)", "--replace", ""),
        ("Add _001, _002 numbering? [y/N]", "--numbering", "n"),
        ("First number when numbering (blank = 1)", "--start", ""),
        ("Zero-padding width when numbering (blank = 3)", "--width", ""),
        ("Preview only, rename nothing? [y/N]", "--dry-run", "n"),
        ("Include hidden files? [y/N]", "--all", "n"),
    ],
    "dirsize": [
        ("Folder to measure", None, ""),
        ("How many entries to show (blank = 10)", "--top", ""),
        ("How deep into subfolders (blank = 2)", "--depth", ""),
        ("Only show entries at least this big, e.g. 10MB (blank = all)", "--min-size", ""),
        ("Include hidden files and folders? [y/N]", "--all", "n"),
        ("Show only files or only folders? [f/d, blank = both]",
         "--files-only/--dirs-only", ""),
    ],
    "imgshrink": [
        ("Image file(s) or folder, space-separated", None, ""),
        ("Resize to width in px (blank = none)", "--width", ""),
        ("…or height in px (blank = none)", "--height", ""),
        ("…or longest side in px (blank = none)", "--max", ""),
        ("…or scale factor, e.g. 0.5 (blank = none)", "--scale", ""),
        ("Folder for resized copies (blank = next to original)", "--out", ""),
        ("Suffix for resized copies (blank = -small)", "--suffix", ""),
        ("Resize the originals in place instead? [y/N]", "--in-place", "n"),
        ("Overwrite an existing resized copy? [y/N]", "--force", "n"),
        ("Scan subfolders too? [y/N]", "--recursive", "n"),
        ("Include hidden files and folders? [y/N]", "--all", "n"),
        ("Preview only, write nothing? [y/N]", "--dry-run", "n"),
    ],
    "textstats": [
        ("File(s) or folder, space-separated", None, ""),
        ("How many top words to show (blank = 5)", "--top", ""),
        ("Keep common words (the, and, of) in the top-words list? [y/N]", "--keep-stopwords", "n"),
        ("Reading speed in words per minute (blank = 200)", "--wpm", ""),
        ("Scan subfolders too? [y/N]", "--recursive", "n"),
        ("Include hidden files and folders? [y/N]", "--all", "n"),
        ("Extensions for folder scans, comma-separated "
         "(blank = .txt,.md,.markdown,.rst)", "--ext", ""),
        ("Machine-readable JSON output? [y/N]", "--json", "n"),
        ("Count markdown markup as written, do not strip it? [y/N]", "--raw", "n"),
    ],
}


def show_menu() -> None:
    print("py-toolkit — pick a tool:")
    for i, (name, (_, desc)) in enumerate(TOOLS.items(), 1):
        print(f"  {i}. {name:<11} {desc}")
    print("  0. Quit")


def resolve(name: str) -> str | None:
    """Tool name (with or without .py, any case) -> key, or None."""
    name = name.lower().removesuffix(".py")
    return name if name in TOOLS else None


def suggest(name: str) -> str | None:
    """Closest real tool name to a mistyped one, or None if nothing is close."""
    matches = difflib.get_close_matches(
        name.lower().removesuffix(".py"), TOOLS, n=1, cutoff=0.6)
    return matches[0] if matches else None


def run_tool(name: str, args: list[str]) -> int:
    script = HERE / TOOLS[name][0]
    if not script.is_file():
        print(f"error: {script} is missing", file=sys.stderr)
        return 1
    try:
        return subprocess.run([sys.executable, str(script), *args]).returncode
    except KeyboardInterrupt:
        print("\ninterrupted.")
        return 130


def ask(prompt: str, default: str = "") -> str:
    try:
        answer = input(f"{prompt}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        raise SystemExit(0)
    return answer or default


def split_positional(answer: str) -> list[str]:
    """Split a positional answer into arguments, honouring quotes so a
    path with spaces ("My Photos") stays one argument. An unbalanced
    quote falls back to a plain split instead of erroring."""
    try:
        return shlex.split(answer)
    except ValueError:
        return answer.split()


def build_args(name: str) -> list[str] | None:
    """Prompt for a tool's arguments; None means the user bailed out.

    A blank answer to a required positional (folder/file) cancels back
    to the menu instead of running the tool with no arguments; blank
    answers to optional flags just skip that flag.
    """
    args: list[str] = []
    for question, flag, default in PROMPTS[name]:
        try:
            answer = ask(question, default)
        except SystemExit:
            # Ctrl-C / Ctrl-D at a prompt cancels this tool and goes
            # back to the menu, instead of quitting the whole launcher
            # (ask() turns both into SystemExit; the menu prompt keeps
            # quitting, since that is the way out).
            print("(cancelled — back to the menu)\n")
            return None
        if flag is None and not answer:
            print("(cancelled — back to the menu)\n")
            return None
        if not answer:
            continue
        if flag is None:
            args.extend(split_positional(answer))
        elif flag in ("--dry-run", "--numbering", "--recursive", "--json", "--prune", "--all", "--keep-stopwords", "--in-place", "--force", "--raw"):
            if answer.lower().startswith("y"):
                args.append(flag)
        elif flag == "--files-only/--dirs-only":
            # dirsize's two lists are mutually exclusive, so one prompt
            # covers both: "f" / "d" pass the matching flag, anything
            # else (blank included) shows both lists.
            choice = answer.lower()
            if choice.startswith("f"):
                args.append("--files-only")
            elif choice.startswith("d"):
                args.append("--dirs-only")
        elif flag == "--suffix":
            # A suffix usually starts with "-" ("-web"), which argparse
            # would read as a new option after a bare "--suffix"; the
            # "=" form keeps it as the value.
            args.append(f"--suffix={answer}")
        elif flag == "--replace":
            for spec in answer.split(","):
                spec = spec.strip()
                if spec:
                    args.extend([flag, spec])
        else:
            args.extend([flag, answer])
    return args


def interactive() -> int:
    names = list(TOOLS)
    while True:
        show_menu()
        choice = ask("Tool number or name (0/q to quit)").lower()
        if choice in ("", "0", "q", "quit", "exit"):
            print("Bye!")
            return 0
        key = resolve(choice)
        if key is None and choice.isdigit() and 1 <= int(choice) <= len(names):
            key = names[int(choice) - 1]
        if key is None:
            hint = suggest(choice)
            msg = f"no tool called {choice!r}"
            if hint:
                msg += f" — did you mean {hint!r}?"
            msg += f" Pick a number 1–{len(names)} or a name.\n"
            print(msg)
            continue
        args = build_args(key)
        if args is None:
            continue
        print(f"\n$ python {TOOLS[key][0]} {' '.join(args)}\n")
        code = run_tool(key, args)
        print(f"\n[{TOOLS[key][0]} finished, exit code {code}]\n")
        again = ask("Run another tool? [Y/n]", "y")
        if again.lower().startswith("n"):
            print("Bye!")
            return 0


def main(argv: list[str]) -> int:
    if not argv:
        return interactive()
    if argv[0] in ("--version", "-V"):
        print(f"py-toolkit {__version__}")
        return 0
    if argv[0] in ("--list", "list"):
        show_menu()
        return 0
    if argv[0] in ("-h", "--help"):
        # The module docstring is the full usage guide (interactive mode,
        # direct mode with examples, --list/--version); the old help only
        # printed the menu and two lines, hiding all of that.
        print(__doc__.strip())
        print()
        show_menu()
        return 0
    key = resolve(argv[0])
    if key is None and argv[0].isdigit():
        # Direct mode accepts a menu number too, so `toolkit.py 1 …` runs
        # the same tool as picking 1 in the interactive menu.
        names = list(TOOLS)
        if 1 <= int(argv[0]) <= len(names):
            key = names[int(argv[0]) - 1]
    if key is None:
        print(f"error: no tool called {argv[0]!r}", file=sys.stderr)
        hint = suggest(argv[0])
        if hint:
            print(f"did you mean {hint!r}?", file=sys.stderr)
        print("Run `python toolkit.py --list` to see the tools.", file=sys.stderr)
        return 2
    return run_tool(key, argv[1:])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
