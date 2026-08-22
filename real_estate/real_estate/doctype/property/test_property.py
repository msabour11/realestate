# Copyright (c) 2025, CodeNextAI.com and contributors
# For license information, please see license.txt

"""Tests for the Property DocType.

Covers:
- NestedSet tree structure
- Circular parent validation
- on_trash guard for linked units
"""

import frappe
from frappe.tests.utils import FrappeTestCase


class TestProperty(FrappeTestCase):

    def _make_property(self, **kwargs):
        defaults = {
            "doctype": "Property",
            "property_name": "_Test Property",
        }
        defaults.update(kwargs)
        return frappe.get_doc(defaults)

    def test_property_creation(self):
        """A property should save successfully."""
        prop = self._make_property(property_name="_Test Prop Create")
        prop.insert(ignore_permissions=True)
        self.assertTrue(prop.name)

    def test_circular_parent_blocked(self):
        """A property cannot be its own parent."""
        prop = self._make_property(property_name="_Test Prop Circular")
        prop.insert(ignore_permissions=True)

        prop.parent_property = prop.name
        self.assertRaises(frappe.ValidationError, prop.save)

    def test_on_trash_with_linked_units(self):
        """Cannot delete a property that has linked Property Units."""
        prop = self._make_property(property_name="_Test Prop Trash")
        prop.insert(ignore_permissions=True)

        # Create a linked unit
        if not frappe.db.exists(
            "Property Unit", {"unit_id": "_TEST-PROP-TRASH-UNIT"}
        ):
            unit = frappe.get_doc(
                {
                    "doctype": "Property Unit",
                    "unit_id": "_TEST-PROP-TRASH-UNIT",
                    "unit_name": "Trash Test Unit",
                    "property": prop.name,
                    "status": "Available",
                    "sale_price": 100000,
                }
            )
            unit.insert(ignore_permissions=True)

        self.assertRaises(
            frappe.ValidationError,
            frappe.delete_doc,
            "Property",
            prop.name,
        )
