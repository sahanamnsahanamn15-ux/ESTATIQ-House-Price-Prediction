
"""Utility functions for displaying property prices and numerical values.

Property prices in the dataset are represented in Indian Rupees (INR) lakhs.
"""
from __future__ import annotations


def format_lakhs(value) -> str:
    """Format a property price in lakhs or crores."""
    if value is None:
        return "—"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "—"
    if v >= 100:
        return f"₹{v / 100:,.2f} Cr"
    return f"₹{v:,.1f} L"


def format_int(value) -> str:
    """Format a numerical value as an integer with thousands separators."""
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "—"
