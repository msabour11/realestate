# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate


def on_payment_entry_submit(doc, method):
    """Auto-create Cheque when Payment Entry with cheque mode of payment is submitted"""
    update_sale_agreements_for(doc)

    if not is_cheque_payment(doc):
        return
    if not frappe.db.get_single_value("Real Estate Settings", "enable_cheque_management"):
        return

    # Check if cheque already exists for this payment entry
    if frappe.db.exists("Cheque", {"payment_entry": doc.name, "docstatus": ["<", 2]}):
        return

    create_cheque_from_payment_entry(doc)


def on_payment_entry_cancel(doc, method):
    """Cancel the linked cheque, which also cancels its collection / bounce / settlement entries"""
    cheque = frappe.db.get_value("Cheque", {"payment_entry": doc.name, "docstatus": 1}, "name")
    if cheque:
        frappe.get_doc("Cheque", cheque).cancel()
        frappe.msgprint(_("Linked Cheque {0} has been cancelled").format(cheque))
    draft = frappe.db.get_value("Cheque", {"payment_entry": doc.name, "docstatus": 0}, "name")
    if draft:
        frappe.delete_doc("Cheque", draft, ignore_permissions=True)

    update_sale_agreements_for(doc)


def update_sale_agreements_for(doc):
    """Refresh paid / outstanding on the sale agreements of the invoices this entry touches"""
    from real_estate.real_estate.doctype.property_sale_agreement.property_sale_agreement import (
        update_sale_agreement_totals,
    )

    invoices = set()
    if doc.doctype == "Payment Entry":
        invoices = {r.reference_name for r in doc.get("references") if r.reference_doctype == "Sales Invoice"}
    elif doc.doctype == "Journal Entry":
        invoices = {r.reference_name for r in doc.get("accounts") if r.reference_type == "Sales Invoice"}
    if not invoices:
        return
    for agreement in frappe.get_all("Sales Invoice", filters={"name": ["in", list(invoices)],
            "property_sale_agreement": ["is", "set"]}, pluck="property_sale_agreement"):
        update_sale_agreement_totals(agreement)


def on_journal_entry_change(doc, method):
    update_sale_agreements_for(doc)


def is_cheque_payment(doc):
    """Check if payment entry is a cheque payment"""
    if not doc.mode_of_payment:
        return False
    
    # Check mode of payment name
    cheque_modes = ['cheque', 'check', 'شيك', 'شيكات', 'cheques']
    mode_lower = doc.mode_of_payment.lower()
    
    for mode in cheque_modes:
        if mode in mode_lower:
            return True
    
    # Check if is_cheque_payment custom field is set
    if hasattr(doc, 'is_cheque_payment') and doc.is_cheque_payment:
        return True
    
    return False


def create_cheque_from_payment_entry(doc):
    """Create a Cheque document from Payment Entry"""
    try:
        # Determine cheque type based on payment type
        if doc.payment_type == "Receive":
            cheque_type = "Receivable"
            party_type = doc.party_type
            party = doc.party
        else:
            cheque_type = "Payable"
            party_type = doc.party_type
            party = doc.party
        
        # Get cheque details from reference_no if available
        cheque_number = doc.reference_no or f"CHQ-{doc.name}"
        cheque_date = doc.reference_date or doc.posting_date
        
        
        # Create cheque document
        cheque = frappe.new_doc("Cheque")
        cheque.cheque_type = cheque_type
        cheque.cheque_number = cheque_number
        # cheque_date will be set after getting due_date to ensure cheque_date <= due_date
        cheque.amount = doc.paid_amount
        cheque.currency = doc.paid_from_account_currency if doc.payment_type == "Pay" else doc.paid_to_account_currency
        cheque.party_type = party_type
        cheque.party = party
        cheque.payment_entry = doc.name
        
        # Try to get bank name from payment account
        if doc.payment_type == "Receive":
            bank_account = doc.paid_to
        else:
            bank_account = doc.paid_from
        
        if bank_account:
            # Try to extract bank name from account name
            cheque.bank_name = get_bank_from_account(bank_account)
        
        # Get related documents from payment entry
        if hasattr(doc, 'property_sale_agreement') and doc.property_sale_agreement:
            cheque.property_sale_agreement = doc.property_sale_agreement
        
        if hasattr(doc, 'property_unit') and doc.property_unit:
            cheque.property_unit = doc.property_unit
        
        # Get Sales Invoice and set due date
        # IMPORTANT: Use cheque_date (from reference_date) as the due_date
        # Do NOT use ref.due_date as ERPNext overwrites it with invoice's due_date
        cheque.due_date = cheque_date  # This is the correct installment due date
        cheque.cheque_date = cheque_date  # Set cheque_date now
        
        if doc.references:
            for ref in doc.references:
                if ref.reference_doctype == "Sales Invoice":
                    cheque.sales_invoice = ref.reference_name
                    
                    # Try to get property info from invoice
                    invoice_data = frappe.db.get_value("Sales Invoice", ref.reference_name, 
                        ["property_unit", "property_sale_agreement"], as_dict=True)
                    if invoice_data:
                        if invoice_data.get("property_unit") and not cheque.property_unit:
                            cheque.property_unit = invoice_data.property_unit
                        if invoice_data.get("property_sale_agreement") and not cheque.property_sale_agreement:
                            cheque.property_sale_agreement = invoice_data.property_sale_agreement
                    break
        
        # Set status to Under Collection
        cheque.status = "Under Collection"
        
        # Insert and submit
        cheque.insert(ignore_permissions=True)
        cheque.submit()
        
        # Link cheque back to payment entry
        frappe.db.set_value("Payment Entry", doc.name, "cheque", cheque.name)
        
        frappe.msgprint(
            _("Cheque {0} created automatically").format(
                f'<a href="/app/cheque/{cheque.name}">{cheque.name}</a>'
            ),
            indicator="green",
            alert=True
        )
        
        return cheque.name
        
    except Exception as e:
        frappe.log_error(title=f"Cheque not created for Payment Entry {doc.name}")
        frappe.msgprint(
            _("Could not create cheque automatically: {0}").format(str(e)),
            indicator="orange",
            alert=True
        )
        return None


