"""Loading and cleaning of the raw house price dataset.

Every cleaning step is recorded in a report so that the numbers can be shown
in the app (About / Model Performance pages) instead of being hardcoded.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

import config

# Conversion factors to square feet for the non-sqft units present in the data.
UNIT_TO_SQFT = {
    "sq. meter": 10.7639,
    "sq. yards": 9.0,
    "acres": 43560.0,
    "guntha": 1089.0,
    "cents": 435.6,
    "perch": 272.25,
    "grounds": 2400.0,
}

REQUIRED_COLUMNS = {
    "area_type", "availability", "location", "size", "total_sqft", "bath", "balcony", "price",
}


class DataValidationError(ValueError):
    """Raised when the dataset is missing or malformed."""


def load_raw(path: Path | str = config.RAW_DATA_PATH) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        raise DataValidationError(f"Dataset not found at {path}")
    df = pd.read_csv(path)
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise DataValidationError(f"Dataset is missing columns: {sorted(missing)}")
    return df


def parse_sqft(value) -> float:
    """Convert messy `total_sqft` strings to square feet.

    Handles plain numbers, ranges ("2100 - 2850" -> midpoint) and area units
    ("34.46Sq. Meter"). Returns NaN when the value cannot be interpreted.
    """
    if pd.isna(value):
        return np.nan
    text = str(value).strip().lower()
    try:
        return float(text)
    except ValueError:
        pass
    range_match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)", text)
    if range_match:
        return (float(range_match.group(1)) + float(range_match.group(2))) / 2
    unit_match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([a-z. ]+)", text)
    if unit_match:
        unit = re.sub(r"\s+", " ", unit_match.group(2)).strip()
        if unit in UNIT_TO_SQFT:
            return float(unit_match.group(1)) * UNIT_TO_SQFT[unit]
    return np.nan


def parse_bhk(value) -> float:
    """Extract the bedroom count from strings such as '2 BHK' or '4 Bedroom'."""
    if pd.isna(value):
        return np.nan
    match = re.match(r"\s*(\d+)", str(value))
    return float(match.group(1)) if match else np.nan


def _normalise_text(series: pd.Series) -> pd.Series:
    return series.astype("string").str.strip().str.replace(r"\s+", " ", regex=True)


def _remove_ppsf_outliers(df: pd.DataFrame) -> pd.DataFrame:
    """Per-location IQR filter on price per sq ft.

    Locations with fewer than MIN_LOCATION_ROWS_FOR_PPSF_FILTER rows do not have
    enough data for a stable local range, so they are filtered against the
    global price-per-sqft range instead.
    """
    k = config.IQR_MULTIPLIER
    q1_g, q3_g = df["price_per_sqft"].quantile([0.25, 0.75])
    g_low, g_high = q1_g - k * (q3_g - q1_g), q3_g + k * (q3_g - q1_g)

    counts = df["location"].map(df["location"].value_counts())
    grouped = df.groupby("location")["price_per_sqft"]
    q1 = grouped.transform(lambda s: s.quantile(0.25))
    q3 = grouped.transform(lambda s: s.quantile(0.75))
    iqr = q3 - q1

    enough = counts >= config.MIN_LOCATION_ROWS_FOR_PPSF_FILTER
    low = np.where(enough, q1 - k * iqr, g_low)
    high = np.where(enough, q3 + k * iqr, g_high)
    keep = (df["price_per_sqft"] >= low) & (df["price_per_sqft"] <= high)
    return df[keep]


def clean_dataset(raw: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """Clean the raw dataframe. Returns (clean_df, report_steps)."""
    steps: list[dict] = []

    def log(name: str, before: int, after: int, note: str = "") -> None:
        steps.append({"step": name, "rows_before": before, "rows_after": after,
                      "rows_removed": before - after, "note": note})

    df = raw.copy()
    log("Raw dataset", len(df), len(df))

    # 1. Duplicates
    n = len(df)
    df = df.drop_duplicates()
    log("Remove duplicate rows", n, len(df))

    # 2. Standardise text, derive fields
    df["location"] = _normalise_text(df["location"]).astype(object)
    df["area_type"] = _normalise_text(df["area_type"]).astype(object)
    df["availability_status"] = np.where(
        df["availability"].astype("string").str.strip() == "Ready To Move",
        "Ready to Move", "Under Construction")
    df["bhk"] = df["size"].map(parse_bhk)
    df["total_sqft"] = df["total_sqft"].map(parse_sqft)

    # 3. Rows that cannot be used
    n = len(df)
    df = df.dropna(subset=["location", "bhk", "total_sqft", "price"])
    log("Drop rows missing location / bedrooms / area / price", n, len(df),
        "Includes areas in units that could not be converted to sq ft")

    # 4. Basic sanity rules
    n = len(df)
    df = df[df["total_sqft"] / df["bhk"] >= config.MIN_SQFT_PER_BHK]
    log("Remove implausible size", n, len(df),
        f"Less than {config.MIN_SQFT_PER_BHK} sq ft per bedroom")

    n = len(df)
    df = df[df["total_sqft"] <= config.MAX_SQFT]
    log("Remove extreme areas", n, len(df),
        f"More than {config.MAX_SQFT:,} sq ft (mostly acre-sized plots; too sparse to model)")

    n = len(df)
    df = df[~(df["bath"] > df["bhk"] + config.MAX_BATH_OVER_BHK)]
    log("Remove implausible bathroom count", n, len(df),
        f"More than bedrooms + {config.MAX_BATH_OVER_BHK} bathrooms")

    # 5. Price-per-sqft outliers (price is in lakhs -> * 100000)
    df["price_per_sqft"] = df["price"] * 100_000 / df["total_sqft"]
    n = len(df)
    df = _remove_ppsf_outliers(df)
    log("Remove price-per-sq-ft outliers", n, len(df),
        f"Per-location IQR x {config.IQR_MULTIPLIER} (global range for small locations)")

    df = df.reset_index(drop=True)
    keep_cols = config.FEATURES + [config.TARGET, "price_per_sqft"]
    return df[keep_cols], steps


def load_clean_dataset(refresh: bool = False) -> pd.DataFrame:
    """Return the cleaned dataset, using the cached CSV when available."""
    if config.CLEAN_DATA_PATH.exists() and not refresh:
        return pd.read_csv(config.CLEAN_DATA_PATH)
    clean, _ = clean_dataset(load_raw())
    config.CLEAN_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    clean.to_csv(config.CLEAN_DATA_PATH, index=False)
    return clean
