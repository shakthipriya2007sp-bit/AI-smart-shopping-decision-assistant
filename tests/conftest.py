"""Shared pytest fixtures using an isolated temporary SQLite database."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from data.seed import seed_database


@pytest.fixture()
def temp_db_path(tmp_path):
    db_file = tmp_path / "test_shopping.db"
    seed_database(db_file)
    return db_file


@pytest.fixture()
def app(temp_db_path):
    application = create_app(
        {
            "TESTING": True,
            "DEBUG": False,
            "DATABASE_PATH": str(temp_db_path),
        }
    )
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()
