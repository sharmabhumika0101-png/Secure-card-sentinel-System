# ============================================================
# GMAIL FRAUD ALERT SYSTEM
# CUSTOMER-SPECIFIC + NOMINEE EMAIL FROM CSV / DATABASE
# + Nominee approval / rejection notifications
# + Credit limit decision notifications
# + Customer invitation emails
# + Admin new-request notifications
# + Customer KYC verification emails  (NEW)
# ============================================================

import os
import re
import smtplib

from email.message import EmailMessage
from dotenv import load_dotenv


# ============================================================
# LOAD ENVIRONMENT VARIABLES
# ============================================================

load_dotenv()


# ============================================================
# GMAIL CONFIGURATION
# ============================================================

GMAIL_SENDER = os.getenv("GMAIL_SENDER", "").strip()
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "").strip()


# ============================================================
# EMAIL VALIDATION
# ============================================================

def is_valid_email(email):
    if not email:
        return False
    email = str(email).strip()
    pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    return bool(re.match(pattern, email))


# ============================================================
# INTERNAL SMTP SENDER
# ============================================================

def _send_email(to_email, subject, body):
    """
    Internal helper — send an email via Gmail SMTP.
    Returns (True, message) on success, (False, message) on failure.
    """

    if not GMAIL_SENDER:
        return False, "GMAIL_SENDER is missing in .env"

    if not GMAIL_APP_PASSWORD:
        return False, "GMAIL_APP_PASSWORD is missing in .env"

    if not to_email:
        return False, "Recipient email is empty."

    if not is_valid_email(to_email):
        return False, f"Invalid recipient email: {to_email}"

    message = EmailMessage()
    message["From"] = GMAIL_SENDER
    message["To"] = to_email
    message["Subject"] = subject

    # Detect HTML body
    if "<html" in str(body).lower() or "<body" in str(body).lower():
        message.set_content("Please view this email in an HTML-capable client.")
        message.add_alternative(body, subtype="html")
    else:
        message.set_content(body)

    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as server:
            server.starttls()
            server.login(GMAIL_SENDER, GMAIL_APP_PASSWORD)
            server.send_message(message)
        return True, f"Email sent to {to_email}"

    except smtplib.SMTPAuthenticationError:
        return (
            False,
            "Gmail authentication failed. "
            "Check GMAIL_SENDER and GMAIL_APP_PASSWORD."
        )

    except smtplib.SMTPException as exc:
        return False, f"Gmail SMTP error: {exc}"

    except OSError as exc:
        return False, f"Could not connect to Gmail SMTP: {exc}"

    except Exception as exc:
        return False, f"Gmail sending failed: {exc}"


# ============================================================
# HELPER — FORMAT FRAUD REASONS
# ============================================================

def _format_reasons(fraud_reasons):
    if fraud_reasons is None:
        fraud_reasons = []
    if not isinstance(fraud_reasons, list):
        fraud_reasons = [str(fraud_reasons)]
    if fraud_reasons:
        return "\n".join(f"- {r}" for r in fraud_reasons)
    return "- Fraud detection rule triggered"


# ============================================================
# SEND CUSTOMER FRAUD ALERT
# ============================================================

