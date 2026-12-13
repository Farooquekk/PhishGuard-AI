"""
Certificate PDF, rendered on demand (so it never depends on a disk that may be wiped).
Uses an embedded Unicode font, shapes right-to-left names (Urdu, Arabic) correctly,
shrinks long names to fit, and carries a QR code to the public verification page.
"""
import io
import re
from pathlib import Path

import qrcode
from django.conf import settings
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

FONT_DIR = Path(settings.BASE_DIR) / "static" / "fonts" / "certificate"
_registered = False
ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")

INK, EMBER, MUTED, PAPER = HexColor("#1b1a19"), HexColor("#e8590c"), HexColor("#6b6760"), HexColor("#faf8f5")


def _fonts():
    global _registered
    if not _registered:
        pdfmetrics.registerFont(TTFont("PG-Regular", str(FONT_DIR / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("PG-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
        _registered = True


def shape_text(text: str) -> str:
    """Join and reorder right-to-left scripts so they render correctly in a PDF."""
    if not ARABIC.search(text):
        return text
    import arabic_reshaper
    from bidi.algorithm import get_display
    return get_display(arabic_reshaper.reshape(text))


def fit_font_size(text, font, start, min_size, max_width):
    size = start
    while size > min_size and stringWidth(text, font, size) > max_width:
        size -= 1
    return size


def build_certificate_pdf(name: str, overall_percent: float, number: str, issued_on: str, verify_url: str = "") -> io.BytesIO:
    _fonts()
    buffer = io.BytesIO()
    w, h = landscape(A4)
    c = canvas.Canvas(buffer, pagesize=(w, h))
    c.setTitle(f"PhishGuard AI certificate {number}")

    c.setFillColor(PAPER)
    c.rect(0, 0, w, h, stroke=0, fill=1)
    c.setStrokeColor(INK)
    c.setLineWidth(1.2)
    c.rect(28, 28, w - 56, h - 56, stroke=1, fill=0)
    c.setFillColor(EMBER)
    c.rect(28, h - 38, w - 56, 10, stroke=0, fill=1)

    c.setFillColor(INK)
    c.setFont("PG-Bold", 15)
    c.drawString(60, h - 76, "PhishGuard AI")
    c.setFont("PG-Regular", 10)
    c.setFillColor(MUTED)
    c.drawRightString(w - 60, h - 76, f"Certificate no. {number}")

    c.setFillColor(INK)
    c.setFont("PG-Bold", 34)
    c.drawCentredString(w / 2, h - 150, "Certificate of Completion")
    c.setFont("PG-Regular", 13)
    c.setFillColor(MUTED)
    c.drawCentredString(w / 2, h - 176, "Security awareness and social engineering training")

    c.setFont("PG-Regular", 13)
    c.drawCentredString(w / 2, h - 226, "This certifies that")
    display = shape_text(name.strip() or "Participant")
    max_w = w - 160
    size = fit_font_size(display, "PG-Bold", 34, 14, max_w)
    if stringWidth(display, "PG-Bold", size) > max_w:  # still too long at the minimum size
        while display and stringWidth(display + "\u2026", "PG-Bold", size) > max_w:
            display = display[:-1]
        display += "\u2026"
    c.setFillColor(INK)
    c.setFont("PG-Bold", size)
    c.drawCentredString(w / 2, h - 275, display)
    c.setStrokeColor(EMBER)
    c.setLineWidth(1.5)
    c.line(w / 2 - 150, h - 288, w / 2 + 150, h - 288)

    c.setFont("PG-Regular", 13)
    c.setFillColor(MUTED)
    c.drawCentredString(w / 2, h - 322, "completed all five attack modules of the PhishGuard AI programme")
    c.drawCentredString(w / 2, h - 342, "and passed with an overall score of")
    c.setFillColor(EMBER)
    c.setFont("PG-Bold", 30)
    c.drawCentredString(w / 2, h - 384, f"{overall_percent:.1f}%")

    c.setFillColor(MUTED)
    c.setFont("PG-Regular", 10)
    c.drawString(60, 62, f"Issued {issued_on}")
    if verify_url:
        qr = qrcode.make(verify_url, box_size=4, border=1)
        qbuf = io.BytesIO()
        qr.save(qbuf, format="PNG")
        qbuf.seek(0)
        c.drawImage(ImageReader(qbuf), w - 60 - 78, 50, 78, 78)
        c.setFont("PG-Regular", 8)
        c.drawRightString(w - 60 - 86, 82, "Scan to verify this certificate")
        c.drawRightString(w - 60 - 86, 70, verify_url.replace("https://", "").replace("http://", "")[:60])
    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer
