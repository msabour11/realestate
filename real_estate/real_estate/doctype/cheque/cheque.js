// Copyright (c) 2024, CodeNextAI.com and contributors
// For license information, please see license.txt

frappe.ui.form.on('Cheque', {
    refresh: function(frm) {
        // Add buttons based on status
        if (frm.doc.docstatus === 1) {
            if (frm.doc.status === "Under Collection") {
                frm.add_custom_button(__('Collect Cheque'), function() {
                    show_collect_dialog(frm);
                }, __('Actions'));
                
                frm.add_custom_button(__('Mark Bounced'), function() {
                    show_bounce_dialog(frm);
                }, __('Actions'));
                
                frm.add_custom_button(__('Return Cheque'), function() {
                    show_return_dialog(frm);
                }, __('Actions'));
                
                frm.add_custom_button(__('Return with Cash Payment'), function() {
                    show_return_with_cash_dialog(frm);
                }, __('Actions'));
            }
            
            if (frm.doc.status === "Collected") {
                frm.add_custom_button(__('Mark Bounced'), function() {
                    show_bounce_dialog(frm);
                }, __('Actions'));
            }
        }
        
        // Show status indicator
        if (frm.doc.status) {
            let indicator = {
                'Draft': 'gray',
                'Under Collection': 'orange',
                'Collected': 'green',
                'Bounced': 'red',
                'Returned': 'yellow',
                'Settled': 'blue',
                'Cancelled': 'red'
            };
            frm.page.set_indicator(frm.doc.status, indicator[frm.doc.status] || 'gray');
        }
        
        // Show due date warning
        if (frm.doc.status === "Under Collection" && frm.doc.due_date) {
            let due = frappe.datetime.str_to_obj(frm.doc.due_date);
            let today = frappe.datetime.str_to_obj(frappe.datetime.nowdate());
            
            if (due <= today) {
                frm.dashboard.add_comment(__('This cheque is due for collection!'), 'red', true);
            } else {
                let days = frappe.datetime.get_diff(frm.doc.due_date, frappe.datetime.nowdate());
                if (days <= 7) {
                    frm.dashboard.add_comment(__('This cheque is due in {0} days', [days]), 'orange', true);
                }
            }
        }
    },
    
    cheque_type: function(frm) {
        // Set naming series based on type
        if (frm.doc.cheque_type === 'Receivable') {
            frm.set_value('naming_series', 'CHQ-IN-.YYYY.-');
            frm.set_value('party_type', 'Customer');
        } else if (frm.doc.cheque_type === 'Payable') {
            frm.set_value('naming_series', 'CHQ-OUT-.YYYY.-');
            frm.set_value('party_type', 'Supplier');
        }
    },
    
    party: function(frm) {
        if (frm.doc.party && frm.doc.party_type) {
            let field = frm.doc.party_type === 'Customer' ? 'customer_name' : 'supplier_name';
            frappe.db.get_value(frm.doc.party_type, frm.doc.party, field, function(r) {
                if (r) {
                    frm.set_value('party_name', r[field]);
                }
            });
        }
    },
    
    payment_entry: function(frm) {
        if (frm.doc.payment_entry) {
            frappe.db.get_doc('Payment Entry', frm.doc.payment_entry).then(pe => {
                frm.set_value('amount', pe.paid_amount);
                frm.set_value('party_type', pe.party_type);
                frm.set_value('party', pe.party);
                frm.set_value('cheque_type', pe.payment_type === 'Receive' ? 'Receivable' : 'Payable');
                
                // Get invoice reference
                if (pe.references && pe.references.length > 0) {
                    for (let ref of pe.references) {
                        if (ref.reference_doctype === 'Sales Invoice') {
                            frm.set_value('sales_invoice', ref.reference_name);
                            break;
                        }
                    }
                }
            });
        }
    }
});

function show_collect_dialog(frm) {
    let d = new frappe.ui.Dialog({
        title: __('Collect Cheque'),
        fields: [
            {
                fieldname: 'collection_date',
                fieldtype: 'Date',
                label: __('Collection Date'),
                default: frappe.datetime.nowdate(),
                reqd: 1
            },
            {
                fieldname: 'bank_account',
                fieldtype: 'Link',
                label: __('Bank Account'),
                options: 'Account',
                reqd: 1,
                get_query: function() {
                    return {
                        filters: {
                            'account_type': 'Bank',
                            'is_group': 0
                        }
                    };
                }
            }
        ],
        primary_action_label: __('Collect'),
        primary_action: function(values) {
            frappe.call({
                method: 'collect_cheque',
                doc: frm.doc,
                args: {
                    collection_date: values.collection_date,
                    bank_account: values.bank_account
                },
                callback: function(r) {
                    d.hide();
                    frm.reload_doc();
                }
            });
        }
    });
    
    // Set default bank account from settings
    frappe.db.get_single_value('Real Estate Settings', 'default_bank_account').then(account => {
        if (account) {
            d.set_value('bank_account', account);
        }
    });
    
    d.show();
}

