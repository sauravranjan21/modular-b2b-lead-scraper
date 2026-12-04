import csv
import os
import re
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

import config

COLUMNS = [
    ("name", "Business Name"),
    ("category", "Category"),
    ("rating", "Rating"),
    ("phone", "Phone"),
    ("email", "Email"),
    ("website", "Website"),
    ("instagram", "Instagram"),
    ("linkedin", "LinkedIn"),
    ("facebook", "Facebook"),
    ("whatsapp", "WhatsApp"),
    ("address", "Address"),
    ("source", "Source"),
    ("maps_url", "Profile URL"),
]

def make_base_filename(niche, city):
    """Create a clean, timestamped filename like dentists_noida_20261205_0155."""
    slug = f"{niche}_{city}".lower()
    slug = re.sub(r"[^a-z0-9]+", "_", slug).strip("_")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    return f"{slug}_{timestamp}"


def export_to_csv(leads, base_filename):
    """Save leads to a UTF-8 CSV file (Excel-friendly encoding)."""
    filepath = os.path.join(config.OUTPUT_DIR, f"{base_filename}.csv")
    field_keys = [key for key, _ in COLUMNS]
    headers = [label for _, label in COLUMNS]

    with open(filepath, mode="w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        for lead in leads:
            writer.writerow([lead.get(key, "") for key in field_keys])

    return filepath


def export_to_excel(leads, base_filename):
    """Save leads to a formatted .xlsx workbook."""
    filepath = os.path.join(config.OUTPUT_DIR, f"{base_filename}.xlsx")
    wb = Workbook()
    ws = wb.active
    ws.title = "Leads"

    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")

    # Write styled header row
    for col_idx, (_, label) in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=col_idx, value=label)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")

    # Write lead rows
    for row_idx, lead in enumerate(leads, start=2):
        for col_idx, (key, _) in enumerate(COLUMNS, start=1):
            ws.cell(row=row_idx, column=col_idx, value=lead.get(key, ""))

    # Freeze top row and auto-fit column widths (capped at 45)
    ws.freeze_panes = "A2"
    for col in ws.columns:
        max_len = 0
        col_letter = col[0].column_letter
        for cell in col:
            val_len = len(str(cell.value or ""))
            if val_len > max_len:
                max_len = val_len
        ws.column_dimensions[col_letter].width = min(max_len + 4, 45)

    wb.save(filepath)
    return filepath


def export_leads(leads, niche, city):
    """Export leads to both CSV and Excel and return both file paths."""
    base_filename = make_base_filename(niche, city)
    csv_path = export_to_csv(leads, base_filename)
    xlsx_path = export_to_excel(leads, base_filename)
    return csv_path, xlsx_path
