import sys
from pathlib import Path

# Allow running `python backend/app.py` directly without PYTHONPATH=.
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import os
from flask import Flask, jsonify, send_from_directory
from werkzeug.exceptions import HTTPException

from backend.config import Config
from backend.extensions import cors, db, migrate
from backend.routes.analytics import analytics_bp
from backend.routes.auth import auth_bp
from backend.routes.datasets import datasets_bp
from backend.routes.hospital import hospital_bp
from backend.routes.hpc import hpc_bp
from backend.routes.lab_reports import lab_reports_bp
from backend.routes.models_ml import models_bp
from backend.routes.patients import patients_bp
from backend.routes.predictions import predictions_bp
from backend.routes.reports import reports_bp
from backend.routes.uploads import uploads_bp
from backend.services.mongo_service import attach_mongo_sync_listeners, ping_mongo


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    for folder_key in ("UPLOAD_FOLDER", "IMAGE_UPLOAD_FOLDER", "MODEL_STORAGE_DIR", "REPORT_STORAGE_DIR"):
        Path(app.config[folder_key]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    attach_mongo_sync_listeners(db)
    migrate.init_app(app, db, directory=str(Path(app.config["BASE_DIR"]) / "backend" / "migrations"))
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
    )

    # Register API blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(hospital_bp)
    app.register_blueprint(patients_bp)
    app.register_blueprint(lab_reports_bp)
    app.register_blueprint(datasets_bp)
    app.register_blueprint(models_bp)
    app.register_blueprint(predictions_bp)
    app.register_blueprint(hpc_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(uploads_bp)

    @app.route("/api/health", methods=["GET"])
    def health():
        return (
            jsonify(
                {
                    "status": "ok",
                    "service": "GlucoHPC Diabetes Risk Prediction API",
                    "mongodb": ping_mongo(),
                }
            ),
            200,
        )

    @app.errorhandler(413)
    def file_too_large(_err):
        max_mb = int(app.config["MAX_CONTENT_LENGTH"] / (1024 * 1024))
        return jsonify({"error": f"Uploaded file exceeds maximum allowed size ({max_mb} MB)."}), 413

    @app.errorhandler(HTTPException)
    def handle_http_exception(err):
        return jsonify({"error": err.description}), err.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(err):
        app.logger.exception("Unhandled server error")
        return jsonify({"error": "An unexpected internal error occurred."}), 500

    # Serve built frontend bundle when deployed in single-server mode
    dist_dir = Path(app.config["BASE_DIR"]) / "frontend" / "dist"

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def serve_frontend(path):
        if path.startswith("api/"):
            return jsonify({"error": "API endpoint not found."}), 404
        if dist_dir.exists():
            candidate = dist_dir / path
            if path and candidate.is_file():
                return send_from_directory(str(dist_dir), path)
            index_file = dist_dir / "index.html"
            if index_file.exists():
                return send_from_directory(str(dist_dir), "index.html")
        return jsonify(
            {
                "message": "GlucoHPC Flask Backend is running.",
                "api_health": "/api/health",
                "frontend_dev_url": "http://localhost:5173",
            }
        ), 200

    with app.app_context():
        db.create_all()
        if not app.config.get("TESTING"):
            from backend.models import MLModel, User

            if User.query.count() == 0 or MLModel.query.count() == 0:
                from backend.seed import seed_database

                seed_database(train_initial_models=True, existing_app=app)

    return app


app = create_app() if "pytest" not in sys.modules else None

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    try:
        from waitress import serve

        print(f"Serving GlucoHPC production WSGI server on http://127.0.0.1:{port}")
        serve(app, host="0.0.0.0", port=port, threads=8)
    except ImportError:
        app.run(host="0.0.0.0", port=port, debug=False)
