# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

"""Migrate data from custom 'Real Estate Project' DocType to standard ERPNext 'Project'.

Maps all fields and updates linked documents (Property Unit, Sale Agreement,
Unit Booking, Sales Invoice) to reference the new Project record.
"""

import frappe


STATUS_MAP = {
    "Planning": "Open",
    "Under Construction": "Open",
    "Ready": "Completed",
    "Completed": "Completed",
    "On Hold": "Open",
    "Cancelled": "Cancelled",
}


def execute():
    if not frappe.db.table_exists("tabReal Estate Project"):
        return

    re_projects = frappe.db.sql(
        "SELECT * FROM `tabReal Estate Project`", as_dict=True
    )
    if not re_projects:
        return

    project_mapping = {}

    for re_proj in re_projects:
        try:
            if frappe.db.exists("Project", re_proj.name):
                project = frappe.get_doc("Project", re_proj.name)
            else:
                project = frappe.new_doc("Project")
                project.project_name = re_proj.get("project_name") or re_proj.name

            project.is_real_estate_project = 1
            project.company = re_proj.get("company")
            project.status = STATUS_MAP.get(re_proj.get("status"), "Open")
            project.expected_start_date = re_proj.get("start_date")
            project.expected_end_date = re_proj.get("expected_completion_date")

            # Real estate custom fields
            for field in (
                "re_project_type",
                "developer",
                "location",
                "city",
                "country",
                "total_area",
                "total_built_area",
                "number_of_floors",
                "number_of_buildings",
                "construction_progress",
            ):
                if hasattr(project, field) and re_proj.get(field):
                    setattr(project, field, re_proj.get(field))

            if hasattr(project, "expected_handover"):
                project.expected_handover = re_proj.get("expected_handover_date")

            # Financial summary fields
            for field in (
                "total_units",
                "available_units",
                "sold_units",
                "reserved_units",
                "total_project_value",
                "total_sales_value",
                "total_collected",
                "total_outstanding",
            ):
                if hasattr(project, field):
                    setattr(project, field, re_proj.get(field) or 0)

            if re_proj.get("description"):
                project.notes = re_proj.get("description")

            project.flags.ignore_permissions = True
            project.flags.ignore_links = True
            project.save()

            project_mapping[re_proj.name] = project.name
        except Exception:
            frappe.log_error(f"Failed to migrate project: {re_proj.name}")

    frappe.db.commit()

    _update_linked_documents(project_mapping)


def _update_linked_documents(project_mapping: dict):
    """Update all child documents to reference the new Project name."""
    if not project_mapping:
        return

    tables_and_fields = [
        ("tabProperty Unit", "project"),
        ("tabProperty Sale Agreement", "project"),
        ("tabUnit Booking", "project"),
    ]

    for table, field in tables_and_fields:
        if not frappe.db.table_exists(table):
            continue
        for old_name, new_name in project_mapping.items():
            frappe.db.sql(
                f"UPDATE `{table}` SET `{field}` = %s WHERE `{field}` = %s",
                (new_name, old_name),
            )

    # Sales Invoice has both standard and custom project fields
    if frappe.db.table_exists("tabSales Invoice"):
        for old_name, new_name in project_mapping.items():
            frappe.db.sql(
                """UPDATE `tabSales Invoice`
                   SET real_estate_project = %s, project = %s
                   WHERE real_estate_project = %s""",
                (new_name, new_name, old_name),
            )

    frappe.db.commit()