def send_fraud_alert(transaction, combined_score, fraud_reasons=None):

    customer_email = str(transaction.get("email", "")).strip()

    if not customer_email:
        return False, "Customer email not found in transaction."

    customer_id = str(transaction.get("customer_id", "Unknown"))
    customer_name = str(transaction.get("name", "Customer"))
    transaction_id = str(transaction.get("transaction_id", "Unknown"))
    card_last4 = str(transaction.get("card_last4", "Unknown"))
    location = str(transaction.get("location", "Unknown"))
    transaction_time = str(transaction.get("transaction_time", "Unknown"))
    transaction_type = str(transaction.get("transaction_type", "Unknown"))

    try:
        amount = float(transaction.get("amount", 0))
    except (TypeError, ValueError):
        amount = 0.0

    try:
        risk_score = float(combined_score)
    except (TypeError, ValueError):
        risk_score = 0.0

    reasons_text = _format_reasons(fraud_reasons)

    subject = "FRAUD ALERT - Credit Card Transaction Detected"

    body = f"""
Dear {customer_name},

A potentially fraudulent credit card transaction
has been detected on your account.

--------------------------------------------------
FRAUD TRANSACTION DETAILS
--------------------------------------------------

Customer ID       : {customer_id}
Transaction ID    : {transaction_id}
Card              : ****{card_last4}
Amount            : ₹{amount:,.2f}
Location          : {location}
Transaction Time  : {transaction_time}
Transaction Type  : {transaction_type}

Risk Score        : {risk_score:.2f}/100
Status            : FRAUD DETECTED

--------------------------------------------------
WHY WAS THIS TRANSACTION FLAGGED?
--------------------------------------------------

{reasons_text}

--------------------------------------------------

If you did NOT make this transaction, please
contact your bank immediately.

For your security, do not share your OTP,
PIN, CVV, or complete card number with anyone.

This is an automated fraud detection alert.

Regards,

Credit Card Fraud Detection System
"""

    return _send_email(customer_email, subject, body)


# ============================================================
# SEND NOMINEE FRAUD ALERT
# ============================================================

def send_nominee_fraud_alert(transaction, combined_score, nominee,
                              fraud_reasons=None):

    nominee_email = str(nominee.get("nominee_email", "")).strip()

    if not nominee_email:
        return False, "Nominee email missing."

    nominee_name = str(nominee.get("nominee_name", "Nominee"))
    relationship = str(nominee.get("relationship", "Nominee"))

    customer_name = str(transaction.get("name", "Customer"))
    customer_id = str(transaction.get("customer_id", "Unknown"))
    transaction_id = str(transaction.get("transaction_id", "Unknown"))
    card_last4 = str(transaction.get("card_last4", "Unknown"))
    location = str(transaction.get("location", "Unknown"))
    transaction_time = str(transaction.get("transaction_time", "Unknown"))

    try:
        amount = float(transaction.get("amount", 0))
    except (TypeError, ValueError):
        amount = 0.0

    try:
        risk_score = float(combined_score)
    except (TypeError, ValueError):
        risk_score = 0.0

    reasons_text = _format_reasons(fraud_reasons)

    subject = f"FRAUD ALERT - Nominee Alert for {customer_name}"

    body = f"""
Dear {nominee_name},

You are registered as the {relationship} of
{customer_name} (Customer ID: {customer_id}).

A potentially fraudulent credit card transaction
has been detected on their account.

--------------------------------------------------
FRAUD TRANSACTION DETAILS
--------------------------------------------------

Customer Name     : {customer_name}
Customer ID       : {customer_id}
Transaction ID    : {transaction_id}
Card              : ****{card_last4}
Amount            : ₹{amount:,.2f}
Location          : {location}
Transaction Time  : {transaction_time}

Risk Score        : {risk_score:.2f}/100
Status            : FRAUD DETECTED

--------------------------------------------------
WHY WAS THIS TRANSACTION FLAGGED?
--------------------------------------------------

{reasons_text}

--------------------------------------------------

Please contact the cardholder immediately to
confirm whether this transaction was authorized.

If it was NOT authorized, advise them to contact
their bank without delay.

For security, never share OTP, PIN, CVV, or full
card numbers with anyone.

This is an automated fraud detection alert.

Regards,

Credit Card Fraud Detection System
"""

    return _send_email(nominee_email, subject, body)


# ============================================================
# USER ID + PASSWORD EMAIL (Signup confirmation)
# ============================================================

