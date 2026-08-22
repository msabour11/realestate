# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate, date_diff, add_days, get_first_day, get_last_day


def execute(filters=None):
    filters = frappe._dict(filters or {})
    columns = get_columns(filters)
    data = get_data(filters)
    chart = get_chart_data(data, filters)
    report_summary = get_report_summary(data, filters)
    
    return columns, data, None, chart, report_summary


def get_columns(filters):
    columns = [
        {
            "fieldname": "sale_agreement",
            "label": _("Agreement"),
            "fieldtype": "Link",
            "options": "Property Sale Agreement",
            "width": 130
        },
        {
            "fieldname": "sales_invoice",
            "label": _("Invoice"),
            "fieldtype": "Link",
            "options": "Sales Invoice",
            "width": 120
        },
        {
            "fieldname": "buyer_name",
            "label": _("Buyer"),
            "fieldtype": "Data",
            "width": 150
        },
        {
            "fieldname": "project",
            "label": _("Project"),
            "fieldtype": "Link",
            "options": "Project",
            "width": 140
        },
        {
            "fieldname": "unit",
            "label": _("Unit"),
            "fieldtype": "Link",
            "options": "Property Unit",
            "width": 100
        },
        {
            "fieldname": "invoice_total",
            "label": _("Invoice Total"),
            "fieldtype": "Currency",
            "width": 120
        },
        {
            "fieldname": "total_paid",
            "label": _("Paid"),
            "fieldtype": "Currency",
            "width": 110
        },
        {
            "fieldname": "outstanding",
            "label": _("Outstanding"),
            "fieldtype": "Currency",
            "width": 110
        },
        {
            "fieldname": "collection_pct",
            "label": _("Collection %"),
            "fieldtype": "Percent",
            "width": 100
        },
        {
            "fieldname": "overdue_amount",
            "label": _("Overdue"),
            "fieldtype": "Currency",
            "width": 110
        },
        {
            "fieldname": "days_overdue",
            "label": _("Days Late"),
            "fieldtype": "Int",
            "width": 80
        },
        {
            "fieldname": "next_due_date",
            "label": _("Next Due"),
            "fieldtype": "Date",
            "width": 100
        },
        {
            "fieldname": "next_due_amount",
            "label": _("Next Amount"),
            "fieldtype": "Currency",
            "width": 110
        },
        {
            "fieldname": "payment_status",
            "label": _("Payment Status"),
            "fieldtype": "Data",
            "width": 120
        }
    ]
    return columns


def get_data(filters):
    conditions = get_conditions(filters)
    today = getdate(nowdate())
    
    # Get all agreements with their invoices
    data = frappe.db.sql("""
        SELECT 
            psa.name as sale_agreement,
            psa.buyer,
            psa.buyer_name,
            psa.project,
            psa.property_unit as unit,
            psa.sale_price,
            psa.status as agreement_status,
            psa.sales_invoice,
            psa.agreement_date,
            psa.sales_person
        FROM `tabProperty Sale Agreement` psa
        WHERE psa.docstatus = 1 {conditions}
        ORDER BY psa.agreement_date DESC
    """.format(conditions=conditions), filters, as_dict=True)
    
    for row in data:
        # Initialize values
        row['invoice_total'] = 0
        row['total_paid'] = 0
        row['outstanding'] = 0
        row['overdue_amount'] = 0
        row['next_due_date'] = None
        row['next_due_amount'] = 0
        row['days_overdue'] = 0
        row['collection_pct'] = 0
        row['payment_status'] = 'No Invoice'
        
        if row.get('sales_invoice'):
            # Get invoice details
            invoice_data = frappe.db.sql("""
                SELECT 
                    si.name,
                    si.grand_total,
                    si.outstanding_amount,
                    si.status as invoice_status,
                    si.due_date as invoice_due_date
                FROM `tabSales Invoice` si
                WHERE si.name = %s AND si.docstatus = 1
            """, row['sales_invoice'], as_dict=True)
            
            if invoice_data:
                inv = invoice_data[0]
                row['invoice_total'] = flt(inv.grand_total)
                row['outstanding'] = flt(inv.outstanding_amount)
                row['total_paid'] = flt(inv.grand_total) - flt(inv.outstanding_amount)
                
                # Calculate collection percentage
                if row['invoice_total'] > 0:
                    row['collection_pct'] = (row['total_paid'] / row['invoice_total']) * 100
                
                # Determine payment status
                if row['outstanding'] == 0:
                    row['payment_status'] = 'Fully Paid'
                elif row['total_paid'] > 0:
                    row['payment_status'] = 'Partially Paid'
                else:
                    row['payment_status'] = 'Unpaid'
                
                # Get payment schedule from invoice (Payment Terms)
                schedule = frappe.db.sql("""
                    SELECT 
                        ps.due_date,
                        ps.payment_amount,
                        ps.outstanding,
                        ps.paid_amount,
                        ps.payment_term
                    FROM `tabPayment Schedule` ps
                    WHERE ps.parent = %s
                    ORDER BY ps.due_date
                """, row['sales_invoice'], as_dict=True)
                
                max_days_overdue = 0
                overdue_total = 0
                
                for payment in schedule:
                    outstanding_amt = flt(payment.outstanding)
                    if outstanding_amt > 0:
                        due_date = getdate(payment.due_date)
                        if due_date < today:
                            # This installment is overdue
                            overdue_total += outstanding_amt
                            days = date_diff(today, due_date)
                            if days > max_days_overdue:
                                max_days_overdue = days
                        elif not row['next_due_date']:
                            # First upcoming due date
                            row['next_due_date'] = payment.due_date
                            row['next_due_amount'] = outstanding_amt
                
                row['overdue_amount'] = overdue_total
                row['days_overdue'] = max_days_overdue
                
                # Update payment status if overdue
                if overdue_total > 0:
                    row['payment_status'] = 'Overdue'
    
    # Apply show_overdue_only filter after data processing
    if filters.get("show_overdue_only"):
        data = [row for row in data if row['overdue_amount'] > 0]
    
    return data


