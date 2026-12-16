import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import main as menu_app
from schedule import Schedule
from schedule_item import ScheduleItem

HEADER = "Subject,Catalog,Section,Component,Session,Units,TotEnrl,CapEnrl,Instructor\n"
FIXTURE_ROWS = [
    'BIO,141,D01,DED,8W1,4,19,30,"Abrahams,Shaheem"\n',
    'BIO,142,D01,DED,8W1,4,22,30,"Abrahams,Shaheem"\n',
    'BIO,142,D01L,LAB,8W1,0,22,30,"Abrahams,Shaheem"\n',
    'PHY,141,D01,DED,8W1,4,12,24,"Anderson Jr.,William"\n',
    'BIO,1410,D01,DED,8W1,4,5,30,"Zahn,Kim"\n',
    'CHM,111,D01,DED,8W1,4,10,30,"Mahfouz,Riham M"\n',
]


def write_csv(text):
    """Write text to a temp CSV and return its path."""
    handle, path = tempfile.mkstemp(suffix=".csv")
    with os.fdopen(handle, "w", newline="", encoding="utf-8") as file:
        file.write(text)
    return path


class ScheduleTestCase(unittest.TestCase):
    def setUp(self):
        self.path = write_csv(HEADER + "".join(FIXTURE_ROWS))
        self.addCleanup(os.remove, self.path)
        self.schedule = Schedule()
        self.schedule.load_csv(self.path)


class TestLoading(ScheduleTestCase):
    def test_fields_parsed_with_correct_types(self):
        item = self.schedule.get_section("BIO", "141", "D01")
        self.assertEqual(item.units, 4)
        self.assertEqual(item.tot_enrl, 19)
        self.assertEqual(item.cap_enrl, 30)
        self.assertIsInstance(item.units, int)
        self.assertIsInstance(item.catalog, str)
        self.assertEqual(item.instructor, "Abrahams,Shaheem")

    def test_all_fixture_rows_loaded_without_warnings(self):
        self.assertEqual(len(self.schedule), 6)
        self.assertEqual(self.schedule.warnings, [])

    def test_missing_file_raises_file_not_found(self):
        with self.assertRaises(FileNotFoundError):
            Schedule().load_csv("no_such_file.csv")

    def test_missing_column_raises_value_error(self):
        path = write_csv("Subject,Catalog\nBIO,141\n")
        self.addCleanup(os.remove, path)
        with self.assertRaises(ValueError):
            Schedule().load_csv(path)

    def test_malformed_number_row_skipped_and_reported(self):
        bad = HEADER + 'BIO,141,D01,DED,8W1,four,19,30,"A,B"\n' + FIXTURE_ROWS[1]
        path = write_csv(bad)
        self.addCleanup(os.remove, path)
        schedule = Schedule()
        self.assertEqual(schedule.load_csv(path), 1)
        self.assertEqual(len(schedule.warnings), 1)
        self.assertIn("Line 2 skipped", schedule.warnings[0])

    def test_blank_key_field_row_skipped(self):
        path = write_csv(HEADER + 'BIO,,D01,DED,8W1,4,19,30,"A,B"\n')
        self.addCleanup(os.remove, path)
        schedule = Schedule()
        self.assertEqual(schedule.load_csv(path), 0)
        self.assertEqual(len(schedule.warnings), 1)

    def test_utf8_bom_header_is_handled(self):
        path = write_csv("﻿" + HEADER + FIXTURE_ROWS[0])
        self.addCleanup(os.remove, path)
        schedule = Schedule()
        self.assertEqual(schedule.load_csv(path), 1)


class TestKeyAndStorage(ScheduleTestCase):
    def test_key_is_normalized_tuple(self):
        item = ScheduleItem(" bio ", " 141 ", " d01l ", "LAB", "8W1", 0, 1, 2, "A,B")
        self.assertEqual(item.get_key(), ("BIO", "141", "D01L"))

    def test_catalog_stays_a_string(self):
        item = ScheduleItem("BIO", "141", "D01", "DED", "8W1", 4, 1, 2, "A,B")
        self.assertEqual(item.get_key()[1], "141")

    def test_duplicate_key_skipped_and_first_record_kept(self):
        dup = HEADER + FIXTURE_ROWS[0] + 'bio,141,d01,LEC,DYN,3,1,1,"Other,Person"\n'
        path = write_csv(dup)
        self.addCleanup(os.remove, path)
        schedule = Schedule()
        self.assertEqual(schedule.load_csv(path), 1)
        self.assertEqual(len(schedule), 1)
        self.assertEqual(schedule.get_section("BIO", "141", "D01").component, "DED")
        self.assertEqual(len(schedule.warnings), 1)
        self.assertIn("Duplicate", schedule.warnings[0])

    def test_add_entry_returns_false_for_duplicate(self):
        item = ScheduleItem("BIO", "141", "D01", "DED", "8W1", 4, 1, 2, "A,B")
        self.assertFalse(self.schedule.add_entry(item))


class TestExactLookup(ScheduleTestCase):
    def test_existing_section_found_case_insensitively(self):
        item = self.schedule.get_section("bio", "142", "d01l")
        self.assertEqual(item.component, "LAB")

    def test_nonexistent_key_returns_none(self):
        self.assertIsNone(self.schedule.get_section("BIO", "999", "D01"))


