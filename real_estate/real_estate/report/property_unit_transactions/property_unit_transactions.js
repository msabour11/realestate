// Copyright (c) 2024, CodeNextAI.com and contributors
// For license information, please see license.txt

frappe.query_reports["Property Unit Transactions"] = {
    "filters": [
        {
            "fieldname": "property_unit",
            "label": __("Property Unit (Purchased Only)"),
            "fieldtype": "MultiSelectList",
            "get_data": function(txt) {
                return frappe.call({
                    method: "real_estate.real_estate.report.property_unit_transactions.property_unit_transactions.get_purchased_units",
                    args: { txt: txt }
                }).then(r => r.message || []);
            }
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
        }
    ],
    
    "formatter": function(value, row, column, data, default_formatter) {
        value = default_formatter(value, row, column, data);
        
        if (!data) return value;
        
        if (column.fieldname === "transaction_type") {
            let color = "gray";
            let t = data.transaction_type || "";
            if (t.includes("Purchase")) color = "red";
            else if (t.includes("Booking")) color = "purple";
            else if (t.includes("Sale Agreement")) color = "blue";
            else if (t.includes("Sales Invoice") || t.includes("Installment")) color = "orange";
            else if (t.includes("Payment Received")) color = "green";
            value = '<span class="indicator-pill ' + color + '">' + value + '</span>';
        }
        
        if (column.fieldname === "debit" && flt(data.debit) > 0) {
            value = '<span style="color: #27ae60; font-weight: bold;">' + value + '</span>';
        }
        
        if (column.fieldname === "credit" && flt(data.credit) > 0) {
            value = '<span style="color: #e74c3c; font-weight: bold;">' + value + '</span>';
        }
        
        if (column.fieldname === "status") {
            let color = "gray";
            let s = (data.status || "").toLowerCase();
            if (s === "completed" || s === "paid" || s === "active" || s === "collected") color = "green";
            else if (s === "pending" || s === "unpaid" || s === "partly paid" || s === "upcoming") color = "orange";
            else if (s === "cancelled" || s === "overdue" || s === "due") color = "red";
            value = '<span class="indicator-pill ' + color + '">' + value + '</span>';
        }
        
        if (column.fieldname === "due_date" && data.due_date) {
            let due = frappe.datetime.str_to_obj(data.due_date);
            let now = frappe.datetime.str_to_obj(frappe.datetime.nowdate());
            if (due < now) {
                value = '<span style="color: #e74c3c; font-weight: bold;">' + value + '</span>';
            }
        }
        
        return value;
    },
    
    "onload": function(report) {
        report.page.add_inner_button(__("Run Report"), function() {
            frappe.query_report.refresh();
        });
        
        report.page.add_inner_button(__("Print"), function() {
            print_report();
        });
        
        // Auto load default unit
        setTimeout(() => {
            frappe.call({
                method: "real_estate.real_estate.report.property_unit_transactions.property_unit_transactions.get_default_unit",
                callback: function(r) {
                    if (r.message) {
                        let current = frappe.query_report.get_filter_value('property_unit');
                        if (!current || current.length === 0) {
                            frappe.query_report.set_filter_value('property_unit', [r.message]);
                        }
                    }
                }
            });
        }, 1000);
    },
    
    "after_datatable_render": function(datatable) {
        let units = frappe.query_report.get_filter_value('property_unit');
        if (units && units.length === 1) {
            show_unit_card(units[0]);
        } else {
            $('.unit-details-card').remove();
        }
    }
};

function show_unit_card(unit_name) {
    frappe.call({
        method: "real_estate.real_estate.report.property_unit_transactions.property_unit_transactions.get_unit_details",
        args: { property_unit: unit_name },
        callback: function(r) {
            if (r.message && r.message.unit_name) {
                render_unit_card(r.message);
            }
        }
    });
}

