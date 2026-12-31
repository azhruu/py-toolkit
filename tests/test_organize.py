#!/usr/bin/env python3
"""Unit tests for organize.py — categories, dry-run, clash-safe moves.

Run from the repo root:

    python -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from organize import (category_for, folders_that_would_be_pruned, organize,
                      prune_empty_folders, unique_dest)


class TestCategoryFor(unittest.TestCase):
    def test_known_extensions(self):
        cases = {
            "photo.jpg": "Images", "shot.PNG": "Images", "icon.svg": "Images",
            "report.pdf": "Documents", "notes.md": "Documents", "data.csv": "Documents",
            "song.mp3": "Audio", "clip.wav": "Audio",
            "movie.mp4": "Video", "recording.mkv": "Video",
            "backup.zip": "Archives", "archive.tar": "Archives",
            "script.py": "Code", "page.html": "Code", "config.json": "Code",
        }
        for name, expected in cases.items():
            with self.subTest(name=name):
                self.assertEqual(category_for(Path(name)), expected)

    def test_extension_match_is_case_insensitive(self):
        self.assertEqual(category_for(Path("PHOTO.JPEG")), "Images")
        self.assertEqual(category_for(Path("Doc.PDF")), "Documents")

    def test_unknown_and_missing_extension_is_other(self):
        self.assertEqual(category_for(Path("mystery.xyz")), "Other")
        self.assertEqual(category_for(Path("README")), "Other")
        self.assertEqual(category_for(Path(".gitignore")), "Other")


class TestUniqueDest(unittest.TestCase):
    def test_no_clash_returns_same_path(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "photo.jpg"
            self.assertEqual(unique_dest(dest), dest)

    def test_clash_gets_numeric_suffix(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            dest = folder / "photo.jpg"
            dest.write_bytes(b"x")
            self.assertEqual(unique_dest(dest), folder / "photo (1).jpg")
            (folder / "photo (1).jpg").write_bytes(b"x")
            self.assertEqual(unique_dest(dest), folder / "photo (2).jpg")


class TestOrganize(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self._tmp.name)
        for name, content in {
            "photo.jpg": b"img", "notes.txt": b"hi", "song.mp3": b"au",
            "movie.mp4": b"vid", "data.zip": b"zip", "script.py": b"py",
            "mystery.xyz": b"?",
        }.items():
            (self.folder / name).write_bytes(content)

    def tearDown(self):
        self._tmp.cleanup()

    def test_moves_files_into_category_folders(self):
        self.assertEqual(organize(self.folder), 0)
        self.assertTrue((self.folder / "Images" / "photo.jpg").exists())
        self.assertTrue((self.folder / "Documents" / "notes.txt").exists())
        self.assertTrue((self.folder / "Audio" / "song.mp3").exists())
        self.assertTrue((self.folder / "Video" / "movie.mp4").exists())
        self.assertTrue((self.folder / "Archives" / "data.zip").exists())
        self.assertTrue((self.folder / "Code" / "script.py").exists())
        self.assertTrue((self.folder / "Other" / "mystery.xyz").exists())
        left = [p for p in self.folder.iterdir() if p.is_file()]
        self.assertEqual(left, [])

    def test_dry_run_moves_nothing(self):
        self.assertEqual(organize(self.folder, dry_run=True), 0)
        self.assertTrue((self.folder / "photo.jpg").exists())
        self.assertFalse((self.folder / "Images").exists())

    def test_name_clash_never_overwrites(self):
        images = self.folder / "Images"
        images.mkdir()
        (images / "photo.jpg").write_bytes(b"existing")
        self.assertEqual(organize(self.folder), 0)
        self.assertEqual((images / "photo.jpg").read_bytes(), b"existing")
        self.assertEqual((images / "photo (1).jpg").read_bytes(), b"img")

    def test_hidden_files_and_subfolders_are_left_alone(self):
        (self.folder / ".hidden").write_bytes(b"secret")
        sub = self.folder / "keepme"
        sub.mkdir()
        (sub / "inner.txt").write_bytes(b"stay")
        self.assertEqual(organize(self.folder), 0)
        self.assertTrue((self.folder / ".hidden").exists())
        self.assertTrue((sub / "inner.txt").exists())

    def test_all_includes_hidden_files(self):
        (self.folder / ".hidden.txt").write_bytes(b"secret")
        (self.folder / "visible.txt").write_bytes(b"hi")
        self.assertEqual(organize(self.folder, include_hidden=True), 0)
        self.assertTrue((self.folder / "Documents" / ".hidden.txt").exists())
        self.assertTrue((self.folder / "Documents" / "visible.txt").exists())

    def test_missing_folder_returns_error(self):
        self.assertEqual(organize(self.folder / "no-such-folder"), 1)

    def test_file_where_category_folder_must_go_refuses_and_moves_nothing(self):
        import io
        from contextlib import redirect_stderr
        (self.folder / "Other").write_bytes(b"blocker")
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(organize(self.folder), 1)
        self.assertIn("Other", err.getvalue())
        self.assertIn("not a folder", err.getvalue())
        # Nothing moved, no category folder created part-way through.
        self.assertTrue((self.folder / "photo.jpg").exists())
        self.assertTrue((self.folder / "Other").is_file())
        self.assertFalse((self.folder / "Images").exists())

    def test_blocked_category_folder_refuses_dry_run_too(self):
        (self.folder / "Other").write_bytes(b"blocker")
        self.assertEqual(organize(self.folder, dry_run=True), 1)
        self.assertTrue((self.folder / "photo.jpg").exists())

    def test_blocker_for_an_unneeded_category_does_not_refuse(self):
        # No image to move, so the Images folder is never needed: the
        # file named Images is itself tidied into Other like any file.
        (self.folder / "photo.jpg").unlink()
        (self.folder / "Images").write_bytes(b"not a folder")
        self.assertEqual(organize(self.folder), 0)
        self.assertTrue((self.folder / "Other" / "Images").exists())
        self.assertTrue((self.folder / "Documents" / "notes.txt").exists())

    def test_recursive_blocker_refuses_and_moves_nothing(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Images").write_bytes(b"blocker")
            sub = root / "sub"
            sub.mkdir()
            (sub / "photo.jpg").write_bytes(b"img")
            self.assertEqual(organize(root, recursive=True), 1)
            self.assertTrue((sub / "photo.jpg").exists())
            self.assertTrue((root / "Images").is_file())


class TestOrganizeRecursive(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self._tmp.name)
        (self.folder / "sub").mkdir()
        (self.folder / "sub" / "deep").mkdir()
        (self.folder / "sub" / "photo.jpg").write_bytes(b"img")
        (self.folder / "sub" / "deep" / "notes.txt").write_bytes(b"hi")
        (self.folder / "top.mp3").write_bytes(b"au")

    def tearDown(self):
        self._tmp.cleanup()

    def test_recursive_moves_nested_files_to_top_level_categories(self):
        self.assertEqual(organize(self.folder, recursive=True), 0)
        self.assertTrue((self.folder / "Images" / "photo.jpg").exists())
        self.assertTrue((self.folder / "Documents" / "notes.txt").exists())
        self.assertTrue((self.folder / "Audio" / "top.mp3").exists())
        self.assertFalse((self.folder / "sub" / "photo.jpg").exists())
        self.assertFalse((self.folder / "sub" / "deep" / "notes.txt").exists())

    def test_recursive_dry_run_moves_nothing(self):
        self.assertEqual(organize(self.folder, dry_run=True, recursive=True), 0)
        self.assertTrue((self.folder / "sub" / "photo.jpg").exists())
        self.assertFalse((self.folder / "Images").exists())

    def test_files_already_in_a_category_folder_are_left_alone(self):
        images = self.folder / "Images"
        images.mkdir()
        (images / "old.jpg").write_bytes(b"old")
        self.assertEqual(organize(self.folder, recursive=True), 0)
        self.assertTrue((images / "old.jpg").exists())

    def test_files_already_in_other_are_left_alone(self):
        # "Other" is the catch-all category folder, not a key of
        # CATEGORIES — re-running --recursive must not re-collect its
        # files and rename each with a " (1)" suffix against itself.
        other = self.folder / "Other"
        other.mkdir()
        (other / "mystery.xyz").write_bytes(b"m")
        self.assertEqual(organize(self.folder, recursive=True), 0)
        self.assertTrue((other / "mystery.xyz").exists())
        self.assertFalse((other / "mystery (1).xyz").exists())

    def test_hidden_nested_files_and_folders_are_skipped(self):
        (self.folder / "sub" / ".secret.txt").write_bytes(b"s")
        hidden = self.folder / ".cache"
        hidden.mkdir()
        (hidden / "cached.jpg").write_bytes(b"c")
        self.assertEqual(organize(self.folder, recursive=True), 0)
        self.assertTrue((self.folder / "sub" / ".secret.txt").exists())
        self.assertTrue((hidden / "cached.jpg").exists())

    def test_all_recursive_includes_hidden_folders_but_not_vcs(self):
        hidden = self.folder / ".cache"
        hidden.mkdir()
        (hidden / "cached.jpg").write_bytes(b"c")
        (self.folder / "sub" / ".secret.txt").write_bytes(b"s")
        git = self.folder / ".git"
        git.mkdir()
        (git / "config").write_bytes(b"[core]")
        self.assertEqual(organize(self.folder, recursive=True,
                                  include_hidden=True), 0)
        self.assertTrue((self.folder / "Images" / "cached.jpg").exists())
        self.assertTrue((self.folder / "Documents" / ".secret.txt").exists())
        # --all must never dismantle a repository
        self.assertTrue((git / "config").exists())

    def test_same_name_in_two_subfolders_gets_a_suffix(self):
        (self.folder / "other").mkdir()
        (self.folder / "other" / "photo.jpg").write_bytes(b"img2")
        self.assertEqual(organize(self.folder, recursive=True), 0)
        # "other" sorts before "sub", so its photo.jpg takes the plain name.
        self.assertEqual((self.folder / "Images" / "photo.jpg").read_bytes(), b"img2")
        self.assertEqual((self.folder / "Images" / "photo (1).jpg").read_bytes(), b"img")


class TestOrganizePrune(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self._tmp.name)
        (self.folder / "sub").mkdir()
        (self.folder / "sub" / "deep").mkdir()
        (self.folder / "sub" / "photo.jpg").write_bytes(b"img")
        (self.folder / "sub" / "deep" / "notes.txt").write_bytes(b"hi")
        # A folder whose only file is hidden: the file stays, so the
        # folder must survive pruning.
        (self.folder / "keepme").mkdir()
        (self.folder / "keepme" / ".secret.txt").write_bytes(b"s")
        (self.folder / "top.mp3").write_bytes(b"au")

    def tearDown(self):
        self._tmp.cleanup()

    def test_prune_removes_folders_emptied_by_recursive_move(self):
        self.assertEqual(organize(self.folder, recursive=True, prune=True), 0)
        self.assertTrue((self.folder / "Images" / "photo.jpg").exists())
        self.assertTrue((self.folder / "Documents" / "notes.txt").exists())
        self.assertFalse((self.folder / "sub").exists())
        self.assertTrue((self.folder / "keepme").exists())
        self.assertTrue((self.folder / "keepme" / ".secret.txt").exists())

    def test_prune_collapses_a_nested_empty_chain(self):
        (self.folder / "sub" / "deep" / "deeper").mkdir()
        (self.folder / "sub" / "deep" / "deeper" / "x.py").write_bytes(b"py")
        self.assertEqual(organize(self.folder, recursive=True, prune=True), 0)
        self.assertTrue((self.folder / "Code" / "x.py").exists())
        self.assertFalse((self.folder / "sub").exists())

    def test_prune_is_off_by_default(self):
        self.assertEqual(organize(self.folder, recursive=True), 0)
        self.assertTrue((self.folder / "sub").exists())
        self.assertTrue((self.folder / "sub" / "deep").exists())

    def test_prune_without_recursive_removes_nothing(self):
        self.assertEqual(organize(self.folder, prune=True), 0)
        self.assertTrue((self.folder / "sub" / "photo.jpg").exists())

    def test_prune_without_recursive_says_so(self):
        import io
        from contextlib import redirect_stdout
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(organize(self.folder, prune=True), 0)
        self.assertIn("--prune", out.getvalue())
        self.assertIn("--recursive", out.getvalue())
        self.assertTrue((self.folder / "sub" / "photo.jpg").exists())

    def test_prune_with_recursive_does_not_warn(self):
        import io
        from contextlib import redirect_stdout
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(organize(self.folder, recursive=True, prune=True), 0)
        self.assertNotIn("nothing was pruned", out.getvalue())
        self.assertFalse((self.folder / "sub").exists())

    def test_prune_with_dry_run_removes_nothing(self):
        self.assertEqual(organize(self.folder, recursive=True, prune=True,
                                  dry_run=True), 0)
        self.assertTrue((self.folder / "sub" / "photo.jpg").exists())
        self.assertFalse((self.folder / "Images").exists())

    def test_prune_dry_run_previews_folders_it_would_remove(self):
        import io
        from contextlib import redirect_stdout
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(organize(self.folder, recursive=True, prune=True,
                                      dry_run=True), 0)
        text = out.getvalue()
        # Deepest first, matching a real prune; keepme holds a hidden
        # file that stays, so it is never previewed for removal.
        self.assertIn("would remove empty folder: sub/deep", text)
        self.assertIn("would remove empty folder: sub\n", text)
        self.assertLess(text.index("sub/deep"), text.index("folder: sub\n"))
        self.assertNotIn("keepme", text)
        self.assertIn("Would remove 2 empty folder(s).", text)
        self.assertTrue((self.folder / "sub" / "deep" / "notes.txt").exists())

    def test_prune_dry_run_preview_matches_the_real_run(self):
        import io
        from contextlib import redirect_stdout
        out = io.StringIO()
        with redirect_stdout(out):
            organize(self.folder, recursive=True, prune=True, dry_run=True)
        previewed = [line.split(": ", 1)[1] for line in out.getvalue().splitlines()
                      if line.startswith("would remove empty folder: ")]
        out = io.StringIO()
        with redirect_stdout(out):
            organize(self.folder, recursive=True, prune=True)
        self.assertEqual(len(previewed), 2)
        for rel in previewed:
            self.assertFalse((self.folder / rel).exists())
        self.assertIn("Removed 2 empty folder(s).", out.getvalue())
        self.assertTrue((self.folder / "keepme").exists())

    def test_prune_dry_run_never_previews_category_folders(self):
        (self.folder / "Images").mkdir()  # pre-existing and empty
        (self.folder / "Other").mkdir()   # the catch-all is a category too
        import io
        from contextlib import redirect_stdout
        out = io.StringIO()
        with redirect_stdout(out):
            organize(self.folder, recursive=True, prune=True, dry_run=True)
        self.assertNotIn("folder: Images", out.getvalue())
        self.assertNotIn("folder: Other", out.getvalue())
        # And a real run keeps both, empty or not.
        organize(self.folder, recursive=True, prune=True)
        self.assertTrue((self.folder / "Images").exists())
        self.assertTrue((self.folder / "Other").exists())

    def test_folders_that_would_be_pruned_helper(self):
        moved = [self.folder / "sub" / "photo.jpg",
                 self.folder / "sub" / "deep" / "notes.txt"]
        self.assertEqual(folders_that_would_be_pruned(self.folder, moved),
                         [self.folder / "sub" / "deep", self.folder / "sub"])
        # If the deep file stays, neither folder can go.
        self.assertEqual(
            folders_that_would_be_pruned(self.folder, moved[:1]), [])

    def test_prune_never_removes_category_folders(self):
        images = self.folder / "Images"
        images.mkdir()  # pre-existing and empty — must survive
        self.assertEqual(organize(self.folder, recursive=True, prune=True), 0)
        self.assertTrue(images.exists())
        self.assertTrue((images / "photo.jpg").exists())

    def test_prune_empty_folders_helper(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "empty").mkdir()
            (root / "busy").mkdir()
            (root / "busy" / "file.txt").write_bytes(b"x")
            self.assertEqual(prune_empty_folders(root), 1)
            self.assertFalse((root / "empty").exists())
            self.assertTrue((root / "busy").exists())


if __name__ == "__main__":
    unittest.main()
