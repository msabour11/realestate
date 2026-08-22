# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
    columns = get_columns()
    data = get_data(filters)
    chart = get_chart_data(data, filters)
    summary = get_summary(data)
    
    return columns, data, None, chart, summary


def get_columns():
    return [
        {
            "fieldname": "unit_id",
            "label": _("Unit ID"),
            "fieldtype": "Link",
            "options": "Property Unit",
            "width": 120
        },
        {
            "fieldname": "project",
            "label": _("Project"),
            "fieldtype": "Link",
            "options": "Project",
            "width": 150
        },
        {
            "fieldname": "building",
            "label": _("Building"),
            "fieldtype": "Data",
            "width": 100
        },
        {
            "fieldname": "floor_number",
            "label": _("Floor"),
            "fieldtype": "Int",
            "width": 60
        },
        {
            "fieldname": "unit_type",
            "label": _("Type"),
            "fieldtype": "Data",
            "width": 100
        },
        {
            "fieldname": "bedrooms",
            "label": _("BR"),
            "fieldtype": "Int",
            "width": 50
        },
        {
            "fieldname": "square_footage",
            "label": _("Area (sqm)"),
            "fieldtype": "Float",
            "width": 90
        },
        {
            "fieldname": "sale_price",
            "label": _("Price"),
            "fieldtype": "Currency",
            "width": 120
        },
        {
            "fieldname": "price_per_sqm",
            "label": _("Price/sqm"),
            "fieldtype": "Currency",
            "width": 100
        },
        {
            "fieldname": "status",
            "label": _("Status"),
            "fieldtype": "Data",
            "width": 120
        },
        {
            "fieldname": "reserved_by",
            "label": _("Reserved By"),
            "fieldtype": "Link",
            "options": "Customer",
            "width": 120
        },
        {
            "fieldname": "current_buyer",
            "label": _("Buyer"),
            "fieldtype": "Link",
            "options": "Customer",
            "width": 120
        },
        {
            "fieldname": "view_type",
            "label": _("View"),
            "fieldtype": "Data",
            "width": 100
        }
    ]


def get_data(filters):
    conditions = get_conditions(filters)
    
    data = frappe.db.sql("""
        SELECT 
            u.name as unit_id,
            u.project,
            u.building,
            u.floor_number,
            u.unit_type,
            u.bedrooms,
            u.square_footage,
            u.sale_price,
            u.status,
            u.reserved_by,
            u.current_buyer,
            u.view_type
        FROM `tabProperty Unit` u
        WHERE 1=1 {conditions}
        ORDER BY u.project, u.building, u.floor_number, u.name
    """.format(conditions=conditions), filters, as_dict=True)
    
    for row in data:
        if row['square_footage'] and row['sale_price']:
            row['price_per_sqm'] = flt(row['sale_price']) / flt(row['square_footage'])
        else:
            row['price_per_sqm'] = 0
    
    return data


def get_conditions(filters):
    conditions = ""
    
    if filters.get("project"):
        conditions += " AND u.project = %(project)s"
    
    if filters.get("status"):
        conditions += " AND u.status = %(status)s"
    
    if filters.get("unit_type"):
        conditions += " AND u.unit_type = %(unit_type)s"
    
    if filters.get("bedrooms"):
        conditions += " AND u.bedrooms = %(bedrooms)s"
    
    if filters.get("min_price"):
        conditions += " AND u.sale_price >= %(min_price)s"
    
    if filters.get("max_price"):
        conditions += " AND u.sale_price <= %(max_price)s"
    
    if filters.get("building"):
        conditions += " AND u.building = %(building)s"
    
    return conditions


def get_chart_data(data, filters):
    if not data:
        return None
    
    # Status distribution
    status_count = {}
    for row in data:
        status = row['status'] or 'Unknown'
        status_count[status] = status_count.get(status, 0) + 1
    
    labels = list(status_count.keys())
    values = list(status_count.values())
    
    # Color mapping
    colors = []
    for status in labels:
        if status == 'Available':
            colors.append('#28a745')
        elif status == 'Reserved':
            colors.append('#ffc107')
        elif status in ['Sold', 'Sold (Pending Handover)']:
            colors.append('#17a2b8')
        elif status == 'Rented':
            colors.append('#6c757d')
        else:
            colors.append('#dc3545')
    
    return {
        "data": {
            "labels": labels,
            "datasets": [{"values": values}]
        },
        "type": "pie",
        "colors": colors
    }


def get_summary(data):
    if not data:
        return []
    
    total = len(data)
    available = len([r for r in data if r['status'] == 'Available'])
    sold = len([r for r in data if r['status'] in ['Sold', 'Sold (Pending Handover)']])
    reserved = len([r for r in data if r['status'] == 'Reserved'])
    total_value = sum(r['sale_price'] or 0 for r in data)
    
    return [
        {
            "value": total,
            "label": _("Total Units"),
            "datatype": "Int"
        },
        {
            "value": available,
            "label": _("Available"),
            "datatype": "Int",
            "indicator": "Green"
        },
        {
            "value": reserved,
            "label": _("Reserved"),
            "datatype": "Int",
            "indicator": "Orange"
        },
        {
            "value": sold,
            "label": _("Sold"),
            "datatype": "Int",
            "indicator": "Blue"
        },
        {
            "value": total_value,
            "label": _("Total Value"),
            "datatype": "Currency"
        }
    ]