function show_bounce_dialog(frm) {
    let d = new frappe.ui.Dialog({
        title: __('Mark Cheque as Bounced'),
        fields: [
            {
                fieldname: 'bounce_date',
                fieldtype: 'Date',
                label: __('Bounce Date'),
                default: frappe.datetime.nowdate(),
                reqd: 1
            },
            {
                fieldname: 'reason',
                fieldtype: 'Small Text',
                label: __('Reason')
            }
        ],
        primary_action_label: __('Mark Bounced'),
        primary_action: function(values) {
            frappe.call({
                method: 'mark_bounced',
                doc: frm.doc,
                args: {
                    bounce_date: values.bounce_date,
                    reason: values.reason
                },
                callback: function(r) {
                    d.hide();
                    frm.reload_doc();
                }
            });
        }
    });
    d.show();
}

function show_return_dialog(frm) {
    let d = new frappe.ui.Dialog({
        title: __('Return Cheque'),
        fields: [
            {
                fieldname: 'return_date',
                fieldtype: 'Date',
                label: __('Return Date'),
                default: frappe.datetime.nowdate(),
                reqd: 1
            },
            {
                fieldname: 'reason',
                fieldtype: 'Small Text',
                label: __('Reason')
            }
        ],
        primary_action_label: __('Return'),
        primary_action: function(values) {
            frappe.call({
                method: 'return_cheque',
                doc: frm.doc,
                args: {
                    return_date: values.return_date,
                    reason: values.reason
                },
                callback: function(r) {
                    d.hide();
                    frm.reload_doc();
                }
            });
        }
    });
    d.show();
}

function show_return_with_cash_dialog(frm) {
    let d = new frappe.ui.Dialog({
        title: __('Return Cheque with Cash Payment'),
        fields: [
            {
                fieldname: 'cheque_info',
                fieldtype: 'HTML',
                options: `<div class="alert alert-info">
                    <strong>${__('Cheque Amount')}:</strong> ${format_currency(frm.doc.amount, frm.doc.currency)}<br>
                    <strong>${__('Cheque Number')}:</strong> ${frm.doc.cheque_number}
                </div>`
            },
            {
                fieldname: 'payment_date',
                fieldtype: 'Date',
                label: __('Payment Date'),
                default: frappe.datetime.nowdate(),
                reqd: 1
            },
            {
                fieldname: 'cash_amount',
                fieldtype: 'Currency',
                label: __('Cash Amount'),
                default: frm.doc.amount,
                reqd: 1,
                onchange: function() {
                    let cash = d.get_value('cash_amount') || 0;
                    let discount = frm.doc.amount - cash;
                    d.set_value('discount_amount', discount > 0 ? discount : 0);
                }
            },
            {
                fieldname: 'discount_amount',
                fieldtype: 'Currency',
                label: __('Discount Amount'),
                default: 0,
                onchange: function() {
                    let discount = d.get_value('discount_amount') || 0;
                    let cash = frm.doc.amount - discount;
                    d.set_value('cash_amount', cash > 0 ? cash : 0);
                }
            },
            {
                fieldname: 'col_break',
                fieldtype: 'Column Break'
            },
            {
                fieldname: 'cash_account',
                fieldtype: 'Link',
                label: __('Cash/Bank Account'),
                options: 'Account',
                reqd: 1,
                get_query: function() {
                    return {
                        filters: {
                            'account_type': ['in', ['Bank', 'Cash']],
                            'is_group': 0
                        }
                    };
                }
            },
            {
                fieldname: 'discount_account',
                fieldtype: 'Link',
                label: __('Discount Account'),
                options: 'Account',
                depends_on: 'eval:doc.discount_amount > 0',
                mandatory_depends_on: 'eval:doc.discount_amount > 0',
                get_query: function() {
                    return {
                        filters: {
                            'account_type': 'Expense Account',
                            'is_group': 0
                        }
                    };
                }
            },
            {
                fieldname: 'reason',
                fieldtype: 'Small Text',
                label: __('Reason/Notes')
            }
        ],
        primary_action_label: __('Preview Journal Entry'),
        primary_action: function(values) {
            let total = (values.cash_amount || 0) + (values.discount_amount || 0);
            if (Math.abs(total - frm.doc.amount) > 0.01) {
                frappe.msgprint(__('Cash Amount + Discount must equal Cheque Amount ({0})', [frm.doc.amount]));
                return;
            }
            
            // Get preview first
            frappe.call({
                method: 'real_estate.real_estate.doctype.cheque.cheque.get_cash_settlement_preview',
                args: {
                    cheque_name: frm.doc.name,
                    cash_amount: values.cash_amount,
                    discount_amount: values.discount_amount || 0,
                    payment_date: values.payment_date,
                    cash_account: values.cash_account,
                    discount_account: values.discount_account
                },
                callback: function(r) {
                    if (r.message) {
                        d.hide();
                        show_je_confirmation_dialog(frm, r.message, values);
                    }
                }
            });
        }
    });
    
    // Set default accounts from settings
    frappe.db.get_single_value('Real Estate Settings', 'default_bank_account').then(account => {
        if (account) {
            d.set_value('cash_account', account);
        }
    });
    
    frappe.db.get_single_value('Real Estate Settings', 'discount_allowed_account').then(account => {
        if (account) {
            d.set_value('discount_account', account);
        }
    });
    
    d.show();
}

