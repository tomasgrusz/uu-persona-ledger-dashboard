"""Number and date formatting (port of ``dashboard/src/format.ts``).

The React app uses ``Intl.NumberFormat`` with compact notation. Python has no
built-in equivalent, so the en-US compact rules are reimplemented here
(``12.9K``, ``$4.8M``, one fraction digit at most). Quirk kept on purpose:
compact *currency* always shows that digit (``$1.0K``) while compact *numbers*
drop a trailing ``.0`` (``1K``), because Intl clamps currency's default of two
minimum fraction digits to the maximum of one.
"""

from datetime import date

from .types import DateRange, ValueFormat

# (threshold, suffix), largest first, as used by en-US compact notation.
_COMPACT_UNITS = [(1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")]


def _compact(value: float, fixed_decimal: bool = False) -> str:
    """Format a non-negative number >= 1000 like Intl compact notation, e.g. 12900 -> "12.9K".

    ``fixed_decimal`` keeps the ".0" (currency style: "1.0K" instead of "1K").
    """
    spec = ".1f" if fixed_decimal else "g"
    for i, (threshold, suffix) in enumerate(_COMPACT_UNITS):
        if value >= threshold:
            scaled = round(value / threshold, 1)
            # Rounding can push into the next unit (999,960 -> "1000K"); bump it up.
            if scaled >= 1000 and i > 0:
                bigger, bigger_suffix = _COMPACT_UNITS[i - 1]
                scaled, suffix = round(value / bigger, 1), bigger_suffix
            return f"{scaled:{spec}}{suffix}"
    scaled = round(value, 1)
    # 999.96 rounds to 1000, which compact notation shows as "1K".
    return _compact(1000, fixed_decimal) if scaled >= 1000 else f"{scaled:g}"


def format_value(value: float, fmt: ValueFormat) -> str:
    """Values under 1,000 are shown in full; larger ones are compacted (12.9K, $4.8M).

    Like the React version, the sign is dropped: callers render direction
    separately (arrow + "+"/"−").
    """
    abs_value = abs(value)
    if fmt == "currency":
        return f"${abs_value:,.2f}" if abs_value < 1000 else f"${_compact(abs_value, fixed_decimal=True)}"
    if fmt == "number":
        return _compact(abs_value)
    if fmt == "percent":
        return f"{abs_value:.1f}%"
    raise ValueError(f"Unknown value format: {fmt!r}")


def format_number(value: float) -> str:
    """Full number with thousands separators, e.g. 10378 -> "10,378" (toLocaleString)."""
    return f"{value:,.0f}" if float(value).is_integer() else f"{value:,.3f}".rstrip("0")


def format_change(change: float) -> str:
    """Signed percent change with a true minus sign, e.g. -7.5 -> "−7.5%"."""
    return f"{'−' if change < 0 else '+'}{abs(change):.1f}%"


def format_date(iso: str) -> str:
    """"2025-09-01" -> "Sep 1, 2025" (date-only, so no timezone shift)."""
    d = date.fromisoformat(iso)
    return f"{d:%b} {d.day}, {d.year}"


def format_date_range(date_range: DateRange) -> str:
    if date_range["type"] == "rolling":
        return f"Last {date_range['days']} days"
    return f"{format_date(date_range['start'])} – {format_date(date_range['end'])}"


def format_hour(hour: int) -> str:
    """0 -> "12 AM", 13 -> "1 PM"."""
    return f"{hour % 12 or 12} {'AM' if hour < 12 else 'PM'}"


def format_hour_short(hour: int) -> str:
    """0 -> "12a", 13 -> "1p" (axis ticks)."""
    return f"{hour % 12 or 12}{'a' if hour < 12 else 'p'}"
