"""Rule-based persona used when no AI model is configured.

This is NOT AI. It drives the real browser with simple goal-seeking rules, and the
persona's configured behaviour (patience, icon understanding, collapsed sections,
retry strategy) changes what it does. Results are labelled "simulated".
"""

from __future__ import annotations

import re

from app.agents.actors.base import ActorContext, PersonaActor
from app.schemas.execution import AgentAction, Decision, FrictionNote
from app.schemas.scan import UIElement
from app.services.form_filler import NOT_A_SUBMIT, field_key, main_submit

VAGUE_ERROR = re.compile(r"^(invalid( input| value)?|error|something went wrong|failed|incorrect)[.!]?$", re.I)
CLOSE_CONTROL = re.compile(r"close|dismiss|no,? thanks|not now|got it|^[×✕✖x]$", re.I)
NEVER_CLICK = re.compile(r"remove|delete|log ?out|sign ?out|continue shopping|empty cart|cancel|back\b|help|size guide", re.I)
PROMO = re.compile(r"promo|coupon|discount|voucher|offer", re.I)
CART = re.compile(r"cart|basket|\bbag\b|🛒", re.I)
STOPWORDS = {"complete", "payment", "using", "code", "with", "pair", "promo", "order", "product", "form", "page"}


def screen_of(state) -> str:
    """Multi-step forms keep one URL, so a screen is the URL plus its main heading."""
    return f"{state.url}#{state.headings[0] if state.headings else ''}"


