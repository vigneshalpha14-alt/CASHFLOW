"""CashFlow – Digital Wallet Transaction Management System (Flask Entry Point)."""

from __future__ import annotations
from flask import Flask, render_template

from config import Config
from database.db import init_app as init_db_app, init_db
from database.seed import seed_demo_data
from routes import get_current_user
from routes.admin import admin_bp
from routes.analytics import analytics_bp
from routes.auth import auth_bp
from routes.ds_lab import ds_lab_bp
from routes.transactions import transactions_bp
from routes.wallet import wallet_bp


def create_app(test_config: dict | None = None) -> Flask:
    """Application factory creating and configuring the CashFlow Flask app."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    # Initialize SQLite schema & seed demonstration data on first run
    init_db_app(app)
    with app.app_context():
        init_db(app.config["DATABASE_PATH"])
        if not app.config.get("TESTING", False):
            seed_demo_data(app.config["DATABASE_PATH"])

    # Register modular blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(wallet_bp)
    app.register_blueprint(transactions_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(ds_lab_bp)

    @app.context_processor
    def inject_globals():
        return {"current_user": get_current_user()}

    @app.errorhandler(404)
    def not_found(error):
        return render_template("404.html"), 404

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
