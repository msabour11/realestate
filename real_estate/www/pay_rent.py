import frappe
from frappe import _
from frappe.utils import flt


def get_context(context):
    customer = frappe.db.get_value("User", frappe.session.user, "customer")
    if not customer:
        frappe.throw(_("No customer linked to this user."))

    invoices = get_outstanding_invoices(customer)
    context.invoices = invoices
    context.page_title = _("Pay Rent")


def get_outstanding_invoices(customer):
    invoices = frappe.db.get_all(
        "Sales Invoice",
        filters={
            "customer": customer,
            "outstanding_amount": (">", 0),
            "docstatus": 1,
        },
        fields=["name", "posting_date", "due_date", "grand_total", "outstanding_amount", "status"],
        order_by="due_date asc",
    )

    for inv in invoices:
        inv.grand_total = flt(inv.grand_total)
        inv.outstanding_amount = flt(inv.outstanding_amount)

    return invoices
