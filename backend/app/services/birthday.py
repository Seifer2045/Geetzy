"""The user's own date for templates that show one ({{birth_day}} …): a birthday, an anniversary or any special day.

Day + month always; the year only when the design shows it ({{date_year}}). The placeholder and column names keep
"birth" for history: saved designs and installed app builds use them.
"""
from datetime import date
from typing import Literal

MONTHS = ("January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December")
# 29 February is allowed when there is no year.
DAYS_IN_MONTH = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
MIN_YEAR = 1900

DateKind = Literal["birthday", "anniversary", "special"]
DATE_KINDS: tuple[DateKind, ...] = ("birthday", "anniversary", "special")
# How the date is named in messages to the user ("Please pick the anniversary date.")
DATE_LABEL: dict[str, str] = {"birthday": "birthday date", "anniversary": "anniversary date", "special": "date"}
DATE_LABEL_HI: dict[str, str] = {"birthday": "जन्मदिन की तारीख़", "anniversary": "सालगिरह की तारीख़", "special": "तारीख़"}


def _leap(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def valid_year(year: int | None) -> bool:
    return isinstance(year, int) and MIN_YEAR <= year <= date.today().year


def valid(day: int | None, month: int | None, year: int | None = None) -> bool:
    """Day + month (+ the year when one is given: then 29 February needs a leap year)."""
    if not isinstance(day, int) or not isinstance(month, int):
        return False
    if not (1 <= month <= 12 and 1 <= day <= DAYS_IN_MONTH[month - 1]):
        return False
    if year is None:
        return True
    return valid_year(year) and not (month == 2 and day == 29 and not _leap(year))


def birthday_values(day: int | None, month: int | None, year: int | None = None) -> dict[str, str]:
    """{"birth_day": "1", "birth_month": "December", "birth_date": "1 December", "date_year": "2021"}, or {} when there is no
    valid date. The year is left out when there is none."""
    if not valid(day, month):
        return {}
    name = MONTHS[month - 1]
    values = {"birth_day": str(day), "birth_month": name, "birth_date": f"{day} {name}"}
    if valid(day, month, year) and year is not None:
        values["date_year"] = str(year)
    return values


def date_kind(row: dict) -> DateKind:
    """What the date in a template means: the admin's choice (templates.date_kind), else from its category."""
    kind = row.get("date_kind")
    if kind in DATE_KINDS:
        return kind
    slug = (row.get("categories") or {}).get("slug") or row.get("occasion")
    return slug if slug in ("birthday", "anniversary") else "special"
