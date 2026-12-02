// Copyright (c) 2024, CodeNextAI.com and contributors
// For license information, please see license.txt

frappe.ui.form.on("Unit Booking", {
	setup(frm) {
		frm.set_query("unit", () => ({
			filters: Object.assign(
				{ status: "Available" },
				frm.doc.project ? { project: frm.doc.project } : {}
			),
		}));
	},

	refresh(frm) {
		if (frm.doc.docstatus !== 1) return;

		if (frm.doc.converted_to_sale && frm.doc.sale_agreement) {
			frm.add_custom_button(__("Sale Agreement"), () =>
				frappe.set_route("Form", "Property Sale Agreement", frm.doc.sale_agreement)
			);
			return;
		}

		if (["Active", "Draft", ""].includes(frm.doc.status || "")) {
			frm.add_custom_button(__("Convert to Sale"), () => {
				frappe.confirm(
					__("Create a Property Sale Agreement from this booking?"),
					() =>
						frm.call({ method: "convert_to_sale", doc: frm.doc, freeze: true }).then((r) => {
							if (r.message) frappe.set_route("Form", "Property Sale Agreement", r.message);
						})
				);
			}).addClass("btn-primary");

			frm.add_custom_button(__("Cancel Booking"), () => {
				frappe.prompt(
					[
						{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
						{
							fieldname: "refund_amount",
							fieldtype: "Currency",
							label: __("Refund Amount"),
							default: frm.doc.booking_amount,
						},
					],
					(v) =>
						frm
							.call({ method: "cancel_booking", doc: frm.doc, args: v, freeze: true })
							.then(() => frm.reload_doc()),
					__("Cancel Booking"),
					__("Cancel Booking")
				);
			});
		}
	},

	unit(frm) {
		if (!frm.doc.unit) return;
		frappe
			.call({
				method: "real_estate.real_estate.doctype.unit_booking.unit_booking.get_unit_details",
				args: { unit: frm.doc.unit },
			})
			.then((r) => {
				if (!r.message) return;
				const d = r.message;
				frm.set_value({
					unit_type: d.unit_type,
					property: d.property,
					floor: d.floor,
					area: d.area,
					unit_price: d.unit_price,
				});
				if (!frm.doc.project && d.project) frm.set_value("project", d.project);
			});
	},
});
