"""Local entrypoint for running the AI Smart Shopping Decision Assistant.

Debug mode is strictly off by default (NFR-11).
"""

from __future__ import annotations

import os

from app import create_app
from app.config import DEFAULT_DB_PATH
from data.seed import seed_database


def main() -> None:
    db_path = os.environ.get("SMARTCART_DB_PATH", str(DEFAULT_DB_PATH))
    seed_database(db_path)

    app = create_app({"DATABASE_PATH": db_path})
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host=host, port=port, debug=debug)


if __name__ == "__main__":
    main()
