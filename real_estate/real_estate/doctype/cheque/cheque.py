# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, nowdate, flt, add_days

from real_estate.permissions import check_create_permission, check_submit_permission


class Cheque(Document):
    def validate(self):
        self.validate_dates()
        self.set_party_name()
        self.set_default_accounts()
    
    def before_submit(self):
        self.status = "Under Collection"
    
    def on_submit(self):
        self.update_payment_entry_cheque_status()
    
    def on_cancel(self):
        self.status = "Cancelled"
        self.db_set("status", "Cancelled")
        self.update_payment_entry_cheque_status()
    
    def validate_dates(self):
        if self.due_date and self.cheque_date:
            if getdate(self.due_date) < getdate(self.cheque_date):
                frappe.throw(_("Due Date cannot be before Cheque Date"))
    
    def set_party_name(self):
        if self.party and self.party_type:
            if self.party_type == "Customer":
                self.party_name = frappe.db.get_value("Customer", self.party, "customer_name")
            elif self.party_type == "Supplier":
                self.party_name = frappe.db.get_value("Supplier", self.party, "supplier_name")
    
    def set_default_accounts(self):
        """Set default accounts from Real Estate Settings"""
        settings = frappe.get_single("Real Estate Settings")
        
        if self.cheque_type == "Receivable":
            if not self.debit_account and settings.cheques_under_collection_account:
                self.debit_account = settings.cheques_under_collection_account
            if not self.credit_account and settings.default_receivable_account:
                self.credit_account = settings.default_receivable_account
        elif self.cheque_type == "Payable":
            if not self.debit_account and settings.default_receivable_account:
                self.debit_account = settings.default_receivable_account
            if not self.credit_account and settings.cheques_under_collection_account:
                self.credit_account = settings.cheques_under_collection_account
    
    def update_payment_entry_cheque_status(self):
        """Update linked payment entry with cheque reference"""
        if self.payment_entry:
            frappe.db.set_value("Payment Entry", self.payment_entry, "cheque", self.name if self.docstatus == 1 else None)
    
    @frappe.whitelist()
    def collect_cheque(self, collection_date=None, bank_account=None):
        """Mark cheque as collected and create journal entry"""
        if self.status != "Under Collection":
            frappe.throw(_("Only cheques under collection can be collected"))
        
        if not collection_date:
            collection_date = nowdate()
        
        settings = frappe.get_single("Real Estate Settings")
        
        if not bank_account:
            bank_account = settings.default_bank_account
        
        if not bank_account:
            frappe.throw(_("Please specify bank account or set Default Bank Account in Real Estate Settings"))
        
        cheques_account = settings.cheques_under_collection_account
        if not cheques_account:
            frappe.throw(_("Please set Cheques Under Collection Account in Real Estate Settings"))
        
        # Create journal entry: Debit Bank, Credit Cheques Under Collection
        je = frappe.new_doc("Journal Entry")
        je.posting_date = collection_date
        je.voucher_type = "Journal Entry"
        je.cheque_no = self.cheque_number
        je.cheque_date = self.cheque_date
        je.user_remark = _("Cheque collection: {0} from {1}").format(self.cheque_number, self.party_name or self.party)
        
        # Get company from account
        company = frappe.db.get_value("Account", bank_account, "company")
        je.company = company
        
        # Debit Bank Account (no party - bank accounts don't need party)
        je.append("accounts", {
            "account": bank_account,
            "debit_in_account_currency": self.amount,
            "credit_in_account_currency": 0
        })
        
        # Credit Cheques Under Collection (no party - asset account)
        je.append("accounts", {
            "account": cheques_account,
            "debit_in_account_currency": 0,
            "credit_in_account_currency": self.amount
        })
        
        # Link journal entry to cheque
        je.cheque = self.name
        
        check_create_permission("Journal Entry")
        check_submit_permission("Journal Entry")
        je.insert(ignore_permissions=True)
        je.submit()
        
        # Update cheque status
        self.db_set("status", "Collected")
        self.db_set("collection_date", collection_date)
        self.db_set("collected_in_account", bank_account)
        self.db_set("collection_journal_entry", je.name)
        
        frappe.msgprint(_("Cheque collected successfully. Journal Entry {0} created.").format(
            frappe.utils.get_link_to_form("Journal Entry", je.name)
        ))
        
        return je.name
    
    @frappe.whitelist()
    def mark_bounced(self, bounce_date=None, reason=None):
        """Mark cheque as bounced and reverse the accounting"""
        if self.status not in ["Under Collection", "Collected"]:
            frappe.throw(_("Only cheques under collection or collected can be marked as bounced"))
        
        if not bounce_date:
            bounce_date = nowdate()
        
        settings = frappe.get_single("Real Estate Settings")
        
        # If cheque was collected, reverse the collection entry
        if self.status == "Collected" and self.collection_journal_entry:
            # Create reversal journal entry
            je = frappe.new_doc("Journal Entry")
            je.posting_date = bounce_date
            je.voucher_type = "Journal Entry"
            je.user_remark = _("Cheque bounced: {0} - {1}").format(self.cheque_number, reason or "")
            
            bank_account = self.collected_in_account or settings.default_bank_account
            cheques_account = settings.cheques_under_collection_account
            
            company = frappe.db.get_value("Account", bank_account, "company")
            je.company = company
            
            # Credit Bank (reverse)
            je.append("accounts", {
                "account": bank_account,
                "debit_in_account_currency": 0,
                "credit_in_account_currency": self.amount
            })
            
            # Debit Cheques Under Collection (reverse) - no party on asset account
            je.append("accounts", {
                "account": cheques_account,
                "debit_in_account_currency": self.amount,
                "credit_in_account_currency": 0
            })
            
            # Link journal entry to cheque
            je.cheque = self.name
            
            check_create_permission("Journal Entry")
            check_submit_permission("Journal Entry")
            je.insert(ignore_permissions=True)
            je.submit()
        
        # Update cheque status
        self.db_set("status", "Bounced")
        if reason:
            self.db_set("remarks", (self.remarks or "") + f"\nBounced: {reason}")
        
        frappe.msgprint(_("Cheque marked as bounced"))
    
    @frappe.whitelist()
    def return_cheque(self, return_date=None, reason=None):
        """Return cheque to party"""
        if self.status != "Under Collection":
            frappe.throw(_("Only cheques under collection can be returned"))
        
        if not return_date:
            return_date = nowdate()
        
        settings = frappe.get_single("Real Estate Settings")
        cheques_account = settings.cheques_under_collection_account
        receivable_account = settings.default_receivable_account
        
        if not cheques_account or not receivable_account:
            frappe.throw(_("Please set accounts in Real Estate Settings"))
        
        # Create reversal journal entry
        je = frappe.new_doc("Journal Entry")
        je.posting_date = return_date
        je.voucher_type = "Journal Entry"
        je.user_remark = _("Cheque returned: {0} - {1}").format(self.cheque_number, reason or "")
        
        company = frappe.db.get_value("Account", cheques_account, "company")
        je.company = company
        
        # Credit Cheques Under Collection - no party on asset account
        je.append("accounts", {
            "account": cheques_account,
            "debit_in_account_currency": 0,
            "credit_in_account_currency": self.amount
        })
        
        # Debit Receivable (restore the receivable) - party required on receivable account
        je.append("accounts", {
            "account": receivable_account,
            "debit_in_account_currency": self.amount,
            "credit_in_account_currency": 0,
            "party_type": self.party_type,
            "party": self.party
        })
        
        # Link journal entry to cheque
        je.cheque = self.name
        
        check_create_permission("Journal Entry")
        check_submit_permission("Journal Entry")
        je.insert(ignore_permissions=True)
        je.submit()
        
        self.db_set("status", "Returned")
        if reason:
            self.db_set("remarks", (self.remarks or "") + f"\nReturned: {reason}")
        
        frappe.msgprint(_("Cheque returned. Journal Entry {0} created.").format(
            frappe.utils.get_link_to_form("Journal Entry", je.name)
        ))
        
        return je.name
    
    def _get_account_dimensions(self):
        """Get account dimensions (project, cost_center, etc.) from related documents"""
        dimensions = {
            "project": None,
            "cost_center": None
        }
        
        # Try to get from Payment Entry first
        if self.payment_entry:
            pe = frappe.db.get_value("Payment Entry", self.payment_entry, 
                ["project", "cost_center"], as_dict=True)
            if pe:
                dimensions["project"] = pe.get("project")
                dimensions["cost_center"] = pe.get("cost_center")
        
        # If not found, try Sales Invoice
        if not dimensions["project"] and self.sales_invoice:
            si = frappe.db.get_value("Sales Invoice", self.sales_invoice,
                ["project", "cost_center"], as_dict=True)
            if si:
                dimensions["project"] = si.get("project")
                dimensions["cost_center"] = si.get("cost_center")
        
        # If still not found, try Property Sale Agreement
        if not dimensions["project"] and self.property_sale_agreement:
            psa = frappe.db.get_value("Property Sale Agreement", self.property_sale_agreement,
                ["project", "cost_center"], as_dict=True)
            if psa:
                dimensions["project"] = psa.get("project")
                dimensions["cost_center"] = psa.get("cost_center")
        
        return dimensions
    
    @frappe.whitelist()
    def get_cash_settlement_preview(self, cash_amount, discount_amount=0, payment_date=None,
                                     cash_account=None, discount_account=None):
        """Get preview of Journal Entry for cash settlement (without creating it)"""
        if self.status != "Under Collection":
            frappe.throw(_("Only cheques under collection can be returned with cash payment"))
        
        if not payment_date:
            payment_date = nowdate()
        
        cash_amount = flt(cash_amount)
        discount_amount = flt(discount_amount)
        total_settlement = cash_amount + discount_amount
        
        if total_settlement != self.amount:
            frappe.throw(_("Cash amount ({0}) + Discount ({1}) must equal cheque amount ({2})").format(
                cash_amount, discount_amount, self.amount
            ))
        
        settings = frappe.get_single("Real Estate Settings")
        cheques_account = settings.cheques_under_collection_account
        
        if not cash_account:
            cash_account = settings.default_bank_account
        
        if not cash_account:
            frappe.throw(_("Please specify cash/bank account"))
        
        if discount_amount > 0 and not discount_account:
            discount_account = settings.discount_allowed_account
            if not discount_account:
                frappe.throw(_("Please specify discount account or set it in Real Estate Settings"))
        
        company = frappe.db.get_value("Account", cheques_account, "company")
        dimensions = self._get_account_dimensions()
        
        # Build preview data
        accounts = []
        
        # Debit Cash/Bank Account
        accounts.append({
            "account": cash_account,
            "account_name": frappe.db.get_value("Account", cash_account, "account_name"),
            "debit": cash_amount,
            "credit": 0,
            "project": dimensions.get("project"),
            "cost_center": dimensions.get("cost_center")
        })
        
        # Debit Discount Account (if any)
        if discount_amount > 0:
            accounts.append({
                "account": discount_account,
                "account_name": frappe.db.get_value("Account", discount_account, "account_name"),
                "debit": discount_amount,
                "credit": 0,
                "project": dimensions.get("project"),
                "cost_center": dimensions.get("cost_center")
            })
        
        # Credit Cheques Under Collection
        accounts.append({
            "account": cheques_account,
            "account_name": frappe.db.get_value("Account", cheques_account, "account_name"),
            "debit": 0,
            "credit": self.amount,
            "project": dimensions.get("project"),
            "cost_center": dimensions.get("cost_center")
        })
        
        return {
            "cheque": self.name,
            "cheque_number": self.cheque_number,
            "cheque_amount": self.amount,
            "cash_amount": cash_amount,
            "discount_amount": discount_amount,
            "payment_date": payment_date,
            "company": company,
            "project": dimensions.get("project"),
            "cost_center": dimensions.get("cost_center"),
            "accounts": accounts,
            "user_remark": _("Cheque returned with cash settlement: {0} - Cash: {1}, Discount: {2}").format(
                self.cheque_number, cash_amount, discount_amount
            )
        }
    
    @frappe.whitelist()
    def return_with_cash_payment(self, cash_amount, discount_amount=0, payment_date=None, 
                                  cash_account=None, discount_account=None, reason=None):
        """Return cheque and receive cash payment with optional discount"""
        if self.status != "Under Collection":
            frappe.throw(_("Only cheques under collection can be returned with cash payment"))
        
        if not payment_date:
            payment_date = nowdate()
        
        cash_amount = flt(cash_amount)
        discount_amount = flt(discount_amount)
        total_settlement = cash_amount + discount_amount
        
        if total_settlement != self.amount:
            frappe.throw(_("Cash amount ({0}) + Discount ({1}) must equal cheque amount ({2})").format(
                cash_amount, discount_amount, self.amount
            ))
        
        settings = frappe.get_single("Real Estate Settings")
        cheques_account = settings.cheques_under_collection_account
        
        if not cash_account:
            cash_account = settings.default_bank_account
        
        if not cash_account:
            frappe.throw(_("Please specify cash/bank account"))
        
        if discount_amount > 0 and not discount_account:
            discount_account = settings.discount_allowed_account
            if not discount_account:
                frappe.throw(_("Please specify discount account or set it in Real Estate Settings"))
        
        company = frappe.db.get_value("Account", cheques_account, "company")
        dimensions = self._get_account_dimensions()
        
        # Create journal entry for the settlement
        je = frappe.new_doc("Journal Entry")
        je.posting_date = payment_date
        je.voucher_type = "Journal Entry"
        je.company = company
        je.user_remark = _("Cheque returned with cash settlement: {0} - Cash: {1}, Discount: {2}").format(
            self.cheque_number, cash_amount, discount_amount
        )
        
        # Debit Cash/Bank Account
        je.append("accounts", {
            "account": cash_account,
            "debit_in_account_currency": cash_amount,
            "credit_in_account_currency": 0,
            "project": dimensions.get("project"),
            "cost_center": dimensions.get("cost_center")
        })
        
        # Debit Discount Account (if any)
        if discount_amount > 0:
            je.append("accounts", {
                "account": discount_account,
                "debit_in_account_currency": discount_amount,
                "credit_in_account_currency": 0,
                "project": dimensions.get("project"),
                "cost_center": dimensions.get("cost_center")
            })
        
        # Credit Cheques Under Collection
        je.append("accounts", {
            "account": cheques_account,
            "debit_in_account_currency": 0,
            "credit_in_account_currency": self.amount,
            "project": dimensions.get("project"),
            "cost_center": dimensions.get("cost_center")
        })
        
        je.cheque = self.name
        check_create_permission("Journal Entry")
        check_submit_permission("Journal Entry")
        je.insert(ignore_permissions=True)
        je.submit()
        
        # Update cheque status to "Settled" (cash received instead of cheque)
        self.db_set("status", "Settled")
        self.db_set("settlement_amount", cash_amount)
        self.db_set("discount_amount", discount_amount)
        self.db_set("settlement_journal_entry", je.name)
        remark = f"Settled with cash payment: {cash_amount}"
        if discount_amount > 0:
            remark += f", Discount: {discount_amount}"
        if reason:
            remark += f" - {reason}"
        self.db_set("remarks", (self.remarks or "") + f"\n{remark}")
        
        frappe.msgprint(_("Cheque settled with cash payment. Journal Entry {0} created.").format(
            frappe.utils.get_link_to_form("Journal Entry", je.name)
        ))
        
        return je.name


