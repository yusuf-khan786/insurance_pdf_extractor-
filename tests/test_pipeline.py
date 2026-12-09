import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

import main
from reportlab.pdfgen import canvas
from data_cleaner import (
    DataCleaningError,
    clean_policy_data,
    validate_policy_data,
)
from database.db_connection import (
    DatabaseError,
    get_policy,
    inspect_table_schema,
    save_policy,
)
from pdf_reader import PDFProcessingError, extract_pdf_text, find_pdf_files
from regex_extractor import PATTERNS, extract_policy_data


PROJECT_DIR = Path(__file__).resolve().parents[1]
SAMPLE_PDF = PROJECT_DIR / "policies" / "sample_health_policy.pdf"
EXPECTED_FIELDS = {
    "insurance_company",
    "policy_number",
    "policy_holder",
    "policy_type",
    "sum_insured",
    "premium_amount",
    "policy_start_date",
    "policy_expiry_date",
    "contact_number",
    "email",
    "nominee_name",
    "hospitalization_cover",
    "room_rent_limit",
    "waiting_period",
}
SAMPLE_POLICY = {
    "insurance_company": "SecureCare Insurance",
    "policy_number": "SCI202600123",
    "policy_holder": "Rahul Sharma",
    "policy_type": "Individual Health Insurance",
    "sum_insured": "Rs. 500000",
    "premium_amount": "Rs. 12500",
    "policy_start_date": "01-01-2026",
    "policy_expiry_date": "31-12-2026",
    "contact_number": "9876543210",
    "email": "rahul@example.com",
    "nominee_name": "Priya Sharma",
    "hospitalization_cover": "Included",
    "room_rent_limit": "Rs. 5000 per day",
    "waiting_period": "36 Months",
}


