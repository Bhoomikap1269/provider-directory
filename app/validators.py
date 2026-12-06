"""Domain validation rules. Pure functions, no I/O, so they're easy to unit test."""

import re

# 50 states, DC, and the five inhabited territories.
_STATE_CODES = (
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY "
    "NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR GU VI AS MP"
)
US_STATES = frozenset(_STATE_CODES.split())

_ZIP = re.compile(r"^\d{5}(-\d{4})?$")


def npi_check_digit(first_nine: str) -> int:
    """Luhn check digit for an NPI, computed over the '80840' prefix plus the first nine digits.

    This is the CMS rule: an NPI is a valid ISO card number once you prefix it with 80840.
    """
    digits = [int(c) for c in "80840" + first_nine]
    total = 0
    # Walk right to left. The rightmost of these digits sits next to the (missing) check digit,
    # so it's the first one that gets doubled.
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return (10 - total % 10) % 10


def is_valid_npi(value: str) -> bool:
    return len(value) == 10 and value.isdigit() and value[0] in "12" and npi_check_digit(value[:9]) == int(value[9])


def normalize_state(value: str) -> str:
    code = value.strip().upper()
    if code not in US_STATES:
        raise ValueError("must be a two-letter US state or territory code")
    return code


def normalize_zip(value: str) -> str:
    z = value.strip()
    if not _ZIP.match(z):
        raise ValueError("must be a 5-digit ZIP or ZIP+4 (12345 or 12345-6789)")
    return z


def normalize_phone(value: str) -> str:
    """Accepts common US formats and returns E.164, e.g. '(317) 555-0142' -> '+13175550142'."""
    digits = re.sub(r"\D", "", value)
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10 or digits[0] in "01":
        raise ValueError("must be a 10-digit US phone number")
    return "+1" + digits
