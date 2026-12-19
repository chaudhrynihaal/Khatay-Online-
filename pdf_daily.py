"""
pdf_daily.py - A4 portrait PDFs in the old S.S Brokerage layout:
  * Daily Cash Book (one day, sections, Opening / Total)
  * OutStanding D.O (Receivable Ledger, two columns of party blocks)

Both repeat their header on every page with a correct "Page X of Y"
(two-pass canvas), never split a row / party block across pages, and use
the old report's colours: navy title, teal labels, dark-red rules, blue
detail text, serif font.
"""
import os
from datetime import date, datetime

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageTemplate, Paragraph, Spacer, Table,
                                TableStyle)

import urdu

NAVY = colors.HexColor("#000080")
TEAL = colors.HexColor("#008080")
BLUE = colors.HexColor("#0000FF")
RED_RULE = colors.HexColor("#8B0000")
RED = colors.HexColor("#CC0000")
SERIF, SERIF_B = "Times-Roman", "Times-Bold"


class NumberedCanvas(rl_canvas.Canvas):
    """Defers page output so every page can say "Page X of Y"."""
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._saved = []

    def showPage(self):
        self._saved.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved)
        for state in self._saved:
            self.__dict__.update(state)
            self._page_total = total
            self.on_page_numbered(total)
            super().showPage()
        super().save()

    def on_page_numbered(self, total):
        pass


def _money(v, dec=0):
    if v is None:
        return ""
    s = f"{abs(v):,.{dec}f}"
    return f"-{s}" if v < 0 else s


def _out_path(filename):
    import db
    return os.path.join(os.path.dirname(os.path.abspath(db.get_active_db_path())), filename)


def _long_date(iso):
    return datetime.strptime(iso, "%Y-%m-%d").strftime("%d-%B-%Y")


