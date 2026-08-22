import frappe
from frappe.utils import nowdate, add_days, getdate


def process_lease_expiries():
    """Process expiring lease agreements"""
    from real_estate.real_estate.doctype.lease_agreement import lease_agreement
    lease_agreement.process_lease_expiries()


def check_booking_expiry():
    """Check and expire overdue bookings"""
    settings = frappe.get_single("Real Estate Settings")
    
    if not settings.auto_expire_bookings:
        return
    
    expired_bookings = frappe.get_all(
        "Unit Booking",
        filters={
            "status": "Active",
            "expiry_date": ["<", nowdate()],
            "converted_to_sale": 0,
            "docstatus": 1
        },
        fields=["name", "unit", "customer_name"]
    )
    
    for booking in expired_bookings:
        frappe.db.set_value("Unit Booking", booking.name, "status", "Expired")
        frappe.db.set_value("Property Unit", booking.unit, "status", "Available")
        frappe.db.set_value("Property Unit", booking.unit, "reserved_by", None)
        
        # Send notification if enabled
        if settings.send_booking_expiry_reminder:
            frappe.publish_realtime(
                event="booking_expired",
                message={"booking": booking.name, "customer": booking.customer_name}
            )
    
    if expired_bookings:
        frappe.db.commit()
    
    return len(expired_bookings)


def send_payment_reminders():
    """Send payment reminders for upcoming due dates to configured recipients"""
    settings = frappe.get_single("Real Estate Settings")
    
    if not settings.send_payment_reminders:
        return
    
    reminder_days = settings.payment_reminder_days or 7
    today = getdate(nowdate())
    reminder_date = add_days(today, reminder_days)
    
    # Get upcoming installments from Sales Invoice Payment Schedule
    upcoming_installments = frappe.db.sql("""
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
    """, {"today": today, "reminder_date": reminder_date}, as_dict=True)
    
    if not upcoming_installments:
        return 0
    
    # Get notification recipients from settings
    recipients = []
    for row in settings.notification_recipients:
        if row.user:
            recipients.append(row.user)
    
    if not recipients:
        return 0
    
    # Get linked cheques for these installments
    cheque_info = {}
    for inst in upcoming_installments:
        cheques = frappe.get_all("Cheque", 
            filters={
                "sales_invoice": inst.sales_invoice,
                "due_date": inst.due_date,
                "status": ["in", ["Draft", "Under Collection"]]
            },
            fields=["name", "cheque_number", "amount", "status", "bank_name"]
        )
        if cheques:
            cheque_info[inst.schedule_name] = cheques
    
    # Send system notifications to each recipient
    for user in recipients:
        for inst in upcoming_installments:
            days_until = (getdate(inst.due_date) - today).days
            
            # Build message
            cheque_links = ""
            if inst.schedule_name in cheque_info:
                cheque_list = cheque_info[inst.schedule_name]
                cheque_links = "<br>الشيكات المرتبطة:<br>" + "<br>".join([
                    f"• <a href='/app/cheque/{c.name}'>{c.cheque_number}</a> - {c.bank_name} - {frappe.format_value(c.amount, {'fieldtype': 'Currency'})}"
                    for c in cheque_list
                ])
            
            message = f"""
            <b>تذكير بموعد دفع قسط</b><br><br>
            <b>العميل:</b> {inst.customer_name}<br>
            <b>الوحدة:</b> {inst.property_unit or '-'}<br>
            <b>تاريخ الاستحقاق:</b> {frappe.format_value(inst.due_date, {'fieldtype': 'Date'})}<br>
            <b>المبلغ:</b> {frappe.format_value(inst.payment_amount, {'fieldtype': 'Currency'})}<br>
            <b>المتبقي:</b> {frappe.format_value(inst.schedule_outstanding, {'fieldtype': 'Currency'})}<br>
            <b>الأيام المتبقية:</b> {days_until} يوم<br>
            {cheque_links}
            """
            
            # Create notification
            notification = frappe.new_doc("Notification Log")
            notification.for_user = user
            notification.type = "Alert"
            notification.document_type = "Sales Invoice"
            notification.document_name = inst.sales_invoice
            notification.subject = f"تذكير: قسط مستحق خلال {days_until} يوم - {inst.customer_name}"
            notification.email_content = message
            notification.insert(ignore_permissions=True)
    
    # Send emails if enabled
    if settings.send_email_reminders:
        send_payment_reminder_emails(settings, upcoming_installments, cheque_info)
    
    frappe.db.commit()
    return len(upcoming_installments)


