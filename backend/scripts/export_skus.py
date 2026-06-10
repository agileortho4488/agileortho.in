"""One-off + reusable: export the live catalog SKUs to an .xlsx workbook."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from db import catalog_products_col

PUBLIC_SITE_BASE = "https://www.agileortho.in"
OUT_PATH = "/app/frontend/public/agile-healthcare-skus.xlsx"

HEADERS = [
    "Sr No", "SKU Code", "Product Name", "Product Family", "Division",
    "Category", "Material", "Brand", "Parent Brand", "Sizes / Variants",
    "Pack Size", "Status", "Brochure", "Catalog Link",
]


def _join(v):
    if isinstance(v, (list, tuple)):
        return ", ".join(str(x) for x in v if x not in (None, ""))
    return "" if v in (None, "None") else str(v)


async def main():
    docs = await catalog_products_col.find(
        {}
    ).sort([("status", 1), ("division_canonical", 1), ("product_name_display", 1)]).to_list(length=10000)

    wb = Workbook()
    ws = wb.active
    ws.title = "Live SKUs"

    header_fill = PatternFill("solid", fgColor="0F172A")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    for c, h in enumerate(HEADERS, 1):
        cell = ws.cell(row=1, column=c, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(vertical="center", horizontal="left")
    ws.freeze_panes = "A2"

    for i, d in enumerate(docs, 1):
        name = d.get("product_name_display") or d.get("product_name") or ""
        slug = d.get("slug") or ""
        brochure = (d.get("brochure_url") or "").strip()
        row = [
            i,
            _join(d.get("sku_code")),
            name,
            _join(d.get("product_family_display") or d.get("product_family")),
            _join(d.get("division_canonical")),
            _join(d.get("category")),
            _join(d.get("material_canonical")),
            _join(d.get("brand")),
            _join(d.get("parent_brand")),
            _join(d.get("size_variables")),
            _join(d.get("pack_size")),
            _join(d.get("status")).title(),
            "Yes" if brochure else "—",
            f"{PUBLIC_SITE_BASE}/catalog/products/{slug}" if slug else "",
        ]
        ws.append(row)

    widths = [7, 22, 42, 34, 18, 22, 22, 14, 14, 26, 12, 12, 10, 50]
    for c, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(c)].width = w

    # Summary sheet
    ws2 = wb.create_sheet("Summary")
    ws2.cell(row=1, column=1, value="By Division").font = Font(bold=True)
    ws2.cell(row=1, column=2, value="Total SKUs").font = Font(bold=True)
    counts = {}
    status_counts = {}
    for d in docs:
        counts[d.get("division_canonical") or "Uncategorized"] = counts.get(d.get("division_canonical") or "Uncategorized", 0) + 1
        st = (d.get("status") or "unknown").title()
        status_counts[st] = status_counts.get(st, 0) + 1
    r = 2
    for div, c in sorted(counts.items(), key=lambda x: -x[1]):
        ws2.cell(row=r, column=1, value=div)
        ws2.cell(row=r, column=2, value=c)
        r += 1
    ws2.cell(row=r, column=1, value="TOTAL").font = Font(bold=True)
    ws2.cell(row=r, column=2, value=len(docs)).font = Font(bold=True)

    # Status breakdown alongside
    ws2.cell(row=1, column=4, value="By Status").font = Font(bold=True)
    ws2.cell(row=1, column=5, value="Count").font = Font(bold=True)
    rr = 2
    for st, c in sorted(status_counts.items(), key=lambda x: -x[1]):
        ws2.cell(row=rr, column=4, value=st)
        ws2.cell(row=rr, column=5, value=c)
        rr += 1
    ws2.column_dimensions["A"].width = 28
    ws2.column_dimensions["B"].width = 12
    ws2.column_dimensions["D"].width = 16
    ws2.column_dimensions["E"].width = 10

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    wb.save(OUT_PATH)
    print(f"Wrote {len(docs)} SKUs across {len(counts)} divisions -> {OUT_PATH}")


if __name__ == "__main__":
    asyncio.run(main())
