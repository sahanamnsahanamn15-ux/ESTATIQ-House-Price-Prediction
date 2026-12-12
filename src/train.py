"""Train, evaluate and save the ESTATIQ models.

Run from the project root:

    python -m src.train

What it does
------------
1. Loads and cleans the dataset (cleaning report is saved).
2. Splits into train / held-out test sets.
3. Trains Linear Regression, Decision Tree and Random Forest (log-price target,
   light hyper-parameter search for the tree models, all inside sklearn Pipelines).
4. Evaluates every model on the untouched test set + 5-fold CV on the training set.
5. Picks the best model by cross-validated R^2 (not by test score).
6. Calibrates a prediction interval for the best model from out-of-fold residuals
   (split-conformal style) and *measures its real coverage on the test set*.
7. Computes permutation feature importance on the test set for every model.
8. Saves models, metrics.json and metadata.json for the web app.
"""
from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import TransformedTargetRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import (GridSearchCV, KFold, RandomizedSearchCV,
                                     cross_val_predict, cross_val_score,
                                     train_test_split)
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeRegressor

import config
from src.data_loader import clean_dataset, load_raw
from src.preprocessing import build_preprocessor

SCATTER_POINTS = 300  # number of test points stored for predicted-vs-actual plots


# --------------------------------------------------------------------------- #
# Model definitions
# --------------------------------------------------------------------------- #
def _wrap(model, scale_numeric: bool) -> TransformedTargetRegressor:
    """Pipeline(preprocess -> model) trained on log(1 + price)."""
    pipe = Pipeline([("prep", build_preprocessor(scale_numeric)), ("model", model)])
    return TransformedTargetRegressor(regressor=pipe, func=np.log1p, inverse_func=np.expm1)


def build_candidates() -> dict:
    cv = KFold(n_splits=3, shuffle=True, random_state=config.RANDOM_STATE)
    rs = config.RANDOM_STATE
    return {
        "Linear Regression": {
            "estimator": _wrap(LinearRegression(), scale_numeric=True),
            "search": None,
        },
        "Decision Tree": {
            "estimator": _wrap(DecisionTreeRegressor(random_state=rs), scale_numeric=False),
            "search": GridSearchCV(
                _wrap(DecisionTreeRegressor(random_state=rs), scale_numeric=False),
                {"regressor__model__max_depth": [8, 12, 16, None],
                 "regressor__model__min_samples_leaf": [3, 5, 10]},
                cv=cv, scoring="r2", n_jobs=-1),
        },
        "Random Forest": {
            "estimator": _wrap(RandomForestRegressor(n_estimators=150, random_state=rs, n_jobs=-1),
                               scale_numeric=False),
            "search": RandomizedSearchCV(
                _wrap(RandomForestRegressor(n_estimators=150, random_state=rs, n_jobs=-1),
                      scale_numeric=False),
                {"regressor__model__max_depth": [16, 24, None],
                 "regressor__model__min_samples_leaf": [1, 2, 4],
                 "regressor__model__max_features": [0.4, 0.6, 0.8]},
                n_iter=6, cv=cv, scoring="r2", random_state=rs, n_jobs=1),
        },
    }


# --------------------------------------------------------------------------- #
# Evaluation helpers
# --------------------------------------------------------------------------- #
def regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    ape = np.abs(y_pred - y_true) / y_true
    return {
        "r2": float(r2_score(y_true, y_pred)),
        "r2_log_price": float(r2_score(np.log1p(y_true), np.log1p(y_pred))),
        "mae_lakhs": float(mean_absolute_error(y_true, y_pred)),
        "rmse_lakhs": float(math.sqrt(mean_squared_error(y_true, y_pred))),
        "mape_pct": float(ape.mean() * 100),
        "median_ape_pct": float(np.median(ape) * 100),
    }