@frappe.whitelist()
def get_cash_settlement_preview(cheque_name, cash_amount, discount_amount=0, payment_date=None,
                                 cash_account=None, discount_account=None):
    """API wrapper for get_cash_settlement_preview"""
    if not cheque_name:
        frappe.throw(_("Cheque name is required"))
    cheque = frappe.get_doc("Cheque", cheque_name)
    return cheque.get_cash_settlement_preview(
        cash_amount=cash_amount,
        discount_amount=discount_amount,
        payment_date=payment_date,
        cash_account=cash_account,
        discount_account=discount_account
    )


@frappe.whitelist()
def return_cheque_with_cash(cheque_name, cash_amount, discount_amount=0, payment_date=None,
                             cash_account=None, discount_account=None, reason=None):
    """API wrapper for return_with_cash_payment"""
    if not cheque_name:
        frappe.throw(_("Cheque name is required"))
    if not cash_amount:
        frappe.throw(_("Cash amount is required"))
    cheque = frappe.get_doc("Cheque", cheque_name)
    return cheque.return_with_cash_payment(
        cash_amount=cash_amount,
        discount_amount=discount_amount,
        payment_date=payment_date,
        cash_account=cash_account,
        discount_account=discount_account,
        reason=reason
    )


def _get_invoice_dimensions(sales_invoice):
    """Get account dimensions from Sales Invoice or its Property Sale Agreement"""
    dimensions = {
        "project": None,
        "cost_center": None
    }
    
    # Get from Sales Invoice
    si = frappe.db.get_value("Sales Invoice", sales_invoice,
        ["project", "cost_center", "property_sale_agreement"], as_dict=True)
    
    if si:
        dimensions["project"] = si.get("project")
        dimensions["cost_center"] = si.get("cost_center")
        
        # If not found, try Property Sale Agreement
        if not dimensions["project"] and si.get("property_sale_agreement"):
            psa = frappe.db.get_value("Property Sale Agreement", si.property_sale_agreement,
                ["project", "cost_center"], as_dict=True)
            if psa:
                dimensions["project"] = psa.get("project")
                dimensions["cost_center"] = psa.get("cost_center")
    
    return dimensions


