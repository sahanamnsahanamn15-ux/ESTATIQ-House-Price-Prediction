"""JSON API routes for ESTATIQ."""
import math

import numpy as np
import pandas as pd
from flask import Blueprint, jsonify, request

import config
from src import artifacts

api = Blueprint("api", __name__, url_prefix="/api")


@api.route("/health")
def health():
    ready = artifacts.artifacts_ready()
    return jsonify({
        "status": "ok" if ready else "model_missing",
        "artifacts_ready": ready
    }), (200 if ready else 503)


@api.route("/meta")
def meta():
    metadata = artifacts.get_metadata()
    if metadata is None:
        return jsonify({"error": "Model artefacts not found."}), 503

    return jsonify({
        k: metadata[k]
        for k in (
            "dataset", "ranges", "area_types",
            "availability_options", "locations", "target_unit"
        )
    })


@api.route("/predict", methods=["POST"])
def predict():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Please provide valid property details."}), 400

    required = config.FEATURES

    missing = [field for field in required if field not in data]
    if missing:
        return jsonify({
            "error": "Missing fields: " + ", ".join(missing)
        }), 400

    try:
        numeric_fields = ["total_sqft", "bhk", "bath", "balcony"]
        values = {}

        for field in numeric_fields:
            value = float(data[field])

            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{field} must be a valid non-negative number.")

            values[field] = value

        if values["total_sqft"] <= 0 or values["bhk"] <= 0:
            raise ValueError("Area and BHK must be greater than zero.")

        for field in ["location", "area_type", "availability_status"]:
            if not isinstance(data[field], str) or not data[field].strip():
                raise ValueError(f"Please provide a valid {field}.")

            values[field] = data[field].strip()

        metadata = artifacts.get_metadata()
        if metadata is None:
            return jsonify({"error": "Model metadata is unavailable."}), 503

        if values["area_type"] not in metadata["area_types"]:
            raise ValueError("Please select a valid area type.")

        if values["availability_status"] not in metadata["availability_options"]:
            raise ValueError("Please select a valid availability status.")

        model = artifacts.get_best_model()
        if model is None:
            return jsonify({"error": "The trained model could not be loaded."}), 503

        input_data = pd.DataFrame(
            [{feature: values[feature] for feature in config.FEATURES}],
            columns=config.FEATURES
        )

        prediction = float(model.predict(input_data)[0])

        if not math.isfinite(prediction) or prediction < 0:
            raise ValueError("The model returned an invalid prediction.")

        metrics = artifacts.get_metrics() or {}
        interval = metrics.get("interval", {})
        q = float(interval.get("log_half_width", 0))

        lower = float(np.expm1(np.log1p(prediction) - q))
        upper = float(np.expm1(np.log1p(prediction) + q))

        return jsonify({
            "prediction_lakhs": round(prediction, 2),
            "prediction_rupees": round(prediction * 100000, 2),
            "price_per_sqft": round(
                prediction * 100000 / values["total_sqft"], 2
            ),
            "lower_bound_lakhs": round(lower, 2),
            "upper_bound_lakhs": round(upper, 2),
            "lower_bound_rupees": round(lower * 100000, 2),
            "upper_bound_rupees": round(upper * 100000, 2),
            "interval_coverage": 80,
            "model_name": metrics.get("best_model", "ESTATIQ model")
        })

    except (ValueError, TypeError, KeyError) as error:
        return jsonify({"error": str(error)}), 400

    except Exception:
        return jsonify({
            "error": "Prediction failed. Please check the property details."
        }), 500
@api.route("/analytics")
def analytics():
    """Return market analytics calculated from the cleaned dataset."""
    from src.data_loader import load_clean_dataset

    try:
        df = load_clean_dataset()

        # Read optional filters
        location = request.args.get("location", "").strip()
        area_type = request.args.get("area_type", "").strip()
        min_price = request.args.get("min_price", type=float)
        max_price = request.args.get("max_price", type=float)
        min_bhk = request.args.get("min_bhk", type=float)
        max_bhk = request.args.get("max_bhk", type=float)

        filtered = df.copy()

        if location:
            filtered = filtered[
                filtered["location"].str.contains(
                    location, case=False, na=False
                )
            ]

        if area_type:
            filtered = filtered[filtered["area_type"] == area_type]

        if min_price is not None:
            filtered = filtered[filtered["price"] >= min_price]

        if max_price is not None:
            filtered = filtered[filtered["price"] <= max_price]

        if min_bhk is not None:
            filtered = filtered[filtered["bhk"] >= min_bhk]

        if max_bhk is not None:
            filtered = filtered[filtered["bhk"] <= max_bhk]

        if filtered.empty:
            return jsonify({"error": "No properties match these filters."}), 404

        # Summary statistics
        summary = {
            "total_properties": int(len(filtered)),
            "average_price_lakhs": round(float(filtered["price"].mean()), 2),
            "median_price_lakhs": round(float(filtered["price"].median()), 2),
            "average_price_per_sqft": round(
                float(filtered["price_per_sqft"].mean()), 2
            ),
            "average_area": round(float(filtered["total_sqft"].mean()), 2)
        }

        # Location-wise comparison (top 10 by record count)
        location_data = (
            filtered.groupby("location")
            .agg(
                property_count=("price", "count"),
                average_price=("price", "mean"),
                average_price_per_sqft=("price_per_sqft", "mean")
            )
            .sort_values("property_count", ascending=False)
            .head(10)
            .reset_index()
        )

        locations = [
            {
                "location": row["location"],
                "property_count": int(row["property_count"]),
                "average_price_lakhs": round(float(row["average_price"]), 2),
                "average_price_per_sqft": round(
                    float(row["average_price_per_sqft"]), 2
                )
            }
            for _, row in location_data.iterrows()
        ]

        # BHK-wise comparison
        bhk_data = (
            filtered.groupby("bhk")["price"]
            .mean()
            .sort_index()
        )

        bhk_comparison = [
            {
                "bhk": int(bhk),
                "average_price_lakhs": round(float(price), 2)
            }
            for bhk, price in bhk_data.items()
        ]

        # Area type comparison
        area_data = (
            filtered.groupby("area_type")["price"]
            .mean()
            .sort_values(ascending=False)
        )

        area_comparison = [
            {
                "area_type": area,
                "average_price_lakhs": round(float(price), 2)
            }
            for area, price in area_data.items()
        ]

        return jsonify({
            "summary": summary,
            "locations": locations,
            "bhk_comparison": bhk_comparison,
            "area_comparison": area_comparison
        })

    except Exception:
        return jsonify({
            "error": "Unable to calculate market analytics."
        }), 500
    
@api.route("/performance")
def performance():
    """Return saved machine learning model evaluation metrics."""
    try:
        metrics = artifacts.get_metrics()

        if not metrics or not metrics.get("models"):
            return jsonify({
                "error": "Model performance metrics are unavailable."
            }), 503

        return jsonify({
            "models": metrics["models"],
            "best_model": metrics.get("best_model")
        })

    except Exception:
        return jsonify({
            "error": "Unable to load model performance metrics."
        }), 500
