"""Checks measured on the page, according to what each persona is sensitive to.

They run in code for both AI and rule-based personas, so the evidence does not depend on a model.
"""

from __future__ import annotations

from app.schemas.execution import FrictionNote
from app.schemas.persona import Persona
from app.schemas.scan import PageState, UIElement

FORM_TAGS = {"input", "select", "textarea"}


def measure(persona: Persona, state: PageState, element: UIElement | None) -> list[FrictionNote]:
    notes: list[FrictionNote] = []
    if element is not None:
        if persona.min_font_px and element.font_size and element.font_size < persona.min_font_px \
                and not element.icon_only:
            notes.append(FrictionNote(
                type="small_text", target=element.label,
                detail=f"The text of '{element.label}' is {element.font_size:g}px, below {persona.min_font_px}px."))
        smallest = min(element.width, element.height)
        # Buttons only: links inside text are exempt from the target size rule.
        if persona.min_target_px and element.role == "button" and 0 < smallest < persona.min_target_px:
            notes.append(FrictionNote(
                type="small_target", target=element.label,
                detail=f"'{element.label}' is {element.width}x{element.height}px, below "
                       f"{persona.min_target_px}x{persona.min_target_px}px."))
    if persona.max_form_fields:
        fields = [e for e in state.elements if e.tag in FORM_TAGS and e.type not in {"submit", "button", "radio"}]
        if len(fields) > persona.max_form_fields:
            heading = state.screen_title or (state.headings[0] if state.headings else "form")
            notes.append(FrictionNote(
                type="long_form", target=heading,
                detail=f"The form asks for {len(fields)} inputs on one screen (more than {persona.max_form_fields})."))
    return notes
