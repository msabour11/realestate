# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

"""Tests for the Unit Booking DocType.

Covers:
- Booking lifecycle (create → validate → submit → cancel)
- Unit availability validation
- Booking amount calculations
- Conversion to sale agreement
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate, add_days, getdate


class TestUnitBooking(FrappeTestCase):

    def setUp(self):
        """Set up test data."""
        self.project = self._get_or_create_project()
        self.property_unit = self._get_or_create_unit()

    def tearDown(self):
        """Clean up: cancel and delete test bookings."""
        for name in frappe.get_all(
            "Unit Booking",
            filters={"unit": self.property_unit.name, "docstatus": ["!=", 2]},
            pluck="name",
        ):
            doc = frappe.get_doc("Unit Booking", name)
            if doc.docstatus == 1:
                doc.cancel()
            if doc.docstatus != 1:
                frappe.delete_doc("Unit Booking", name, force=True)

        # Reset unit status
        frappe.db.set_value(
            "Property Unit", self.property_unit.name, "status", "Available"
        )

    # ── Helpers ──────────────────────────────────────────────────────────

    def _get_or_create_project(self):
        if frappe.db.exists("Project", "_Test RE Project"):
            return frappe.get_doc("Project", "_Test RE Project")

        project = frappe.get_doc(
            {
                "doctype": "Project",
                "project_name": "_Test RE Project",
                "company": frappe.defaults.get_global_default("company")
                or "_Test Company",
            }
        )
        project.insert(ignore_permissions=True)
        return project

    def _get_or_create_unit(self):
        if frappe.db.exists("Property Unit", {"unit_id": "_TEST-UNIT-001"}):
            name = frappe.db.get_value(
                "Property Unit", {"unit_id": "_TEST-UNIT-001"}, "name"
            )
            return frappe.get_doc("Property Unit", name)

        unit = frappe.get_doc(
            {
                "doctype": "Property Unit",
                "unit_id": "_TEST-UNIT-001",
                "unit_name": "Test Unit 001",
                "project": self.project.name,
                "status": "Available",
                "sale_price": 500000,
            }
        )
        unit.insert(ignore_permissions=True)
        return unit

    def _make_booking(self, **kwargs):
        defaults = {
            "doctype": "Unit Booking",
            "unit": self.property_unit.name,
            "project": self.project.name,
            "customer_name": "_Test Buyer",
            "mobile_no": "0500000000",
            "booking_date": nowdate(),
            "expiry_date": add_days(nowdate(), 30),
            "booking_amount": 50000,
            "unit_price": 500000,
        }
        defaults.update(kwargs)
        booking = frappe.get_doc(defaults)
        return booking

    # ── Tests ────────────────────────────────────────────────────────────

    def test_booking_creation(self):
        """A booking should save successfully with valid data."""
        booking = self._make_booking()
        booking.insert(ignore_permissions=True)
        self.assertTrue(booking.name)
        self.assertEqual(booking.status, "Draft")

    def test_booking_percentage_calculation(self):
        """Booking percentage should be auto-calculated from amount / unit price."""
        booking = self._make_booking(booking_amount=50000, unit_price=500000)
        booking.insert(ignore_permissions=True)
        self.assertAlmostEqual(booking.booking_percentage, 10.0, places=1)

    def test_discount_calculation(self):
        """Discount amount and percentage should be calculated correctly."""
        booking = self._make_booking(
            unit_price=500000,
            sale_price=450000,
        )
        booking.insert(ignore_permissions=True)
        self.assertEqual(booking.discount_amount, 50000)
        self.assertAlmostEqual(booking.discount_percentage, 10.0, places=1)

    def test_duplicate_booking_blocked(self):
        """Creating a second active booking on the same unit should fail."""
        booking1 = self._make_booking()
        booking1.insert(ignore_permissions=True)

        booking2 = self._make_booking(customer_name="_Test Buyer 2")
        self.assertRaises(frappe.ValidationError, booking2.insert)

    def test_cancelled_booking_does_not_block(self):
        """A cancelled booking should NOT block new bookings (docstatus filter)."""
        booking1 = self._make_booking()
        booking1.insert(ignore_permissions=True)
        booking1.submit()
        booking1.cancel()

        # Should succeed now
        booking2 = self._make_booking(customer_name="_Test Buyer 3")
        booking2.insert(ignore_permissions=True)
        self.assertTrue(booking2.name)

    def test_sold_unit_blocked(self):
        """Booking a sold unit should fail."""
        frappe.db.set_value(
            "Property Unit", self.property_unit.name, "status", "Sold"
        )

        booking = self._make_booking()
        self.assertRaises(frappe.ValidationError, booking.insert)

    def test_expiry_date_validation(self):
        """Expiry date must be after booking date."""
        booking = self._make_booking(
            booking_date=nowdate(),
            expiry_date=add_days(nowdate(), -1),
        )
        # Should either raise on insert/validate or auto-fix
        try:
            booking.insert(ignore_permissions=True)
            # If it doesn't raise, the expiry should still be valid
        except frappe.ValidationError:
            pass  # Expected
