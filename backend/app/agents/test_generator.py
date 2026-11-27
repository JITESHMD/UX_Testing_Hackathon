"""Test generator agent: builds reviewable test cases from the scan."""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

from app.agents.base import BaseAgent, RunReporter
from app.core.exceptions import LLMError
from app.schemas.scan import AppDocument, ScannedPage, ScanResult, UIElement
from app.services.site_login import find_login_form
from app.schemas.testcase import Assertion, AssertionKind, ScriptStep, TestCase
from app.services.form_filler import main_submit
from app.services.llm import LLMClient
from app.services.url_guard import UrlGuard, path_of

DEFAULT_SUCCESS = r"order (is )?(confirmed|placed|complete)|thank you for your order|successfully"


class _Draft(BaseModel):
    title: str
    type: str = "journey"
    priority: str = "medium"
    start_url: str
    objective: str
    steps: list[str] = Field(default_factory=list)
    assertions: list[Assertion] = Field(default_factory=list)
    requires_login: bool = True


class _DraftList(BaseModel):
    test_cases: list[_Draft]


def success_assertion(success_text: str) -> Assertion:
    if success_text.startswith("/"):
        return Assertion(kind=AssertionKind.URL_CONTAINS, value=success_text)
    return Assertion(kind=AssertionKind.TEXT_VISIBLE, value=re.escape(success_text) if success_text else DEFAULT_SUCCESS)


