import os
from app import create_app
from app.config import DEFAULT_DB_PATH
from data.seed import seed_database

db_path = os.environ.get("SMARTCART_DB_PATH", str(DEFAULT_DB_PATH))
seed_database(db_path)
app = create_app({"DATABASE_PATH": db_path})