def calibrate_interval(model, X_train: pd.DataFrame, y_train: pd.Series) -> float:
    """Return the log-scale half-width q so that ~INTERVAL_COVERAGE of residuals fall within +-q.

    Uses out-of-fold predictions on the training set (each row is predicted by a model that
    never saw it), with the finite-sample conformal quantile correction.
    """
    cv = KFold(n_splits=config.CV_FOLDS, shuffle=True, random_state=config.RANDOM_STATE)
    oof = cross_val_predict(model, X_train, y_train, cv=cv, n_jobs=1)
    residuals = np.abs(np.log1p(y_train.to_numpy()) - np.log1p(oof))
    n = len(residuals)
    level = min(1.0, math.ceil((n + 1) * config.INTERVAL_COVERAGE) / n)
    return float(np.quantile(residuals, level, method="higher"))


def interval_bounds(pred: np.ndarray, q: float) -> tuple[np.ndarray, np.ndarray]:
    log_pred = np.log1p(pred)
    return np.expm1(log_pred - q), np.expm1(log_pred + q)


def evaluate_interval(y_test: pd.Series, pred: np.ndarray, q: float) -> dict:
    low, high = interval_bounds(pred, q)
    y = y_test.to_numpy()
    covered = (y >= low) & (y <= high)
    bands = pd.qcut(y, 3, labels=["lower-priced", "mid-priced", "higher-priced"])
    by_band = {str(b): float(covered[bands == b].mean()) for b in bands.categories}
    return {
        "target_coverage": config.INTERVAL_COVERAGE,
        "log_half_width": q,
        "empirical_test_coverage": float(covered.mean()),
        "coverage_by_price_band": by_band,
        "median_relative_width_pct": float(np.median((high - low) / pred) * 100),
        "method": "Split-conformal style: quantile of out-of-fold absolute log-residuals "
                  "on the training set; coverage measured on the held-out test set.",
    }


def feature_importance(model, X_test: pd.DataFrame, y_test: pd.Series) -> dict:
    result = permutation_importance(model, X_test, y_test, scoring="r2", n_repeats=5,
                                    random_state=config.RANDOM_STATE, n_jobs=1)
    return {col: {"mean": float(m), "std": float(s)}
            for col, m, s in zip(X_test.columns, result.importances_mean, result.importances_std)}