class TestGeneratorAgent(BaseAgent):
    __test__ = False
    name = "test_generator"

    def __init__(self, reporter: RunReporter, llm: LLMClient, guard: UrlGuard) -> None:
        super().__init__(reporter)
        self._llm = llm
        self._guard = guard

    async def run(self, run_id: str, scan: ScanResult, document: AppDocument, *,
                  goal: str, success_text: str, limit: int, has_login: bool = False) -> list[TestCase]:
        self.report(run_id, "Preparing test cases")
        cases: list[TestCase] = []
        if self._llm.available:
            try:
                cases = await self._from_llm(scan, document, goal, success_text, limit)
            except LLMError as exc:
                # Safe to continue: nothing runs until a person has reviewed and approved the cases.
                self.report(run_id, f"The AI model could not write test cases ({exc.message}). These test cases "
                                    "were created by fixed rules instead. Check them carefully before approving.",
                            "warning")
        if not cases:
            cases = self._from_rules(scan, goal, success_text, has_login)
        cases = cases[:limit]
        for index, case in enumerate(cases, 1):
            case.id = f"TC-{index:03d}"
            case.approved = False
        self.report(run_id, f"Generated {len(cases)} test case(s). Waiting for your approval.")
        return cases

    # ---- AI -------------------------------------------------------------
    async def _from_llm(self, scan: ScanResult, document: AppDocument, goal: str,
                        success_text: str, limit: int) -> list[TestCase]:
        pages = "\n".join(
            f"URL {p.url}\n  headings: {p.state.headings[:6]}\n  text: {p.state.text[:400]}\n  controls: "
            + ", ".join(f"{e.role} '{e.label}'" for e in p.state.elements[:40]) for p in scan.pages)
        user = (f"User goal: {goal or 'not given - infer the most important user journeys'}\n"
                f"Proof of success: {success_text or 'not given'}\n\n{document.overview}\n\n{pages}\n\n"
                f"Write at most {limit} UX test cases. Put the main journey first. Types: journey, navigation, "
                "form_validation, content. Every test needs 1-3 assertions that CODE can verify: url_contains, "
                "text_visible / text_absent (value is a case-insensitive regex), element_visible (control name), "
                "error_shown. Only assert things you can justify from the scan. For text on pages you have not "
                "seen (such as a confirmation page) use a tolerant regex. start_url must be a scanned URL.")
        if scan.login.success:
            user += (f" The site needs sign-in. The signed-in start page is {scan.home_url}. Set requires_login true "
                     "for tests that start after sign-in (the agent signs in first), and false for tests of the "
                     "sign-in screen itself, which may use {{username}} and {{password}}.")
        drafts = await self._llm.complete_json(
            system="You are a senior UX test designer.", user=user, schema=_DraftList)
        cases = []
        for draft in drafts.test_cases:
            start = draft.start_url if self._guard.same_origin(draft.start_url, scan.base_url) else scan.base_url
            case_type = draft.type if draft.type in {"journey", "navigation", "form_validation", "content"} else "journey"
            cases.append(TestCase(
                id="TC-000", title=draft.title[:200], type=case_type,
                priority=draft.priority if draft.priority in {"high", "medium", "low"} else "medium",
                start_url=start, objective=draft.objective[:800], steps=draft.steps[:30],
                assertions=draft.assertions[:8], requires_login=draft.requires_login))
        if success_text:  # the user's proof of success always overrides the model's guess
            for case in [c for c in cases if c.type == "journey"][:1]:
                case.assertions = [success_assertion(success_text)]
        return cases

    # ---- rules (no AI) ---------------------------------------------------
    def _from_rules(self, scan: ScanResult, goal: str, success_text: str, has_login: bool) -> list[TestCase]:
        home = next((p for p in scan.pages if p.id == scan.home_page_id), scan.pages[0])
        login = next((p for p in scan.pages if find_login_form(p.state)), None)
        signed_in = has_login and scan.login.success
        cases: list[TestCase] = []

        def case(**values) -> None:
            cases.append(TestCase(id="TC-000", **values))

        can_buy = any(re.search(r"add to (cart|bag|basket)", p.state.text, re.I) for p in scan.pages)
        journey_goal = goal or ("Buy a product and complete the checkout" if can_buy else "")
        if journey_goal:
            case(title=f"Journey: {journey_goal}"[:200], type="journey", priority="high",
                 start_url=home.url if signed_in else scan.base_url, objective=journey_goal,
                 requires_login=signed_in,
                 steps=["Start on the home screen", "Find what is needed for the goal", "Fill in the forms",
                        "Finish and confirm the result"],
                 assertions=[success_assertion(success_text)])

        if login is not None:
            if signed_in:
                case(title="Sign in with a valid account", type="journey", priority="high", start_url=scan.base_url,
                     objective="Sign in to the account using the username and password", requires_login=False,
                     steps=["Enter the username", "Enter the password", "Select the sign-in button"],
                     assertions=[Assertion(kind=AssertionKind.URL_CONTAINS, value=path_of(home.url))])
            submit = find_login_form(login.state)[2]
            case(title="Sign in with empty fields shows an error", type="form_validation", start_url=scan.base_url,
                 objective="Signing in without a username and password shows an error", requires_login=False,
                 steps=["Open the sign-in screen", "Select the sign-in button without typing"],
                 script=[ScriptStep(action="submit_empty", target=submit.label)],
                 assertions=[Assertion(kind=AssertionKind.ERROR_SHOWN)])

        # Navigation tests come from navigation the crawler actually performed.
        by_id = {p.id: p for p in scan.pages}
        added: set[str] = set()
        for item in scan.interactions:
            target: ScannedPage | None = by_id.get(item.target_page_id)
            if (len(added) >= 3 or item.page_id != home.id or item.status != "navigates" or target is None
                    or target.parent_id != home.id or target.reached_by != item.control):
                continue
            path = path_of(target.url).split("?")[0]
            direct = any(e.label == item.control for e in home.state.elements)  # not hidden inside a menu
            if path in added or path == path_of(home.url) or not direct:
                continue
            added.add(path)
            case(title=f"Navigation: '{item.control[:80]}' opens {target.title}"[:200], type="navigation",
                 start_url=home.url, objective=f"Use '{item.control[:120]}' to open {target.title}",
                 requires_login=signed_in, steps=["Open the home screen", f"Select '{item.control[:150]}'"],
                 script=[ScriptStep(action="click", target=item.control[:200])],
                 assertions=[Assertion(kind=AssertionKind.URL_CONTAINS, value=path)])

        forms = 0
        for page in scan.pages:
            submit = self._validatable_submit(page.state.elements)
            if submit is None or find_login_form(page.state) or forms >= 2:
                continue
            forms += 1
            case(title=f"Form validation: empty form on {page.title}"[:200], type="form_validation",
                 start_url=page.url, objective="Submitting an empty form shows an error message",
                 requires_login=page.requires_login, steps=["Open the screen", "Submit the form without filling it in"],
                 script=[ScriptStep(action="submit_empty", target=submit.label)],
                 assertions=[Assertion(kind=AssertionKind.ERROR_SHOWN)])

        for page in [p for p in scan.pages if p.id != home.id and not find_login_form(p.state)][:2]:
            heading = page.state.screen_title or (page.state.headings[0] if page.state.headings else "")
            if heading:
                case(title=f"Content: {page.title} loads with its heading"[:200], type="content", priority="low",
                     start_url=page.url, objective=f"The screen shows the heading '{heading}'",
                     requires_login=page.requires_login, steps=["Open the screen", "Check the main heading"],
                     assertions=[Assertion(kind=AssertionKind.TEXT_VISIBLE, value=re.escape(heading))])
        return cases

    @staticmethod
    def _validatable_submit(elements: list[UIElement]) -> UIElement | None:
        has_fields = any(e.in_form and e.role == "textbox" and not e.value for e in elements)
        return main_submit(elements) if has_fields else None
