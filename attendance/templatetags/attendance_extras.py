"""
Custom template tags and filters for the attendance app.
"""
from django import template

register = template.Library()


@register.filter
def percentage(attended, held):
    """Calculate attendance percentage."""
    try:
        attended = int(attended)
        held = int(held)
        if held == 0:
            return "N/A"
        return f"{(attended / held * 100):.1f}%"
    except (ValueError, TypeError, ZeroDivisionError):
        return "N/A"


@register.filter
def percentage_class(attended, held):
    """Return CSS class based on attendance percentage."""
    try:
        attended = int(attended)
        held = int(held)
        if held == 0:
            return "pct-na"
        pct = attended / held * 100
        if pct >= 75:
            return "pct-good"
        elif pct >= 50:
            return "pct-warn"
        else:
            return "pct-danger"
    except (ValueError, TypeError, ZeroDivisionError):
        return "pct-na"
