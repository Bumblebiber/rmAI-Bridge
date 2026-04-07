"""Render a Claude text response to a simple A4 PDF using reportlab."""
from __future__ import annotations

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def render_response_pdf(title: str, body: str, output: Path) -> None:
    doc = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        title=title,
        leftMargin=50,
        rightMargin=50,
        topMargin=50,
        bottomMargin=50,
    )
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]), Spacer(1, 12)]
    for para in body.split("\n\n"):
        para = para.replace("\n", "<br/>")
        story.append(Paragraph(para, styles["BodyText"]))
        story.append(Spacer(1, 8))
    doc.build(story)
