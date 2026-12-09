"""Normalization, type conversion, and validation for extracted policy data."""

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation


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
REQUIRED_FIELDS = (
    "insurance_company",
    "policy_number",
    "policy_holder",
    "policy_type",
    "sum_insured",
    "premium_amount",
    "policy_start_date",
    "policy_expiry_date",
)
DATE_FORMATS = ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%d %B %Y", "%d %b %Y")
EMAIL_PATTERN = re.compile(r"^[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Z0-9-]+(?:\.[A-Z0-9-]+)+$", re.IGNORECASE)


class DataCleaningError(ValueError):
    """Raised when an extracted value cannot be safely normalized."""


def _normalize_text(value):
    if value is None:
        return None
    normalized = " ".join(str(value).split())
    return normalized or None


def _clean_money(field, value):
    if value is None:
        return None
    normalized = str(value).strip()
    normalized = re.sub(r"(?i)\b(?:INR|Rs\.?)\s*", "", normalized)
    normalized = normalized.replace("₹", "").replace(",", "").strip()
    if not re.fullmatch(r"[+-]?\d+(?:\.\d{1,2})?", normalized):
        raise DataCleaningError(
            f"{field.replace('_', ' ').title()} is not a valid monetary amount: {value!r}"
        )
    try:
        return Decimal(normalized)
    except InvalidOperation as error:
        raise DataCleaningError(
            f"{field.replace('_', ' ').title()} is not a valid monetary amount."
        ) from error


def _clean_date(field, value):
    if value is None:
        return None
    value = str(value).strip()
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(value, date_format).date()
        except ValueError:
            continue
    raise DataCleaningError(
        f"{field.replace('_', ' ').title()} has an unsupported or invalid date: {value!r}"
    )


def clean_policy_data(policy_data):
    """Return a normalized copy with Decimal amounts and Python date values."""
    cleaned = {
        field: _normalize_text(policy_data.get(field))
        for field in POLICY_FIELDS
    }

    for field in ("sum_insured", "premium_amount"):
        cleaned[field] = _clean_money(field, cleaned[field])

    for field in ("policy_start_date", "policy_expiry_date"):
        cleaned[field] = _clean_date(field, cleaned[field])

    contact = cleaned["contact_number"]
    if contact is not None:
        contact = re.sub(r"[\s().-]", "", contact)
        if contact.startswith("00"):
            contact = "+" + contact[2:]
        digits = contact[1:] if contact.startswith("+") else contact
        if not digits.isdigit() or not 10 <= len(digits) <= 15:
            raise DataCleaningError(
                "Contact Number must contain 10 to 15 digits, optionally prefixed with +."
            )
        cleaned["contact_number"] = contact

    email = cleaned["email"]
    if email is not None and not EMAIL_PATTERN.fullmatch(email):
        raise DataCleaningError(f"Email address is invalid: {email!r}")

    return cleaned


def validate_policy_data(policy_data):
    """Return (is_valid, errors) for required fields and policy value checks."""
    errors = [
        f"{field.replace('_', ' ').title()} is missing."
        for field in REQUIRED_FIELDS
        if policy_data.get(field) is None
    ]

    if policy_data.get("sum_insured") is not None and policy_data["sum_insured"] <= 0:
        errors.append("Sum Insured must be greater than zero.")
    if policy_data.get("premium_amount") is not None and policy_data["premium_amount"] < 0:
        errors.append("Premium Amount cannot be negative.")

    start_date = policy_data.get("policy_start_date")
    expiry_date = policy_data.get("policy_expiry_date")
    if start_date is not None and expiry_date is not None and expiry_date <= start_date:
        errors.append("Policy Expiry Date must be after Policy Start Date.")

    return not errors, errors
