# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate, formatdate


def execute(filters=None):
    filters = frappe._dict(filters or {})
    columns = get_columns(filters)
    data = get_data(filters)
    chart = get_chart_data(data, filters)
    summary = get_summary(data, filters)
    report_summary = get_report_summary(data, filters)
    
    return columns, data, None, chart, report_summary


def get_columns(filters):
    """Return columns based on view type"""
    columns = [
        {
            "fieldname": "project",
            "label": _("Project"),
            "fieldtype": "Link",
            "options": "Project",
            "width": 200
        },
        {
            "fieldname": "project_type",
            "label": _("Type"),
            "fieldtype": "Data",
            "width": 100
        },
        {
            "fieldname": "total_units",
            "label": _("Total Units"),
            "fieldtype": "Int",
            "width": 90
        },
        {
            "fieldname": "sold_units",
            "label": _("Sold"),
            "fieldtype": "Int",
            "width": 70
        },
        {
            "fieldname": "available_units",
            "label": _("Available"),
            "fieldtype": "Int",
            "width": 80
        },
        {
            "fieldname": "reserved_units",
            "label": _("Reserved"),
            "fieldtype": "Int",
            "width": 80
        },
        {
            "fieldname": "sold_percentage",
            "label": _("Sold %"),
            "fieldtype": "Percent",
            "width": 80
        },
        {
            "fieldname": "total_sales_value",
            "label": _("Sales Value"),
            "fieldtype": "Currency",
            "width": 130
        },
        {
            "fieldname": "total_collected",
            "label": _("Collected"),
            "fieldtype": "Currency",
            "width": 130
        },
        {
            "fieldname": "total_outstanding",
            "label": _("Outstanding"),
            "fieldtype": "Currency",
            "width": 130
        },
        {
            "fieldname": "collection_percentage",
            "label": _("Collection %"),
            "fieldtype": "Percent",
            "width": 100
        },
        {
            "fieldname": "avg_price_per_unit",
            "label": _("Avg Price/Unit"),
            "fieldtype": "Currency",
            "width": 120
        },
        {
            "fieldname": "construction_progress",
            "label": _("Progress %"),
            "fieldtype": "Percent",
            "width": 90
        }
    ]
    
    return columns


def get_data(filters):
    conditions = get_conditions(filters)
    
    # Get project-level data (only real estate projects)
    data = frappe.db.sql("""
        SELECT 
            p.name as project,
            p.project_name,
            p.re_project_type as project_type,
            p.construction_progress,
            p.status as project_status,
            p.company,
            COUNT(DISTINCT u.name) as total_units,
            SUM(CASE WHEN u.status IN ('Sold', 'Sold (Pending Handover)') THEN 1 ELSE 0 END) as sold_units,
            SUM(CASE WHEN u.status IN ('Available', 'For Sale') THEN 1 ELSE 0 END) as available_units,
            SUM(CASE WHEN u.status = 'Reserved' THEN 1 ELSE 0 END) as reserved_units,
            SUM(CASE WHEN u.status = 'Rented' THEN 1 ELSE 0 END) as rented_units,
            COALESCE(SUM(CASE WHEN psa.docstatus = 1 THEN psa.sale_price ELSE 0 END), 0) as total_sales_value,
            COALESCE(SUM(u.sale_price), 0) as total_inventory_value
        FROM `tabProject` p
        LEFT JOIN `tabProperty Unit` u ON u.project = p.name
        LEFT JOIN `tabProperty Sale Agreement` psa ON psa.property_unit = u.name AND psa.docstatus = 1
        WHERE p.is_real_estate_project = 1 {conditions}
        GROUP BY p.name
        ORDER BY p.project_name
    """.format(conditions=conditions), filters, as_dict=True)
    
    # Calculate collected amount and other metrics for each project
    for row in data:
        collected_data = get_collected_amount(row['project'], filters)
        row['total_collected'] = collected_data['collected']
        row['total_outstanding'] = flt(row['total_sales_value']) - flt(row['total_collected'])
        
        # Percentages
        if row['total_units']:
            row['sold_percentage'] = (flt(row['sold_units']) / row['total_units']) * 100
        else:
            row['sold_percentage'] = 0
            
        if row['total_sales_value']:
            row['collection_percentage'] = (flt(row['total_collected']) / row['total_sales_value']) * 100
        else:
            row['collection_percentage'] = 0
        
        # Average price per unit
        if row['sold_units']:
            row['avg_price_per_unit'] = flt(row['total_sales_value']) / row['sold_units']
        else:
            row['avg_price_per_unit'] = 0
        
        # Get overdue amount
        row['overdue_amount'] = collected_data.get('overdue', 0)
    
    return data


