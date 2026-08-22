// Copyright (c) 2024, CodeNextAI.com and contributors
// For license information, please see license.txt

frappe.query_reports["Unit Status Report"] = {
	"filters": [
		{
			"fieldname": "project",
			"label": __("Project"),
			"fieldtype": "Link",
			"options": "Project"
		},
		{
			"fieldname": "status",
			"label": __("Status"),
			"fieldtype": "Select",
			"options": "\nAvailable\nReserved\nSold\nSold (Pending Handover)\nOccupied\nRented\nUnder Maintenance\nBlocked\nNot for Sale"
		},
		{
			"fieldname": "unit_type",
			"label": __("Unit Type"),
			"fieldtype": "Link",
			"options": "Unit Type"
		},
		{
			"fieldname": "bedrooms",
			"label": __("Bedrooms"),
			"fieldtype": "Int"
		},
		{
			"fieldname": "building",
			"label": __("Building"),
			"fieldtype": "Data"
		},
		{
			"fieldname": "min_price",
			"label": __("Min Price"),
			"fieldtype": "Currency"
		},
		{
			"fieldname": "max_price",
			"label": __("Max Price"),
			"fieldtype": "Currency"
		}
	],
	
	"formatter": function(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		
		if (column.fieldname == "status") {
			if (data.status == "Available") {
				value = "<span class='indicator-pill green'>" + value + "</span>";
			} else if (data.status == "Reserved") {
				value = "<span class='indicator-pill orange'>" + value + "</span>";
			} else if (data.status == "Sold" || data.status == "Sold (Pending Handover)") {
				value = "<span class='indicator-pill blue'>" + value + "</span>";
			} else {
				value = "<span class='indicator-pill gray'>" + value + "</span>";
			}
		}
		
		return value;
	}
};