def send_userid_email(to_email, customer_name, user_id, password=""):

    to_email = str(to_email or "").strip()

    if not to_email:
        return False, "Recipient email is empty."

    if not is_valid_email(to_email):
        return False, f"Invalid recipient email: {to_email}"

    subject = "Your Credit Card Fraud Detection Portal Login Credentials"

    body = f"""
Dear {customer_name},

Welcome to the Credit Card Fraud Detection System.

Your account has been created successfully.

--------------------------------------------------
YOUR LOGIN CREDENTIALS
--------------------------------------------------

User ID  : {user_id}
Password : {password}

--------------------------------------------------

Please keep these credentials safe. You will need
both to log in.

SECURITY RECOMMENDATION
-----------------------
For your safety, we recommend changing your password
after your first login. Never share these credentials
with anyone.

If you did not create this account, please contact
support immediately.

Regards,

Credit Card Fraud Detection System
"""

    return _send_email(to_email, subject, body)


# ============================================================
# PASSWORD RESET EMAIL
# ============================================================

def send_password_reset_email(to_email, customer_name, user_id, new_password):

    to_email = str(to_email or "").strip()

    if not to_email:
        return False, "Recipient email is empty."

    if not is_valid_email(to_email):
        return False, f"Invalid recipient email: {to_email}"

    subject = "Your Password Has Been Reset - Fraud Detection Portal"

    body = f"""
Dear {customer_name},

Your password has been reset as requested.

--------------------------------------------------
YOUR NEW LOGIN CREDENTIALS
--------------------------------------------------

User ID       : {user_id}
New Password  : {new_password}

--------------------------------------------------

Please log in with this new password.

SECURITY RECOMMENDATION
-----------------------
For your safety, change this password immediately
after logging in. Never share your credentials
with anyone.

If you did NOT request this password reset, please
contact support immediately — someone may have
accessed your account.

Regards,

Credit Card Fraud Detection System
"""

    return _send_email(to_email, subject, body)


# ============================================================
# CHANGE-PASSWORD CONFIRMATION EMAIL
# ============================================================

def send_password_changed_email(to_email, customer_name, user_id):

    to_email = str(to_email or "").strip()

    if not to_email or not is_valid_email(to_email):
        return False, "Invalid recipient email."

    subject = "Your Password Was Changed - Fraud Detection Portal"

    body = f"""
Dear {customer_name},

Your password for the Credit Card Fraud Detection Portal
has been changed successfully.

--------------------------------------------------
ACCOUNT DETAILS
--------------------------------------------------

User ID : {user_id}
Time    : {__import__('datetime').datetime.utcnow().isoformat()} UTC

--------------------------------------------------

If you made this change, no further action is needed.

If you did NOT change your password, please reset it
immediately and contact support — someone may have
accessed your account.

Regards,

Credit Card Fraud Detection System
"""

    return _send_email(to_email, subject, body)


# ============================================================
# ADMIN NOTIFICATION EMAIL (generic)
# ============================================================

def send_admin_notice_email(to_email, subject, body_text):
    return _send_email(to_email, subject, body_text)


# ============================================================
# OTP EMAIL SENDERS  (signup + login)
# ============================================================

def send_signup_otp_email(to_email, customer_name, otp_code):
    to_email = str(to_email or "").strip()

    if not to_email or not is_valid_email(to_email):
        return False, "Invalid recipient email."

    subject = "SecureCard Sentinel — Verify Your Email (Signup OTP)"

    body = f"""
Dear {customer_name},

Thank you for registering with SecureCard Sentinel.

Your One-Time Password (OTP) to complete signup is:

        {otp_code}

This OTP is valid for 5 minutes.
Do not share it with anyone.

If you did not request this, please ignore this email.

— SecureCard Sentinel Security Team
"""

    return _send_email(to_email, subject, body)


def send_login_otp_email(to_email, customer_name, otp_code):
    to_email = str(to_email or "").strip()

    if not to_email or not is_valid_email(to_email):
        return False, "Invalid recipient email."

    subject = "SecureCard Sentinel — Login Verification Code"

    body = f"""
Dear {customer_name},

A login attempt was made to your SecureCard Sentinel account.

Your One-Time Password (OTP) is:

        {otp_code}

This OTP is valid for 5 minutes.
Do not share it with anyone.

If this wasn't you, change your password immediately.

— SecureCard Sentinel Security Team
"""

    return _send_email(to_email, subject, body)


