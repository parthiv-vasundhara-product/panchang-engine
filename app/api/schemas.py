from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class RunRequest(BaseModel):
    city: str = Field(min_length=1, max_length=80)
    profile: str = Field(min_length=1, max_length=40)
    startDate: date
    endDate: date
