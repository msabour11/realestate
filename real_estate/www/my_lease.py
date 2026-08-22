import frappe
from frappe import _
from frappe.utils import flt


def get_context(context):
    customer = frappe.db.get_value("User", frappe.session.user, "customer")
    if not customer:
        frappe.throw(_("No customer linked to this user."))

    lease = get_active_lease(customer)
    invoices = get_lease_invoices(lease.get("name") if lease else None)

    context.lease = lease
    context.invoices = invoices
    context.page_title = _("My Lease")


def get_active_lease(customer):
    if not customer:
        return None

    lease_name = frappe.db.get_value(
        "Lease Agreement",
        {
            "tenant": customer,
            "status": "Active",
            "docstatus": 1,
        },
        "name",
    )

    if not lease_name:
        return None

    lease = frappe.db.get_value(
        "Lease Agreement",
        lease_name,
        [
            "name",
            "property",
            "property_unit",
            "lease_start_date",
            "lease_end_date",
            "rent_amount",
            "rent_cycle",
            "status",
        ],
        as_dict=True,
    )

    return lease


def get_lease_invoices(lease_name):
    if not lease_name:
        return []

    invoices = frappe.db.get_all(
        "Sales Invoice",
        filters={
            "subscription": frappe.db.get_value("Lease Agreement", lease_name, "subscription"),
            "customer": frappe.db.get_value("Lease Agreement", lease_name, "tenant"),
            "docstatus": 1,
        },
        fields=["name", "posting_date", "due_date", "status", "outstanding_amount", "grand_total"],
        order_by="posting_date desc",
    )

    for inv in invoices:
        inv.outstanding_amount = flt(inv.outstanding_amount)
        inv.grand_total = flt(inv.grand_total)

    return invoices
