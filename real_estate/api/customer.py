# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

"""Customer-facing APIs for the Real Estate app.

Provides customer statement generation and project-scoped customer search.
These were extracted from the Installment Tracker report for proper separation
of concerns — report files should only contain report logic.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate, date_diff


@frappe.whitelist()
def get_customer_statement(customer: str) -> dict:
    """Get a comprehensive customer statement with invoices, payments, and installments.

    Args:
        customer: Customer ID (Link to Customer DocType).

    Returns:
        dict with keys: customer, customer_name, summary, next_due,
        invoices, payments, installments (overdue + upcoming).
    """
    if not customer:
        frappe.throw(_("Customer is required"))

    customer_name = frappe.db.get_value("Customer", customer, "customer_name")
    today = getdate(nowdate())

    # Get all submitted invoices for customer
    invoices = frappe.db.sql(
        """
        SELECT
            si.name as invoice,
            si.posting_date,
            si.grand_total,
            si.outstanding_amount,
            si.project,
            si.property_unit,
            si.status
        FROM `tabSales Invoice` si
        WHERE si.customer = %(customer)s
        AND si.docstatus = 1
        AND si.is_return = 0
        ORDER BY si.posting_date DESC
    """,
        {"customer": customer},
        as_dict=True,
    )

    # Get all payments for customer
    payments = frappe.db.sql(
        """
        SELECT
            pe.name as payment,
            pe.posting_date,
            pe.paid_amount,
            pe.reference_no,
            per.reference_name as invoice
        FROM `tabPayment Entry` pe
        LEFT JOIN `tabPayment Entry Reference` per ON per.parent = pe.name
        WHERE pe.party_type = 'Customer'
        AND pe.party = %(customer)s
        AND pe.docstatus = 1
        ORDER BY pe.posting_date DESC
    """,
        {"customer": customer},
        as_dict=True,
    )

    # Get installments grouped by status
    invoice_names = [inv["invoice"] for inv in invoices] if invoices else []

    overdue_installments = []
    upcoming_installments = []
    next_due = None

    if invoice_names:
        installments = frappe.db.sql(
            """
            SELECT
                si.name as invoice,
                ps.payment_term,
                ps.due_date,
                ps.payment_amount,
                ps.outstanding
            FROM `tabSales Invoice` si
            INNER JOIN `tabPayment Schedule` ps ON ps.parent = si.name
            WHERE si.name IN %(invoices)s
            AND ps.outstanding > 0
            ORDER BY ps.due_date
        """,
            {"invoices": invoice_names},
            as_dict=True,
        )

        for inst in installments:
            due = getdate(inst["due_date"])
            if due < today:
                inst["days_overdue"] = date_diff(today, due)
                overdue_installments.append(inst)
            else:
                inst["days_until"] = date_diff(due, today)
                upcoming_installments.append(inst)
                if not next_due:
                    next_due = inst

    # Calculate summary
    total_invoiced = sum(flt(inv["grand_total"]) for inv in invoices)
    total_paid = total_invoiced - sum(
        flt(inv["outstanding_amount"]) for inv in invoices
    )
    total_overdue = sum(flt(inst["outstanding"]) for inst in overdue_installments)
    total_upcoming = sum(flt(inst["outstanding"]) for inst in upcoming_installments)

    return {
        "customer": customer,
        "customer_name": customer_name,
        "summary": {
            "total_invoiced": total_invoiced,
            "total_paid": total_paid,
            "total_overdue": total_overdue,
            "total_upcoming": total_upcoming,
            "overdue_installments": len(overdue_installments),
            "upcoming_installments": len(upcoming_installments),
        },
        "next_due": next_due,
        "invoices": invoices,
        "payments": payments,
        "installments": {
            "overdue": overdue_installments,
            "upcoming": upcoming_installments,
        },
    }


@frappe.whitelist()
def get_customers_for_project(doctype, txt, searchfield, start, page_len, filters):
    """Get customers who have sales invoices for a specific project.

    Used as a query function for Link fields to scope customer selection
    to those with invoices in a given project.
    """
    project = filters.get("project") if isinstance(filters, dict) else None
    if not project:
        return []

    return frappe.db.sql(
        """
        SELECT DISTINCT si.customer, si.customer_name
        FROM `tabSales Invoice` si
        WHERE si.docstatus = 1
        AND si.project = %(project)s
        AND (si.customer LIKE %(txt)s OR si.customer_name LIKE %(txt)s)
        ORDER BY si.customer_name
        LIMIT %(start)s, %(page_len)s
    """,
        {
            "project": project,
            "txt": "%%%s%%" % txt,
            "start": start,
            "page_len": page_len,
        },
    )
