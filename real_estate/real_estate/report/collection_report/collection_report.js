// Copyright (c) 2024, CodeNextAI.com and contributors
// For license information, please see license.txt

frappe.query_reports["Collection Report"] = {
	"filters": [
		{
			"fieldname": "company",
			"label": __("Company"),
			"fieldtype": "Link",
			"options": "Company",
			"default": frappe.defaults.get_user_default("Company")
		},
		{
			"fieldname": "project",
			"label": __("Project"),
			"fieldtype": "Link",
			"options": "Project",
			"get_query": function() {
				return {
					filters: { "is_real_estate_project": 1 }
				};
			}
		},
		{
			"fieldname": "buyer",
			"label": __("Buyer"),
			"fieldtype": "Link",
			"options": "Customer"
		},
		{
			"fieldname": "sales_person",
			"label": __("Sales Person"),
			"fieldtype": "Link",
			"options": "Sales Person"
		},
		{
			"fieldname": "status",
			"label": __("Agreement Status"),
			"fieldtype": "Select",
			"options": "\nDraft\nActive\nPending Payment\nPending Handover\nHandover Complete\nRegistered\nCancelled"
		},
		{
			"fieldname": "from_date",
			"label": __("From Date"),
			"fieldtype": "Date"
		},
		{
			"fieldname": "to_date",
			"label": __("To Date"),
			"fieldtype": "Date"
		},
		{
			"fieldname": "show_overdue_only",
			"label": __("Show Overdue Only"),
			"fieldtype": "Check",
			"default": 0
		},
		{
			"fieldname": "chart_type",
			"label": __("Chart Type"),
			"fieldtype": "Select",
			"options": "collection_by_project\npayment_status\ncollection_trend",
			"default": "collection_by_project",
			"on_change": function() {
				frappe.query_report.refresh();
			}
		}
	],
	
	"formatter": function(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		
		if (!data) return value;
		
		// Payment Status with colored pills
		if (column.fieldname == "payment_status") {
			let color_map = {
				'Fully Paid': 'green',
				'Partially Paid': 'orange',
				'Unpaid': 'gray',
				'Overdue': 'red',
				'No Invoice': 'light-gray'
			};
			let color = color_map[data.payment_status] || 'gray';
			value = `<span class="indicator-pill ${color}">${data.payment_status}</span>`;
		}
		
		// Overdue amount in red
		if (column.fieldname == "overdue_amount" && data.overdue_amount > 0) {
			value = `<span style="color: #e74c3c; font-weight: bold;">${value}</span>`;
		}
		
		// Days overdue with severity colors
		if (column.fieldname == "days_overdue" && data.days_overdue > 0) {
			let color = "#e74c3c"; // red
			if (data.days_overdue <= 7) color = "#f39c12"; // orange
			if (data.days_overdue <= 3) color = "#e67e22"; // light orange
			value = `<span style="color: ${color}; font-weight: bold;">${value}</span>`;
		}
		
		// Collection percentage with progress indication
		if (column.fieldname == "collection_pct") {
			let color = "#e74c3c"; // red < 40%
			if (data.collection_pct >= 70) color = "#27ae60"; // green
			else if (data.collection_pct >= 40) color = "#f39c12"; // orange
			value = `<span style="color: ${color}; font-weight: bold;">${value}</span>`;
		}
		
		// Outstanding amount
		if (column.fieldname == "outstanding" && data.outstanding > 0) {
			value = `<span style="color: #e67e22;">${value}</span>`;
		}
		
		// Next due date - highlight if soon
		if (column.fieldname == "next_due_date" && data.next_due_date) {
			let due_date = frappe.datetime.str_to_obj(data.next_due_date);
			let today = frappe.datetime.str_to_obj(frappe.datetime.get_today());
			let days_until = frappe.datetime.get_diff(due_date, today);
			
			if (days_until <= 7 && days_until >= 0) {
				value = `<span style="color: #f39c12; font-weight: bold;">${value}</span>`;
			}
		}
		
		return value;
	},

	"get_datatable_options": function(options) {
		return Object.assign(options, {
			checkboxColumn: false,
			serialNoColumn: false
		});
	},

	"onload": function(report) {
		// Add custom buttons
		report.page.add_inner_button(__("Export to Excel"), function() {
			frappe.query_report.export_report();
		});
		
		report.page.add_inner_button(__("Send Reminders"), function() {
			frappe.confirm(
				__("Send payment reminder emails to all overdue accounts?"),
				function() {
					frappe.msgprint(__("Reminder functionality coming soon!"));
				}
			);
		}, __("Actions"));
	}
};