@frappe.whitelist()
def get_bulk_settlement_preview(sales_invoice, cash_amount, discount_amount=0, payment_date=None,
                                 cash_account=None, discount_account=None):
    """Get preview of Journal Entry for bulk cash settlement (without creating it)"""
    if not payment_date:
        payment_date = nowdate()
    
    cash_amount = flt(cash_amount)
    discount_amount = flt(discount_amount)
    
    # Get all cheques under collection for this invoice
    cheques = frappe.get_all("Cheque",
        filters={
            "sales_invoice": sales_invoice,
            "status": "Under Collection",
            "docstatus": 1
        },
        fields=["name", "amount", "cheque_number", "due_date"]
    )
    
    if not cheques:
        frappe.throw(_("No cheques under collection found for this invoice"))
    
    total_cheque_amount = sum(flt(c.amount) for c in cheques)
    total_settlement = cash_amount + discount_amount
    
    if total_settlement != total_cheque_amount:
        frappe.throw(_("Cash amount ({0}) + Discount ({1}) must equal total cheque amount ({2})").format(
            cash_amount, discount_amount, total_cheque_amount
        ))
    
    settings = frappe.get_single("Real Estate Settings")
    cheques_account = settings.cheques_under_collection_account
    
    if not cash_account:
        cash_account = settings.default_bank_account
    
    if not cash_account:
        frappe.throw(_("Please specify cash/bank account"))
    
    if discount_amount > 0 and not discount_account:
        discount_account = settings.discount_allowed_account
        if not discount_account:
            frappe.throw(_("Please specify discount account or set it in Real Estate Settings"))
    
    company = frappe.db.get_value("Account", cheques_account, "company")
    dimensions = _get_invoice_dimensions(sales_invoice)
    
    # Build preview data
    accounts = []
    
    # Debit Cash/Bank Account
    accounts.append({
        "account": cash_account,
        "account_name": frappe.db.get_value("Account", cash_account, "account_name"),
        "debit": cash_amount,
        "credit": 0,
        "project": dimensions.get("project"),
        "cost_center": dimensions.get("cost_center")
    })
    
    # Debit Discount Account (if any)
    if discount_amount > 0:
        accounts.append({
            "account": discount_account,
            "account_name": frappe.db.get_value("Account", discount_account, "account_name"),
            "debit": discount_amount,
            "credit": 0,
            "project": dimensions.get("project"),
            "cost_center": dimensions.get("cost_center")
        })
    
    # Credit Cheques Under Collection
    accounts.append({
        "account": cheques_account,
        "account_name": frappe.db.get_value("Account", cheques_account, "account_name"),
        "debit": 0,
        "credit": total_cheque_amount,
        "project": dimensions.get("project"),
        "cost_center": dimensions.get("cost_center")
    })
    
    return {
        "sales_invoice": sales_invoice,
        "cheques": cheques,
        "cheque_count": len(cheques),
        "total_cheque_amount": total_cheque_amount,
        "cash_amount": cash_amount,
        "discount_amount": discount_amount,
        "payment_date": payment_date,
        "company": company,
        "project": dimensions.get("project"),
        "cost_center": dimensions.get("cost_center"),
        "accounts": accounts,
        "user_remark": _("Bulk cheque return with cash settlement for {0} - Cash: {1}, Discount: {2}").format(
            sales_invoice, cash_amount, discount_amount
        )
    }


