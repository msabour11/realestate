import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, getdate, nowdate

from real_estate.permissions import check_create_permission


RENT_INTERVAL_MAP = {
    "Monthly": ("Month", 1),
    "Quarterly": ("Month", 3),
    "Half-Yearly": ("Month", 6),
    "Yearly": ("Year", 1),
}


class LeaseAgreement(Document):
    def validate(self):
        self.set_property_from_unit()
        self.validate_dates()

    def before_submit(self):
        self.status = "Active"

    def on_submit(self):
        self.update_property_unit_on_submit()
        self.create_rent_subscription()
        self.create_security_deposit_invoice()

    def on_cancel(self):
        self.status = "Cancelled"
        self.cleanup_related_documents()
        self.update_property_unit_on_termination()

    def on_update_after_submit(self):
        if self.status in {"Terminated", "Expired"}:
            stop_only = self.status == "Expired"
            # the deposit invoice stays: the deposit is refunded or kept separately
            self.cleanup_related_documents(stop_only=stop_only, keep_deposit=True)
            self.update_property_unit_on_termination()

    def set_property_from_unit(self):
        if self.property_unit:
            self.property = frappe.db.get_value("Property Unit", self.property_unit, "property")

    def validate_dates(self):
        if self.lease_end_date and self.lease_start_date:
            if getdate(self.lease_end_date) <= getdate(self.lease_start_date):
                frappe.throw(_("Lease End Date must be after Lease Start Date"))

    def update_property_unit_on_submit(self):
        frappe.db.set_value(
            "Property Unit",
            self.property_unit,
            {
                "status": "Occupied",
                "current_tenant": self.tenant,
                "current_lease_agreement": self.name,
            },
        )

    def update_property_unit_on_termination(self):
        frappe.db.set_value(
            "Property Unit",
            self.property_unit,
            {
                "status": "Vacant",
                "current_tenant": None,
                "current_lease_agreement": None,
            },
        )

    def create_rent_subscription(self):
        if self.subscription or not self.rent_amount or not self.rent_item:
            return

        plan_name = self.get_or_create_subscription_plan()
        subscription = frappe.new_doc("Subscription")
        subscription.party_type = "Customer"
        subscription.party = self.tenant
        subscription.company = self.company
        subscription.start_date = self.lease_start_date
        subscription.end_date = self.lease_end_date
        subscription.append("plans", {"plan": plan_name, "qty": 1})
        check_create_permission("Subscription")
        # Subscription is not submittable in v15: it is active once saved
        subscription.insert(ignore_permissions=True)
        self.db_set("subscription", subscription.name)

    def get_or_create_subscription_plan(self):
        billing_interval, billing_interval_count = RENT_INTERVAL_MAP.get(self.rent_cycle, ("Month", 1))
        plan_name = f"RENT-{self.rent_item}-{self.company}-{billing_interval}-{billing_interval_count}"

        if not frappe.db.exists("Subscription Plan", plan_name):
            currency = frappe.db.get_value("Company", self.company, "default_currency")
            plan = frappe.new_doc("Subscription Plan")
            plan.plan_name = plan_name
            plan.currency = currency
            plan.item = self.rent_item
            plan.price_determination = "Fixed Rate"
            plan.cost = self.rent_amount
            plan.billing_interval = billing_interval
            plan.billing_interval_count = billing_interval_count
            check_create_permission("Subscription Plan")
            plan.insert(ignore_permissions=True)

        return plan_name

    def create_security_deposit_invoice(self):
        if (
            not self.collect_security_deposit
            or self.security_deposit_amount <= 0
            or self.security_deposit_invoice
        ):
            return

        if not self.security_deposit_item:
            frappe.throw(_("Security Deposit Item is required to create the invoice."))

        invoice = frappe.new_doc("Sales Invoice")
        invoice.customer = self.tenant
        invoice.company = self.company
        invoice.set_posting_time = 1
        invoice.posting_date = self.lease_start_date
        invoice.due_date = self.lease_start_date
        invoice.append(
            "items",
            {
                "item_code": self.security_deposit_item,
                "qty": 1,
                "rate": self.security_deposit_amount,
                "description": _("Security deposit for lease {0}").format(self.name),
            },
        )
        check_create_permission("Sales Invoice")
        invoice.insert(ignore_permissions=True)
        self.db_set("security_deposit_invoice", invoice.name)

    def cleanup_related_documents(self, stop_only=False, keep_deposit=False):
        if self.subscription and frappe.db.exists("Subscription", self.subscription):
            subscription = frappe.get_doc("Subscription", self.subscription)
            if stop_only:
                subscription.cancel_subscription_at_period_end()
            elif subscription.status != "Cancelled":
                # ERPNext compares nowdate() (a string) with current_invoice_start (a date)
                # and raises TypeError; ISO strings on both sides compare correctly
                if subscription.current_invoice_start:
                    subscription.current_invoice_start = str(subscription.current_invoice_start)
                subscription.cancel_subscription()

        if not keep_deposit and self.security_deposit_invoice and frappe.db.exists(
            "Sales Invoice", self.security_deposit_invoice
        ):
            invoice = frappe.get_doc("Sales Invoice", self.security_deposit_invoice)
            # this lease links to the invoice, which would block deleting or cancelling it
            self.db_set("security_deposit_invoice", None)
            if invoice.docstatus == 0:
                invoice.delete()
            elif invoice.docstatus == 1 and invoice.status != "Cancelled":
                invoice.cancel()


def process_lease_expiries():
    today = getdate(nowdate())
    thirty = add_days(today, 30)
    sixty = add_days(today, 60)
    ninety = add_days(today, 90)

    send_reminders_for_date(thirty)
    send_reminders_for_date(sixty)
    send_reminders_for_date(ninety)

    # mark expired leases
    expired = frappe.get_all(
        "Lease Agreement",
        filters={
            "docstatus": 1,
            "status": "Active",
            "lease_end_date": ("<", today),
        },
        pluck="name",
    )

    for lease_name in expired:
        lease = frappe.get_doc("Lease Agreement", lease_name)
        lease.db_set("status", "Expired")
        lease.cleanup_related_documents(stop_only=True)
        lease.update_property_unit_on_termination()


def send_reminders_for_date(target_date):
    leases = frappe.get_all(
        "Lease Agreement",
        filters={
            "docstatus": 1,
            "status": "Active",
            "lease_end_date": target_date,
        },
        fields=["name", "tenant", "property_unit", "lease_end_date"],
    )

    if not leases:
        return

    for lease in leases:
        recipient = frappe.db.get_value("Customer", lease.tenant, "email_id")
        if not recipient:
            continue

        message = _(
            "Lease {0} for unit {1} will expire on {2}."
        ).format(
            lease.name,
            lease.property_unit,
            frappe.format_value(lease.lease_end_date, {"fieldtype": "Date"}),
        )

        frappe.sendmail(
            recipients=[recipient],
            subject=_("Lease Expiry Reminder"),
            message=message,
        )
