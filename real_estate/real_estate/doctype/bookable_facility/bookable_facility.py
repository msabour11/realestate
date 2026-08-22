import frappe
from frappe.model.document import Document


class BookableFacility(Document):
    def validate(self):
        self.validate_active_property()

    def validate_active_property(self):
        if not self.property:
            frappe.throw("Property is required for a bookable facility.")
        if not frappe.db.get_value("Property", self.property, "name"):
            frappe.throw("Selected property does not exist.")