# ===================================================================
# Daily Cash Book
# ===================================================================
def generate_daily_cash_book_pdf(book, output_path=None):
    output_path = output_path or _out_path("DailyCashBook.pdf")
    d = datetime.strptime(book["report_date"], "%Y-%m-%d")
    report_label = f"{d.strftime('%d-%b-%Y')}---({book['weekday']})"
    print_label = datetime.strptime(book["print_date"], "%Y-%m-%d").strftime("%d-%b-%Y")
    W, H = A4
    LM = RM = 12 * mm
    # D.O, Name, Quality, Qty, Rate, Debit, Credit, Detail, Days
    cw = [22 * mm, 33 * mm, 25 * mm, 11 * mm, 11 * mm, 19 * mm, 19 * mm, 32 * mm, 9 * mm]
    scale = (W - LM - RM) / sum(cw)
    cw = [c * scale for c in cw]
    heads = ["D.O", "Name", "Quality", "Qty", "Rate", "Debit", "Credit", "Detail", "Days"]

    class Canvas(NumberedCanvas):
        def on_page_numbered(self, total):
            c = self
            c.saveState()
            c.setFillColor(NAVY); c.setFont(SERIF_B, 21)
            c.drawString(LM, H - 17 * mm, "DAILY CASH BOOK")
            c.setFont(SERIF_B, 11); c.setFillColor(colors.black)
            c.drawString(LM + 78 * mm, H - 17 * mm, book["company"])
            c.setFont(SERIF, 9)
            c.drawString(LM, H - 24 * mm, f"Print Date: {print_label}")
            bw = 62 * mm
            c.setStrokeColor(colors.black); c.setLineWidth(0.8)
            c.rect((W - bw) / 2, H - 27 * mm, bw, 6 * mm)
            c.setFont(SERIF_B, 10); c.drawCentredString(W / 2, H - 25.3 * mm, report_label)
            c.setFont(SERIF, 9)
            c.drawRightString(W - RM, H - 24 * mm, f"Page {c.getPageNumber()} of {total}")
            c.setStrokeColor(RED_RULE); c.setLineWidth(2.2)
            c.line(LM, H - 29.5 * mm, W - RM, H - 29.5 * mm)
            x = LM
            c.setFillColor(TEAL); c.setFont(SERIF_B, 9)
            for i, hd in enumerate(heads):
                if i in (3, 4, 5, 6):
                    c.drawRightString(x + cw[i] - 1.5 * mm, H - 34.5 * mm, hd)
                else:
                    c.drawString(x + 1 * mm, H - 34.5 * mm, hd)
                x += cw[i]
            c.setStrokeColor(RED_RULE); c.setLineWidth(0.8)
            c.line(LM, H - 36.5 * mm, W - RM, H - 36.5 * mm)
            c.restoreState()

    doc = BaseDocTemplate(output_path, pagesize=A4, leftMargin=LM, rightMargin=RM,
                          topMargin=38 * mm, bottomMargin=14 * mm, title="Daily Cash Book")
    frame = Frame(LM, 14 * mm, W - LM - RM, H - 38 * mm - 14 * mm, leftPadding=0, rightPadding=0,
                  topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame])])

    cell = ParagraphStyle("c", fontName=SERIF, fontSize=8.5, leading=10)
    cellb = ParagraphStyle("cb", parent=cell, textColor=BLUE, fontSize=7.5, leading=9)
    story = []
    story.append(Paragraph(f'<font color="#008080"><b>Opening Balance</b></font>&nbsp;&nbsp;&nbsp;<b>{_money(book["opening_balance"], 2)}</b>',
                           ParagraphStyle("ob", fontName=SERIF, fontSize=12, alignment=TA_CENTER, spaceBefore=4, spaceAfter=8)))

    def amount_cell(v, dec=0):
        if v is None:
            return ""
        txt = _money(v, dec)
        if v == 0:
            txt += " (!)"
        return Paragraph(f'<font color="{"#CC0000" if v < 0 or v == 0 else "#000000"}">{txt}</font>',
                         ParagraphStyle("a", parent=cell, alignment=TA_RIGHT))

    for sec in book["sections"]:
        title = Table([[Paragraph(f'<b>{sec["code"] if sec["code"] != "EXP" else ""}{"-" if sec["code"] != "EXP" else ""}{sec["title"]}</b>',
                                  ParagraphStyle("st", fontName=SERIF_B, fontSize=10, textColor=NAVY))]],
                      colWidths=[60 * mm])
        title.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, NAVY), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#E8EEFF")),
                                   ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        title.hAlign = "LEFT"
        title.keepWithNext = True
        story += [Spacer(1, 5), title, Spacer(1, 2)]
        data = []
        for e in sec["entries"]:
            data.append([
                Paragraph(e["ref"], cell), Paragraph(e["name"], cell), Paragraph(e["quality"] or "", cellb),
                Paragraph(_money(e["qty"], 2) if e["qty"] else "", ParagraphStyle("q", parent=cell, alignment=TA_RIGHT)),
                Paragraph(_money(e["rate"], 0) if e["rate"] else "", ParagraphStyle("r", parent=cell, alignment=TA_RIGHT)),
                amount_cell(e["debit"]), amount_cell(e["credit"]),
                Paragraph(e["detail"] or "", ParagraphStyle("d", parent=cellb, alignment=TA_RIGHT)),
                Paragraph(str(e["days"]) if e["days"] is not None else "", ParagraphStyle("dy", parent=cell, alignment=TA_RIGHT)),
            ])
        tot_txt = _money(sec["total"], 2 if sec["kind"] == "record" else 0)
        data.append(["", "", "", "", "", "", "", Paragraph(f'<font color="#008080"><b>{tot_txt}</b></font>',
                                                              ParagraphStyle("t", fontName=SERIF_B, fontSize=10, alignment=TA_RIGHT)), ""])
        n = len(data)
        t = Table(data, colWidths=cw, repeatRows=0)
        style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                 ("LEFTPADDING", (0, 0), (-1, -1), 1.5), ("RIGHTPADDING", (0, 0), (-1, -1), 1.5),
                 ("LINEBELOW", (0, 0), (-1, n - 2), 0.4, colors.grey, 1, (1, 2)),   # dotted separators
                 ("BOX", (5, 0), (5, n - 2), 0.7, colors.black), ("BOX", (6, 0), (6, n - 2), 0.7, colors.black),
                 ("SPAN", (0, n - 1), (6, n - 1)), ("LINEABOVE", (0, n - 1), (-1, n - 1), 0.8, RED_RULE)]
        t.setStyle(TableStyle(style))
        story.append(t)

    s = book["summary"]
    box = Table([[Paragraph(f'<b>{d.strftime("%d-%b-%Y")}</b>', cell),
                  Paragraph(f'Cheque&nbsp;&nbsp;<b>{_money(s["cheque"], 2) if s["cheque"] is not None else "0.00"}</b>', cell),
                  Paragraph(f'Net Cash&nbsp;&nbsp;<b>{_money(s["net_cash"], 2)}</b>', cell),
                  Paragraph(f'<font color="#008080"><b>Total</b></font>&nbsp;&nbsp;<b>{_money(s["total"], 2)}</b>',
                            ParagraphStyle("tt", fontName=SERIF_B, fontSize=11))]],
                colWidths=[(W - LM - RM) * f for f in (0.18, 0.25, 0.27, 0.30)])
    box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1.2, colors.black), ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.black),
                             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    story += [Spacer(1, 12), KeepTogether([box])]
    doc.build(story, canvasmaker=Canvas)
    return output_path