def send_payment_reminder_emails(settings, installments, cheque_info):
    """Send email reminders to configured recipients"""
    # Get recipient emails
    recipient_emails = []
    for row in settings.notification_recipients:
        if row.email:
            recipient_emails.append(row.email)
    
    if not recipient_emails:
        return
    
    today = getdate(nowdate())
    
    # Build email content
    rows_html = ""
    for inst in installments:
        days_until = (getdate(inst.due_date) - today).days
        cheque_list = cheque_info.get(inst.schedule_name, [])
        cheque_text = ", ".join([c.cheque_number for c in cheque_list]) if cheque_list else "-"
        
        rows_html += f"""
        <tr>
            <td style="padding: 8px; border: 1px solid #ddd;">{inst.customer_name}</td>
            <td style="padding: 8px; border: 1px solid #ddd;">{inst.property_unit or '-'}</td>
            <td style="padding: 8px; border: 1px solid #ddd;">{frappe.format_value(inst.due_date, {'fieldtype': 'Date'})}</td>
            <td style="padding: 8px; border: 1px solid #ddd;">{frappe.format_value(inst.payment_amount, {'fieldtype': 'Currency'})}</td>
            <td style="padding: 8px; border: 1px solid #ddd;">{days_until} يوم</td>
            <td style="padding: 8px; border: 1px solid #ddd;">{cheque_text}</td>
        </tr>
        """
    
    email_content = f"""
    <html dir="rtl">
    <body style="font-family: Arial, sans-serif;">
        <h2>تذكير بمواعيد الأقساط المستحقة</h2>
        <p>الأقساط التالية مستحقة خلال الـ {settings.payment_reminder_days} يوم القادمة:</p>
        
        <table style="border-collapse: collapse; width: 100%;">
            <thead>
                <tr style="background-color: #f2f2f2;">
                    <th style="padding: 8px; border: 1px solid #ddd;">العميل</th>
                    <th style="padding: 8px; border: 1px solid #ddd;">الوحدة</th>
                    <th style="padding: 8px; border: 1px solid #ddd;">تاريخ الاستحقاق</th>
                    <th style="padding: 8px; border: 1px solid #ddd;">المبلغ</th>
                    <th style="padding: 8px; border: 1px solid #ddd;">الأيام المتبقية</th>
                    <th style="padding: 8px; border: 1px solid #ddd;">الشيكات</th>
                </tr>
            </thead>
            <tbody>
                {rows_html}
            </tbody>
        </table>
        
        <p style="margin-top: 20px;">
            <a href="/app/query-report/Installment%20Tracker" style="background-color: #4CAF50; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">
                فتح تقرير الأقساط
            </a>
        </p>
    </body>
    </html>
    """
    
    try:
        frappe.sendmail(
            recipients=recipient_emails,
            subject=f"تذكير بمواعيد الأقساط - {frappe.format_value(today, {'fieldtype': 'Date'})}",
            message=email_content,
            now=True
        )
    except Exception as e:
        frappe.log_error(f"Failed to send payment reminder email: {str(e)}")


def update_project_statistics():
    """Update statistics for all real estate projects (using standard Project with is_real_estate_project=1)"""
    projects = frappe.get_all("Project", 
        filters={"is_real_estate_project": 1}, 
        fields=["name"]
    )
    
    for project in projects:
        try:
            update_single_project_statistics(project.name)
        except Exception as e:
            frappe.log_error(f"Error updating project {project.name}: {str(e)}")
    
    if projects:
        frappe.db.commit()
    
    return len(projects)


