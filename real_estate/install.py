import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils.nestedset import get_root_of


def after_install():
    """Run after installation of the app"""
    create_custom_roles()
    create_default_unit_types()
    create_default_settings()
    create_real_estate_custom_fields()
    create_real_estate_accounts()
    create_real_estate_item_group()
    create_real_estate_items()
    create_payment_terms_templates()
    frappe.db.commit()


def before_install():
    """Run before installation of the app"""
    pass


def create_custom_roles():
    """Create custom roles for Real Estate module"""
    roles = [
        {"role_name": "Real Estate Manager", "desk_access": 1, "is_custom": 1},
        {"role_name": "Real Estate Sales", "desk_access": 1, "is_custom": 1},
        {"role_name": "Real Estate Agent", "desk_access": 1, "is_custom": 1},
        {"role_name": "Property Manager", "desk_access": 1, "is_custom": 1},
    ]

    for role in roles:
        if not frappe.db.exists("Role", role["role_name"]):
            doc = frappe.get_doc({"doctype": "Role", **role})
            doc.insert(ignore_permissions=True)


def create_default_unit_types():
    """Create default unit types"""
    unit_types = [
        {
            "type_name": "Apartment",
            "type_name_arabic": "شقة",
            "category": "Residential",
            "default_bedrooms": 2,
            "default_bathrooms": 2,
        },
        {
            "type_name": "Villa",
            "type_name_arabic": "فيلا",
            "category": "Residential",
            "default_bedrooms": 4,
            "default_bathrooms": 4,
        },
        {
            "type_name": "Townhouse",
            "type_name_arabic": "تاون هاوس",
            "category": "Residential",
            "default_bedrooms": 3,
            "default_bathrooms": 3,
        },
        {
            "type_name": "Penthouse",
            "type_name_arabic": "بنتهاوس",
            "category": "Residential",
            "default_bedrooms": 3,
            "default_bathrooms": 3,
        },
        {
            "type_name": "Studio",
            "type_name_arabic": "استوديو",
            "category": "Residential",
            "default_bedrooms": 0,
            "default_bathrooms": 1,
        },
        {
            "type_name": "Duplex",
            "type_name_arabic": "دوبلكس",
            "category": "Residential",
            "default_bedrooms": 4,
            "default_bathrooms": 3,
        },
        {
            "type_name": "Office",
            "type_name_arabic": "مكتب",
            "category": "Commercial",
            "default_bedrooms": 0,
            "default_bathrooms": 1,
        },
        {
            "type_name": "Retail Shop",
            "type_name_arabic": "محل تجاري",
            "category": "Commercial",
            "default_bedrooms": 0,
            "default_bathrooms": 1,
        },
        {
            "type_name": "Warehouse",
            "type_name_arabic": "مستودع",
            "category": "Industrial",
            "default_bedrooms": 0,
            "default_bathrooms": 1,
        },
        {
            "type_name": "Land",
            "type_name_arabic": "أرض",
            "category": "Land",
            "default_bedrooms": 0,
            "default_bathrooms": 0,
        },
    ]

    for unit_type in unit_types:
        if not frappe.db.exists("Unit Type", unit_type["type_name"]):
            doc = frappe.get_doc({"doctype": "Unit Type", **unit_type})
            doc.insert(ignore_permissions=True)


def create_default_settings():
    """Create default Real Estate Settings"""
    if not frappe.db.exists("Real Estate Settings", "Real Estate Settings"):
        settings = frappe.get_doc(
            {
                "doctype": "Real Estate Settings",
                "default_booking_validity_days": 30,
                "booking_amount_percentage": 5,
                "default_commission_percentage": 2,
                "vat_percentage": 15,
                "auto_expire_bookings": 1,
                "send_booking_expiry_reminder": 1,
                "send_payment_reminders": 1,
                "payment_reminder_days": 7,
                "auto_create_commission": 1,
                "auto_create_customer": 1,
            }
        )
        settings.insert(ignore_permissions=True)


