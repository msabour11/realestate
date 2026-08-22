# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

"""Payment Entry creation API for the Real Estate app.

Provides a whitelisted method to create draft Payment Entries from
installment data. Extracted from the Installment Tracker report.
"""

import frappe
from frappe import _
from frappe.utils import flt, nowdate

from real_estate.permissions import check_create_permission


@frappe.whitelist()
def create_payment_entry(
    sales_invoice: str,
    payment_schedule_name: str = None,
    amount: float = 0,
    payment_term: str = None,
) -> dict:
    """Create a draft Payment Entry for an installment.

    Args:
        sales_invoice: Name of the submitted Sales Invoice.
        payment_schedule_name: Optional Payment Schedule row name.
        amount: Payment amount (must be > 0).
        payment_term: Optional label for remarks.

    Returns:
        dict with 'name' key containing the new Payment Entry name.
    """
    if not sales_invoice:
        frappe.throw(_("Sales Invoice is required"))

    invoice = frappe.get_doc("Sales Invoice", sales_invoice)

    if invoice.docstatus != 1:
        frappe.throw(_("Sales Invoice must be submitted"))

    amount = flt(amount)
    if amount <= 0:
        frappe.throw(_("Amount must be greater than 0"))

    company = invoice.company

    # Get default mode of payment
    mode_of_payment = "Cash"

    # Get payment account
    payment_account = frappe.db.get_value(
        "Mode of Payment Account",
        {"parent": mode_of_payment, "company": company},
        "default_account",
    )

    if not payment_account:
        payment_account = frappe.db.get_value(
            "Company", company, "default_cash_account"
        )

    if not payment_account:
        frappe.throw(
            _("Please set default Cash account for company {0}").format(company)
        )

    check_create_permission("Payment Entry")

    # Create Payment Entry
    pe = frappe.new_doc("Payment Entry")
    pe.payment_type = "Receive"
    pe.posting_date = nowdate()
    pe.company = company
    pe.mode_of_payment = mode_of_payment
    pe.party_type = "Customer"
    pe.party = invoice.customer
    pe.party_name = invoice.customer_name
    pe.paid_amount = amount
    pe.received_amount = amount
    pe.source_exchange_rate = 1
    pe.target_exchange_rate = 1

    # Set accounts
    pe.paid_from = invoice.debit_to
    pe.paid_from_account_currency = invoice.currency
    pe.paid_to = payment_account
    pe.paid_to_account_currency = invoice.currency

    # Add reference to Sales Invoice
    pe.append(
        "references",
        {
            "reference_doctype": "Sales Invoice",
            "reference_name": sales_invoice,
            "allocated_amount": amount,
        },
    )

    # Set Project and Cost Center from invoice
    if invoice.project:
        pe.project = invoice.project

    if invoice.cost_center:
        pe.cost_center = invoice.cost_center

    pe.remarks = _("Payment for {0} - {1}").format(
        invoice.name, payment_term or "Installment"
    )

    pe.insert(ignore_permissions=True)
    frappe.db.commit()

    return {"name": pe.name}