function render_unit_card(info) {
    $('.unit-details-card').remove();
    
    let profit_color = info.expected_profit >= 0 ? '#27ae60' : '#e74c3c';
    
    let html = `
        <div class="unit-details-card" style="background: #fff; border: 1px solid #d1d8dd; border-radius: 8px; padding: 20px; margin: 15px 0; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px; border-bottom: 2px solid #667eea; padding-bottom: 10px;">
                <div>
                    <h3 style="margin: 0;">🏠 ${info.unit_name}</h3>
                    <small style="color: #666;">Project: ${info.project || '-'} | Type: ${info.unit_type || '-'}</small>
                </div>
                <span class="indicator-pill ${info.status === 'Available' ? 'green' : 'blue'}">${info.status}</span>
            </div>
            
            <div style="display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px;">
                <div style="background: #fdf2f2; padding: 12px; border-radius: 6px; text-align: center;">
                    <div style="font-size: 11px; color: #666;">Purchase Cost</div>
                    <div style="font-size: 16px; font-weight: bold; color: #e74c3c;">${fmt(info.purchase_cost)}</div>
                </div>
                <div style="background: #ebf5fb; padding: 12px; border-radius: 6px; text-align: center;">
                    <div style="font-size: 11px; color: #666;">Sale Price</div>
                    <div style="font-size: 16px; font-weight: bold; color: #3498db;">${fmt(info.sale_price)}</div>
                </div>
                <div style="background: ${info.expected_profit >= 0 ? '#eafaf1' : '#fdf2f2'}; padding: 12px; border-radius: 6px; text-align: center;">
                    <div style="font-size: 11px; color: #666;">Profit (${info.profit_percent.toFixed(0)}%)</div>
                    <div style="font-size: 16px; font-weight: bold; color: ${profit_color};">${fmt(info.expected_profit)}</div>
                </div>
                <div style="background: #eafaf1; padding: 12px; border-radius: 6px; text-align: center;">
                    <div style="font-size: 11px; color: #666;">Collected (لنا)</div>
                    <div style="font-size: 16px; font-weight: bold; color: #27ae60;">${fmt(info.collected)}</div>
                </div>
                <div style="background: #fef9e7; padding: 12px; border-radius: 6px; text-align: center;">
                    <div style="font-size: 11px; color: #666;">Outstanding (لنا)</div>
                    <div style="font-size: 16px; font-weight: bold; color: #f39c12;">${fmt(info.outstanding)}</div>
                </div>
            </div>
        </div>
    `;
    
    $('.page-form').after(html);
}

function fmt(value) {
    if (!value) return '0.00';
    return parseFloat(value).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
}

function print_report() {
    let data = frappe.query_report.data || [];
    if (!data.length) {
        frappe.msgprint(__("No data to print"));
        return;
    }
    
    let rows = data.map(d => `
        <tr>
            <td>${d.unit || '-'}</td>
            <td>${d.date || '-'}</td>
            <td>${d.transaction_type || '-'}</td>
            <td>${d.reference || '-'}</td>
            <td>${d.party || '-'}</td>
            <td style="text-align: right; color: green;">${d.debit ? fmt(d.debit) : '-'}</td>
            <td style="text-align: right; color: red;">${d.credit ? fmt(d.credit) : '-'}</td>
            <td>${d.status || '-'}</td>
        </tr>
    `).join('');
    
    let total_debit = data.reduce((s, d) => s + flt(d.debit), 0);
    let total_credit = data.reduce((s, d) => s + flt(d.credit), 0);
    
    let w = window.open('', '_blank');
    w.document.write(`
        <!DOCTYPE html>
        <html>
        <head>
            <title>Property Unit Transactions</title>
            <style>
                body { font-family: Arial; padding: 20px; }
                h1 { border-bottom: 2px solid #667eea; padding-bottom: 10px; }
                table { width: 100%; border-collapse: collapse; margin-top: 20px; font-size: 12px; }
                th { background: #667eea; color: white; padding: 8px; text-align: left; }
                td { border: 1px solid #ddd; padding: 6px; }
                tr:nth-child(even) { background: #f9f9f9; }
                .totals { font-weight: bold; background: #f0f0f0; }
                @media print { button { display: none; } }
            </style>
        </head>
        <body>
            <h1>Property Unit Transactions Report</h1>
            <p>Date: ${frappe.datetime.now_datetime()}</p>
            <button onclick="window.print()">Print</button>
            <table>
                <thead>
                    <tr><th>Unit</th><th>Date</th><th>Transaction</th><th>Reference</th><th>Party</th><th>Debit</th><th>Credit</th><th>Status</th></tr>
                </thead>
                <tbody>
                    ${rows}
                    <tr class="totals">
                        <td colspan="5">Total</td>
                        <td style="text-align: right; color: green;">${fmt(total_debit)}</td>
                        <td style="text-align: right; color: red;">${fmt(total_credit)}</td>
                        <td></td>
                    </tr>
                </tbody>
            </table>
        </body>
        </html>
    `);
    w.document.close();
}
