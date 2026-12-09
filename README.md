# Insurance Policy PDF Data Extraction System

## Introduction

This educational command-line project reads insurance policy PDFs, extracts 14
policy fields with regular expressions, cleans and validates the values, displays
them with Pandas, and saves/retrieves records from the existing MySQL database
`pdf_data_extractor` and table `insurance_policies`.

The included policy is fictional and intended only for classroom demonstration.
The application does not create, drop, or rename databases or tables.

## Problem statement and objectives

Policy information is often stored in documents rather than a form that can be
searched or analyzed. This application demonstrates how to:

- Process multiple PDFs from `policies/`, including nested folders.
- Extract insurer, policy, customer, coverage, contact, and date information.
- Normalize and validate the extracted values before storage.
- Display structured records and a Pandas DataFrame.
- Connect to the existing MySQL database, inspect the existing table, and
  parameterize inserts, duplicate checks, updates, and retrieval.
- Continue to later PDFs when one file has an extraction or validation error.

## Technologies and libraries

| Technology/library | Purpose |
| --- | --- |
| Python | Application logic and reusable modules |
| `pdfplumber` | Read pages and extract selectable PDF text |
| `re` (standard library) | Match the 14 labeled fields |
| `pandas` | Create, summarize, and display extracted records |
| `mysql-connector-python` | Connect to MySQL and run parameterized queries |
| `python-dotenv` | Load local database settings from `.env` |
| `decimal`, `datetime`, `pathlib` (standard library) | Money/date handling and file discovery |
| `reportlab` | Used by the existing `sample_pdf.py` sample generator |

Install the project's listed dependencies from `requirements.txt`; no OCR or
additional third-party packages are used.

## Project structure

```text
Insurance_PDF_Extractor/
├── policies/
│   └── sample_health_policy.pdf
├── database/
│   ├── __init__.py
│   └── db_connection.py
├── main.py
├── pdf_reader.py
├── regex_extractor.py
├── data_cleaner.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── PROJECT_NOTES.md
└── sample_pdf.py
```

The existing sample generator is retained as `sample_pdf.py`. The dependency
file is named `requirements.txt` so standard pip commands work. A separate
`extracted_data/` directory is not needed: the DataFrame is displayed in memory
and saved policy data belongs in MySQL.

## Extracted fields

The extractor looks for these labels (case-insensitive):

1. Insurance Company
2. Policy Number
3. Policy Holder
4. Policy Type
5. Sum Insured
6. Premium Amount
7. Policy Start Date
8. Policy Expiry Date
9. Contact Number
10. Email
11. Nominee Name
12. Hospitalization Cover
13. Room Rent Limit
14. Pre-existing Disease Waiting Period

The PDF should have selectable text and each label and its value should be on
the same line. Missing labels are returned as `None`. The eight identity,
coverage, amount, and date fields required for a valid record are checked before
database insertion. Contact number and email are optional, but invalid values
are rejected when present.

## Database behavior

- The database name is fixed to `pdf_data_extractor`; the application refuses a
  different `DB_NAME`.
- The existing `insurance_policies` table is inspected at startup with
  `SHOW COLUMNS`. The application maps columns to extracted fields and reports
  missing required columns or unfillable required table columns before saving.
- The table needs columns for the eight mandatory fields. Optional policy
  columns are inserted when present in the schema. `waiting_period` also
  recognizes `pre_existing_disease_waiting_period`.
- Additional columns such as an auto-incrementing `id` or a defaulted
  `created_at` are left to their table defaults. All columns are returned by
  `SELECT *` when saved details are displayed.
- Queries use placeholders for values. Each record is committed separately;
  database errors cause a rollback for that record.
- `policy_number` is checked before insert. By default a duplicate is reported
  and left unchanged. To opt into updates, set
  `UPDATE_EXISTING_POLICIES=true` in `.env`. Updates only change non-missing
  extracted values; the policy number is never changed. If no values differ,
  the record is reported as unchanged.
- The application does not modify table definitions or add indexes. For
  protection against simultaneous application instances, the existing table
  should have a unique index on `policy_number`; this project will not create
  one automatically.

## Installation and configuration

Run these commands in PowerShell from the project directory:

```powershell
cd D:\Insurance_PDF_Extractor
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` locally and set `DB_USER` and `DB_PASSWORD` to the credentials for
your MySQL server. The host and port default to `localhost` and `3306`; the
database remains `pdf_data_extractor`. Do not share or commit `.env`. The
`.gitignore` excludes it. The application never prints the password.

The MySQL service (in this environment, `MySQL267`) must be running, and the
existing database/table must already be present. The application does not
silently create missing database objects.

## Execution

```powershell
cd D:\Insurance_PDF_Extractor
.\venv\Scripts\Activate.ps1
python main.py
```

The app prints the number of PDFs found, the current filename and page count,
extracted values, validation results, a DataFrame and its information, database
record status, retrieved stored columns, and successful/failed record totals.
Unreadable, empty, scanned-without-text, and invalid PDFs are reported and do
not stop processing of later files.

## Example input and output

The existing fictional `policies/sample_health_policy.pdf` contains, among
other values:

```text
Policy Number: SCI202600123
Policy Holder: Rahul Sharma
Sum Insured: Rs. 500000
Policy Start Date: 01-01-2026
Policy Expiry Date: 31-12-2026
```

After cleaning, the key values are represented as a `Decimal('500000')` and
Python dates (`2026-01-01` and `2026-12-31`). The actual database output depends
on the local schema and credentials; the application displays its observed
insert/duplicate/update outcome rather than assuming a successful save.

For the included one-page sample, the extraction portion of the console output
includes:

```text
Total PDF files detected: 1
Processing PDF: sample_health_policy.pdf
Total pages: 1
Policy Number: SCI202600123
Policy Holder: Rahul Sharma
Data validation: passed
```

Database status and record totals are printed afterwards and depend on the
configured local MySQL connection.

Run the focused automated tests with:

```powershell
.\venv\Scripts\python.exe -m unittest discover -v
```

## Limitations and future improvements

- `pdfplumber` extracts selectable text only. Image-only/scanned PDFs need an
  OCR component, which is intentionally not included.
- Regex extraction expects the labels and values to remain in recognizable
  text lines. Other insurer layouts may need additional patterns or templates.
- This is a classroom demonstration, not a production system for sensitive
  customer records. Production use would require stronger access control,
  auditing, retention, and privacy protections.
- Possible future work includes OCR, configurable insurer templates, a review
  interface for low-confidence values, and automated tests against a local test
  database.

## Verification notes

The included sample PDF has been checked for one page and all 14 selectable
field labels. A configured local MySQL run confirmed the connection, live schema
inspection, duplicate handling, and retrieval of the complete existing sample
record. That record already existed, so the live run correctly left it
unchanged; the parameterized insert path is covered by unit tests. The
repository does not include credentials. See `PROJECT_NOTES.md` for the
implementation walkthrough and viva questions.
