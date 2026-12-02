import frappe


def execute():
	"""Fill paid / outstanding on sale agreements and link sold units to their agreement."""
	from real_estate.real_estate.doctype.property_sale_agreement.property_sale_agreement import (
		update_sale_agreement_totals,
	)

	for agreement in frappe.get_all("Property Sale Agreement", filters={"docstatus": 1},
			fields=["name", "property_unit"]):
		update_sale_agreement_totals(agreement.name)
		if agreement.property_unit and not frappe.db.get_value("Property Unit", agreement.property_unit, "sale_agreement"):
			frappe.db.set_value("Property Unit", agreement.property_unit, "sale_agreement", agreement.name,
				update_modified=False)
