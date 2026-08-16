"""The inventory Excel file the department files away.

Checked by opening the workbook that is actually produced, because "it
downloaded" is not the same as "it opens cleanly and the numbers add up". The
department uses these for documentation and analysis, so the things that get
tested here are the things that make a spreadsheet usable: numbers stored as
numbers, a header row that sorting cannot break, blanks where a value is
genuinely unknown, and no stray content.
"""

from __future__ import annotations

from decimal import Decimal
from io import BytesIO

from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Role, User
from apps.catalogue.models import CatalogueItem, Section, Unit
from apps.orders.models import Fulfilment, Order, OrderItem, PaymentMode

from .models import Listing, ListingStatus


class InventoryExcelTests(APITestCase):
    def setUp(self):
        self.controller = User.objects.create_user(
            phone="9000000001", role=Role.PRIMARY_CONTROLLER, password="pass12",
            name="Officer",
        )
        self.farmer = User.objects.create_user(
            phone="9000000002", role=Role.FARMER, password="pass12", name="Ravi Kumar"
        )
        self.customer = User.objects.create_customer(
            phone="9000000004", password="pass12"
        )
        self.unit = Unit.objects.create(name="Kg", created_by=self.controller)
        section = Section.objects.get(slug="fruits-vegetables")

        self.tomato = CatalogueItem.objects.create(
            section=section, name_en="Tomato", name_ml="തക്കാളി",
            default_unit=self.unit, created_by=self.controller,
        )
        self.amaranth = CatalogueItem.objects.create(
            section=section, name_en="Amaranthus", name_ml="ചീര",
            default_unit=self.unit, created_by=self.controller,
        )
        # Two sellers on one item, so the per-seller sheet has something to say,
        # and one of them is the department's own stock.
        self.farmer_listing = self._listing(self.tomato, self.farmer, "30.00", "12.5")
        self._listing(self.tomato, self.controller, "32.00", "8", department=True)
        self._listing(self.amaranth, self.farmer, "25.00", "4")

    def _listing(self, item, seller, price, stock, department=False):
        return Listing.objects.create(
            catalogue_item=item, seller=seller, unit=self.unit,
            proposed_price=Decimal(price), approved_price=Decimal(price),
            stock_qty=Decimal(stock), status=ListingStatus.LIVE,
            is_department=department,
        )

    def _download(self):
        return self.client.get(reverse("listings:listing-inventory-excel"))

    def _workbook(self):
        self.client.force_authenticate(self.controller)
        resp = self._download()
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        return load_workbook(BytesIO(resp.content))

    @staticmethod
    def _column(sheet, heading: str) -> int:
        return [c.value for c in sheet[1]].index(heading) + 1

    # --- It is a real spreadsheet -------------------------------------

    def test_it_is_served_as_an_excel_file(self):
        self.client.force_authenticate(self.controller)
        resp = self._download()
        self.assertEqual(
            resp["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        self.assertIn("attachment;", resp["Content-Disposition"])
        self.assertIn(".xlsx", resp["Content-Disposition"])

    def test_the_filename_carries_the_date(self):
        self.client.force_authenticate(self.controller)
        resp = self._download()
        stamp = timezone.localdate().strftime("%Y-%m-%d")
        self.assertIn(f"eco-shop-inventory-{stamp}.xlsx", resp["Content-Disposition"])

    def test_it_opens_and_has_exactly_the_two_expected_sheets(self):
        """No leftover empty sheet from the workbook being created."""
        book = self._workbook()
        self.assertEqual(book.sheetnames, ["Stock by item", "Stock by seller"])

    # --- The numbers are numbers --------------------------------------

    def test_stock_and_prices_are_numbers_not_text(self):
        """Text that looks like money will not add up, which is the commonest
        way an export like this wastes somebody's afternoon."""
        sheet = self._workbook()["Stock by item"]
        stock_col = self._column(sheet, "Total stock")
        price_col = self._column(sheet, "Average listed price")

        for row in range(2, sheet.max_row + 1):
            self.assertIsInstance(
                sheet.cell(row=row, column=stock_col).value, (int, float)
            )
            self.assertIsInstance(
                sheet.cell(row=row, column=price_col).value, (int, float)
            )

    def test_the_stock_figure_matches_the_page(self):
        sheet = self._workbook()["Stock by item"]
        col = self._column(sheet, "Total stock")
        rows = {
            sheet.cell(row=r, column=1).value: sheet.cell(row=r, column=col).value
            for r in range(2, sheet.max_row + 1)
        }
        # 12.5 Kg from the farmer plus 8 Kg from the office.
        self.assertEqual(rows["Tomato"], 20.5)
        self.assertEqual(rows["Amaranthus"], 4)

    def test_money_columns_carry_a_currency_format(self):
        sheet = self._workbook()["Stock by item"]
        col = self._column(sheet, "Average listed price")
        self.assertIn("₹", sheet.cell(row=2, column=col).number_format)

    def test_an_item_never_sold_leaves_the_cell_blank(self):
        """Not a dash and not zero: a zero would drag an average down."""
        sheet = self._workbook()["Stock by item"]
        col = self._column(sheet, "Average sold price")
        for row in range(2, sheet.max_row + 1):
            self.assertIsNone(sheet.cell(row=row, column=col).value)

    def test_the_average_sold_price_appears_once_something_sells(self):
        order = Order.objects.create(
            customer=self.customer, payment_mode=PaymentMode.COD_CASH,
            total=Decimal("60.00"),
        )
        fulfilment = Fulfilment.objects.create(order=order, seller=self.farmer)
        OrderItem.objects.create(
            fulfilment=fulfilment, listing=self.farmer_listing, qty=Decimal("2"),
            unit_price_at_purchase=Decimal("30.00"), line_total=Decimal("60.00"),
        )

        sheet = self._workbook()["Stock by item"]
        col = self._column(sheet, "Average sold price")
        by_name = {
            sheet.cell(row=r, column=1).value: sheet.cell(row=r, column=col).value
            for r in range(2, sheet.max_row + 1)
        }
        self.assertEqual(by_name["Tomato"], 30.0)
        self.assertIsNone(by_name["Amaranthus"])

    # --- Clean to work with -------------------------------------------

    def test_the_header_is_row_one_and_data_starts_at_row_two(self):
        """Nothing above the header, or sorting and pivot tables break."""
        book = self._workbook()
        for name in book.sheetnames:
            sheet = book[name]
            self.assertTrue(all(cell.value for cell in sheet[1]))
            self.assertIsNotNone(sheet.cell(row=2, column=1).value)

    def test_every_sheet_is_filterable_and_the_header_stays_put(self):
        book = self._workbook()
        for name in book.sheetnames:
            sheet = book[name]
            self.assertEqual(sheet.freeze_panes, "A2")
            self.assertIsNotNone(sheet.auto_filter.ref)

    def test_the_filter_covers_the_data_and_nothing_more(self):
        sheet = self._workbook()["Stock by seller"]
        self.assertEqual(sheet.auto_filter.ref, f"A1:H{sheet.max_row}")

    def test_there_are_no_blank_rows(self):
        book = self._workbook()
        for name in book.sheetnames:
            sheet = book[name]
            for row in sheet.iter_rows(min_row=1, max_row=sheet.max_row):
                self.assertTrue(
                    any(cell.value is not None for cell in row),
                    f"blank row in {name}",
                )

    def test_columns_are_wide_enough_to_read(self):
        """A column of hashes is the other classic way one of these is useless."""
        sheet = self._workbook()["Stock by item"]
        for index, cell in enumerate(sheet[1], start=1):
            letter = sheet.cell(row=1, column=index).column_letter
            width = sheet.column_dimensions[letter].width
            self.assertGreaterEqual(width, len(str(cell.value)))

    # --- Content ------------------------------------------------------

    def test_the_malayalam_name_survives_the_round_trip(self):
        sheet = self._workbook()["Stock by item"]
        names = {sheet.cell(row=r, column=2).value for r in range(2, sheet.max_row + 1)}
        self.assertIn("തക്കാളി", names)
        self.assertIn("ചീര", names)

    def test_the_seller_sheet_has_one_row_per_listing(self):
        sheet = self._workbook()["Stock by seller"]
        self.assertEqual(sheet.max_row, 1 + 3)

    def test_the_office_is_named_as_the_office_not_as_a_farmer(self):
        sheet = self._workbook()["Stock by seller"]
        col = self._column(sheet, "Seller type")
        kinds = {sheet.cell(row=r, column=col).value for r in range(2, sheet.max_row + 1)}
        self.assertEqual(kinds, {"Farmer", "Agricultural office"})

    def test_the_section_reads_as_words_not_a_slug(self):
        sheet = self._workbook()["Stock by item"]
        self.assertEqual(sheet.cell(row=2, column=3).value, "Fruits vegetables")

    def test_an_empty_inventory_still_produces_a_valid_file(self):
        """Opening a broken file is worse than opening an empty one."""
        Listing.objects.update(status=ListingStatus.PULLED)
        book = self._workbook()
        for name in book.sheetnames:
            sheet = book[name]
            self.assertTrue(all(cell.value for cell in sheet[1]))
            self.assertEqual(sheet.max_row, 1)
            self.assertIsNotNone(sheet.auto_filter.ref)

    def test_the_file_and_the_page_agree(self):
        """Same source, so the spreadsheet somebody files can never disagree
        with the screen they were looking at when they pressed the button."""
        self.client.force_authenticate(self.controller)
        page = self.client.get(reverse("listings:listing-inventory")).data
        sheet = self._workbook()["Stock by item"]
        col = self._column(sheet, "Total stock")

        self.assertEqual(sheet.max_row - 1, len(page))
        from_page = {row["item_name"]: float(row["total_stock"]) for row in page}
        from_file = {
            sheet.cell(row=r, column=1).value: sheet.cell(row=r, column=col).value
            for r in range(2, sheet.max_row + 1)
        }
        self.assertEqual(from_page, from_file)

    # --- Who may take it ----------------------------------------------

    def test_a_farmer_cannot_download_the_inventory(self):
        self.client.force_authenticate(self.farmer)
        self.assertEqual(self._download().status_code, status.HTTP_403_FORBIDDEN)

    def test_a_customer_cannot_download_the_inventory(self):
        self.client.force_authenticate(self.customer)
        self.assertEqual(self._download().status_code, status.HTTP_403_FORBIDDEN)

    def test_a_signed_out_visitor_cannot_download_the_inventory(self):
        self.assertEqual(self._download().status_code, status.HTTP_401_UNAUTHORIZED)
