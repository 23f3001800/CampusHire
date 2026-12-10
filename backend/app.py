import os

from flask import Flask, abort, send_from_directory
from flask_cors import CORS
from flask_security import SQLAlchemyUserDatastore

from config import DevelopmentConfig
from extensions import cache, mail, security
from models import Role, User, db
from resources import api_bp, auth_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object(DevelopmentConfig)

    # ── Extensions ────────────────────────────────────────────────────────────
    db.init_app(app)
    mail.init_app(app)
    cache.init_app(app)

    # ── Celery — must be init'd here so app.extensions["celery"] exists ───────
    from celery_config import celery_init_app
    celery_init_app(app)

    # ── CORS ──────────────────────────────────────────────────────────────────
    CORS(app, resources={
        r"/api/*": {
            "origins":         app.config.get("CORS_ORIGINS", "http://localhost:5173"),
            "methods":         ["GET", "POST", "PUT", "DELETE", "PATCH"],
            "allow_headers":   ["Content-Type", "Authentication-Token"],
            "expose_headers":  ["Authentication-Token"],
        }
    })

    # ── Flask-Security ────────────────────────────────────────────────────────
    datastore = SQLAlchemyUserDatastore(db, User, Role)
    security.init_app(app, datastore)
    app.datastore = datastore

    # ── Blueprints ────────────────────────────────────────────────────────────
    app.register_blueprint(auth_bp)
    app.register_blueprint(api_bp)

    # ── Frontend (single-service deploy) ──────────────────────────────────────
    # When the built Vue app is present, serve it from this same process so
    # one service hosts both the UI and /api. Unknown non-API paths fall back
    # to index.html because Vue Router uses history mode.
    dist = os.getenv("FRONTEND_DIST") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "frontend", "dist")
    if os.path.isfile(os.path.join(dist, "index.html")):
        @app.route("/", defaults={"path": ""})
        @app.route("/<path:path>")
        def spa(path):
            if path == "api" or path.startswith("api/"):
                abort(404)
            if path and os.path.isfile(os.path.join(dist, path)):
                resp = send_from_directory(dist, path)
                if path.startswith("assets/"):  # Vite fingerprints these
                    resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
                return resp
            return send_from_directory(dist, "index.html")

    # ── DB ────────────────────────────────────────────────────────────────────
    with app.app_context():
        db.create_all()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)