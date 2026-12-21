import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import extras_rules as er  # noqa: E402


class UnitCodes(unittest.TestCase):
    def test_codes_removed(self):
        cases = {
            "Unit 2: Introduction to Accounting Principles [M/618/4154]": "Unit 2: Introduction to Accounting Principles",
            "Unit 2: Financial Accounting 2 [T/650/9637]": "Unit 2: Financial Accounting 2",
            "Unit 3 - Payroll (A/650/1234)": "Unit 3 - Payroll",
            "Unit 4 - K/615/0001 - Tax": "Unit 4 - - Tax",
            "Unit 5 - Costing [ R / 508 / 1234 ]": "Unit 5 - Costing",
            "Unit 6 - Ethics M/618/4154": "Unit 6 - Ethics",
        }
        for raw, want in cases.items():
            self.assertEqual(er.clean_unit_title(raw), want, raw)

    def test_plain_titles_untouched(self):
        for t in ["Unit 2 - Physical Activity and Nutrition Co-Ordination (PANCo) in Early Years",
                  "Unit 05 : Developing Organisational Vision and Strategic Direction",
                  "Unit 3 – Understand Child and Young Person Development",
                  "Unit 1 - Health and Safety (Level 2)"]:
            self.assertEqual(er.clean_unit_title(t), t)

    def test_file_name_has_no_code(self):
        name = er.podcast_file_name(er.clean_unit_title("Unit 2: Introduction to Accounting Principles [M/618/4154]"))
        self.assertEqual(name, "Unit_2-_Introduction_to_Accounting_Principles.mp4")


if __name__ == "__main__":
    unittest.main()