class TestSearch(ScheduleTestCase):
    def keys(self, items):
        return [i.get_key() for i in items]

    def test_subject_only(self):
        self.assertEqual(
            self.keys(self.schedule.search(subject="bio")),
            [("BIO", "141", "D01"), ("BIO", "142", "D01"),
             ("BIO", "142", "D01L"), ("BIO", "1410", "D01")],
        )

    def test_subject_and_catalog_uses_equality_not_prefix(self):
        self.assertEqual(
            self.keys(self.schedule.search(subject="BIO", catalog="141")),
            [("BIO", "141", "D01")],
        )

    def test_section_only(self):
        self.assertEqual(
            self.keys(self.schedule.search(section="d01l")),
            [("BIO", "142", "D01L")],
        )

    def test_surname_case_insensitive(self):
        self.assertEqual(len(self.schedule.search(surname="ABRAHAMS")), 3)

    def test_surname_with_suffix_must_match_exactly(self):
        self.assertEqual(len(self.schedule.search(surname="Anderson")), 0)
        self.assertEqual(len(self.schedule.search(surname="anderson jr.")), 1)

    def test_combined_key_and_surname_narrows_to_one(self):
        result = self.schedule.search(subject="BIO", catalog="141", surname="abrahams")
        self.assertEqual(self.keys(result), [("BIO", "141", "D01")])

    def test_full_key_via_search_with_matching_surname(self):
        result = self.schedule.search("BIO", "141", "D01", "Abrahams")
        self.assertEqual(len(result), 1)
        self.assertEqual(self.schedule.search("BIO", "141", "D01", "Zahn"), [])

    def test_no_matches_returns_empty_list(self):
        self.assertEqual(self.schedule.search(subject="XYZ"), [])

    def test_all_blank_search_rejected_with_helpful_message(self):
        with self.assertRaises(ValueError) as context:
            self.schedule.search("", "  ", "", "")
        self.assertIn("at least one", str(context.exception))

    def test_results_sorted_with_numeric_catalog_order(self):
        catalogs = [i.catalog for i in self.schedule.search(subject="BIO")]
        self.assertEqual(catalogs, ["141", "142", "142", "1410"])

    def test_get_all_returns_every_section_sorted(self):
        self.assertEqual(self.keys(self.schedule.get_all())[0], ("BIO", "141", "D01"))
        self.assertEqual(len(self.schedule.get_all()), 6)


class TestFormatting(unittest.TestCase):
    def test_format_row_contains_fields(self):
        item = ScheduleItem("BIO", "141", "D01", "DED", "8W1", 4, 19, 30, "Abrahams,Shaheem")
        row = item.format_row()
        for text in ("BIO", "141", "D01", "DED", "8W1", "19/30", "Abrahams,Shaheem"):
            self.assertIn(text, row)


class TestSuppliedCsv(unittest.TestCase):
    """Integration checks against the real courses.csv."""

    @classmethod
    def setUpClass(cls):
        cls.schedule = Schedule()
        cls.schedule.load_csv(ROOT / "courses.csv")

    def test_known_row_fields(self):
        item = self.schedule.get_section("BIO", "141", "D01")
        self.assertEqual(item.instructor, "Abrahams,Shaheem")
        self.assertEqual((item.units, item.tot_enrl, item.cap_enrl), (4, 19, 30))

    def test_known_lab_row(self):
        item = self.schedule.get_section("CHM", "111", "01WL")
        self.assertEqual(item.component, "LAB")
        self.assertEqual(item.units, 0)

    def test_repeated_key_reported_once(self):
        duplicates = [w for w in self.schedule.warnings if "Duplicate" in w]
        self.assertEqual(len(duplicates), 1)
        self.assertIn("UMS", duplicates[0])

    def test_instructor_filter_on_real_data(self):
        result = self.schedule.search(subject="BIO", catalog="141", surname="abrahams")
        self.assertEqual([i.section for i in result], ["D01"])


class TestMenu(ScheduleTestCase):
    def run_menu(self, inputs):
        buffer = io.StringIO()
        with patch("builtins.input", side_effect=inputs), redirect_stdout(buffer):
            menu_app.run_menu(self.schedule)
        return buffer.getvalue()

    def test_successful_search_trace(self):
        output = self.run_menu(["3", "BIO", "141", "", "0"])
        self.assertIn("BIO", output)
        self.assertIn("Abrahams,Shaheem", output)
        self.assertIn("Total results: 1", output)
        self.assertIn("Goodbye.", output)

    def test_invalid_choice_then_no_match_trace(self):
        output = self.run_menu(["abc", "4", "Nobody", "0"])
        self.assertIn("'abc' is not a valid choice", output)
        self.assertIn("No matching courses found.", output)
        self.assertIn("Goodbye.", output)

    def test_blank_search_prompts_user(self):
        output = self.run_menu(["3", "", "", "", "0"])
        self.assertIn("at least one search criterion", output)

    def test_full_key_option_requires_all_parts(self):
        output = self.run_menu(["2", "BIO", "", "", "0"])
        self.assertIn("all required", output)


if __name__ == "__main__":
    unittest.main()
