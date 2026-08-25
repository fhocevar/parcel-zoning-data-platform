from contextlib import contextmanager
from pathlib import Path
import psycopg
from app.config import get_settings
@contextmanager
def connect():
    with psycopg.connect(get_settings().database_url) as conn: yield conn
def run_sql_file(path):
    with connect() as conn:
        with conn.cursor() as cur: cur.execute(Path(path).read_text(encoding="utf-8"))
        conn.commit()
