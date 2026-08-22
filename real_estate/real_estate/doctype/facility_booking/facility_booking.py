import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime

from real_estate.permissions import check_create_permission


class FacilityBooking(Document):
    def validate(self):
        self.set_facility_defaults()
        self.validate_schedule()
        self.ensure_availability()

    def before_submit(self):
        self.status = "Confirmed"

    def on_submit(self):
        self.create_sales_invoice_if_required()

    def on_cancel(self):
        self.status = "Cancelled"
        self.cancel_sales_invoice()

    def set_facility_defaults(self):
        if not self.facility:
            return
        facility = frappe.db.get_value(
            "Bookable Facility",
            self.facility,
            ["is_active", "property", "company", "booking_fee"],
            as_dict=True,
        )
        if not facility:
            frappe.throw(_("Selected facility does not exist."))
        if not facility.is_active:
            frappe.throw(_("Facility {0} is not active.").format(self.facility))
        self.property = facility.property
        self.company = facility.company
        self.booking_fee = facility.booking_fee or 0

    def validate_schedule(self):
        if self.start_time and self.end_time:
            if get_datetime(self.start_time) >= get_datetime(self.end_time):
                frappe.throw(_("End Time must be after Start Time."))

    def ensure_availability(self):
        if not self.facility or not self.start_time or not self.end_time:
            return
        overlap = frappe.db.exists(
            "Facility Booking",
            {
                "name": ("!=", self.name or ""),
                "facility": self.facility,
                "status": ("in", ["Requested", "Confirmed"]),
                "docstatus": ("!=", 2),
                "start_time": ("<", self.end_time),
                "end_time": (">", self.start_time),
            },
        )
        if overlap:
            frappe.throw(_("Facility is already booked for the selected time range."))

    def create_sales_invoice_if_required(self):
        if not self.booking_fee or self.sales_invoice:
            return
        company = self.company or frappe.db.get_default("company")
        if not company:
            frappe.throw(_("A Company must be specified to create the booking invoice."))

        # Get income account from Real Estate Settings or Company defaults
        settings = frappe.get_single("Real Estate Settings")
        income_account = None
        
        # Try to get Booking Fees Income account from settings
        if settings.booking_fees_income_account:
            income_account = settings.booking_fees_income_account
        else:
            # Fallback to default income account from company
            income_account = frappe.db.get_value("Company", company, "default_income_account")
        
        if not income_account:
            frappe.throw(_("Please set Booking Fees Income Account in Real Estate Settings or Default Income Account in Company"))

        invoice = frappe.new_doc("Sales Invoice")
        invoice.customer = self.tenant
        invoice.company = company
        invoice.posting_date = get_datetime(self.start_time).date()
        invoice.append(
            "items",
            {
                "item_name": self.facility,
                "description": _("Facility booking fee for {0}").format(self.name),
                "qty": 1,
                "rate": self.booking_fee,
                "income_account": income_account,
            },
        )
        check_create_permission("Sales Invoice")
        invoice.insert(ignore_permissions=True)
        invoice.submit()
        self.db_set("sales_invoice", invoice.name)

    def cancel_sales_invoice(self):
        if not self.sales_invoice or not frappe.db.exists("Sales Invoice", self.sales_invoice):
            return
        invoice = frappe.get_doc("Sales Invoice", self.sales_invoice)
        if invoice.docstatus == 0:
            invoice.delete()
        elif invoice.docstatus == 1 and invoice.status != "Cancelled":
            invoice.cancel()
