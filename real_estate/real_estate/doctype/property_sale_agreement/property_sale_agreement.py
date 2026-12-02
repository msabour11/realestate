import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from real_estate.permissions import check_create_permission


class PropertySaleAgreement(Document):
    def validate(self):
        self.set_property_from_unit()
        self.calculate_totals()

    def before_submit(self):
        self.status = "Active"

    def on_submit(self):
        self.update_property_unit_status("Sold")
        if self.booking:
            # also covers an amended agreement taking over from a cancelled one
            frappe.db.set_value("Unit Booking", self.booking, {
                "converted_to_sale": 1, "sale_agreement": self.name, "status": "Converted to Sale"})

    def on_cancel(self):
        self.status = "Cancelled"
        self.db_set("status", "Cancelled")
        booking_active = self.booking and frappe.db.get_value("Unit Booking", self.booking, "docstatus") == 1
        if booking_active:
            # the booking links back to this agreement, which would block the cancel:
            # put the booking back to Active so it can be converted again (or amended)
            frappe.db.set_value("Unit Booking", self.booking, {
                "converted_to_sale": 0, "sale_agreement": None, "status": "Active"})
            frappe.db.set_value("Property Unit", self.property_unit, {
                "status": "Reserved", "current_buyer": None, "sale_agreement": None})
        else:
            self.update_property_unit_status("Available")

    def set_property_from_unit(self):
        if self.property_unit:
            unit_doc = frappe.get_doc("Property Unit", self.property_unit)
            self.property = unit_doc.property
            if not self.sale_price:
                self.sale_price = unit_doc.sale_price
            if not self.unit_area:
                self.unit_area = unit_doc.square_footage
            if not self.floor_number:
                self.floor_number = unit_doc.floor_number
            if not self.unit_type:
                self.unit_type = unit_doc.unit_type

    def calculate_totals(self):
        """Calculate financial totals"""
        if self.original_price and self.sale_price:
            self.discount_amount = self.original_price - self.sale_price
            if self.original_price > 0:
                self.discount_percentage = (self.discount_amount / self.original_price) * 100
        
        if self.sale_price and self.unit_area and self.unit_area > 0:
            self.price_per_sqm = self.sale_price / self.unit_area
        
        if self.price_includes_vat and self.sale_price:
            settings = frappe.get_single("Real Estate Settings")
            vat_rate = (getattr(settings, "vat_rate", None) or 15) / 100
            self.vat_amount = self.sale_price * vat_rate
            self.net_price = self.sale_price + self.vat_amount
        else:
            self.net_price = self.sale_price or 0

    def update_property_unit_status(self, status):
        if not self.property_unit:
            return
        sold = status == "Sold"
        frappe.db.set_value("Property Unit", self.property_unit, {
            "status": status,
            "current_buyer": self.buyer if sold else None,
            "sale_agreement": self.name if sold else None,
        })

    @frappe.whitelist()
    def create_sales_invoice(self):
        """
        Create a single Sales Invoice for the full property value
        using ERPNext standard Payment Terms for installments
        """
        if not self.buyer:
            frappe.throw(_("Please set a Buyer before creating invoice"))
        
        if not self.sale_price or self.sale_price <= 0:
            frappe.throw(_("Please set a valid Sale Price"))
        
        # Check if invoice already exists
        existing = frappe.db.exists("Sales Invoice", {
            "property_sale_agreement": self.name,
            "docstatus": ["!=", 2]
        })
        if existing:
            frappe.throw(_("Sales Invoice {0} already exists for this agreement").format(existing))
        
        # Get the item for property sale
        item_code = "PROP-SALE"
        if not frappe.db.exists("Item", item_code):
            frappe.throw(_("Item {0} not found. Please run the install script.").format(item_code))
        
        # Create Sales Invoice
        invoice = frappe.new_doc("Sales Invoice")
        invoice.customer = self.buyer
        invoice.company = self.company
        # keep the agreement date: without set_posting_time ERPNext resets the posting
        # date to today and a back-dated agreement fails on "Due Date before Posting Date"
        invoice.set_posting_time = 1
        invoice.posting_date = self.agreement_date or frappe.utils.nowdate()
        invoice.due_date = self.agreement_date or frappe.utils.nowdate()
        
        # Set Payment Terms Template if selected
        if getattr(self, 'payment_terms_template', None):
            invoice.payment_terms_template = self.payment_terms_template
        
        # Get unit details for better description
        unit_name = self.property_unit
        project_name = self.project or ""
        buyer_name = self.buyer_name or self.buyer
        
        if self.property_unit:
            unit_doc = frappe.get_doc("Property Unit", self.property_unit)
            unit_name = unit_doc.unit_name or self.property_unit
        
        # Add item
        invoice.append("items", {
            "item_code": item_code,
            "item_name": f"بيع وحدة عقارية - {unit_name}",
            "description": f"""
            <b>Property Sale</b><br>
            Unit: {unit_name}<br>
            Project: {project_name}<br>
            Buyer: {buyer_name}<br>
            Agreement: {self.name}
            """,
            "qty": 1,
            "rate": self.sale_price,
            "income_account": self.get_income_account()
        })
        
        # Set Real Estate custom fields
        invoice.property_sale_agreement = self.name
        invoice.property_unit = self.property_unit
        invoice.real_estate_project = self.project  # Custom field
        invoice.project = self.project  # Standard ERPNext field for project tracking
        invoice.payment_type_re = "Property Sale"
        
        # Add Sales Team for commission tracking (ERPNext standard)
        if getattr(self, 'sales_person', None):
            commission_rate = getattr(self, 'commission_percentage', 0) or 2
            invoice.append("sales_team", {
                "sales_person": self.sales_person,
                "allocated_percentage": 100,
                "commission_rate": commission_rate,
                "allocated_amount": self.sale_price,
                "incentives": (self.sale_price or 0) * commission_rate / 100
            })
        
        # Add Sales Partner if exists (sales_agent field)
        if getattr(self, 'sales_agent', None):
            invoice.sales_partner = self.sales_agent
            invoice.commission_rate = getattr(self, 'commission_percentage', 0) or 2
        
        check_create_permission("Sales Invoice")
        invoice.insert(ignore_permissions=True)
        
        # Update this agreement with invoice reference
        self.db_set("sales_invoice", invoice.name)
        
        frappe.msgprint(_("Sales Invoice {0} created successfully").format(
            frappe.utils.get_link_to_form("Sales Invoice", invoice.name)
        ))
        
        return invoice.name

    def get_income_account(self):
        """Get the income account for real estate sales"""
        company = self.company
        if not company:
            company = frappe.db.get_single_value("Global Defaults", "default_company")
        
        if company:
            abbr = frappe.db.get_value("Company", company, "abbr")
            account = f"Property Sales Income - {abbr}"
            if frappe.db.exists("Account", account):
                return account
        
        return None


