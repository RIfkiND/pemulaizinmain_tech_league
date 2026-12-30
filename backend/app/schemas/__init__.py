"""Shared Pydantic v2 schemas for PERLICA backend."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ApiResponse[T](BaseModel):
    success: bool = True
    data: T
    meta: dict[str, Any] = Field(default_factory=dict)


__all__ = ["ApiResponse"]
