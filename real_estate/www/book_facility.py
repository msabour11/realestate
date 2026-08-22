import json

import frappe
from frappe import _
from frappe.utils import get_datetime


def get_context(context):
    customer = frappe.db.get_value("User", frappe.session.user, "customer")
    if not customer:
        frappe.throw(_("No customer linked to this user."))

    facilities = frappe.db.get_all(
        "Bookable Facility",
        filters={"is_active": 1},
        fields=["name", "facility_name", "property", "company", "booking_fee"],
        order_by="facility_name asc",
    )

    events = []
    if facilities:
        facility_names = [facility.name for facility in facilities]
        bookings = frappe.db.get_all(
            "Facility Booking",
            filters={
                "facility": ("in", facility_names),
                "docstatus": ("<", 2),
            },
            fields=["name", "facility", "start_time", "end_time", "status"],
        )
        for booking in bookings:
            events.append(
                {
                    "title": f"{booking.facility} ({booking.status})",
                    "start": booking.start_time,
                    "end": booking.end_time,
                }
            )

    context.facilities = facilities
    context.events_json = json.dumps(events, default=str)
    context.page_title = _("Book Facility")


@frappe.whitelist()
def create_facility_booking(facility, start_time, end_time, notes=None):
    customer = frappe.db.get_value("User", frappe.session.user, "customer")
    if not customer:
        frappe.throw(_("No customer linked to this user."))

    if not facility or not start_time or not end_time:
        frappe.throw(_("Facility, Start Time, and End Time are required."))

    start = get_datetime(start_time)
    end = get_datetime(end_time)
    if start >= end:
        frappe.throw(_("End Time must be after Start Time."))

    doc = frappe.new_doc("Facility Booking")
    doc.tenant = customer
    doc.facility = facility
    doc.start_time = start
    doc.end_time = end
    if notes:
        doc.notes = notes
    doc.insert(ignore_permissions=True)

    return {
        "message": _("Facility booking {0} created successfully.").format(doc.name),
        "booking": doc.name,
    }
