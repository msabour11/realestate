// Copyright (c) 2024, CodeNextAI.com and contributors
// For license information, please see license.txt

frappe.ui.form.on('Property Sale Agreement', {
    refresh: function(frm) {
        // Add Create Sales Invoice button for submitted documents
        if (frm.doc.docstatus === 1 && !frm.doc.sales_invoice) {
            frm.add_custom_button(__('Create Sales Invoice'), function() {
                frappe.call({
                    method: 'real_estate.real_estate.doctype.property_sale_agreement.property_sale_agreement.create_sales_invoice',
                    args: {
                        docname: frm.doc.name
                    },
                    freeze: true,
                    freeze_message: __('Creating Sales Invoice...'),
                    callback: function(r) {
                        if (r.message) {
                            frm.reload_doc();
                        }
                    }
                });
            }, __('Create'));
        }
        
        // Show link to Sales Invoice if exists
        if (frm.doc.sales_invoice) {
            frm.add_custom_button(__('View Sales Invoice'), function() {
                frappe.set_route('Form', 'Sales Invoice', frm.doc.sales_invoice);
            }, __('View'));
        }
        
        // Show link to Property Unit
        if (frm.doc.property_unit) {
            frm.add_custom_button(__('View Property Unit'), function() {
                frappe.set_route('Form', 'Property Unit', frm.doc.property_unit);
            }, __('View'));
        }
    },
    
    property_unit: function(frm) {
        // Fetch unit details when property unit is selected
        if (frm.doc.property_unit) {
            frappe.db.get_doc('Property Unit', frm.doc.property_unit).then(unit => {
                frm.set_value('project', unit.project);
                frm.set_value('property', unit.property);
                frm.set_value('unit_type', unit.unit_type);
                frm.set_value('unit_area', unit.square_footage);
                frm.set_value('floor_number', unit.floor_number);
                
                if (!frm.doc.sale_price) {
                    frm.set_value('sale_price', unit.sale_price);
                    frm.set_value('original_price', unit.sale_price);
                }
            });
        }
    },
    
    sale_price: function(frm) {
        calculate_totals(frm);
    },
    
    original_price: function(frm) {
        calculate_totals(frm);
    },
    
    price_includes_vat: function(frm) {
        calculate_totals(frm);
    }
});

function calculate_totals(frm) {
    // Calculate discount
    if (frm.doc.original_price && frm.doc.sale_price) {
        let discount = frm.doc.original_price - frm.doc.sale_price;
        let discount_pct = (discount / frm.doc.original_price) * 100;
        frm.set_value('discount_amount', discount);
        frm.set_value('discount_percentage', discount_pct);
    }
    
    // Calculate price per sqm
    if (frm.doc.sale_price && frm.doc.unit_area && frm.doc.unit_area > 0) {
        frm.set_value('price_per_sqm', frm.doc.sale_price / frm.doc.unit_area);
    }
    
    // Calculate VAT and net price
    if (frm.doc.price_includes_vat && frm.doc.sale_price) {
        frappe.db.get_single_value('Real Estate Settings', 'vat_rate').then(rate => {
            let vat_pct = (rate || 15) / 100;
            let vat = frm.doc.sale_price * vat_pct;
            frm.set_value('vat_amount', vat);
            frm.set_value('net_price', frm.doc.sale_price + vat);
        });
    } else {
        frm.set_value('vat_amount', 0);
        frm.set_value('net_price', frm.doc.sale_price || 0);
    }
}