def create_real_estate_custom_fields():
    """Create custom fields in standard ERPNext DocTypes for Real Estate integration"""

    custom_fields = {
        # Custom fields for Sales Invoice
        "Sales Invoice": [
            {
                "fieldname": "real_estate_section",
                "label": "Real Estate Details",
                "fieldtype": "Section Break",
                "insert_after": "is_debit_note",
                "collapsible": 1,
            },
            {
                "fieldname": "property_sale_agreement",
                "label": "Property Sale Agreement",
                "fieldtype": "Link",
                "options": "Property Sale Agreement",
                "insert_after": "real_estate_section",
                "description": "Related Property Sale Agreement",
            },
            {
                "fieldname": "property_unit",
                "label": "Property Unit",
                "fieldtype": "Link",
                "options": "Property Unit",
                "insert_after": "property_sale_agreement",
                "read_only": 1,
                "fetch_from": "property_sale_agreement.property_unit",
            },
            {
                "fieldname": "real_estate_project",
                "label": "Project",
                "fieldtype": "Link",
                "options": "Project",
                "insert_after": "property_unit",
                "read_only": 1,
                "fetch_from": "property_sale_agreement.project",
            },
            {
                "fieldname": "column_break_re",
                "fieldtype": "Column Break",
                "insert_after": "real_estate_project",
            },
            {
                "fieldname": "lease_agreement",
                "label": "Lease Agreement",
                "fieldtype": "Link",
                "options": "Lease Agreement",
                "insert_after": "column_break_re",
                "description": "Related Lease Agreement (for rent invoices)",
            },
            {
                "fieldname": "payment_type_re",
                "label": "Payment Type",
                "fieldtype": "Select",
                "options": "\nProperty Sale\nBooking\nDown Payment\nInstallment\nHandover\nPost Handover\nRent\nMaintenance\nOther",
                "insert_after": "lease_agreement",
            },
            {
                "fieldname": "installment_number",
                "label": "Installment Number",
                "fieldtype": "Int",
                "insert_after": "payment_type_re",
            },
        ],
        # Custom fields for Payment Entry
        "Payment Entry": [
            {
                "fieldname": "real_estate_section",
                "label": "Real Estate Details",
                "fieldtype": "Section Break",
                "insert_after": "remarks",
                "collapsible": 1,
            },
            {
                "fieldname": "property_sale_agreement",
                "label": "Property Sale Agreement",
                "fieldtype": "Link",
                "options": "Property Sale Agreement",
                "insert_after": "real_estate_section",
            },
            {
                "fieldname": "property_unit",
                "label": "Property Unit",
                "fieldtype": "Link",
                "options": "Property Unit",
                "insert_after": "property_sale_agreement",
                "read_only": 1,
                "fetch_from": "property_sale_agreement.property_unit",
            },
            {
                "fieldname": "column_break_re_pe",
                "fieldtype": "Column Break",
                "insert_after": "property_unit",
            },
            {
                "fieldname": "lease_agreement",
                "label": "Lease Agreement",
                "fieldtype": "Link",
                "options": "Lease Agreement",
                "insert_after": "column_break_re_pe",
            },
            {
                "fieldname": "payment_type_re",
                "label": "Payment Type",
                "fieldtype": "Select",
                "options": "\nBooking\nDown Payment\nInstallment\nHandover\nPost Handover\nRent\nSecurity Deposit\nOther",
                "insert_after": "lease_agreement",
            },
            {
                "fieldname": "cheque",
                "label": "Cheque",
                "fieldtype": "Link",
                "options": "Cheque",
                "insert_after": "payment_type_re",
                "description": "Linked cheque for this payment",
            },
            {
                "fieldname": "is_cheque_payment",
                "label": "Is Cheque Payment",
                "fieldtype": "Check",
                "insert_after": "cheque",
                "description": "Check if this payment is made by cheque",
            },
        ],
        # Custom fields for Customer
        "Customer": [
            {
                "fieldname": "real_estate_section",
                "label": "Real Estate Details",
                "fieldtype": "Section Break",
                "insert_after": "companies",
                "collapsible": 1,
            },
            {
                "fieldname": "is_real_estate_customer",
                "label": "Is Real Estate Customer",
                "fieldtype": "Check",
                "insert_after": "real_estate_section",
                "description": "Check if this customer is from Real Estate module",
            },
            {
                "fieldname": "id_type",
                "label": "ID Type",
                "fieldtype": "Select",
                "options": "\nNational ID\nPassport\nIqama\nCommercial Registration",
                "insert_after": "is_real_estate_customer",
            },
            {
                "fieldname": "id_number",
                "label": "ID Number",
                "fieldtype": "Data",
                "insert_after": "id_type",
            },
            {
                "fieldname": "column_break_re_cust",
                "fieldtype": "Column Break",
                "insert_after": "id_number",
            },
            {
                "fieldname": "nationality",
                "label": "Nationality",
                "fieldtype": "Link",
                "options": "Country",
                "insert_after": "column_break_re_cust",
            },
            {
                "fieldname": "source_booking",
                "label": "Source Booking",
                "fieldtype": "Link",
                "options": "Unit Booking",
                "insert_after": "nationality",
                "read_only": 1,
                "description": "The booking that created this customer",
            },
        ],
        # Custom fields for Journal Entry
        "Journal Entry": [
            {
                "fieldname": "real_estate_section",
                "label": "Real Estate Details",
                "fieldtype": "Section Break",
                "insert_after": "remark",
                "collapsible": 1,
            },
            {
                "fieldname": "property_sale_agreement",
                "label": "Property Sale Agreement",
                "fieldtype": "Link",
                "options": "Property Sale Agreement",
                "insert_after": "real_estate_section",
            },
            {
                "fieldname": "cheque",
                "label": "Cheque",
                "fieldtype": "Link",
                "options": "Cheque",
                "insert_after": "property_sale_agreement",
                "description": "Linked cheque for this journal entry",
            },
        ],
        # Custom fields for Project (Real Estate Integration)
        "Project": [
            {
                "fieldname": "real_estate_section",
                "label": "Real Estate Details",
                "fieldtype": "Section Break",
                "insert_after": "notes",
                "collapsible": 0,
            },
            {
                "fieldname": "is_real_estate_project",
                "label": "Is Real Estate Project",
                "fieldtype": "Check",
                "insert_after": "real_estate_section",
                "default": 0,
                "description": "Check if this is a real estate development project",
            },
            {
                "fieldname": "re_project_type",
                "label": "Project Type",
                "fieldtype": "Select",
                "options": "\nResidential\nCommercial\nMixed Use\nIndustrial\nLand Development",
                "insert_after": "is_real_estate_project",
                "depends_on": "is_real_estate_project",
            },
            {
                "fieldname": "developer",
                "label": "Developer",
                "fieldtype": "Link",
                "options": "Supplier",
                "insert_after": "re_project_type",
                "depends_on": "is_real_estate_project",
            },
            {
                "fieldname": "column_break_re_proj",
                "fieldtype": "Column Break",
                "insert_after": "developer",
            },
            {
                "fieldname": "location",
                "label": "Location/Address",
                "fieldtype": "Data",
                "insert_after": "column_break_re_proj",
                "depends_on": "is_real_estate_project",
            },
            {
                "fieldname": "city",
                "label": "City",
                "fieldtype": "Data",
                "insert_after": "location",
                "depends_on": "is_real_estate_project",
            },
            {
                "fieldname": "country",
                "label": "Country",
                "fieldtype": "Link",
                "options": "Country",
                "insert_after": "city",
                "depends_on": "is_real_estate_project",
            },
            {
                "fieldname": "re_units_section",
                "label": "Units Information",
                "fieldtype": "Section Break",
                "insert_after": "country",
                "depends_on": "is_real_estate_project",
            },
            {
                "fieldname": "total_units",
                "label": "Total Units",
                "fieldtype": "Int",
                "insert_after": "re_units_section",
                "read_only": 1,
                "description": "Auto-calculated from Property Units",
            },
            {
                "fieldname": "available_units",
                "label": "Available Units",
                "fieldtype": "Int",
                "insert_after": "total_units",
                "read_only": 1,
            },
            {
                "fieldname": "sold_units",
                "label": "Sold Units",
                "fieldtype": "Int",
                "insert_after": "available_units",
                "read_only": 1,
            },
            {
                "fieldname": "reserved_units",
                "label": "Reserved Units",
                "fieldtype": "Int",
                "insert_after": "sold_units",
                "read_only": 1,
            },
            {
                "fieldname": "column_break_re_units",
                "fieldtype": "Column Break",
                "insert_after": "reserved_units",
            },
            {
                "fieldname": "total_area",
                "label": "Total Land Area (sqm)",
                "fieldtype": "Float",
                "insert_after": "column_break_re_units",
                "precision": 2,
            },
            {
                "fieldname": "total_built_area",
                "label": "Total Built-up Area (sqm)",
                "fieldtype": "Float",
                "insert_after": "total_area",
                "precision": 2,
            },
            {
                "fieldname": "number_of_floors",
                "label": "Number of Floors",
                "fieldtype": "Int",
                "insert_after": "total_built_area",
            },
            {
                "fieldname": "number_of_buildings",
                "label": "Number of Buildings",
                "fieldtype": "Int",
                "insert_after": "number_of_floors",
            },
            {
                "fieldname": "re_financials_section",
                "label": "Financial Summary",
                "fieldtype": "Section Break",
                "insert_after": "number_of_buildings",
                "depends_on": "is_real_estate_project",
            },
            {
                "fieldname": "total_project_value",
                "label": "Total Project Value",
                "fieldtype": "Currency",
                "insert_after": "re_financials_section",
                "read_only": 1,
                "description": "Sum of all units sale prices",
            },
            {
                "fieldname": "total_sales_value",
                "label": "Total Sales Value",
                "fieldtype": "Currency",
                "insert_after": "total_project_value",
                "read_only": 1,
                "description": "Value of sold units",
            },
            {
                "fieldname": "total_collected",
                "label": "Total Collected",
                "fieldtype": "Currency",
                "insert_after": "total_sales_value",
                "read_only": 1,
            },
            {
                "fieldname": "column_break_re_fin",
                "fieldtype": "Column Break",
                "insert_after": "total_collected",
            },
            {
                "fieldname": "total_outstanding",
                "label": "Total Outstanding",
                "fieldtype": "Currency",
                "insert_after": "column_break_re_fin",
                "read_only": 1,
            },
            {
                "fieldname": "construction_progress",
                "label": "Construction Progress %",
                "fieldtype": "Percent",
                "insert_after": "total_outstanding",
            },
            {
                "fieldname": "expected_handover",
                "label": "Expected Handover Date",
                "fieldtype": "Date",
                "insert_after": "construction_progress",
            },
        ],
    }

    create_custom_fields(custom_fields, update=True)
    print("✅ Real Estate Custom Fields created successfully")