@frappe.whitelist()
def create_sales_invoice(docname):
    """Whitelisted method to create sales invoice from client"""
    doc = frappe.get_doc("Property Sale Agreement", docname)
    return doc.create_sales_invoice()


def update_sale_agreement_totals(agreement):
    """Paid / outstanding of an agreement, from its submitted sales invoices"""
    if not agreement or not frappe.db.exists("Property Sale Agreement", agreement):
        return
    totals = frappe.get_all("Sales Invoice",
        filters={"property_sale_agreement": agreement, "docstatus": 1},
        fields=["sum(grand_total) as total", "sum(outstanding_amount) as outstanding"])[0]
    total, outstanding = flt(totals.total), flt(totals.outstanding)
    frappe.db.set_value("Property Sale Agreement", agreement, {
        "total_paid": total - outstanding,
        "total_outstanding": outstanding,
    }, update_modified=False)


def on_sales_invoice_change(doc, method):
    if doc.get("property_sale_agreement"):
        if method == "on_cancel" and frappe.db.get_value(
            "Property Sale Agreement", doc.property_sale_agreement, "sales_invoice") == doc.name:
            # the agreement links back to its invoice, which would block the cancel;
            # clearing it also frees the agreement for a corrected invoice
            frappe.db.set_value("Property Sale Agreement", doc.property_sale_agreement, "sales_invoice", None)
        update_sale_agreement_totals(doc.property_sale_agreement)