def get_collected_amount(project, filters):
    """
    Calculate collected amount from Sales Invoices with detailed breakdown
    """
    result = {"collected": 0, "overdue": 0}
    
    # Get from Sales Invoice
    invoice_data = frappe.db.sql("""
        SELECT 
            COALESCE(SUM(si.grand_total - si.outstanding_amount), 0) as collected,
            COALESCE(SUM(CASE WHEN si.due_date < CURDATE() AND si.outstanding_amount > 0 
                         THEN si.outstanding_amount ELSE 0 END), 0) as overdue
        FROM `tabSales Invoice` si
        WHERE si.docstatus = 1
        AND (si.real_estate_project = %(project)s OR si.project = %(project)s)
    """, {"project": project}, as_dict=True)
    
    if invoice_data:
        result['collected'] = flt(invoice_data[0].collected)
        result['overdue'] = flt(invoice_data[0].overdue)
    
    # If no invoice data, check Payment Entries
    if result['collected'] == 0:
        pe_data = frappe.db.sql("""
            SELECT COALESCE(SUM(pe.paid_amount), 0) as collected
            FROM `tabPayment Entry` pe
            INNER JOIN `tabProperty Sale Agreement` psa ON pe.property_sale_agreement = psa.name
            WHERE pe.docstatus = 1
            AND pe.payment_type = 'Receive'
            AND psa.project = %(project)s
        """, {"project": project}, as_dict=True)
        
        if pe_data:
            result['collected'] = flt(pe_data[0].collected)
    
    return result


def get_conditions(filters):
    conditions = ""
    
    if filters.get("project"):
        conditions += " AND p.name = %(project)s"
    
    if filters.get("company"):
        conditions += " AND p.company = %(company)s"
    
    if filters.get("project_type"):
        conditions += " AND p.re_project_type = %(project_type)s"
    
    if filters.get("project_status"):
        conditions += " AND p.status = %(project_status)s"
    
    if filters.get("from_date"):
        conditions += " AND psa.agreement_date >= %(from_date)s"
    
    if filters.get("to_date"):
        conditions += " AND psa.agreement_date <= %(to_date)s"
    
    return conditions


def get_chart_data(data, filters):
    """Return multiple chart configurations based on chart_type filter"""
    if not data:
        return None
    
    chart_type = filters.get("chart_type", "units_status")
    
    if chart_type == "units_status":
        return get_units_status_chart(data)
    elif chart_type == "financial":
        return get_financial_chart(data)
    elif chart_type == "collection":
        return get_collection_chart(data)
    elif chart_type == "progress":
        return get_progress_chart(data)
    else:
        return get_units_status_chart(data)


def get_units_status_chart(data):
    """Units status distribution chart"""
    labels = [row.get('project_name') or row['project'] for row in data]
    
    return {
        "data": {
            "labels": labels,
            "datasets": [
                {"name": _("Sold"), "values": [row['sold_units'] or 0 for row in data]},
                {"name": _("Available"), "values": [row['available_units'] or 0 for row in data]},
                {"name": _("Reserved"), "values": [row['reserved_units'] or 0 for row in data]}
            ]
        },
        "type": "bar",
        "colors": ["#2ecc71", "#3498db", "#f39c12"],
        "barOptions": {"stacked": True},
        "height": 300
    }