def get_bank_from_account(account_name):
    """Try to extract bank name from account"""
    if not account_name:
        return ""
    
    # Common bank names to look for
    banks = [
        "CIB", "NBE", "QNB", "HSBC", "Banque Misr", "البنك الأهلي", 
        "بنك مصر", "البنك التجاري", "العربي الأفريقي", "الأهلي المتحد",
        "Alex Bank", "Arab African", "Faisal", "فيصل"
    ]
    
    account_lower = account_name.lower()
    for bank in banks:
        if bank.lower() in account_lower:
            return bank
    
    # Return first part of account name as fallback
    parts = account_name.split(" - ")
    if len(parts) > 0:
        return parts[0]
    
    return ""


def get_payment_schedule_due_date(sales_invoice, allocated_amount):
    """Get the due date from payment schedule for the allocated amount"""
    if not sales_invoice:
        return None
    
    allocated_amount = flt(allocated_amount)
    
    # Get payment schedules with their outstanding amounts
    schedules = frappe.db.sql("""
        SELECT ps.name, ps.due_date, ps.payment_amount, ps.outstanding, ps.idx
        FROM `tabPayment Schedule` ps
        WHERE ps.parent = %s
        ORDER BY ps.due_date, ps.idx
    """, sales_invoice, as_dict=True)
    
    if not schedules:
        # No payment schedule - get invoice due date
        return frappe.db.get_value("Sales Invoice", sales_invoice, "due_date")
    
    # Strategy 1: Find schedule with matching amount that has outstanding balance
    for schedule in schedules:
        outstanding = flt(schedule.outstanding) if schedule.outstanding else flt(schedule.payment_amount)
        if outstanding > 0 and abs(flt(schedule.payment_amount) - allocated_amount) < 1:
            # Exact match found
            return schedule.due_date
    
    # Strategy 2: Find first schedule with outstanding balance matching the payment
    for schedule in schedules:
        outstanding = flt(schedule.outstanding) if schedule.outstanding else flt(schedule.payment_amount)
        if outstanding > 0 and abs(outstanding - allocated_amount) < 1:
            return schedule.due_date
    
    # Strategy 3: Find first unpaid schedule (outstanding > 0)
    for schedule in schedules:
        outstanding = flt(schedule.outstanding) if schedule.outstanding else flt(schedule.payment_amount)
        if outstanding > 0:
            return schedule.due_date
    
    # Strategy 4: FIFO based on total payments (fallback)
    existing_payments = frappe.db.sql("""
        SELECT SUM(per.allocated_amount) as total_paid
        FROM `tabPayment Entry Reference` per
        INNER JOIN `tabPayment Entry` pe ON pe.name = per.parent
        WHERE per.reference_doctype = 'Sales Invoice'
        AND per.reference_name = %s
        AND pe.docstatus = 1
    """, sales_invoice, as_dict=True)
    
    total_already_paid = flt(existing_payments[0].total_paid) if existing_payments else 0
    # Subtract current allocation since it's included in the query
    total_already_paid = max(0, total_already_paid - allocated_amount)
    
    cumulative = 0
    for schedule in schedules:
        cumulative += flt(schedule.payment_amount)
        if cumulative > total_already_paid:
            return schedule.due_date
    
    # Fallback to last schedule due date
    if schedules:
        return schedules[-1].due_date
    
    return None
