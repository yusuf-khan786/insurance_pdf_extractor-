"""Regular-expression patterns and extraction for the 14 policy fields."""

import re


PATTERNS = {
    "insurance_company": r"^[ \t]*Insurance Company[ \t]*:[ \t]*(.+?)[ \t]*$",
    "policy_number": r"^[ \t]*Policy Number[ \t]*:[ \t]*(.+?)[ \t]*$",
    "policy_holder": r"^[ \t]*Policy Holder[ \t]*:[ \t]*(.+?)[ \t]*$",
    "policy_type": r"^[ \t]*Policy Type[ \t]*:[ \t]*(.+?)[ \t]*$",
    "sum_insured": r"^[ \t]*Sum Insured[ \t]*:[ \t]*(.+?)[ \t]*$",
    "premium_amount": r"^[ \t]*Premium Amount[ \t]*:[ \t]*(.+?)[ \t]*$",
    "policy_start_date": r"^[ \t]*Policy Start Date[ \t]*:[ \t]*(.+?)[ \t]*$",
    "policy_expiry_date": r"^[ \t]*Policy Expiry Date[ \t]*:[ \t]*(.+?)[ \t]*$",
    "contact_number": r"^[ \t]*Contact Number[ \t]*:[ \t]*(.+?)[ \t]*$",
    "email": r"^[ \t]*Email[ \t]*:[ \t]*(.+?)[ \t]*$",
    "nominee_name": r"^[ \t]*Nominee Name[ \t]*:[ \t]*(.+?)[ \t]*$",
    "hospitalization_cover": r"^[ \t]*Hospitalization Cover[ \t]*:[ \t]*(.+?)[ \t]*$",
    "room_rent_limit": r"^[ \t]*Room Rent Limit[ \t]*:[ \t]*(.+?)[ \t]*$",
    "waiting_period": (
        r"^[ \t]*Pre-existing Disease Waiting Period[ \t]*:[ \t]*(.+?)[ \t]*$"
    ),
}


def extract_policy_data(text):
    """Return all 14 fields; absent labels have a value of None."""
    policy_data = {}
    for field, pattern in PATTERNS.items():
        match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
        policy_data[field] = match.group(1).strip() if match else None
    return policy_data
