# Copyright (c) 2024, CodeNextAI.com and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate, date_diff, get_first_day, get_last_day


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
            "fieldname": "customer",
            "label": _("Customer"),
            "fieldtype": "Link",
            "options": "Customer",
            "width": 120
        },
        {
            "fieldname": "customer_name",
            "label": _("Customer Name"),
            "fieldtype": "Data",
            "width": 150
        },
        {
            "fieldname": "sales_invoice",
            "label": _("Invoice"),
            "fieldtype": "Link",
            "options": "Sales Invoice",
            "width": 130
        },
        {
            "fieldname": "project",
            "label": _("Project"),
            "fieldtype": "Link",
            "options": "Project",
            "width": 100
        },
        {
            "fieldname": "property_unit",
            "label": _("Unit"),
            "fieldtype": "Link",
            "options": "Property Unit",
            "width": 90
        },
        {
            "fieldname": "payment_term",
            "label": _("Installment"),
            "fieldtype": "Data",
            "width": 120
        },
        {
            "fieldname": "due_date",
            "label": _("Due Date"),
            "fieldtype": "Date",
            "width": 100
        },
        {
            "fieldname": "payment_amount",
            "label": _("Amount"),
            "fieldtype": "Currency",
            "width": 110
        },
        {
            "fieldname": "paid_amount",
            "label": _("Paid"),
            "fieldtype": "Currency",
            "width": 100
        },
        {
            "fieldname": "outstanding",
            "label": _("Outstanding"),
            "fieldtype": "Currency",
            "width": 100
        },
        {
            "fieldname": "status",
            "label": _("Status"),
            "fieldtype": "Data",
            "width": 110
        },
        {
            "fieldname": "days_status",
            "label": _("Days"),
            "fieldtype": "Int",
            "width": 70
        },
        {
            "fieldname": "payment_method",
            "label": _("Method"),
            "fieldtype": "Data",
            "width": 80
        },
        {
            "fieldname": "cheque",
            "label": _("Cheque"),
            "fieldtype": "Link",
            "options": "Cheque",
            "width": 130
        },
        {
            "fieldname": "cheque_status",
            "label": _("Cheque Status"),
            "fieldtype": "Data",
            "width": 110
        },
        {
            "fieldname": "cheque_due_date",
            "label": _("Cheque Due"),
            "fieldtype": "Date",
            "width": 100
        },
        {
            "fieldname": "payment_entry",
            "label": _("Payment Entry"),
            "fieldtype": "Link",
            "options": "Payment Entry",
            "width": 130
        },
        {
            "fieldname": "invoice_total",
            "label": _("Invoice Total"),
            "fieldtype": "Currency",
            "width": 110
        },
        {
            "fieldname": "collection_pct",
            "label": _("Collection %"),
            "fieldtype": "Percent",
            "width": 90
        }
    ]
    return columns


