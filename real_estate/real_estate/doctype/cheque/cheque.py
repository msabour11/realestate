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
        if not self.currency:
            company = self.get_company()
            if company:
                self.currency = frappe.get_cached_value("Company", company, "default_currency")

    def before_submit(self):
        self.status = "Under Collection"

    def on_submit(self):
        self.update_payment_entry_cheque_status()

    def on_cancel(self):
        self.cancel_cheque_journal_entries()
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
        """Informational: where the cheque sits and which party account it settles"""
        cheque_account = self.get_cheque_account(throw=False)
        party_account = self.get_party_account(throw=False)
        if self.is_receivable:
            self.debit_account = self.debit_account or cheque_account
            self.credit_account = self.credit_account or party_account
        else:
            self.debit_account = self.debit_account or party_account
            self.credit_account = self.credit_account or cheque_account

    def update_payment_entry_cheque_status(self):
        """Update linked payment entry with cheque reference"""
        if self.payment_entry:
            frappe.db.set_value("Payment Entry", self.payment_entry, "cheque", self.name if self.docstatus == 1 else None)

    # ------------------------------------------------------------------
    # accounts
    # ------------------------------------------------------------------
    @property
    def is_receivable(self):
        return self.cheque_type != "Payable"

    def _payment_entry(self):
        if not self.payment_entry:
            return None
        return frappe.db.get_value("Payment Entry", self.payment_entry,
            ["payment_type", "paid_from", "paid_to", "company", "party_type", "party"], as_dict=True)

    def get_cheque_account(self, throw=True):
        """The account the cheque is held in: the one its Payment Entry posted to.

        Using the Payment Entry's account (not a setting) keeps every later entry
        balancing the same account, whatever the Mode of Payment points to."""
        pe = self._payment_entry()
        if pe:
            return pe.paid_to if pe.payment_type == "Receive" else pe.paid_from
        account = frappe.db.get_single_value("Real Estate Settings", "cheques_under_collection_account")
        if not account and throw:
            frappe.throw(_("Please set Cheques Under Collection Account in Real Estate Settings"))
        return account

    def get_party_account(self, throw=True):
        """The customer's receivable (or supplier's payable) account the cheque settles."""
        pe = self._payment_entry()
        if pe:
            return pe.paid_from if pe.payment_type == "Receive" else pe.paid_to
        company = self.get_company()
        if self.party_type and self.party and company:
            from erpnext.accounts.party import get_party_account
            return get_party_account(self.party_type, self.party, company)
        account = frappe.db.get_single_value("Real Estate Settings", "default_receivable_account")
        if not account and throw:
            frappe.throw(_("Cannot find the party account for cheque {0}").format(self.name))
        return account

    def get_company(self):
        pe = self._payment_entry()
        if pe:
            return pe.company
        account = frappe.db.get_single_value("Real Estate Settings", "cheques_under_collection_account")
        if account:
            return frappe.db.get_value("Account", account, "company")
        return frappe.db.get_single_value("Real Estate Settings", "default_company")

    def get_invoice_reference(self):
        """(doctype, name, payment_term) of the invoice this cheque paid"""
        if self.payment_entry:
            ref = frappe.db.get_value("Payment Entry Reference",
                {"parent": self.payment_entry, "reference_doctype": ["in", ["Sales Invoice", "Purchase Invoice"]]},
                ["reference_doctype", "reference_name", "payment_term"], as_dict=True, order_by="idx asc")
            if ref:
                return ref.reference_doctype, ref.reference_name, ref.payment_term
        if self.sales_invoice:
            return "Sales Invoice", self.sales_invoice, None
        return None, None, None

    def _party_line(self):
        """Journal line on the party account, linked to the invoice so it reopens it"""
        line = {"account": self.get_party_account(), "party_type": self.party_type, "party": self.party}
        ref_doctype, ref_name, _term = self.get_invoice_reference()
        if ref_name:
            line.update({"reference_type": ref_doctype, "reference_name": ref_name})
        return line

    def _make_journal_entry(self, posting_date, remark, debit_lines, credit_lines):
        """debit_lines / credit_lines: lists of (line_dict, amount), written for a
        receivable cheque. For a payable cheque the sides are swapped."""
        if not self.is_receivable:
            debit_lines, credit_lines = credit_lines, debit_lines

        dimensions = self._get_account_dimensions()
        je = frappe.new_doc("Journal Entry")
        je.posting_date = posting_date
        je.voucher_type = "Journal Entry"
        je.company = self.get_company()
        je.cheque_no = self.cheque_number
        je.cheque_date = self.cheque_date
        je.user_remark = remark
        for lines, side in ((debit_lines, "debit_in_account_currency"), (credit_lines, "credit_in_account_currency")):
            for line, amount in lines:
                row = dict(line)
                row[side] = flt(amount, self.precision("amount"))
                if not row.get("party_type"):
                    row.setdefault("project", dimensions.get("project"))
                    row.setdefault("cost_center", dimensions.get("cost_center"))
                je.append("accounts", row)
        je.cheque = self.name

        check_create_permission("Journal Entry")
        check_submit_permission("Journal Entry")
        je.insert(ignore_permissions=True)
        je.submit()
        return je.name

    def _adjust_payment_schedule(self, paid):
        """Move this cheque's amount back to unpaid (paid=False) or to paid (paid=True)
        on the invoice's payment schedule row, so the schedule matches the ledger."""
        ref_doctype, ref_name, term = self.get_invoice_reference()
        if not (ref_name and term):
            return
        row = frappe.db.get_value("Payment Schedule",
            {"parent": ref_name, "parenttype": ref_doctype, "payment_term": term},
            ["name", "paid_amount", "outstanding"], as_dict=True)
        if not row:
            return
        delta = flt(self.amount) if paid else -flt(self.amount)
        frappe.db.set_value("Payment Schedule", row.name, {
            "paid_amount": flt(row.paid_amount) + delta,
            "outstanding": flt(row.outstanding) - delta,
        }, update_modified=False)

    def _check_amounts(self, cash_amount, discount_amount, total):
        precision = self.precision("amount")
        if flt(cash_amount + discount_amount, precision) != flt(total, precision):
            frappe.throw(_("Cash amount ({0}) + Discount ({1}) must equal cheque amount ({2})").format(
                cash_amount, discount_amount, total))

    def _append_remark(self, text):
        self.db_set("remarks", ((self.remarks or "") + "\n" + text).strip())

    # ------------------------------------------------------------------
    # actions
    # ------------------------------------------------------------------
    @frappe.whitelist()
    def collect_cheque(self, collection_date=None, bank_account=None):
        """The bank cleared the cheque: move it from the cheque account to the bank."""
        if self.status != "Under Collection":
            frappe.throw(_("Only cheques under collection can be collected"))

        collection_date = collection_date or nowdate()
        bank_account = bank_account or frappe.db.get_single_value("Real Estate Settings", "default_bank_account")
        if not bank_account:
            frappe.throw(_("Please specify bank account or set Default Bank Account in Real Estate Settings"))

        cheque_account = self.get_cheque_account()
        if bank_account == cheque_account:
            frappe.throw(_("The cheque was already posted to {0}. Point the cheque Mode of Payment to a Cheques Under Collection account.").format(bank_account))

        verb = _("Cheque collection") if self.is_receivable else _("Cheque cleared")
        je = self._make_journal_entry(collection_date,
            _("{0}: {1} - {2}").format(verb, self.cheque_number, self.party_name or self.party),
            debit_lines=[({"account": bank_account}, self.amount)],
            credit_lines=[({"account": cheque_account}, self.amount)])

        self.db_set({"status": "Collected", "collection_date": collection_date,
            "collected_in_account": bank_account, "collection_journal_entry": je})

        frappe.msgprint(_("Cheque collected successfully. Journal Entry {0} created.").format(
            frappe.utils.get_link_to_form("Journal Entry", je)))
        return je

    @frappe.whitelist()
    def mark_bounced(self, bounce_date=None, reason=None):
        """The cheque bounced: the party owes the amount again and the invoice is reopened."""
        if self.status not in ["Under Collection", "Collected"]:
            frappe.throw(_("Only cheques under collection or collected can be marked as bounced"))

        bounce_date = bounce_date or nowdate()
        if self.status == "Collected":
            # the bank took the money back out
            from_account = self.collected_in_account or frappe.db.get_single_value("Real Estate Settings", "default_bank_account")
        else:
            from_account = self.get_cheque_account()

        je = self._make_journal_entry(bounce_date,
            _("Cheque bounced: {0} - {1}").format(self.cheque_number, reason or ""),
            debit_lines=[(self._party_line(), self.amount)],
            credit_lines=[({"account": from_account}, self.amount)])

        self._adjust_payment_schedule(paid=False)
        self.db_set({"status": "Bounced", "reversal_journal_entry": je})
        self._append_remark(_("Bounced: {0}").format(reason or ""))
        update_linked_sale_agreement(self)

        frappe.msgprint(_("Cheque marked as bounced. Journal Entry {0} created and the invoice is reopened.").format(
            frappe.utils.get_link_to_form("Journal Entry", je)))
        return je

    @frappe.whitelist()
    def return_cheque(self, return_date=None, reason=None):
        """The cheque is handed back to the party: the amount is owed again."""
        if self.status != "Under Collection":
            frappe.throw(_("Only cheques under collection can be returned"))

        return_date = return_date or nowdate()
        je = self._make_journal_entry(return_date,
            _("Cheque returned: {0} - {1}").format(self.cheque_number, reason or ""),
            debit_lines=[(self._party_line(), self.amount)],
            credit_lines=[({"account": self.get_cheque_account()}, self.amount)])

        self._adjust_payment_schedule(paid=False)
        self.db_set({"status": "Returned", "reversal_journal_entry": je})
        self._append_remark(_("Returned: {0}").format(reason or ""))
        update_linked_sale_agreement(self)

        frappe.msgprint(_("Cheque returned. Journal Entry {0} created and the invoice is reopened.").format(
            frappe.utils.get_link_to_form("Journal Entry", je)))
        return je

    def cancel_cheque_journal_entries(self):
        """Undo this cheque's own entries, newest first, when the cheque is cancelled."""
        settlement = self.settlement_journal_entry
        if settlement and frappe.db.get_value("Journal Entry", settlement, "docstatus") == 1:
            shared = frappe.db.count("Cheque", {"settlement_journal_entry": settlement, "docstatus": 1,
                "name": ["!=", self.name]})
            if shared:
                frappe.throw(_("Journal Entry {0} settles several cheques. Cancel that Journal Entry first: its cheques go back to Under Collection.").format(settlement))
            frappe.get_doc("Journal Entry", settlement).cancel()

        if self.reversal_journal_entry and frappe.db.get_value("Journal Entry", self.reversal_journal_entry, "docstatus") == 1:
            frappe.get_doc("Journal Entry", self.reversal_journal_entry).cancel()
            self._adjust_payment_schedule(paid=True)

        if self.collection_journal_entry and frappe.db.get_value("Journal Entry", self.collection_journal_entry, "docstatus") == 1:
            frappe.get_doc("Journal Entry", self.collection_journal_entry).cancel()

        update_linked_sale_agreement(self)

    def _get_account_dimensions(self):
        """Get account dimensions (project, cost_center) from related documents"""
        dimensions = {"project": None, "cost_center": None}

        if self.payment_entry:
            pe = frappe.db.get_value("Payment Entry", self.payment_entry, ["project", "cost_center"], as_dict=True)
            if pe:
                dimensions.update({"project": pe.project, "cost_center": pe.cost_center})

        if not dimensions["project"] and self.sales_invoice:
            si = frappe.db.get_value("Sales Invoice", self.sales_invoice, ["project", "cost_center"], as_dict=True)
            if si:
                dimensions["project"] = si.project
                dimensions["cost_center"] = dimensions["cost_center"] or si.cost_center

        if not dimensions["project"] and self.property_sale_agreement:
            dimensions["project"] = frappe.db.get_value("Property Sale Agreement", self.property_sale_agreement, "project")

        return dimensions

    def _settlement_accounts(self, cash_account, discount_amount, discount_account):
        settings = frappe.get_single("Real Estate Settings")
        cash_account = cash_account or settings.default_bank_account
        if not cash_account:
            frappe.throw(_("Please specify cash/bank account"))
        if discount_amount > 0:
            discount_account = discount_account or settings.discount_allowed_account
            if not discount_account:
                frappe.throw(_("Please specify discount account or set it in Real Estate Settings"))
        return cash_account, discount_account

    def _settlement_lines(self, cash_amount, discount_amount, cash_account, discount_account):
        debit = [({"account": cash_account}, cash_amount)]
        if discount_amount > 0:
            debit.append(({"account": discount_account}, discount_amount))
        credit = [({"account": self.get_cheque_account()}, self.amount)]
        return debit, credit

    @frappe.whitelist()
    def get_cash_settlement_preview(self, cash_amount, discount_amount=0, payment_date=None,
                                     cash_account=None, discount_account=None):
        """Get preview of Journal Entry for cash settlement (without creating it)"""
        if self.status != "Under Collection":
            frappe.throw(_("Only cheques under collection can be returned with cash payment"))
        if not self.is_receivable:
            frappe.throw(_("Cash settlement is only available for receivable cheques"))

        payment_date = payment_date or nowdate()
        cash_amount, discount_amount = flt(cash_amount), flt(discount_amount)
        self._check_amounts(cash_amount, discount_amount, self.amount)
        cash_account, discount_account = self._settlement_accounts(cash_account, discount_amount, discount_account)
        dimensions = self._get_account_dimensions()
        debit, credit = self._settlement_lines(cash_amount, discount_amount, cash_account, discount_account)

        accounts = [{"account": line["account"],
            "account_name": frappe.db.get_value("Account", line["account"], "account_name"),
            "debit": amount if is_debit else 0, "credit": 0 if is_debit else amount,
            "project": dimensions.get("project"), "cost_center": dimensions.get("cost_center")}
            for lines, is_debit in ((debit, True), (credit, False)) for line, amount in lines]

        return {
            "cheque": self.name,
            "cheque_number": self.cheque_number,
            "cheque_amount": self.amount,
            "cash_amount": cash_amount,
            "discount_amount": discount_amount,
            "payment_date": payment_date,
            "company": self.get_company(),
            "project": dimensions.get("project"),
            "cost_center": dimensions.get("cost_center"),
            "accounts": accounts,
            "user_remark": _("Cheque returned with cash settlement: {0} - Cash: {1}, Discount: {2}").format(
                self.cheque_number, cash_amount, discount_amount),
        }

    @frappe.whitelist()
    def return_with_cash_payment(self, cash_amount, discount_amount=0, payment_date=None,
                                  cash_account=None, discount_account=None, reason=None):
        """Return the cheque and take cash (plus an optional discount) instead.
        The invoice stays paid: the cash replaces the cheque."""
        if self.status != "Under Collection":
            frappe.throw(_("Only cheques under collection can be returned with cash payment"))
        if not self.is_receivable:
            frappe.throw(_("Cash settlement is only available for receivable cheques"))

        payment_date = payment_date or nowdate()
        cash_amount, discount_amount = flt(cash_amount), flt(discount_amount)
        self._check_amounts(cash_amount, discount_amount, self.amount)
        cash_account, discount_account = self._settlement_accounts(cash_account, discount_amount, discount_account)
        debit, credit = self._settlement_lines(cash_amount, discount_amount, cash_account, discount_account)

        je = self._make_journal_entry(payment_date,
            _("Cheque returned with cash settlement: {0} - Cash: {1}, Discount: {2}").format(
                self.cheque_number, cash_amount, discount_amount),
            debit_lines=debit, credit_lines=credit)

        self.db_set({"status": "Settled", "settlement_amount": cash_amount,
            "discount_amount": discount_amount, "settlement_journal_entry": je})
        remark = f"Settled with cash payment: {cash_amount}"
        if discount_amount > 0:
            remark += f", Discount: {discount_amount}"
        if reason:
            remark += f" - {reason}"
        self._append_remark(remark)

        frappe.msgprint(_("Cheque settled with cash payment. Journal Entry {0} created.").format(
            frappe.utils.get_link_to_form("Journal Entry", je)))
        return je


