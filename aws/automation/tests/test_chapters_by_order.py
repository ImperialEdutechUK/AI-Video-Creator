"""Units whose lesson titles don't say "Chapter N": chapters are found by
elimination and order, and each PDF's cover must agree. Titles and covers are
real ones from the Level 5 Extended Diploma in Health and Social Care."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import creator  # noqa: E402
import wordpress as W  # noqa: E402

T = ["Understand The Factors Affecting Recruitment and Selection in Health and Social Care",
     "Understand The Recruitment and Selection Processes in Health and Social Care",
     "Understand How to Support the Retention of Staff in Health and Social Care"]
EXTRAS = ["Unit 08 – Activity", "Unit 08 – Summary", "Unit 08-Podcast Summary",
          "Assignment Brief – Recruitment and Retention of Staff in Health and Social Care"]


def find(titles):
    return [(c.number, c.title) for c in W.chapters_by_order(8, [(str(i), t) for i, t in enumerate(titles)])]


class FakeSite(W.WordPress):
    def __init__(self, titles):
        super().__init__([], "")
        self.titles = titles

    def course_info(self, url):
        return "1", "Course", "ATHE"

    def curriculum(self, post_id):
        return ([("section", "Unit 08: Recruitment", "")] + [("item", str(i), t) for i, t in enumerate(self.titles)]
                + [("section", "Submit Your Assignments", ""), ("item", "99", "Assignment Submissions : ATHE")])

    def chapter_pdfs(self, post_id):
        return [f"https://x/{post_id}.pdf"]


class Finding(unittest.TestCase):
    want = list(enumerate(T, 1))

    def test_with_quick_recaps(self):
        titles = [x for n, t in self.want for x in (t, f"Chapter {n:02d}: Quick Recap")]
        self.assertEqual(find(titles + EXTRAS), self.want)

    def test_without_quick_recaps(self):
        self.assertEqual(find(T + EXTRAS), self.want)

    def test_recaps_that_disagree_stop_the_unit(self):
        for titles in ([T[0], "Chapter 02: Quick Recap", T[1]],                     # wrong number
                       [T[0], T[1], "Chapter 01: Quick Recap"],                     # an unknown extra lesson
                       [T[0], "Chapter 01: Quick Recap", T[1]]):                    # one more lesson than recaps
            with self.assertRaises(W.WordPressError):
                find(titles)

    def test_real_titles_that_mention_an_extra_word_are_kept(self):
        titles = ["Understand Physical Activity", "Activity Planning in Care", "Summary Reports and Records"]
        self.assertEqual([t for _, t in find(titles)], titles)

    def test_unit_uses_order_only_when_no_title_has_a_number(self):
        u = FakeSite(T + EXTRAS).unit("x", 8)
        self.assertEqual([(c.number, c.by_order, len(c.pdf_urls)) for c in u.chapters], [(n, True, 1) for n in (1, 2, 3)])
        u = FakeSite(["Introduction", "Chapter 1 - A", "Chapter 01: Quick Recap", "Chapter 2 - B"]).unit("x", 8)
        self.assertEqual([(c.number, c.title, c.by_order) for c in u.chapters],
                         [(1, "Chapter 1 - A", False), (2, "Chapter 2 - B", False)])

    def test_unit_with_only_extras_still_has_no_chapters(self):
        with self.assertRaisesRegex(W.WordPressError, "has no 'Chapter"):
            FakeSite(EXTRAS).unit("x", 8)


class Cover(unittest.TestCase):
    LEFTOVER = "TQUK Level 3 Diploma for Residential Childcare (RQF) Unit 05 Chapter 01 - Understand Uncertainty. "
    TITLE = "Understand the Structure, Purpose and Operating Environment of the Chosen Adult Care Service"

    def check(self, text, n, title=None):
        return creator.cover_text_problem(text, title or self.TITLE, n)

    def test_matching_cover(self):
        self.assertIsNone(self.check("ATHE Chapter 01 - " + self.TITLE.replace(", ", ","), 1))
        self.assertIsNone(self.check("ATHE " + self.TITLE, 2))  # no number shown

    def test_leftover_text_of_another_course_is_ignored(self):
        self.assertIsNone(self.check(self.LEFTOVER + "Chapter 03 - " + self.TITLE, 3))
        self.assertIn("says Chapter 3", self.check(self.LEFTOVER + "Chapter 03 - " + self.TITLE, 1))

    def test_wrong_or_unreadable_cover(self):
        self.assertIn("does not show", self.check("ATHE Chapter 01 Something else", 1))
        self.assertIn("does not show", self.check("", 1))


if __name__ == "__main__":
    unittest.main()