# ============================================================
# NOMINEE APPROVAL NOTIFICATION
# ============================================================

def send_nominee_approval_email(customer_email, customer_name,
                                 nominee_name, nominee_email,
                                 relationship, action_type):
    """Send email when a nominee request is approved."""

    if not customer_email or not is_valid_email(customer_email):
        return False, "Invalid customer email."

    subject = f"✅ Nominee Request Approved — {nominee_name}"

    body = f"""
Dear {customer_name},

Your nominee change request has been APPROVED.

--------------------------------------------------
NOMINEE DETAILS
--------------------------------------------------

Action         : {action_type}
Nominee Name   : {nominee_name}
Nominee Email  : {nominee_email}
Relationship   : {relationship}

--------------------------------------------------

This nominee is now active and will receive alert
notifications for flagged transactions on your account.

Regards,

SecureCard Sentinel
"""

    return _send_email(customer_email, subject, body)


# ============================================================
# NOMINEE REJECTION NOTIFICATION
# ============================================================

def send_nominee_rejection_email(customer_email, customer_name,
                                  nominee_name, nominee_email,
                                  relationship, action_type, reason):
    """Send email when a nominee request is rejected."""

    if not customer_email or not is_valid_email(customer_email):
        return False, "Invalid customer email."

    subject = f"❌ Nominee Request Update — {nominee_name}"

    body = f"""
Dear {customer_name},

Your nominee change request was NOT APPROVED.

--------------------------------------------------
REQUEST DETAILS
--------------------------------------------------

Action         : {action_type}
Nominee Name   : {nominee_name}
Nominee Email  : {nominee_email}
Relationship   : {relationship}

Reason         : {reason}

--------------------------------------------------

If you have questions, please contact support.

Regards,

SecureCard Sentinel
"""

    return _send_email(customer_email, subject, body)


# ============================================================
# CREDIT LIMIT DECISION NOTIFICATION
# ============================================================

def send_credit_limit_decision_email(customer_email, customer_name,
                                      decision, request_type,
                                      old_limit, new_limit, reason):
    """Send email when a credit limit request is decided."""

    if not customer_email or not is_valid_email(customer_email):
        return False, "Invalid customer email."

    if decision == "APPROVED":
        icon = "✅"
        title = "Credit Limit Request Approved"
    else:
        icon = "❌"
        title = "Credit Limit Request Rejected"

    subject = f"{icon} {title}"

    body = f"""
Dear {customer_name},

Your credit limit {request_type.lower()} request has been
{decision.lower()}.

--------------------------------------------------
REQUEST DETAILS
--------------------------------------------------

Previous Limit   : ₹{old_limit:,.2f}
Requested Limit  : ₹{new_limit:,.2f}
Reason           : {reason}

--------------------------------------------------

Regards,

SecureCard Sentinel
"""

    return _send_email(customer_email, subject, body)


# ============================================================
# CUSTOMER INVITATION EMAIL
# ============================================================

def send_customer_invitation_email(customer_email, customer_name,
                                    customer_id, user_id, invite_token):
    """Send invitation email to a newly created customer."""

    if not customer_email or not is_valid_email(customer_email):
        return False, "Invalid customer email."

    # Base URL — change to your deployed domain in production.
    base_url = os.getenv("APP_BASE_URL", "http://localhost:8501").rstrip("/")

    activation_url = (
        f"{base_url}/?invitation_token={invite_token}"
        f"&invitation_email={customer_email}"
    )

    subject = "🎉 Welcome to SecureCard Sentinel — Activate Your Account"

    body = f"""
Dear {customer_name},

Your SecureCard Sentinel customer account has been created.

To activate your account, please click the link below:

{activation_url}

--------------------------------------------------
ACCOUNT DETAILS
--------------------------------------------------

Customer ID  : {customer_id}
User ID      : {user_id}
Email        : {customer_email}

--------------------------------------------------

During activation you will be asked to set a secure password.

If you did not expect this email, please ignore it.

Regards,

SecureCard Sentinel
"""

    return _send_email(customer_email, subject, body)


