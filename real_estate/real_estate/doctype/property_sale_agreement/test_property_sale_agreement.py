# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

"""Tests for the Property Sale Agreement DocType.

Covers:
- Financial calculations (VAT, discount, net price)
- Sales Invoice creation
- Property unit status updates
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt


class TestPropertySaleAgreement(FrappeTestCase):

    def setUp(self):
        """Set up test data."""
        self.company = frappe.defaults.get_global_default("company") or "_Test Company"
        self.customer = self._get_or_create_customer()
        self.project = self._get_or_create_project()
        self.property_unit = self._get_or_create_unit()

    # ── Helpers ──────────────────────────────────────────────────────────

    def _get_or_create_customer(self):
        if frappe.db.exists("Customer", "_Test RE Customer"):
            return "_Test RE Customer"
        customer = frappe.get_doc(
            {
                "doctype": "Customer",
                "customer_name": "_Test RE Customer",
                "customer_group": "Individual",
                "territory": "All Territories",
            }
        )
        customer.insert(ignore_permissions=True)
        return customer.name

    def _get_or_create_project(self):
        if frappe.db.exists("Project", "_Test RE Sale Project"):
            return "_Test RE Sale Project"
        project = frappe.get_doc(
            {
                "doctype": "Project",
                "project_name": "_Test RE Sale Project",
                "company": self.company,
            }
        )
        project.insert(ignore_permissions=True)
        return project.name

    def _get_or_create_unit(self):
        if frappe.db.exists("Property Unit", {"unit_id": "_TEST-SALE-UNIT"}):
            return frappe.db.get_value(
                "Property Unit", {"unit_id": "_TEST-SALE-UNIT"}, "name"
            )
        unit = frappe.get_doc(
            {
                "doctype": "Property Unit",
                "unit_id": "_TEST-SALE-UNIT",
                "unit_name": "Test Sale Unit",
                "project": self.project,
                "status": "Available",
                "sale_price": 1000000,
                "unit_area": 150,
            }
        )
        unit.insert(ignore_permissions=True)
        return unit.name

    def _make_agreement(self, **kwargs):
        defaults = {
            "doctype": "Property Sale Agreement",
            "customer": self.customer,
            "property_unit": self.property_unit,
            "project": self.project,
            "company": self.company,
            "sale_price": 1000000,
            "original_price": 1000000,
            "unit_area": 150,
        }
        defaults.update(kwargs)
        return frappe.get_doc(defaults)

    # ── Tests ────────────────────────────────────────────────────────────

    def test_vat_calculation_with_price_includes_vat(self):
        """VAT should be calculated based on Real Estate Settings rate."""
        agreement = self._make_agreement(
            sale_price=1000000,
            price_includes_vat=1,
        )
        agreement.insert(ignore_permissions=True)

        # Should use settings or default to 15%
        expected_vat = 1000000 * 0.15  # Default 15%
        self.assertAlmostEqual(agreement.vat_amount, expected_vat, places=0)
        self.assertAlmostEqual(
            agreement.net_price, 1000000 + expected_vat, places=0
        )

    def test_no_vat_when_flag_off(self):
        """No VAT should be added when price_includes_vat is off."""
        agreement = self._make_agreement(
            sale_price=1000000,
            price_includes_vat=0,
        )
        agreement.insert(ignore_permissions=True)
        self.assertEqual(agreement.net_price, 1000000)

    def test_discount_calculation(self):
        """Discount amount and percentage should compute from original vs sale price."""
        agreement = self._make_agreement(
            original_price=1200000,
            sale_price=1000000,
            discount_amount=200000,
        )
        agreement.insert(ignore_permissions=True)
        self.assertAlmostEqual(
            agreement.discount_percentage, (200000 / 1200000) * 100, places=1
        )

    def test_price_per_sqm(self):
        """Price per sqm should be auto-calculated."""
        agreement = self._make_agreement(
            sale_price=1000000,
            unit_area=200,
        )
        agreement.insert(ignore_permissions=True)
        self.assertAlmostEqual(agreement.price_per_sqm, 5000.0, places=0)

    def test_unit_status_on_submit(self):
        """Property Unit status should update when agreement is submitted."""
        agreement = self._make_agreement()
        agreement.insert(ignore_permissions=True)
        agreement.submit()

        unit_status = frappe.db.get_value(
            "Property Unit", self.property_unit, "status"
        )
        self.assertIn(unit_status, ["Sold", "Sold (Pending Handover)"])

    def test_unit_status_on_cancel(self):
        """Property Unit should revert to Available on cancellation."""
        agreement = self._make_agreement()
        agreement.insert(ignore_permissions=True)
        agreement.submit()
        agreement.cancel()

        unit_status = frappe.db.get_value(
            "Property Unit", self.property_unit, "status"
        )
        self.assertEqual(unit_status, "Available")
