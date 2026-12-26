"""Local development PostgreSQL lifecycle helper using pixeltable-pgserver.

Runs a genuine local PostgreSQL server stored under `postgres_data/` (gitignored)
without requiring administrator privileges or Docker. Updates the local gitignored
`.env` file with `DATABASE_URL` and `TEST_DATABASE_URL` using the `postgresql+psycopg`
SQLAlchemy driver.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pixeltable_pgserver as pgserver
import psycopg

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PGDATA_DIR = PROJECT_ROOT / "postgres_data"
ENV_PATH = PROJECT_ROOT / ".env"


def _to_psycopg_url(raw_uri: str, db_name: str) -> str:
    """Convert a pgserver URI into a SQLAlchemy psycopg v3 URL targeting `db_name`."""
    base = re.sub(r"^postgresql(\+[^:]+)?://", "postgresql+psycopg://", raw_uri)
    return re.sub(r"/[^/?]+(\?.*)?$", rf"/{db_name}\1", base)


def _to_libpq_url(raw_uri: str, db_name: str) -> str:
    base = re.sub(r"^postgresql\+[^:]+://", "postgresql://", raw_uri)
    return re.sub(r"/[^/?]+(\?.*)?$", rf"/{db_name}\1", base)


def _update_env(db_url: str, test_db_url: str) -> None:
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text(encoding="utf-8").splitlines()
    else:
        lines = []

    updated_keys: set[str] = set()
    new_lines: list[str] = []
    for line in lines:
        if line.startswith("DATABASE_URL="):
            new_lines.append(f"DATABASE_URL={db_url}")
            updated_keys.add("DATABASE_URL")
        elif line.startswith("TEST_DATABASE_URL="):
            new_lines.append(f"TEST_DATABASE_URL={test_db_url}")
            updated_keys.add("TEST_DATABASE_URL")
        else:
            new_lines.append(line)

    if "DATABASE_URL" not in updated_keys:
        new_lines.append(f"DATABASE_URL={db_url}")
    if "TEST_DATABASE_URL" not in updated_keys:
        new_lines.append(f"TEST_DATABASE_URL={test_db_url}")

    ENV_PATH.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def _ensure_databases(base_uri: str) -> str:
    admin_uri = _to_libpq_url(base_uri, "postgres")
    with psycopg.connect(admin_uri, autocommit=True) as conn:
        version = conn.execute("SELECT version()").fetchone()[0]
        for db_name in ("twiggy_genie", "twiggy_genie_test"):
            exists = conn.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", (db_name,)
            ).fetchone()
            if not exists:
                conn.execute(f'CREATE DATABASE "{db_name}"')
    return version


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage local PostgreSQL server.")
    parser.add_argument("action", choices=["start", "serve", "stop", "status"])
    args = parser.parse_args()

    PGDATA_DIR.mkdir(parents=True, exist_ok=True)
    if args.action in ("start", "serve"):
        server = pgserver.get_server(PGDATA_DIR, cleanup_mode=None, start=True)
        raw_uri = server.get_uri()
        version = _ensure_databases(raw_uri)
        db_url = _to_psycopg_url(raw_uri, "twiggy_genie")
        test_db_url = _to_psycopg_url(raw_uri, "twiggy_genie_test")
        _update_env(db_url, test_db_url)
        print(f"PostgreSQL started (TARGET_POSTGRES_VERSION={pgserver.TARGET_POSTGRES_VERSION})", flush=True)
        print(f"Version: {version}", flush=True)
        print("Data dir: postgres_data/", flush=True)
        print("Updated local gitignored .env with DATABASE_URL and TEST_DATABASE_URL", flush=True)
        print("Databases ensured: twiggy_genie, twiggy_genie_test", flush=True)
        if args.action == "serve":
            import signal
            import time

            stop = False

            def _handle(_signum: int, _frame: object) -> None:
                nonlocal stop
                stop = True

            signal.signal(signal.SIGINT, _handle)
            signal.signal(signal.SIGTERM, _handle)
            print("PostgreSQL server ready (serving until terminated)...", flush=True)
            try:
                while not stop:
                    time.sleep(1.0)
            finally:
                server.cleanup()
                print("PostgreSQL server stopped.", flush=True)
    elif args.action == "stop":
        server = pgserver.get_server(PGDATA_DIR, cleanup_mode=None, start=False)
        server.cleanup()
        print("PostgreSQL stopped.")
    elif args.action == "status":
        server = pgserver.get_server(PGDATA_DIR, cleanup_mode=None, start=False)
        raw_uri = server.get_uri()
        print(f"Status: available={bool(raw_uri)} (pgserver target v{pgserver.TARGET_POSTGRES_VERSION})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