@frappe.whitelist()
def return_all_cheques_with_cash(sales_invoice, cash_amount, discount_amount=0, payment_date=None,
                                  cash_account=None, discount_account=None, reason=None):
    """Return all cheques for a sales invoice and settle with cash payment"""
    if not payment_date:
        payment_date = nowdate()
    
    cash_amount = flt(cash_amount)
    discount_amount = flt(discount_amount)
    
    # Get all cheques under collection for this invoice
    cheques = frappe.get_all("Cheque",
        filters={
            "sales_invoice": sales_invoice,
            "status": "Under Collection",
            "docstatus": 1
        },
        fields=["name", "amount", "cheque_number"]
    )
    
    if not cheques:
        frappe.throw(_("No cheques under collection found for this invoice"))
    
    total_cheque_amount = sum(flt(c.amount) for c in cheques)
    total_settlement = cash_amount + discount_amount
    
    if total_settlement != total_cheque_amount:
        frappe.throw(_("Cash amount ({0}) + Discount ({1}) must equal total cheque amount ({2})").format(
            cash_amount, discount_amount, total_cheque_amount
        ))
    
    settings = frappe.get_single("Real Estate Settings")
    cheques_account = settings.cheques_under_collection_account
    
    if not cash_account:
        cash_account = settings.default_bank_account
    
    if not cash_account:
        frappe.throw(_("Please specify cash/bank account"))
    
    if discount_amount > 0 and not discount_account:
        discount_account = settings.discount_allowed_account
        if not discount_account:
            frappe.throw(_("Please specify discount account or set it in Real Estate Settings"))
    
    company = frappe.db.get_value("Account", cheques_account, "company")
    dimensions = _get_invoice_dimensions(sales_invoice)
    
    # Create single journal entry for all cheques
    je = frappe.new_doc("Journal Entry")
    je.posting_date = payment_date
    je.voucher_type = "Journal Entry"
    je.company = company
    je.user_remark = _("Bulk cheque return with cash settlement for {0} - Cash: {1}, Discount: {2}").format(
        sales_invoice, cash_amount, discount_amount
    )
    
    # Debit Cash/Bank Account
    je.append("accounts", {
        "account": cash_account,
        "debit_in_account_currency": cash_amount,
        "credit_in_account_currency": 0,
        "project": dimensions.get("project"),
        "cost_center": dimensions.get("cost_center")
    })
    
    # Debit Discount Account (if any)
    if discount_amount > 0:
        je.append("accounts", {
            "account": discount_account,
            "debit_in_account_currency": discount_amount,
            "credit_in_account_currency": 0,
            "project": dimensions.get("project"),
            "cost_center": dimensions.get("cost_center")
        })
    
    # Credit Cheques Under Collection
    je.append("accounts", {
        "account": cheques_account,
        "debit_in_account_currency": 0,
        "credit_in_account_currency": total_cheque_amount,
        "project": dimensions.get("project"),
        "cost_center": dimensions.get("cost_center")
    })
    
    check_create_permission("Journal Entry")
    check_submit_permission("Journal Entry")
    je.insert(ignore_permissions=True)
    je.submit()
    
    # Update all cheques status to "Settled"
    returned_cheques = []
    for cheque_data in cheques:
        cheque = frappe.get_doc("Cheque", cheque_data.name)
        cheque.db_set("status", "Settled")
        cheque.db_set("settlement_journal_entry", je.name)
        remark = f"Settled with bulk cash payment - JE: {je.name}"
        if reason:
            remark += f" - {reason}"
        cheque.db_set("remarks", (cheque.remarks or "") + f"\n{remark}")
        returned_cheques.append(cheque_data.name)
    
    frappe.msgprint(_("{0} cheques returned with cash payment. Journal Entry {1} created.").format(
        len(returned_cheques),
        frappe.utils.get_link_to_form("Journal Entry", je.name)
    ))
    
    return {
        "journal_entry": je.name,
        "returned_cheques": returned_cheques,
        "total_amount": total_cheque_amount,
        "cash_received": cash_amount,
        "discount_given": discount_amount
    }


