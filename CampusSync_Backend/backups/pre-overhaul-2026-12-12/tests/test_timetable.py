"""Timetable parser and importer tests.

Run with: python -m unittest discover -s tests -v
"""

import tempfile
import unittest
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import database
import timetable_data
from parse_timetable import TimetableParseError, parse_timetable_pdf
from timetable_data import TimetableImportError, query_timetable, upsert_timetable


ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "timetables" / "CSDS-C.pdf"


class TimetableParserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = parse_timetable_pdf(PDF)

    def test_all_rows_are_represented_once(self):
        self.assertEqual(len(self.records), 21)
        keys = {tuple(record.values()) for record in self.records}
        self.assertEqual(len(keys), 21)

    def test_legend_titles_faculty_and_rooms_are_resolved(self):
        first = self.records[0]
        self.assertEqual(first["day_of_week"], "Monday")
        self.assertEqual(first["start_time"], "09:00")
        self.assertEqual(first["end_time"], "10:00")
        self.assertIn("Indian Knowledge System", first["subject"])
        self.assertIn("SLG", first["faculty"])
        self.assertEqual(first["room"], "E216")
        self.assertTrue(all(record["faculty"] != "TBA" for record in self.records))
        self.assertTrue(all(record["subject"] != record["subject_code"] for record in self.records))

    def test_metadata_and_lab_batches(self):
        self.assertTrue(all(record["academic_year"] == "2026-27" for record in self.records))
        self.assertTrue(all(record["term"] == "1" for record in self.records))
        batches = {record["lab_batch"] for record in self.records if record["lab_batch"]}
        self.assertEqual(batches, {"B1", "B2", "B3"})
        self.assertTrue(
            all(record["lab_batch"] is None for record in self.records if record["slot_type"] == "Lecture")
        )

    def test_invalid_source_is_rejected(self):
        with self.assertRaises(TimetableParseError):
            parse_timetable_pdf(ROOT / "requirement.txt")


class TimetableImporterTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        db_path = Path(self.temp_dir.name) / "timetable-test.db"
        self.engine = create_engine(f"sqlite:///{db_path.as_posix()}")
        database.Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        self.records = parse_timetable_pdf(PDF)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        self.temp_dir.cleanup()

    def test_import_is_idempotent(self):
        first = upsert_timetable(
            self.db, self.records, source_file="CSDS-C.pdf", source_hash="a" * 64
        )
        self.assertEqual((first["inserted"], first["updated"]), (21, 0))
        self.db.commit()

        second = upsert_timetable(
            self.db, self.records, source_file="CSDS-C.pdf", source_hash="a" * 64
        )
        self.assertEqual((second["inserted"], second["updated"]), (0, 21))
        self.db.commit()

        count = self.db.query(timetable_data.TimetableEntry).count()
        self.assertEqual(count, 21)

    def test_room_and_faculty_changes_update_existing_rows(self):
        upsert_timetable(self.db, self.records, source_file="CSDS-C.pdf", source_hash="a" * 64)
        self.db.commit()

        changed = [dict(record) for record in self.records]
        changed[0]["room"] = "E999"
        changed[0]["faculty"] = "NEW (New Faculty)"
        result = upsert_timetable(
            self.db, changed, source_file="CSDS-C.pdf", source_hash="b" * 64
        )
        self.db.commit()

        self.assertEqual((result["inserted"], result["updated"]), (0, 21))
        self.assertEqual(self.db.query(timetable_data.TimetableEntry).count(), 21)
        stored = (
            self.db.query(timetable_data.TimetableEntry)
            .filter(timetable_data.TimetableEntry.day_of_week == changed[0]["day_of_week"])
            .filter(timetable_data.TimetableEntry.start_time == changed[0]["start_time"])
            .filter(timetable_data.TimetableEntry.subject == changed[0]["subject"])
            .one()
        )
        self.assertEqual(stored.room, "E999")
        self.assertEqual(stored.faculty, "NEW (New Faculty)")

    def test_replace_rebuilds_the_cohort(self):
        upsert_timetable(self.db, self.records, source_file="CSDS-C.pdf", source_hash="a" * 64)
        self.db.commit()
        result = upsert_timetable(
            self.db,
            self.records[:5],
            source_file="CSDS-C.pdf",
            source_hash="b" * 64,
            replace=True,
        )
        self.db.commit()
        self.assertEqual(result["inserted"], 5)
        self.assertEqual(self.db.query(timetable_data.TimetableEntry).count(), 5)
        self.assertTrue(
            all(row.source_hash == "b" * 64 for row in self.db.query(timetable_data.TimetableEntry))
        )

    def test_cohort_queries(self):
        upsert_timetable(self.db, self.records, source_file="CSDS-C.pdf", source_hash="a" * 64)
        self.db.commit()

        monday = query_timetable(self.db, branch="CSDS", division="C", day_of_week="Monday")
        self.assertTrue(monday)
        self.assertTrue(all(row.day_of_week == "Monday" for row in monday))

        batch_b1 = query_timetable(self.db, branch="csds", division="c", lab_batch="B1")
        self.assertTrue(any(row.lab_batch == "B1" for row in batch_b1))
        self.assertTrue(all(row.lab_batch in (None, "B1") for row in batch_b1))

        groups = timetable_data.available_cohorts(self.db)
        self.assertTrue(any(group["branch"] == "CSDS" and group["division"] == "C" for group in groups))
        self.assertTrue(any(group["lab_batch"] == "B1" for group in groups))

    def test_validation_errors(self):
        with self.assertRaises(TimetableImportError):
            query_timetable(self.db, branch="", division="C")
        bad = dict(self.records[0])
        bad["slot_type"] = "Seminar"
        with self.assertRaises(TimetableImportError):
            upsert_timetable(self.db, [bad])


if __name__ == "__main__":
    unittest.main()
