// Copyright (c) 2024, CodeNextAI.com and contributors
// For license information, please see license.txt

frappe.ui.form.on('Sales Invoice', {
    refresh: function(frm) {
        // Add Real Estate buttons for submitted invoices
        if (frm.doc.docstatus === 1 && frm.doc.outstanding_amount > 0) {
            add_real_estate_payment_buttons(frm);
        }
        
        // Show payment schedule summary
        if (frm.doc.payment_schedule && frm.doc.payment_schedule.length > 0) {
            show_payment_schedule_summary(frm);
        }
    },
    
    property_sale_agreement: function(frm) {
        // Fetch related data when property sale agreement is selected
        if (frm.doc.property_sale_agreement) {
            frappe.db.get_value('Property Sale Agreement', frm.doc.property_sale_agreement, 
                ['property_unit', 'project', 'customer'], function(r) {
                    if (r) {
                        if (r.property_unit) {
                            frm.set_value('property_unit', r.property_unit);
                        }
                        if (r.project) {
                            frm.set_value('real_estate_project', r.project);
                        }
                    }
                });
        }
    }
});

function add_real_estate_payment_buttons(frm) {
    // Add button to create cheque payment entries
    frm.add_custom_button(__('Create Cheque Payments'), function() {
        show_create_payments_dialog(frm);
    }, __('Payments'));
    
    // Add button to view related cheques
    frm.add_custom_button(__('View Cheques'), function() {
        frappe.set_route('List', 'Cheque', {
            'sales_invoice': frm.doc.name
        });
    }, __('Payments'));
}

function show_create_payments_dialog(frm) {
    // Get unpaid schedules
    frappe.call({
        method: 'real_estate.api.sales_invoice_payments.get_unpaid_schedules',
        args: {
            sales_invoice: frm.doc.name
        },
        callback: function(r) {
            if (r.message && r.message.length > 0) {
                show_schedule_selection_dialog(frm, r.message);
            } else {
                frappe.msgprint(__('No unpaid schedules found for this invoice'));
            }
        }
    });
}

function show_schedule_selection_dialog(frm, schedules) {
    // Build table HTML
    let table_html = `
        <div class="frappe-control">
            <table class="table table-bordered">
                <thead>
                    <tr>
                        <th style="width: 40px;"><input type="checkbox" id="select_all_schedules" checked></th>
                        <th>${__('Payment Term')}</th>
                        <th>${__('Due Date')}</th>
                        <th style="text-align: right;">${__('Amount')}</th>
                        <th style="text-align: right;">${__('Outstanding')}</th>
                    </tr>
                </thead>
                <tbody>
    `;
    
    schedules.forEach(function(schedule) {
        table_html += `
            <tr>
                <td><input type="checkbox" class="schedule-checkbox" data-name="${schedule.name}" checked></td>
                <td>${schedule.payment_term || '-'}</td>
                <td>${frappe.datetime.str_to_user(schedule.due_date)}</td>
                <td style="text-align: right;">${format_currency(schedule.payment_amount, frm.doc.currency)}</td>
                <td style="text-align: right;">${format_currency(schedule.outstanding, frm.doc.currency)}</td>
            </tr>
        `;
    });
    
    table_html += '</tbody></table></div>';
    
    let d = new frappe.ui.Dialog({
        title: __('Create Cheque Payment Entries'),
        fields: [
            {
                fieldtype: 'HTML',
                fieldname: 'schedule_table',
                options: table_html
            }
        ],
        size: 'large',
        primary_action_label: __('Create Payment Entries'),
        primary_action: function() {
            let selected = [];
            d.$wrapper.find('.schedule-checkbox:checked').each(function() {
                selected.push($(this).data('name'));
            });
            
            if (selected.length === 0) {
                frappe.msgprint(__('Please select at least one schedule'));
                return;
            }
            
            d.hide();
            create_payment_entries(frm, selected);
        }
    });
    
    d.show();
    
    // Handle select all checkbox
    d.$wrapper.find('#select_all_schedules').on('change', function() {
        d.$wrapper.find('.schedule-checkbox').prop('checked', $(this).prop('checked'));
    });
}

function create_payment_entries(frm, schedule_names) {
    frappe.call({
        method: 'real_estate.api.sales_invoice_payments.create_payment_entries_for_schedules',
        args: {
            sales_invoice: frm.doc.name,
            schedule_names: schedule_names
        },
        freeze: true,
        freeze_message: __('Creating Payment Entries...'),
        callback: function(r) {
            if (r.message && r.message.length > 0) {
                frappe.msgprint({
                    title: __('Payment Entries Created'),
                    message: __('Created {0} draft payment entries. Please review and submit them.', [r.message.length]),
                    indicator: 'green'
                });
                
                // Ask if user wants to view payment entries
                frappe.confirm(
                    __('Do you want to view the created payment entries?'),
                    function() {
                        if (r.message.length === 1) {
                            frappe.set_route('Form', 'Payment Entry', r.message[0]);
                        } else {
                            frappe.set_route('List', 'Payment Entry', {
                                'name': ['in', r.message]
                            });
                        }
                    }
                );
            } else {
                frappe.msgprint(__('No payment entries were created'));
            }
        }
    });
}

function show_payment_schedule_summary(frm) {
    // Calculate payment schedule summary
    let total_amount = 0;
    let total_paid = 0;
    let overdue_amount = 0;
    let today = frappe.datetime.get_today();
    
    frm.doc.payment_schedule.forEach(function(row) {
        total_amount += flt(row.payment_amount);
        let outstanding = flt(row.outstanding) || flt(row.payment_amount);
        let paid = flt(row.payment_amount) - outstanding;
        total_paid += paid;
        
        if (outstanding > 0 && row.due_date < today) {
            overdue_amount += outstanding;
        }
    });
    
    // Add indicator if there are overdue amounts
    if (overdue_amount > 0) {
        frm.dashboard.add_indicator(
            __('Overdue: {0}', [format_currency(overdue_amount, frm.doc.currency)]),
            'red'
        );
    }
}
