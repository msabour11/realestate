import frappe
from frappe.utils import add_days, add_months, get_first_day, get_last_day, getdate


def execute(filters=None):
    filters = filters or {}
    company = filters.get("company")
    posting_date = filters.get("posting_date")
    posting_date = getdate(posting_date) if posting_date else getdate()

    columns = [
        {"label": "Lease", "fieldname": "lease", "fieldtype": "Link", "options": "Lease Agreement", "width": 150},
        {"label": "Tenant", "fieldname": "tenant", "fieldtype": "Link", "options": "Customer", "width": 180},
        {"label": "Property", "fieldname": "property", "fieldtype": "Link", "options": "Property", "width": 180},
        {"label": "Unit", "fieldname": "unit", "fieldtype": "Link", "options": "Property Unit", "width": 160},
        {"label": "Lease Start", "fieldname": "lease_start_date", "fieldtype": "Date", "width": 110},
        {"label": "Lease End", "fieldname": "lease_end_date", "fieldtype": "Date", "width": 110},
        {"label": "Rent Amount", "fieldname": "rent_amount", "fieldtype": "Currency", "width": 130},
        {"label": "Billing Cycle", "fieldname": "rent_cycle", "fieldtype": "Data", "width": 120},
        {"label": "Period Start", "fieldname": "period_start", "fieldtype": "Date", "width": 110},
        {"label": "Period End", "fieldname": "period_end", "fieldtype": "Date", "width": 110},
    ]

    data = get_rent_roll_data(posting_date, company)

    return columns, data


def get_rent_roll_data(posting_date, company=None):
    filters = [
        ["Lease Agreement", "docstatus", "=", 1],
        ["Lease Agreement", "status", "=", "Active"],
        ["Lease Agreement", "lease_start_date", "<=", posting_date],
        ["Lease Agreement", "lease_end_date", ">=", posting_date],
    ]
    if company:
        filters.append(["Lease Agreement", "company", "=", company])

    leases = frappe.get_all(
        "Lease Agreement",
        filters=filters,
        fields=[
            "name",
            "tenant",
            "property_unit",
            "property",
            "lease_start_date",
            "lease_end_date",
            "rent_amount",
            "rent_cycle",
        ],
    )

    rows = []
    for lease in leases:
        period_start, period_end = get_period_range(posting_date, lease.rent_cycle)
        rows.append(
            {
                "lease": lease.name,
                "tenant": lease.tenant,
                "property": lease.property,
                "unit": lease.property_unit,
                "lease_start_date": lease.lease_start_date,
                "lease_end_date": lease.lease_end_date,
                "rent_amount": lease.rent_amount,
                "rent_cycle": lease.rent_cycle,
                "period_start": period_start,
                "period_end": period_end,
            }
        )

    return rows


def get_period_range(posting_date, rent_cycle):
    rent_cycle = rent_cycle or "Monthly"
    start = get_first_day(posting_date)
    end = get_last_day(posting_date)

    if rent_cycle == "Quarterly":
        month = posting_date.month
        quarter_start_month = ((month - 1) // 3) * 3 + 1
        start = get_first_day(posting_date.replace(month=quarter_start_month, day=1))
        end = add_days(add_months(start, 3), -1)
    elif rent_cycle == "Half-Yearly":
        half_start_month = 1 if posting_date.month <= 6 else 7
        start = get_first_day(posting_date.replace(month=half_start_month, day=1))
        end = add_days(add_months(start, 6), -1)
    elif rent_cycle == "Yearly":
        start = get_first_day(posting_date.replace(month=1, day=1))
        end = posting_date.replace(month=12, day=31)

    return start, end
