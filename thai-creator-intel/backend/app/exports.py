"""CSV / Excel / PDF exports (Thai text supported in all three)."""
import csv
import io
from datetime import datetime, timezone
from pathlib import Path

from fastapi.responses import Response
from fpdf import FPDF
from fpdf.fonts import FontFace
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

FONT_DIR = Path(__file__).parent / "fonts"


def _cell(v):
    if isinstance(v, (list, tuple, set)):
        return ", ".join(map(str, v))
    if isinstance(v, dict):
        return "; ".join(f"{k}: {x}" for k, x in v.items())
    if isinstance(v, datetime):
        return v.isoformat()
    return v


def csv_response(filename: str, headers: list[str], rows: list[list]) -> Response:
    buf = io.StringIO()
    buf.write("﻿")  # Excel opens Thai correctly with a BOM
    w = csv.writer(buf)
    w.writerow(headers)
    for r in rows:
        w.writerow([_cell(x) for x in r])
    return Response(buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename={filename}.csv"})


def xlsx_response(filename: str, sheets: dict[str, tuple[list[str], list[list]]]) -> Response:
    wb = Workbook()
    wb.remove(wb.active)
    for name, (headers, rows) in sheets.items():
        ws = wb.create_sheet(title=name[:31])
        ws.append(headers)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="4F46E5")
        for r in rows:
            ws.append([_cell(x) for x in r])
        for i, h in enumerate(headers, start=1):
            width = max([len(str(h))] + [len(str(_cell(r[i - 1]) or "")) for r in rows[:200]]) + 2
            ws.column_dimensions[ws.cell(1, i).column_letter].width = min(width, 60)
        ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f"attachment; filename={filename}.xlsx"})


class _PDF(FPDF):
    def __init__(self, title: str):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.add_font("Sarabun", "", str(FONT_DIR / "Sarabun-Regular.ttf"))
        self.add_font("Sarabun", "B", str(FONT_DIR / "Sarabun-Bold.ttf"))
        self.doc_title = title
        self.set_auto_page_break(True, margin=15)

    def footer(self):
        self.set_y(-12)
        self.set_font("Sarabun", "", 8)
        self.set_text_color(120)
        self.cell(0, 6, f"{self.doc_title} · generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC · page {self.page_no()}", align="C")


def pdf_response(filename: str, title: str, blocks: list[dict]) -> Response:
    """blocks: {"h": text} | {"p": text} | {"bullets": [..]} | {"table": (headers, rows)} | {"note": text}"""
    pdf = _PDF(title)
    pdf.add_page()
    pdf.set_font("Sarabun", "B", 18)
    pdf.multi_cell(0, 9, title, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    for b in blocks:
        if "h" in b:
            pdf.ln(3)
            pdf.set_font("Sarabun", "B", 13)
            pdf.set_text_color(40, 40, 120)
            pdf.multi_cell(0, 7, b["h"], new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(0)
        elif "p" in b:
            pdf.set_font("Sarabun", "", 10.5)
            pdf.multi_cell(0, 5.5, str(b["p"]), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
        elif "note" in b:
            pdf.set_font("Sarabun", "", 9)
            pdf.set_text_color(150, 90, 0)
            pdf.multi_cell(0, 5, str(b["note"]), new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(0)
            pdf.ln(1)
        elif "bullets" in b:
            pdf.set_font("Sarabun", "", 10.5)
            for item in b["bullets"]:
                pdf.multi_cell(0, 5.5, f"• {item}", new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
        elif "table" in b:
            headers, rows = b["table"]
            pdf.set_font("Sarabun", "", 8.5)
            with pdf.table(text_align="LEFT", line_height=4.8, first_row_as_headings=True,
                           headings_style=FontFace(family="Sarabun", emphasis="BOLD", fill_color=(224, 231, 255))) as t:
                t.row([str(h) for h in headers])
                for r in rows:
                    t.row(["" if x is None else str(_cell(x)) for x in r])
            pdf.ln(2)
    return Response(bytes(pdf.output()), media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename={filename}.pdf"})


def export(fmt: str, filename: str, title: str, headers: list[str], rows: list[list], blocks: list[dict] | None = None):
    if fmt == "csv":
        return csv_response(filename, headers, rows)
    if fmt == "xlsx":
        return xlsx_response(filename, {title[:31]: (headers, rows)})
    if fmt == "pdf":
        return pdf_response(filename, title, (blocks or []) + [{"table": (headers, rows)}])
    raise ValueError("format must be csv, xlsx or pdf")
