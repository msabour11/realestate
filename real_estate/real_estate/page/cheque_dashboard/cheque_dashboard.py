# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import nowdate, getdate, add_days, flt


@frappe.whitelist()
def get_cheque_stats():
    """Get cheque statistics for dashboard"""
    today = nowdate()
    
    # Total cheques by status
    status_stats = frappe.db.sql("""
        SELECT status, COUNT(*) as count, SUM(amount) as total_amount
        FROM `tabCheque`
        WHERE docstatus = 1
        GROUP BY status
    """, as_dict=True)
    
    stats = {
        "under_collection": {"count": 0, "amount": 0},
        "collected": {"count": 0, "amount": 0},
        "bounced": {"count": 0, "amount": 0},
        "returned": {"count": 0, "amount": 0}
    }
    
    for s in status_stats:
        key = s.status.lower().replace(" ", "_")
        if key in stats:
            stats[key] = {"count": s.count, "amount": flt(s.total_amount)}
    
    # Cheques due today
    due_today = frappe.db.sql("""
        SELECT COUNT(*) as count, IFNULL(SUM(amount), 0) as amount
        FROM `tabCheque`
        WHERE docstatus = 1 AND status = 'Under Collection' AND due_date = %s
    """, today, as_dict=True)[0]
    
    # Cheques due this week
    week_end = add_days(today, 7)
    due_this_week = frappe.db.sql("""
        SELECT COUNT(*) as count, IFNULL(SUM(amount), 0) as amount
        FROM `tabCheque`
        WHERE docstatus = 1 AND status = 'Under Collection' 
        AND due_date BETWEEN %s AND %s
    """, (today, week_end), as_dict=True)[0]
    
    # Overdue cheques
    overdue = frappe.db.sql("""
        SELECT COUNT(*) as count, IFNULL(SUM(amount), 0) as amount
        FROM `tabCheque`
        WHERE docstatus = 1 AND status = 'Under Collection' AND due_date < %s
    """, today, as_dict=True)[0]
    
    # Cheques by type
    by_type = frappe.db.sql("""
        SELECT cheque_type, COUNT(*) as count, SUM(amount) as amount
        FROM `tabCheque`
        WHERE docstatus = 1 AND status = 'Under Collection'
        GROUP BY cheque_type
    """, as_dict=True)
    
    receivable = {"count": 0, "amount": 0}
    payable = {"count": 0, "amount": 0}
    for t in by_type:
        if t.cheque_type == "Receivable":
            receivable = {"count": t.count, "amount": flt(t.amount)}
        else:
            payable = {"count": t.count, "amount": flt(t.amount)}
    
    return {
        "status": stats,
        "due_today": due_today,
        "due_this_week": due_this_week,
        "overdue": overdue,
        "receivable": receivable,
        "payable": payable,
        "total_under_collection": stats["under_collection"]["amount"]
    }


@frappe.whitelist()
def get_upcoming_cheques(days=30):
    """Get cheques due in next N days"""
    today = nowdate()
    end_date = add_days(today, int(days))
    
    cheques = frappe.db.sql("""
        SELECT name, cheque_number, bank_name, party, party_name, amount, 
               due_date, cheque_type, property_unit, status,
               DATEDIFF(due_date, %s) as days_until_due
        FROM `tabCheque`
        WHERE docstatus = 1 AND status = 'Under Collection'
        AND due_date BETWEEN %s AND %s
        ORDER BY due_date ASC
    """, (today, today, end_date), as_dict=True)
    
    return cheques


@frappe.whitelist()
def get_overdue_cheques():
    """Get overdue cheques"""
    today = nowdate()
    
    cheques = frappe.db.sql("""
        SELECT name, cheque_number, bank_name, party, party_name, amount, 
               due_date, cheque_type, property_unit, status,
               DATEDIFF(%s, due_date) as days_overdue
        FROM `tabCheque`
        WHERE docstatus = 1 AND status = 'Under Collection'
        AND due_date < %s
        ORDER BY due_date ASC
    """, (today, today), as_dict=True)
    
    return cheques


@frappe.whitelist()
def get_recent_collections(limit=10):
    """Get recently collected cheques"""
    cheques = frappe.db.sql("""
        SELECT name, cheque_number, bank_name, party, party_name, amount, 
               collection_date, cheque_type, property_unit, collected_in_account
        FROM `tabCheque`
        WHERE docstatus = 1 AND status = 'Collected'
        ORDER BY collection_date DESC
        LIMIT %s
    """, int(limit), as_dict=True)
    
    return cheques


@frappe.whitelist()
def get_cheque_trend(months=6):
    """Get cheque collection trend for last N months"""
    trend = frappe.db.sql("""
        SELECT 
            DATE_FORMAT(collection_date, '%%Y-%%m') as month,
            COUNT(*) as count,
            SUM(amount) as amount
        FROM `tabCheque`
        WHERE docstatus = 1 AND status = 'Collected'
        AND collection_date >= DATE_SUB(CURDATE(), INTERVAL %s MONTH)
        GROUP BY DATE_FORMAT(collection_date, '%%Y-%%m')
        ORDER BY month ASC
    """, int(months), as_dict=True)
    
    return trend


@frappe.whitelist()
def get_bounced_stats():
    """Get bounced cheque statistics"""
    bounced = frappe.db.sql("""
        SELECT 
            party, party_name, COUNT(*) as bounce_count, SUM(amount) as total_amount
        FROM `tabCheque`
        WHERE docstatus = 1 AND status = 'Bounced'
        GROUP BY party, party_name
        ORDER BY bounce_count DESC
        LIMIT 10
    """, as_dict=True)
    
    return bounced