def on_journal_entry_cancel(doc, method=None):
    """A cheque entry cancelled on its own puts its cheques back one step.
    Runs before Frappe's link check, so clearing the links here lets the cancel through."""
    for c in frappe.get_all("Cheque", filters={"docstatus": 1, "settlement_journal_entry": doc.name}, pluck="name"):
        frappe.db.set_value("Cheque", c, {"status": "Under Collection", "settlement_journal_entry": None,
            "settlement_amount": 0, "discount_amount": 0})

    for c in frappe.get_all("Cheque", filters={"docstatus": 1, "reversal_journal_entry": doc.name}, pluck="name"):
        cheque = frappe.get_doc("Cheque", c)
        cheque._adjust_payment_schedule(paid=True)
        collected = cheque.collection_journal_entry and frappe.db.get_value(
            "Journal Entry", cheque.collection_journal_entry, "docstatus") == 1
        cheque.db_set({"status": "Collected" if collected else "Under Collection", "reversal_journal_entry": None})
        update_linked_sale_agreement(cheque)

    for c in frappe.get_all("Cheque", filters={"docstatus": 1, "collection_journal_entry": doc.name},
            fields=["name", "status"]):
        if c.status != "Collected":
            frappe.throw(_("Cheque {0} is {1}: cancel its bounce entry first.").format(c.name, _(c.status)))
        frappe.db.set_value("Cheque", c.name, {"status": "Under Collection", "collection_journal_entry": None,
            "collection_date": None, "collected_in_account": None})


def update_linked_sale_agreement(cheque):
    if cheque.property_sale_agreement:
        from real_estate.real_estate.doctype.property_sale_agreement.property_sale_agreement import (
            update_sale_agreement_totals,
        )
        update_sale_agreement_totals(cheque.property_sale_agreement)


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
    dimensions = {"project": None, "cost_center": None}
    si = frappe.db.get_value("Sales Invoice", sales_invoice,
        ["project", "cost_center", "property_sale_agreement"], as_dict=True)
    if si:
        dimensions["project"] = si.project
        dimensions["cost_center"] = si.cost_center
        if not dimensions["project"] and si.property_sale_agreement:
            dimensions["project"] = frappe.db.get_value("Property Sale Agreement", si.property_sale_agreement, "project")
    return dimensions


def _bulk_settlement_plan(sales_invoice, cash_amount, discount_amount, cash_account, discount_account):
    """Cheques under collection on the invoice and the journal lines that settle them with cash"""
    cash_amount, discount_amount = flt(cash_amount), flt(discount_amount)
    names = frappe.get_all("Cheque",
        filters={"sales_invoice": sales_invoice, "status": "Under Collection", "docstatus": 1,
            "cheque_type": "Receivable"},
        pluck="name", order_by="due_date asc")
    if not names:
        frappe.throw(_("No cheques under collection found for this invoice"))
    cheques = [frappe.get_doc("Cheque", n) for n in names]

    precision = cheques[0].precision("amount")
    total = flt(sum(flt(c.amount) for c in cheques), precision)
    if flt(cash_amount + discount_amount, precision) != total:
        frappe.throw(_("Cash amount ({0}) + Discount ({1}) must equal total cheque amount ({2})").format(
            cash_amount, discount_amount, total))

    cash_account, discount_account = cheques[0]._settlement_accounts(cash_account, discount_amount, discount_account)

    # each cheque is credited from the account its own Payment Entry used
    credit_by_account = {}
    for c in cheques:
        account = c.get_cheque_account()
        credit_by_account[account] = credit_by_account.get(account, 0) + flt(c.amount)

    debit = [(cash_account, cash_amount)]
    if discount_amount > 0:
        debit.append((discount_account, discount_amount))
    return {"cheques": cheques, "total": total, "cash_amount": cash_amount, "discount_amount": discount_amount,
        "company": cheques[0].get_company(), "debit": debit, "credit": list(credit_by_account.items())}


@frappe.whitelist()
def get_bulk_settlement_preview(sales_invoice, cash_amount, discount_amount=0, payment_date=None,
                                 cash_account=None, discount_account=None):
    """Get preview of Journal Entry for bulk cash settlement (without creating it)"""
    payment_date = payment_date or nowdate()
    plan = _bulk_settlement_plan(sales_invoice, cash_amount, discount_amount, cash_account, discount_account)
    dimensions = _get_invoice_dimensions(sales_invoice)
    accounts = [{"account": account, "account_name": frappe.db.get_value("Account", account, "account_name"),
        "debit": amount if is_debit else 0, "credit": 0 if is_debit else amount,
        "project": dimensions.get("project"), "cost_center": dimensions.get("cost_center")}
        for lines, is_debit in ((plan["debit"], True), (plan["credit"], False)) for account, amount in lines]
    return {
        "sales_invoice": sales_invoice,
        "cheques": [{"name": c.name, "amount": c.amount, "cheque_number": c.cheque_number, "due_date": c.due_date}
            for c in plan["cheques"]],
        "cheque_count": len(plan["cheques"]),
        "total_cheque_amount": plan["total"],
        "cash_amount": plan["cash_amount"],
        "discount_amount": plan["discount_amount"],
        "payment_date": payment_date,
        "company": plan["company"],
        "project": dimensions.get("project"),
        "cost_center": dimensions.get("cost_center"),
        "accounts": accounts,
        "user_remark": _("Bulk cheque return with cash settlement for {0} - Cash: {1}, Discount: {2}").format(
            sales_invoice, plan["cash_amount"], plan["discount_amount"]),
    }