def get_data(filters):
    """
    Main data fetching function.
    Strategy:
    1. Get all Payment Schedules from Sales Invoices
    2. For each schedule, find matching Cheque by due_date
    3. Get Payment Entry info linked to the cheque
    4. Calculate status based on payment and cheque status
    """
    conditions = get_conditions(filters)
    today = getdate(nowdate())
    
    # Step 1: Get all installments (Payment Schedules) from submitted invoices
    installments = frappe.db.sql("""
        SELECT 
            si.customer,
            si.customer_name,
            si.name as sales_invoice,
            si.grand_total as invoice_total,
            si.outstanding_amount as invoice_outstanding,
            si.project,
            si.property_unit,
            si.property_sale_agreement,
            ps.name as schedule_name,
            ps.payment_term,
            ps.due_date,
            ps.payment_amount,
            ps.outstanding as schedule_outstanding,
            ps.paid_amount as schedule_paid,
            ps.idx as installment_idx
        FROM `tabSales Invoice` si
        INNER JOIN `tabPayment Schedule` ps ON ps.parent = si.name
        WHERE si.docstatus = 1
        AND si.is_return = 0
        {conditions}
        ORDER BY si.customer, si.name, ps.due_date, ps.idx
    """.format(conditions=conditions), filters, as_dict=True)
    
    if not installments:
        return []
    
    # Get unique invoice names
    invoice_names = list(set([r['sales_invoice'] for r in installments]))
    
    # Step 2: Get ALL cheques for these invoices with their details
    cheques = frappe.db.sql("""
        SELECT 
            c.name as cheque_name,
            c.cheque_number,
            c.amount as cheque_amount,
            c.status as cheque_status,
            c.due_date as cheque_due_date,
            c.cheque_date,
            c.bank_name,
            c.payment_entry,
            c.sales_invoice
        FROM `tabCheque` c
        WHERE c.sales_invoice IN %(invoices)s
        AND c.docstatus = 1
        ORDER BY c.due_date
    """, {"invoices": invoice_names}, as_dict=True)
    
    # Build cheque lookup by (invoice, due_date) for exact matching
    # Also build by (invoice, amount) as fallback
    cheque_by_invoice_date = {}
    cheque_by_invoice_amount = {}
    cheque_by_payment_entry = {}
    
    for c in cheques:
        inv = c['sales_invoice']
        due = c['cheque_due_date']
        amt = flt(c['cheque_amount'])
        pe = c['payment_entry']
        
        # Primary key: invoice + due_date
        key = (inv, str(due) if due else None)
        if key not in cheque_by_invoice_date:
            cheque_by_invoice_date[key] = c
        
        # Secondary key: invoice + amount (for fallback)
        key2 = (inv, amt)
        if key2 not in cheque_by_invoice_amount:
            cheque_by_invoice_amount[key2] = c
        
        # Also index by payment entry
        if pe:
            cheque_by_payment_entry[pe] = c
    
    # Step 3: Get Payment Entries for these invoices
    payment_entries = frappe.db.sql("""
        SELECT 
            pe.name as payment_entry,
            pe.posting_date,
            pe.paid_amount,
            pe.reference_date,
            pe.mode_of_payment,
            per.reference_name as sales_invoice,
            per.allocated_amount
        FROM `tabPayment Entry` pe
        INNER JOIN `tabPayment Entry Reference` per ON per.parent = pe.name
        WHERE per.reference_doctype = 'Sales Invoice'
        AND per.reference_name IN %(invoices)s
        AND pe.docstatus = 1
        ORDER BY pe.reference_date, pe.posting_date
    """, {"invoices": invoice_names}, as_dict=True)
    
    # Build payment entry lookup by (invoice, reference_date)
    # Key: (invoice, reference_date) -> list of PEs for that date
    pes_by_invoice_date = {}
    # Store all PEs per invoice
    all_pes_by_invoice = {}
    # Calculate total CASH payments per invoice (PEs without cheques)
    total_cash_by_invoice = {}
    
    for pe in payment_entries:
        inv = pe['sales_invoice']
        ref_date = str(pe['reference_date']) if pe['reference_date'] else None
        pe_name = pe['payment_entry']
        
        # Index by (invoice, reference_date)
        key = (inv, ref_date)
        if key not in pes_by_invoice_date:
            pes_by_invoice_date[key] = []
        pes_by_invoice_date[key].append(pe)
        
        # Store in all_pes_by_invoice
        if inv not in all_pes_by_invoice:
            all_pes_by_invoice[inv] = []
        all_pes_by_invoice[inv].append(pe)
        
        # Sum up cash payments (PEs without cheques) per invoice
        if pe_name not in cheque_by_payment_entry:
            if inv not in total_cash_by_invoice:
                total_cash_by_invoice[inv] = 0
            total_cash_by_invoice[inv] += flt(pe['allocated_amount'])
    
    # Track remaining cash to distribute per invoice
    remaining_cash_by_invoice = total_cash_by_invoice.copy()
    
    # Step 4: Build report data
    data = []
    
    for row in installments:
        inv = row['sales_invoice']
        due_date = row['due_date']
        payment_amount = flt(row['payment_amount'])
        schedule_outstanding = flt(row['schedule_outstanding'])
        schedule_paid = flt(row['schedule_paid'])
        
        # Find matching cheque - try by due_date first, then by amount
        cheque = None
        key = (inv, str(due_date) if due_date else None)
        if key in cheque_by_invoice_date:
            cheque = cheque_by_invoice_date[key]
        else:
            # Fallback: try to match by amount
            key2 = (inv, payment_amount)
            if key2 in cheque_by_invoice_amount:
                cheque = cheque_by_invoice_amount[key2]
        
        # Find payment entries for display
        invoice_pes = all_pes_by_invoice.get(inv, [])
        pe_with_cheque = None
        first_cash_pe = None
        
        for pe in invoice_pes:
            pe_name_check = pe['payment_entry']
            if pe_name_check in cheque_by_payment_entry:
                if not cheque:
                    cheque = cheque_by_payment_entry[pe_name_check]
                pe_with_cheque = pe
            elif not first_cash_pe:
                first_cash_pe = pe
        
        # Calculate cash paid for THIS installment using distribution
        # Distribute remaining cash across installments in order
        remaining_cash = remaining_cash_by_invoice.get(inv, 0)
        
        if remaining_cash > 0 and not cheque:
            # Apply cash to this installment (up to payment_amount)
            cash_for_this = min(remaining_cash, payment_amount)
            total_cash_paid = cash_for_this
            # Reduce remaining cash for next installments
            remaining_cash_by_invoice[inv] = remaining_cash - cash_for_this
        else:
            total_cash_paid = 0
        
        # Get PE name for display (prefer cheque PE, then first cash PE)
        display_pe = pe_with_cheque or first_cash_pe
        
        # Determine cheque info first (needed for paid calculation)
        cheque_name = None
        cheque_status = None
        cheque_due = None
        cheque_amount = 0
        pe_name = None
        
        if cheque:
            cheque_name = cheque['cheque_name']
            cheque_status = cheque['cheque_status']
            cheque_due = cheque['cheque_due_date']
            cheque_amount = flt(cheque['cheque_amount'])
            pe_name = cheque['payment_entry']
        
        # Set PE name for display
        if display_pe and not pe_name:
            pe_name = display_pe['payment_entry']
        
        # Calculate actual paid amount and outstanding
        # IMPORTANT: Two separate paths:
        # Path A: If cheque exists - use ONLY cheque status (ignore PE allocated)
        # Path B: If NO cheque but cash PEs exist - use SUM of all cash PE allocated amounts
        
        paid_amount = schedule_paid
        payment_method = None  # Track payment method for display
        
        if cheque:
            # PATH A: Cheque exists - use cheque status ONLY
            payment_method = 'Cheque'
            if cheque_status in ['Collected', 'Settled']:
                # Cheque collected/settled = PAID
                paid_amount = max(paid_amount, cheque_amount, payment_amount)
            elif cheque_status == 'Under Collection':
                # Cheque pending - NOT paid yet
                pass
            elif cheque_status == 'Bounced':
                # Cheque bounced - NOT paid
                pass
            elif cheque_status == 'Returned':
                # Cheque returned - NOT paid
                pass
            # For any other cheque status, don't count as paid
        elif total_cash_paid > 0:
            # PATH B: NO cheque, but Cash Payment Entries exist
            # Use the SUM of ALL cash PE allocated amounts
            payment_method = 'Cash'
            paid_amount = max(paid_amount, total_cash_paid)
        
        # Calculate outstanding: what remains to be paid
        outstanding = payment_amount - paid_amount
        if outstanding < 0:
            outstanding = 0
        
        # Determine installment status
        status, days_status = calculate_status(
            due_date=due_date,
            outstanding=outstanding,
            paid_amount=paid_amount,
            payment_amount=payment_amount,
            cheque_status=cheque_status,
            today=today
        )
        
        # Calculate collection percentage for this installment
        collection_pct = (paid_amount / payment_amount * 100) if payment_amount > 0 else 0
        
        # Build row
        report_row = {
            'customer': row['customer'],
            'customer_name': row['customer_name'],
            'sales_invoice': inv,
            'project': row['project'],
            'property_unit': row['property_unit'],
            'payment_term': row['payment_term'] or f"Installment {row['installment_idx']}",
            'due_date': due_date,
            'payment_amount': payment_amount,
            'paid_amount': paid_amount,
            'outstanding': outstanding,
            'status': status,
            'days_status': days_status,
            'payment_method': payment_method,
            'cheque': cheque_name,
            'cheque_status': cheque_status,
            'cheque_due_date': cheque_due,
            'payment_entry': pe_name,
            'invoice_total': row['invoice_total'],
            'collection_pct': flt(collection_pct, 1)
        }
        
        data.append(report_row)
    
    # Apply filters
    data = apply_filters(data, filters)
    
    return data


