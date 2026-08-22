// Copyright (c) 2024, CodeNextAI.com and contributors
// For license information, please see license.txt

frappe.ui.form.on('Property Purchase', {
	refresh: function(frm) {
		// Set queries for filters
		frm.set_query('property_unit', function() {
			return {
				query: 'real_estate.real_estate.doctype.property_purchase.property_purchase.get_sold_units'
			};
		});
		
		frm.set_query('supplier', function() {
			return {
				filters: {
					'disabled': 0
				}
			};
		});
		
		frm.set_query('target_project', function() {
			return {
				filters: {
					'is_real_estate_project': 1,
					'status': ['not in', ['Completed', 'Cancelled']]
				}
			};
		});
		
		frm.set_query('asset_account', function() {
			return {
				filters: {
					'company': frm.doc.company,
					'root_type': ['in', ['Asset', 'Expense']],
					'is_group': 0
				}
			};
		});
		
		frm.set_query('cost_center', function() {
			return {
				filters: {
					'company': frm.doc.company,
					'is_group': 0
				}
			};
		});
		
		// Add custom buttons
		if (frm.doc.docstatus === 0 && !frm.is_new()) {
			frm.add_custom_button(__('Create Supplier'), function() {
				create_supplier_from_seller(frm);
			}, __('Actions'));
		}
		
		if (frm.doc.docstatus === 1) {
			// View linked documents
			if (frm.doc.purchase_invoice) {
				frm.add_custom_button(__('View Purchase Invoice'), function() {
					frappe.set_route('Form', 'Purchase Invoice', frm.doc.purchase_invoice);
				}, __('View'));
			}
			
			if (frm.doc.created_property_unit) {
				frm.add_custom_button(__('View Property Unit'), function() {
					frappe.set_route('Form', 'Property Unit', frm.doc.created_property_unit);
				}, __('View'));
			}
			
			// Payment button if outstanding
			if (flt(frm.doc.outstanding_amount) > 0) {
				frm.add_custom_button(__('Make Payment'), function() {
					make_payment(frm);
				}, __('Actions'));
			}
		}
		
		// Show status indicator
		if (frm.doc.status) {
			let indicator = 'gray';
			switch(frm.doc.status) {
				case 'Draft': indicator = 'gray'; break;
				case 'Pending Approval': indicator = 'orange'; break;
				case 'Approved': indicator = 'blue'; break;
				case 'Completed': indicator = 'green'; break;
				case 'Cancelled': indicator = 'red'; break;
			}
			frm.page.set_indicator(__(frm.doc.status), indicator);
		}
	},
	
	setup: function(frm) {
		// Set default company
		if (!frm.doc.company) {
			frm.set_value('company', frappe.defaults.get_user_default('Company'));
		}
	},
	
	purchase_type: function(frm) {
		// Clear fields when purchase type changes
		if (frm.doc.purchase_type === 'Buyback') {
			// Clear external purchase fields
			frm.set_value('unit_name', '');
			frm.set_value('property_address', '');
			frm.set_value('city', '');
			frm.set_value('district', '');
		} else {
			// Clear buyback fields
			frm.set_value('property_unit', '');
			frm.set_value('original_sale_agreement', '');
		}
	},
	
	property_unit: function(frm) {
		// Fetch property unit details for buyback
		if (frm.doc.property_unit && frm.doc.purchase_type === 'Buyback') {
			frappe.call({
				method: 'real_estate.real_estate.doctype.property_purchase.property_purchase.get_property_unit_details',
				args: {
					property_unit: frm.doc.property_unit
				},
				callback: function(r) {
					if (r.message) {
						frm.set_value('unit_name', r.message.unit_name);
						frm.set_value('unit_type', r.message.unit_type);
						frm.set_value('square_footage', r.message.square_footage);
						frm.set_value('built_up_area', r.message.built_up_area);
						frm.set_value('bedrooms', r.message.bedrooms);
						frm.set_value('bathrooms', r.message.bathrooms);
						frm.set_value('location', r.message.location);
						
						// Set seller as current buyer
						if (r.message.current_buyer) {
							frm.set_value('seller_name', r.message.current_buyer);
							frm.set_value('seller_type', 'Individual');
						}
						
						// Set original sale agreement
						if (r.message.sale_agreement) {
							frm.set_value('original_sale_agreement', r.message.sale_agreement);
						}
						
						// Suggest buyback price based on original sale
						if (r.message.sale_price && !frm.doc.purchase_price) {
							frappe.msgprint(__('Original sale price was {0}. Consider this when setting buyback price.', 
								[format_currency(r.message.sale_price)]));
						}
					}
				}
			});
		}
	},
	
	purchase_price: function(frm) {
		calculate_totals(frm);
	},
	
	registration_fees: function(frm) {
		calculate_totals(frm);
	},
	
	legal_fees: function(frm) {
		calculate_totals(frm);
	},
	
	commission_amount: function(frm) {
		calculate_totals(frm);
	},
	
	other_costs: function(frm) {
		calculate_totals(frm);
	},
	
	paid_amount: function(frm) {
		calculate_totals(frm);
	},
	
	payment_mode: function(frm) {
		// Show/hide payment schedule based on mode
		if (frm.doc.payment_mode === 'Cash' || frm.doc.payment_mode === 'Bank Transfer') {
			frm.set_value('payment_schedule', []);
		}
	},
	
	payment_terms_template: function(frm) {
		// Generate payment schedule from template
		if (frm.doc.payment_terms_template && frm.doc.total_cost) {
			frappe.call({
				method: 'erpnext.controllers.accounts_controller.get_payment_terms',
				args: {
					terms_template: frm.doc.payment_terms_template,
					posting_date: frm.doc.purchase_date,
					grand_total: frm.doc.total_cost,
					base_grand_total: frm.doc.total_cost
				},
				callback: function(r) {
					if (r.message) {
						frm.clear_table('payment_schedule');
						r.message.forEach(function(row) {
							let child = frm.add_child('payment_schedule');
							child.due_date = row.due_date;
							child.payment_amount = row.payment_amount;
							child.description = row.description;
						});
						frm.refresh_field('payment_schedule');
					}
				}
			});
		}
	},
	
	seller_name: function(frm) {
		// Check if supplier exists
		if (frm.doc.seller_name) {
			frappe.db.get_value('Supplier', {supplier_name: frm.doc.seller_name}, 'name')
				.then(r => {
					if (r.message && r.message.name) {
						frm.set_value('supplier', r.message.name);
					}
				});
		}
	}
});

