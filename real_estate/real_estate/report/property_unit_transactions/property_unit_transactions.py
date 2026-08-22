# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt, getdate, today


def execute(filters=None):
    if not filters:
        filters = {}
    
    columns = get_columns(filters)
    data = get_data(filters)
    report_summary = get_report_summary(data, filters)
    chart = get_chart(data, filters)
    
    return columns, data, None, chart, report_summary


def get_columns(filters):
    return [
        {"label": _("Unit"), "fieldname": "unit", "fieldtype": "Link", "options": "Property Unit", "width": 120},
        {"label": _("Date"), "fieldname": "date", "fieldtype": "Date", "width": 100},
        {"label": _("Transaction"), "fieldname": "transaction_type", "fieldtype": "Data", "width": 140},
        {"label": _("Reference"), "fieldname": "reference", "fieldtype": "Dynamic Link", "options": "ref_doctype", "width": 160},
        {"label": _("ref_doctype"), "fieldname": "ref_doctype", "fieldtype": "Data", "hidden": 1},
        {"label": _("Party"), "fieldname": "party", "fieldtype": "Data", "width": 150},
        {"label": _("Debit (In)"), "fieldname": "debit", "fieldtype": "Currency", "width": 120},
        {"label": _("Credit (Out)"), "fieldname": "credit", "fieldtype": "Currency", "width": 120},
        {"label": _("Due Date"), "fieldname": "due_date", "fieldtype": "Date", "width": 100},
        {"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 100},
        {"label": _("Notes"), "fieldname": "notes", "fieldtype": "Data", "width": 200}
    ]


def get_data(filters):
    # Get units to report on
    units = get_units_to_report(filters)
    
    if not units:
        return []
    
    all_transactions = []
    
    for unit_name in units:
        transactions = get_unit_transactions(unit_name)
        all_transactions.extend(transactions)
    
    # Sort by date
    all_transactions.sort(key=lambda x: (getdate(x.get("date") or "2000-01-01"), x.get("unit", "")))
    
    # Apply date filters
    from_date = filters.get("from_date")
    to_date = filters.get("to_date")
    
    if from_date:
        all_transactions = [t for t in all_transactions if getdate(t["date"]) >= getdate(from_date)]
    if to_date:
        all_transactions = [t for t in all_transactions if getdate(t["date"]) <= getdate(to_date)]
    
    return all_transactions


def get_units_to_report(filters):
    """Get list of units to include in report - Only units from Property Purchase"""
    units = []
    
    # Get all purchased units first
    purchased_units = []
    try:
        result = frappe.db.sql("""
            SELECT DISTINCT created_property_unit 
            FROM `tabProperty Purchase` 
            WHERE docstatus = 1 AND created_property_unit IS NOT NULL AND created_property_unit != ''
        """, as_list=True)
        purchased_units = [u[0] for u in result if u[0]]
    except Exception:
        pass
    
    # If specific units selected, filter to only purchased ones
    selected = filters.get("property_unit")
    if selected:
        if isinstance(selected, str):
            # Only include if it's a purchased unit
            if selected in purchased_units:
                units = [selected]
        elif isinstance(selected, list) and len(selected) > 0:
            # Filter to only purchased units
            units = [u for u in selected if u in purchased_units]
    else:
        # No filter - show all purchased units
        units = purchased_units
    
    return units


def get_unit_transactions(unit_name):
    """Get all transactions for a specific unit"""
    transactions = []
    
    # 1. Property Purchase (what we paid to buy the unit)
    try:
        purchases = frappe.db.sql("""
            SELECT name, purchase_date, seller_name, total_cost, purchase_type, status
            FROM `tabProperty Purchase`
            WHERE (created_property_unit = %(unit)s OR property_unit = %(unit)s)
            AND docstatus = 1
        """, {"unit": unit_name}, as_dict=True)
        
        for p in purchases:
            transactions.append({
                "unit": unit_name,
                "date": p.purchase_date,
                "transaction_type": _("Purchase ({})").format(p.purchase_type or "External"),
                "reference": p.name,
                "ref_doctype": "Property Purchase",
                "party": p.seller_name or "-",
                "debit": 0,
                "credit": flt(p.total_cost),
                "due_date": None,
                "status": p.status or "Completed",
                "notes": _("Unit purchase cost: {}").format(frappe.utils.fmt_money(flt(p.total_cost)))
            })
    except Exception:
        pass
    
    # 2. Unit Bookings (deposits received)
    try:
        bookings = frappe.db.sql("""
            SELECT name, booking_date, customer, customer_name, booking_amount, status
            FROM `tabUnit Booking`
            WHERE unit = %(unit)s AND docstatus = 1
        """, {"unit": unit_name}, as_dict=True)
        
        for b in bookings:
            transactions.append({
                "unit": unit_name,
                "date": b.booking_date,
                "transaction_type": _("Booking Deposit"),
                "reference": b.name,
                "ref_doctype": "Unit Booking",
                "party": b.customer_name or b.customer or "-",
                "debit": flt(b.booking_amount),
                "credit": 0,
                "due_date": None,
                "status": b.status or "Active",
                "notes": _("Booking deposit received")
            })
    except Exception:
        pass
    
    # 3. Sale Agreements (what customer owes us)
    sale_invoices = []
    try:
        agreements = frappe.db.sql("""
            SELECT name, agreement_date, buyer, buyer_name, sale_price, status, 
                   total_paid, total_outstanding, sales_invoice
            FROM `tabProperty Sale Agreement`
            WHERE property_unit = %(unit)s AND docstatus = 1
        """, {"unit": unit_name}, as_dict=True)
        
        for a in agreements:
            transactions.append({
                "unit": unit_name,
                "date": a.agreement_date,
                "transaction_type": _("Sale Agreement"),
                "reference": a.name,
                "ref_doctype": "Property Sale Agreement",
                "party": a.buyer_name or a.buyer or "-",
                "debit": flt(a.sale_price),
                "credit": 0,
                "due_date": None,
                "status": a.status or "Active",
                "notes": _("Sale: {}, Paid: {}, Outstanding: {}").format(
                    frappe.utils.fmt_money(flt(a.sale_price)),
                    frappe.utils.fmt_money(flt(a.total_paid)),
                    frappe.utils.fmt_money(flt(a.total_outstanding))
                )
            })
            if a.sales_invoice:
                sale_invoices.append(a.sales_invoice)
    except Exception:
        pass
    
    # 4. Sales Invoices linked to this unit
    if sale_invoices:
        for inv_name in sale_invoices:
            try:
                inv = frappe.db.get_value("Sales Invoice", inv_name,
                    ["name", "posting_date", "customer", "customer_name", "grand_total", 
                     "outstanding_amount", "status", "due_date"], as_dict=True)
                
                if inv:
                    transactions.append({
                        "unit": unit_name,
                        "date": inv.posting_date,
                        "transaction_type": _("Sales Invoice"),
                        "reference": inv.name,
                        "ref_doctype": "Sales Invoice",
                        "party": inv.customer_name or inv.customer or "-",
                        "debit": flt(inv.grand_total),
                        "credit": 0,
                        "due_date": inv.due_date,
                        "status": inv.status or "Unpaid",
                        "notes": _("Outstanding: {}").format(frappe.utils.fmt_money(flt(inv.outstanding_amount)))
                    })
                    
                    # Get payment schedule for this invoice
                    try:
                        schedules = frappe.db.sql("""
                            SELECT due_date, invoice_portion, payment_amount, outstanding
                            FROM `tabPayment Schedule`
                            WHERE parent = %(parent)s
                            ORDER BY due_date
                        """, {"parent": inv.name}, as_dict=True)
                        
                        for s in schedules:
                            is_due = getdate(s.due_date) <= getdate(today()) if s.due_date else False
                            is_paid = flt(s.outstanding) == 0
                            transactions.append({
                                "unit": unit_name,
                                "date": s.due_date,
                                "transaction_type": _("Installment Due"),
                                "reference": inv.name,
                                "ref_doctype": "Sales Invoice",
                                "party": inv.customer_name or inv.customer or "-",
                                "debit": flt(s.payment_amount),
                                "credit": 0,
                                "due_date": s.due_date,
                                "status": "Paid" if is_paid else ("Overdue" if is_due else "Upcoming"),
                                "notes": _("Portion: {}%, Outstanding: {}").format(
                                    flt(s.invoice_portion), frappe.utils.fmt_money(flt(s.outstanding))
                                )
                            })
                    except Exception:
                        pass
            except Exception:
                pass
    
    # 5. Payment Entries received (actual collections)
    if sale_invoices:
        for inv_name in sale_invoices:
            try:
                payments = frappe.db.sql("""
                    SELECT pe.name, pe.posting_date, pe.paid_amount, pe.party, 
                           pe.mode_of_payment, per.allocated_amount
                    FROM `tabPayment Entry` pe
                    INNER JOIN `tabPayment Entry Reference` per ON per.parent = pe.name
                    WHERE per.reference_name = %(invoice)s
                    AND pe.docstatus = 1 AND pe.payment_type = 'Receive'
                """, {"invoice": inv_name}, as_dict=True)
                
                for pay in payments:
                    transactions.append({
                        "unit": unit_name,
                        "date": pay.posting_date,
                        "transaction_type": _("Payment Received"),
                        "reference": pay.name,
                        "ref_doctype": "Payment Entry",
                        "party": pay.party or "-",
                        "debit": flt(pay.allocated_amount or pay.paid_amount),
                        "credit": 0,
                        "due_date": None,
                        "status": "Collected",
                        "notes": pay.mode_of_payment or _("Payment collected")
                    })
            except Exception:
                pass
    
    return transactions


def get_report_summary(data, filters):
    empty_summary = [
        {"value": 0, "label": _("Purchase Cost"), "datatype": "Currency", "indicator": "red"},
        {"value": 0, "label": _("Sale Value"), "datatype": "Currency", "indicator": "blue"},
        {"value": 0, "label": _("Expected Profit"), "datatype": "Currency", "indicator": "gray"},
        {"value": 0, "label": _("Collected (لنا)"), "datatype": "Currency", "indicator": "green"},
        {"value": 0, "label": _("Outstanding (لنا)"), "datatype": "Currency", "indicator": "orange"},
        {"value": len(data), "label": _("Transactions"), "datatype": "Int", "indicator": "blue"}
    ]
    
    if not data:
        return empty_summary
    
    # Calculate totals
    purchase_cost = sum(flt(d["credit"]) for d in data if "Purchase" in d.get("transaction_type", ""))
    sale_value = sum(flt(d["debit"]) for d in data if d.get("transaction_type") == _("Sale Agreement"))
    
    # Collected from customers
    collected = sum(flt(d["debit"]) for d in data if d.get("transaction_type") == _("Payment Received"))
    collected += sum(flt(d["debit"]) for d in data if d.get("transaction_type") == _("Booking Deposit"))
    
    # Expected profit
    expected_profit = sale_value - purchase_cost
    
    # Outstanding
    outstanding = sale_value - collected
    
    return [
        {"value": purchase_cost, "label": _("Purchase Cost"), "datatype": "Currency", "indicator": "red"},
        {"value": sale_value, "label": _("Sale Value"), "datatype": "Currency", "indicator": "blue"},
        {"value": expected_profit, "label": _("Expected Profit"), "datatype": "Currency", 
         "indicator": "green" if expected_profit > 0 else "red"},
        {"value": collected, "label": _("Collected (لنا)"), "datatype": "Currency", "indicator": "green"},
        {"value": outstanding, "label": _("Outstanding (لنا)"), "datatype": "Currency", 
         "indicator": "orange" if outstanding > 0 else "green"},
        {"value": len(data), "label": _("Transactions"), "datatype": "Int", "indicator": "blue"}
    ]


def get_chart(data, filters):
    if not data:
        return None
    
    purchase_cost = sum(flt(d["credit"]) for d in data if "Purchase" in d.get("transaction_type", ""))
    sale_value = sum(flt(d["debit"]) for d in data if d.get("transaction_type") == _("Sale Agreement"))
    collected = sum(flt(d["debit"]) for d in data if d.get("transaction_type") in [_("Payment Received"), _("Booking Deposit")])
    outstanding = sale_value - collected
    
    return {
        "data": {
            "labels": [_("Purchase Cost"), _("Sale Value"), _("Collected"), _("Outstanding")],
            "datasets": [{"name": _("Amount"), "values": [purchase_cost, sale_value, collected, outstanding]}]
        },
        "type": "bar",
        "colors": ["#e74c3c", "#3498db", "#27ae60", "#f39c12"]
    }


@frappe.whitelist()
def get_unit_details(property_unit):
    """Get comprehensive unit details"""
    if not property_unit:
        return {}
    
    try:
        if not frappe.db.exists("Property Unit", property_unit):
            return {}
        
        unit = frappe.get_doc("Property Unit", property_unit)
        
        # Get purchase info
        purchase = frappe.db.get_value("Property Purchase",
            {"created_property_unit": property_unit, "docstatus": 1},
            ["name", "purchase_date", "total_cost", "seller_name"],
            as_dict=True) or {}
        
        # Get sale agreement info
        sale = frappe.db.get_value("Property Sale Agreement",
            {"property_unit": property_unit, "docstatus": 1},
            ["name", "agreement_date", "buyer_name", "sale_price", "total_paid", "total_outstanding", "status"],
            as_dict=True) or {}
        
        # Calculate
        purchase_cost = flt(purchase.get("total_cost", 0))
        sale_price = flt(sale.get("sale_price", 0)) or flt(unit.sale_price)
        collected = flt(sale.get("total_paid", 0))
        outstanding = flt(sale.get("total_outstanding", 0))
        expected_profit = sale_price - purchase_cost if purchase_cost > 0 else 0
        actual_profit = collected - purchase_cost if purchase_cost > 0 else collected
        
        return {
            "unit_name": unit.unit_name or unit.name,
            "status": unit.status,
            "project": unit.project,
            "unit_type": unit.unit_type,
            "area": flt(unit.square_footage or unit.built_up_area or 0),
            "purchase_cost": purchase_cost,
            "seller": purchase.get("seller_name"),
            "sale_price": sale_price,
            "buyer": sale.get("buyer_name"),
            "collected": collected,
            "outstanding": outstanding,
            "expected_profit": expected_profit,
            "actual_profit": actual_profit,
            "profit_percent": (expected_profit / purchase_cost * 100) if purchase_cost > 0 else 0,
            "has_purchase": bool(purchase),
            "has_sale": bool(sale),
            "sale_status": sale.get("status")
        }
    except Exception:
        return {}


@frappe.whitelist()
def get_default_unit():
    """Get the latest unit from Property Purchase"""
    try:
        latest = frappe.db.sql("""
            SELECT created_property_unit 
            FROM `tabProperty Purchase` 
            WHERE docstatus = 1 AND created_property_unit IS NOT NULL AND created_property_unit != ''
            ORDER BY creation DESC
            LIMIT 1
        """, as_list=True)
        
        if latest and latest[0]:
            return latest[0][0]
    except Exception:
        pass
    return None


@frappe.whitelist()
def get_purchased_units(txt=None):
    """Get list of units from Property Purchase for filter dropdown"""
    try:
        filters = {"docstatus": 1}
        if txt:
            units = frappe.db.sql("""
                SELECT DISTINCT pp.created_property_unit as value, 
                       CONCAT(pp.created_property_unit, ' - ', IFNULL(pu.unit_name, '')) as description
                FROM `tabProperty Purchase` pp
                LEFT JOIN `tabProperty Unit` pu ON pu.name = pp.created_property_unit
                WHERE pp.docstatus = 1 
                AND pp.created_property_unit IS NOT NULL 
                AND pp.created_property_unit != ''
                AND pp.created_property_unit LIKE %(txt)s
                ORDER BY pp.created_property_unit
            """, {"txt": f"%{txt}%"}, as_dict=True)
        else:
            units = frappe.db.sql("""
                SELECT DISTINCT pp.created_property_unit as value,
                       CONCAT(pp.created_property_unit, ' - ', IFNULL(pu.unit_name, '')) as description
                FROM `tabProperty Purchase` pp
                LEFT JOIN `tabProperty Unit` pu ON pu.name = pp.created_property_unit
                WHERE pp.docstatus = 1 
                AND pp.created_property_unit IS NOT NULL 
                AND pp.created_property_unit != ''
                ORDER BY pp.created_property_unit
            """, as_dict=True)
        return units
    except Exception:
        return []