@frappe.whitelist()
def return_all_cheques_with_cash(sales_invoice, cash_amount, discount_amount=0, payment_date=None,
                                  cash_account=None, discount_account=None, reason=None):
    """Return all cheques for a sales invoice and settle with cash payment"""
    payment_date = payment_date or nowdate()
    plan = _bulk_settlement_plan(sales_invoice, cash_amount, discount_amount, cash_account, discount_account)
    dimensions = _get_invoice_dimensions(sales_invoice)

    je = frappe.new_doc("Journal Entry")
    je.posting_date = payment_date
    je.voucher_type = "Journal Entry"
    je.company = plan["company"]
    je.user_remark = _("Bulk cheque return with cash settlement for {0} - Cash: {1}, Discount: {2}").format(
        sales_invoice, plan["cash_amount"], plan["discount_amount"])
    for lines, side in ((plan["debit"], "debit_in_account_currency"), (plan["credit"], "credit_in_account_currency")):
        for account, amount in lines:
            je.append("accounts", {"account": account, side: amount,
                "project": dimensions.get("project"), "cost_center": dimensions.get("cost_center")})

    check_create_permission("Journal Entry")
    check_submit_permission("Journal Entry")
    je.insert(ignore_permissions=True)
    je.submit()

    returned_cheques = []
    for cheque in plan["cheques"]:
        cheque.db_set({"status": "Settled", "settlement_journal_entry": je.name})
        remark = f"Settled with bulk cash payment - JE: {je.name}"
        if reason:
            remark += f" - {reason}"
        cheque._append_remark(remark)
        returned_cheques.append(cheque.name)

    frappe.msgprint(_("{0} cheques returned with cash payment. Journal Entry {1} created.").format(
        len(returned_cheques), frappe.utils.get_link_to_form("Journal Entry", je.name)))

    return {
        "journal_entry": je.name,
        "returned_cheques": returned_cheques,
        "total_amount": plan["total"],
        "cash_received": plan["cash_amount"],
        "discount_given": plan["discount_amount"],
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
    return {"journal_entry": cheque.mark_bounced(bounce_date, reason)}
