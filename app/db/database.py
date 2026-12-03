import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path


class Database:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        try:
            yield connection
        finally:
            connection.close()

    @contextmanager
    def transaction(self):
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                yield connection
                connection.commit()
            except BaseException:
                connection.rollback()
                raise

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            deadline = time.monotonic() + 10
            while True:
                try:
                    connection.execute("PRAGMA journal_mode = WAL")
                    break
                except sqlite3.OperationalError as error:
                    # SQLite may not honor busy_timeout during a journal-mode
                    # change when several processes open a new database.
                    if error.sqlite_errorcode not in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED} or time.monotonic() >= deadline:
                        raise
                    time.sleep(0.05)
        # Keep version checks and SQL in the same write transaction, including
        # concurrent API startups. executescript() would implicitly commit it.
        with self.transaction() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > 2:
                raise RuntimeError("La base de datos requiere una version mas reciente de la API.")
            migrations = ("001_initial.sql", "002_certificate_batches.sql")
            for name in migrations:
                migration = Path(__file__).parent / "migrations" / name
                if int(name[:3]) > version:
                    script = migration.read_text(encoding="utf-8").strip()
                    script = script.removeprefix("BEGIN IMMEDIATE;").removesuffix("COMMIT;")
                    statement = ""
                    for line in script.splitlines(keepends=True):
                        statement += line
                        if sqlite3.complete_statement(statement):
                            connection.execute(statement)
                            statement = ""
                    if statement.strip():
                        raise RuntimeError(f"Migracion SQL incompleta: {name}")

    def check(self):
        with self.connect() as connection:
            connection.execute("SELECT 1 FROM issuance_jobs LIMIT 1").fetchone()
