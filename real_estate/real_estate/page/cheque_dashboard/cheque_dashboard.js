frappe.pages['cheque-dashboard'].on_page_load = function(wrapper) {
    var page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __('Cheque Dashboard'),
        single_column: true
    });
    
    page.main.html(frappe.render_template('cheque_dashboard'));
    
    // Add buttons
    page.set_primary_action(__('New Cheque'), () => {
        frappe.new_doc('Cheque');
    }, 'add');
    
    page.add_inner_button(__('Refresh'), () => {
        load_dashboard(page);
    });
    
    page.add_inner_button(__('Cheque List'), () => {
        frappe.set_route('List', 'Cheque');
    });
    
    load_dashboard(page);
};

function load_dashboard(page) {
    // Load statistics
    frappe.call({
        method: 'real_estate.real_estate.page.cheque_dashboard.cheque_dashboard.get_cheque_stats',
        callback: function(r) {
            if (r.message) {
                render_stats(r.message);
            }
        }
    });
    
    // Load upcoming cheques
    frappe.call({
        method: 'real_estate.real_estate.page.cheque_dashboard.cheque_dashboard.get_upcoming_cheques',
        args: { days: 30 },
        callback: function(r) {
            if (r.message) {
                render_upcoming_cheques(r.message);
            }
        }
    });
    
    // Load overdue cheques
    frappe.call({
        method: 'real_estate.real_estate.page.cheque_dashboard.cheque_dashboard.get_overdue_cheques',
        callback: function(r) {
            if (r.message) {
                render_overdue_cheques(r.message);
            }
        }
    });
    
    // Load recent collections
    frappe.call({
        method: 'real_estate.real_estate.page.cheque_dashboard.cheque_dashboard.get_recent_collections',
        args: { limit: 10 },
        callback: function(r) {
            if (r.message) {
                render_recent_collections(r.message);
            }
        }
    });
}

function render_stats(stats) {
    let html = `
        <div class="cheque-stats-grid">
            <div class="stat-card stat-primary">
                <div class="stat-icon"><i class="fa fa-clock-o"></i></div>
                <div class="stat-content">
                    <div class="stat-value">${format_currency(stats.status.under_collection.amount)}</div>
                    <div class="stat-label">${__('Under Collection')} (${stats.status.under_collection.count})</div>
                </div>
            </div>
            <div class="stat-card stat-success">
                <div class="stat-icon"><i class="fa fa-check-circle"></i></div>
                <div class="stat-content">
                    <div class="stat-value">${format_currency(stats.status.collected.amount)}</div>
                    <div class="stat-label">${__('Collected')} (${stats.status.collected.count})</div>
                </div>
            </div>
            <div class="stat-card stat-danger">
                <div class="stat-icon"><i class="fa fa-times-circle"></i></div>
                <div class="stat-content">
                    <div class="stat-value">${format_currency(stats.status.bounced.amount)}</div>
                    <div class="stat-label">${__('Bounced')} (${stats.status.bounced.count})</div>
                </div>
            </div>
            <div class="stat-card stat-warning">
                <div class="stat-icon"><i class="fa fa-undo"></i></div>
                <div class="stat-content">
                    <div class="stat-value">${format_currency(stats.status.returned.amount)}</div>
                    <div class="stat-label">${__('Returned')} (${stats.status.returned.count})</div>
                </div>
            </div>
        </div>
        
        <div class="cheque-alerts-grid">
            <div class="alert-card ${stats.overdue.count > 0 ? 'alert-danger' : 'alert-success'}">
                <div class="alert-icon"><i class="fa fa-exclamation-triangle"></i></div>
                <div class="alert-content">
                    <div class="alert-value">${stats.overdue.count}</div>
                    <div class="alert-label">${__('Overdue Cheques')}</div>
                    <div class="alert-amount">${format_currency(stats.overdue.amount)}</div>
                </div>
            </div>
            <div class="alert-card alert-info">
                <div class="alert-icon"><i class="fa fa-calendar-check-o"></i></div>
                <div class="alert-content">
                    <div class="alert-value">${stats.due_today.count}</div>
                    <div class="alert-label">${__('Due Today')}</div>
                    <div class="alert-amount">${format_currency(stats.due_today.amount)}</div>
                </div>
            </div>
            <div class="alert-card alert-primary">
                <div class="alert-icon"><i class="fa fa-calendar"></i></div>
                <div class="alert-content">
                    <div class="alert-value">${stats.due_this_week.count}</div>
                    <div class="alert-label">${__('Due This Week')}</div>
                    <div class="alert-amount">${format_currency(stats.due_this_week.amount)}</div>
                </div>
            </div>
            <div class="alert-card alert-secondary">
                <div class="alert-icon"><i class="fa fa-arrow-down"></i></div>
                <div class="alert-content">
                    <div class="alert-value">${stats.receivable.count}</div>
                    <div class="alert-label">${__('Receivable')}</div>
                    <div class="alert-amount">${format_currency(stats.receivable.amount)}</div>
                </div>
            </div>
        </div>
    `;
    
    $('.cheque-stats-container').html(html);
}

