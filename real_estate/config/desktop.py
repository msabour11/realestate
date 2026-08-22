from frappe import _

def get_data():
    return [
        {
            "label": _("Real Estate"),
            "icon": "fa fa-building",
            "items": [
                {
                    "type": "doctype",
                    "name": "Property",
                    "label": _("Properties"),
                    "icon": "fa fa-home",
                },
                {
                    "type": "doctype",
                    "name": "Property Unit",
                    "label": _("Property Units"),
                    "icon": "fa fa-th-large",
                },
                {
                    "type": "doctype",
                    "name": "Lease Agreement",
                    "label": _("Lease Agreements"),
                    "icon": "fa fa-file-contract",
                },
                {
                    "type": "doctype",
                    "name": "Maintenance Request",
                    "label": _("Maintenance Requests"),
                    "icon": "fa fa-tools",
                },
                {
                    "type": "doctype",
                    "name": "Property Sale Agreement",
                    "label": _("Sale Agreements"),
                    "icon": "fa fa-handshake",
                },
                {
                    "type": "doctype",
                    "name": "Bookable Facility",
                    "label": _("Facilities"),
                    "icon": "fa fa-swimming-pool",
                },
                {
                    "type": "doctype",
                    "name": "Facility Booking",
                    "label": _("Facility Bookings"),
                    "icon": "fa fa-calendar-check",
                },
                {
                    "type": "report",
                    "name": "Unit Availability Report",
                    "doctype": "Property Unit",
                    "is_query_report": False,
                    "label": _("Unit Availability"),
                },
                {
                    "type": "report",
                    "name": "Rent Roll Report",
                    "doctype": "Lease Agreement",
                    "is_query_report": False,
                    "label": _("Rent Roll"),
                },
                {
                    "type": "report",
                    "name": "Lease Expiry Report",
                    "doctype": "Lease Agreement",
                    "is_query_report": False,
                    "label": _("Lease Expiries"),
                },
                {
                    "type": "page",
                    "name": "real_estate_dashboard",
                    "label": _("Real Estate Dashboard"),
                },
            ],
        }
    ]
