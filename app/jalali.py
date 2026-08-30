"""Jalali (Solar Hijri) presentation layer for reminders.

Display/input-only, by design: every stored date in this app (Reminder.reminder_date,
and every other date column already in the schema) stays Gregorian. This module only
converts a Jalali date a user typed -> Gregorian, right before it touches the database,
and a Gregorian date already in the database -> Jalali, only at the moment it's
rendered. Nothing here changes any existing table or column.

Uses the `jdatetime` library rather than hand-rolled calendar math.
"""
import datetime as dt

import jdatetime

PERSIAN_MONTH_NAMES = [
    "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
]

_PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_LATIN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


def to_persian_digits(s: str) -> str:
    return s.translate(_PERSIAN_DIGITS)


def to_jalali_str(value: dt.date | dt.datetime | None, persian_digits: bool = True) -> str | None:
    """Gregorian date -> 'YYYY/MM/DD' Jalali string for display. None-safe."""
    if value is None:
        return None
    d = value.date() if isinstance(value, dt.datetime) else value
    j = jdatetime.date.fromgregorian(date=d)
    s = f"{j.year}/{j.month:02d}/{j.day:02d}"
    return to_persian_digits(s) if persian_digits else s


def to_jalali_label(value: dt.date | dt.datetime | None) -> str | None:
    """Gregorian date -> 'D Month YYYY' Jalali label for display. None-safe."""
    if value is None:
        return None
    d = value.date() if isinstance(value, dt.datetime) else value
    j = jdatetime.date.fromgregorian(date=d)
    return to_persian_digits(f"{j.day} {PERSIAN_MONTH_NAMES[j.month - 1]} {j.year}")


def current_jalali_year_month() -> tuple[int, int]:
    j = jdatetime.date.fromgregorian(date=dt.date.today())
    return j.year, j.month


def jalali_month_day_count(jalali_year: int, jalali_month: int) -> int:
    if jalali_month <= 6:
        return 31
    if jalali_month <= 11:
        return 30
    return 30 if jdatetime.date(jalali_year, 1, 1).isleap() else 29


def jalali_to_gregorian(jalali_year: int, jalali_month: int, jalali_day: int) -> dt.date:
    return jdatetime.date(jalali_year, jalali_month, jalali_day).togregorian()


def gregorian_to_jalali(value: dt.date) -> tuple[int, int, int]:
    j = jdatetime.date.fromgregorian(date=value)
    return j.year, j.month, j.day


def parse_jalali_date(raw: str) -> dt.date:
    """Parses a free-typed Jalali date ('1405/05/12', '1405-05-12', Persian
    digits accepted) into a Gregorian date. Raises ValueError with a Persian
    message on anything invalid — never silently guesses."""
    if not raw or not raw.strip():
        raise ValueError("تاریخ وارد نشده است.")
    normalized = raw.strip().translate(_LATIN_DIGITS).replace("-", "/")
    parts = normalized.split("/")
    if len(parts) != 3:
        raise ValueError(f"فرمت تاریخ نامعتبر است: «{raw}». باید به‌صورت YYYY/MM/DD باشد.")
    try:
        jy, jm, jd = (int(p) for p in parts)
    except ValueError:
        raise ValueError(f"فرمت تاریخ نامعتبر است: «{raw}». باید به‌صورت YYYY/MM/DD باشد.")
    if not (1 <= jm <= 12):
        raise ValueError(f"ماه شمسی نامعتبر است: {jm}.")
    if not (1200 <= jy <= 1500):
        raise ValueError(f"سال شمسی نامعتبر است: {jy}.")
    try:
        return jdatetime.date(jy, jm, jd).togregorian()
    except ValueError as exc:
        raise ValueError(f"روز نامعتبر است: «{raw}». ({exc})")
