import frappe
from frappe import _
from frappe.utils import nowdate, add_days, getdate, flt


@frappe.whitelist()
def get_upcoming_installments_for_popup():
    """
    Get upcoming installments for the daily popup.
    Uses Installment Tracker report logic for accurate payment status.
    Only shows to users in the notification_recipients list.
    """
    settings = frappe.get_single("Real Estate Settings")
    
    # Check if daily popup is enabled
    if not settings.enable_daily_popup:
        return {"show_popup": False, "installments": []}
    
    # Check if current user is in the notification recipients
    current_user = frappe.session.user
    allowed_users = [row.user for row in settings.notification_recipients]
    
    if current_user not in allowed_users and current_user != "Administrator":
        return {"show_popup": False, "installments": []}
    
    reminder_days = settings.payment_reminder_days or 200
    today = getdate(nowdate())
    reminder_date = add_days(today, reminder_days)
    
    # Use Installment Tracker report logic for accurate data
    from real_estate.real_estate.report.installment_tracker.installment_tracker import get_data
    
    # Get all installment data from the report
    filters = frappe._dict({})
    report_data = get_data(filters)
    
    # Filter for upcoming/overdue unpaid installments
    result = []
    overdue_count = 0
    total_outstanding = 0
    
    for row in report_data:
        # Skip paid installments
        if row.get('status') == 'Paid':
            continue
        
        due_date = getdate(row.get('due_date')) if row.get('due_date') else None
        if not due_date:
            continue
        
        outstanding = flt(row.get('outstanding', 0))
        if outstanding <= 0:
            continue
        
        # Calculate days until due
        days_until = (due_date - today).days
        
        # Count overdue
        if days_until < 0:
            overdue_count += 1
        
        # Include if within reminder period (upcoming) or overdue
        if days_until <= reminder_days:
            total_outstanding += outstanding
            
            # Get linked cheques for display
            cheques = []
            if row.get('cheque'):
                cheques.append({
                    "name": row.get('cheque'),
                    "status": row.get('cheque_status'),
                    "cheque_due_date": row.get('cheque_due_date')
                })
            
            result.append({
                "schedule_name": row.get('sales_invoice'),
                "sales_invoice": row.get('sales_invoice'),
                "due_date": row.get('due_date'),
                "payment_amount": row.get('payment_amount'),
                "outstanding": outstanding,
                "customer": row.get('customer'),
                "customer_name": row.get('customer_name'),
                "property_unit": row.get('property_unit'),
                "days_until": days_until,
                "status": row.get('status'),
                "cheques": cheques
            })
    
    # Sort by due_date
    result.sort(key=lambda x: getdate(x['due_date']) if x.get('due_date') else today)
    
    # Limit results
    result = result[:50]
    
    return {
        "show_popup": len(result) > 0,
        "installments": result,
        "total_upcoming": len([r for r in result if r['days_until'] >= 0]),
        "overdue_count": overdue_count,
        "total_outstanding": total_outstanding,
        "reminder_days": reminder_days
    }