# ============================================================
# ADMIN NEW-REQUEST NOTIFICATION
# ============================================================

def send_admin_new_request_notification(admin_email, admin_name,
                                         request_type, customer_id,
                                         request_id, details):
    """Notify admin of a new pending request."""

    if not admin_email or not is_valid_email(admin_email):
        return False, "Invalid admin email."

    subject = f"🔔 New {request_type.title()} Request — {customer_id}"

    body = f"""
Dear {admin_name},

A new pending request requires your review.

--------------------------------------------------
REQUEST DETAILS
--------------------------------------------------

Request Type   : {request_type}
Request ID     : #{request_id}
Customer ID    : {customer_id}
Details        : {details}

--------------------------------------------------

Please log in to the Admin Panel to review and process
this request.

Regards,

SecureCard Sentinel
"""

    return _send_email(admin_email, subject, body)


# ============================================================
# CUSTOMER KYC EMAILS  (NEW — customer-level KYC)
# ============================================================

def send_kyc_request_email(customer_email, customer_name,
                            customer_id, kyc_url, expires_hours=24):
    """
    Send the secure KYC verification link to the customer.

    Parameters
    ----------
    customer_email : str
    customer_name  : str
    customer_id    : str
    kyc_url        : str   — the full URL with the raw token
    expires_hours  : int   — token validity window in hours

    Returns
    -------
    (ok: bool, message: str)
    """
    to_email = str(customer_email or "").strip()

    if not to_email or not is_valid_email(to_email):
        return False, "Invalid customer email."

    subject = "SecureCard Sentinel — Complete Your KYC Verification"

    body = f"""
Dear {customer_name},

To keep your account compliant and fully protected, please
complete your KYC (Know Your Customer) verification.

--------------------------------------------------
SECURE VERIFICATION LINK
--------------------------------------------------

{kyc_url}

--------------------------------------------------

This link is valid for {expires_hours} hours and can be
used only once.

For your security, never share this link with anyone.

If you did not expect this email, please contact support
immediately.

Regards,

SecureCard Sentinel Compliance Team
"""

    return _send_email(to_email, subject, body)


def send_kyc_submission_confirmation_email(
    customer_email, customer_name, request_id
):
    """
    Confirmation that the customer submitted the KYC form.
    """
    to_email = str(customer_email or "").strip()

    if not to_email or not is_valid_email(to_email):
        return False, "Invalid customer email."

    subject = "SecureCard Sentinel — KYC Application Received"

    body = f"""
Dear {customer_name},

Thank you. We have received your KYC application.

--------------------------------------------------
APPLICATION DETAILS
--------------------------------------------------

Request ID : {request_id}
Status     : Submitted

--------------------------------------------------

Our compliance team will review your submission.
You will be notified by email once a decision has
been made.

Regards,

SecureCard Sentinel Compliance Team
"""

    return _send_email(to_email, subject, body)


def send_kyc_approval_email(
    customer_email, customer_name, request_id
):
    """
    Approval notification after admin verifies the KYC.
    """
    to_email = str(customer_email or "").strip()

    if not to_email or not is_valid_email(to_email):
        return False, "Invalid customer email."

    subject = "SecureCard Sentinel — KYC Verified ✅"

    body = f"""
Dear {customer_name},

Great news — your KYC verification has been APPROVED.

--------------------------------------------------
APPLICATION DETAILS
--------------------------------------------------

Request ID : {request_id}
Status     : Verified

--------------------------------------------------

Your account is now fully verified. No further
action is required from you.

Thank you for helping us keep your account secure.

Regards,

SecureCard Sentinel Compliance Team
"""

    return _send_email(to_email, subject, body)


