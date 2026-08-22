import frappe


def execute(filters=None):
    filters = filters or {}
    status = filters.get("status")

    columns = [
        {"label": "Property", "fieldname": "property", "fieldtype": "Link", "options": "Property", "width": 180},
        {"label": "Unit", "fieldname": "name", "fieldtype": "Link", "options": "Property Unit", "width": 150},
        {"label": "Status", "fieldname": "status", "fieldtype": "Data", "width": 120},
        {"label": "Unit Type", "fieldname": "unit_type", "fieldtype": "Data", "width": 140},
        {"label": "Market Rent", "fieldname": "market_rent", "fieldtype": "Currency", "width": 140},
        {"label": "Sale Price", "fieldname": "sale_price", "fieldtype": "Currency", "width": 140},
        {"label": "Current Tenant", "fieldname": "current_tenant", "fieldtype": "Link", "options": "Customer", "width": 180},
    ]

    conditions = {}
    if status:
        conditions["status"] = status

    data = frappe.db.get_all(
        "Property Unit",
        filters=conditions,
        fields=[
            "name",
            "property",
            "status",
            "unit_type",
            "market_rent",
            "sale_price",
            "current_tenant",
        ],
        order_by="property asc, name asc",
    )

    return columns, data
