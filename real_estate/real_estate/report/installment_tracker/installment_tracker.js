	// Copyright (c) 2024, CodeNextAI.com and contributors
// For license information, please see license.txt

console.log("Installment Tracker JS loaded");

// Helper function to calculate dates
function getDateRange(period) {
	const today = frappe.datetime.get_today();
	const todayDate = new Date(today);
	let fromDate = today;
	let toDate = today;
	
	switch(period) {
		case 'today':
			fromDate = today;
			toDate = today;
			break;
		case 'this_week':
			const dayOfWeek = todayDate.getDay();
			const startOfWeek = new Date(todayDate);
			startOfWeek.setDate(todayDate.getDate() - dayOfWeek);
			const endOfWeek = new Date(startOfWeek);
			endOfWeek.setDate(startOfWeek.getDate() + 6);
			fromDate = frappe.datetime.obj_to_str(startOfWeek);
			toDate = frappe.datetime.obj_to_str(endOfWeek);
			break;
		case 'this_month':
			fromDate = frappe.datetime.month_start();
			toDate = frappe.datetime.month_end();
			break;
		case 'next_month':
			const nextMonth = new Date(todayDate.getFullYear(), todayDate.getMonth() + 1, 1);
			const nextMonthEnd = new Date(todayDate.getFullYear(), todayDate.getMonth() + 2, 0);
			fromDate = frappe.datetime.obj_to_str(nextMonth);
			toDate = frappe.datetime.obj_to_str(nextMonthEnd);
			break;
		case 'this_quarter':
			fromDate = frappe.datetime.quarter_start();
			toDate = frappe.datetime.quarter_end();
			break;
		case 'next_quarter':
			const quarterEnd = new Date(frappe.datetime.quarter_end());
			const nextQuarterStart = new Date(quarterEnd);
			nextQuarterStart.setDate(quarterEnd.getDate() + 1);
			const nextQuarterEnd = new Date(nextQuarterStart.getFullYear(), nextQuarterStart.getMonth() + 3, 0);
			fromDate = frappe.datetime.obj_to_str(nextQuarterStart);
			toDate = frappe.datetime.obj_to_str(nextQuarterEnd);
			break;
		case 'next_30_days':
			fromDate = today;
			const next30 = new Date(todayDate);
			next30.setDate(todayDate.getDate() + 30);
			toDate = frappe.datetime.obj_to_str(next30);
			break;
		case 'next_60_days':
			fromDate = today;
			const next60 = new Date(todayDate);
			next60.setDate(todayDate.getDate() + 60);
			toDate = frappe.datetime.obj_to_str(next60);
			break;
		case 'next_90_days':
			fromDate = today;
			const next90 = new Date(todayDate);
			next90.setDate(todayDate.getDate() + 90);
			toDate = frappe.datetime.obj_to_str(next90);
			break;
		case 'next_3_months':
			fromDate = today;
			const next3m = new Date(todayDate);
			next3m.setMonth(todayDate.getMonth() + 3);
			toDate = frappe.datetime.obj_to_str(next3m);
			break;
		case 'next_6_months':
			fromDate = today;
			const next6m = new Date(todayDate);
			next6m.setMonth(todayDate.getMonth() + 6);
			toDate = frappe.datetime.obj_to_str(next6m);
			break;
		case 'next_12_months':
			fromDate = today;
			const next12m = new Date(todayDate);
			next12m.setMonth(todayDate.getMonth() + 12);
			toDate = frappe.datetime.obj_to_str(next12m);
			break;
		case 'this_year':
			fromDate = frappe.datetime.year_start();
			toDate = frappe.datetime.year_end();
			break;
		case 'last_month':
			const lastMonth = new Date(todayDate.getFullYear(), todayDate.getMonth() - 1, 1);
			const lastMonthEnd = new Date(todayDate.getFullYear(), todayDate.getMonth(), 0);
			fromDate = frappe.datetime.obj_to_str(lastMonth);
			toDate = frappe.datetime.obj_to_str(lastMonthEnd);
			break;
		case 'last_quarter':
			const currQuarterStart = new Date(frappe.datetime.quarter_start());
			const lastQuarterEnd = new Date(currQuarterStart);
			lastQuarterEnd.setDate(currQuarterStart.getDate() - 1);
			const lastQuarterStart = new Date(lastQuarterEnd.getFullYear(), lastQuarterEnd.getMonth() - 2, 1);
			fromDate = frappe.datetime.obj_to_str(lastQuarterStart);
			toDate = frappe.datetime.obj_to_str(lastQuarterEnd);
			break;
		case 'last_year':
			const lastYear = todayDate.getFullYear() - 1;
			fromDate = `${lastYear}-01-01`;
			toDate = `${lastYear}-12-31`;
			break;
		case 'overdue':
			fromDate = '2000-01-01';
			toDate = frappe.datetime.add_days(today, -1);
			break;
		case 'all':
		default:
			fromDate = '';
			toDate = '';
			break;
	}
	
	return { from_date: fromDate, to_date: toDate };
}