def get_conditions(filters):
    conditions = ""
    
    if filters.get("company"):
        conditions += " AND psa.company = %(company)s"
    
    if filters.get("project"):
        conditions += " AND psa.project = %(project)s"
    
    if filters.get("buyer"):
        conditions += " AND psa.buyer = %(buyer)s"
    
    if filters.get("sales_person"):
        conditions += " AND psa.sales_person = %(sales_person)s"
    
    if filters.get("status"):
        conditions += " AND psa.status = %(status)s"
    
    if filters.get("from_date"):
        conditions += " AND psa.agreement_date >= %(from_date)s"
    
    if filters.get("to_date"):
        conditions += " AND psa.agreement_date <= %(to_date)s"
    
    return conditions


def get_chart_data(data, filters):
    if not data:
        return None
    
    chart_type = filters.get("chart_type", "collection_by_project")
    
    if chart_type == "collection_by_project":
        return get_collection_by_project_chart(data)
    elif chart_type == "payment_status":
        return get_payment_status_chart(data)
    elif chart_type == "collection_trend":
        return get_collection_donut_chart(data)
    else:
        return get_collection_by_project_chart(data)


def get_collection_by_project_chart(data):
    """Bar chart showing collection by project"""
    project_data = {}
    for row in data:
        project = row['project'] or 'Unknown'
        if project not in project_data:
            project_data[project] = {'collected': 0, 'outstanding': 0, 'overdue': 0}
        project_data[project]['collected'] += flt(row['total_paid'])
        project_data[project]['outstanding'] += flt(row['outstanding']) - flt(row['overdue_amount'])
        project_data[project]['overdue'] += flt(row['overdue_amount'])
    
    labels = list(project_data.keys())
    
    return {
        "data": {
            "labels": labels,
            "datasets": [
                {"name": _("Collected"), "values": [project_data[p]['collected'] for p in labels]},
                {"name": _("Due (Not Overdue)"), "values": [project_data[p]['outstanding'] for p in labels]},
                {"name": _("Overdue"), "values": [project_data[p]['overdue'] for p in labels]}
            ]
        },
        "type": "bar",
        "colors": ["#27ae60", "#3498db", "#e74c3c"],
        "barOptions": {"stacked": True},
        "height": 300
    }


def get_payment_status_chart(data):
    """Pie chart showing payment status distribution"""
    status_count = {
        'Fully Paid': 0,
        'Partially Paid': 0,
        'Unpaid': 0,
        'Overdue': 0,
        'No Invoice': 0
    }
    
    for row in data:
        status = row.get('payment_status', 'No Invoice')
        if status in status_count:
            status_count[status] += 1
    
    labels = [k for k, v in status_count.items() if v > 0]
    values = [status_count[k] for k in labels]
    
    return {
        "data": {
            "labels": labels,
            "datasets": [{"values": values}]
        },
        "type": "donut",
        "colors": ["#27ae60", "#f39c12", "#95a5a6", "#e74c3c", "#bdc3c7"],
        "height": 300
    }