def create_real_estate_accounts():
    """Create income accounts for Real Estate"""
    # Get default company
    company = frappe.db.get_single_value("Global Defaults", "default_company")
    if not company:
        companies = frappe.get_all("Company", limit=1)
        if companies:
            company = companies[0].name

    if not company:
        print("⚠️ No company found, skipping account creation")
        return

    # Get the root income account
    root_income = frappe.db.get_value(
        "Account",
        {
            "company": company,
            "root_type": "Income",
            "is_group": 1,
            "parent_account": "",
        },
        "name",
    )

    if not root_income:
        # Try to find any income group
        root_income = frappe.db.get_value(
            "Account",
            {"company": company, "root_type": "Income", "is_group": 1},
            "name",
        )

    if not root_income:
        print("⚠️ No income account found, skipping account creation")
        return

    # Create Real Estate Income Group
    re_income_group = (
        f"Real Estate Income - {frappe.db.get_value('Company', company, 'abbr')}"
    )
    if not frappe.db.exists("Account", re_income_group):
        frappe.get_doc(
            {
                "doctype": "Account",
                "account_name": "Real Estate Income",
                "parent_account": root_income,
                "company": company,
                "is_group": 1,
                "root_type": "Income",
                "account_type": "",
            }
        ).insert(ignore_permissions=True)
        print(f"✅ Created account group: {re_income_group}")

    # Create sub-accounts
    accounts = [
        {"account_name": "Property Sales Income", "account_type": "Income Account"},
        {"account_name": "Booking Fees Income", "account_type": "Income Account"},
        {"account_name": "Rental Income", "account_type": "Income Account"},
        {"account_name": "Maintenance Income", "account_type": "Income Account"},
    ]

    for acc in accounts:
        acc_name = (
            f"{acc['account_name']} - {frappe.db.get_value('Company', company, 'abbr')}"
        )
        if not frappe.db.exists("Account", acc_name):
            frappe.get_doc(
                {
                    "doctype": "Account",
                    "account_name": acc["account_name"],
                    "parent_account": re_income_group,
                    "company": company,
                    "is_group": 0,
                    "root_type": "Income",
                    "account_type": acc["account_type"],
                }
            ).insert(ignore_permissions=True)
            print(f"✅ Created account: {acc_name}")

    print("✅ Real Estate Accounts created successfully")


