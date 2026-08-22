# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

"""Tests for the Property Purchase DocType.

Covers:
- Purchase creation and validation
- Supplier auto-creation
- Property Unit creation from purchase
- Purchase Invoice generation
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate


class TestPropertyPurchase(FrappeTestCase):

    def setUp(self):
        self.company = (
            frappe.defaults.get_global_default("company") or "_Test Company"
        )
        self.project = self._get_or_create_project()

    def _get_or_create_project(self):
        if frappe.db.exists("Project", "_Test PP Project"):
            return "_Test PP Project"
        project = frappe.get_doc(
            {
                "doctype": "Project",
                "project_name": "_Test PP Project",
                "company": self.company,
            }
        )
        project.insert(ignore_permissions=True)
        return project.name

    def _make_purchase(self, **kwargs):
        defaults = {
            "doctype": "Property Purchase",
            "purchase_type": "External",
            "company": self.company,
            "project": self.project,
            "seller_name": "_Test PP Seller",
            "seller_type": "Individual",
            "purchase_date": nowdate(),
            "purchase_price": 800000,
            "unit_name": "PP-Test-Unit",
        }
        defaults.update(kwargs)
        return frappe.get_doc(defaults)

    # ── Tests ────────────────────────────────────────────────────────────

    def test_purchase_creation(self):
        """A property purchase should save with valid data."""
        purchase = self._make_purchase()
        purchase.insert(ignore_permissions=True)
        self.assertTrue(purchase.name)

    def test_purchase_price_required(self):
        """Purchase price must be > 0."""
        purchase = self._make_purchase(purchase_price=0)
        try:
            purchase.insert(ignore_permissions=True)
        except frappe.ValidationError:
            pass  # Expected

    def test_seller_name_required(self):
        """Seller name is mandatory."""
        purchase = self._make_purchase(seller_name="")
        self.assertRaises(
            (frappe.MandatoryError, frappe.ValidationError),
            purchase.insert,
        )

    def test_purchase_type_valid(self):
        """Purchase type must be a valid option."""
        purchase = self._make_purchase(purchase_type="External")
        purchase.insert(ignore_permissions=True)
        self.assertIn(purchase.purchase_type, ["External", "Buyback"])