class SimulatedActor(PersonaActor):
    engine = "simulated"

    def __init__(self, persona, case, test_data) -> None:
        super().__init__(persona, case, test_data)
        self._script = list(case.script)
        self._clicks: dict[tuple[str, str], int] = {}
        self._filled: set[tuple[str, str]] = set()
        self._noticed: set[str] = set()
        self._queue: list[tuple[AgentAction, str]] = []
        self._added_to_cart = False
        self._tried_variation = False
        self._escape_tried = False

    @property
    def script_finished(self) -> bool:
        return bool(self.case.script) and not self._script

    async def decide(self, context: ActorContext) -> Decision:
        if self.case.type != "journey" and not self.case.script:
            return Decision(observation="This check only looks at the page.", action=AgentAction(type="done"))
        state = context.state
        notes: list[FrictionNote] = []
        confusion = self._jargon(state, notes)

        decision = (self._handle_dialog(context)
                    or (self._follow_script(context) if self.case.script else None)
                    or self._recover_from_error(context)
                    or self._queued(context)
                    or self._look_for_promo(context)
                    or self._fill_next_field(context)
                    or self._choose_click(context))
        if decision is None:
            decision = Decision(observation="I can't work out what to do next on this page.", confusion=4,
                                action=AgentAction(type="abandon"), would_abandon=True, stuck=True)
        decision.confusion = max(decision.confusion, confusion)
        decision.friction = notes + decision.friction
        return decision

    # ---- behaviours -----------------------------------------------------
    def _jargon(self, state, notes) -> int:
        confusion = 1
        for term in self.persona.jargon:
            if re.search(rf"\b{re.escape(term)}\b", state.text, re.I) and term not in self._noticed:
                self._noticed.add(term)
                notes.append(FrictionNote(type="jargon", target=term,
                                          detail=f"The word '{term}' is unfamiliar to this persona."))
                confusion = 3
        return confusion

    def _handle_dialog(self, context: ActorContext) -> Decision | None:
        if not context.state.dialog_open:
            return None
        inside = [e for e in context.state.elements if e.in_dialog and not e.disabled]
        note = FrictionNote(type="blocking_dialog", target="pop-up", detail="A pop-up blocks the page.")
        if self.persona.input_mode in {"keyboard", "mixed"} and not self._escape_tried:
            self._escape_tried = True
            return Decision(observation="A pop-up appeared. I'll press Escape to close it.", confusion=3,
                            action=AgentAction(type="press", value="Escape"), friction=[note])
        close = next((e for e in inside if CLOSE_CONTROL.search(e.name.strip())), None)
        if close is None:
            return Decision(observation="A pop-up is in the way and I see no way to close it.", confusion=5,
                            action=AgentAction(type="abandon"), would_abandon=True, friction=[note])
        return self._click(context, close, "A pop-up is in the way. I'll try to close it.", [note], confusion=3)

    def _follow_script(self, context: ActorContext) -> Decision | None:
        if not self._script:
            return Decision(observation="I have done the steps for this check.", action=AgentAction(type="done"))
        step = self._script[0]
        elements = context.state.elements
        if step.action == "submit_empty":
            target = next((e for e in elements if e.is_submit and e.label == step.target
                           and not NOT_A_SUBMIT.search(e.label)), None) or main_submit(elements)
        else:
            wanted = step.target.lower()
            target = next((e for e in elements if e.label.lower() == wanted), None) \
                or next((e for e in elements if wanted in e.label.lower()), None)
        if target is None:
            return None
        decision = self._click(context, target, f"I'll use '{target.label}'.", [])
        if decision.action.type == "click":
            self._script.pop(0)  # only a real click completes the step; after a pause it is tried again
        return decision

    def _recover_from_error(self, context: ActorContext) -> Decision | None:
        if context.last_result != "error_shown" or not context.state.alerts:
            return None
        message = context.state.alerts[0]
        vague = bool(VAGUE_ERROR.match(message.strip()))
        notes = [FrictionNote(type="unclear_error", target=message[:80],
                              detail=f"The message '{message[:80]}' does not say what to fix.")] if vague else []
        submit_key = next((label for (path, label), _ in reversed(list(self._clicks.items()))
                           if path == screen_of(context.state)), None)
        submit = next((e for e in context.state.elements if e.label == submit_key), None)
        card = next((e for e in context.state.elements
                     if self._field_key(e) == "card_number" and " " in e.value), None)
        explains = bool(re.search(r"digit|space|number", message, re.I)) and not vague
        guess = vague and self.persona.tries_variations and not self._tried_variation

        if card and (explains or guess):
            self._tried_variation = True
            if submit:
                self._queue.append((AgentAction(type="click", uid=submit.uid), "I'll try submitting again."))
            thought = (f"'{message}' tells me what to change." if explains
                       else f"'{message}' doesn't help. I'll try typing the number without spaces.")
            return Decision(observation=thought, confusion=2 if explains else 4,
                            action=AgentAction(type="fill", uid=card.uid, value=card.value.replace(" ", "")),
                            friction=notes)
        if any(self._needs_value(context.state, e) for e in context.state.elements):
            return None  # an empty field explains the error; fill it first
        if submit:
            return self._click(context, submit, f"It says '{message}'. I don't know what is wrong, so I'll try again.",
                               notes, confusion=5 if vague else 3)
        return Decision(observation=f"It says '{message}' and I don't know how to continue.", confusion=5,
                        action=AgentAction(type="abandon"), would_abandon=True, friction=notes)

    def _queued(self, context: ActorContext) -> Decision | None:
        while self._queue:
            action, thought = self._queue.pop(0)
            if any(e.uid == action.uid for e in context.state.elements):
                return Decision(observation=thought, confusion=2, action=action)
        return None

    def _look_for_promo(self, context: ActorContext) -> Decision | None:
        wants_code = "promo_code" in self.user_data or PROMO.search(self.case.objective)
        state = context.state
        if not wants_code or f"promo:{state.url}" in self._noticed:
            return None
        if any(self._field_key(e) == "promo_code" for e in state.elements):
            return None
        toggle = next((e for e in state.elements if e.toggles_section and PROMO.search(e.label)), None)
        hidden = toggle is not None or any(PROMO.search(text) for text in state.collapsed_sections)
        if not hidden:
            return None
        self._noticed.add(f"promo:{state.url}")
        note = FrictionNote(type="hidden_feature", target="promo code field",
                            detail="The promo code field is hidden inside a collapsed section.")
        if toggle and self.persona.notices_collapsed:
            return self._click(context, toggle, "I can't see a promo box. Maybe it's behind this section.",
                               [note], confusion=3)
        return Decision(observation="I have a promo code but I can't find anywhere to enter it.", confusion=4,
                        action=AgentAction(type="wait"), friction=[note])

    def _field_key(self, element: UIElement) -> str | None:
        return field_key(element)

    def _needs_value(self, state, element: UIElement) -> bool:
        if element.disabled or (state.url, element.uid) in self._filled:
            return False
        if element.tag == "select":
            return bool(element.options) and element.required and not element.value
        if element.type == "checkbox":
            return element.required and not element.checked
        if element.type == "radio":
            group = [e for e in state.elements if e.type == "radio" and e.input_name == element.input_name]
            return not any(e.checked for e in group)
        if element.tag not in {"input", "textarea"} or element.value or element.type in {"submit", "button", "search"}:
            return False
        key = self._field_key(element)
        return bool(key and self.test_data.get(key)) or element.required

    def _fill_next_field(self, context: ActorContext) -> Decision | None:
        state = context.state
        element = next((e for e in state.elements if self._needs_value(state, e)), None)
        if element is None:
            return None
        self._filled.add((state.url, element.uid))
        notes, confusion = [], 1
        if not element.labelled:
            confusion = 3
            notes.append(FrictionNote(type="missing_label", target=element.label,
                                      detail="The field has no visible, connected label."))
        thought = f"I'll fill in '{element.label}'."
        if element.type in {"checkbox", "radio"}:
            action = AgentAction(type="click", uid=element.uid)
        elif element.tag == "select":
            action = AgentAction(type="select", uid=element.uid, value=element.options[0])
        else:
            value = self.test_data.get(self._field_key(element) or "", "test")
            action = AgentAction(type="fill", uid=element.uid, value=value)
        return Decision(observation=thought, confusion=confusion, action=action, friction=notes)

    # ---- clicking -------------------------------------------------------
    def _score(self, element: UIElement, screen: str) -> int:
        label = element.label.lower()
        described = f"{label} {element.href.rsplit('/', 1)[-1].lower()}"
        if element.disabled or element.role not in {"button", "link"} or NEVER_CLICK.search(label):
            return 0
        goal = self.case.objective.lower()
        score = 0
        if re.search(r"place (the |my )?order|pay now|\bpay\b|complete (order|purchase)|confirm|buy now|^finish$", label):
            score = 100
        elif "checkout" in described and "add" not in label:
            score = 90
        elif re.search(r"\bcontinue\b|\bnext\b|proceed|review order", label):
            score = 80
        elif re.search(r"add to (cart|bag|basket)", label):
            score = 0 if self._added_to_cart else 70
        elif CART.search(described):
            score = 65 if self._added_to_cart else 0
        elif re.search(r"sign ?up|register|create account|subscribe|send|submit", label):
            score = 60 if re.search(r"sign|regist|account|subscri|contact|message", goal) else 0
        elif element.is_submit:
            score = 55
        elif not self._added_to_cart:
            words = {w for w in re.findall(r"[a-z]{4,}", goal)} - STOPWORDS
            if any(w.rstrip("s") in label for w in words):
                score = 50
            elif re.search(r"shop|products|catalog|browse|store", described):
                score = 40
        if score == 0:
            return 0
        return max(score - 30 * self._clicks.get((screen, element.label), 0), 1)

    def _choose_click(self, context: ActorContext) -> Decision | None:
        screen = screen_of(context.state)
        ranked = sorted(((self._score(e, screen), -i, e) for i, e in enumerate(context.state.elements)),
                        key=lambda item: item[:2], reverse=True)
        if not ranked or ranked[0][0] <= 0:
            return None
        element = ranked[0][2]
        return self._click(context, element, f"'{element.label}' looks like the next step.", [])

    def _click(self, context: ActorContext, element: UIElement, thought: str,
               notes: list[FrictionNote], confusion: int = 1) -> Decision:
        icon_key = f"icon:{element.href or element.uid}"
        if element.icon_only and not self.persona.understands_icon_only and icon_key not in self._noticed:
            self._noticed.add(icon_key)
            what = "cart" if CART.search(f"{element.label} {element.href}") else element.label
            notes = notes + [FrictionNote(type="unrecognised_icon", target=f"{what} icon button",
                                          detail="A button shows only an icon, with no words.")]
            return Decision(observation="There is a small picture button with no words. I'm not sure what it does.",
                            confusion=4, action=AgentAction(type="wait"), friction=notes)
        key = (screen_of(context.state), element.label)
        self._clicks[key] = self._clicks.pop(key, 0) + 1  # re-insert: newest click is last
        if re.search(r"add to (cart|bag|basket)", element.label, re.I):
            self._added_to_cart = True
        if not element.in_viewport:
            thought += " I had to scroll to find it."
            confusion = max(confusion, 2)
        return Decision(observation=thought, confusion=confusion,
                        action=AgentAction(type="click", uid=element.uid), friction=notes)
