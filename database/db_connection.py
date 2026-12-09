"""MySQL connection, schema inspection, duplicate management, and retrieval."""

import os

import mysql.connector
from mysql.connector import Error as MySQLError


DATABASE_NAME = "pdf_data_extractor"
TABLE_NAME = "insurance_policies"

FIELD_COLUMN_NAMES = {
    "insurance_company": ("insurance_company",),
    "policy_number": ("policy_number",),
    "policy_holder": ("policy_holder",),
    "policy_type": ("policy_type",),
    "sum_insured": ("sum_insured",),
    "premium_amount": ("premium_amount",),
    "policy_start_date": ("policy_start_date",),
    "policy_expiry_date": ("policy_expiry_date",),
    "contact_number": ("contact_number",),
    "email": ("email",),
    "nominee_name": ("nominee_name",),
    "hospitalization_cover": ("hospitalization_cover",),
    "room_rent_limit": ("room_rent_limit",),
    "waiting_period": (
        "waiting_period",
        "pre_existing_disease_waiting_period",
        "preexisting_disease_waiting_period",
    ),
}
REQUIRED_POLICY_FIELDS = {
    "insurance_company",
    "policy_number",
    "policy_holder",
    "policy_type",
    "sum_insured",
    "premium_amount",
    "policy_start_date",
    "policy_expiry_date",
}


class DatabaseError(Exception):
    """Raised for configuration, connection, schema, or query errors."""


def _quote_identifier(identifier):
    return "`" + identifier.replace("`", "``") + "`"


def connect_to_database():
    """Connect only to the project database using local environment settings."""
    missing = [
        name
        for name in ("DB_USER", "DB_PASSWORD")
        if os.getenv(name) is None
    ]
    if missing:
        raise DatabaseError(
            "Set " + " and ".join(missing) + " in the local .env file."
        )

    configured_database = os.getenv("DB_NAME", DATABASE_NAME)
    if configured_database != DATABASE_NAME:
        raise DatabaseError(
            f"DB_NAME must remain {DATABASE_NAME}; the application will not use another database."
        )

    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=DATABASE_NAME,
            connection_timeout=10,
        )
        inspect_table_schema(connection)
        return connection
    except (MySQLError, ValueError, DatabaseError) as error:
        if "connection" in locals() and connection.is_connected():
            connection.close()
        if isinstance(error, DatabaseError):
            raise
        raise DatabaseError(
            f"Could not connect to {DATABASE_NAME} or inspect {TABLE_NAME}: {error}"
        ) from error


def inspect_table_schema(connection):
    """Read the actual table definition and map available policy columns."""
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(f"SHOW COLUMNS FROM {_quote_identifier(TABLE_NAME)}")
        columns = cursor.fetchall()
    except MySQLError as error:
        if error.errno == 1146:
            raise DatabaseError(
                f"Required table {TABLE_NAME!r} does not exist in {DATABASE_NAME!r}."
            ) from error
        raise DatabaseError(f"Could not inspect table {TABLE_NAME!r}: {error}") from error
    finally:
        cursor.close()

    if not columns:
        raise DatabaseError(f"Table {TABLE_NAME!r} has no columns.")

    available = {column["Field"].lower(): column for column in columns}
    field_columns = {}
    for field, names in FIELD_COLUMN_NAMES.items():
        column = next((available[name] for name in names if name in available), None)
        if column:
            field_columns[field] = column["Field"]

    missing_required = REQUIRED_POLICY_FIELDS - set(field_columns)
    if missing_required:
        names = ", ".join(sorted(missing_required))
        raise DatabaseError(
            f"Table {TABLE_NAME!r} is missing required policy columns: {names}."
        )

    mapped_columns = {name.lower() for name in field_columns.values()}
    unsupported_required = [
        column["Field"]
        for column in columns
        if column["Field"].lower() not in mapped_columns
        and column["Null"] == "NO"
        and column["Default"] is None
        and "auto_increment" not in str(column["Extra"]).lower()
        and "generated" not in str(column["Extra"]).lower()
    ]
    if unsupported_required:
        names = ", ".join(unsupported_required)
        raise DatabaseError(
            "The table has required columns the extractor cannot populate: "
            f"{names}. No records were inserted."
        )

    return field_columns


