
"""Application page routes for ESTATIQ."""

from flask import Blueprint, render_template

from src import artifacts

pages = Blueprint("pages", __name__)

NAV_ITEMS = [
    {"endpoint": "pages.overview", "label": "Market Overview", "icon": "grid"},
    {"endpoint": "pages.predict", "label": "Property Price Prediction", "icon": "predict"},
    {"endpoint": "pages.compare", "label": "Property Comparison", "icon": "compare"},
    {"endpoint": "pages.analytics", "label": "Market Analytics", "icon": "analytics"},
    {"endpoint": "pages.performance", "label": "Model Performance", "icon": "gauge"},
    {"endpoint": "pages.history", "label": "Prediction History", "icon": "history"},
    {"endpoint": "pages.about", "label": "About ESTATIQ", "icon": "info"},
]


@pages.route("/")
def overview():
    metadata, metrics = artifacts.get_metadata(), artifacts.get_metrics()
    return render_template(
        "overview.html",
        active="pages.overview",
        dataset=(metadata or {}).get("dataset"),
        summary=artifacts.model_summary(),
        metrics=metrics
    )


@pages.route("/predict")
def predict():
    metadata = artifacts.get_metadata() or {}

    return render_template(
        "predict.html",
        active="pages.predict",
        metadata=metadata
    )


@pages.route("/compare")
def compare():
    return render_template("compare.html", active="pages.compare")


@pages.route("/analytics")
def analytics():
    return render_template("analytics.html", active="pages.analytics")


@pages.route("/performance")
def performance():
    return render_template("performance.html", active="pages.performance")


@pages.route("/history")
def history():
    return render_template("history.html", active="pages.history")


@pages.route("/about")
def about():
    return render_template("about.html", active="pages.about")