@frappe.whitelist()
def create_cheque_from_payment_entry(payment_entry, cheque_number, bank_name, cheque_date, due_date):
    """Create a cheque from payment entry"""
    if not payment_entry:
        frappe.throw(_("Payment Entry is required"))
    if not cheque_number:
        frappe.throw(_("Cheque Number is required"))
    pe = frappe.get_doc("Payment Entry", payment_entry)
    
    if pe.docstatus != 1:
        frappe.throw(_("Payment Entry must be submitted"))
    
    cheque = frappe.new_doc("Cheque")
    cheque.cheque_type = "Receivable" if pe.payment_type == "Receive" else "Payable"
    cheque.cheque_number = cheque_number
    cheque.bank_name = bank_name
    cheque.cheque_date = cheque_date
    cheque.due_date = due_date
    cheque.amount = pe.paid_amount
    cheque.currency = pe.paid_to_account_currency or pe.paid_from_account_currency
    cheque.party_type = pe.party_type
    cheque.party = pe.party
    cheque.payment_entry = pe.name
    
    # Get Property Sale Agreement from Payment Entry if available
    if hasattr(pe, 'property_sale_agreement') and pe.property_sale_agreement:
        cheque.property_sale_agreement = pe.property_sale_agreement
    
    # Get Property Unit from Payment Entry if available
    if hasattr(pe, 'property_unit') and pe.property_unit:
        cheque.property_unit = pe.property_unit
    
    # Get references from payment entry
    if pe.references:
        for ref in pe.references:
            if ref.reference_doctype == "Sales Invoice":
                cheque.sales_invoice = ref.reference_name
                # Try to get property unit and sale agreement from invoice
                invoice_data = frappe.db.get_value("Sales Invoice", ref.reference_name, 
                    ["property_unit", "property_sale_agreement"], as_dict=True)
                if invoice_data:
                    if invoice_data.get("property_unit") and not cheque.property_unit:
                        cheque.property_unit = invoice_data.property_unit
                    if invoice_data.get("property_sale_agreement") and not cheque.property_sale_agreement:
                        cheque.property_sale_agreement = invoice_data.property_sale_agreement
                break
    
    cheque.insert()
    
    # Link cheque to payment entry
    frappe.db.set_value("Payment Entry", payment_entry, "cheque", cheque.name)
    
    return cheque.name