# def create_real_estate_item_group():
#     """Create Item Group for Real Estate"""
#     if not frappe.db.exists("Item Group", "Real Estate"):
#         frappe.get_doc({
#             "doctype": "Item Group",
#             "item_group_name": "Real Estate",
#             "parent_item_group": "All Item Groups",
#             "is_group": 1
#         }).insert(ignore_permissions=True)
#         print("✅ Created Item Group: Real Estate")

#     # Sub-groups
#     sub_groups = ["Property Sales", "Rental Services", "Property Services"]
#     for sg in sub_groups:
#         if not frappe.db.exists("Item Group", sg):
#             frappe.get_doc({
#                 "doctype": "Item Group",
#                 "item_group_name": sg,
#                 "parent_item_group": "Real Estate",
#                 "is_group": 0
#             }).insert(ignore_permissions=True)
#             print(f"✅ Created Item Group: {sg}")


def create_real_estate_item_group():
    """Create Item Group for Real Estate in a localization-safe way."""

    root_item_group = get_root_of("Item Group")

    if not root_item_group:
        frappe.throw(
            "Could not determine the root Item Group. "
            "Please verify the ERPNext Item Group tree."
        )

    real_estate_group = "Real Estate"

    if not frappe.db.exists("Item Group", real_estate_group):
        doc = frappe.get_doc(
            {
                "doctype": "Item Group",
                "item_group_name": real_estate_group,
                "parent_item_group": root_item_group,
                "is_group": 1,
            }
        )
        doc.insert(ignore_permissions=True)

        real_estate_group = doc.name

        print(f"✅ Created Item Group: {real_estate_group} " f"under {root_item_group}")

    sub_groups = [
        "Property Sales",
        "Rental Services",
        "Property Services",
    ]

    for group_name in sub_groups:
        if not frappe.db.exists("Item Group", group_name):
            frappe.get_doc(
                {
                    "doctype": "Item Group",
                    "item_group_name": group_name,
                    "parent_item_group": real_estate_group,
                    "is_group": 0,
                }
            ).insert(ignore_permissions=True)

            print(f"✅ Created Item Group: {group_name}")


