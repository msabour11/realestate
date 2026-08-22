/**
 * Daily Installment Popup
 * Shows upcoming installments once per 24 hours when user opens the system
 */

frappe.provide('real_estate.installment_popup');

real_estate.installment_popup = {
    STORAGE_KEY: 'real_estate_last_popup_shown',
    
    init: function() {
        // Check if we should show the popup (once per 24 hours)
        if (!this.should_show_popup()) {
            return;
        }
        
        // Fetch upcoming installments and show popup
        this.fetch_and_show();
    },
    
    should_show_popup: function() {
        const last_shown = localStorage.getItem(this.STORAGE_KEY);
        if (!last_shown) {
            return true;
        }
        
        const last_shown_date = new Date(last_shown);
        const now = new Date();
        const hours_diff = (now - last_shown_date) / (1000 * 60 * 60);
        
        // Show popup if more than 24 hours have passed
        return hours_diff >= 24;
    },
    
    mark_popup_shown: function() {
        localStorage.setItem(this.STORAGE_KEY, new Date().toISOString());
    },
    
    fetch_and_show: function() {
        frappe.call({
            method: 'real_estate.api.notifications.get_upcoming_installments_for_popup',
            callback: (r) => {
                if (r.message && r.message.show_popup) {
                    this.show_popup(r.message);
                    this.mark_popup_shown();
                }
            }
        });
    },
    
    show_popup: function(data) {
        const installments = data.installments || [];
        const overdue_count = data.overdue_count || 0;
        const reminder_days = data.reminder_days || 7;
        
        // Build installments table
        let table_rows = '';
        installments.forEach((inst, idx) => {
            const cheque_links = inst.cheques && inst.cheques.length > 0 
                ? inst.cheques.map(c => 
                    `<a href="/app/cheque/${c.name}" class="btn btn-xs btn-default" style="margin: 2px;">
                        <i class="fa fa-file-text-o"></i> ${c.cheque_number}
                    </a>`
                ).join('')
                : '<span class="text-muted">-</span>';
            
            const days_class = inst.days_until <= 3 ? 'text-danger font-weight-bold' : 
                              inst.days_until <= 7 ? 'text-warning' : '';
            
            table_rows += `
                <tr>
                    <td>${idx + 1}</td>
                    <td>
                        <a href="/app/sales-invoice/${inst.sales_invoice}">${inst.customer_name}</a>
                        ${inst.property_unit ? `<br><small class="text-muted">${inst.property_unit}</small>` : ''}
                    </td>
                    <td>${frappe.datetime.str_to_user(inst.due_date)}</td>
                    <td class="${days_class}">${inst.days_until} ${__('days')}</td>
                    <td style="text-align: left;">${format_currency(inst.payment_amount)}</td>
                    <td style="text-align: left;">${format_currency(inst.outstanding)}</td>
                    <td>${cheque_links}</td>
                </tr>
            `;
        });
        
        // Summary cards
        const total_amount = installments.reduce((sum, i) => sum + (i.outstanding || 0), 0);
        
        const dialog_content = `
            <div class="installment-popup-container" dir="rtl">
                <!-- Summary Cards -->
                <div class="row" style="margin-bottom: 15px;">
                    <div class="col-sm-4">
                        <div class="card" style="background: #e8f5e9; padding: 15px; border-radius: 8px; text-align: center;">
                            <h3 style="margin: 0; color: #2e7d32;">${installments.length}</h3>
                            <small>${__('Due Installments')}</small>
                        </div>
                    </div>
                    <div class="col-sm-4">
                        <div class="card" style="background: ${overdue_count > 0 ? '#ffebee' : '#e3f2fd'}; padding: 15px; border-radius: 8px; text-align: center;">
                            <h3 style="margin: 0; color: ${overdue_count > 0 ? '#c62828' : '#1565c0'};">${overdue_count}</h3>
                            <small>${__('Overdue Installments')}</small>
                        </div>
                    </div>
                    <div class="col-sm-4">
                        <div class="card" style="background: #fff3e0; padding: 15px; border-radius: 8px; text-align: center;">
                            <h3 style="margin: 0; color: #e65100;">${format_currency(total_amount)}</h3>
                            <small>${__('Total Outstanding')}</small>
                        </div>
                    </div>
                </div>
                
                <!-- Installments Table -->
                <div class="table-responsive" style="max-height: 400px; overflow-y: auto;">
                    <table class="table table-bordered table-hover" style="font-size: 13px;">
                        <thead style="background: #f5f5f5; position: sticky; top: 0;">
                            <tr>
                                <th style="width: 30px;">#</th>
                                <th>${__('Customer / Unit')}</th>
                                <th>${__('Due Date')}</th>
                                <th>${__('Days Remaining')}</th>
                                <th>${__('Amount')}</th>
                                <th>${__('Balance')}</th>
                                <th>${__('Cheques')}</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${table_rows || `<tr><td colspan="7" class="text-center text-muted">${__('No due installments')}</td></tr>`}
                        </tbody>
                    </table>
                </div>
                
                <p class="text-muted text-center" style="margin-top: 10px; font-size: 12px;">
                    <i class="fa fa-info-circle"></i>
                    ${__('This alert appears once every 24 hours for installments due within {0} days', [reminder_days])}
                </p>
            </div>
        `;
        
        const d = new frappe.ui.Dialog({
            title: `<i class="fa fa-bell text-warning"></i> تنبيه: أقساط مستحقة قريباً`,
            size: 'extra-large',
            fields: [
                {
                    fieldtype: 'HTML',
                    fieldname: 'popup_content',
                    options: dialog_content
                }
            ],
            primary_action_label: __('فتح تقرير الأقساط'),
            primary_action: () => {
                frappe.set_route('query-report', 'Installment Tracker');
                d.hide();
            },
            secondary_action_label: __('إغلاق'),
            secondary_action: () => {
                d.hide();
            }
        });
        
        d.show();
        
        // Add custom styles
        d.$wrapper.find('.modal-dialog').css('max-width', '900px');
    }
};

// Initialize on page load
$(document).ready(function() {
    // Wait a bit for the page to fully load
    setTimeout(() => {
        if (frappe.session.user !== 'Guest') {
            real_estate.installment_popup.init();
        }
    }, 2000);
});
