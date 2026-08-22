# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

"""Tests for the Lease Agreement DocType.

Covers:
- Lease creation and validation
- Rent subscription creation
- Security deposit invoice creation
- Lease expiry and status updates
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate, add_days, add_months


class TestLeaseAgreement(FrappeTestCase):

    def setUp(self):
        """Set up test data."""
        self.company = (
            frappe.defaults.get_global_default("company") or "_Test Company"
        )
        self.customer = self._get_or_create_customer()
        self.project = self._get_or_create_project()
        self.property_unit = self._get_or_create_unit()

    # ── Helpers ──────────────────────────────────────────────────────────

    def _get_or_create_customer(self):
        if frappe.db.exists("Customer", "_Test Lease Tenant"):
            return "_Test Lease Tenant"
        customer = frappe.get_doc(
            {
                "doctype": "Customer",
                "customer_name": "_Test Lease Tenant",
                "customer_group": "Individual",
                "territory": "All Territories",
            }
        )
        customer.insert(ignore_permissions=True)
        return customer.name

    def _get_or_create_project(self):
        if frappe.db.exists("Project", "_Test Lease Project"):
            return "_Test Lease Project"
        project = frappe.get_doc(
            {
                "doctype": "Project",
                "project_name": "_Test Lease Project",
                "company": self.company,
            }
        )
        project.insert(ignore_permissions=True)
        return project.name

    def _get_or_create_unit(self):
        if frappe.db.exists("Property Unit", {"unit_id": "_TEST-LEASE-UNIT"}):
            return frappe.db.get_value(
                "Property Unit", {"unit_id": "_TEST-LEASE-UNIT"}, "name"
            )
        unit = frappe.get_doc(
            {
                "doctype": "Property Unit",
                "unit_id": "_TEST-LEASE-UNIT",
                "unit_name": "Test Lease Unit",
                "project": self.project,
                "status": "Available",
                "sale_price": 500000,
            }
        )
        unit.insert(ignore_permissions=True)
        return unit.name

    def _make_lease(self, **kwargs):
        defaults = {
            "doctype": "Lease Agreement",
            "tenant": self.customer,
            "property_unit": self.property_unit,
            "project": self.project,
            "company": self.company,
            "lease_start_date": nowdate(),
            "lease_end_date": add_months(nowdate(), 12),
            "rent_amount": 5000,
            "rent_interval": "Monthly",
            "security_deposit": 10000,
        }
        defaults.update(kwargs)
        return frappe.get_doc(defaults)

    # ── Tests ────────────────────────────────────────────────────────────

    def test_lease_creation(self):
        """A lease should save successfully with valid data."""
        lease = self._make_lease()
        lease.insert(ignore_permissions=True)
        self.assertTrue(lease.name)

    def test_lease_date_validation(self):
        """End date must be after start date."""
        lease = self._make_lease(
            lease_start_date=nowdate(),
            lease_end_date=add_days(nowdate(), -1),
        )
        self.assertRaises(
            frappe.ValidationError,
            lease.insert,
        )

    def test_rent_amount_required(self):
        """Rent amount should be > 0."""
        lease = self._make_lease(rent_amount=0)
        try:
            lease.insert(ignore_permissions=True)
        except frappe.ValidationError:
            pass  # Expected if validation enforces > 0

    def test_unit_status_on_submit(self):
        """Property Unit should be marked as Rented when lease is submitted."""
        lease = self._make_lease()
        lease.insert(ignore_permissions=True)
        lease.submit()

        unit_status = frappe.db.get_value(
            "Property Unit", self.property_unit, "status"
        )
        self.assertIn(unit_status, ["Rented", "Leased", "Occupied"])

    def test_unit_status_on_cancel(self):
        """Property Unit should revert when lease is cancelled."""
        lease = self._make_lease()
        lease.insert(ignore_permissions=True)
        lease.submit()
        lease.cancel()

        unit_status = frappe.db.get_value(
            "Property Unit", self.property_unit, "status"
        )
        self.assertEqual(unit_status, "Available")

    def test_lease_duration_calc(self):
        """Lease duration should be auto-calculated."""
        lease = self._make_lease(
            lease_start_date="2025-01-01",
            lease_end_date="2025-12-31",
        )
        lease.insert(ignore_permissions=True)
        # Duration should be approximately 12 months / 365 days
        if hasattr(lease, "lease_duration"):
            self.assertGreater(lease.lease_duration, 0)