frappe.query_reports["Installment Tracker"] = {
	"filters": [
		{
			"fieldname": "company",
			"label": __("Company"),
			"fieldtype": "Link",
			"options": "Company",
			"default": frappe.defaults.get_user_default("Company"),
			"reqd": 0,
			"on_change": function() {
				// Clear dependent filters when company changes
				frappe.query_report.set_filter_value('project', '');
				frappe.query_report.set_filter_value('customer', '');
				frappe.query_report.set_filter_value('sales_invoice', '');
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "fiscal_year",
			"label": __("Fiscal Year"),
			"fieldtype": "Link",
			"options": "Fiscal Year",
			"on_change": function() {
				const fy = frappe.query_report.get_filter_value('fiscal_year');
				if (fy) {
					frappe.db.get_value('Fiscal Year', fy, ['year_start_date', 'year_end_date'])
						.then(r => {
							if (r.message) {
								// Set flag to prevent circular refresh
								frappe.query_report._skip_refresh = true;
								frappe.query_report.set_filter_value('date_range', '');
								frappe.query_report.set_filter_value('from_date', r.message.year_start_date);
								frappe.query_report.set_filter_value('to_date', r.message.year_end_date);
								frappe.query_report._skip_refresh = false;
								frappe.query_report.refresh();
							}
						});
				} else {
					frappe.query_report.refresh();
				}
			}
		},
		{
			"fieldname": "date_range",
			"label": __("Quick Date Range"),
			"fieldtype": "Select",
			"options": "\nToday\nThis Week\nThis Month\nNext Month\nThis Quarter\nNext Quarter\nNext 30 Days\nNext 60 Days\nNext 90 Days\nNext 3 Months\nNext 6 Months\nNext 12 Months\nThis Year\nLast Month\nLast Quarter\nLast Year\nOverdue Only\nAll Time",
			"on_change": function() {
				const range = frappe.query_report.get_filter_value('date_range');
				if (range) {
					const rangeMap = {
						'Today': 'today',
						'This Week': 'this_week',
						'This Month': 'this_month',
						'Next Month': 'next_month',
						'This Quarter': 'this_quarter',
						'Next Quarter': 'next_quarter',
						'Next 30 Days': 'next_30_days',
						'Next 60 Days': 'next_60_days',
						'Next 90 Days': 'next_90_days',
						'Next 3 Months': 'next_3_months',
						'Next 6 Months': 'next_6_months',
						'Next 12 Months': 'next_12_months',
						'This Year': 'this_year',
						'Last Month': 'last_month',
						'Last Quarter': 'last_quarter',
						'Last Year': 'last_year',
						'Overdue Only': 'overdue',
						'All Time': 'all'
					};
					const dates = getDateRange(rangeMap[range] || 'all');
					// Set flag to prevent circular refresh
					frappe.query_report._skip_refresh = true;
					frappe.query_report.set_filter_value('fiscal_year', '');
					frappe.query_report.set_filter_value('from_date', dates.from_date);
					frappe.query_report.set_filter_value('to_date', dates.to_date);
					frappe.query_report._skip_refresh = false;
					frappe.query_report.refresh();
				}
			}
		},
		{
			"fieldname": "from_date",
			"label": __("From Date"),
			"fieldtype": "Date",
			"on_change": function() {
				if (frappe.query_report._skip_refresh) return;
				frappe.query_report._skip_refresh = true;
				frappe.query_report.set_filter_value('date_range', '');
				frappe.query_report.set_filter_value('fiscal_year', '');
				frappe.query_report._skip_refresh = false;
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "to_date",
			"label": __("To Date"),
			"fieldtype": "Date",
			"on_change": function() {
				if (frappe.query_report._skip_refresh) return;
				frappe.query_report._skip_refresh = true;
				frappe.query_report.set_filter_value('date_range', '');
				frappe.query_report.set_filter_value('fiscal_year', '');
				frappe.query_report._skip_refresh = false;
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "project",
			"label": __("Project"),
			"fieldtype": "Link",
			"options": "Project",
			"get_query": function() {
				let filters = { "is_real_estate_project": 1 };
				let company = frappe.query_report.get_filter_value('company');
				if (company) {
					filters["company"] = company;
				}
				return { filters: filters };
			},
			"on_change": function() {
				// Clear dependent filters when project changes
				frappe.query_report.set_filter_value('customer', '');
				frappe.query_report.set_filter_value('sales_invoice', '');
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "customer",
			"label": __("Customer"),
			"fieldtype": "Link",
			"options": "Customer",
			"get_query": function() {
				let project = frappe.query_report.get_filter_value('project');
				if (project) {
					// Get customers who have sales invoices for this project
					return {
						query: "real_estate.real_estate.report.installment_tracker.installment_tracker.get_customers_for_project",
						filters: { "project": project }
					};
				}
				return {};
			},
			"on_change": function() {
				// Clear sales invoice when customer changes
				frappe.query_report.set_filter_value('sales_invoice', '');
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "sales_invoice",
			"label": __("Sales Invoice"),
			"fieldtype": "Link",
			"options": "Sales Invoice",
			"get_query": function() {
				let filters = { "docstatus": 1 };
				let customer = frappe.query_report.get_filter_value('customer');
				let project = frappe.query_report.get_filter_value('project');
				let company = frappe.query_report.get_filter_value('company');
				
				if (customer) {
					filters["customer"] = customer;
				}
				if (project) {
					filters["project"] = project;
				}
				if (company) {
					filters["company"] = company;
				}
				return { filters: filters };
			},
			"on_change": function() {
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "payment_status",
			"label": __("Payment Status"),
			"fieldtype": "Select",
			"options": "\nAll\nPaid\nCheque Pending\nUnpaid\nOverdue\nDue Soon\nDue Today\nUpcoming\nBounced\nHas Cheque",
			"on_change": function() {
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "cheque_status",
			"label": __("Cheque Status"),
			"fieldtype": "Select",
			"options": "\nUnder Collection\nCollected\nSettled\nBounced\nReturned\nNo Cheque",
			"on_change": function() {
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "min_amount",
			"label": __("Min Amount"),
			"fieldtype": "Currency",
			"description": "Filter installments >= this amount",
			"on_change": function() {
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "max_amount",
			"label": __("Max Amount"),
			"fieldtype": "Currency",
			"description": "Filter installments <= this amount",
			"on_change": function() {
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "real_estate_only",
			"label": __("Real Estate Only"),
			"fieldtype": "Check",
			"default": 0,
			"on_change": function() {
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "group_by",
			"label": __("Group By"),
			"fieldtype": "Select",
			"options": "\nCustomer\nProject\nMonth\nQuarter\nYear\nStatus",
			"on_change": function() {
				frappe.query_report.refresh();
			}
		},
		{
			"fieldname": "chart_type",
			"label": __("Chart Type"),
			"fieldtype": "Select",
			"options": "status_distribution\nmonthly_collection\ncustomer_wise\nproject_wise\ntrend_analysis",
			"default": "status_distribution",
			"on_change": function() {
				frappe.query_report.refresh();
			}
		}
	],

	"formatter": function(value, row, column, data, default_formatter) {
		try {
			value = default_formatter(value, row, column, data);
			
			if (!data || !column || !column.fieldname) return value;
			
			// Status with colored pills
			if (column.fieldname == "status" && data.status) {
				let color_map = {
					'Paid': 'green',
					'Partially Paid': 'cyan',
					'Cheque Pending': 'purple',
					'Overdue': 'red',
					'Due Today': 'orange',
					'Due Soon': 'yellow',
					'Upcoming': 'blue',
					'Scheduled': 'gray',
					'Bounced': 'red'
				};
				let color = color_map[data.status] || 'gray';
				value = `<span class="indicator-pill ${color}">${data.status || ''}</span>`;
			}
			
			// Payment method with colored pills
			if (column.fieldname == "payment_method" && data.payment_method) {
				let method_color = data.payment_method === 'Cash' ? 'green' : 'blue';
				value = `<span class="indicator-pill ${method_color}">${data.payment_method}</span>`;
			}
			
			// Cheque status with colored pills
			if (column.fieldname == "cheque_status" && data.cheque_status) {
				let cheque_color_map = {
					'Under Collection': 'orange',
					'Collected': 'green',
					'Bounced': 'red',
					'Returned': 'yellow',
					'Settled': 'blue',
					'Draft': 'gray'
				};
				let color = cheque_color_map[data.cheque_status] || 'gray';
				value = `<span class="indicator-pill ${color}">${data.cheque_status || ''}</span>`;
			}
			
			// Cheque pending amount in purple
			if (column.fieldname == "cheque_pending" && data.cheque_pending && parseFloat(data.cheque_pending) > 0) {
				value = `<span style="color: #9b59b6; font-weight: bold;">${value}</span>`;
			}
			
			// Actual collected in green
			if (column.fieldname == "actual_collected" && data.actual_collected && parseFloat(data.actual_collected) > 0) {
				value = `<span style="color: #27ae60; font-weight: bold;">${value}</span>`;
			}
			
			// Outstanding in orange/red
			if (column.fieldname == "outstanding" && data.outstanding && parseFloat(data.outstanding) > 0) {
				let color = data.status === 'Overdue' ? '#e74c3c' : '#e67e22';
				value = `<span style="color: ${color}; font-weight: bold;">${value}</span>`;
			}
			
			// Days status with colors
			if (column.fieldname == "days_status" && data.days_status !== undefined && data.days_status !== null) {
				let days = parseFloat(data.days_status) || 0;
				if (data.status === 'Paid') {
					// Paid - show checkmark
					value = `<span style="color: #27ae60;">✓</span>`;
				} else if (days < 0) {
					// Overdue - show as positive with red
					value = `<span style="color: #e74c3c; font-weight: bold;">${Math.abs(days)} ${__("overdue")}</span>`;
				} else if (days == 0) {
					// Due today
					value = `<span style="color: #e67e22; font-weight: bold;">${__("Today")}</span>`;
				} else if (days > 0 && days <= 7) {
					// Due soon - yellow
					value = `<span style="color: #f39c12;">${days} ${__("days")}</span>`;
				} else if (days > 7 && days <= 30) {
					// Upcoming - blue
					value = `<span style="color: #3498db;">${days} ${__("days")}</span>`;
				} else if (days > 30) {
					// Scheduled - gray
					value = `<span style="color: #95a5a6;">${days} ${__("days")}</span>`;
				}
			}
			
			// Collection percentage
			if (column.fieldname == "collection_pct" && data.collection_pct !== undefined) {
				let pct = parseFloat(data.collection_pct) || 0;
				let color = "#e74c3c";
				if (pct >= 80) color = "#27ae60";
				else if (pct >= 50) color = "#f39c12";
				value = `<span style="color: ${color}; font-weight: bold;">${value}</span>`;
			}
			
			// Paid amount in green
			if (column.fieldname == "paid_amount" && data.paid_amount && parseFloat(data.paid_amount) > 0) {
				value = `<span style="color: #27ae60;">${value}</span>`;
			}
			
			return value;
		} catch (e) {
			console.error("Formatter error:", e, column, data);
			return value || '';
		}
	},

	"onload": function(report) {
		// Add Create Payment Entry button
		report.page.add_inner_button(__("Create Payment Entry"), function() {
			// Get selected rows using frappe.query_report
			let checked = [];
			if (frappe.query_report.datatable && frappe.query_report.datatable.rowmanager) {
				let checked_rows = frappe.query_report.datatable.rowmanager.getCheckedRows();
				checked = checked_rows || [];
			}
			
			if (checked.length === 0) {
				// Try alternative method - prompt user to click on a row
				frappe.prompt([
					{
						fieldname: 'invoice',
						label: __('Sales Invoice'),
						fieldtype: 'Link',
						options: 'Sales Invoice',
						reqd: 1,
						get_query: () => ({ filters: { docstatus: 1, outstanding_amount: ['>', 0] } })
					},
					{
						fieldname: 'amount',
						label: __('Amount'),
						fieldtype: 'Currency',
						reqd: 1
					}
				], (values) => {
					create_payment_entry({
						sales_invoice: values.invoice,
						outstanding: values.amount,
						payment_term: 'Payment'
					});
				}, __('Create Payment Entry'), __('Create'));
				return;
			}
			
			if (checked.length > 1) {
				frappe.msgprint(__("Please select only one installment"));
				return;
			}
			
			// Get the row data
			let row_idx = checked[0];
			let row_data = frappe.query_report.data[row_idx];
			
			if (!row_data) {
				frappe.msgprint(__("Could not get row data. Please try again."));
				return;
			}
			
			if (row_data.status === 'Paid') {
				frappe.msgprint(__("This installment is already paid"));
				return;
			}
			
			create_payment_entry(row_data);
		}, __("Actions"));
		
		// Add Customer Statement button
		report.page.add_inner_button(__("Customer Statement"), function() {
			let customer = frappe.query_report.get_filter_value('customer');
			if (!customer) {
				frappe.msgprint(__("Please select a customer first"));
				return;
			}
			show_customer_statement(customer);
		}, __("Actions"));
		
		// Add Export button
		report.page.add_inner_button(__("Export to Excel"), function() {
			frappe.query_report.export_report();
		});
	},

	"get_datatable_options": function(options) {
		return Object.assign(options, {
			checkboxColumn: true,
			serialNoColumn: false
		});
	}
};

function create_payment_entry(row_data) {
	// Show confirmation dialog with amount
	let amount = parseFloat(row_data.outstanding) || 0;
	let payment_term = row_data.payment_term || 'Payment';
	
	frappe.confirm(
		__('Create Payment Entry for {0}?<br><br>Amount: <b>{1}</b>', 
			[payment_term, format_currency(amount)]),
		function() {
			// Yes - create payment entry
			frappe.call({
				method: "real_estate.real_estate.report.installment_tracker.installment_tracker.create_payment_entry",
				args: {
					sales_invoice: row_data.sales_invoice,
					payment_schedule_name: row_data.schedule_name || null,
					amount: amount,
					payment_term: payment_term
				},
				freeze: true,
				freeze_message: __("Creating Payment Entry..."),
				callback: function(r) {
					if (r.message) {
						frappe.show_alert({
							message: __('Payment Entry {0} created', [r.message.name]),
							indicator: 'green'
						});
						frappe.set_route("Form", "Payment Entry", r.message.name);
					}
				},
				error: function(r) {
					frappe.msgprint({
						title: __('Error'),
						indicator: 'red',
						message: __('Failed to create Payment Entry. Please try again.')
					});
				}
			});
		}
	);
}

function show_customer_statement(customer) {
	let d = new frappe.ui.Dialog({
		title: __("Customer Statement"),
		size: "extra-large",
		fields: [
			{
				fieldtype: "HTML",
				fieldname: "statement_html"
			}
		]
	});
	
	frappe.call({
		method: "real_estate.real_estate.report.installment_tracker.installment_tracker.get_customer_statement",
		args: { customer: customer },
		callback: function(r) {
			if (r.message) {
				let data = r.message;
				let html = render_customer_statement(data);
				d.fields_dict.statement_html.$wrapper.html(html);
				d.show();
			}
		}
	});
}

function render_customer_statement(data) {
	let summary = data.summary;
	let next_due = data.next_due;
	let installments = data.installments || {};
	
	// Build next due section
	let next_due_html = '';
	if (next_due) {
		next_due_html = `
			<div class="next-due-card">
				<div class="next-due-title">${__("Next Due Payment")}</div>
				<div class="next-due-content">
					<div class="next-due-amount">${format_currency(next_due.outstanding)}</div>
					<div class="next-due-details">
						<span class="next-due-term">${next_due.payment_term || __("Installment")}</span>
						<span class="next-due-date">${__("Due")}: ${next_due.due_date}</span>
						${next_due.days_until !== undefined ? `<span class="next-due-days">(${next_due.days_until} ${__("days")})</span>` : ''}
					</div>
					<div class="next-due-invoice">${__("Invoice")}: ${next_due.invoice}</div>
				</div>
			</div>
		`;
	}
	
	// Build overdue installments table
	let overdue_html = '';
	if (installments.overdue && installments.overdue.length > 0) {
		overdue_html = `
			<div class="section-title section-overdue">${__("Overdue Installments")} (${installments.overdue.length})</div>
			<table class="data-table">
				<thead>
					<tr>
						<th>${__("Invoice")}</th>
						<th>${__("Payment Term")}</th>
						<th>${__("Due Date")}</th>
						<th>${__("Days Overdue")}</th>
						<th class="amount">${__("Amount")}</th>
						<th class="amount">${__("Outstanding")}</th>
					</tr>
				</thead>
				<tbody>
					${installments.overdue.map(inst => `
						<tr class="row-overdue">
							<td><a href="/app/sales-invoice/${inst.invoice}">${inst.invoice}</a></td>
							<td>${inst.payment_term || '-'}</td>
							<td>${inst.due_date}</td>
							<td class="status-unpaid">${inst.days_overdue} ${__("days")}</td>
							<td class="amount">${format_currency(inst.payment_amount)}</td>
							<td class="amount status-unpaid">${format_currency(inst.outstanding)}</td>
						</tr>
					`).join('')}
				</tbody>
			</table>
		`;
	}
	
	// Build upcoming installments table
	let upcoming_html = '';
	if (installments.upcoming && installments.upcoming.length > 0) {
		upcoming_html = `
			<div class="section-title section-upcoming">${__("Upcoming Installments")} (${installments.upcoming.length})</div>
			<table class="data-table">
				<thead>
					<tr>
						<th>${__("Invoice")}</th>
						<th>${__("Payment Term")}</th>
						<th>${__("Due Date")}</th>
						<th>${__("Days Until")}</th>
						<th class="amount">${__("Amount")}</th>
						<th class="amount">${__("Outstanding")}</th>
					</tr>
				</thead>
				<tbody>
					${installments.upcoming.map(inst => `
						<tr>
							<td><a href="/app/sales-invoice/${inst.invoice}">${inst.invoice}</a></td>
							<td>${inst.payment_term || '-'}</td>
							<td>${inst.due_date}</td>
							<td>${inst.days_until !== undefined ? inst.days_until + ' ' + __("days") : '-'}</td>
							<td class="amount">${format_currency(inst.payment_amount)}</td>
							<td class="amount">${format_currency(inst.outstanding)}</td>
						</tr>
					`).join('')}
				</tbody>
			</table>
		`;
	}
	
	let html = `
		<div class="customer-statement">
			<style>
				.customer-statement { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }
				.statement-header { text-align: center; margin-bottom: 20px; padding-bottom: 15px; border-bottom: 2px solid #ddd; }
				.statement-header h2 { margin: 0; color: #333; }
				.statement-header p { margin: 5px 0; color: #666; }
				.summary-cards { display: grid; grid-template-columns: repeat(4, 1fr); gap: 15px; margin-bottom: 25px; }
				.summary-card { background: #f8f9fa; border-radius: 8px; padding: 15px; text-align: center; }
				.summary-card .value { font-size: 20px; font-weight: bold; color: #333; }
				.summary-card .label { font-size: 12px; color: #666; margin-top: 5px; }
				.summary-card.green .value { color: #27ae60; }
				.summary-card.red .value { color: #e74c3c; }
				.summary-card.blue .value { color: #3498db; }
				.summary-card.orange .value { color: #e67e22; }
				.next-due-card { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border-radius: 12px; padding: 20px; margin-bottom: 25px; }
				.next-due-title { font-size: 14px; opacity: 0.9; margin-bottom: 10px; }
				.next-due-amount { font-size: 28px; font-weight: bold; margin-bottom: 8px; }
				.next-due-details { font-size: 14px; opacity: 0.9; }
				.next-due-details span { margin-right: 15px; }
				.next-due-invoice { font-size: 12px; opacity: 0.8; margin-top: 8px; }
				.section-title { font-size: 16px; font-weight: 600; margin: 20px 0 10px; color: #333; border-bottom: 1px solid #eee; padding-bottom: 5px; }
				.section-overdue { color: #e74c3c; border-color: #e74c3c; }
				.section-upcoming { color: #3498db; border-color: #3498db; }
				.data-table { width: 100%; border-collapse: collapse; margin-bottom: 20px; font-size: 13px; }
				.data-table th, .data-table td { padding: 10px; text-align: left; border-bottom: 1px solid #eee; }
				.data-table th { background: #f8f9fa; font-weight: 600; color: #333; }
				.data-table tr:hover { background: #f8f9fa; }
				.row-overdue { background: #fff5f5; }
				.amount { text-align: right; font-family: monospace; }
				.status-paid { color: #27ae60; }
				.status-unpaid { color: #e74c3c; }
				.print-btn { margin-top: 20px; }
			</style>
			
			<div class="statement-header">
				<h2>${__("كشف حساب العميل")}</h2>
				<h3>${data.customer_name || data.customer}</h3>
				<p>${__("Customer Code")}: ${data.customer}</p>
				<p>${__("Statement Date")}: ${frappe.datetime.nowdate()}</p>
			</div>
			
			${next_due_html}
			
			<div class="summary-cards">
				<div class="summary-card blue">
					<div class="value">${format_currency(summary.total_invoiced)}</div>
					<div class="label">${__("Total Invoiced")}</div>
				</div>
				<div class="summary-card green">
					<div class="value">${format_currency(summary.total_paid)}</div>
					<div class="label">${__("Total Paid")}</div>
				</div>
				<div class="summary-card red">
					<div class="value">${format_currency(summary.total_overdue || 0)}</div>
					<div class="label">${__("Overdue")} (${summary.overdue_installments || 0})</div>
				</div>
				<div class="summary-card orange">
					<div class="value">${format_currency(summary.total_upcoming || 0)}</div>
					<div class="label">${__("Upcoming")} (${summary.upcoming_installments || 0})</div>
				</div>
			</div>
			
			${overdue_html}
			
			${upcoming_html}
			
			<div class="section-title">${__("Invoices")}</div>
			<table class="data-table">
				<thead>
					<tr>
						<th>${__("Invoice")}</th>
						<th>${__("Date")}</th>
						<th>${__("Project")}</th>
						<th>${__("Unit")}</th>
						<th class="amount">${__("Total")}</th>
						<th class="amount">${__("Outstanding")}</th>
						<th>${__("Status")}</th>
					</tr>
				</thead>
				<tbody>
					${data.invoices.map(inv => `
						<tr>
							<td><a href="/app/sales-invoice/${inv.invoice}">${inv.invoice}</a></td>
							<td>${inv.posting_date}</td>
							<td>${inv.project || '-'}</td>
							<td>${inv.property_unit || '-'}</td>
							<td class="amount">${format_currency(inv.grand_total)}</td>
							<td class="amount ${inv.outstanding_amount > 0 ? 'status-unpaid' : 'status-paid'}">${format_currency(inv.outstanding_amount)}</td>
							<td>${inv.status}</td>
						</tr>
					`).join('')}
				</tbody>
			</table>
			
			<div class="section-title">${__("Payments")}</div>
			<table class="data-table">
				<thead>
					<tr>
						<th>${__("Payment")}</th>
						<th>${__("Date")}</th>
						<th>${__("Invoice")}</th>
						<th>${__("Reference")}</th>
						<th class="amount">${__("Amount")}</th>
					</tr>
				</thead>
				<tbody>
					${data.payments.length > 0 ? data.payments.map(pay => `
						<tr>
							<td><a href="/app/payment-entry/${pay.payment}">${pay.payment}</a></td>
							<td>${pay.posting_date}</td>
							<td>${pay.invoice || '-'}</td>
							<td>${pay.reference_no || '-'}</td>
							<td class="amount status-paid">${format_currency(pay.paid_amount)}</td>
						</tr>
					`).join('') : `<tr><td colspan="5" style="text-align: center; color: #999;">${__("No payments found")}</td></tr>`}
				</tbody>
			</table>
			
			<div class="print-btn">
				<button class="btn btn-primary btn-sm" onclick="window.print()">
					${__("Print Statement")}
				</button>
			</div>
		</div>
	`;
	
	return html;
}

function format_currency(value) {
	if (value === null || value === undefined || isNaN(value)) {
		return '0.00';
	}
	let num = parseFloat(value) || 0;
	let currency = frappe.boot.sysdefaults.currency || 'EGP';
	try {
		return num.toLocaleString('en-US', {
			minimumFractionDigits: 2,
			maximumFractionDigits: 2
		}) + ' ' + currency;
	} catch (e) {
		return num.toFixed(2) + ' ' + currency;
	}
}
