"""Branded PDF of the functionality document (ReportLab).

Typography per the guidelines: Manrope Light for headlines, Medium/SemiBold for emphasis
(never Bold), Heebo for paragraphs and small labels.
"""

from __future__ import annotations

import io
import logging
from typing import Callable
from xml.sax.saxutils import escape

from PIL import Image as PillowImage
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, Image, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

from app.core.exceptions import AppError
from app.schemas.scan import AppDocument, FunctionItem
from app.services import brand
from config.settings import BASE_DIR

log = logging.getLogger("pdf")
ASSETS = BASE_DIR / "assets"
FONT_NAMES = ["Manrope-Light", "Manrope-Medium", "Manrope-SemiBold", "Heebo-Light", "Heebo-Regular", "Heebo-Medium"]
PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 18 * mm
TEXT_WIDTH = PAGE_WIDTH - 2 * MARGIN
LOGO_RATIO = 125 / 991


def _register_fonts() -> None:
    for name in FONT_NAMES:
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(ASSETS / "fonts" / f"{name}.ttf")))


def _styles() -> dict[str, ParagraphStyle]:
    def style(name, font, size, colour=brand.BLACK, **extra) -> ParagraphStyle:
        return ParagraphStyle(name, fontName=font, fontSize=size, leading=size * 1.4, textColor=HexColor(colour), **extra)

    return {
        "cover_title": style("ct", "Manrope-Light", 30, brand.SNOW),
        "cover_text": style("cx", "Heebo-Light", 12, brand.SNOW),
        "h1": style("h1", "Manrope-Light", 20, brand.HEXAWARE_BLUE, spaceAfter=8),
        "h2": style("h2", "Manrope-Medium", 12, brand.DARK_BLUE, spaceBefore=10, spaceAfter=4),
        "body": style("b", "Heebo-Light", 10, spaceAfter=4),
        "small": style("s", "Heebo-Regular", 8, brand.BORDER_DARK),
        "cell": style("c", "Heebo-Regular", 8.5),
        "head": style("th", "Manrope-SemiBold", 8.5, brand.HEXAWARE_BLUE),
    }


def _text(value: str, limit: int = 1500) -> str:
    """Escape for ReportLab markup. Heebo has no rupee sign, so Manrope draws it."""
    safe = escape(value[:limit])
    return safe.replace("₹", '<font name="Manrope-Light">₹</font>')


