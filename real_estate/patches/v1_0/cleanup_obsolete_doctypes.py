# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

"""Remove obsolete DocTypes that were replaced during the v1.0 architecture refactor.

Removes: Sales Commission, Commission Structure, Property Sale Payment Schedule,
Payment Plan, Payment Plan Detail, Commission Payment Entry.
Also updates payment_type_re options on Sales Invoice custom field.
"""

import frappe


def execute():
    _cleanup_obsolete_doctypes()
    _update_payment_type_options()


def _cleanup_obsolete_doctypes():
    doctypes_to_remove = [
        "Sales Commission",
        "Commission Structure",
        "Property Sale Payment Schedule",
        "Payment Plan",
        "Payment Plan Detail",
        "Commission Payment Entry",
    ]

    for dt in doctypes_to_remove:
        if not frappe.db.exists("DocType", dt):
            continue

        try:
            frappe.db.sql("DELETE FROM `tabDocField` WHERE parent = %s", dt)
            frappe.db.sql("DELETE FROM `tabDocPerm` WHERE parent = %s", dt)
            frappe.db.sql("DELETE FROM `tabCustom Field` WHERE dt = %s", dt)
            frappe.db.sql("DELETE FROM `tabProperty Setter` WHERE doc_type = %s", dt)
            frappe.db.sql("DELETE FROM `tabDocType` WHERE name = %s", dt)
            frappe.db.sql_ddl(f"DROP TABLE IF EXISTS `tab{dt}`")
            frappe.db.commit()
        except Exception:
            frappe.log_error(f"Failed to cleanup DocType: {dt}")


def _update_payment_type_options():
    if frappe.db.exists("Custom Field", "Sales Invoice-payment_type_re"):
        frappe.db.set_value(
            "Custom Field",
            "Sales Invoice-payment_type_re",
            "options",
            "\nProperty Sale\nBooking\nDown Payment\nInstallment\nHandover\nPost Handover\nRent\nMaintenance\nOther",
        )
        frappe.db.commit()
