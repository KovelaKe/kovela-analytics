"""Small helpers that turn raw numbers into readable text."""

MINUS = "−"  # a proper minus sign, wider than a hyphen


def kes(amount):
    """'KES 33.4M' for millions, 'KES 2,951' otherwise."""
    amount = float(amount)
    if abs(amount) >= 1_000_000:
        return f"KES {amount / 1_000_000:,.1f}M"
    return f"KES {amount:,.0f}"


def kes_compact(amount):
    """'KES 33.4M', 'KES 371k' or 'KES 950' - for tight spaces."""
    amount = float(amount)
    if abs(amount) >= 1_000_000:
        return f"KES {amount / 1_000_000:,.1f}M"
    if abs(amount) >= 1_000:
        return f"KES {amount / 1_000:,.0f}k"
    return f"KES {amount:,.0f}"


def pct_change(now, before):
    """Change as a fraction (0.078 = +7.8%). None if there's nothing to compare with."""
    if before is None or float(before) == 0:
        return None
    return float(now) / float(before) - 1


def signed_pct(fraction, decimals=1):
    """0.078 -> '+7.8%', -0.006 -> '−0.6%'."""
    text = f"{abs(fraction) * 100:.{decimals}f}%"
    return ("+" if fraction >= 0 else MINUS) + text


def signed_points(points):
    """0.5 -> '+0.5 pts', -0.5 -> '−0.5 pts' (percentage points)."""
    return ("+" if points >= 0 else MINUS) + f"{abs(points):.1f} pts"


def short_date(d):
    """'4 May'"""
    return f"{d.day} {d:%b}"


def long_date(d):
    """'1 Aug 2026'"""
    return f"{d.day} {d:%b %Y}"


def direction(fraction, flat=0.005):
    """'up', 'down' or 'flat' (changes under half a percent count as flat)."""
    if fraction is None or abs(fraction) < flat:
        return "flat"
    return "up" if fraction > 0 else "down"