def calculate_status(due_date, outstanding, paid_amount, payment_amount, cheque_status, today):
    """
    Calculate installment status based on payment info and cheque status.
    
    Status Logic:
    - Paid: outstanding = 0 (fully paid, regardless of method)
    - Partially Paid: 0 < paid_amount < payment_amount (no cheque)
    - Cheque Pending: has cheque under collection
    - Cheque Bounced: cheque bounced
    - Cheque Returned: cheque returned (unpaid)
    - Overdue: due_date < today and outstanding > 0
    - Due Today: due_date = today
    - Due Soon: due in 1-7 days
    - Upcoming: due in 8-30 days
    - Scheduled: due > 30 days
    """
    days_status = 0
    
    # Check if fully paid
    if flt(outstanding) <= 0:
        return 'Paid', 0
    
    # Check cheque status first (takes priority)
    if cheque_status:
        if cheque_status == 'Collected':
            return 'Paid', 0
        elif cheque_status == 'Settled':
            return 'Paid', 0
        elif cheque_status in ['Under Collection', 'Draft']:
            # Calculate days for cheque pending
            if due_date:
                due = getdate(due_date)
                if due < today:
                    days_status = -date_diff(today, due)  # Negative = overdue
                elif due == today:
                    days_status = 0
                else:
                    days_status = date_diff(due, today)
            return 'Cheque Pending', days_status
        elif cheque_status == 'Bounced':
            # Bounced - calculate overdue days
            if due_date:
                due = getdate(due_date)
                days_status = -date_diff(today, due) if due < today else 0
            return 'Bounced', days_status
        elif cheque_status == 'Returned':
            # Returned without settlement - fall through to date-based status
            pass
    
    # Check for partial payment (no cheque, but some cash paid)
    if flt(paid_amount) > 0 and flt(outstanding) > 0:
        # Calculate days based on due date
        if due_date:
            due = getdate(due_date)
            if due < today:
                days_status = -date_diff(today, due)
            else:
                days_status = date_diff(due, today)
        return 'Partially Paid', days_status
    
    # Date-based status for unpaid installments
    if due_date:
        due = getdate(due_date)
        if due < today:
            days_status = -date_diff(today, due)  # Negative for overdue
            return 'Overdue', days_status
        elif due == today:
            return 'Due Today', 0
        else:
            days_until = date_diff(due, today)
            days_status = days_until
            if days_until <= 7:
                return 'Due Soon', days_status
            elif days_until <= 30:
                return 'Upcoming', days_status
            else:
                return 'Scheduled', days_status
    
    return 'Unknown', 0


