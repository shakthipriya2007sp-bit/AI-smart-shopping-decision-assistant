"""Flask application factory for the AI Smart Shopping Decision Assistant."""

from __future__ import annotations

import logging
import mimetypes
from typing import Any

from flask import Flask, jsonify, request

# Ensure strict, standard MIME types regardless of OS registry settings.
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("application/javascript", ".js")

from app.config import Config
from app.database import close_db, init_db
from app.routes import bp as main_bp
from app.validation import ValidationError

logger = logging.getLogger(__name__)


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Create and configure a Flask application instance."""
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    # Ensure DB schema exists (and keep teardown clean).
    init_db(app)
    app.teardown_appcontext(close_db)

    # Register routes blueprint.
    app.register_blueprint(main_bp)

    # Security headers (NFR-10 / defense-in-depth hardening).
    @app.after_request
    def set_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' https: http: data:; "
            "connect-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'",
        )
        return response

    # Structured error handlers (SRS §7.5) — no stack traces leaked to users.
    @app.errorhandler(ValidationError)
    def handle_validation_error(err: ValidationError):
        return (
            jsonify(
                {
                    "error": {
                        "code": err.code,
                        "message": err.message,
                        "field": err.field,
                    }
                }
            ),
            err.status,
        )

    @app.errorhandler(404)
    def handle_not_found(_err):
        if request.path.startswith("/api/"):
            return (
                jsonify(
                    {
                        "error": {
                            "code": "not_found",
                            "message": "The requested resource was not found.",
                            "field": None,
                        }
                    }
                ),
                404,
            )
        return "Page not found.", 404

    @app.errorhandler(413)
    def handle_too_large(_err):
        return (
            jsonify(
                {
                    "error": {
                        "code": "too_large",
                        "message": "The request body is too large. Please send a smaller request.",
                        "field": None,
                    }
                }
            ),
            413,
        )

    @app.errorhandler(405)
    def handle_method_not_allowed(_err):
        return (
            jsonify(
                {
                    "error": {
                        "code": "invalid_input",
                        "message": "This HTTP method is not allowed for this endpoint.",
                        "field": None,
                    }
                }
            ),
            405,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        logger.exception("Unhandled error during request %s %s: %s", request.method, request.path, err)
        if request.path.startswith("/api/"):
            return (
                jsonify(
                    {
                        "error": {
                            "code": "server_error",
                            "message": "Something went wrong on the server. Please try again.",
                            "field": None,
                        }
                    }
                ),
                500,
            )
        return "An unexpected server error occurred. Please try again.", 500

    return app
