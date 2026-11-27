"""Crawler agent: signs in, then explores the website screen by screen through Playwright MCP.

Unlike a link follower it CLICKS controls, so it works with JavaScript applications.
For every control it records what happened; that record is the basis of the functionality document.
"""

from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, urlsplit

from app.agents.base import BaseAgent, RunReporter
from app.core.exceptions import AppError, BrowserError
from app.schemas.common import utc_now
from app.schemas.scan import Interaction, PageState, ScannedPage, ScanResult, UIElement
from app.services.accessibility import AccessibilityAuditor
from app.services.browser import BrowserSession
from app.services.form_filler import fill_fields, has_empty_fields, main_submit
from app.services.mcp_client import MCPSessionFactory
from app.services.site_login import find_login_form, perform_login
from app.services.storage import ArtifactStore
from app.services.url_guard import UrlGuard, normalize, path_of
from config.settings import Settings

ENDS_SESSION = re.compile(r"log ?out|sign ?out|log off", re.I)
CHANGES_DATA = re.compile(r"delete|deactivate|reset|erase|clear|remove|unsubscribe|close (my )?account", re.I)
TRANSACTION = re.compile(r"\bpay\b|pay now|place (the |my )?order|^finish$|complete (order|purchase|payment)|"
                         r"confirm (order|purchase|payment|booking)|buy now|^purchase$|checkout and pay|transfer funds", re.I)
ADDS_ITEM = re.compile(r"add to (cart|bag|basket)|^add\b", re.I)
SUBMITS = re.compile(r"continue|next|submit|save|check ?out|finish|confirm|send|search|apply", re.I)
BINARY_LINK = re.compile(r"\.(pdf|zip|gz|png|jpe?g|gif|webp|svg|mp4|mp3|exe|dmg|docx?|xlsx?|csv)$", re.I)
CLICKABLE = {"button", "link", "tab", "menuitem"}
MAX_CONTROLS_PER_SCREEN = 30
MAX_MENU_DEPTH = 2  # menus inside menus


def template_path(url: str) -> str:
    """/item.html?id=4 and /item.html?id=7, or /user/12 and /user/31, are the same screen."""
    parts = urlsplit(url)
    path = re.sub(r"/(\d+|[0-9a-f]{8}-[0-9a-f-]{27,})(?=/|$)", "/:id", parts.path.rstrip("/")) or "/"
    keys = sorted(k for k, _ in parse_qsl(parts.query))
    route = re.sub(r"\d+", ":id", parts.fragment.split("?")[0]) if parts.fragment.startswith(("/", "!")) else ""
    return path + ("?" + "&".join(keys) if keys else "") + (f"#{route}" if route else "")


def signature(state: PageState) -> str:
    """Identifies a screen. Multi-step forms keep one URL, so the title counts there."""
    template = template_path(state.url)
    title = "" if ("?" in template or ":id" in template) else (
        state.screen_title or (state.headings[0] if state.headings else ""))
    return f"{template}|{title}|{'dialog' if state.dialog_open else ''}"


def screen_name(state: PageState) -> str:
    if find_login_form(state):
        return "Sign in"
    name = state.screen_title or (state.headings[0] if state.headings else "")
    if not name:
        stem = urlsplit(state.url).path.rstrip("/").rsplit("/", 1)[-1]
        name = re.sub(r"\.\w+$", "", stem).replace("-", " ").replace("_", " ").title() or "Home"
    return name


def control_key(element: UIElement) -> str:
    """Repeated controls (six 'Add to cart' buttons, a list of product links) share one key."""
    if element.href and not element.href.endswith("#") and "?" in element.href:
        return f"href:{template_path(element.href)}"
    if element.test_id and re.search(r"\d", element.test_id):
        return f"id:{re.sub(r'[0-9]+', '#', element.test_id)}"
    return f"{element.role}:{re.sub(r'[0-9]+', '#', element.label.lower())}"


@dataclass
class _Node:
    page: ScannedPage
    signature: str
    clicks: list[str] = field(default_factory=list)  # control keys leading here from the home screen


