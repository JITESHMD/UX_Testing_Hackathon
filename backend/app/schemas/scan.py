from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class UIElement(BaseModel):
    """One interactive element, as reported by app/js/collect.js."""

    model_config = ConfigDict(extra="ignore")

    uid: str
    tag: str
    role: str
    name: str = ""
    test_id: str = ""
    type: str = ""
    input_name: str = ""
    autocomplete: str = ""
    placeholder: str = ""
    value: str = ""
    href: str = ""
    options: list[str] = Field(default_factory=list)
    labelled: bool = True
    icon_only: bool = False
    in_viewport: bool = True
    width: int = 0
    height: int = 0
    font_size: float = 0
    disabled: bool = False
    required: bool = False
    checked: bool = False
    obscured: bool = False
    in_dialog: bool = False
    in_nav: bool = False
    toggles_section: bool = False
    in_form: bool = False
    is_submit: bool = False

    @property
    def selector(self) -> str:
        return f'[data-uxa-id="{self.uid}"]'

    @property
    def label(self) -> str:
        return self.name or self.placeholder or self.input_name or f"unnamed {self.role}"


class PageState(BaseModel):
    model_config = ConfigDict(extra="ignore")

    url: str
    title: str = ""
    headings: list[str] = Field(default_factory=list)
    screen_title: str = ""
    landmarks: list[str] = Field(default_factory=list)
    text: str = ""
    alerts: list[str] = Field(default_factory=list)
    collapsed_sections: list[str] = Field(default_factory=list)
    dialog_open: bool = False
    elements: list[UIElement] = Field(default_factory=list)


class A11yViolation(BaseModel):
    rule_id: str
    impact: str = "moderate"
    description: str = ""
    help: str = ""
    help_url: str = ""
    wcag_level: str | None = None
    targets: list[str] = Field(default_factory=list)


class KeyboardAudit(BaseModel):
    tabs_pressed: int = 0
    reached: int = 0
    focusable_expected: int = 0
    unreachable: list[str] = Field(default_factory=list)
    no_visible_focus: list[str] = Field(default_factory=list)
    trapped: bool = False
    trap_elements: list[str] = Field(default_factory=list)


class ScannedPage(BaseModel):
    id: str
    url: str
    path: str
    title: str
    screenshot: str | None = None
    state: PageState
    a11y: list[A11yViolation] = Field(default_factory=list)
    keyboard: KeyboardAudit | None = None
    requires_login: bool = False
    parent_id: str = ""
    reached_by: str = ""  # the control that first led here


class Interaction(BaseModel):
    """One control on one screen and what happened when the crawler used it."""

    page_id: str
    control: str
    role: str
    status: str  # navigates | reveals | updates | message | no_change | selectable | skipped | external | failed
    behaviour: str
    target_page_id: str = ""
    similar: int = 1  # number of repeated controls this one stands for


class LoginInfo(BaseModel):
    form_found: bool = False
    attempted: bool = False
    success: bool = False
    message: str = ""


class ScanResult(BaseModel):
    base_url: str
    pages: list[ScannedPage] = Field(default_factory=list)
    interactions: list[Interaction] = Field(default_factory=list)
    login: LoginInfo = Field(default_factory=LoginInfo)
    home_url: str = ""
    home_page_id: str = ""
    actions_used: int = 0
    skipped: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    truncated: bool = False
    scanned_at: str = ""


class ComponentSummary(BaseModel):
    kind: str
    count: int
    examples: list[str] = Field(default_factory=list)


class FunctionItem(BaseModel):
    control: str
    behaviour: str
    status: str


class PageDocument(BaseModel):
    page_id: str
    path: str
    title: str
    purpose: str
    headings: list[str] = Field(default_factory=list)
    components: list[ComponentSummary] = Field(default_factory=list)
    forms: list[str] = Field(default_factory=list)
    functions: list[FunctionItem] = Field(default_factory=list)
    validations: list[str] = Field(default_factory=list)
    reached_by: str = ""
    requires_login: bool = False
    navigation: list[str] = Field(default_factory=list)
    screenshot: str | None = None
    a11y_count: int = 0


class AppDocument(BaseModel):
    title: str
    base_url: str
    overview: str
    pages: list[PageDocument] = Field(default_factory=list)
    flows: list[str] = Field(default_factory=list)
    common_functions: list[FunctionItem] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    access: str = ""
    scanned_at: str = ""
    generated_by: str = ""
    markdown: str = ""
