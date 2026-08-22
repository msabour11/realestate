import frappe
from frappe import _
from frappe.utils import now_datetime, nowdate, add_days, getdate


@frappe.whitelist()
def get_upcoming_installments_for_popup():
    """
    Get upcoming installments for the daily popup.
    Returns installments due within the configured reminder days.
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
    
    reminder_days = settings.payment_reminder_days or 7
    today = getdate(nowdate())
    reminder_date = add_days(today, reminder_days)
    
    # Get upcoming installments
    installments = frappe.db.sql("""
        SELECT 
            ps.name as schedule_name,
            ps.parent as sales_invoice,
            ps.due_date,
            ps.payment_amount,
            ps.outstanding as schedule_outstanding,
            si.customer,
            si.customer_name,
            si.property_unit,
            si.property_sale_agreement,
            si.project
        FROM `tabPayment Schedule` ps
        INNER JOIN `tabSales Invoice` si ON si.name = ps.parent
        WHERE ps.outstanding > 0
            AND ps.due_date BETWEEN %(today)s AND %(reminder_date)s
            AND si.docstatus = 1
            AND si.property_sale_agreement IS NOT NULL
        ORDER BY ps.due_date ASC
        LIMIT 50
    """, {"today": today, "reminder_date": reminder_date}, as_dict=True)
    
    # Get cheques for each installment
    result = []
    for inst in installments:
        days_until = (getdate(inst.due_date) - today).days
        
        # Get linked cheques
        cheques = frappe.get_all("Cheque", 
            filters={
                "sales_invoice": inst.sales_invoice,
                "due_date": inst.due_date,
                "status": ["in", ["Draft", "Under Collection"]]
            },
            fields=["name", "cheque_number", "amount", "status", "bank_name"]
        )
        
        result.append({
            "schedule_name": inst.schedule_name,
            "sales_invoice": inst.sales_invoice,
            "due_date": inst.due_date,
            "payment_amount": inst.payment_amount,
            "outstanding": inst.schedule_outstanding,
            "customer": inst.customer,
            "customer_name": inst.customer_name,
            "property_unit": inst.property_unit,
            "days_until": days_until,
            "cheques": cheques
        })
    
    # Get overdue installments count
    overdue_count = frappe.db.count("Payment Schedule", filters={
        "outstanding": [">", 0],
        "due_date": ["<", today]
    })
    
    return {
        "show_popup": len(result) > 0,
        "installments": result,
        "total_upcoming": len(result),
        "overdue_count": overdue_count,
        "reminder_days": reminder_days
    }


@frappe.whitelist(allow_guest=True)
def create_lead_from_portal(payload: dict | None = None):
    """Create a Lead in ERPNext from an external portal request.

    Args:
        payload (dict | None): Incoming data. If not supplied, it is read from frappe.request.

    Returns:
        dict: Created lead information.
    """

    data = payload or frappe.local.form_dict or {}

    if not data:
        try:
            data = frappe.parse_json(frappe.request.get_data(as_text=True))
        except Exception as exc:  # noqa: BLE001
            frappe.log_error(frappe.get_traceback(), "Lead API Payload Parse Failure")
            frappe.throw(_("Invalid payload: {0}").format(exc))

    required_fields = ["lead_name", "email"]
    missing = [field for field in required_fields if not data.get(field)]
    if missing:
        frappe.throw(_("Missing required fields: {0}").format(", ".join(missing)))

    lead = frappe.new_doc("Lead")
    lead.lead_name = data.get("lead_name")
    lead.email_id = data.get("email")
    lead.phone = data.get("phone")
    lead.company_name = data.get("company_name")
    lead.source = data.get("source") or _("Portal")
    lead.status = data.get("status") or "Open"
    lead.remarks = data.get("message")

    meta = {
        "campaign": data.get("campaign"),
        "medium": data.get("medium"),
        "landing_page": data.get("landing_page"),
        "submitted_at": data.get("submitted_at") or now_datetime(),
    }
    lead.update(meta)

    try:
        lead.insert(ignore_permissions=True)
    except Exception:
        frappe.log_error(frappe.get_traceback(), "Lead Creation Failure")
        frappe.throw(_("Could not create Lead. Please check server logs."))

    response = {
        "message": _("Lead created successfully."),
        "lead_name": lead.name,
    }

    return response
