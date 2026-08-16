"""The inventory as an Excel workbook.

The department documents and analyses its stock in Excel, so this has to open
cleanly in Excel and behave like a spreadsheet somebody built on purpose, not
like a dump. Concretely that means:

- **Numbers are numbers.** Stock and prices are written as numeric cells with a
  display format, never as text. A column of "Rs 40.00" strings looks right and
  then refuses to add up, which is the single most common way an export like
  this wastes somebody's afternoon.
- **Row 1 is the header and row 2 starts the data.** No title banner, no logo,
  no blank spacer rows. Anything above the header breaks sorting, filtering and
  every pivot table built on the sheet. The report date lives in the filename
  and in the print header instead, where it documents the sheet without
  occupying a cell.
- **Blank means unknown.** An item nobody has bought yet has no average sale
  price, so that cell is left empty rather than filled with "-" or 0. AVERAGE
  and friends skip blanks and would be dragged wrong by a zero.
- **No grand totals.** Stock is counted in kilogrammes, bundles and numbers all
  in one column, so a total down the bottom would be a meaningless number that
  looks authoritative. Excel shows the sum of any selection in its status bar,
  which is the honest way to get one.

Two sheets, because the page shows two things: a roll-up per item, and who is
actually holding the stock.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

# Excel number formats. Rupees are written with the symbol in the format rather
# than in the value, so the cell stays a number.
MONEY = '"₹"#,##0.00'
# Stock is fractional (2.5 Kg) but usually whole, so trailing zeros are hidden.
QUANTITY = "#,##0.###"

HEADER_FILL = PatternFill("solid", fgColor="1F5C3A")
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
# Malayalam needs a font that actually has the glyphs. Nirmala UI ships with
# Windows, which is what the office uses; Excel falls back sensibly elsewhere.
MALAYALAM_FONT = Font(name="Nirmala UI", size=11)
THIN = Side(style="thin", color="D0D7D2")
CELL_BORDER = Border(bottom=THIN)

# Generous but bounded. Excel's own autofit is not available to a writer, so
# widths are measured from the content and then capped, which keeps a long
# note from pushing every other column off the screen.
MIN_WIDTH = 10
MAX_WIDTH = 42


@dataclass(frozen=True)
class Column:
    """One column: its heading, where the value comes from, how it displays."""

    heading: str
    key: str
    number_format: str | None = None
    malayalam: bool = False
    width: int | None = None


ITEM_COLUMNS: tuple[Column, ...] = (
    Column("Item", "item_name"),
    Column("Item (Malayalam)", "item_name_ml", malayalam=True),
    Column("Section", "section"),
    Column("Unit", "unit_name"),
    Column("Total stock", "total_stock", number_format=QUANTITY),
    Column("Sellers", "seller_count", number_format="0"),
    Column("Average listed price", "avg_listed_price", number_format=MONEY),
    Column("Average sold price", "avg_sold_price", number_format=MONEY),
)

SELLER_COLUMNS: tuple[Column, ...] = (
    Column("Item", "item_name"),
    Column("Item (Malayalam)", "item_name_ml", malayalam=True),
    Column("Section", "section"),
    Column("Seller", "seller_name"),
    Column("Seller type", "seller_type"),
    Column("Stock", "stock_qty", number_format=QUANTITY),
    Column("Unit", "unit_name"),
    Column("Price", "price", number_format=MONEY),
)


def _tidy_section(slug: str) -> str:
    """"fruits-vegetables" reads as "Fruits vegetables" to a person."""
    return (slug or "").replace("-", " ").strip().capitalize()


def _number(value) -> float | None:
    """A Decimal as something Excel stores as a number, or None for blank."""
    if value is None or value == "":
        return None
    return float(Decimal(str(value)))


def _write_sheet(sheet: Worksheet, columns: tuple[Column, ...], rows: list[dict]) -> None:
    """Write one sheet: header, data, formatting, filter, frozen header."""
    for index, column in enumerate(columns, start=1):
        cell = sheet.cell(row=1, column=index, value=column.heading)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(vertical="center", wrap_text=False)

    widths = [len(column.heading) for column in columns]

    for row_index, row in enumerate(rows, start=2):
        for col_index, column in enumerate(columns, start=1):
            value = row.get(column.key)
            if column.number_format is not None:
                value = _number(value)
            cell = sheet.cell(row=row_index, column=col_index, value=value)
            cell.border = CELL_BORDER
            if column.number_format is not None:
                cell.number_format = column.number_format
            if column.malayalam:
                cell.font = MALAYALAM_FONT
            shown = "" if value is None else str(value)
            widths[col_index - 1] = max(widths[col_index - 1], len(shown))

    for index, column in enumerate(columns, start=1):
        width = column.width or min(max(widths[index - 1] + 3, MIN_WIDTH), MAX_WIDTH)
        sheet.column_dimensions[get_column_letter(index)].width = width

    sheet.freeze_panes = "A2"
    # The filter covers exactly the data, so sorting can never drag the header
    # into the rows or leave a stray cell behind.
    last_column = get_column_letter(len(columns))
    last_row = max(len(rows) + 1, 2)
    sheet.auto_filter.ref = f"A1:{last_column}{last_row}"

    sheet.sheet_view.showGridLines = False
    sheet.print_title_rows = "1:1"


def _rows_by_item(inventory: list[dict]) -> list[dict]:
    return [
        {
            "item_name": item["item_name"],
            "item_name_ml": item["item_name_ml"],
            "section": _tidy_section(item["section"]),
            "unit_name": item["unit_name"],
            "total_stock": item["total_stock"],
            "seller_count": item["seller_count"],
            "avg_listed_price": item["avg_listed_price"],
            "avg_sold_price": item["avg_sold_price"],
        }
        for item in inventory
    ]


def _rows_by_seller(inventory: list[dict]) -> list[dict]:
    rows = []
    for item in inventory:
        for seller in item["sellers"]:
            rows.append(
                {
                    "item_name": item["item_name"],
                    "item_name_ml": item["item_name_ml"],
                    "section": _tidy_section(item["section"]),
                    "seller_name": seller["seller_name"],
                    "seller_type": (
                        "Agricultural office" if seller["is_department"] else "Farmer"
                    ),
                    "stock_qty": seller["stock_qty"],
                    "unit_name": seller["unit_name"],
                    "price": seller["price"],
                }
            )
    return rows


def build_inventory_workbook(inventory: list[dict], *, on: date) -> bytes:
    """The inventory as a .xlsx file, ready to send.

    `inventory` is exactly what the Inventory page is given, so the workbook and
    the screen can never disagree about what is in stock.
    """
    workbook = Workbook()

    # Workbook() opens with one sheet already made; renaming it rather than
    # adding a second avoids shipping an empty "Sheet" nobody asked for.
    by_item = workbook.active
    by_item.title = "Stock by item"
    _write_sheet(by_item, ITEM_COLUMNS, _rows_by_item(inventory))

    by_seller = workbook.create_sheet("Stock by seller")
    _write_sheet(by_seller, SELLER_COLUMNS, _rows_by_seller(inventory))

    # The date belongs to the document, not to a cell: printed on the page and
    # recorded in the file's properties, so the grid stays pure data.
    printed = on.strftime("%d %B %Y")
    for sheet in (by_item, by_seller):
        sheet.oddHeader.left.text = "Eco-Shop inventory"
        sheet.oddHeader.right.text = f"As at {printed}"
        sheet.oddFooter.left.text = "C/o Makkaraparamba Agricultural Office"
        sheet.oddFooter.right.text = "Page &P of &N"

    workbook.properties.title = "Eco-Shop inventory"
    workbook.properties.subject = f"Live stock as at {printed}"
    workbook.properties.creator = "Eco-Shop"

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