def apply_filters(data, filters):
    """Apply additional filters to data"""
    
    # Status filter
    if filters.get("payment_status") and filters.get("payment_status") != "All":
        status_filter = filters.get("payment_status")
        if status_filter == "Overdue":
            data = [r for r in data if r['status'] == 'Overdue']
        elif status_filter == "Paid":
            data = [r for r in data if r['status'] == 'Paid']
        elif status_filter == "Cheque Pending":
            data = [r for r in data if r['status'] == 'Cheque Pending']
        elif status_filter == "Due Soon":
            data = [r for r in data if r['status'] in ['Due Today', 'Due Soon']]
        elif status_filter == "Due Today":
            data = [r for r in data if r['status'] == 'Due Today']
        elif status_filter == "Upcoming":
            data = [r for r in data if r['status'] in ['Upcoming', 'Scheduled']]
        elif status_filter == "Unpaid":
            data = [r for r in data if r['status'] not in ['Paid']]
        elif status_filter == "Has Cheque":
            data = [r for r in data if r.get('cheque')]
        elif status_filter == "Bounced":
            data = [r for r in data if r['status'] == 'Bounced']
    
    # Cheque status filter
    if filters.get("cheque_status"):
        cheque_status = filters.get("cheque_status")
        if cheque_status == "Under Collection":
            data = [r for r in data if r.get('cheque_status') == 'Under Collection']
        elif cheque_status == "Collected":
            data = [r for r in data if r.get('cheque_status') == 'Collected']
        elif cheque_status == "Bounced":
            data = [r for r in data if r.get('cheque_status') == 'Bounced']
        elif cheque_status == "Settled":
            data = [r for r in data if r.get('cheque_status') == 'Settled']
        elif cheque_status == "Returned":
            data = [r for r in data if r.get('cheque_status') == 'Returned']
        elif cheque_status == "No Cheque":
            data = [r for r in data if not r.get('cheque')]
    
    # Amount filters
    if filters.get("min_amount"):
        min_amt = flt(filters.get("min_amount"))
        data = [r for r in data if flt(r['payment_amount']) >= min_amt]
    
    if filters.get("max_amount"):
        max_amt = flt(filters.get("max_amount"))
        data = [r for r in data if flt(r['payment_amount']) <= max_amt]
    
    return data


