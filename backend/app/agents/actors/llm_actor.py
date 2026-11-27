from __future__ import annotations

from app.agents.actors.base import ActorContext, PersonaActor
from app.schemas.execution import Decision
from app.schemas.scan import UIElement
from app.services.llm import LLMClient


class LLMActor(PersonaActor):
    engine = "ai"

    def __init__(self, persona, case, test_data, llm: LLMClient) -> None:
        super().__init__(persona, case, test_data)
        self._llm = llm

    def _describe(self, element: UIElement) -> str:
        # Perception is limited in code: some personas do not understand icon-only controls.
        if element.icon_only and not self.persona.understands_icon_only:
            name = "an icon with no words (you are unsure what it does)"
        else:
            name = element.label
        notes = [n for n, on in (("disabled", element.disabled), ("below the fold", not element.in_viewport),
                                 ("covered by something", element.obscured), ("no label", not element.labelled),
                                 ("inside the pop-up", element.in_dialog), ("checked", element.checked)) if on]
        extra = f" value='{element.value}'" if element.value else ""
        extra += f" options={element.options}" if element.options else ""
        return f"[{element.uid}] {element.role} '{name}'{extra}" + (f" ({', '.join(notes)})" if notes else "")

    async def decide(self, context: ActorContext) -> Decision:
        p, state = self.persona, context.state
        system = (
            f"You role-play this user testing a website. Stay strictly in character.\n"
            f"{p.name}. {p.goal_style} Traits: {', '.join(p.traits)}. Input: {p.input_mode}. Zoom: {p.zoom}x. "
            f"Your UX focus is {p.focus}. Watch for: {', '.join(p.detects)}. "
            f"You give up after about {p.patience} failed attempts at the same thing.\n"
            "Report honestly what THIS person notices and misunderstands, with confusion from 1 (clear) to 5 (lost). "
            "Choose exactly one action using only a listed element uid. Actions: click, fill, select, press "
            "(value is a key such as Escape), scroll, back, wait, done (the goal is reached), abandon. "
            "For fill and select, type placeholders such as {{email}} for test data. "
            "Use click for radio buttons and checkboxes; select works only on drop-down lists (combobox). "
            "Record problems in friction with type one of: jargon, unclear_error, hidden_feature, "
            "unrecognised_icon, missing_label, blocking_dialog, confusing_layout, confusing_navigation, "
            "unclear_button_name, missing_help, unnecessary_step; target is the element or word."
        )
        user = (
            f"Task: {self.case.objective}\nSuggested steps: {self.case.steps}\n"
            f"Available test data placeholders: {', '.join('{{' + k + '}}' for k in self.test_data)}\n"
            f"Your history: {context.history[-8:]}\nResult of your last action: {context.last_result}\n\n"
            f"Page: {state.title} ({state.url})\nPop-up open: {state.dialog_open}\n"
            f"Error messages on screen: {state.alerts}\nVisible text: {state.text[:1500]}\n\n"
            "Elements:\n" + "\n".join(self._describe(e) for e in state.elements[:90])
        )
        decision = await self._llm.complete_json(system=system, user=user, schema=Decision, image=context.screenshot)
        decision.stuck = False  # internal flag: only the rule-based actor may set it
        return decision
