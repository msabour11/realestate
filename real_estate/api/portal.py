import frappe
from frappe import _
from frappe.utils import now_datetime, nowdate, add_days, getdate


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
