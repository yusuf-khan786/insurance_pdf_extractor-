# Project Notes: Insurance Policy PDF Extractor

## File-by-file guide

- **`main.py`** — Coordinates environment loading, PDF discovery, extraction,
  cleaning, validation, DataFrame display, MySQL saves/retrieval, reporting, and
  connection cleanup.
- **`pdf_reader.py`** — `find_pdf_files(folder)` finds `.pdf` files recursively
  and sorts them. `extract_pdf_text(pdf_path)` checks for a file, reads every
  page with `pdfplumber`, returns `(text, page_count)`, and raises a readable
  `PDFProcessingError` for empty/unreadable PDFs or PDFs without selectable
  text.
- **`regex_extractor.py`** — `PATTERNS` defines one line-anchored expression for
  each of the 14 fields. `extract_policy_data(text)` searches case-insensitively
  and returns every key, using `None` when a label is absent.
- **`data_cleaner.py`** — `clean_policy_data(policy_data)` returns a normalized
  copy; text whitespace is collapsed, money becomes `Decimal`, dates become
  Python `date` values, phone punctuation is normalized, and supplied email and
  phone values are checked. Invalid money, dates, email, or phone values raise
  `DataCleaningError`. `validate_policy_data(policy_data)` returns
  `(is_valid, errors)` for required fields, positive sum insured, nonnegative
  premium, and chronological dates.
- **`database/db_connection.py`** — Connects using environment variables,
  requires the existing database name, inspects the actual table columns,
  inserts or handles duplicate policy numbers, retrieves all table columns,
  and closes the connection. SQL values use parameter placeholders.
- **`database/__init__.py`** — Marks `database` as a Python package.
- **`sample_pdf.py`** — Existing ReportLab utility for regenerating the fictional
  sample. Running it overwrites the existing sample PDF, so the main application
  does not invoke it.
- **`requirements.txt`** — Runtime and sample-generator dependencies.
- **`.env.example`** — Safe configuration template without a real password.
- **`.gitignore`** — Excludes `.env`, the virtual environment, and Python cache
  files.

## Regular expressions and extraction

Each `PATTERNS` entry is anchored to a full line. A representative pattern is:

```python
r"^[ \t]*Policy Number[ \t]*:[ \t]*(.+?)[ \t]*$"
```

`^` and `$` constrain the match to one line (`re.MULTILINE`), optional horizontal
whitespace is accepted around the label and colon, `(.+?)` captures the value,
and `re.IGNORECASE` accepts label capitalization changes. The other fields use
the same layout with their respective labels; the waiting-period label includes
its hyphens and spaces. Matching a complete value line lets the cleaner
validate currencies, dates, and contact values consistently rather than
discarding unexpected characters in the regex.

If a pattern does not match, extraction returns `None`; missing information
does not cause a regex exception. Cleaning and required-field validation then
explain which values prevent a database save.

## Cleaning and validation details

- Amounts may include `Rs`, `Rs.`, `INR`, `₹`, grouping commas, and up to two
  decimal places. They are converted to `Decimal`, avoiding binary floating
  point rounding.
- Accepted date formats are `DD-MM-YYYY`, `DD/MM/YYYY`, `YYYY-MM-DD`, and
  day/month-name/year variants. Invalid calendar dates fail explicitly.
- Contact numbers allow 10–15 digits after punctuation is removed, with an
  optional leading `+`; an international `00` prefix is converted to `+`.
- Email validation checks a common email-address shape. This is format
  validation only; it does not verify that an address exists.
- Start date must precede expiry date; sum insured must be positive; premium
  cannot be negative.

## PDF and Pandas workflow

1. `find_pdf_files` discovers all PDFs under the project `policies/` directory.
2. `extract_pdf_text` opens each PDF and concatenates text from every page.
3. `extract_policy_data` identifies the 14 labeled values.
4. `clean_policy_data` normalizes them, and `validate_policy_data` decides
   whether the record is eligible for saving.
5. `pandas.DataFrame(records, columns=POLICY_FIELDS)` creates a consistent
   table. `to_string(index=False)` displays all values and `info()` reports the
   DataFrame's columns, types, and non-null counts.
6. Every PDF is isolated in its own processing error handling, so one bad file
   does not prevent the next file from being handled.

## MySQL connection and queries