function show_je_confirmation_dialog(frm, preview, values) {
    // Build accounts table HTML
    let accounts_html = `
        <table class="table table-bordered table-sm">
            <thead class="thead-light">
                <tr>
                    <th>${__('Account')}</th>
                    <th>${__('Debit')}</th>
                    <th>${__('Credit')}</th>
                    <th>${__('Project')}</th>
                    <th>${__('Cost Center')}</th>
                </tr>
            </thead>
            <tbody>
    `;
    
    for (let acc of preview.accounts) {
        accounts_html += `
            <tr>
                <td>${acc.account_name || acc.account}</td>
                <td class="text-right">${acc.debit > 0 ? format_currency(acc.debit) : '-'}</td>
                <td class="text-right">${acc.credit > 0 ? format_currency(acc.credit) : '-'}</td>
                <td>${acc.project || '-'}</td>
                <td>${acc.cost_center || '-'}</td>
            </tr>
        `;
    }
    
    accounts_html += '</tbody></table>';
    
    let confirm_dialog = new frappe.ui.Dialog({
        title: __('Confirm Journal Entry'),
        size: 'large',
        fields: [
            {
                fieldname: 'preview_html',
                fieldtype: 'HTML',
                options: `
                    <div class="je-preview">
                        <style>
                            .je-preview .info-card { background: #f8f9fa; border-radius: 8px; padding: 15px; margin-bottom: 15px; }
                            .je-preview .info-row { display: flex; justify-content: space-between; margin-bottom: 8px; }
                            .je-preview .info-label { font-weight: 500; color: #6c757d; }
                            .je-preview .info-value { font-weight: 600; }
                            .je-preview .table th { background: #e9ecef; }
                            .je-preview .text-right { text-align: right; }
                            .je-preview .section-title { font-size: 14px; font-weight: 600; margin: 15px 0 10px; color: #495057; }
                        </style>
                        
                        <div class="info-card">
                            <div class="info-row">
                                <span class="info-label">${__('Cheque Number')}:</span>
                                <span class="info-value">${preview.cheque_number}</span>
                            </div>
                            <div class="info-row">
                                <span class="info-label">${__('Cheque Amount')}:</span>
                                <span class="info-value">${format_currency(preview.cheque_amount)}</span>
                            </div>
                            <div class="info-row">
                                <span class="info-label">${__('Cash to Receive')}:</span>
                                <span class="info-value text-success">${format_currency(preview.cash_amount)}</span>
                            </div>
                            ${preview.discount_amount > 0 ? `
                            <div class="info-row">
                                <span class="info-label">${__('Discount Given')}:</span>
                                <span class="info-value text-warning">${format_currency(preview.discount_amount)}</span>
                            </div>
                            ` : ''}
                            <div class="info-row">
                                <span class="info-label">${__('Payment Date')}:</span>
                                <span class="info-value">${preview.payment_date}</span>
                            </div>
                            <div class="info-row">
                                <span class="info-label">${__('Company')}:</span>
                                <span class="info-value">${preview.company}</span>
                            </div>
                            ${preview.project ? `
                            <div class="info-row">
                                <span class="info-label">${__('Project')}:</span>
                                <span class="info-value">${preview.project}</span>
                            </div>
                            ` : ''}
                            ${preview.cost_center ? `
                            <div class="info-row">
                                <span class="info-label">${__('Cost Center')}:</span>
                                <span class="info-value">${preview.cost_center}</span>
                            </div>
                            ` : ''}
                        </div>
                        
                        <div class="section-title">${__('Journal Entry Accounts')}</div>
                        ${accounts_html}
                        
                        <div class="alert alert-warning mt-3">
                            <strong>${__('Note')}:</strong> ${__('This will create and submit a Journal Entry and mark the cheque as Settled.')}
                        </div>
                    </div>
                `
            }
        ],
        primary_action_label: __('Confirm & Create Journal Entry'),
        primary_action: function() {
            frappe.call({
                method: 'return_with_cash_payment',
                doc: frm.doc,
                args: {
                    cash_amount: values.cash_amount,
                    discount_amount: values.discount_amount || 0,
                    payment_date: values.payment_date,
                    cash_account: values.cash_account,
                    discount_account: values.discount_account,
                    reason: values.reason
                },
                callback: function(r) {
                    confirm_dialog.hide();
                    frm.reload_doc();
                }
            });
        },
        secondary_action_label: __('Back'),
        secondary_action: function() {
            confirm_dialog.hide();
            show_return_with_cash_dialog(frm);
        }
    });
    
    confirm_dialog.show();
}
