# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate


@frappe.whitelist()
def get_unpaid_schedules(sales_invoice):
    """Get payment schedules that have outstanding balance"""
    if not sales_invoice:
        return []
    
    # Get invoice details
    invoice = frappe.get_doc("Sales Invoice", sales_invoice)
    
    if invoice.docstatus != 1:
        frappe.throw(_("Sales Invoice must be submitted"))
    
    # Get payment schedules
    schedules = frappe.db.sql("""
        SELECT 
            ps.name,
            ps.payment_term,
            ps.due_date,
            ps.payment_amount,
            ps.outstanding,
            ps.idx
        FROM `tabPayment Schedule` ps
        WHERE ps.parent = %s
        ORDER BY ps.due_date, ps.idx
    """, sales_invoice, as_dict=True)
    
    if not schedules:
        return []
    
    # Get existing payment entries for this invoice
    existing_pe = frappe.db.sql("""
        SELECT 
            per.allocated_amount,
            pe.name as payment_entry
        FROM `tabPayment Entry Reference` per
        INNER JOIN `tabPayment Entry` pe ON pe.name = per.parent
        WHERE per.reference_doctype = 'Sales Invoice'
        AND per.reference_name = %s
        AND pe.docstatus IN (0, 1)
    """, sales_invoice, as_dict=True)
    
    # Calculate total allocated (submitted + draft)
    total_allocated = sum(flt(pe.allocated_amount) for pe in existing_pe)
    
    # Filter schedules with outstanding balance using FIFO
    unpaid_schedules = []
    cumulative_paid = total_allocated
    
    for schedule in schedules:
        payment_amount = flt(schedule.payment_amount)
        outstanding = flt(schedule.outstanding) if schedule.outstanding else payment_amount
        
        if outstanding > 0:
            unpaid_schedules.append({
                'name': schedule.name,
                'payment_term': schedule.payment_term,
                'due_date': schedule.due_date,
                'payment_amount': payment_amount,
                'outstanding': outstanding,
                'idx': schedule.idx
            })
    
    return unpaid_schedules


@frappe.whitelist()
def create_payment_entries_for_schedules(sales_invoice, schedule_names):
    """Create draft Payment Entries for selected payment schedules"""
    if not sales_invoice or not schedule_names:
        return []
    
    if isinstance(schedule_names, str):
        import json
        schedule_names = json.loads(schedule_names)
    
    # Get invoice details
    invoice = frappe.get_doc("Sales Invoice", sales_invoice)
    
    if invoice.docstatus != 1:
        frappe.throw(_("Sales Invoice must be submitted"))
    
    # Get company defaults
    company = invoice.company
    
    # Get default cheque mode of payment
    cheque_mode = get_cheque_mode_of_payment(company)
    
    # Get payment account for cheque
    payment_account = get_cheque_account(company, cheque_mode)
    
    created_entries = []
    
    for schedule_name in schedule_names:
        # Get schedule details including idx
        schedule = frappe.db.get_value("Payment Schedule", schedule_name, 
            ["payment_term", "due_date", "payment_amount", "outstanding", "idx"], as_dict=True)
        
        if not schedule:
            continue
        
        outstanding = flt(schedule.outstanding) if schedule.outstanding else flt(schedule.payment_amount)
        
        if outstanding <= 0:
            continue
        
        # Create Payment Entry
        pe = frappe.new_doc("Payment Entry")
        pe.payment_type = "Receive"
        pe.posting_date = nowdate()
        pe.company = company
        pe.mode_of_payment = cheque_mode
        pe.party_type = "Customer"
        pe.party = invoice.customer
        pe.party_name = invoice.customer_name
        pe.paid_amount = outstanding
        pe.received_amount = outstanding
        pe.source_exchange_rate = 1
        pe.target_exchange_rate = 1
        
        # Set accounts
        pe.paid_from = invoice.debit_to
        pe.paid_from_account_currency = invoice.currency
        pe.paid_to = payment_account
        pe.paid_to_account_currency = invoice.currency
        
        # Set reference date (due date from schedule) - this will be used for cheque due_date
        pe.reference_no = f"CHQ-{invoice.name}-{schedule.idx or ''}"
        pe.reference_date = schedule.due_date  # Important: This is the installment due date
        
        # Add reference to Sales Invoice
        pe.append("references", {
            "reference_doctype": "Sales Invoice",
            "reference_name": sales_invoice,
            "allocated_amount": outstanding,
            "due_date": schedule.due_date,
            # ties the payment to its schedule row, so the row shows as paid
            # (and templates that allocate by payment term accept it)
            "payment_term": schedule.payment_term,
        })
        
        # Set Project and Cost Center from invoice
        if invoice.project:
            pe.project = invoice.project
        
        if invoice.cost_center:
            pe.cost_center = invoice.cost_center
        
        # Add custom fields if available
        if hasattr(pe, 'property_sale_agreement') and invoice.property_sale_agreement:
            pe.property_sale_agreement = invoice.property_sale_agreement
        
        if hasattr(pe, 'property_unit') and invoice.property_unit:
            pe.property_unit = invoice.property_unit
        
        # Set remarks
        pe.remarks = _("Payment for {0} - {1} (Due: {2})").format(
            invoice.name,
            schedule.payment_term or "Installment",
            frappe.utils.formatdate(schedule.due_date)
        )
        
        pe.insert(ignore_permissions=True)
        created_entries.append(pe.name)
    
    return created_entries


def get_cheque_mode_of_payment(company):
    """Get or create Cheque mode of payment"""
    # Try to find existing cheque mode
    cheque_modes = frappe.db.sql("""
        SELECT name FROM `tabMode of Payment`
        WHERE LOWER(name) LIKE '%cheque%' 
        OR LOWER(name) LIKE '%check%'
        OR LOWER(name) LIKE '%شيك%'
        LIMIT 1
    """, as_dict=True)
    
    if cheque_modes:
        return cheque_modes[0].name
    
    # Create new Cheque mode of payment
    if not frappe.db.exists("Mode of Payment", "Cheque"):
        mop = frappe.new_doc("Mode of Payment")
        mop.mode_of_payment = "Cheque"
        mop.type = "Bank"
        mop.insert(ignore_permissions=True)
        return "Cheque"
    
    return "Cheque"


def get_cheque_account(company, mode_of_payment):
    """Get the payment account for cheque mode of payment"""
    # Try to get from Mode of Payment Account
    account = frappe.db.get_value("Mode of Payment Account", 
        {"parent": mode_of_payment, "company": company}, "default_account")
    
    if account:
        return account
    
    # Try to get from Real Estate Settings
    settings_account = frappe.db.get_value("Real Estate Settings", None, "cheques_under_collection_account")
    if settings_account:
        return settings_account
    
    # Fallback to company's default bank account
    bank_account = frappe.db.get_value("Company", company, "default_bank_account")
    if bank_account:
        return bank_account
    
    # Get any bank account for the company
    bank_account = frappe.db.get_value("Account", 
        {"company": company, "account_type": "Bank", "is_group": 0}, "name")
    
    if bank_account:
        return bank_account
    
    frappe.throw(_("Please set up a Bank account for {0}").format(company))
