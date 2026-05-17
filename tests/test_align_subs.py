import tempfile
import unittest
from pathlib import Path

import align_subs


class EpisodeParsingTests(unittest.TestCase):
    def test_extract_episode_common_anime_patterns(self) -> None:
        cases = {
            "[Group] Show S01E12 1080p": 12,
            "Show 第03话 x264": 3,
            "Show Ep.07 10bit": 7,
            "Show - 08v2 [ABCDEF12]": 8,
            "Show [09v3]": 9,
        }
        for stem, expected in cases.items():
            with self.subTest(stem=stem):
                self.assertEqual(align_subs.extract_episode(stem), expected)

    def test_guess_title_strips_release_noise_and_episode(self) -> None:
        self.assertEqual(
            align_subs.guess_title("[VCB-Studio] Guilty.Crown - 01 [1080p][x265]"),
            "Guilty Crown",
        )


class PlanAndUndoTests(unittest.TestCase):
    def test_copy_rename_and_undo_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            video = root / "video"
            subs = root / "subs"
            video.mkdir()
            subs.mkdir()
            (video / "[Group] Guilty.Crown - 01 [1080p].mkv").write_text("video1")
            (video / "[Group] Guilty.Crown - 02 [1080p].mkv").write_text("video2")
            (subs / "Subtitle EP01.ass").write_text("sub1")
            (subs / "Subtitle EP02.ass").write_text("sub2")
            history = root / "history.json"

            plan, skipped, unmatched = align_subs.build_plan(
                video, subs, rename_title="Guilty Crown"
            )
            self.assertEqual(len(plan), 2)
            self.assertEqual(skipped, [])
            self.assertEqual(unmatched, [])

            successful, errors = align_subs.execute_plan(plan, move=False)
            self.assertEqual(len(successful), 2)
            self.assertEqual(errors, [])
            align_subs.record_operation("copy", successful, history)

            self.assertTrue((video / "Guilty Crown [EP01].mkv").exists())
            self.assertEqual((video / "Guilty Crown [EP01].ass").read_text(), "sub1")

            record = align_subs.load_history(history)[0]
            undone, undo_errors = align_subs.undo_operation(record)

            self.assertEqual(len(undone), 2)
            self.assertEqual(undo_errors, [])
            self.assertTrue((video / "[Group] Guilty.Crown - 01 [1080p].mkv").exists())
            self.assertFalse((video / "Guilty Crown [EP01].ass").exists())

    def test_duplicate_secondary_episode_is_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            video = root / "video"
            subs = root / "subs"
            video.mkdir()
            subs.mkdir()
            (video / "Show - 01.mkv").write_text("video")
            (subs / "A EP01.ass").write_text("sub a")
            (subs / "B EP01.ass").write_text("sub b")

            plan, skipped, unmatched = align_subs.build_plan(video, subs)

            self.assertEqual(plan, [])
            self.assertEqual(len(skipped), 1)
            self.assertIn("multiple .ass for episode 1", skipped[0][1])
            self.assertEqual(unmatched, [])


if __name__ == "__main__":
    unittest.main()
