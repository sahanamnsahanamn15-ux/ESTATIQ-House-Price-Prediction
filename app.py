"""ESTATIQ – Flask application factory.

Run:  flask --app app run --debug      (or press F5 in VS Code)
"""
from __future__ import annotations

import logging

from flask import Flask, jsonify, render_template, request

from routes.api import api
from routes.pages import NAV_ITEMS, pages
from src import artifacts
from src.formatting import format_int, format_lakhs

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("estatiq")


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["JSON_SORT_KEYS"] = False

    app.register_blueprint(pages)
    app.register_blueprint(api)

    app.jinja_env.filters["lakhs"] = format_lakhs
    app.jinja_env.filters["intfmt"] = format_int

    @app.context_processor
    def inject_globals():
        return {"nav_items": NAV_ITEMS, "model_info": artifacts.model_summary(),
                "artifacts_ready": artifacts.artifacts_ready()}

    def _wants_json() -> bool:
        return request.path.startswith("/api/")

    @app.errorhandler(404)
    def not_found(_e):
        if _wants_json():
            return jsonify({"error": "Not found"}), 404
        return render_template("error.html", code=404, title="Page not found",
                               message="The page you are looking for does not exist."), 404

    @app.errorhandler(500)
    def server_error(e):
        log.exception("Unhandled error: %s", e)
        if _wants_json():
            return jsonify({"error": "Something went wrong on our side. Please try again."}), 500
        return render_template("error.html", code=500, title="Something went wrong",
                               message="An unexpected error occurred. Please try again."), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
