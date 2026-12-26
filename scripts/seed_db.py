"""CLI script to idempotently seed PostgreSQL from data/raw/twiggy_genie_v1/."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.database import get_session_factory  # noqa: E402
from app.services.dataset_importer import import_from_directory  # noqa: E402


def main() -> int:
    settings = get_settings()
    session_factory = get_session_factory()
    session = session_factory()
    try:
        stats = import_from_directory(session, settings.raw_dataset_dir)
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    print(json.dumps(stats.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
