frappe.query_reports["Unit Availability Report"] = {
    filters: [
        {
            fieldname: "status",
            label: __("Status"),
            fieldtype: "Select",
            options: "\nVacant\nOccupied\nUnder Maintenance\nFor Sale\nSold (Pending Handover)",
        },
    ],
};