function calculate_totals(frm) {
	let total = flt(frm.doc.purchase_price) + flt(frm.doc.registration_fees) + 
				flt(frm.doc.legal_fees) + flt(frm.doc.commission_amount) + flt(frm.doc.other_costs);
	
	frm.set_value('total_cost', total);
	frm.set_value('outstanding_amount', total - flt(frm.doc.paid_amount));
}

function create_supplier_from_seller(frm) {
	if (!frm.doc.seller_name) {
		frappe.msgprint(__('Please enter Seller Name first'));
		return;
	}
	
	frappe.call({
		method: 'frappe.client.insert',
		args: {
			doc: {
				doctype: 'Supplier',
				supplier_name: frm.doc.seller_name,
				supplier_type: frm.doc.seller_type === 'Company' ? 'Company' : 'Individual',
				supplier_group: 'All Supplier Groups',
				tax_id: frm.doc.seller_id_number
			}
		},
		callback: function(r) {
			if (r.message) {
				frm.set_value('supplier', r.message.name);
				frappe.msgprint(__('Supplier {0} created', [r.message.name]));
			}
		}
	});
}

function make_payment(frm) {
	frappe.call({
		method: 'erpnext.accounts.doctype.payment_entry.payment_entry.get_payment_entry',
		args: {
			dt: 'Purchase Invoice',
			dn: frm.doc.purchase_invoice,
			party_amount: frm.doc.outstanding_amount
		},
		callback: function(r) {
			if (r.message) {
				let doc = frappe.model.sync(r.message);
				frappe.set_route('Form', doc[0].doctype, doc[0].name);
			}
		}
	});
}
