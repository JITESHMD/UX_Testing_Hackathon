from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Persona(BaseModel):
    id: str
    name: str
    summary: str = ""
    goal_style: str = ""
    traits: list[str] = Field(default_factory=list)
    patience: int = Field(2, ge=1, le=10)
    zoom: float = Field(1.0, ge=0.5, le=4.0)
    input_mode: Literal["mouse", "keyboard", "mixed"] = "mouse"
    focus: str = ""
    detects: list[str] = Field(default_factory=list)
    min_font_px: int = Field(0, ge=0, le=40)
    min_target_px: int = Field(0, ge=0, le=80)
    max_form_fields: int = Field(0, ge=0, le=60)
    slow_response_ms: int = Field(0, ge=0, le=60000)
    max_journey_steps: int = Field(20, ge=3, le=60)
    understands_icon_only: bool = True
    notices_collapsed: bool = True
    tries_variations: bool = False
    reading_wpm: int = Field(180, ge=40, le=600)
    jargon: list[str] = Field(default_factory=list)
