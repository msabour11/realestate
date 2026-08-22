import frappe
from frappe.model.document import Document


class PropertyUnit(Document):
    """Represents an individual rentable or saleable unit within a property."""

    def validate(self):
        self.sync_current_tenant()

    def sync_current_tenant(self):
        if self.status != "Occupied":
            self.current_tenant = None
            self.current_lease_agreement = None
            return

        active_lease = frappe.db.get_value(
            "Lease Agreement",
            {
                "property_unit": self.name,
                "status": "Active",
                "docstatus": 1,
            },
            ["tenant", "name"],
            as_dict=True,
        )

        if active_lease:
            self.current_tenant = active_lease.tenant
            self.current_lease_agreement = active_lease.name
        else:
            self.current_tenant = None
            self.current_lease_agreement = None
