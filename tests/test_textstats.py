#!/usr/bin/env python3
"""Unit tests for textstats.py — markdown stripping, sentence/paragraph
counts, reading time, top words, per-file stats, totals and file
collection.

Run from the repo root:

    python -m unittest discover -s tests -v
"""
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from textstats import (analyze_file, analyze_text, collect_files,
                       count_paragraphs, count_sentences,
                       folder_scan_note, keep_stopwords_note,
                       reading_time,
                       strip_markdown, top_words, total_stats)


class TestStripMarkdown(unittest.TestCase):
    def test_headings_and_emphasis_keep_text(self):
        self.assertEqual(
            strip_markdown("# Title\n\nSome **bold** and *italic* text."),
            "Title\n\nSome bold and italic text.")

    def test_links_keep_visible_text(self):
        self.assertEqual(
            strip_markdown("See [the docs](https://example.com) for more."),
            "See the docs for more.")

    def test_images_keep_alt_text(self):
        self.assertEqual(
            strip_markdown("![a cat](cat.png) sat here."),
            "a cat sat here.")

    def test_inline_code_keeps_content(self):
        self.assertEqual(
            strip_markdown("Run `print(1)` to test."),
            "Run print(1) to test.")

    def test_fenced_block_dropped_entirely(self):
        self.assertEqual(
            strip_markdown("before\n```python\nprint(1)\n```\nafter"),
            "before\n\nafter")

    def test_unclosed_fence_dropped(self):
        self.assertEqual(
            strip_markdown("prose\n```\ncode that never ends"),
            "prose\n")

    def test_plain_text_untouched(self):
        self.assertEqual(strip_markdown("just plain text"), "just plain text")


class TestCountSentences(unittest.TestCase):
    def test_periods_question_exclamation(self):
        self.assertEqual(count_sentences("Hello world. How are you? Fine!"), 3)

    def test_no_punctuation_is_one_sentence(self):
        self.assertEqual(count_sentences("No punctuation here"), 1)

    def test_empty_is_zero(self):
        self.assertEqual(count_sentences(""), 0)

    def test_abbreviation_runs_together(self):
        # "Mr. Smith" splits on the period, so it counts as two fragments.
        self.assertEqual(count_sentences("Mr. Smith arrived."), 2)


class TestCountParagraphs(unittest.TestCase):
    def test_blank_line_separated_blocks(self):
        self.assertEqual(count_paragraphs("one\n\ntwo\n\nthree"), 3)

    def test_single_block(self):
        self.assertEqual(count_paragraphs("one\ntwo"), 1)

    def test_empty_and_blank_only(self):
        self.assertEqual(count_paragraphs(""), 0)
        self.assertEqual(count_paragraphs("\n\n  \n"), 0)


class TestReadingTime(unittest.TestCase):
    def test_zero_words(self):
        self.assertEqual(reading_time(0), "0 sec")

    def test_seconds_only(self):
        self.assertEqual(reading_time(100), "30 sec")  # 200 wpm default

    def test_whole_minutes(self):
        self.assertEqual(reading_time(400), "2 min")

    def test_minutes_and_seconds(self):
        self.assertEqual(reading_time(450), "2 min 15 sec")

    def test_custom_wpm(self):
        self.assertEqual(reading_time(100, wpm=100), "1 min")
        self.assertEqual(reading_time(50, wpm=100), "30 sec")


class TestTopWords(unittest.TestCase):
    def test_counts_and_case_insensitive(self):
        self.assertEqual(top_words("Cat cat CAT dog", n=5),
                         [("cat", 3), ("dog", 1)])

    def test_stopwords_excluded_by_default(self):
        self.assertEqual(top_words("the cat sat on the mat", n=5),
                         [("cat", 1), ("sat", 1), ("mat", 1)])

    def test_keep_stopwords(self):
        self.assertEqual(top_words("the cat sat on the mat", n=5,
                                   keep_stopwords=True),
                         [("the", 2), ("cat", 1), ("sat", 1),
                          ("on", 1), ("mat", 1)])

    def test_limit(self):
        self.assertEqual(len(top_words("a b c d e f g", n=3)), 3)

    def test_empty(self):
        self.assertEqual(top_words(""), [])