def get_collection_donut_chart(data):
    """Donut chart showing total collection vs outstanding"""
    total_collected = sum(flt(row['total_paid']) for row in data)
    total_outstanding = sum(flt(row['outstanding']) for row in data)
    
    return {
        "data": {
            "labels": [_("Collected"), _("Outstanding")],
            "datasets": [{"values": [total_collected, total_outstanding]}]
        },
        "type": "donut",
        "colors": ["#27ae60", "#e74c3c"],
        "height": 300
    }


def get_report_summary(data, filters):
    """Return comprehensive summary cards"""
    if not data:
        return []
    
    # Calculate totals
    total_agreements = len(data)
    total_with_invoice = len([r for r in data if r.get('sales_invoice')])
    total_invoice_value = sum(flt(row['invoice_total']) for row in data)
    total_collected = sum(flt(row['total_paid']) for row in data)
    total_outstanding = sum(flt(row['outstanding']) for row in data)
    total_overdue = sum(flt(row['overdue_amount']) for row in data)
    
    # Count by status
    fully_paid = len([r for r in data if r['payment_status'] == 'Fully Paid'])
    partially_paid = len([r for r in data if r['payment_status'] == 'Partially Paid'])
    overdue_count = len([r for r in data if r['payment_status'] == 'Overdue'])
    unpaid = len([r for r in data if r['payment_status'] == 'Unpaid'])
    
    # Calculate percentages
    collection_rate = (total_collected / total_invoice_value * 100) if total_invoice_value else 0
    overdue_rate = (total_overdue / total_invoice_value * 100) if total_invoice_value else 0
    
    # Average days overdue
    overdue_records = [r for r in data if r['days_overdue'] > 0]
    avg_days_overdue = sum(r['days_overdue'] for r in overdue_records) / len(overdue_records) if overdue_records else 0
    
    # Due this month
    today = getdate(nowdate())
    month_start = get_first_day(today)
    month_end = get_last_day(today)
    due_this_month = sum(
        flt(row['next_due_amount']) for row in data 
        if row.get('next_due_date') and month_start <= getdate(row['next_due_date']) <= month_end
    )
    
    return [
        {
            "value": total_agreements,
            "label": _("Total Agreements"),
            "datatype": "Int",
            "indicator": "Gray"
        },
        {
            "value": total_with_invoice,
            "label": _("With Invoice"),
            "datatype": "Int",
            "indicator": "Blue"
        },
        {
            "value": total_invoice_value,
            "label": _("Total Invoice Value"),
            "datatype": "Currency",
            "indicator": "Purple"
        },
        {
            "value": total_collected,
            "label": _("Total Collected"),
            "datatype": "Currency",
            "indicator": "Green"
        },
        {
            "value": total_outstanding,
            "label": _("Total Outstanding"),
            "datatype": "Currency",
            "indicator": "Orange"
        },
        {
            "value": total_overdue,
            "label": _("Total Overdue"),
            "datatype": "Currency",
            "indicator": "Red"
        },
        {
            "value": flt(collection_rate, 1),
            "label": _("Collection Rate"),
            "datatype": "Percent",
            "indicator": "Green" if collection_rate >= 70 else ("Orange" if collection_rate >= 40 else "Red")
        },
        {
            "value": flt(overdue_rate, 1),
            "label": _("Overdue Rate"),
            "datatype": "Percent",
            "indicator": "Red" if overdue_rate > 20 else ("Orange" if overdue_rate > 10 else "Green")
        },
        {
            "value": fully_paid,
            "label": _("Fully Paid"),
            "datatype": "Int",
            "indicator": "Green"
        },
        {
            "value": overdue_count,
            "label": _("Overdue Accounts"),
            "datatype": "Int",
            "indicator": "Red"
        },
        {
            "value": int(avg_days_overdue),
            "label": _("Avg Days Overdue"),
            "datatype": "Int",
            "indicator": "Red" if avg_days_overdue > 30 else ("Orange" if avg_days_overdue > 14 else "Gray")
        },
        {
            "value": due_this_month,
            "label": _("Due This Month"),
            "datatype": "Currency",
            "indicator": "Blue"
        }
    ]