def get_financial_chart(data):
    """Financial comparison chart"""
    labels = [row.get('project_name') or row['project'] for row in data]
    
    return {
        "data": {
            "labels": labels,
            "datasets": [
                {"name": _("Sales Value"), "values": [flt(row['total_sales_value']) for row in data]},
                {"name": _("Collected"), "values": [flt(row['total_collected']) for row in data]},
                {"name": _("Outstanding"), "values": [flt(row['total_outstanding']) for row in data]}
            ]
        },
        "type": "bar",
        "colors": ["#9b59b6", "#27ae60", "#e74c3c"],
        "height": 300
    }


def get_collection_chart(data):
    """Collection percentage pie chart"""
    total_collected = sum(flt(row['total_collected']) for row in data)
    total_outstanding = sum(flt(row['total_outstanding']) for row in data)
    
    return {
        "data": {
            "labels": [_("Collected"), _("Outstanding")],
            "datasets": [{"values": [total_collected, total_outstanding]}]
        },
        "type": "donut",
        "colors": ["#27ae60", "#e74c3c"],
        "height": 300
    }


def get_progress_chart(data):
    """Construction progress chart"""
    labels = [row.get('project_name') or row['project'] for row in data]
    
    return {
        "data": {
            "labels": labels,
            "datasets": [
                {"name": _("Construction Progress"), "values": [flt(row.get('construction_progress', 0)) for row in data]},
                {"name": _("Sales Progress"), "values": [flt(row.get('sold_percentage', 0)) for row in data]}
            ]
        },
        "type": "bar",
        "colors": ["#3498db", "#2ecc71"],
        "height": 300
    }


def get_report_summary(data, filters):
    """Return summary cards for the report"""
    if not data:
        return []
    
    # Calculate totals
    total_units = sum(row['total_units'] or 0 for row in data)
    total_sold = sum(row['sold_units'] or 0 for row in data)
    total_available = sum(row['available_units'] or 0 for row in data)
    total_reserved = sum(row['reserved_units'] or 0 for row in data)
    total_sales = sum(flt(row['total_sales_value']) for row in data)
    total_collected = sum(flt(row['total_collected']) for row in data)
    total_outstanding = sum(flt(row['total_outstanding']) for row in data)
    total_overdue = sum(flt(row.get('overdue_amount', 0)) for row in data)
    
    # Calculate percentages
    sold_pct = (total_sold / total_units * 100) if total_units else 0
    collection_pct = (total_collected / total_sales * 100) if total_sales else 0
    
    # Get currency
    currency = frappe.get_cached_value("Company", filters.get("company"), "default_currency") if filters.get("company") else frappe.db.get_default("currency")
    
    return [
        {
            "value": total_units,
            "label": _("Total Units"),
            "datatype": "Int",
            "indicator": "Gray"
        },
        {
            "value": total_sold,
            "label": _("Sold Units"),
            "datatype": "Int",
            "indicator": "Green"
        },
        {
            "value": total_available,
            "label": _("Available Units"),
            "datatype": "Int",
            "indicator": "Blue"
        },
        {
            "value": total_reserved,
            "label": _("Reserved Units"),
            "datatype": "Int",
            "indicator": "Orange"
        },
        {
            "value": total_sales,
            "label": _("Total Sales Value"),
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
            "label": _("Overdue Amount"),
            "datatype": "Currency",
            "indicator": "Red"
        },
        {
            "value": flt(sold_pct, 1),
            "label": _("Sales Progress"),
            "datatype": "Percent",
            "indicator": "Green" if sold_pct >= 50 else "Orange"
        },
        {
            "value": flt(collection_pct, 1),
            "label": _("Collection Rate"),
            "datatype": "Percent",
            "indicator": "Green" if collection_pct >= 70 else ("Orange" if collection_pct >= 40 else "Red")
        }
    ]


def get_summary(data, filters):
    """Legacy summary function - kept for compatibility"""
    return get_report_summary(data, filters)