class TestAnalyzeText(unittest.TestCase):
    def test_full_stats(self):
        r = analyze_text("Hello world.\n\nSecond para here.", "notes.md")
        self.assertEqual(r["file"], "notes.md")
        self.assertEqual(r["lines"], 3)
        self.assertEqual(r["words"], 5)
        self.assertEqual(r["characters"], 31)
        self.assertEqual(r["characters_no_spaces"], 26)
        self.assertEqual(r["sentences"], 2)
        self.assertEqual(r["paragraphs"], 2)
        self.assertEqual(r["reading_time"], "2 sec")
        self.assertEqual(r["longest_word"], "Second")
        self.assertEqual(r["top_words"],
                         [["hello", 1], ["world", 1], ["second", 1],
                          ["para", 1], ["here", 1]])

    def test_empty_text(self):
        r = analyze_text("", "empty.txt")
        self.assertEqual(r, {
            "file": "empty.txt", "lines": 0, "words": 0, "characters": 0,
            "characters_no_spaces": 0, "sentences": 0, "paragraphs": 0,
            "reading_time": "0 sec", "longest_word": "", "top_words": [],
        })

    def test_trailing_newline_not_an_extra_line(self):
        self.assertEqual(analyze_text("one\ntwo\n", "x")["lines"], 2)
        self.assertEqual(analyze_text("one\ntwo", "x")["lines"], 2)

    def test_custom_wpm_and_top_n(self):
        r = analyze_text("word " * 200, "x", wpm=100, top_n=1)
        self.assertEqual(r["reading_time"], "2 min")
        self.assertEqual(r["top_words"], [["word", 200]])


class TestTotalStats(unittest.TestCase):
    def test_sums_and_longest_word(self):
        a = analyze_text("short text here", "a.txt")
        b = analyze_text("a much longerword here", "b.txt")
        t = total_stats([a, b])
        self.assertEqual(t["file"], "TOTAL (2 file(s))")
        self.assertEqual(t["words"], a["words"] + b["words"])
        self.assertEqual(t["lines"], a["lines"] + b["lines"])
        self.assertEqual(t["longest_word"], "longerword")
        self.assertEqual(t["top_words"], [])