@frappe.whitelist()
def get_cheques_for_collection(due_date=None):
    """Get list of cheques due for collection"""
    filters = {
        "status": "Under Collection",
        "docstatus": 1
    }
    
    if due_date:
        filters["due_date"] = ["<=", due_date]
    else:
        filters["due_date"] = ["<=", nowdate()]
    
    cheques = frappe.get_all("Cheque",
        filters=filters,
        fields=["name", "cheque_number", "bank_name", "party", "party_name", "amount", "due_date", "cheque_type"],
        order_by="due_date asc"
    )
    
    return cheques


@frappe.whitelist()
def bulk_collect_cheques(cheques, collection_date=None, bank_account=None):
    """Collect multiple cheques at once"""
    if isinstance(cheques, str):
        import json
        cheques = json.loads(cheques)
    
    collected = []
    errors = []
    
    for cheque_name in cheques:
        try:
            cheque = frappe.get_doc("Cheque", cheque_name)
            je = cheque.collect_cheque(collection_date, bank_account)
            collected.append({"cheque": cheque_name, "journal_entry": je})
        except Exception as e:
            errors.append({"cheque": cheque_name, "error": str(e)})
    
    return {"collected": collected, "errors": errors}


@frappe.whitelist()
def collect_cheque_api(cheque_name, collection_date=None, bank_account=None):
    """API method to collect a cheque from dashboard"""
    if not cheque_name:
        frappe.throw(_("Cheque name is required"))
    cheque = frappe.get_doc("Cheque", cheque_name)
    je = cheque.collect_cheque(collection_date, bank_account)
    return {"journal_entry": je}


@frappe.whitelist()
def mark_bounced_api(cheque_name, bounce_date=None, reason=None):
    """API method to mark a cheque as bounced from dashboard"""
    if not cheque_name:
        frappe.throw(_("Cheque name is required"))
    cheque = frappe.get_doc("Cheque", cheque_name)
    je = cheque.mark_bounced(bounce_date, reason)
    return {"journal_entry": je}