function render_upcoming_cheques(cheques) {
    if (!cheques.length) {
        $('.upcoming-cheques-table').html('<p class="text-muted text-center p-4">' + __('No upcoming cheques') + '</p>');
        return;
    }
    
    let rows = cheques.map(c => `
        <tr class="${c.days_until_due <= 3 ? 'table-warning' : ''}">
            <td><a href="/app/cheque/${c.name}">${c.cheque_number}</a></td>
            <td>${c.bank_name}</td>
            <td>${c.party_name || c.party}</td>
            <td class="text-right font-weight-bold">${format_currency(c.amount)}</td>
            <td>${frappe.datetime.str_to_user(c.due_date)}</td>
            <td>
                <span class="badge ${c.days_until_due <= 0 ? 'badge-danger' : c.days_until_due <= 3 ? 'badge-warning' : 'badge-info'}">
                    ${c.days_until_due <= 0 ? __('Today') : c.days_until_due + ' ' + __('days')}
                </span>
            </td>
            <td>
                <button class="btn btn-xs btn-success" onclick="collect_cheque('${c.name}')">
                    <i class="fa fa-check"></i> ${__('Collect')}
                </button>
            </td>
        </tr>
    `).join('');
    
    let html = `
        <table class="table table-sm table-hover">
            <thead>
                <tr>
                    <th>${__('Cheque #')}</th>
                    <th>${__('Bank')}</th>
                    <th>${__('Party')}</th>
                    <th class="text-right">${__('Amount')}</th>
                    <th>${__('Due Date')}</th>
                    <th>${__('Days')}</th>
                    <th>${__('Action')}</th>
                </tr>
            </thead>
            <tbody>${rows}</tbody>
        </table>
    `;
    
    $('.upcoming-cheques-table').html(html);
}

function render_overdue_cheques(cheques) {
    if (!cheques.length) {
        $('.overdue-cheques-table').html('<p class="text-muted text-center p-4">' + __('No overdue cheques') + '</p>');
        return;
    }
    
    let rows = cheques.map(c => `
        <tr class="table-danger">
            <td><a href="/app/cheque/${c.name}">${c.cheque_number}</a></td>
            <td>${c.bank_name}</td>
            <td>${c.party_name || c.party}</td>
            <td class="text-right font-weight-bold">${format_currency(c.amount)}</td>
            <td>${frappe.datetime.str_to_user(c.due_date)}</td>
            <td><span class="badge badge-danger">${c.days_overdue} ${__('days')}</span></td>
            <td>
                <button class="btn btn-xs btn-success mr-1" onclick="collect_cheque('${c.name}')">
                    <i class="fa fa-check"></i>
                </button>
                <button class="btn btn-xs btn-danger" onclick="mark_bounced('${c.name}')">
                    <i class="fa fa-times"></i>
                </button>
            </td>
        </tr>
    `).join('');
    
    let html = `
        <table class="table table-sm">
            <thead>
                <tr>
                    <th>${__('Cheque #')}</th>
                    <th>${__('Bank')}</th>
                    <th>${__('Party')}</th>
                    <th class="text-right">${__('Amount')}</th>
                    <th>${__('Due Date')}</th>
                    <th>${__('Overdue')}</th>
                    <th>${__('Action')}</th>
                </tr>
            </thead>
            <tbody>${rows}</tbody>
        </table>
    `;
    
    $('.overdue-cheques-table').html(html);
}

function render_recent_collections(cheques) {
    if (!cheques.length) {
        $('.recent-collections-table').html('<p class="text-muted text-center p-4">' + __('No recent collections') + '</p>');
        return;
    }
    
    let rows = cheques.map(c => `
        <tr>
            <td><a href="/app/cheque/${c.name}">${c.cheque_number}</a></td>
            <td>${c.party_name || c.party}</td>
            <td class="text-right text-success font-weight-bold">${format_currency(c.amount)}</td>
            <td>${frappe.datetime.str_to_user(c.collection_date)}</td>
        </tr>
    `).join('');
    
    let html = `
        <table class="table table-sm">
            <thead>
                <tr>
                    <th>${__('Cheque #')}</th>
                    <th>${__('Party')}</th>
                    <th class="text-right">${__('Amount')}</th>
                    <th>${__('Collected')}</th>
                </tr>
            </thead>
            <tbody>${rows}</tbody>
        </table>
    `;
    
    $('.recent-collections-table').html(html);
}

function format_currency(value) {
    // Simple number formatting to avoid recursive call
    let num = parseFloat(value) || 0;
    return num.toLocaleString('en-US', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });
}

function collect_cheque(name) {
    frappe.prompt([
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
                return { filters: { 'account_type': 'Bank', 'is_group': 0 } };
            }
        }
    ], function(values) {
        frappe.call({
            method: 'real_estate.real_estate.doctype.cheque.cheque.collect_cheque_api',
            args: {
                cheque_name: name,
                collection_date: values.collection_date,
                bank_account: values.bank_account
            },
            callback: function(r) {
                if (!r.exc) {
                    frappe.show_alert({message: __('Cheque collected'), indicator: 'green'});
                    load_dashboard();
                }
            }
        });
    }, __('Collect Cheque'), __('Collect'));
}

function mark_bounced(name) {
    frappe.prompt([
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
    ], function(values) {
        frappe.call({
            method: 'real_estate.real_estate.doctype.cheque.cheque.mark_bounced_api',
            args: {
                cheque_name: name,
                bounce_date: values.bounce_date,
                reason: values.reason
            },
            callback: function(r) {
                if (!r.exc) {
                    frappe.show_alert({message: __('Cheque marked as bounced'), indicator: 'red'});
                    load_dashboard();
                }
            }
        });
    }, __('Mark Bounced'), __('Mark Bounced'));
}