class FunctionalityPdf:
    def __init__(self) -> None:
        _register_fonts()
        self._styles = _styles()

    def p(self, text: str, style: str = "body") -> Paragraph:
        return Paragraph(_text(text), self._styles[style])

    def _table(self, header: list[str], rows: list[list[str]], widths: list[float]) -> Table:
        data = [[self.p(h, "head") for h in header]] + [[self.p(c, "cell") for c in row] for row in rows]
        table = Table(data, colWidths=[w * TEXT_WIDTH for w in widths], repeatRows=1)
        table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LINEABOVE", (0, 0), (-1, 0), 0.8, HexColor(brand.HEXAWARE_BLUE)),
            ("LINEBELOW", (0, 0), (-1, -1), 0.4, HexColor(brand.BORDER_LIGHT)),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))
        return table

    def _functions(self, functions: list[FunctionItem]) -> Table:
        return self._table(["Control", "Observed behaviour"],
                           [[f.control[:80], f.behaviour] for f in functions], [0.28, 0.72])

    @staticmethod
    def _logo(canvas, colour: str, x: float, y: float, width: float) -> None:
        canvas.drawImage(str(ASSETS / f"hexaware-logo-{colour}.png"), x, y, width=width,
                         height=width * LOGO_RATIO, mask="auto")

    def _cover_page(self, canvas, _doc) -> None:
        canvas.saveState()
        canvas.setFillColor(HexColor(brand.HEXAWARE_BLUE))
        canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)
        self._logo(canvas, "white", MARGIN, PAGE_HEIGHT - MARGIN - 7 * mm, 44 * mm)
        canvas.setFillColor(HexColor(brand.SNOW))
        canvas.setFont("Heebo-Light", 8)
        canvas.drawString(MARGIN, 12 * mm, brand.LEGAL_LINE)
        canvas.restoreState()

    def _content_page(self, canvas, doc) -> None:
        canvas.saveState()
        self._logo(canvas, "blue", MARGIN, PAGE_HEIGHT - 13 * mm, 30 * mm)
        canvas.setFont("Heebo-Regular", 8)
        canvas.setFillColor(HexColor(brand.BORDER_DARK))
        canvas.drawRightString(PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 12 * mm, "Functionality document")
        canvas.setStrokeColor(HexColor(brand.BORDER_LIGHT))
        canvas.line(MARGIN, 15 * mm, PAGE_WIDTH - MARGIN, 15 * mm)
        canvas.drawString(MARGIN, 10 * mm, brand.LEGAL_LINE)
        canvas.drawRightString(PAGE_WIDTH - MARGIN, 10 * mm, str(doc.page))
        canvas.restoreState()

    def _screenshot(self, data: bytes) -> Image:
        with PillowImage.open(io.BytesIO(data)) as picture:
            buffer = io.BytesIO()
            picture.convert("RGB").save(buffer, "JPEG", quality=80)
            ratio = picture.height / picture.width
        width, height = TEXT_WIDTH, TEXT_WIDTH * ratio
        if height > 95 * mm:
            height, width = 95 * mm, 95 * mm / ratio
        buffer.seek(0)
        image = Image(buffer, width=width, height=height)
        image.hAlign = "LEFT"
        return image

    def render(self, document: AppDocument, engine: str, load_screenshot: Callable[[str], bytes]) -> bytes:
        output = io.BytesIO()
        template = BaseDocTemplate(output, pagesize=A4, title=f"Functionality document - {document.title}",
                                   author="Hexaware", leftMargin=MARGIN, rightMargin=MARGIN,
                                   initialFontName="Heebo-Light")
        frame = Frame(MARGIN, 19 * mm, TEXT_WIDTH, PAGE_HEIGHT - 38 * mm, id="content", showBoundary=0)
        cover = Frame(MARGIN, 60 * mm, TEXT_WIDTH, 140 * mm, id="cover")
        template.addPageTemplates([PageTemplate("cover", [cover], onPage=self._cover_page),
                                   PageTemplate("content", [frame], onPage=self._content_page)])
        story = [self.p("Functionality document", "cover_title"), self.p(document.title, "cover_title"),
                 Spacer(1, 10 * mm), self.p(document.base_url, "cover_text"),
                 self.p(f"Captured {document.scanned_at[:10]} · {len(document.pages)} screens", "cover_text"),
                 NextPageTemplate("content"), PageBreak()]

        written_by = ("Behaviour was observed by an automated browser crawl. "
                      + ("The overview and screen purposes were written by an AI model; check them before use."
                         if document.generated_by != "rules" else "All text was generated by fixed rules, without AI."))
        story += [self.p("1. Overview", "h1"), self.p(document.overview), self.p(document.access),
                  self.p(written_by, "small"), Spacer(1, 4 * mm),
                  self.p("2. Screen inventory", "h1"),
                  self._table(["ID", "Screen", "Address", "Access"],
                              [[s.page_id, s.title, s.path, "Signed in" if s.requires_login else "Public"]
                               for s in document.pages], [0.08, 0.37, 0.4, 0.15]),
                  CondPageBreak(60 * mm), self.p("3. User flows", "h1"),
                  *[self.p(flow) for flow in document.flows]]
        if document.common_functions:
            story += [CondPageBreak(60 * mm), self.p("4. Common navigation and controls", "h1"),
                      self._functions(document.common_functions)]
        story += [PageBreak(), self.p("5. Screens and functions", "h1")]
        for index, screen in enumerate(document.pages):
            if index:
                story.append(PageBreak())
            story += [self.p(f"{screen.page_id}  {screen.title}", "h2"),
                      self.p(f"{screen.path} · {screen.reached_by}", "small"), Spacer(1, 2 * mm), self.p(screen.purpose)]
            if screen.screenshot:
                try:
                    story += [self._screenshot(load_screenshot(screen.screenshot)), Spacer(1, 3 * mm)]
                except (OSError, AppError) as exc:
                    log.warning("Screenshot missing from PDF for %s: %s", screen.page_id, exc)
                    story.append(self.p("Screenshot not available.", "small"))
            if screen.functions:
                story += [self.p("Functions", "h2"), self._functions(screen.functions)]
            if screen.forms:
                story += [self.p("Input fields", "h2"), self.p(", ".join(screen.forms))]
            if screen.validations:
                story += [self.p("Validation messages", "h2"), *[self.p(v) for v in screen.validations]]
        story += [CondPageBreak(80 * mm), self.p("6. Not covered and limitations", "h1"),
                  *[self.p(f"• {note}") for note in document.limitations]]
        template.build(story)
        return output.getvalue()