@dataclass
class _Crawl:
    run_id: str
    result: ScanResult
    test_data: dict[str, str]
    max_pages: int
    explore_forms: bool
    allow_transactions: bool
    username: str = ""
    password: str = ""
    nodes: dict[str, _Node] = field(default_factory=dict)
    queue: deque = field(default_factory=deque)
    used_navigation: dict[str, str] = field(default_factory=dict)  # header controls already followed


class ScannerAgent(BaseAgent):
    name = "crawler"

    def __init__(self, reporter: RunReporter, settings: Settings, factory: MCPSessionFactory,
                 guard: UrlGuard, auditor: AccessibilityAuditor, store: ArtifactStore) -> None:
        super().__init__(reporter)
        self._settings = settings
        self._factory = factory
        self._guard = guard
        self._auditor = auditor
        self._store = store

    async def run(self, run_id: str, base_url: str, max_pages: int, *, test_data: dict[str, str],
                  username: str = "", password: str = "", explore_forms: bool = True,
                  allow_transactions: bool = False) -> ScanResult:
        crawl = _Crawl(run_id, ScanResult(base_url=base_url, scanned_at=utc_now()), test_data, max_pages,
                       explore_forms, allow_transactions, username, password)
        async with self._factory.session() as mcp:
            browser = BrowserSession(mcp, self._guard, base_url)
            await browser.navigate(normalize(base_url))
            if await browser.enforce_origin():
                raise BrowserError("The URL redirects to a different website. Enter the final address instead.")
            state = await self._sign_in(crawl, browser, await browser.state())
            crawl.result.home_url = state.url
            home = crawl.nodes.get(signature(state)) or await self._capture(crawl, browser, state, None, "Start page", [])
            crawl.result.home_page_id = home.page.id
            if crawl.queue and crawl.queue[0] is not home:
                crawl.queue.remove(home)
                crawl.queue.appendleft(home)
            while crawl.queue and not self._out_of_budget(crawl):
                node = crawl.queue.popleft()
                try:
                    await self._explore(crawl, browser, node)
                except AppError as exc:
                    crawl.result.errors.append(f"{node.page.title}: {exc.message}")
                    self.report(run_id, f"Stopped exploring '{node.page.title}': {exc.message}", "warning")

        result = crawl.result
        if crawl.queue:
            result.truncated = True
            result.skipped += [f"'{n.page.title}' was captured but not fully explored (limit reached)."
                               for n in crawl.queue]
        self.report(run_id, f"Crawl finished: {len(result.pages)} screen(s), {len(result.interactions)} control(s) "
                            f"recorded, {result.actions_used} interaction(s)"
                            + (" (limit reached)" if result.truncated else ""))
        return result

    def _out_of_budget(self, crawl: _Crawl) -> bool:
        return crawl.result.actions_used >= self._settings.crawl_max_actions

    # ---- sign in ---------------------------------------------------------
    async def _sign_in(self, crawl: _Crawl, browser: BrowserSession, state: PageState) -> PageState:
        form = find_login_form(state)
        if form is None:
            if crawl.username:
                crawl.result.login.message = "No sign-in form was found on the first page."
                self.report(crawl.run_id, crawl.result.login.message, "warning")
            return state
        self.report(crawl.run_id, "Sign-in page found")
        node = await self._capture(crawl, browser, state, None, "Start page", [], explore=False)
        crawl.result.login.form_found = True
        if not crawl.username or not crawl.password:
            crawl.result.login.message = ("The site asks for sign-in and no website username and password were "
                                          "given, so screens behind the sign-in were not visited.")
            self.report(crawl.run_id, crawl.result.login.message, "warning")
            crawl.queue.append(node)
            return state

        # Document the validation shown for an empty submission before signing in.
        await browser.click(form[2])
        empty = await browser.state()
        if empty.alerts:
            self._record(crawl, node, form[2], "message", f"Submitted empty, shows: {empty.alerts[0]}")
        await browser.navigate(normalize(crawl.result.base_url))
        info, after = await perform_login(browser, await browser.state(), crawl.username, crawl.password)
        crawl.result.login = info
        if not info.success:
            raise BrowserError(f"Sign-in to the website failed: {info.message}")
        if await browser.enforce_origin():
            raise BrowserError("Sign-in moved to a different website (for example single sign-on), "
                               "which the crawler does not follow.")
        self.report(crawl.run_id, "Signed in to the website")
        home = await self._capture(crawl, browser, after, node, form[2].label, [], requires_login=True)
        self._record(crawl, node, form[2], "navigates",
                     f"With a valid username and password, opens '{home.page.title}'", home.page.id)
        return after

    # ---- capture ---------------------------------------------------------
    async def _capture(self, crawl: _Crawl, browser: BrowserSession, state: PageState, parent: _Node | None,
                       reached_by: str, clicks: list[str], *, explore: bool = True,
                       requires_login: bool | None = None) -> _Node:
        result = crawl.result
        page_id = f"P{len(result.pages) + 1:02d}"
        screenshot = self._store.save_screenshot(crawl.run_id, f"scan/{page_id}", await browser.screenshot())
        violations, keyboard = [], None
        try:
            violations = await self._auditor.run_axe(browser)
        except BrowserError as exc:
            self.report(crawl.run_id, f"Accessibility rules did not run: {exc.message}", "warning")
        try:
            keyboard = await self._auditor.keyboard_audit(browser, state, self._settings.keyboard_audit_max_tabs)
        except BrowserError as exc:
            self.report(crawl.run_id, f"Keyboard test did not run: {exc.message}", "warning")
        if requires_login is None:
            requires_login = parent.page.requires_login if parent else False
        page = ScannedPage(id=page_id, url=state.url, path=path_of(state.url), title=screen_name(state),
                           screenshot=screenshot, state=state, a11y=violations, keyboard=keyboard,
                           requires_login=requires_login, parent_id=parent.page.id if parent else "",
                           reached_by=reached_by)
        result.pages.append(page)
        node = _Node(page, signature(state), clicks)
        crawl.nodes[node.signature] = node
        if explore:
            crawl.queue.append(node)
        self.report(crawl.run_id, f"Screen {page_id}: {page.title} ({page.path}) - {len(state.elements)} controls, "
                                  f"{len(violations)} accessibility rule(s) failed")
        return node

    def _record(self, crawl: _Crawl, node: _Node, element: UIElement, status: str, behaviour: str,
                target: str = "", similar: int = 1) -> None:
        crawl.result.interactions.append(Interaction(
            page_id=node.page.id, control=element.label, role=element.role, status=status,
            behaviour=behaviour[:500], target_page_id=target, similar=similar))

    # ---- navigation back to a screen --------------------------------------
    async def _restore(self, crawl: _Crawl, browser: BrowserSession, node: _Node) -> PageState | None:
        await browser.navigate(node.page.url)
        state = await browser.state()
        if signature(state) == node.signature:
            return state
        if node.page.requires_login and find_login_form(state) and crawl.password:
            _, state = await perform_login(browser, state, crawl.username, crawl.password)
            await browser.navigate(node.page.url)
            state = await browser.state()
            if signature(state) == node.signature:
                return state
        # Applications without real addresses: replay the clicks from the home screen.
        await browser.navigate(crawl.result.home_url)
        state = await browser.state()
        for key in node.clicks:
            element = next((e for e in state.elements if control_key(e) == key), None)
            if element is None:
                return None
            if has_empty_fields(state) and SUBMITS.search(element.label):
                state = await fill_fields(browser, state, crawl.test_data)
                element = next((e for e in state.elements if control_key(e) == key), element)
            await browser.click(element)
            state = await browser.state()
        return state if signature(state) == node.signature else None

    # ---- exploring one screen ---------------------------------------------
    def _skip_reason(self, crawl: _Crawl, element: UIElement) -> tuple[str, str] | None:
        label = element.label
        href = element.href
        if href and not self._guard.same_origin(href, crawl.result.base_url):
            return "external", f"Opens another website ({urlsplit(href).netloc or href[:40]}); not followed"
        if href and BINARY_LINK.search(urlsplit(href).path):
            return "skipped", "Downloads a file; not opened"
        if re.fullmatch(r"close( menu)?|×|✕", label.strip(), re.I):
            return "skipped", "Closes the menu or pop-up"
        if ENDS_SESSION.search(label):
            return "skipped", "Signs the user out; not used so the crawl can continue"
        if CHANGES_DATA.search(label):
            return "skipped", "May delete or reset data; not used"
        if TRANSACTION.search(label) and not crawl.allow_transactions:
            return "skipped", "Could complete a purchase or payment; not used (transactions are turned off in the server settings)"
        return None

    def _candidates(self, state: PageState) -> list[tuple[str, UIElement, int]]:
        groups: dict[str, list[UIElement]] = {}
        for element in state.elements:
            if element.role in CLICKABLE and not element.disabled and not (element.tag == "input" and not element.is_submit
                                                                          and element.type not in {"button", "image"}):
                groups.setdefault(control_key(element), []).append(element)
        ordered = [(key, items[0], len(items)) for key, items in groups.items()]
        # First actions that change state (add to cart), then navigation, then form submission.
        ordered.sort(key=lambda c: 0 if ADDS_ITEM.search(c[1].label) else 2 if (c[1].is_submit or SUBMITS.search(c[1].label)) else 1)
        return ordered[:MAX_CONTROLS_PER_SCREEN]

    async def _explore(self, crawl: _Crawl, browser: BrowserSession, node: _Node) -> None:
        state = await self._restore(crawl, browser, node)
        if state is None:
            crawl.result.skipped.append(f"'{node.page.title}' could not be opened again, so it was not explored.")
            return
        for dropdown in [e for e in state.elements if e.tag == "select"]:
            self._record(crawl, node, dropdown, "selectable",
                         f"Drop-down with options: {', '.join(dropdown.options[:12]) or 'none'}")
        if find_login_form(state) and not crawl.result.login.success:
            return  # never guess credentials
        form_screen = has_empty_fields(state)
        if form_screen and crawl.explore_forms:
            await self._check_validation(crawl, browser, node, state)

        # Each entry: (key, element, similar count, chain of controls that must be clicked to reveal it)
        pending: deque = deque((key, element, count, ()) for key, element, count in self._candidates(state))
        seen_keys = {item[0] for item in pending}
        dirty = form_screen and crawl.explore_forms
        while pending:
            key, element, similar, openers = pending.popleft()
            if reason := self._skip_reason(crawl, element):
                self._record(crawl, node, element, reason[0], reason[1], similar=similar)
                continue
            if element.in_nav and key in crawl.used_navigation:
                target = crawl.used_navigation[key]
                self._record(crawl, node, element, "navigates", "Shared navigation control (see the screen it opens)",
                             target, similar)
                continue
            if form_screen and not crawl.explore_forms and (element.is_submit or SUBMITS.search(element.label)):
                self._record(crawl, node, element, "skipped", "Submits a form; form exploration was turned off")
                continue
            if self._out_of_budget(crawl) or len(crawl.result.pages) >= crawl.max_pages:
                crawl.result.truncated = True
                crawl.result.skipped.append(f"'{element.label}' on '{node.page.title}' was not tried (limit reached).")
                continue

            if dirty or openers:
                state = await self._restore(crawl, browser, node)
                if state is None:
                    crawl.result.skipped.append(f"'{node.page.title}' could not be restored; some controls were not tried.")
                    return
                dirty = False
            if openers:  # the control is inside a menu that must be opened first
                dirty = True
                try:
                    state = await self._open(browser, state, openers)
                except BrowserError as exc:
                    self._record(crawl, node, element, "failed", f"Its menu could not be opened: {exc.message[:140]}")
                    continue
            current = self._find(state, key, element.test_id)
            if current is None:
                crawl.result.skipped.append(f"'{element.label}' on '{node.page.title}' disappeared before it could be tried.")
                continue
            try:
                if form_screen and (current.is_submit or SUBMITS.search(current.label)):
                    state = await fill_fields(browser, state, crawl.test_data)
                    current = self._find(state, key, element.test_id) or current
                    dirty = True
                before = state
                await browser.click(current)
                crawl.result.actions_used += 1
                if external := await browser.enforce_origin():
                    self._record(crawl, node, element, "external",
                                 f"Leaves the website ({urlsplit(external).netloc}); not followed", similar=similar)
                    dirty = True
                    continue
                after = await browser.state()
            except BrowserError as exc:
                self._record(crawl, node, element, "failed", f"Could not be used: {exc.message[:160]}", similar=similar)
                dirty = True
                continue

            if signature(after) != node.signature:
                dirty = True
                target = crawl.nodes.get(signature(after))
                if target is None:
                    clicks = node.clicks + list(openers) + [key]
                    target = await self._capture(crawl, browser, after, node, element.label, clicks)
                if element.in_nav:
                    crawl.used_navigation[key] = target.page.id
                self._record(crawl, node, element, "navigates", f"Opens '{target.page.title}'", target.page.id, similar)
                self.report(crawl.run_id, f"{node.page.title}: '{element.label}' opens '{target.page.title}'")
                continue

            old = {e.label for e in before.elements}
            new = {e.label for e in after.elements}
            appeared = [e for e in after.elements if e.label not in old]
            gone = sorted(old - new)
            if after.alerts and after.alerts != before.alerts:
                self._record(crawl, node, element, "message", f"Shows the message: {after.alerts[0]}", similar=similar)
                dirty = True
            elif appeared and not gone:
                names = ", ".join(dict.fromkeys(e.label for e in appeared))
                self._record(crawl, node, element, "reveals", f"Shows additional controls: {names}", similar=similar)
                if len(openers) < MAX_MENU_DEPTH:  # explore what was revealed
                    for item in appeared:
                        item_key = control_key(item)
                        if item.role in CLICKABLE and item_key not in seen_keys:
                            seen_keys.add(item_key)
                            pending.append((item_key, item, 1, openers + (key,)))
                dirty = True
            elif appeared or gone:
                change = (f"'{', '.join(gone[:3])}' is replaced by "
                          f"'{', '.join(dict.fromkeys(e.label for e in appeared[:3]))}'" if appeared and gone
                          else f"hides: {', '.join(gone[:5])}")
                self._record(crawl, node, element, "updates", f"Updates this screen: {change}", similar=similar)
                state = after
            elif after.text != before.text or [e.value for e in after.elements] != [e.value for e in before.elements]:
                self._record(crawl, node, element, "updates", "Updates the content of this screen", similar=similar)
                state = after
            else:
                self._record(crawl, node, element, "no_change", "No visible change", similar=similar)
                state = after

    @staticmethod
    def _find(state: PageState, key: str, test_id: str) -> UIElement | None:
        """A control's text can change ('Cart, empty' -> 'Cart, 1 items'); its test id does not."""
        return (next((e for e in state.elements if control_key(e) == key), None)
                or (next((e for e in state.elements if e.test_id == test_id), None) if test_id else None))

    @staticmethod
    async def _open(browser: BrowserSession, state: PageState, openers: tuple) -> PageState:
        for key in openers:
            trigger = next((e for e in state.elements if control_key(e) == key), None)
            if trigger is not None:
                await browser.click(trigger)
                state = await browser.state()
        return state

    async def _check_validation(self, crawl: _Crawl, browser: BrowserSession, node: _Node, state: PageState) -> None:
        submit = main_submit([e for e in state.elements if not self._skip_reason(crawl, e)])
        if submit is None:
            return
        try:
            await browser.click(submit)
            crawl.result.actions_used += 1
            after = await browser.state()
        except BrowserError:
            return
        if signature(after) == node.signature and after.alerts:
            self._record(crawl, node, submit, "message", f"Submitted empty, shows: {after.alerts[0]}")
