import frappe
from frappe import _
from frappe.utils import flt


def get_context(context):
    customer = frappe.db.get_value("User", frappe.session.user, "customer")
    if not customer:
        frappe.throw(_("No customer linked to this user."))

    properties = get_owner_properties(customer)
    context.properties = properties
    context.page_title = _("My Properties")


def get_owner_properties(owner):
    properties = frappe.db.get_all(
        "Property",
        filters={"property_owner": owner},
        fields=[
            "name",
            "property_name",
            "property_type",
            "total_maintenance_cost",
        ],
    )

    results = []
    for prop in properties:
        units = frappe.db.get_all(
            "Property Unit",
            filters={"property": prop.name},
            fields=[
                "name",
                "status",
                "current_tenant",
                "market_rent",
                "sale_price",
            ],
        )

        recent_income = get_recent_income(prop.name)
        recent_expense = get_recent_expense(prop.name)

        results.append(
            {
                "property": prop,
                "units": units,
                "recent_income": recent_income,
                "recent_expense": recent_expense,
            }
        )

    return results


def get_recent_income(property_name):
    amount = frappe.db.sql(
        """
        SELECT SUM(si.grand_total)
        FROM `tabSales Invoice` si
        JOIN `tabLease Agreement` la ON la.subscription = si.subscription
        JOIN `tabProperty Unit` pu ON pu.name = la.property_unit
        WHERE pu.property = %s AND si.docstatus = 1
        AND si.posting_date >= DATE_SUB(CURDATE(), INTERVAL 90 DAY)
        """,
        property_name,
    )
    return flt(amount[0][0]) if amount and amount[0][0] else 0


def get_recent_expense(property_name):
    amount = frappe.db.sql(
        """
        SELECT SUM(total_cost)
        FROM `tabMaintenance Request`
        WHERE property = %s AND docstatus = 1
        AND modified >= DATE_SUB(CURDATE(), INTERVAL 90 DAY)
        """,
        property_name,
    )
    return flt(amount[0][0]) if amount and amount[0][0] else 0
