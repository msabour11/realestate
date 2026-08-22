# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

"""Centralized permission utilities for the Real Estate app.

All financial document creation (Journal Entry, Sales Invoice, Purchase Invoice,
Payment Entry) must route through these helpers to ensure proper access control
even when called from whitelisted methods.
"""

import frappe
from frappe import _


def check_create_permission(doctype: str) -> None:
    """Verify the current user has permission to create a document.

    Raises frappe.PermissionError if the user lacks 'create' permission
    on the given DocType.
    """
    if not frappe.has_permission(doctype, "create"):
        frappe.throw(
            _("You do not have permission to create {0}").format(_(doctype)),
            frappe.PermissionError,
        )


def check_submit_permission(doctype: str) -> None:
    """Verify the current user has permission to submit a document."""
    if not frappe.has_permission(doctype, "submit"):
        frappe.throw(
            _("You do not have permission to submit {0}").format(_(doctype)),
            frappe.PermissionError,
        )


def check_cancel_permission(doctype: str) -> None:
    """Verify the current user has permission to cancel a document."""
    if not frappe.has_permission(doctype, "cancel"):
        frappe.throw(
            _("You do not have permission to cancel {0}").format(_(doctype)),
            frappe.PermissionError,
        )