def send_kyc_rejection_email(
    customer_email, customer_name, request_id, reason
):
    """
    Rejection notification with the admin-provided reason.
    """
    to_email = str(customer_email or "").strip()

    if not to_email or not is_valid_email(to_email):
        return False, "Invalid customer email."

    subject = "SecureCard Sentinel — KYC Application Update"

    body = f"""
Dear {customer_name},

Your KYC application was NOT APPROVED at this time.

--------------------------------------------------
APPLICATION DETAILS
--------------------------------------------------

Request ID : {request_id}
Status     : Rejected
Reason     : {reason}

--------------------------------------------------

Please review the reason above. You may request a new
KYC link from our support team to submit a corrected
application.

If you have questions, please contact support.

Regards,

SecureCard Sentinel Compliance Team
"""

    return _send_email(to_email, subject, body)

# ============================================================
# HELPDESK EMAILS
# ============================================================

def send_help_ticket_created_email_customer(
    customer_email, customer_name, ticket_id, subject, category,
):
    """Notify customer that their help ticket was created."""
    safe_subject = html_escape(subject)
    safe_name = html_escape(customer_name or "Customer")
    html = f"""
    <html><body style="font-family:Arial,sans-serif;background:#f5f7fb;padding:24px;">
      <div style="max-width:600px;margin:0 auto;background:#ffffff;
                  border:1px solid #e6e9f0;border-radius:12px;padding:28px;">
        <h2 style="color:#1a1d29;margin:0 0 12px 0;">📨 Help Ticket Received</h2>
        <p style="color:#4a5263;line-height:1.6;">
          Hi {safe_name}, we've received your support request and will
          respond shortly.
        </p>
        <div style="background:#eef2ff;border:1px solid #d9dff2;
                    border-radius:10px;padding:16px;margin:18px 0;">
          <div style="font-size:11px;color:#7d8ba6;text-transform:uppercase;
                      letter-spacing:1.2px;">Ticket ID</div>
          <div style="font-size:20px;font-weight:800;color:#4f46e5;">
            {html_escape(ticket_id)}
          </div>
        </div>
        <table style="width:100%;font-size:13px;color:#4a5263;">
          <tr><td style="padding:6px 0;color:#7d8ba6;">Subject</td>
              <td style="padding:6px 0;">{safe_subject}</td></tr>
          <tr><td style="padding:6px 0;color:#7d8ba6;">Category</td>
              <td style="padding:6px 0;">{html_escape(category)}</td></tr>
        </table>
        <p style="font-size:12px;color:#7d8ba6;margin-top:24px;">
          You can track this ticket from the Help section of your dashboard.
        </p>
      </div>
    </body></html>
    """
    return _send_email(
        customer_email,
        f"[{ticket_id}] Help Ticket Received",
        html,
    )


def send_help_ticket_created_email_admin(
    admin_email, admin_name, ticket_id, customer_id,
    customer_name, subject, category, priority,
):
    """Notify admin about a new help ticket."""
    safe_subject = html_escape(subject)
    html = f"""
    <html><body style="font-family:Arial,sans-serif;background:#f5f7fb;padding:24px;">
      <div style="max-width:600px;margin:0 auto;background:#ffffff;
                  border:1px solid #fecaca;border-left:4px solid #dc2626;
                  border-radius:12px;padding:28px;">
        <h2 style="color:#dc2626;margin:0 0 12px 0;">🔔 New Help Ticket</h2>
        <p style="color:#4a5263;line-height:1.6;">
          A new help ticket has been raised and needs review.
        </p>
        <div style="background:#fef2f2;border:1px solid #fecaca;
                    border-radius:10px;padding:16px;margin:18px 0;">
          <div style="font-size:11px;color:#7d8ba6;text-transform:uppercase;
                      letter-spacing:1.2px;">Ticket ID</div>
          <div style="font-size:20px;font-weight:800;color:#dc2626;">
            {html_escape(ticket_id)}
          </div>
        </div>
        <table style="width:100%;font-size:13px;color:#4a5263;">
          <tr><td style="padding:6px 0;color:#7d8ba6;">Customer</td>
              <td style="padding:6px 0;">{html_escape(customer_name)}
                  ({html_escape(customer_id)})</td></tr>
          <tr><td style="padding:6px 0;color:#7d8ba6;">Subject</td>
              <td style="padding:6px 0;">{safe_subject}</td></tr>
          <tr><td style="padding:6px 0;color:#7d8ba6;">Category</td>
              <td style="padding:6px 0;">{html_escape(category)}</td></tr>
          <tr><td style="padding:6px 0;color:#7d8ba6;">Priority</td>
              <td style="padding:6px 0;">{html_escape(priority)}</td></tr>
        </table>
        <p style="font-size:12px;color:#7d8ba6;margin-top:24px;">
          Open the Admin Panel → Help Desk to respond.
        </p>
      </div>
    </body></html>
    """
    return _send_email(
        admin_email,
        f"[NEW TICKET] {ticket_id} — {subject}",
        html,
    )


