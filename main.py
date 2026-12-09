"""Command-line application for extracting insurance policy data from PDFs."""

from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from data_cleaner import DataCleaningError, clean_policy_data, validate_policy_data
from database.db_connection import (
    DatabaseError,
    close_connection,
    connect_to_database,
    get_policy,
    save_policy,
)
from pdf_reader import PDFProcessingError, extract_pdf_text, find_pdf_files
from regex_extractor import extract_policy_data


PROJECT_DIR = Path(__file__).resolve().parent
POLICIES_DIR = PROJECT_DIR / "policies"
POLICY_FIELDS = (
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
)


def display_policy_data(policy_data):
    """Print the extracted values with readable field names."""
    for field in POLICY_FIELDS:
        print(f"{field.replace('_', ' ').title()}: {policy_data.get(field)}")


def process_pdf(pdf_path):
    """Extract, clean, validate, and return one PDF policy record."""
    text, page_count = extract_pdf_text(pdf_path)
    print(f"Total pages: {page_count}")

    raw_policy = extract_policy_data(text)
    print("\nExtracted policy information:")
    display_policy_data(raw_policy)

    policy = clean_policy_data(raw_policy)
    is_valid, errors = validate_policy_data(policy)
    if not is_valid:
        print("\nData validation failed:")
        for error in errors:
            print(f"- {error}")
        return None

    print("\nData validation: passed")
    return policy


def display_dataframe(records):
    """Display every extracted record and useful DataFrame information."""
    dataframe = pd.DataFrame(records, columns=POLICY_FIELDS)
    print("\n========== EXTRACTED DATAFRAME ==========")
    print(dataframe.to_string(index=False))
    print("\n========== DATAFRAME INFORMATION ==========")
    dataframe.info()


def main():
    load_dotenv(PROJECT_DIR / ".env")

    print("=" * 54)
    print(" INSURANCE POLICY PDF DATA EXTRACTION SYSTEM")
    print("=" * 54)

    pdf_files = find_pdf_files(POLICIES_DIR)
    print(f"\nTotal PDF files detected: {len(pdf_files)}")
    if not pdf_files:
        print(f"No PDF files were found in {POLICIES_DIR}.")
        return

    connection = None
    try:
        connection = connect_to_database()
        print("Database connection status: connected")
    except DatabaseError as error:
        print(f"Database connection status: unavailable ({error})")

    successful_records = 0
    failed_records = 0
    valid_policies = []

    try:
        for pdf_path in pdf_files:
            print(f"\n{'-' * 54}\nProcessing PDF: {pdf_path.name}\n{'-' * 54}")

            try:
                policy = process_pdf(pdf_path)
            except (PDFProcessingError, DataCleaningError) as error:
                print(f"PDF processing failed: {error}")
                failed_records += 1
                continue

            if policy is None:
                failed_records += 1
                continue

            valid_policies.append(policy)
            if connection is None:
                print("Database save failed: no database connection is available.")
                failed_records += 1
                continue

            try:
                status = save_policy(connection, policy)
                print(f"Database record status: {status}")
                saved_policy = get_policy(connection, policy["policy_number"])
                if saved_policy:
                    print("\n========== COMPLETE SAVED POLICY DETAILS ==========")
                    for field, value in saved_policy.items():
                        print(f"{field}: {value}")
                else:
                    raise DatabaseError(
                        "The policy was processed, but it could not be retrieved."
                    )
                successful_records += 1
            except DatabaseError as error:
                print(f"Database save/retrieval failed: {error}")
                failed_records += 1

        if valid_policies:
            display_dataframe(valid_policies)
    finally:
        if connection is not None:
            close_connection(connection)
            print("\nMySQL connection closed.")

    print("\n" + "=" * 54)
    print(f"Successful records: {successful_records}")
    print(f"Failed records: {failed_records}")
    print("Project execution completed.")
    print("=" * 54)


if __name__ == "__main__":
    main()