# --------------------------------------------------------------------------- #
# Main training routine
# --------------------------------------------------------------------------- #
def run_training() -> dict:
    t0 = time.time()
    print("[1/6] Loading and cleaning data ...")
    raw = load_raw()
    clean, cleaning_report = clean_dataset(raw)
    config.CLEAN_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    clean.to_csv(config.CLEAN_DATA_PATH, index=False)
    for s in cleaning_report:
        print(f"      {s['step']:<55} {s['rows_before']:>6} -> {s['rows_after']:>6}")

    X, y = clean[config.FEATURES], clean[config.TARGET]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=config.TEST_SIZE, random_state=config.RANDOM_STATE)
    print(f"      Train rows: {len(X_train)} | Test rows: {len(X_test)}")

    print("[2/6] Training and tuning models ...")
    fitted, results = {}, {}
    cv = KFold(n_splits=config.CV_FOLDS, shuffle=True, random_state=config.RANDOM_STATE)
    for name, spec in build_candidates().items():
        t = time.time()
        if spec["search"] is not None:
            spec["search"].fit(X_train, y_train)
            model = spec["search"].best_estimator_
            best_params = {k.replace("regressor__model__", ""): v
                           for k, v in spec["search"].best_params_.items()}
        else:
            model = spec["estimator"].fit(X_train, y_train)
            best_params = {}
        cv_scores = cross_val_score(model, X_train, y_train, cv=cv, scoring="r2", n_jobs=1)
        pred_test = model.predict(X_test)
        pred_train = model.predict(X_train)
        fitted[name] = model
        results[name] = {
            "best_params": best_params,
            "cv_r2_mean": float(cv_scores.mean()),
            "cv_r2_std": float(cv_scores.std()),
            "train_r2": float(r2_score(y_train, pred_train)),
            "test": regression_metrics(y_test.to_numpy(), pred_test),
            "training_seconds": round(time.time() - t, 1),
        }
        sample = np.random.RandomState(config.RANDOM_STATE).choice(
            len(y_test), size=min(SCATTER_POINTS, len(y_test)), replace=False)
        results[name]["scatter"] = {
            "actual": [round(float(v), 2) for v in y_test.to_numpy()[sample]],
            "predicted": [round(float(v), 2) for v in pred_test[sample]],
        }
        print(f"      {name:<18} CV R2 {cv_scores.mean():.3f} | test R2 {results[name]['test']['r2']:.3f} "
              f"| MAE {results[name]['test']['mae_lakhs']:.1f} L | {results[name]['training_seconds']}s")

    best_name = max(results, key=lambda n: results[n]["cv_r2_mean"])
    best_model = fitted[best_name]
    print(f"[3/6] Best model (by cross-validated R2): {best_name}")

    print("[4/6] Calibrating and validating prediction interval ...")
    q = calibrate_interval(best_model, X_train, y_train)
    interval = evaluate_interval(y_test, best_model.predict(X_test), q)
    print(f"      Target coverage {interval['target_coverage']:.0%} | "
          f"measured on test set {interval['empirical_test_coverage']:.1%} | "
          f"by price band {interval['coverage_by_price_band']}")

    print("[5/6] Computing permutation feature importance ...")
    for name, model in fitted.items():
        results[name]["feature_importance"] = feature_importance(model, X_test, y_test)

    print("[6/6] Saving artefacts ...")
    config.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(best_model, config.BEST_MODEL_PATH)
    joblib.dump(fitted, config.ALL_MODELS_PATH)

    loc_counts = clean["location"].value_counts()
    train_loc_counts = X_train["location"].value_counts()
    metrics = {
        "trained_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "best_model": best_name,
        "selection_rule": "Highest mean cross-validated R2 on the training set",
        "models": results,
        "interval": interval,
        "split": {"train_rows": len(X_train), "test_rows": len(X_test),
                  "test_size": config.TEST_SIZE, "random_state": config.RANDOM_STATE},
    }
    metadata = {
        "cleaning_report": cleaning_report,
        "features": {"numeric": config.NUMERIC_FEATURES, "categorical": config.CATEGORICAL_FEATURES},
        "target_unit": "INR lakhs (1 lakh = 100,000)",
        "dataset": {
            "rows_raw": int(len(raw)),
            "rows_clean": int(len(clean)),
            "price_mean_lakhs": float(clean["price"].mean()),
            "price_median_lakhs": float(clean["price"].median()),
            "price_max_lakhs": float(clean["price"].max()),
            "price_min_lakhs": float(clean["price"].min()),
            "n_locations": int(loc_counts.size),
        },
        "ranges": {c: {"min": float(clean[c].min()), "max": float(clean[c].max())}
                   for c in ["total_sqft", "bhk", "bath", "balcony"]},
        "area_types": sorted(clean["area_type"].unique().tolist()),
        "availability_options": sorted(clean["availability_status"].unique().tolist()),
        "locations": [
            {"name": loc, "listings": int(cnt),
             "median_price_per_sqft": float(clean.loc[clean["location"] == loc, "price_per_sqft"].median()),
             "known_to_model": bool(train_loc_counts.get(loc, 0) >= config.RARE_LOCATION_THRESHOLD)}
            for loc, cnt in loc_counts.items()
        ],
        "rare_location_threshold": config.RARE_LOCATION_THRESHOLD,
        "library_versions": {"scikit-learn": sklearn.__version__, "pandas": pd.__version__,
                             "numpy": np.__version__},
    }
    config.METRICS_PATH.write_text(json.dumps(metrics, indent=2))
    config.METADATA_PATH.write_text(json.dumps(metadata, indent=2))
    print(f"Done in {time.time() - t0:.0f}s. Artefacts saved to {config.MODELS_DIR}")
    return metrics


if __name__ == "__main__":
    run_training()
