// Copyright (c) 2024, CodeNextAI.com and contributors
// For license information, please see license.txt

frappe.ui.form.on('Payment Entry', {
    refresh: function(frm) {
        // Add Real Estate specific functionality
        if (frm.doc.docstatus === 0) {
            setup_real_estate_fields(frm);
        }
        
        // Show linked cheque if exists
        if (frm.doc.cheque && frm.doc.docstatus === 1) {
            frm.add_custom_button(__('View Cheque'), function() {
                frappe.set_route('Form', 'Cheque', frm.doc.cheque);
            }, __('Cheque'));
        }
    },
    
    mode_of_payment: function(frm) {
        // Auto-set is_cheque_payment based on mode of payment
        if (frm.doc.mode_of_payment) {
            const cheque_modes = ['cheque', 'check', 'شيك', 'شيكات'];
            const mode_lower = frm.doc.mode_of_payment.toLowerCase();
            
            let is_cheque = false;
            for (const mode of cheque_modes) {
                if (mode_lower.includes(mode)) {
                    is_cheque = true;
                    break;
                }
            }
            
            frm.set_value('is_cheque_payment', is_cheque ? 1 : 0);
        }
    },
    
    party: function(frm) {
        // Try to auto-fill property sale agreement if customer has one
        if (frm.doc.party_type === 'Customer' && frm.doc.party) {
            fetch_customer_real_estate_info(frm);
        }
    }
});

function setup_real_estate_fields(frm) {
    // Make property_sale_agreement field easier to find
    if (frm.fields_dict.property_sale_agreement) {
        frm.set_query('property_sale_agreement', function() {
            return {
                filters: {
                    'docstatus': 1,
                    'customer': frm.doc.party || ''
                }
            };
        });
    }
    
    // Set query for property_unit
    if (frm.fields_dict.property_unit) {
        frm.set_query('property_unit', function() {
            if (frm.doc.property_sale_agreement) {
                return {
                    filters: {
                        'name': frappe.db.get_value('Property Sale Agreement', 
                            frm.doc.property_sale_agreement, 'property_unit')
                    }
                };
            }
            return {};
        });
    }
}

function fetch_customer_real_estate_info(frm) {
    // Check if customer has any active property sale agreements
    frappe.db.get_list('Property Sale Agreement', {
        filters: {
            'customer': frm.doc.party,
            'docstatus': 1
        },
        fields: ['name', 'property_unit', 'project'],
        limit: 1
    }).then(agreements => {
        if (agreements && agreements.length > 0) {
            const agreement = agreements[0];
            
            // Only set if not already set
            if (!frm.doc.property_sale_agreement) {
                frm.set_value('property_sale_agreement', agreement.name);
            }
        }
    });
}
