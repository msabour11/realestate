frappe.query_reports["Rent Roll Report"] = {
    filters: [
        {
            fieldname: "company",
            label: __("Company"),
            fieldtype: "Link",
            options: "Company",
        },
        {
            fieldname: "posting_date",
            label: __("Posting Date"),
            fieldtype: "Date",
            default: frappe.datetime.get_today(),
        },
    ],
};