def send_help_reply_email_customer(
    customer_email, customer_name, ticket_id, subject,
    admin_reply_snippet, new_status,
):
    """Notify customer about an admin reply."""
    safe_name = html_escape(customer_name or "Customer")
    safe_subject = html_escape(subject)
    snippet = html_escape(admin_reply_snippet or "")
    html = f"""
    <html><body style="font-family:Arial,sans-serif;background:#f5f7fb;padding:24px;">
      <div style="max-width:600px;margin:0 auto;background:#ffffff;
                  border:1px solid #a7f3d0;border-left:4px solid #059669;
                  border-radius:12px;padding:28px;">
        <h2 style="color:#059669;margin:0 0 12px 0;">✅ New Reply on Your Ticket</h2>
        <p style="color:#4a5263;line-height:1.6;">
          Hi {safe_name}, the support team has replied to your ticket
          <b>{html_escape(ticket_id)}</b>.
        </p>
        <div style="background:#f9fafb;border:1px solid #e6e9f0;
                    border-radius:10px;padding:16px;margin:18px 0;">
          <div style="font-size:11px;color:#7d8ba6;text-transform:uppercase;
                      letter-spacing:1.2px;margin-bottom:6px;">
            Subject
          </div>
          <div style="color:#1a1d29;font-weight:600;margin-bottom:12px;">
            {safe_subject}
          </div>
          <div style="font-size:11px;color:#7d8ba6;text-transform:uppercase;
                      letter-spacing:1.2px;margin-bottom:6px;">
            Latest Reply
          </div>
          <div style="color:#4a5263;white-space:pre-wrap;">{snippet}</div>
        </div>
        <p style="font-size:12px;color:#7d8ba6;">
          Current status: <b>{html_escape(new_status)}</b>
        </p>
        <p style="font-size:12px;color:#7d8ba6;margin-top:24px;">
          Sign in to the Help section to reply or close the ticket.
        </p>
      </div>
    </body></html>
    """
    return _send_email(
        customer_email,
        f"[{ticket_id}] Support replied to your ticket",
        html,
    )


