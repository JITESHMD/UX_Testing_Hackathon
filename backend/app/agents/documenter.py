"""Documenter agent: turns the crawl into a functionality document.

Every statement about behaviour comes from what the crawler observed. With a model configured,
AI only rewrites the overview and each screen's one-line purpose.
"""

from __future__ import annotations

from collections import Counter

from pydantic import BaseModel, Field

from app.agents.base import BaseAgent, RunReporter
from app.core.exceptions import LLMError
from app.schemas.scan import (AppDocument, ComponentSummary, FunctionItem, Interaction, PageDocument, ScannedPage,
                              ScanResult)
from app.services.llm import LLMClient
from app.services.site_login import find_login_form
from app.services.url_guard import origin_of

FIELD_TAGS = {"input", "select", "textarea"}


class _Purpose(BaseModel):
    page_id: str
    purpose: str


class _Narrative(BaseModel):
    overview: str
    pages: list[_Purpose] = Field(default_factory=list)


class DocumenterAgent(BaseAgent):
    name = "documenter"

    def __init__(self, reporter: RunReporter, llm: LLMClient) -> None:
        super().__init__(reporter)
        self._llm = llm

    async def run(self, run_id: str, scan: ScanResult) -> AppDocument:
        self.report(run_id, "Writing the functionality document")
        document = self.build(scan)
        if self._llm.available:
            await self._add_narrative(run_id, document)
        document.markdown = self.markdown(document)
        self.report(run_id, f"Functionality document ready: {len(document.pages)} screen(s)")
        return document

    def build(self, scan: ScanResult) -> AppDocument:
        titles = {p.id: p.title for p in scan.pages}
        common_keys = self._common_controls(scan)
        pages = [self._page(scan, page, titles, common_keys) for page in scan.pages]

        common: dict[str, Interaction] = {}
        for item in scan.interactions:
            if item.control in common_keys and (item.control not in common or common[item.control].status != "navigates"
                                                and item.status == "navigates"):
                common[item.control] = item
        home_title = scan.pages[0].title if scan.pages else ""
        title = (scan.pages[0].state.title if scan.pages else "") or home_title or origin_of(scan.base_url)
        signed_in = sum(p.requires_login for p in scan.pages)
        access = (f"The website requires sign-in. The crawler signed in and captured {signed_in} screen(s) behind it."
                  if scan.login.success else scan.login.message
                  or "No sign-in form was found; all captured screens are public.")
        document = AppDocument(
            title=title, base_url=scan.base_url, pages=pages, generated_by="rules", access=access,
            scanned_at=scan.scanned_at,
            overview=(f"{len(pages)} screen(s) were captured and {len(scan.interactions)} controls recorded using "
                      f"{scan.actions_used} interactions. {sum(bool(p.forms) for p in pages)} screen(s) accept input."),
            flows=self._flows(scan),
            common_functions=[FunctionItem(control=name, status=item.status,
                                           behaviour=self._describe(item, titles)) for name, item in common.items()],
            limitations=self._limitations(scan))
        return document

    @staticmethod
    def _common_controls(scan: ScanResult) -> set[str]:
        """Controls repeated on most screens (menus, footers) are documented once."""
        signed = [p for p in scan.pages if p.requires_login] or scan.pages
        if len(signed) < 3:
            return set()
        counts: Counter[str] = Counter()
        for page in signed:
            counts.update({i.control for i in scan.interactions if i.page_id == page.id})
        return {control for control, count in counts.items() if count >= max(3, round(len(signed) * 0.7))}

    @staticmethod
    def _describe(item: Interaction, titles: dict[str, str]) -> str:
        if item.status == "navigates" and item.target_page_id and item.behaviour.startswith("Shared"):
            text = f"Opens '{titles.get(item.target_page_id, item.target_page_id)}'"
        else:
            text = item.behaviour
        return text + (f" (one of {item.similar} similar controls was tried)" if item.similar > 1 else "")

    def _page(self, scan: ScanResult, page: ScannedPage, titles: dict[str, str], common: set[str]) -> PageDocument:
        groups: dict[str, list[str]] = {}
        for element in page.state.elements:
            groups.setdefault(element.role, []).append(element.label)
        components = [ComponentSummary(kind=kind, count=len(names), examples=list(dict.fromkeys(names))[:6])
                      for kind, names in sorted(groups.items())]
        fields = [e.label + (" (required)" if e.required else "") + ("" if e.labelled else " (no label)")
                  for e in page.state.elements if e.tag in FIELD_TAGS and e.type not in {"submit", "button"}]
        functions, validations, seen = [], [], set()
        for item in scan.interactions:
            if item.page_id != page.id:
                continue
            if item.status == "message":
                validations.append(f"{item.control}: {item.behaviour}")
            if item.control in common:
                continue
            row = (item.control, self._describe(item, titles))
            if row not in seen:
                seen.add(row)
                functions.append(FunctionItem(control=row[0], behaviour=row[1], status=item.status))
        parent = titles.get(page.parent_id)
        reached = f"From '{parent}' using '{page.reached_by}'" if parent else "Opened directly from the entered URL"
        return PageDocument(
            page_id=page.id, path=page.path, title=page.title, purpose=self._purpose(page, fields, functions),
            headings=page.state.headings, components=components, forms=fields, functions=functions,
            validations=validations, reached_by=reached, requires_login=page.requires_login,
            navigation=list(dict.fromkeys(f.behaviour.split("'")[1] for f in functions
                                          if f.status == "navigates" and "'" in f.behaviour)),
            screenshot=page.screenshot, a11y_count=len(page.a11y))

    @staticmethod
    def _purpose(page: ScannedPage, fields: list[str], functions: list[FunctionItem]) -> str:
        if find_login_form(page.state):
            return "Lets a user sign in with a username and password."
        parts = []
        if inputs := [f for f in fields if f]:
            parts.append(f"collects input ({', '.join(inputs[:4])})")
        if changes := [f.control for f in functions if f.status == "updates"]:
            parts.append(f"offers actions that update the screen ({', '.join(changes[:3])})")
        if moves := [f.control for f in functions if f.status == "navigates"]:
            parts.append(f"leads onward through {', '.join(moves[:3])}")
        return f"The '{page.title}' screen " + ("; ".join(parts) if parts else "presents information") + "."

    @staticmethod
    def _flows(scan: ScanResult) -> list[str]:
        by_id = {p.id: p for p in scan.pages}
        parents = {p.parent_id for p in scan.pages}
        flows = []
        for leaf in (p for p in scan.pages if p.id not in parents):
            chain, node = [], leaf
            while node:
                parent = by_id.get(node.parent_id)
                chain.append(f"{node.title}" if not parent else f"[{node.reached_by}] {node.title}")
                node = parent
            flows.append("  >  ".join(reversed(chain)))
        return flows

    @staticmethod
    def _limitations(scan: ScanResult) -> list[str]:
        notes = [scan.login.message] if scan.login.message and not scan.login.success else []
        skipped: dict[str, set[str]] = {}
        for item in scan.interactions:
            if item.status in {"skipped", "external", "failed"} and not item.behaviour.startswith("Closes"):
                reason = "Links to other websites were not followed" if item.status == "external" else item.behaviour
                skipped.setdefault(reason, set()).add(item.control)
        notes += [f"{reason}: {', '.join(sorted(controls)[:8])}." for reason, controls in skipped.items()]
        notes += scan.skipped + [f"Error while exploring {e}" for e in scan.errors]
        if scan.truncated:
            notes.append("The crawl limit was reached, so the application may have more screens.")
        notes += ["Of several similar controls (for example, one per product), only one was tried.",
                  "Drop-down options are listed but not each selected.",
                  "Input validation was checked only by submitting empty forms.",
                  "Only the account that was provided was used; other user roles may see other screens."]
        return notes

    async def _add_narrative(self, run_id: str, document: AppDocument) -> None:
        outline = "\n".join(
            f"{p.page_id} '{p.title}' {p.path} fields={p.forms[:8]} "
            f"functions={[(f.control, f.behaviour) for f in p.functions[:14]]}" for p in document.pages)
        try:
            narrative = await self._llm.complete_json(
                system="You are a business analyst. Describe the application factually, using only the crawl data.",
                user="Write a short overview of what the application does and one sentence per screen "
                     f"about its purpose.\n\n{outline}",
                schema=_Narrative)
        except LLMError as exc:
            self.report(run_id, f"AI summary unavailable, using the rule-based summary: {exc.message}", "warning")
            return
        purposes = {p.page_id: p.purpose for p in narrative.pages}
        document.overview = narrative.overview
        for page in document.pages:
            page.purpose = purposes.get(page.page_id, page.purpose)
        document.generated_by = self._llm.last_model or "ai"

    @staticmethod
    def markdown(document: AppDocument) -> str:
        lines = [f"# Functionality document: {document.title}", "", f"**URL:** {document.base_url}  ",
                 f"**Captured:** {document.scanned_at}", "", "## Overview", document.overview, "", document.access, "",
                 "## User flows", *[f"- {flow}" for flow in document.flows], ""]
        if document.common_functions:
            lines += ["## Common navigation and controls", *[f"- **{f.control}**: {f.behaviour}"
                                                            for f in document.common_functions], ""]
        for page in document.pages:
            lines += [f"## {page.page_id} · {page.title}", f"`{page.path}` · {page.reached_by}", "", page.purpose, "",
                      f"**Input fields:** {', '.join(page.forms) or 'none'}", ""]
            lines += [f"- **{f.control}**: {f.behaviour}" for f in page.functions]
            lines += [""] + [f"- Validation - {v}" for v in page.validations] + [""]
        lines += ["## Not covered and limitations", *[f"- {note}" for note in document.limitations]]
        return "\n".join(lines)