def update_single_project_statistics(project_name):
    """Update statistics for a single project"""
    # Get unit counts
    unit_stats = frappe.db.sql("""
        SELECT 
            COUNT(*) as total_units,
            SUM(CASE WHEN status IN ('Available', 'For Sale') THEN 1 ELSE 0 END) as available_units,
            SUM(CASE WHEN status IN ('Sold', 'Sold (Pending Handover)') THEN 1 ELSE 0 END) as sold_units,
            SUM(CASE WHEN status = 'Reserved' THEN 1 ELSE 0 END) as reserved_units,
            SUM(sale_price) as total_project_value
        FROM `tabProperty Unit`
        WHERE project = %s
    """, project_name, as_dict=True)[0]
    
    # Get financial stats from Sale Agreements
    financial_stats = frappe.db.sql("""
        SELECT 
            COALESCE(SUM(sale_price), 0) as total_sales_value
        FROM `tabProperty Sale Agreement`
        WHERE project = %s AND docstatus = 1
    """, project_name, as_dict=True)[0]
    
    # Get collected amount from Sales Invoices
    collected = frappe.db.sql("""
        SELECT COALESCE(SUM(grand_total - outstanding_amount), 0) as total_collected
        FROM `tabSales Invoice`
        WHERE project = %s AND docstatus = 1
    """, project_name, as_dict=True)[0]
    
    # Update project
    frappe.db.set_value("Project", project_name, {
        "total_units": unit_stats.total_units or 0,
        "available_units": unit_stats.available_units or 0,
        "sold_units": unit_stats.sold_units or 0,
        "reserved_units": unit_stats.reserved_units or 0,
        "total_project_value": unit_stats.total_project_value or 0,
        "total_sales_value": financial_stats.total_sales_value or 0,
        "total_collected": collected.total_collected or 0,
        "total_outstanding": (financial_stats.total_sales_value or 0) - (collected.total_collected or 0)
    }, update_modified=False)


def send_collection_summary():
    """Send weekly collection summary to sales managers"""
    from frappe.utils import get_first_day, get_last_day, formatdate
    
    today = getdate(nowdate())
    first_day = get_first_day(today)
    last_day = get_last_day(today)
    
    # Get collection summary
    summary = frappe.db.sql("""
        SELECT 
            p.name as project,
            p.project_name,
            COUNT(DISTINCT psa.name) as total_sales,
            SUM(psa.sale_price) as total_value,
            COALESCE(SUM(si.grand_total - si.outstanding_amount), 0) as total_collected,
            SUM(psa.sale_price) - COALESCE(SUM(si.grand_total - si.outstanding_amount), 0) as total_outstanding
        FROM `tabProject` p
        LEFT JOIN `tabProperty Sale Agreement` psa ON psa.project = p.name AND psa.docstatus = 1
        LEFT JOIN `tabSales Invoice` si ON si.project = p.name AND si.docstatus = 1
        WHERE p.is_real_estate_project = 1
        GROUP BY p.name
    """, as_dict=True)
    
    if not summary:
        return
    
    # Get sales managers
    managers = frappe.get_all(
        "User",
        filters={"role_profile_name": ["like", "%Sales Manager%"]},
        fields=["email"]
    )
    
    if managers:
        emails = [m.email for m in managers if m.email]
        if emails:
            try:
                frappe.sendmail(
                    recipients=emails,
                    subject=f"Weekly Collection Summary - {formatdate(today)}",
                    message=f"Weekly collection summary attached.",
                    attachments=[]
                )
            except Exception:
                pass


def send_handover_reminders():
    """Send reminders for upcoming handovers"""
    settings = frappe.get_single("Real Estate Settings")
    
    if not settings.send_handover_notifications:
        return
    
    reminder_date = add_days(nowdate(), settings.handover_notification_days or 30)
    
    upcoming_handovers = frappe.get_all(
        "Property Sale Agreement",
        filters={
            "status": "Pending Handover",
            "expected_handover_date": ["between", [nowdate(), reminder_date]],
            "docstatus": 1
        },
        fields=["name", "buyer", "buyer_name", "buyer_email", "property_unit", "expected_handover_date"]
    )
    
    for handover in upcoming_handovers:
        if handover.buyer_email:
            try:
                frappe.sendmail(
                    recipients=[handover.buyer_email],
                    subject=f"Upcoming Handover - {handover.property_unit}",
                    message=f"""
                    Dear {handover.buyer_name},
                    
                    We are pleased to inform you that the handover of your unit {handover.property_unit} 
                    is scheduled for {handover.expected_handover_date}.
                    
                    Please contact us for further details.
                    
                    Thank you.
                    """
                )
            except Exception:
                pass
    
    return len(upcoming_handovers)
