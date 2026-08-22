import frappe
from frappe.model.document import Document


class MaintenanceRequest(Document):
    def validate(self):
        self.sync_property()
        self.set_total_cost()

    def sync_property(self):
        if not self.property and self.property_unit:
            self.property = frappe.db.get_value("Property Unit", self.property_unit, "property")

    def set_total_cost(self):
        total = sum((row.cost_amount or 0) for row in self.costs)
        self.total_cost = total

    def on_submit(self):
        self.rollup_costs()

    def on_cancel(self):
        self.rollback_costs()

    def rollup_costs(self):
        if not self.total_cost:
            return
        if self.property:
            frappe.db.sql(
                """
                UPDATE `tabProperty`
                SET total_maintenance_cost = COALESCE(total_maintenance_cost, 0) + %s
                WHERE name = %s
                """,
                (self.total_cost, self.property),
            )
        if self.property_unit:
            frappe.db.sql(
                """
                UPDATE `tabProperty Unit`
                SET total_maintenance_cost = COALESCE(total_maintenance_cost, 0) + %s
                WHERE name = %s
                """,
                (self.total_cost, self.property_unit),
            )

    def rollback_costs(self):
        if not self.total_cost:
            return
        if self.property:
            frappe.db.sql(
                """
                UPDATE `tabProperty`
                SET total_maintenance_cost = COALESCE(total_maintenance_cost, 0) - %s
                WHERE name = %s
                """,
                (self.total_cost, self.property),
            )
        if self.property_unit:
            frappe.db.sql(
                """
                UPDATE `tabProperty Unit`
                SET total_maintenance_cost = COALESCE(total_maintenance_cost, 0) - %s
                WHERE name = %s
                """,
                (self.total_cost, self.property_unit),
            )
