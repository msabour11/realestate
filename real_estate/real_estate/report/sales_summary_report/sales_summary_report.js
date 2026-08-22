// Copyright (c) 2024, CodeNextAI.com and contributors
// For license information, please see license.txt

frappe.query_reports["Sales Summary Report"] = {
	"filters": [
		{
			"fieldname": "company",
			"label": __("Company"),
			"fieldtype": "Link",
			"options": "Company",
			"default": frappe.defaults.get_user_default("Company"),
			"reqd": 0
		},
		{
			"fieldname": "project",
			"label": __("Project"),
			"fieldtype": "Link",
			"options": "Project",
			"get_query": function() {
				return {
					filters: {
						"is_real_estate_project": 1
					}
				};
			}
		},
		{
			"fieldname": "project_type",
			"label": __("Project Type"),
			"fieldtype": "Select",
			"options": "\nResidential\nCommercial\nMixed Use\nIndustrial\nLand Development"
		},
		{
			"fieldname": "project_status",
			"label": __("Project Status"),
			"fieldtype": "Select",
			"options": "\nOpen\nCompleted\nCancelled"
		},
		{
			"fieldname": "from_date",
			"label": __("From Date"),
			"fieldtype": "Date",
			"default": frappe.datetime.add_months(frappe.datetime.get_today(), -12)
		},
		{
			"fieldname": "to_date",
			"label": __("To Date"),
			"fieldtype": "Date",
			"default": frappe.datetime.get_today()
		},
		{
			"fieldname": "chart_type",
			"label": __("Chart Type"),
			"fieldtype": "Select",
			"options": "units_status\nfinancial\ncollection\nprogress",
			"default": "units_status",
			"on_change": function() {
				frappe.query_report.refresh();
			}
		}
	],

	"formatter": function(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		
		if (!data) return value;
		
		// Color code sold percentage
		if (column.fieldname == "sold_percentage") {
			if (data.sold_percentage >= 80) {
				value = `<span style="color: #27ae60; font-weight: bold;">${value}</span>`;
			} else if (data.sold_percentage >= 50) {
				value = `<span style="color: #f39c12; font-weight: bold;">${value}</span>`;
			} else {
				value = `<span style="color: #e74c3c;">${value}</span>`;
			}
		}
		
		// Color code collection percentage
		if (column.fieldname == "collection_percentage") {
			if (data.collection_percentage >= 70) {
				value = `<span style="color: #27ae60; font-weight: bold;">${value}</span>`;
			} else if (data.collection_percentage >= 40) {
				value = `<span style="color: #f39c12; font-weight: bold;">${value}</span>`;
			} else {
				value = `<span style="color: #e74c3c;">${value}</span>`;
			}
		}
		
		// Highlight outstanding amount
		if (column.fieldname == "total_outstanding" && data.total_outstanding > 0) {
			value = `<span style="color: #e74c3c; font-weight: bold;">${value}</span>`;
		}
		
		// Color code construction progress
		if (column.fieldname == "construction_progress") {
			if (data.construction_progress >= 100) {
				value = `<span style="color: #27ae60; font-weight: bold;">${value}</span>`;
			} else if (data.construction_progress >= 50) {
				value = `<span style="color: #3498db;">${value}</span>`;
			}
		}
		
		// Sold units indicator
		if (column.fieldname == "sold_units" && data.sold_units > 0) {
			value = `<span class="indicator-pill green">${data.sold_units}</span>`;
		}
		
		// Available units indicator
		if (column.fieldname == "available_units" && data.available_units > 0) {
			value = `<span class="indicator-pill blue">${data.available_units}</span>`;
		}
		
		// Reserved units indicator
		if (column.fieldname == "reserved_units" && data.reserved_units > 0) {
			value = `<span class="indicator-pill orange">${data.reserved_units}</span>`;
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
		
		report.page.add_inner_button(__("Print Report"), function() {
			frappe.query_report.print_report();
		});
	},

	"after_datatable_render": function(datatable_obj) {
		// Add click handlers for interactive elements
		$(datatable_obj.wrapper).on('click', '.indicator-pill', function() {
			let project = $(this).closest('tr').find('td:first').text().trim();
			if (project) {
				frappe.set_route('Form', 'Project', project);
			}
		});
	}
};