class TestAnalyzeFile(unittest.TestCase):
    def test_markdown_stripped_by_default(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "notes.md"
            p.write_text("# Head\n\nHello world hello.", encoding="utf-8")
            r = analyze_file(p)
            self.assertEqual(r["words"], 4)
            self.assertEqual(r["top_words"],
                             [["hello", 2], ["head", 1], ["world", 1]])

    def test_raw_keeps_markup(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "notes.md"
            p.write_text("# Head\n\nHello world hello.", encoding="utf-8")
            raw = analyze_file(p, raw=True)
            stripped = analyze_file(p)
            self.assertGreater(raw["characters"], stripped["characters"])
            self.assertEqual(raw["words"], stripped["words"])


class TestCollectFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "a.txt").write_text("a")
        (self.root / "b.md").write_text("b")
        (self.root / "c.py").write_text("c")
        (self.root / "sub").mkdir()
        (self.root / "sub" / "d.txt").write_text("d")

    def tearDown(self):
        self.tmp.cleanup()

    def test_folder_non_recursive(self):
        exts = (".txt", ".md", ".markdown", ".rst")
        self.assertEqual(
            collect_files([str(self.root)], False, exts),
            [self.root / "a.txt", self.root / "b.md"])

    def test_folder_recursive(self):
        exts = (".txt", ".md", ".markdown", ".rst")
        self.assertEqual(
            collect_files([str(self.root)], True, exts),
            [self.root / "a.txt", self.root / "b.md",
             self.root / "sub" / "d.txt"])

    def test_single_file_target(self):
        self.assertEqual(
            collect_files([str(self.root / "c.py")], False, (".py",)),
            [self.root / "c.py"])

    def test_missing_target_warns_and_skips(self):
        err = StringIO()
        with redirect_stderr(err):
            found = collect_files([str(self.root / "nope.txt")],
                                  False, (".txt",))
        self.assertEqual(found, [])
        self.assertIn("not found", err.getvalue())

    def test_hidden_files_skipped_by_default(self):
        (self.root / ".hidden.md").write_text("hidden")
        exts = (".txt", ".md", ".markdown", ".rst")
        self.assertEqual(
            collect_files([str(self.root)], False, exts),
            [self.root / "a.txt", self.root / "b.md"])
        self.assertEqual(
            collect_files([str(self.root)], True, exts),
            [self.root / "a.txt", self.root / "b.md",
             self.root / "sub" / "d.txt"])

    def test_files_inside_hidden_folders_skipped_by_default(self):
        (self.root / ".cache").mkdir()
        (self.root / ".cache" / "e.txt").write_text("e")
        exts = (".txt", ".md", ".markdown", ".rst")
        self.assertEqual(
            collect_files([str(self.root)], True, exts),
            [self.root / "a.txt", self.root / "b.md",
             self.root / "sub" / "d.txt"])

    def test_all_includes_hidden_files_and_folders(self):
        (self.root / ".hidden.md").write_text("hidden")
        (self.root / ".cache").mkdir()
        (self.root / ".cache" / "e.txt").write_text("e")
        exts = (".txt", ".md", ".markdown", ".rst")
        self.assertEqual(
            collect_files([str(self.root)], True, exts, include_hidden=True),
            [self.root / ".cache" / "e.txt", self.root / ".hidden.md",
             self.root / "a.txt", self.root / "b.md",
             self.root / "sub" / "d.txt"])

    def test_direct_hidden_file_target_still_collected(self):
        # A file named directly on the command line is an explicit
        # request, so the hidden skip only applies to folder scans.
        hidden = self.root / ".hidden.md"
        hidden.write_text("hidden")
        self.assertEqual(
            collect_files([str(hidden)], False, (".md",)),
            [hidden])


class TestAllCLI(unittest.TestCase):
    def test_hidden_files_skipped_by_default_and_found_with_all(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "docs"
            folder.mkdir()
            (folder / "visible.md").write_text("hello world")
            (folder / ".hidden.md").write_text("secret words here")
            script = Path(__file__).resolve().parent.parent / "textstats.py"
            plain = subprocess.run(
                [sys.executable, str(script), str(folder)],
                capture_output=True, text=True)
            self.assertEqual(plain.returncode, 0)
            self.assertIn("visible.md", plain.stdout)
            self.assertNotIn(".hidden.md", plain.stdout)
            with_all = subprocess.run(
                [sys.executable, str(script), str(folder), "--all"],
                capture_output=True, text=True)
            self.assertEqual(with_all.returncode, 0)
            self.assertIn(".hidden.md", with_all.stdout)


class TestFolderScanNote(unittest.TestCase):
    def run_cli(self, *args):
        script = Path(__file__).resolve().parent.parent / "textstats.py"
        return subprocess.run([sys.executable, str(script), *args],
                              capture_output=True, text=True)

    def test_note_when_only_file_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            note_file = Path(tmp) / "notes.md"
            note_file.write_text("hello world")
            # An explicit --ext equal to the default still counts.
            result = self.run_cli(str(note_file), "--recursive",
                                  "--ext", ".txt,.md,.markdown,.rst")
            self.assertEqual(result.returncode, 0)
            self.assertIn("note: --recursive and --ext only apply to "
                          "folder scans", result.stderr)
            self.assertIn("notes.md", result.stdout)

    def test_note_on_stderr_keeps_json_parseable(self):
        with tempfile.TemporaryDirectory() as tmp:
            note_file = Path(tmp) / "notes.md"
            note_file.write_text("hello world")
            result = self.run_cli(str(note_file), "--all", "--json")
            self.assertEqual(result.returncode, 0)
            self.assertIn("note: --all only applies to folder scans",
                          result.stderr)
            self.assertEqual(json.loads(result.stdout)[0]["words"], 2)

    def test_no_note_for_folder_or_plain_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "docs"
            folder.mkdir()
            (folder / "a.md").write_text("hello world")
            result = self.run_cli(str(folder), "--recursive", "--all")
            self.assertEqual(result.returncode, 0)
            self.assertNotIn("note:", result.stderr)
            plain = self.run_cli(str(folder / "a.md"))
            self.assertNotIn("note:", plain.stderr)

    def test_helper_none_without_flags_or_existing_file(self):
        self.assertIsNone(folder_scan_note(["x.md"], False, False, False))
        self.assertIsNone(folder_scan_note(
            ["/nonexistent-xyz.md"], True, False, False))


class TestKeepStopwordsNote(unittest.TestCase):
    def run_cli(self, *args):
        script = Path(__file__).resolve().parent.parent / "textstats.py"
        return subprocess.run([sys.executable, str(script), *args],
                              capture_output=True, text=True)

    def test_note_when_top_zero_hides_top_words(self):
        with tempfile.TemporaryDirectory() as tmp:
            note_file = Path(tmp) / "notes.md"
            note_file.write_text("the cat and the dog")
            result = self.run_cli(str(note_file), "--top", "0",
                                  "--keep-stopwords", "--json")
            self.assertEqual(result.returncode, 0)
            self.assertIn("note: --keep-stopwords only applies to the "
                          "top-words list", result.stderr)
            # The note is on stderr, so --json stays parseable.
            self.assertEqual(json.loads(result.stdout)[0]["top_words"], [])

    def test_no_note_when_top_words_shown_or_flag_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            note_file = Path(tmp) / "notes.md"
            note_file.write_text("the cat and the dog")
            shown = self.run_cli(str(note_file), "--top", "3",
                                 "--keep-stopwords")
            self.assertEqual(shown.returncode, 0)
            self.assertNotIn("note:", shown.stderr)
            self.assertIn("the (2)", shown.stdout)
            absent = self.run_cli(str(note_file), "--top", "0")
            self.assertNotIn("note:", absent.stderr)

    def test_helper(self):
        self.assertIn("--top 0", keep_stopwords_note(0, True))
        self.assertIsNone(keep_stopwords_note(5, True))
        self.assertIsNone(keep_stopwords_note(0, False))


if __name__ == "__main__":
    unittest.main()