def create_real_estate_items():
    """Create service Items for Real Estate invoicing"""

    # Get default company for income account
    company = frappe.db.get_single_value("Global Defaults", "default_company")
    if not company:
        companies = frappe.get_all("Company", limit=1)
        if companies:
            company = companies[0].name

    abbr = frappe.db.get_value("Company", company, "abbr") if company else ""
    income_account = f"Property Sales Income - {abbr}" if abbr else None

    items = [
        {
            "item_code": "PROP-SALE",
            "item_name": "Property Unit Sale",
            "item_name_ar": "بيع وحدة عقارية",
            "description": "Sale of property unit (apartment, villa, office, etc.)",
            "item_group": "Property Sales",
            "stock_uom": "Nos",
            "is_stock_item": 0,
            "is_sales_item": 1,
            "is_service_item": 1,
            "income_account": income_account,
        },
        {
            "item_code": "PROP-BOOKING",
            "item_name": "Booking Fee",
            "item_name_ar": "رسوم حجز",
            "description": "Property booking/reservation fee",
            "item_group": "Property Sales",
            "stock_uom": "Nos",
            "is_stock_item": 0,
            "is_sales_item": 1,
            "is_service_item": 1,
            "income_account": income_account,
        },
        {
            "item_code": "PROP-DOWNPAY",
            "item_name": "Down Payment",
            "item_name_ar": "دفعة مقدمة",
            "description": "Property down payment",
            "item_group": "Property Sales",
            "stock_uom": "Nos",
            "is_stock_item": 0,
            "is_sales_item": 1,
            "is_service_item": 1,
            "income_account": income_account,
        },
        {
            "item_code": "PROP-INSTALLMENT",
            "item_name": "Installment Payment",
            "item_name_ar": "قسط",
            "description": "Property installment payment",
            "item_group": "Property Sales",
            "stock_uom": "Nos",
            "is_stock_item": 0,
            "is_sales_item": 1,
            "is_service_item": 1,
            "income_account": income_account,
        },
        {
            "item_code": "PROP-HANDOVER",
            "item_name": "Handover Payment",
            "item_name_ar": "دفعة التسليم",
            "description": "Payment due on property handover",
            "item_group": "Property Sales",
            "stock_uom": "Nos",
            "is_stock_item": 0,
            "is_sales_item": 1,
            "is_service_item": 1,
            "income_account": income_account,
        },
        {
            "item_code": "PROP-POSTHANDOVER",
            "item_name": "Post-Handover Payment",
            "item_name_ar": "دفعة ما بعد التسليم",
            "description": "Payment due after property handover",
            "item_group": "Property Sales",
            "stock_uom": "Nos",
            "is_stock_item": 0,
            "is_sales_item": 1,
            "is_service_item": 1,
            "income_account": income_account,
        },
        {
            "item_code": "RENT-INCOME",
            "item_name": "Rent Payment",
            "item_name_ar": "إيجار",
            "description": "Monthly/Annual rent payment",
            "item_group": "Rental Services",
            "stock_uom": "Nos",
            "is_stock_item": 0,
            "is_sales_item": 1,
            "is_service_item": 1,
            "income_account": f"Rental Income - {abbr}" if abbr else None,
        },
        {
            "item_code": "RENT-DEPOSIT",
            "item_name": "Security Deposit",
            "item_name_ar": "تأمين",
            "description": "Refundable security deposit",
            "item_group": "Rental Services",
            "stock_uom": "Nos",
            "is_stock_item": 0,
            "is_sales_item": 1,
            "is_service_item": 1,
        },
        {
            "item_code": "PROP-MAINTENANCE",
            "item_name": "Maintenance Fee",
            "item_name_ar": "رسوم صيانة",
            "description": "Property maintenance fee",
            "item_group": "Property Services",
            "stock_uom": "Nos",
            "is_stock_item": 0,
            "is_sales_item": 1,
            "is_service_item": 1,
            "income_account": f"Maintenance Income - {abbr}" if abbr else None,
        },
    ]

    for item_data in items:
        if not frappe.db.exists("Item", item_data["item_code"]):
            # Remove None values
            item_dict = {k: v for k, v in item_data.items() if v is not None}
            item_dict["doctype"] = "Item"

            try:
                frappe.get_doc(item_dict).insert(ignore_permissions=True)
                print(
                    f"✅ Created Item: {item_data['item_code']} - {item_data['item_name']}"
                )
            except Exception as e:
                print(f"⚠️ Could not create {item_data['item_code']}: {str(e)}")

    print("✅ Real Estate Items created successfully")


