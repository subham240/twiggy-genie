"""Idempotent build-time DB initializer for Vercel deployments.

Runs ONLY when VERCEL=1 and DATABASE_URL/POSTGRES_URL is configured.
Safe and non-destructive:
- Runs `alembic upgrade head`.
- Seeds the raw v1 dataset (120 restaurants, 3,000 dishes) only if `restaurants` has < 120 rows.
Never logs or prints connection strings or credentials.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def main() -> int:
    if os.environ.get("VERCEL") != "1":
        print("[db_init] Not running on Vercel — skipping.")
        return 0

    # Prefer unpooled direct connection for Alembic DDL migrations, falling back to pooled URL
    raw_url = (
        os.environ.get("DATABASE_URL_UNPOOLED")
        or os.environ.get("DATABASE_URL")
        or os.environ.get("POSTGRES_URL_NON_POOLING")
        or os.environ.get("POSTGRES_URL")
        or ""
    ).strip()
    if not raw_url:
        print("[db_init] No DATABASE_URL/POSTGRES_URL configured yet — skipping migration & seed.")
        return 0

    # Ensure migration deps exist in the build shell (Vercel installs requirements.txt separately for functions)
    try:
        import alembic  # noqa: F401
        import psycopg  # noqa: F401
        import pydantic_settings  # noqa: F401
        import sqlalchemy  # noqa: F401
    except ImportError:
        import subprocess

        print("[db_init] Installing migration dependencies into build environment...")
        subprocess.check_call(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "-q",
                "--no-input",
                "sqlalchemy>=2.0.36,<3.0.0",
                "alembic>=1.14.0,<2.0.0",
                "psycopg[binary]>=3.2.3,<4.0.0",
                "pydantic>=2.9.0,<3.0.0",
                "pydantic-settings>=2.6.0,<3.0.0",
                "python-dotenv>=1.0.1,<2.0.0",
                "tzdata>=2024.1",
            ]
        )

    # Ensure both env names carry the normalized psycopg v3 URL
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import text

    from app.core.config import get_settings
    from app.core.database import get_session_factory, normalize_database_url
    from app.services.dataset_importer import import_from_directory

    norm_url = normalize_database_url(raw_url)
    os.environ["DATABASE_URL"] = norm_url

    print("[db_init] Running Alembic upgrade head...")
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(cfg, "head")
    print("[db_init] Migrations complete.")

    settings = get_settings()
    with get_session_factory()() as session:
        existing_restaurants = int(
            session.execute(text("SELECT COUNT(*) FROM restaurants")).scalar_one()
        )
        if existing_restaurants >= 120:
            print(f"[db_init] Dataset already seeded ({existing_restaurants} restaurants) — skipping seed.")
            return 0

        print(f"[db_init] Found {existing_restaurants} restaurants — seeding raw v1 dataset...")
        stats = import_from_directory(session, settings.raw_dataset_dir)
        session.commit()
        print(
            f"[db_init] Seeded restaurants={stats.restaurants_imported}, "
            f"dishes={stats.dishes_imported}, invalid={stats.invalid_records}."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
