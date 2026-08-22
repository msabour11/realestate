import frappe
from frappe.utils import getdate


def execute(filters=None):
    filters = filters or {}
    start_date = filters.get("from_date")
    end_date = filters.get("to_date")

    if start_date and end_date and getdate(start_date) > getdate(end_date):
        frappe.throw("From Date must be before To Date")

    columns = [
        {"label": "Lease", "fieldname": "lease", "fieldtype": "Link", "options": "Lease Agreement", "width": 150},
        {"label": "Tenant", "fieldname": "tenant", "fieldtype": "Link", "options": "Customer", "width": 180},
        {"label": "Property", "fieldname": "property", "fieldtype": "Link", "options": "Property", "width": 180},
        {"label": "Unit", "fieldname": "unit", "fieldtype": "Link", "options": "Property Unit", "width": 160},
        {"label": "Lease End Date", "fieldname": "lease_end_date", "fieldtype": "Date", "width": 130},
        {"label": "Status", "fieldname": "status", "fieldtype": "Data", "width": 110},
    ]

    conditions = {"docstatus": 1}
    if start_date:
        conditions.setdefault("lease_end_date", [">=", start_date])
    if end_date:
        if "lease_end_date" in conditions:
            conditions["lease_end_date"].append(["<=", end_date])
        else:
            conditions["lease_end_date"] = ["<=", end_date]

    data = get_leases(start_date, end_date)
    return columns, data


def get_leases(start_date=None, end_date=None):
    filters = {"docstatus": 1}
    if start_date:
        filters.setdefault("lease_end_date", (">=", start_date))
    if end_date:
        filters["lease_end_date"] = filters.get("lease_end_date", [])
        if isinstance(filters["lease_end_date"], tuple):
            filters["lease_end_date"] = [filters["lease_end_date"]]
        filters["lease_end_date"].append(("<=", end_date))

    if "lease_end_date" in filters and isinstance(filters["lease_end_date"], list):
        lease_filter = []
        for condition in filters["lease_end_date"]:
            lease_filter.append(condition)
        filters["lease_end_date"] = tuple(lease_filter)

    leases = frappe.get_all(
        "Lease Agreement",
        filters=filters,
        fields=[
            "name",
            "tenant",
            "property",
            "property_unit",
            "lease_end_date",
            "status",
        ],
        order_by="lease_end_date asc",
    )

    rows = []
    for lease in leases:
        rows.append(
            {
                "lease": lease.name,
                "tenant": lease.tenant,
                "property": lease.property,
                "unit": lease.property_unit,
                "lease_end_date": lease.lease_end_date,
                "status": lease.status,
            }
        )

    return rows