def get_conditions(filters):
    conditions = ""
    
    if filters.get("company"):
        conditions += " AND si.company = %(company)s"
    
    if filters.get("customer"):
        conditions += " AND si.customer = %(customer)s"
    
    if filters.get("project"):
        conditions += " AND si.project = %(project)s"
    
    if filters.get("from_date"):
        conditions += " AND ps.due_date >= %(from_date)s"
    
    if filters.get("to_date"):
        conditions += " AND ps.due_date <= %(to_date)s"
    
    if filters.get("sales_invoice"):
        conditions += " AND si.name = %(sales_invoice)s"
    
    if filters.get("property_unit"):
        conditions += " AND si.property_unit = %(property_unit)s"
    
    if filters.get("property_sale_agreement"):
        conditions += " AND si.property_sale_agreement = %(property_sale_agreement)s"
    
    # Filter for real estate invoices only (has property_sale_agreement)
    if filters.get("real_estate_only"):
        conditions += " AND (si.property_sale_agreement IS NOT NULL AND si.property_sale_agreement != '')"
    
    return conditions


def get_chart_data(data, filters):
    """Generate chart data for the report"""
    if not data:
        return None
    
    # Status distribution pie chart
    status_counts = {}
    for row in data:
        status = row.get('status', 'Unknown')
        status_counts[status] = status_counts.get(status, 0) + 1
    
    labels = list(status_counts.keys())
    values = [status_counts[s] for s in labels]
    
    # Color mapping
    colors = {
        'Paid': '#27ae60',
        'Cheque Pending': '#9b59b6',
        'Overdue': '#e74c3c',
        'Due Today': '#e67e22',
        'Due Soon': '#f39c12',
        'Upcoming': '#3498db',
        'Scheduled': '#95a5a6',
        'Bounced': '#c0392b',
        'Unknown': '#7f8c8d'
    }
    
    chart_colors = [colors.get(s, '#7f8c8d') for s in labels]
    
    return {
        "data": {
            "labels": labels,
            "datasets": [{"values": values}]
        },
        "type": "pie",
        "colors": chart_colors,
        "height": 280
    }


