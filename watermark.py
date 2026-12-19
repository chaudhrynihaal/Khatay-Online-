"""
watermark.py - company watermark on printed vouchers and delivery orders.

Settings (per company, stored in app_settings):
  wm_source   off | name | text | image   (what to print)
  wm_text     custom words when source = text
  wm_design   diagonal | center | tiled | corner | band
  wm_strength light | medium | bold
  wm_filename uploaded logo/image in the company's folder (source = image)
Every voucher/DO PDF is built through voucher_print._build_pdf, which calls
draw() on each page, so the watermark is applied automatically.
"""
import os

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader

import db
import settings

DESIGNS = [
    {"id": "diagonal", "label": "Diagonal"},
    {"id": "center", "label": "Centered"},
    {"id": "tiled", "label": "Repeating pattern"},
    {"id": "corner", "label": "Corner stamp"},
    {"id": "band", "label": "Top & bottom band"},
]
SOURCES = [
    {"id": "off", "label": "No watermark"},
    {"id": "name", "label": "Company name"},
    {"id": "text", "label": "Custom text"},
    {"id": "image", "label": "Uploaded logo / image"},
]
STRENGTH_ALPHA = {"light": 0.07, "medium": 0.13, "bold": 0.22}
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif")


def get_config():
    return {
        "source": settings.get_wm("wm_source", "off"),
        "text": settings.get_wm("wm_text", ""),
        "design": settings.get_wm("wm_design", "diagonal"),
        "strength": settings.get_wm("wm_strength", "medium"),
        "filename": settings.get_wm("wm_filename", ""),
        "company": settings.get_company_name(),
    }


def _image_path(cfg):
    if not cfg["filename"]:
        return None
    p = os.path.join(os.path.dirname(os.path.abspath(db.get_active_db_path())), cfg["filename"])
    return p if os.path.isfile(p) else None


def _label(cfg):
    if cfg["source"] == "name":
        return (cfg["company"] or "").upper()
    if cfg["source"] == "text":
        return (cfg["text"] or "").strip().upper()
    return ""


def active(cfg=None):
    cfg = cfg or get_config()
    if cfg["source"] == "image":
        return bool(_image_path(cfg))
    return cfg["source"] in ("name", "text") and bool(_label(cfg))


def draw(canvas, doc=None, cfg=None):
    """Paints the watermark on the current page (call before the content)."""
    cfg = cfg or get_config()
    if not active(cfg):
        return
    w, h = canvas._pagesize
    alpha = STRENGTH_ALPHA.get(cfg["strength"], 0.13)
    img = ImageReader(_image_path(cfg)) if cfg["source"] == "image" else None
    text = _label(cfg)
    design = cfg["design"]
    canvas.saveState()
    try:
        canvas.setFillAlpha(alpha)
        canvas.setStrokeAlpha(alpha)
    except Exception:
        pass
    canvas.setFillColor(colors.HexColor("#444444"))

    def mark(cx, cy, size, angle=0):
        """one watermark centred at (cx, cy); `size` = target width in pt"""
        canvas.saveState()
        canvas.translate(cx, cy)
        canvas.rotate(angle)
        if img is not None:
            iw, ih = img.getSize()
            tw = size
            th = tw * ih / float(iw)
            canvas.drawImage(img, -tw / 2, -th / 2, tw, th, mask="auto", preserveAspectRatio=True)
        else:
            fs = max(8, min(size / max(len(text), 1) * 1.7, 120))
            canvas.setFont("Helvetica-Bold", fs)
            canvas.drawCentredString(0, -fs * 0.3, text)
        canvas.restoreState()

    if design == "center":
        mark(w / 2, h / 2, min(w, h) * 0.7)
    elif design == "tiled":
        step_x, step_y = w / 3.2, h / 4.2
        row = 0
        y = step_y / 2
        while y < h:
            x = step_x / 2 + (step_x / 2 if row % 2 else 0) - step_x / 2
            while x < w + step_x:
                mark(x, y, step_x * 0.62, 30)
                x += step_x
            y += step_y
            row += 1
    elif design == "corner":
        mark(w - min(w, h) * 0.2, min(w, h) * 0.14, min(w, h) * 0.3, 0)
    elif design == "band":
        mark(w / 2, h - min(w, h) * 0.06, w * 0.35, 0)
        mark(w / 2, min(w, h) * 0.06, w * 0.35, 0)
    else:  # diagonal
        mark(w / 2, h / 2, min(w, h) * 0.95, 35)
    canvas.restoreState()


def preview_pdf(output_path, cfg=None):
    """A sample voucher-sized page so the user can see their choice."""
    from reportlab.pdfgen import canvas as rl
    cfg = cfg or get_config()
    c = rl.Canvas(output_path, pagesize=landscape(A4))
    draw(c, None, cfg)
    w, h = landscape(A4)
    c.setFillColor(colors.HexColor("#222222")); c.setFont("Helvetica-Bold", 16)
    c.drawString(40, h - 50, "SAMPLE - Receipt Voucher")
    c.setFont("Helvetica", 11)
    for i, line in enumerate(("Received from: Sample Party", "Amount: Rs 100,000", "Mode: Cash", "Description: watermark preview")):
        c.drawString(40, h - 85 - i * 22, line)
    c.showPage(); c.save()
    return output_path