class PDFAndExtractionTests(unittest.TestCase):
    def test_existing_sample_extracts_all_14_fields(self):
        text, page_count = extract_pdf_text(SAMPLE_PDF)
        extracted = extract_policy_data(text)

        self.assertEqual(page_count, 1)
        self.assertEqual(set(extracted), EXPECTED_FIELDS)
        self.assertEqual(extracted, SAMPLE_POLICY)
        self.assertTrue(all(PATTERNS.values()))

    def test_missing_field_is_none_and_case_is_ignored(self):
        extracted = extract_policy_data("policy number: ABC-123\nPolicy Holder: Pat")

        self.assertEqual(extracted["policy_number"], "ABC-123")
        self.assertEqual(extracted["policy_holder"], "Pat")
        self.assertIsNone(extracted["insurance_company"])

    def test_discovers_multiple_pdf_files_case_insensitively(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = Path(temp_dir)
            (folder / "one.pdf").touch()
            (folder / "two.PDF").touch()
            (folder / "ignore.txt").touch()

            self.assertEqual(len(find_pdf_files(folder)), 2)

    def test_unreadable_pdf_reports_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            invalid_pdf = Path(temp_dir) / "broken.pdf"
            invalid_pdf.write_bytes(b"not a PDF")

            with self.assertRaises(PDFProcessingError):
                extract_pdf_text(invalid_pdf)

    def test_missing_pdf_reports_error(self):
        with self.assertRaises(PDFProcessingError):
            extract_pdf_text(PROJECT_DIR / "policies" / "missing.pdf")

    def test_scanned_or_blank_pdf_reports_ocr_limitation(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            empty_pdf = Path(temp_dir) / "empty.pdf"
            document = canvas.Canvas(str(empty_pdf))
            document.save()
            with self.assertRaisesRegex(PDFProcessingError, "no pages"):
                extract_pdf_text(empty_pdf)

            scanned_pdf = Path(temp_dir) / "scanned.pdf"
            document = canvas.Canvas(str(scanned_pdf))
            document.showPage()
            document.save()
            with self.assertRaisesRegex(PDFProcessingError, "scanned"):
                extract_pdf_text(scanned_pdf)

    def test_batch_continues_and_processes_each_pdf_without_database(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = Path(temp_dir)
            shutil.copy2(SAMPLE_PDF, folder / "first.pdf")
            shutil.copy2(SAMPLE_PDF, folder / "second.pdf")
            output = StringIO()
            with (
                patch.object(main, "POLICIES_DIR", folder),
                patch.object(
                    main,
                    "connect_to_database",
                    side_effect=DatabaseError("test database unavailable"),
                ),
                redirect_stdout(output),
            ):
                main.main()

        self.assertIn("Total PDF files detected: 2", output.getvalue())
        self.assertEqual(output.getvalue().count("Processing PDF:"), 2)
        self.assertEqual(output.getvalue().count("Data validation: passed"), 2)
        self.assertIn("Failed records: 2", output.getvalue())


class CleaningAndValidationTests(unittest.TestCase):
    def test_sample_money_dates_and_record_validate(self):
        cleaned = clean_policy_data(SAMPLE_POLICY)
        valid, errors = validate_policy_data(cleaned)

        self.assertEqual(str(cleaned["sum_insured"]), "500000")
        self.assertEqual(str(cleaned["premium_amount"]), "12500")
        self.assertEqual(cleaned["policy_start_date"].isoformat(), "2026-01-01")
        self.assertTrue(valid, errors)

    def test_invalid_money_date_phone_and_email_are_rejected(self):
        for field, value in (
            ("sum_insured", "Rs. five hundred"),
            ("policy_start_date", "31-02-2026"),
            ("contact_number", "123"),
            ("email", "not-an-email"),
        ):
            record = dict(SAMPLE_POLICY)
            record[field] = value
            with self.subTest(field=field):
                with self.assertRaises(DataCleaningError):
                    clean_policy_data(record)

    def test_expiry_must_be_after_start(self):
        record = clean_policy_data(SAMPLE_POLICY)
        record["policy_expiry_date"] = record["policy_start_date"]

        valid, errors = validate_policy_data(record)

        self.assertFalse(valid)
        self.assertTrue(any("Expiry Date" in error for error in errors))


class DatabaseDuplicateTests(unittest.TestCase):
    def setUp(self):
        self.connection = Mock()
        self.cursor = Mock()
        self.connection.cursor.return_value = self.cursor
        self.field_columns = {
            field: field for field in EXPECTED_FIELDS
        }
        self.policy = clean_policy_data(SAMPLE_POLICY)
        self.existing = {
            field: value for field, value in self.policy.items()
        }

    @patch("database.db_connection._field_columns")
    def test_duplicate_is_preserved_by_default(self, mock_field_columns):
        mock_field_columns.return_value = self.field_columns
        self.cursor.fetchone.return_value = self.existing
        with patch.dict(os.environ, {"UPDATE_EXISTING_POLICIES": "false"}):
            status = save_policy(self.connection, self.policy)

        self.assertIn("left unchanged", status)
        self.connection.commit.assert_called_once()
        self.connection.rollback.assert_not_called()
        self.assertEqual(self.cursor.execute.call_count, 1)

    @patch("database.db_connection._field_columns")
    def test_new_policy_uses_parameterized_insert(self, mock_field_columns):
        mock_field_columns.return_value = self.field_columns
        self.cursor.fetchone.return_value = None
        self.cursor.fetchall.return_value = []

        status = save_policy(self.connection, self.policy)

        self.assertEqual(status, "record inserted")
        query, values = self.cursor.execute.call_args.args
        self.assertIn("INSERT INTO `insurance_policies`", query)
        self.assertEqual(query.count("%s"), len(EXPECTED_FIELDS))
        self.assertEqual(len(values), len(EXPECTED_FIELDS))
        self.connection.commit.assert_called_once()

    @patch("database.db_connection._field_columns")
    def test_retrieval_uses_policy_number_parameter(self, mock_field_columns):
        mock_field_columns.return_value = self.field_columns
        self.cursor.fetchone.return_value = self.existing

        result = get_policy(self.connection, "SCI202600123")

        query, values = self.cursor.execute.call_args.args
        self.assertIn("SELECT * FROM `insurance_policies`", query)
        self.assertIn("WHERE `policy_number` = %s", query)
        self.assertEqual(values, ("SCI202600123",))
        self.assertEqual(result, self.existing)

    @patch("database.db_connection._field_columns")
    def test_duplicate_update_is_opt_in_and_only_updates_changed_values(
        self, mock_field_columns
    ):
        mock_field_columns.return_value = self.field_columns
        self.existing["policy_holder"] = "Old Name"
        self.cursor.fetchone.return_value = self.existing
        with patch.dict(os.environ, {"UPDATE_EXISTING_POLICIES": "true"}):
            status = save_policy(self.connection, self.policy)

        self.assertEqual(status, "existing record updated")
        self.assertEqual(self.cursor.execute.call_count, 2)
        update_sql, values = self.cursor.execute.call_args.args
        self.assertIn("UPDATE `insurance_policies`", update_sql)
        self.assertEqual(values, ("Rahul Sharma", "SCI202600123"))
        self.connection.commit.assert_called_once()

    def test_schema_maps_the_long_waiting_period_column_name(self):
        connection = Mock()
        cursor = Mock()
        connection.cursor.return_value = cursor
        columns = [
            {"Field": field, "Null": "YES", "Default": None, "Extra": ""}
            for field in (
                "insurance_company",
                "policy_number",
                "policy_holder",
                "policy_type",
                "sum_insured",
                "premium_amount",
                "policy_start_date",
                "policy_expiry_date",
                "pre_existing_disease_waiting_period",
            )
        ]
        cursor.fetchall.return_value = columns

        mapping = inspect_table_schema(connection)

        self.assertEqual(
            mapping["waiting_period"],
            "pre_existing_disease_waiting_period",
        )
        self.assertEqual(mapping["policy_number"], "policy_number")

    def test_schema_rejects_missing_mandatory_columns(self):
        connection = Mock()
        cursor = Mock()
        connection.cursor.return_value = cursor
        cursor.fetchall.return_value = [
            {
                "Field": "policy_number",
                "Null": "YES",
                "Default": None,
                "Extra": "",
            }
        ]

        with self.assertRaisesRegex(DatabaseError, "missing required policy columns"):
            inspect_table_schema(connection)


if __name__ == "__main__":
    unittest.main()