# ===================================================================
# OutStanding D.O
# ===================================================================
def generate_outstanding_do_pdf(data, output_path=None):
    output_path = output_path or _out_path("OutstandingDO.pdf")
    W, H = A4
    M = 10 * mm
    gutter = 6 * mm
    colw = (W - 2 * M - gutter) / 2
    top = 33 * mm
    font = urdu.urdu_font_name()
    as_of_label = _long_date(data["as_of"])

    class Canvas(NumberedCanvas):
        def on_page_numbered(self, total):
            c = self
            c.saveState()
            tw = 62 * mm
            c.setStrokeColor(TEAL); c.setLineWidth(2.4)
            c.rect((W - tw) / 2, H - 17 * mm, tw, 10 * mm)
            c.setFillColor(NAVY); c.setFont(SERIF_B, 17)
            c.drawCentredString(W / 2, H - 14 * mm, "OutStanding D.O")
            c.setFillColor(colors.black); c.setFont(SERIF, 9)
            c.drawRightString(W - M, H - 11 * mm, f"Page {c.getPageNumber()} of {total}")
            c.setFont(SERIF_B, 10)
            c.drawString(M, H - 24 * mm, as_of_label)
            c.drawRightString(W - M, H - 24 * mm, data["branch"] or "")
            c.setStrokeColor(RED_RULE); c.setLineWidth(1)
            c.line(M, H - 26 * mm, W - M, H - 26 * mm)
            c.setFont(SERIF, 6.3); c.setFillColor(TEAL)
            c.drawString(M, H - 29.5 * mm, "D.O / Amount / Qty / Rate diff / Quality / Days / Code / Date / Due")
            c.drawString(M + colw + gutter, H - 29.5 * mm, "D.O / Amount / Qty / Rate diff / Quality / Days / Code / Date / Due")
            c.restoreState()

    doc = BaseDocTemplate(output_path, pagesize=A4, leftMargin=M, rightMargin=M, topMargin=top, bottomMargin=12 * mm,
                          title="OutStanding D.O")
    fh = H - top - 12 * mm
    doc.addPageTemplates([PageTemplate(id="two", frames=[
        Frame(M, 12 * mm, colw, fh, id="L", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0),
        Frame(M + colw + gutter, 12 * mm, colw, fh, id="R", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)])])

    c7 = ParagraphStyle("c7", fontName=SERIF, fontSize=7, leading=8.2)
    c7r = ParagraphStyle("c7r", parent=c7, alignment=TA_RIGHT)
    red = ParagraphStyle("red", parent=c7r, textColor=RED)
    redl = ParagraphStyle("redl", parent=c7, textColor=RED)
    blue = ParagraphStyle("blue", parent=c7, textColor=BLUE, fontName=SERIF_B)
    bluer = ParagraphStyle("bluer", parent=blue, alignment=TA_RIGHT)
    lab = ParagraphStyle("lab", parent=c7, textColor=BLUE, fontSize=6.5)
    cws = [colw * f for f in (0.13, 0.13, 0.10, 0.07, 0.17, 0.05, 0.06, 0.13, 0.16)]
    due_c7 = ParagraphStyle("due7", parent=c7, textColor=RED, fontName=SERIF_B)

    def d_ymd(iso):
        if not iso:
            return ""
        try:
            return datetime.strptime(iso[:10], "%Y-%m-%d").strftime("%d/%m/%y")
        except ValueError:
            return iso or ""

    city_hd = ParagraphStyle("cityhd", fontName=SERIF_B, fontSize=9, textColor=colors.white, backColor=TEAL,
                              borderPadding=(2, 3, 2, 3), spaceBefore=4, spaceAfter=5)
    city_tot = ParagraphStyle("citytot", fontName=SERIF_B, fontSize=8, textColor=TEAL, alignment=TA_RIGHT, spaceAfter=5)
    city_totals = {c["city"]: c["total"] for c in data.get("cities", [])}
    last_of_city = {}
    for p in data["parties"]:
        last_of_city[p.get("city")] = p["party_id"]
    story = []
    current_city = None
    for p in data["parties"]:
        if data.get("by_city") and p.get("city") != current_city:
            current_city = p.get("city")
            story.append(Paragraph(f"City: {current_city}", city_hd))
        ur = ""
        if font and p.get("name_ur"):
            ur = Paragraph(urdu.shape_for_pdf(p["name_ur"]),
                           ParagraphStyle("ur", fontName=font, fontSize=9, leading=11, alignment=TA_RIGHT))
        topl = Paragraph(f'Dues From Last Item <b>{_money(p["dues_last_item"])}</b><br/>Dues From All Red <b>{_money(p["dues_all_red"])}</b>', lab)
        rows = [[topl, "", "", "", "", ur, "", "", ""]]
        due_rows = []
        for l in p["lines"]:
            red_line = l.get("is_due")          # credit days complete -> the whole line prints red
            def _s(base):
                return ParagraphStyle("x", parent=base, textColor=RED, fontName=SERIF_B) if red_line else base
            blk, blkr = c7, c7r
            rows.append([
                Paragraph(l["ref"], _s(blk)), Paragraph(_money(l["amount"]), _s(blkr)),
                Paragraph(_money(l["qty"]) if l["qty"] else "", _s(blkr)),
                Paragraph(_money(l["rate_diff"]) if l["rate_diff"] is not None else "", _s(blkr)),
                Paragraph(l["quality"] or "", _s(blk)), Paragraph(str(l["days"]), _s(blkr)),
                Paragraph(l["code"], _s(blk)), Paragraph(d_ymd(l["date"]), _s(blk)),
                Paragraph(d_ymd(l.get("due_date")) + ("<br/>" + ("due today" if l.get("status") == "Due today" else "overdue") if red_line else ""), _s(blk))])
            due_rows.append((len(rows) - 1, red_line))
        phone = p.get("phone")
        rows.append([Paragraph(_money(p["total"]), blue), "", Paragraph(f'<b>{p["name"]}</b>', ParagraphStyle("nm", parent=c7, alignment=TA_CENTER)), "",
                     "", Paragraph(phone or "", ParagraphStyle("ph", parent=blue, alignment=TA_RIGHT)), "", "", ""])
        n = len(rows)
        t = Table(rows, colWidths=cws)
        t.setStyle(TableStyle([
            ("SPAN", (0, 0), (4, 0)), ("SPAN", (5, 0), (8, 0)),
            ("SPAN", (0, n - 1), (1, n - 1)), ("SPAN", (2, n - 1), (4, n - 1)), ("SPAN", (5, n - 1), (8, n - 1)),
            ("BOX", (0, 0), (-1, -1), 0.6, TEAL), ("LINEABOVE", (0, n - 1), (-1, n - 1), 0.6, RED_RULE),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 1.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.2),
            ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2)]
            + [("BACKGROUND", (0, ri), (-1, ri), colors.HexColor("#FDE3E3")) for ri, red_line in due_rows if red_line]))
        story += [KeepTogether([t]), Spacer(1, 3)]
        if data.get("by_city") and last_of_city.get(p.get("city")) == p["party_id"]:
            story.append(Paragraph(f"{p.get('city')} total: {_money(city_totals.get(p.get('city'), 0))}", city_tot))
    if not story:
        story.append(Paragraph("Nothing outstanding.", c7))
    doc.build(story, canvasmaker=Canvas)
    return output_path