def send_help_status_email_customer(
    customer_email, customer_name, ticket_id, subject,
    new_status, admin_note="",
):
    """Notify customer when admin resolves/closes/reopens."""
    safe_name = html_escape(customer_name or "Customer")
    safe_subject = html_escape(subject)
    note_html = (
        f"<div style='color:#4a5263;white-space:pre-wrap;'>{html_escape(admin_note)}</div>"
        if admin_note else ""
    )
    html = f"""
    <html><body style="font-family:Arial,sans-serif;background:#f5f7fb;padding:24px;">
      <div style="max-width:600px;margin:0 auto;background:#ffffff;
                  border:1px solid #e6e9f0;border-radius:12px;padding:28px;">
        <h2 style="color:#1a1d29;margin:0 0 12px 0;">
          📋 Ticket Status Update
        </h2>
        <p style="color:#4a5263;line-height:1.6;">
          Hi {safe_name}, your ticket <b>{html_escape(ticket_id)}</b>
          has been updated.
        </p>
        <div style="background:#eef2ff;border:1px solid #d9dff2;
                    border-radius:10px;padding:16px;margin:18px 0;">
          <div style="font-size:11px;color:#7d8ba6;text-transform:uppercase;
                      letter-spacing:1.2px;margin-bottom:6px;">
            New Status
          </div>
          <div style="font-size:20px;font-weight:800;color:#4f46e5;">
            {html_escape(new_status)}
          </div>
          <div style="font-size:12px;color:#7d8ba6;margin-top:10px;">
            Subject: {safe_subject}
          </div>
        </div>
        {note_html}
        <p style="font-size:12px;color:#7d8ba6;margin-top:24px;">
          Sign in to the Help section for full details.
        </p>
      </div>
    </body></html>
    """
    return _send_email(
        customer_email,
        f"[{ticket_id}] Status updated to {new_status}",
        html,
    )


# ============================================================
# CUSTOMER PROFILE UPDATE EMAILS (admin edits)
# ============================================================

def send_profile_update_email(
    customer_email,
    customer_name,
    customer_id,
    changed_fields,
    admin_name="Support Team",
):
    """
    Notify the customer that their profile was edited by admin.
    `changed_fields` is a list of dicts: {field, old, new}.
    """
    if not changed_fields:
        return True, "Nothing changed — no email sent."

    safe_name = html_escape(customer_name or "Customer")
    rows_html = ""
    for c in changed_fields:
        rows_html += (
            f"<tr>"
            f"<td style='padding:8px 12px;border-bottom:1px solid #e6e9f0;"
            f"color:#7d8ba6;text-transform:capitalize;'>"
            f"{html_escape(c['field'].replace('_', ' '))}</td>"
            f"<td style='padding:8px 12px;border-bottom:1px solid #e6e9f0;"
            f"color:#dc2626;font-family:monospace;'>"
            f"{html_escape(c['old'] or '—')}</td>"
            f"<td style='padding:8px 12px;border-bottom:1px solid #e6e9f0;"
            f"color:#059669;font-family:monospace;'>"
            f"{html_escape(c['new'] or '—')}</td>"
            f"</tr>"
        )

    html = f"""
    <html><body style="font-family:Arial,sans-serif;background:#f5f7fb;padding:24px;">
      <div style="max-width:640px;margin:0 auto;background:#ffffff;
                  border:1px solid #e6e9f0;border-radius:12px;padding:28px;">
        <h2 style="color:#1a1d29;margin:0 0 12px 0;">
          🔔 Your Profile Was Updated
        </h2>
        <p style="color:#4a5263;line-height:1.6;">
          Hi {safe_name}, the following details on your account
          <b>{html_escape(customer_id)}</b> were updated by
          <b>{html_escape(admin_name)}</b>. If you did not expect this,
          please contact support immediately.
        </p>
        <table style="width:100%;border-collapse:collapse;margin-top:18px;">
          <thead>
            <tr style="background:#f5f7fb;">
              <th style="text-align:left;padding:8px 12px;font-size:11px;
                         color:#7d8ba6;text-transform:uppercase;
                         letter-spacing:1.2px;">Field</th>
              <th style="text-align:left;padding:8px 12px;font-size:11px;
                         color:#7d8ba6;text-transform:uppercase;
                         letter-spacing:1.2px;">Old</th>
              <th style="text-align:left;padding:8px 12px;font-size:11px;
                         color:#7d8ba6;text-transform:uppercase;
                         letter-spacing:1.2px;">New</th>
            </tr>
          </thead>
          <tbody>
            {rows_html}
          </tbody>
        </table>
        <p style="font-size:12px;color:#7d8ba6;margin-top:24px;">
          For security, this email is sent automatically to the
          email on file.
        </p>
      </div>
    </body></html>
    """
    return _send_email(
        customer_email,
        f"[{customer_id}] Your account details were updated",
        html,
    )