`load_dotenv` reads the ignored local `.env`. `DB_HOST`, `DB_PORT`, `DB_USER`,
and `DB_PASSWORD` configure the connection. The database is fixed to
`pdf_data_extractor`; a different `DB_NAME` is rejected. Passwords are never
printed.

At startup, `inspect_table_schema` runs:

```sql
SHOW COLUMNS FROM `insurance_policies`;
```

The returned column names are mapped to the 14 extracted values. Required
policy columns and other non-null columns without defaults are checked before
insertion. The optional waiting-period field also maps to the longer
`pre_existing_disease_waiting_period` name. Unknown columns with defaults or
auto-increment behavior are left to MySQL.

For each valid policy the database module:

1. Selects any existing row using a parameterized policy-number lookup:

   ```sql
   SELECT * FROM `insurance_policies` WHERE `policy_number` = %s;
   ```
2. If absent, builds an `INSERT` with only mapped, available columns and
   `%s` placeholders.
3. If present, leaves the record unchanged by default. When
   `UPDATE_EXISTING_POLICIES=true`, it updates changed, non-`None` mapped values
   only; the identifier is not updated.
4. Commits one record at a time, rolls back a failed save, then retrieves all
   fields with `SELECT *` to display the stored record.

No DDL (create, alter, or drop) is issued. A unique MySQL index on
`policy_number` is recommended to ensure uniqueness if multiple copies of the
application run at once; the program does not add one.

## Execution path

`main()` loads `.env`, discovers the PDF set, attempts a single database
connection, then processes each file. Valid data is shown whether or not a
database connection is available. If connected, each record is saved and
retrieved; otherwise each valid record is reported as a failed database save.
The final totals count a record as successful when its database insert, update,
or safe duplicate handling and retrieval complete.

## Viva questions and answers

1. **What is the purpose of this project?**  
   To demonstrate PDF text extraction, regex parsing, validation, tabular data
   handling, and MySQL persistence in one workflow.
2. **Why use `pdfplumber`?**  
   It provides page-level access to selectable text in PDF documents.
3. **Can `pdfplumber` read every scanned PDF?**  
   No. A scan is usually an image; OCR is needed to recognize its text.
4. **Why read every page?**  
   Policy details may span multiple pages.
5. **What does a regular expression do here?**  
   It locates a known field label and captures the value on that line.
6. **Why use `re.IGNORECASE`?**  
   It lets the expected labels match different capitalization.
7. **What happens when a field is missing?**  
   Extraction supplies `None`; validation reports missing mandatory fields.
8. **Why normalize whitespace?**  
   It removes inconsistent spacing and line breaks around extracted values.
9. **Why use `Decimal` for money?**  
   Decimal arithmetic avoids common binary floating-point representation errors.
10. **Why convert date strings to `date` objects?**  
    MySQL can receive native date values, and the application can compare dates.
11. **Which fields are mandatory?**  
    Company, policy number, holder, type, sum insured, premium, and both policy
    dates.
12. **Are phone and email required?**  
    No; if supplied, they must pass the application's format checks.
13. **How are policy dates validated?**  
    Each date must parse, and expiry must be later than start.
14. **What is a Pandas DataFrame?**  
    A labeled, two-dimensional table useful for displaying and analyzing
    structured records.
15. **Why inspect the MySQL schema?**  
    It allows the application to use actual table columns rather than assuming
    optional columns or metadata fields exist.
16. **Why use SQL parameters?**  
    They keep values separate from SQL syntax and reduce SQL injection risk.
17. **What identifies a duplicate policy?**  
    The `policy_number` value.
18. **What happens to duplicates by default?**  
    The existing row is preserved and reported; it is not overwritten.
19. **How can an update be enabled?**  
    Set `UPDATE_EXISTING_POLICIES=true` in the local `.env`; missing extracted
    values do not erase stored values.
20. **Why use transactions?**  
    A record's changes are committed together or rolled back on failure.
21. **What is the purpose of `.env`?**  
    It keeps local database settings out of source code and version control.
22. **Does this program create the database or table?**  
    No. It only connects to the configured existing database and table.
23. **How does the app handle one unreadable PDF in a batch?**  
    It reports that file as failed and continues to later PDFs.
24. **What does the DataFrame `info()` output show?**  
    Column names, non-null counts, data types, and memory usage.
25. **What is one important concurrency limitation?**  
    A unique database index on `policy_number` is needed to guard against two
    separate application instances inserting the same new number concurrently.