def create_payment_terms_templates():
    """Create Payment Terms Templates for Real Estate using ERPNext standard feature"""

    templates = [
        {
            "template_name": "Real Estate - Standard 50/50",
            "terms": [
                {
                    "payment_term": "Booking",
                    "invoice_portion": 5,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 0,
                },
                {
                    "payment_term": "Down Payment",
                    "invoice_portion": 15,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 30,
                },
                {
                    "payment_term": "Installment 1",
                    "invoice_portion": 10,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 180,
                },
                {
                    "payment_term": "Installment 2",
                    "invoice_portion": 10,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 360,
                },
                {
                    "payment_term": "Installment 3",
                    "invoice_portion": 10,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 540,
                },
                {
                    "payment_term": "Handover",
                    "invoice_portion": 50,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 720,
                },
            ],
        },
        {
            "template_name": "Real Estate - Post Handover 40/60",
            "terms": [
                {
                    "payment_term": "Booking",
                    "invoice_portion": 5,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 0,
                },
                {
                    "payment_term": "Down Payment",
                    "invoice_portion": 10,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 30,
                },
                {
                    "payment_term": "Construction 1",
                    "invoice_portion": 10,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 180,
                },
                {
                    "payment_term": "Construction 2",
                    "invoice_portion": 10,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 360,
                },
                {
                    "payment_term": "Construction 3",
                    "invoice_portion": 5,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 540,
                },
                {
                    "payment_term": "Handover",
                    "invoice_portion": 20,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 720,
                },
                {
                    "payment_term": "Post Handover 1",
                    "invoice_portion": 10,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 1080,
                },
                {
                    "payment_term": "Post Handover 2",
                    "invoice_portion": 10,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 1440,
                },
                {
                    "payment_term": "Post Handover 3",
                    "invoice_portion": 10,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 1800,
                },
                {
                    "payment_term": "Final Payment",
                    "invoice_portion": 10,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 2160,
                },
            ],
        },
        {
            "template_name": "Real Estate - Full Payment",
            "terms": [
                {
                    "payment_term": "Full Payment",
                    "invoice_portion": 100,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 0,
                },
            ],
        },
        {
            "template_name": "Real Estate - 30/70",
            "terms": [
                {
                    "payment_term": "Booking",
                    "invoice_portion": 5,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 0,
                },
                {
                    "payment_term": "Down Payment",
                    "invoice_portion": 25,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 30,
                },
                {
                    "payment_term": "Handover",
                    "invoice_portion": 70,
                    "due_date_based_on": "Day(s) after invoice date",
                    "credit_days": 720,
                },
            ],
        },
    ]

    for template_data in templates:
        template_name = template_data["template_name"]

        if frappe.db.exists("Payment Terms Template", template_name):
            continue

        # First, create Payment Terms if they don't exist
        for term in template_data["terms"]:
            term_name = term["payment_term"]
            if not frappe.db.exists("Payment Term", term_name):
                frappe.get_doc(
                    {
                        "doctype": "Payment Term",
                        "payment_term_name": term_name,
                        "invoice_portion": term["invoice_portion"],
                        "due_date_based_on": term["due_date_based_on"],
                        "credit_days": term["credit_days"],
                    }
                ).insert(ignore_permissions=True)
                print(f"✅ Created Payment Term: {term_name}")

        # Create the Payment Terms Template
        template_doc = frappe.get_doc(
            {
                "doctype": "Payment Terms Template",
                "template_name": template_name,
                "terms": [
                    {
                        "payment_term": term["payment_term"],
                        "invoice_portion": term["invoice_portion"],
                        "due_date_based_on": term["due_date_based_on"],
                        "credit_days": term["credit_days"],
                    }
                    for term in template_data["terms"]
                ],
            }
        )
        template_doc.insert(ignore_permissions=True)
        print(f"✅ Created Payment Terms Template: {template_name}")

    print("✅ Payment Terms Templates created successfully")
