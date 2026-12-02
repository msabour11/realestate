app_name = "real_estate"
app_title = "Real Estate"
app_publisher = "Mohamed AbdElSabour"
app_description = "Real Estate Management App Solution for Frappe Framework"
app_email = "eng.mohammed.sabour@gmail.com"
app_license = "mit"

# Apps
# ------------------

required_apps = ["frappe", "erpnext"]

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "real_estate",
# 		"logo": "/assets/real_estate/logo.png",
# 		"title": "Real Estate",
# 		"route": "/real_estate",
# 		"has_permission": "real_estate.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
app_include_css = "/assets/real_estate/css/report_cards.css"
app_include_js = "/assets/real_estate/js/installment_popup.js"

# include js, css files in header of web template
# web_include_css = "/assets/real_estate/css/real_estate.css"
# web_include_js = "/assets/real_estate/js/real_estate.js"

# website route rules (portal pages)
website_route_rules = [
    {"from_route": "/my-lease", "to_route": "my_lease"},
    {"from_route": "/pay-rent", "to_route": "pay_rent"},
    {"from_route": "/book-facility", "to_route": "book_facility"},
    {"from_route": "/my-properties", "to_route": "my_properties"},
]

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "real_estate/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {
    "Payment Entry": "public/js/payment_entry_cheque.js",
    "Sales Invoice": "public/js/sales_invoice_payments.js",
}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "real_estate/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "real_estate.utils.jinja_methods",
# 	"filters": "real_estate.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "real_estate.install.before_install"
after_install = "real_estate.install.after_install"

# Fixtures
fixtures = [
    {
        "dt": "Role",
        "filters": [
            [
                "role_name",
                "in",
                [
                    "Real Estate Manager",
                    "Real Estate Sales",
                    "Real Estate Agent",
                    "Property Manager",
                ],
            ]
        ],
    },
]

# Uninstallation
# ------------

# before_uninstall = "real_estate.uninstall.before_uninstall"
# after_uninstall = "real_estate.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "real_estate.utils.before_app_install"
# after_app_install = "real_estate.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "real_estate.utils.before_app_uninstall"
# after_app_uninstall = "real_estate.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "real_estate.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# override_doctype_class = {
# 	"Property": "real_estate.real_estate.doctype.property.property.Property",
# 	"Property Unit": "real_estate.real_estate.doctype.property_unit.property_unit.PropertyUnit",
# 	"Lease Agreement": "real_estate.real_estate.doctype.lease_agreement.lease_agreement.LeaseAgreement",
# 	"Maintenance Request": "real_estate.real_estate.doctype.maintenance_request.maintenance_request.MaintenanceRequest",
# 	"Property Sale Agreement": "real_estate.real_estate.doctype.property_sale_agreement.property_sale_agreement.PropertySaleAgreement",
# 	"Bookable Facility": "real_estate.real_estate.doctype.bookable_facility.bookable_facility.BookableFacility",
# 	"Facility Booking": "real_estate.real_estate.doctype.facility_booking.facility_booking.FacilityBooking",
# }

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
    "Payment Entry": {
        "on_submit": "real_estate.api.payment_entry_hooks.on_payment_entry_submit",
        "on_cancel": "real_estate.api.payment_entry_hooks.on_payment_entry_cancel",
    },
    "Journal Entry": {
        "on_submit": "real_estate.api.payment_entry_hooks.on_journal_entry_change",
        "on_cancel": [
            "real_estate.real_estate.doctype.cheque.cheque.on_journal_entry_cancel",
            "real_estate.api.payment_entry_hooks.on_journal_entry_change",
        ],
    },
    "Sales Invoice": {
        "on_submit": "real_estate.real_estate.doctype.property_sale_agreement.property_sale_agreement.on_sales_invoice_change",
        "on_cancel": "real_estate.real_estate.doctype.property_sale_agreement.property_sale_agreement.on_sales_invoice_change",
    },
}

# Scheduled Tasks
# ---------------
scheduler_events = {
    "daily": [
        "real_estate.tasks.process_lease_expiries",
        "real_estate.tasks.check_booking_expiry",
        "real_estate.tasks.send_payment_reminders",
        "real_estate.tasks.update_project_statistics",
    ],
    "weekly": [
        "real_estate.tasks.send_collection_summary",
    ],
}

# Testing
# -------

# before_tests = "real_estate.install.before_tests"

# Overriding Methods
# ------------------------------
override_whitelisted_methods = {
    "real_estate.api.create_lead_from_portal": "real_estate.api.create_lead_from_portal",
}
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "real_estate.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["real_estate.utils.before_request"]
# after_request = ["real_estate.utils.after_request"]

# Job Events
# ----------
# before_job = ["real_estate.utils.before_job"]
# after_job = ["real_estate.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"real_estate.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }
