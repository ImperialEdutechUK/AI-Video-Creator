"""creator.text_matches: the check that a chapter PDF linked in WordPress is
really this course's unit. Texts are the start of real chapter PDFs."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import creator  # noqa: E402

DOTS = " " + "." * 40 + " 1 "


class SharedPathwayUnits(unittest.TestCase):
    """Units shared by a course's pathways / Extended version carry the shared name."""

    def test_pathway_in_brackets(self):
        text = ("0 | P a g e ATHE Level 5 Extended Diploma in Computing Understand Opportunities and Drivers "
                "for Digital Transformation. Table of Contents Chapter 01" + DOTS)
        self.assertIsNone(creator.text_matches(
            text, "Level 5 Extended Diploma in Computing (Software Engineer) – RQF", 1))

    def test_extended_course_uses_plain_diploma_pdf(self):
        text = ("ATHE Level 6 Diploma in Management (RQF) Understand how leadership and management skills "
                "support the achievement of organisational objectives Table of Contents" + DOTS)
        self.assertIsNone(creator.text_matches(
            text, "Level 6 Diploma in Management (Sales and Marketing) – RQF", 2))

    def test_shorter_course_name_on_pdf(self):
        text = ("1 | P a g e ATHE Level 4 in Business Management ©Imperial Learning Ltd ATHE Level 4 in "
                "Business Management Understanding the Key Features of Resource Management" + DOTS)
        self.assertIsNone(creator.text_matches(
            text, "Level 4 Extended Diploma in Business and Management (RQF)", 5))


class LetterSpacedHeadings(unittest.TestCase):
    def test_letter_spaced_level_and_course(self):
        text = ("ATHE L e v e l 3 A w a r d i n I n f o r m a t i o n a n d D i g i t a l T e c h n o l o g i e s "
                "U n i t 1 C h a p t e r 0 1 - U n d e r s t a n d t h e r e l e v a n c e o f m a t h e m a t i c s "
                "i n c o m p u t i n g Chapter 01 Understand the relevance of mathematics in computing" + DOTS)
        self.assertIsNone(creator.text_matches(
            text, "Level 3 Award in Introduction to Computing Mathematics (RQF)", 1))

    def test_letter_spaced_other_unit_is_still_caught(self):
        text = ("ATHE i Level 3 Certificate n I n f o r m a t i o n a n d D i g i t a l T e c h n o l o g i e s "
                "U n i t 2 C h a p t e r 0 1 - U n d e r s t a n d t h e r e l e v a n c e" + DOTS)
        self.assertIn("Unit 2, not Unit 1", creator.text_matches(
            text, "Level 3 Certificate in Information and Digital Technologies (RQF)", 1) or "")


class UnitNumbers(unittest.TestCase):
    def test_cross_reference_to_another_unit_is_not_its_unit(self):
        text = ("ATHE Level 3 Diploma in Small Business and Social Enterprise Start-up (RQF) Chapter 1 - "
                "The importance of quality standards in an enterprise start-up. Keep the enterprise you "
                "researched in Unit 1 beside you as you read.")
        self.assertIsNone(creator.text_matches(
            text, "Level 3 Diploma in Small Business and Social Enterprise Start-up (RQF)", 3))

    def test_pdf_for_another_unit(self):
        text = ("ATHE Level 3 Certificate in Information and Digital Technologies (2024) Unit 3 Chapter 01 - "
                "Understand the Basics of Cyber Security Table of Contents" + DOTS)
        self.assertIn("Unit 3, not Unit 2", creator.text_matches(
            text, "Level 3 Certificate in Information and Digital Technologies (RQF)", 2) or "")

    def test_leftover_header_beside_own_unit_is_accepted(self):
        # A template header from another document stays; the content and its own unit are right.
        text = ("1 | Page ATHE Level 6 Extended Diploma In Management (RQF) © Imperial Learning Ltd TQUK Level 4 "
                "Diploma for Higher Level Teaching Assistants A/615/7085 Unit 5 Awareness of Special Educational "
                "Needs ATHE Level 6 Extended Diploma in Management (RQF) Unit 01 Chapter 01 - Understand "
                "Strategic Leadership and Management in Organisations")
        self.assertIsNone(creator.text_matches(
            text, "Level 6 Extended Diploma in Management (Managing People) – RQF", 1))


class WrongPdfsStillCaught(unittest.TestCase):
    def test_other_level(self):
        text = ("ATHE Level 5 Diploma in Law Understanding the Key Principles of Contract Law Table of Contents "
                "1.1 Key Principles of Contract Law" + DOTS)
        self.assertIn("not for a Level 3 course", creator.text_matches(text, "Level 3 Diploma in Law (RQF)", 2) or "")

    def test_other_course_same_level(self):
        text = ("NCFE CACHE Level 4 Diploma in Adult Care Understand Equality, Diversity and Inclusion Contents "
                "Unit Introduction" + DOTS)
        self.assertIn("another course", creator.text_matches(
            text, "Level 4 Diploma in Early Learning and Childcare", 4) or "")

    def test_scanned_pdf_without_text_is_allowed(self):
        self.assertIsNone(creator.text_matches("", "Level 3 Diploma in Law (RQF)", 2))


if __name__ == "__main__":
    unittest.main()