def _field_columns(connection):
    return inspect_table_schema(connection)


def save_policy(connection, policy):
    """Insert a policy, or skip/update an existing policy according to config."""
    field_columns = _field_columns(connection)
    policy_number_column = _quote_identifier(field_columns["policy_number"])
    update_existing = os.getenv(
        "UPDATE_EXISTING_POLICIES", "false"
    ).strip().lower() in {"1", "true", "yes"}
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            f"SELECT * FROM {_quote_identifier(TABLE_NAME)} "
            f"WHERE {policy_number_column} = %s",
            (policy["policy_number"],),
        )
        existing = cursor.fetchone()
        if existing:
            if not update_existing:
                connection.commit()
                return "duplicate policy number; existing record left unchanged"

            updates = []
            values = []
            for field, column in field_columns.items():
                if field == "policy_number" or policy.get(field) is None:
                    continue
                if existing.get(column) != policy[field]:
                    updates.append(f"{_quote_identifier(column)} = %s")
                    values.append(policy[field])

            if not updates:
                connection.commit()
                return "existing record unchanged (no new values)"

            values.append(policy["policy_number"])
            cursor.execute(
                f"UPDATE {_quote_identifier(TABLE_NAME)} SET "
                f"{', '.join(updates)} WHERE {policy_number_column} = %s",
                tuple(values),
            )
            connection.commit()
            return "existing record updated"

        columns = []
        values = []
        for field, column in field_columns.items():
            value = policy.get(field)
            if value is None:
                continue
            columns.append(_quote_identifier(column))
            values.append(value)

        mapped_lower = {column.lower() for column in field_columns.values()}
        column_fields = {
            column.lower(): field for field, column in field_columns.items()
        }
        cursor.execute(f"SHOW COLUMNS FROM {_quote_identifier(TABLE_NAME)}")
        for column in cursor.fetchall():
            required_without_default = (
                column["Null"] == "NO"
                and column["Default"] is None
                and "auto_increment" not in str(column["Extra"]).lower()
                and "generated" not in str(column["Extra"]).lower()
            )
            if not required_without_default:
                continue
            field = column_fields.get(column["Field"].lower())
            if field is None:
                raise DatabaseError(
                    f"Required database column {column['Field']!r} has no extracted value."
                )
            if policy.get(field) is None:
                raise DatabaseError(
                    f"Required database column {column['Field']!r} maps to missing "
                    f"policy value {field!r}."
                )

        placeholders = ", ".join(["%s"] * len(columns))
        cursor.execute(
            f"INSERT INTO {_quote_identifier(TABLE_NAME)} "
            f"({', '.join(columns)}) VALUES ({placeholders})",
            tuple(values),
        )
        connection.commit()
        return "record inserted"
    except (MySQLError, DatabaseError) as error:
        connection.rollback()
        if isinstance(error, DatabaseError):
            raise
        raise DatabaseError(f"Could not save policy: {error}") from error
    finally:
        cursor.close()


def get_policy(connection, policy_number):
    """Retrieve every stored column for one policy number."""
    field_columns = _field_columns(connection)
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            f"SELECT * FROM {_quote_identifier(TABLE_NAME)} "
            f"WHERE {_quote_identifier(field_columns['policy_number'])} = %s",
            (policy_number,),
        )
        return cursor.fetchone()
    except MySQLError as error:
        raise DatabaseError(f"Could not retrieve policy details: {error}") from error
    finally:
        cursor.close()


def close_connection(connection):
    """Close the MySQL connection if it is still open."""
    if connection.is_connected():
        connection.close()