# ---------------------------------------------------------------------------
# Backward-compatible re-exports.
# These APIs have been moved to dedicated modules for proper separation of
# concerns. These aliases ensure existing callers continue to work.
# ---------------------------------------------------------------------------
from real_estate.api.customer import (  # noqa: F401
    get_customers_for_project,
    get_customer_statement,
)
from real_estate.api.installment_payments import (  # noqa: F401
    create_payment_entry,
)



def get_report_summary(data, filters):
    """Generate summary cards for the report"""
    if not data:
        return []
    
    today = getdate(nowdate())
    
    # Calculate totals
    total_installments = len(data)
    unique_invoices = len(set(r['sales_invoice'] for r in data))
    unique_customers = len(set(r['customer'] for r in data))
    
    total_amount = sum(flt(r['payment_amount']) for r in data)
    total_paid = sum(flt(r['paid_amount']) for r in data)
    total_outstanding = sum(flt(r['outstanding']) for r in data)
    
    # Cheque pending amount
    cheque_pending = sum(flt(r['payment_amount']) for r in data if r.get('status') == 'Cheque Pending')
    
    # Overdue calculations
    overdue_records = [r for r in data if r['status'] == 'Overdue']
    total_overdue = sum(flt(r['outstanding']) for r in overdue_records)
    overdue_count = len(overdue_records)
    
    # Bounced
    bounced_records = [r for r in data if r['status'] == 'Bounced']
    bounced_count = len(bounced_records)
    bounced_amount = sum(flt(r['outstanding']) for r in bounced_records)
    
    # Due soon (next 7 days)
    due_soon = [r for r in data if r['status'] in ['Due Today', 'Due Soon']]
    due_soon_amount = sum(flt(r['outstanding']) for r in due_soon)
    due_soon_count = len(due_soon)
    
    # Collection rate
    collection_rate = (total_paid / total_amount * 100) if total_amount else 0
    
    # Paid count
    paid_count = len([r for r in data if r['status'] == 'Paid'])
    
    # Average days overdue
    avg_days_overdue = 0
    if overdue_records:
        total_overdue_days = sum(abs(r['days_status']) for r in overdue_records)
        avg_days_overdue = total_overdue_days / len(overdue_records)
    
    return [
        {
            "value": unique_customers,
            "label": _("Customers"),
            "datatype": "Int",
            "indicator": "Blue"
        },
        {
            "value": total_installments,
            "label": _("Installments"),
            "datatype": "Int",
            "indicator": "Gray"
        },
        {
            "value": total_amount,
            "label": _("Total Amount"),
            "datatype": "Currency",
            "indicator": "Blue"
        },
        {
            "value": total_paid,
            "label": _("Total Collected"),
            "datatype": "Currency",
            "indicator": "Green"
        },
        {
            "value": cheque_pending,
            "label": _("Cheque Pending"),
            "datatype": "Currency",
            "indicator": "Purple"
        },
        {
            "value": total_outstanding,
            "label": _("Outstanding"),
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
            "value": overdue_count,
            "label": _("Overdue Count"),
            "datatype": "Int",
            "indicator": "Red"
        },
        {
            "value": bounced_amount,
            "label": _("Bounced Amount"),
            "datatype": "Currency",
            "indicator": "Red"
        },
        {
            "value": due_soon_amount,
            "label": _("Due in 7 Days"),
            "datatype": "Currency",
            "indicator": "Orange"
        },
        {
            "value": flt(collection_rate, 1),
            "label": _("Collection Rate"),
            "datatype": "Percent",
            "indicator": "Green" if collection_rate >= 70 else ("Orange" if collection_rate >= 40 else "Red")
        },
        {
            "value": paid_count,
            "label": _("Paid Installments"),
            "datatype": "Int",
            "indicator": "Green"
        }
    ]
