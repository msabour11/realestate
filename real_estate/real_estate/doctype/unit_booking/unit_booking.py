# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import nowdate, flt, getdate, add_days

from real_estate.permissions import check_create_permission


class UnitBooking(Document):
    def validate(self):
        self.validate_unit_availability()
        self.calculate_booking_percentage()
        self.calculate_discount()
        self.calculate_monthly_installment()
        self.set_expiry_date()

    def on_submit(self):
        self.reserve_unit()
        self.create_customer_if_not_exists()

    def on_cancel(self):
        self.db_set("status", "Cancelled")
        if not self.cancellation_date:
            self.db_set("cancellation_date", nowdate())
        self.release_unit()

    def validate_unit_availability(self):
        """Check if unit is available for booking"""
        if not self.unit:
            return
            
        unit_status = frappe.db.get_value("Property Unit", self.unit, "status")
        
        # Skip validation if this is an update to existing booking
        existing_booking = frappe.db.get_value(
            "Unit Booking",
            {
                "unit": self.unit,
                "status": ["in", ["Active", "Draft"]],
                "name": ["!=", self.name],
                "docstatus": ["!=", 2],
            },
            "name"
        )
        
        if existing_booking and self.docstatus == 0:
            frappe.throw(_("Unit {0} already has an active booking: {1}").format(
                self.unit, existing_booking
            ))
        
        if unit_status in ["Sold", "Sold (Pending Handover)"] and not self.converted_to_sale:
            frappe.throw(_("Unit {0} is already sold").format(self.unit))

    def calculate_booking_percentage(self):
        """Calculate booking amount as percentage of unit price"""
        if self.unit_price and self.booking_amount:
            self.booking_percentage = (self.booking_amount / self.unit_price) * 100

    def calculate_discount(self):
        """Calculate net unit price after discount"""
        self.net_unit_price = flt(self.unit_price)
        
        if self.discount_type == "Percentage" and self.discount_percentage:
            self.discount_amount = self.unit_price * (self.discount_percentage / 100)
            self.net_unit_price = self.unit_price - self.discount_amount
        elif self.discount_type == "Fixed Amount" and self.discount_amount:
            self.net_unit_price = self.unit_price - self.discount_amount
            self.discount_percentage = (self.discount_amount / self.unit_price) * 100 if self.unit_price else 0

    def calculate_monthly_installment(self):
        """Calculate monthly installment based on payment plan"""
        if self.net_unit_price and self.down_payment_amount and self.installment_years:
            remaining = self.net_unit_price - self.down_payment_amount - self.booking_amount
            total_months = self.installment_years * 12
            if total_months > 0:
                self.monthly_installment = remaining / total_months
        
        # Calculate down payment percentage
        if self.net_unit_price and self.down_payment_amount:
            self.down_payment_percentage = (self.down_payment_amount / self.net_unit_price) * 100

    def set_expiry_date(self):
        """Set default expiry date if not set"""
        if not self.expiry_date and self.booking_date:
            # Default expiry: 30 days from booking
            self.expiry_date = add_days(self.booking_date, 30)

    def reserve_unit(self):
        """Reserve the unit when booking is submitted"""
        frappe.db.set_value("Property Unit", self.unit, "status", "Reserved")
        frappe.db.set_value("Property Unit", self.unit, "reserved_by", self.customer)

    def release_unit(self):
        """Release the unit when booking is cancelled"""
        if self.converted_to_sale or frappe.db.get_value("Property Unit", self.unit, "status") != "Reserved":
            return  # the unit was sold (or re-let) meanwhile: leave it
        frappe.db.set_value("Property Unit", self.unit, "status", "Available")
        frappe.db.set_value("Property Unit", self.unit, "reserved_by", None)

    def create_customer_if_not_exists(self):
        """Create customer from booking details if not exists"""
        if not self.customer and self.customer_name:
            # Check if customer exists with same mobile or email
            existing = None
            if self.mobile_no:
                existing = frappe.db.get_value("Customer", {"mobile_no": self.mobile_no}, "name")
            if not existing and self.email:
                existing = frappe.db.get_value("Customer", {"email_id": self.email}, "name")
            
            if existing:
                self.customer = existing
                self.db_set("customer", existing)
            else:
                # Create new customer
                customer = frappe.get_doc({
                    "doctype": "Customer",
                    "customer_name": self.customer_name,
                    "customer_type": self.customer_type,
                    "mobile_no": self.mobile_no,
                    "email_id": self.email,
                    "customer_group": "Individual" if self.customer_type == "Individual" else "Commercial"
                })
                check_create_permission("Customer")
                customer.insert(ignore_permissions=True)
                self.customer = customer.name
                self.db_set("customer", customer.name)

    @frappe.whitelist()
    def convert_to_sale(self):
        """Convert booking to Property Sale Agreement"""
        if self.converted_to_sale:
            frappe.throw(_("This booking has already been converted to a sale"))
        
        if self.status == "Cancelled":
            frappe.throw(_("Cannot convert a cancelled booking to sale"))
        
        # Create Property Sale Agreement
        sale = frappe.get_doc({
            "doctype": "Property Sale Agreement",
            "booking": self.name,
            "buyer": self.customer,
            "property_unit": self.unit,
            "project": self.project,
            "property": self.property,
            "sale_price": self.net_unit_price,
            "company": self.company,
            "sales_person": self.sales_person,
            "booking_amount": self.booking_amount,
            "discount_amount": self.discount_amount,
            "down_payment_amount": self.down_payment_amount,
            "installment_years": self.installment_years
        })
        sale.insert()
        
        # Update booking
        self.db_set("converted_to_sale", 1)
        self.db_set("sale_agreement", sale.name)
        self.db_set("status", "Converted to Sale")
        
        # Update unit status
        frappe.db.set_value("Property Unit", self.unit, "status", "Sold (Pending Handover)")
        
        frappe.msgprint(_("Sale Agreement {0} created successfully").format(
            frappe.utils.get_link_to_form("Property Sale Agreement", sale.name)
        ))
        
        return sale.name

    @frappe.whitelist()
    def cancel_booking(self, reason=None, refund_amount=0):
        """Cancel booking and release unit"""
        if self.converted_to_sale:
            frappe.throw(_("This booking was converted to sale {0}. Cancel the sale agreement instead.").format(
                self.sale_agreement))
        # status and cancellation fields are not editable after submit: write them directly
        self.db_set({
            "cancellation_date": nowdate(),
            "cancellation_reason": reason,
            "refund_amount": flt(refund_amount),
        })
        if self.docstatus == 1:
            self.cancel()  # on_cancel sets the status and releases the unit
        else:
            self.db_set("status", "Cancelled")
            self.release_unit()

        frappe.msgprint(_("Booking cancelled successfully"))


@frappe.whitelist()
def get_unit_details(unit):
    """Get unit details for booking form"""
    unit_doc = frappe.get_doc("Property Unit", unit)
    return {
        "unit_type": unit_doc.unit_type,
        "property": unit_doc.property,
        "floor": unit_doc.floor_number,
        "area": unit_doc.square_footage,
        "unit_price": unit_doc.sale_price,
        "project": unit_doc.project
    }



