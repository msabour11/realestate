# Copyright (c) 2025, CodeNextAI.com and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils.nestedset import NestedSet


class Property(NestedSet):
    """Tree-structured property master record.

    Properties use Frappe's NestedSet to support hierarchical structures
    (e.g. Building → Floor → Wing). Each property may have multiple
    Property Unit children.
    """

    nsm_parent_field = "parent_property"

    def validate(self):
        """Ensure data integrity on save."""
        self.validate_parent()

    def validate_parent(self):
        """Prevent circular parent references."""
        if self.parent_property and self.parent_property == self.name:
            frappe.throw(
                _("A property cannot be its own parent."),
                title=_("Invalid Parent Property"),
            )

    def on_trash(self):
        """Prevent deletion if property units still reference this property."""
        linked_units = frappe.db.count(
            "Property Unit", {"property": self.name}
        )
        if linked_units:
            frappe.throw(
                _(
                    "Cannot delete Property {0} because {1} Property Unit(s) "
                    "are linked to it. Please reassign or delete the units first."
                ).format(frappe.bold(self.name), linked_units),
                title=_("Linked Records Exist"),
            )
        super().on_trash()
