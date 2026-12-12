
"""Utilities for accessing trained ESTATIQ model artifacts."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import config
import joblib


@lru_cache(maxsize=8)
def _read_json(path: str, mtime: float) -> dict:
    """Read and cache JSON data, refreshing automatically when files change."""
    return json.loads(Path(path).read_text())


def _load(path: Path) -> dict | None:
    """Safely load a JSON artifact."""
    if not path.exists():
        return None

    try:
        return _read_json(str(path), path.stat().st_mtime)
    except (json.JSONDecodeError, OSError):
        return None


def get_metrics() -> dict | None:
    """Retrieve saved model evaluation metrics."""
    return _load(config.METRICS_PATH)


def get_metadata() -> dict | None:
    """Retrieve saved dataset and model metadata."""
    return _load(config.METADATA_PATH)


def artifacts_ready() -> bool:
    """Check whether all required model artifacts are available."""
    return (
        get_metrics() is not None
        and get_metadata() is not None
        and config.BEST_MODEL_PATH.exists()
    )


def model_summary() -> dict | None:
    """Return a summary of the best-performing model."""
    metrics = get_metrics()

    if not metrics:
        return None

    best = metrics["best_model"]

    return {
        "name": best,
        "r2": metrics["models"][best]["test"]["r2"],
        "trained_at": metrics.get("trained_at_utc", "")[:10]
    }


@lru_cache(maxsize=2)
def _read_model(path: str, mtime_ns: int):
    """Load and cache a trained machine learning model."""
    return joblib.load(path)


def get_best_model():
    """Safely retrieve the best-performing trained model."""
    if not config.BEST_MODEL_PATH.exists():
        return None

    try:
        return _read_model(
            str(config.BEST_MODEL_PATH),
            config.BEST_MODEL_PATH.stat().st_mtime_ns
        )
    except Exception:
        return None
