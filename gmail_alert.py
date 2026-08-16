# ============================================================
# GMAIL FRAUD ALERT SYSTEM
# CUSTOMER-SPECIFIC EMAIL FROM CSV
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
GMAIL_APP_PASSWORD = os.getenv(
    "GMAIL_APP_PASSWORD",
    ""
).strip()


# ============================================================
# EMAIL VALIDATION
# ============================================================

def is_valid_email(email):
    """
    Check whether the customer email is valid.
    """

    if not email:
        return False

    email = str(email).strip()

    pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

    return bool(
        re.match(
            pattern,
            email
        )
    )


# ============================================================
# SEND FRAUD ALERT
# ============================================================

def send_fraud_alert(
    transaction,
    combined_score,
    fraud_reasons=None
):
    """
    Send a customer-specific fraud alert.

    The recipient is taken from:

        transaction["email"]

    The email value originates from the CSV email column.
    """

    # ========================================================
    # CHECK GMAIL SENDER
    # ========================================================

    if not GMAIL_SENDER:

        return (
            False,
            "GMAIL_SENDER is missing in .env"
        )


    # ========================================================
    # CHECK GMAIL APP PASSWORD
    # ========================================================

    if not GMAIL_APP_PASSWORD:

        return (
            False,
            "GMAIL_APP_PASSWORD is missing in .env"
        )


    # ========================================================
    # GET CUSTOMER EMAIL
    # ========================================================

    customer_email = str(
        transaction.get(
            "email",
            ""
        )
    ).strip()


    # ========================================================
    # CHECK CUSTOMER EMAIL
    # ========================================================

    if not customer_email:

        return (
            False,
            "Customer email not found in transaction."
        )


    if not is_valid_email(
        customer_email
    ):

        return (
            False,
            f"Invalid customer email: {customer_email}"
        )


    # ========================================================
    # CUSTOMER INFORMATION
    # ========================================================

    customer_id = str(
        transaction.get(
            "customer_id",
            "Unknown"
        )
    )


    customer_name = str(
        transaction.get(
            "name",
            "Customer"
        )
    )


    transaction_id = str(
        transaction.get(
            "transaction_id",
            "Unknown"
        )
    )


    card_last4 = str(
        transaction.get(
            "card_last4",
            "Unknown"
        )
    )


    location = str(
        transaction.get(
            "location",
            "Unknown"
        )
    )


    transaction_time = str(
        transaction.get(
            "transaction_time",
            "Unknown"
        )
    )


    transaction_type = str(
        transaction.get(
            "transaction_type",
            "Unknown"
        )
    )


    # ========================================================
    # AMOUNT
    # ========================================================

    try:

        amount = float(
            transaction.get(
                "amount",
                0
            )
        )

    except (TypeError, ValueError):

        amount = 0.0


    # ========================================================
    # RISK SCORE
    # ========================================================

    try:

        risk_score = float(
            combined_score
        )

    except (TypeError, ValueError):

        risk_score = 0.0


    # ========================================================
    # FRAUD REASONS
    # ========================================================

    if fraud_reasons is None:

        fraud_reasons = []


    if not isinstance(
        fraud_reasons,
        list
    ):

        fraud_reasons = [
            str(fraud_reasons)
        ]


    # ========================================================
    # FORMAT FRAUD REASONS
    # ========================================================

    if fraud_reasons:

        reasons_text = "\n".join(
            f"- {reason}"
            for reason in fraud_reasons
        )

    else:

        reasons_text = (
            "- Fraud detection rule triggered"
        )


    # ========================================================
    # EMAIL SUBJECT
    # ========================================================

    subject = (
        "FRAUD ALERT - Credit Card Transaction Detected"
    )


    # ========================================================
    # EMAIL BODY
    # ========================================================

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


    # ========================================================
    # CREATE EMAIL
    # ========================================================

    message = EmailMessage()

    message["From"] = GMAIL_SENDER

    message["To"] = customer_email

    message["Subject"] = subject

    message.set_content(
        body
    )


    # ========================================================
    # SEND EMAIL
    # ========================================================

    try:

        with smtplib.SMTP(
            "smtp.gmail.com",
            587,
            timeout=30
        ) as server:

            # Start secure connection
            server.starttls()

            # Login using Gmail App Password
            server.login(
                GMAIL_SENDER,
                GMAIL_APP_PASSWORD
            )

            # Send email
            server.send_message(
                message
            )


        return (
            True,
            f"Fraud alert sent successfully to {customer_email}"
        )


    # ========================================================
    # GMAIL AUTHENTICATION ERROR
    # ========================================================

    except smtplib.SMTPAuthenticationError:

        return (
            False,
            "Gmail authentication failed. "
            "Check GMAIL_SENDER and make sure "
            "GMAIL_APP_PASSWORD is a Gmail App Password."
        )


    # ========================================================
    # SMTP ERROR
    # ========================================================

    except smtplib.SMTPException as exc:

        return (
            False,
            f"Gmail SMTP error: {exc}"
        )


    # ========================================================
    # CONNECTION ERROR
    # ========================================================

    except OSError as exc:

        return (
            False,
            f"Could not connect to Gmail SMTP server: {exc}"
        )


    # ========================================================
    # GENERAL ERROR
    # ========================================================

    except Exception as exc:

        return (
            False,
            f"Gmail sending failed: {exc}"
        )