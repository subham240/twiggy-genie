"""Safe JSON serialization helpers for Pydantic outputs."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


def to_json_dict(model: BaseModel) -> dict[str, Any]:
    """Serialize a Pydantic model to plain JSON-compatible Python primitives."""
    return model.model_dump(mode="json")
