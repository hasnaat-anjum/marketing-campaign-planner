"""Exact money math.

All money is stored as integer cents. Never use floats for money: a float
such as 0.1 + 0.2 == 0.30000000000000004 would silently corrupt budgets,
spend and revenue totals. Parsing goes through ``decimal.Decimal`` and the
result is converted to an exact integer number of cents.
"""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CENT = Decimal("0.01")


def dollars_to_cents(value):
    """Convert a dollar amount (str, int, float or Decimal) to integer cents.

    Accepts "$1,234.56", "1200", 1200.50 and Decimal("1200.50").
    Raises ValueError on anything that is not a valid money amount.
    """
    if isinstance(value, int):
        return value * 100
    if isinstance(value, float):
        # Go through str() so 19.99 stays 19.99 instead of 19.989999...
        value = str(value)
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, str):
        text = value.strip().replace("$", "").replace(",", "")
        if not text:
            raise ValueError("empty money amount")
        try:
            dec = Decimal(text)
        except InvalidOperation:
            raise ValueError("invalid money amount: %r" % value)
    else:
        raise ValueError("invalid money amount: %r" % (value,))
    cents = (dec / CENT).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(cents)


def cents_to_dollars(cents):
    """Convert integer cents to a Decimal dollar amount."""
    return (Decimal(int(cents)) * CENT).quantize(CENT)


def format_money(cents):
    """Format integer cents as a dollar string, e.g. 123456 -> "$1,234.56".

    Negative amounts keep the minus sign in front: -$25.00.
    """
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    dollars, rem = divmod(abs(cents), 100)
    return "%s$%s.%02d" % (sign, format(dollars, ","), rem)


def format_money_short(cents):
    """Short form used in tables: $1.2k for large amounts, else $1,234.56."""
    cents = int(cents)
    if abs(cents) >= 100_000_00:  # $100,000+
        return "$%sk" % format(cents / 100_000.0, ",.1f")
    return format_money(cents)
