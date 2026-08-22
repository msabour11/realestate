# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

"""Remove the custom 'Real Estate Project' DocType.

This DocType was replaced by extending the standard ERPNext 'Project' DocType
with custom fields (is_real_estate_project, etc.) for better integration.
"""

import frappe


def execute():
    if not frappe.db.exists("DocType", "Real Estate Project"):
        return

    try:
        frappe.db.sql("DROP TABLE IF EXISTS `tabReal Estate Project`")
        frappe.db.sql("DELETE FROM `tabDocType` WHERE name = 'Real Estate Project'")
        frappe.db.sql("DELETE FROM `tabDocField` WHERE parent = 'Real Estate Project'")
        frappe.db.sql("DELETE FROM `tabDocPerm` WHERE parent = 'Real Estate Project'")
        frappe.db.sql("DELETE FROM `tabCustom Field` WHERE dt = 'Real Estate Project'")
        frappe.db.sql(
            "DELETE FROM `tabProperty Setter` WHERE doc_type = 'Real Estate Project'"
        )
        frappe.db.commit()
    except Exception:
        frappe.log_error("Failed to remove Real Estate Project DocType")
