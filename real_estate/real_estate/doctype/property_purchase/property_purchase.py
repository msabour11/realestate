# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, nowdate, add_days

from real_estate.permissions import check_create_permission, check_submit_permission


class PropertyPurchase(Document):
    def validate(self):
        self.validate_purchase_type()
        self.calculate_totals()
        self.validate_payment()
        self.set_status()
    
    def before_submit(self):
        self.validate_required_documents()
        self.validate_supplier()
    
    def on_submit(self):
        self.create_or_update_property_unit()
        self.create_purchase_invoice()
        self.update_status("Completed")
    
    def on_cancel(self):
        self.cancel_purchase_invoice()
        self.revert_property_unit()
        self.update_status("Cancelled")
    
    def validate_purchase_type(self):
        """Validate based on purchase type"""
        if self.purchase_type == "Buyback":
            if not self.property_unit:
                frappe.throw(_("Property Unit is required for Buyback purchase type"))
            
            # Get property unit details
            unit = frappe.get_doc("Property Unit", self.property_unit)
            
            # Check if unit is sold
            if unit.status not in ["Sold", "Sold (Pending Handover)"]:
                frappe.throw(_("Property Unit must be in 'Sold' status for Buyback. Current status: {0}").format(unit.status))
            
            # Get original sale agreement
            if unit.sale_agreement:
                self.original_sale_agreement = unit.sale_agreement
                
            # Auto-fill property details from unit
            self.unit_name = unit.unit_name or unit.unit_id
            self.unit_type = unit.unit_type
            self.square_footage = unit.square_footage
            self.built_up_area = unit.built_up_area
            self.bedrooms = unit.bedrooms
            self.bathrooms = unit.bathrooms
            self.location = unit.building
            
            # Get buyer info as seller
            if unit.current_buyer and not self.seller_name:
                self.seller_name = unit.current_buyer
                self.seller_type = "Individual"
        else:
            # External purchase - unit name is required
            if not self.unit_name:
                frappe.throw(_("Property/Unit Name is required for External Purchase"))
    
    def calculate_totals(self):
        """Calculate total cost and outstanding amount"""
        self.total_cost = flt(self.purchase_price) + flt(self.registration_fees) + \
                         flt(self.legal_fees) + flt(self.commission_amount) + flt(self.other_costs)
        
        self.outstanding_amount = flt(self.total_cost) - flt(self.paid_amount)
    
    def validate_payment(self):
        """Validate payment details"""
        if flt(self.paid_amount) > flt(self.total_cost):
            frappe.throw(_("Paid Amount cannot exceed Total Cost"))
        
        if self.payment_mode in ["Installments", "Mixed"]:
            # Validate payment schedule if present
            if self.payment_schedule:
                total_scheduled = sum(flt(row.payment_amount) for row in self.payment_schedule)
                if abs(total_scheduled - flt(self.total_cost)) > 1:
                    frappe.msgprint(_("Payment Schedule total ({0}) does not match Total Cost ({1})").format(
                        total_scheduled, self.total_cost
                    ))
    
    def set_status(self):
        """Set document status"""
        if self.docstatus == 0:
            if self.status not in ["Pending Approval", "Approved"]:
                self.status = "Draft"
        elif self.docstatus == 1:
            self.status = "Completed"
        elif self.docstatus == 2:
            self.status = "Cancelled"
    
    def update_status(self, status):
        """Update status field"""
        self.db_set("status", status)
    
    def validate_required_documents(self):
        """Check required documents before submission"""
        if not self.title_deed and not self.purchase_contract:
            frappe.msgprint(_("It is recommended to attach Title Deed or Purchase Contract before submission"), 
                          indicator="orange", alert=True)
    
    def validate_supplier(self):
        """Ensure supplier exists for accounting"""
        if not self.supplier:
            # Create supplier from seller info
            self.supplier = self.create_supplier()
    
    def create_supplier(self):
        """Create a supplier from seller information"""
        supplier_name = self.seller_name
        
        # Check if supplier already exists
        existing = frappe.db.exists("Supplier", {"supplier_name": supplier_name})
        if existing:
            return existing
        
        # Create new supplier
        supplier = frappe.get_doc({
            "doctype": "Supplier",
            "supplier_name": supplier_name,
            "supplier_group": self.get_supplier_group(),
            "supplier_type": "Company" if self.seller_type == "Company" else "Individual",
            "tax_id": self.seller_id_number
        })
        check_create_permission("Supplier")
        supplier.insert(ignore_permissions=True)
        frappe.msgprint(_("Supplier {0} created automatically").format(supplier.name))
        
        return supplier.name
    
    def get_supplier_group(self):
        """Get appropriate supplier group"""
        # Try to find a property-related supplier group
        groups = ["Property Sellers", "Real Estate", "Individual Sellers", "All Supplier Groups"]
        for group in groups:
            if frappe.db.exists("Supplier Group", group):
                return group
        
        # Create default group if none exists
        if not frappe.db.exists("Supplier Group", "Property Sellers"):
            frappe.get_doc({
                "doctype": "Supplier Group",
                "supplier_group_name": "Property Sellers"
            }).insert(ignore_permissions=True)
        
        return "Property Sellers"
    
    def create_or_update_property_unit(self):
        """Create new property unit or update existing one"""
        if self.purchase_type == "Buyback":
            self.update_property_unit_on_buyback()
        else:
            self.create_new_property_unit()
    
    def create_new_property_unit(self):
        """Create a new Property Unit from purchase details"""
        # Generate unit ID
        unit_id = self.generate_unit_id()
        
        unit = frappe.get_doc({
            "doctype": "Property Unit",
            "unit_id": unit_id,
            "unit_name": self.unit_name,
            "unit_type": self.unit_type,
            "project": self.target_project,
            "status": "Available",
            "square_footage": self.square_footage,
            "built_up_area": self.built_up_area,
            "bedrooms": self.bedrooms,
            "bathrooms": self.bathrooms,
            "building": self.location or self.district,
            "sale_price": self.purchase_price,  # Set purchase price as base sale price
            "original_price": self.total_cost,  # Total cost as original price
            "description": _("Purchased externally on {0} from {1}").format(
                self.purchase_date, self.seller_name
            )
        })
        
        unit.insert(ignore_permissions=True)
        
        self.db_set("created_property_unit", unit.name)
        frappe.msgprint(_("Property Unit {0} created successfully").format(unit.name))
    
    def generate_unit_id(self):
        """Generate unique unit ID for new property"""
        prefix = "EXT"  # External purchase prefix
        if self.purchase_type == "Auction Purchase":
            prefix = "AUC"
        elif self.purchase_type == "Foreclosure Purchase":
            prefix = "FCL"
        
        # Get next number
        count = frappe.db.count("Property Unit", {"unit_id": ["like", f"{prefix}-%"]})
        return f"{prefix}-{str(count + 1).zfill(5)}"
    
    def update_property_unit_on_buyback(self):
        """Update property unit status after buyback"""
        if not self.property_unit:
            return
        
        unit = frappe.get_doc("Property Unit", self.property_unit)
        
        # Clear buyer info
        unit.current_buyer = None
        unit.sale_agreement = None
        unit.status = "Available"
        
        # Update pricing if needed
        unit.original_price = self.total_cost
        
        # Add note about buyback
        if unit.description:
            unit.description += f"\n\nBought back on {self.purchase_date} for {self.total_cost}"
        else:
            unit.description = f"Bought back on {self.purchase_date} for {self.total_cost}"
        
        unit.save(ignore_permissions=True)
        
        self.db_set("created_property_unit", unit.name)
        frappe.msgprint(_("Property Unit {0} is now available for sale again").format(unit.name))
    
    def create_purchase_invoice(self):
        """Create Purchase Invoice for accounting"""
        if self.purchase_invoice:
            return
        
        # Get default expense account for property purchases
        expense_account = self.asset_account or self.get_property_expense_account()
        
        pi = frappe.get_doc({
            "doctype": "Purchase Invoice",
            "supplier": self.supplier,
            "company": self.company,
            "posting_date": self.purchase_date,
            "due_date": self.purchase_date if self.payment_mode == "Cash" else add_days(self.purchase_date, 30),
            "bill_no": self.name,
            "items": [
                {
                    "item_code": self.get_or_create_property_item(),
                    "item_name": f"Property Purchase - {self.unit_name}",
                    "description": f"Purchase of property: {self.unit_name}\nSeller: {self.seller_name}\nType: {self.purchase_type}",
                    "qty": 1,
                    "rate": self.purchase_price,
                    "expense_account": expense_account,
                    "cost_center": self.cost_center
                }
            ],
            "taxes": self.get_additional_costs_as_taxes(),
            "set_posting_time": 1,
            "remarks": f"Property Purchase: {self.name}"
        })
        
        # Add payment schedule if installments
        if self.payment_mode in ["Installments", "Mixed"] and self.payment_schedule:
            pi.payment_schedule = []
            for row in self.payment_schedule:
                pi.append("payment_schedule", {
                    "due_date": row.due_date,
                    "invoice_portion": (flt(row.payment_amount) / flt(self.total_cost)) * 100,
                    "payment_amount": row.payment_amount
                })
        
        check_create_permission("Purchase Invoice")
        pi.insert(ignore_permissions=True)
        
        # Submit if payment mode is Cash and fully paid
        if self.payment_mode == "Cash" and flt(self.paid_amount) >= flt(self.total_cost):
            pi.submit()
        
        self.db_set("purchase_invoice", pi.name)
        frappe.msgprint(_("Purchase Invoice {0} created").format(pi.name))
    
    def get_property_expense_account(self):
        """Get or create expense account for property purchases"""
        company = self.company
        
        # Try to find existing account
        account = frappe.db.get_value("Account", {
            "company": company,
            "account_name": ["in", ["Property Assets", "Real Estate Assets", "Fixed Assets - Property"]]
        }, "name")
        
        if account:
            return account
        
        # Get default fixed asset account
        default = frappe.db.get_value("Company", company, "default_expense_account")
        if default:
            return default
        
        # Fallback to any expense account
        return frappe.db.get_value("Account", {
            "company": company,
            "root_type": "Expense",
            "is_group": 0
        }, "name")
    
    def get_or_create_property_item(self):
        """Get or create item for property purchase"""
        item_code = "PROPERTY-PURCHASE"
        
        if not frappe.db.exists("Item", item_code):
            item = frappe.get_doc({
                "doctype": "Item",
                "item_code": item_code,
                "item_name": "Property Purchase",
                "item_group": "Services",
                "is_stock_item": 0,
                "is_fixed_asset": 0,
                "description": "Property/Real Estate Purchase"
            })
            item.insert(ignore_permissions=True)
        
        return item_code
    
    def get_additional_costs_as_taxes(self):
        """Convert additional costs to tax entries for proper accounting"""
        taxes = []
        
        cost_items = [
            ("registration_fees", "Registration Fees", self.registration_fees),
            ("legal_fees", "Legal Fees", self.legal_fees),
            ("commission_amount", "Broker Commission", self.commission_amount),
            ("other_costs", "Other Costs", self.other_costs)
        ]
        
        for field, description, amount in cost_items:
            if flt(amount) > 0:
                taxes.append({
                    "charge_type": "Actual",
                    "account_head": self.get_expense_account_for_cost(field),
                    "description": description,
                    "tax_amount": amount,
                    "cost_center": self.cost_center
                })
        
        return taxes
    
    def get_expense_account_for_cost(self, cost_type):
        """Get appropriate expense account for each cost type"""
        # Try to find specific accounts, fallback to general expense
        account_map = {
            "registration_fees": ["Registration Expenses", "Legal Expenses"],
            "legal_fees": ["Legal Expenses", "Professional Fees"],
            "commission_amount": ["Commission Expense", "Brokerage Expense"],
            "other_costs": ["Miscellaneous Expenses", "Other Expenses"]
        }
        
        search_names = account_map.get(cost_type, ["Miscellaneous Expenses"])
        
        for name in search_names:
            account = frappe.db.get_value("Account", {
                "company": self.company,
                "account_name": ["like", f"%{name}%"],
                "is_group": 0
            }, "name")
            if account:
                return account
        
        # Fallback to default expense account
        return frappe.db.get_value("Company", self.company, "default_expense_account")
    
    def cancel_purchase_invoice(self):
        """Cancel related purchase invoice"""
        if self.purchase_invoice:
            pi = frappe.get_doc("Purchase Invoice", self.purchase_invoice)
            if pi.docstatus == 1:
                pi.cancel()
                frappe.msgprint(_("Purchase Invoice {0} cancelled").format(self.purchase_invoice))
    
    def revert_property_unit(self):
        """Revert property unit changes on cancel"""
        if self.purchase_type == "Buyback" and self.property_unit:
            # Restore unit to sold status
            unit = frappe.get_doc("Property Unit", self.property_unit)
            if self.original_sale_agreement:
                sale = frappe.get_doc("Property Sale Agreement", self.original_sale_agreement)
                unit.current_buyer = sale.customer
                unit.sale_agreement = self.original_sale_agreement
            unit.status = "Sold"
            unit.save(ignore_permissions=True)
        
        elif self.created_property_unit:
            # Delete the created unit
            unit = frappe.get_doc("Property Unit", self.created_property_unit)
            if unit.status == "Available":
                frappe.delete_doc("Property Unit", self.created_property_unit, force=True)
                frappe.msgprint(_("Property Unit {0} deleted").format(self.created_property_unit))


@frappe.whitelist()
def get_property_unit_details(property_unit):
    """Get property unit details for buyback"""
    unit = frappe.get_doc("Property Unit", property_unit)
    
    return {
        "unit_name": unit.unit_name or unit.unit_id,
        "unit_type": unit.unit_type,
        "square_footage": unit.square_footage,
        "built_up_area": unit.built_up_area,
        "bedrooms": unit.bedrooms,
        "bathrooms": unit.bathrooms,
        "location": unit.building,
        "current_buyer": unit.current_buyer,
        "sale_agreement": unit.sale_agreement,
        "sale_price": unit.sale_price
    }


@frappe.whitelist()
def get_sold_units(doctype, txt, searchfield, start, page_len, filters):
    """Get sold units for buyback selection"""
    return frappe.db.sql("""
        SELECT name, unit_name, current_buyer, sale_price
        FROM `tabProperty Unit`
        WHERE status IN ('Sold', 'Sold (Pending Handover)')
        AND (name LIKE %(txt)s OR unit_name LIKE %(txt)s OR current_buyer LIKE %(txt)s)
        ORDER BY name
        LIMIT %(start)s, %(page_len)s
    """, {
        "txt": f"%{txt}%",
        "start": start,
        "page_len": page_len
    })
