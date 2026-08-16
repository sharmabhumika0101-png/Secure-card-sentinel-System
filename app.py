# ============================================================
# CREDIT CARD FRAUD DETECTION SYSTEM
# ============================================================

import time

import pandas as pd
import streamlit as st


from config import (
    CSV_FILE,
    RULE_WEIGHT,
    ML_WEIGHT,
    LEGITIMATE_THRESHOLD,
    REVIEW_THRESHOLD
)


from customer_profile import (
    load_transactions,
    get_all_customer_profiles
)


from fraud_rules import (
    analyze_transaction
)


from fraud_model import (
    train_model,
    load_model,
    predict_transaction
)


from transaction_generator import (
    generate_transaction
)


from database import (
    initialize_database,
    save_transaction,
    get_recent_transactions,
    get_statistics
)


from gmail_alert import (
    send_fraud_alert
)


# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="Credit Card Fraud Detection",
    page_icon="💳",
    layout="wide"
)


# ============================================================
# INITIALIZE DATABASE
# ============================================================

initialize_database()


# ============================================================
# SESSION STATE
# ============================================================

if "monitoring_active" not in st.session_state:
    st.session_state.monitoring_active = False

if "last_transaction" not in st.session_state:
    st.session_state.last_transaction = None

if "last_result" not in st.session_state:
    st.session_state.last_result = None


# ============================================================
# LOAD DATA
# ============================================================

@st.cache_data
def load_data():

    return load_transactions(
        CSV_FILE
    )


# ============================================================
# LOAD / TRAIN MODEL
# ============================================================

@st.cache_resource
def load_or_train_model():

    df = load_data()

    model = load_model()

    if model is None:

        model = train_model(
            df
        )

    return model


# ============================================================
# GET CUSTOMER EMAIL
# ============================================================

def get_customer_email(
    df,
    customer_id
):
    """
    Get the email address belonging to a customer_id.

    The email is taken directly from the CSV.
    """

    if "email" not in df.columns:
        return ""

    customer_rows = df[
        df["customer_id"].astype(str).str.strip()
        == str(customer_id).strip()
    ]

    if customer_rows.empty:
        return ""

    email = str(
        customer_rows.iloc[0]["email"]
    ).strip()

    if email.lower() in [
        "",
        "nan",
        "none",
        "null"
    ]:
        return ""

    return email


# ============================================================
# GET COMPLETE CUSTOMER DETAILS
# ============================================================

def get_customer_row(
    df,
    customer_id
):
    """
    Get the first CSV row belonging to the customer.
    """

    customer_rows = df[
        df["customer_id"].astype(str).str.strip()
        == str(customer_id).strip()
    ]

    if customer_rows.empty:
        return None

    return customer_rows.iloc[0]


# ============================================================
# ADD CUSTOMER EMAIL TO TRANSACTION
# ============================================================

def attach_customer_information(
    transaction,
    df
):
    """
    Automatically attach customer-specific information
    from the CSV to a generated transaction.
    """

    customer_id = str(
        transaction.get(
            "customer_id",
            ""
        )
    ).strip()

    customer_row = get_customer_row(
        df,
        customer_id
    )

    if customer_row is None:
        transaction["email"] = ""
        return transaction

    # --------------------------------------------------------
    # Customer email
    # --------------------------------------------------------

    transaction["email"] = get_customer_email(
        df,
        customer_id
    )

    # --------------------------------------------------------
    # Customer name
    # --------------------------------------------------------

    if not transaction.get("name"):
        transaction["name"] = str(
            customer_row.get(
                "name",
                ""
            )
        )

    # --------------------------------------------------------
    # Card last 4
    # --------------------------------------------------------

    if not transaction.get("card_last4"):
        transaction["card_last4"] = str(
            customer_row.get(
                "card_last4",
                ""
            )
        )

    # --------------------------------------------------------
    # Phone
    # --------------------------------------------------------

    if not transaction.get("phone"):
        transaction["phone"] = str(
            customer_row.get(
                "phone",
                ""
            )
        )

    # --------------------------------------------------------
    # Usual location
    # --------------------------------------------------------

    if not transaction.get("usual_location"):
        transaction["usual_location"] = str(
            customer_row.get(
                "usual_location",
                ""
            )
        )

    return transaction


# ============================================================
# FINAL FRAUD DECISION
# ============================================================

def determine_final_status(
    rule_result,
    combined_score
):

    rule_score = float(
        rule_result.get(
            "rule_score",
            0
        )
    )

    location_mismatch = bool(
        rule_result.get(
            "location_mismatch",
            False
        )
    )

    unusual_hour = bool(
        rule_result.get(
            "unusual_hour",
            False
        )
    )

    velocity_count = int(
        rule_result.get(
            "velocity_count",
            0
        )
    )

    amount_score = float(
        rule_result.get(
            "amount_score",
            0
        )
    )

    location_score = float(
        rule_result.get(
            "location_score",
            0
        )
    )

    time_score = float(
        rule_result.get(
            "time_score",
            0
        )
    )

    velocity_score = float(
        rule_result.get(
            "velocity_score",
            0
        )
    )


    # ========================================================
    # FRAUD REASONS
    # ========================================================

    fraud_reasons = []


    if location_mismatch:

        fraud_reasons.append(
            "Location mismatch detected"
        )


    if unusual_hour:

        fraud_reasons.append(
            "Unusual transaction hour detected"
        )


    if amount_score > 0:

        fraud_reasons.append(
            "Unusual transaction amount detected"
        )


    if velocity_score > 0 or velocity_count > 0:

        fraud_reasons.append(
            "High transaction velocity detected"
        )


    if location_score > 0 and not location_mismatch:

        fraud_reasons.append(
            "Location risk detected"
        )


    if time_score > 0 and not unusual_hour:

        fraud_reasons.append(
            "Time-based risk detected"
        )


    # ========================================================
    # RULE OVERRIDE
    # ========================================================
    #
    # ANY triggered fraud rule means FRAUD.
    #
    # This ensures that a location mismatch,
    # unusual time, high amount, etc. cannot be
    # incorrectly approved.
    # ========================================================

    if rule_score > 0:

        if not fraud_reasons:

            fraud_reasons.append(
                "Fraud detection rule triggered"
            )

        return (
            "FRAUD",
            fraud_reasons
        )


    # ========================================================
    # ML / COMBINED SCORE
    # ========================================================

    if combined_score > REVIEW_THRESHOLD:

        fraud_reasons.append(
            "Combined ML and rule risk is above fraud threshold"
        )

        return (
            "FRAUD",
            fraud_reasons
        )


    # ========================================================
    # REVIEW
    # ========================================================

    elif combined_score > LEGITIMATE_THRESHOLD:

        return (
            "REVIEW",
            [
                "Transaction requires manual review"
            ]
        )


    # ========================================================
    # LEGITIMATE
    # ========================================================

    else:

        return (
            "LEGITIMATE",
            []
        )


# ============================================================
# SEND FRAUD EMAIL
# ============================================================

def send_customer_fraud_email(
    transaction,
    combined_score
):
    """
    Send fraud email ONLY when a valid customer email exists.

    The recipient comes from:
        transaction["email"]
    """

    email = str(
        transaction.get(
            "email",
            ""
        )
    ).strip()


    # --------------------------------------------------------
    # No email
    # --------------------------------------------------------

    if not email:

        return (
            False,
            "Customer email not found."
        )


    # --------------------------------------------------------
    # Send email
    # --------------------------------------------------------

    try:

        alert_sent, alert_message = (
            send_fraud_alert(
                transaction,
                combined_score
            )
        )

        return (
            alert_sent,
            alert_message
        )

    except Exception as exc:

        return (
            False,
            str(exc)
        )


# ============================================================
# LOAD CSV
# ============================================================

try:

    df = load_data()

except Exception as exc:

    st.error(
        f"Unable to load CSV: {exc}"
    )

    st.stop()


# ============================================================
# CLEAN CUSTOMER ID
# ============================================================

if "customer_id" not in df.columns:

    st.error(
        "❌ 'customer_id' column is missing from CSV."
    )

    st.stop()


df["customer_id"] = (
    df["customer_id"]
    .astype(str)
    .str.strip()
)


# ============================================================
# CLEAN EMAIL COLUMN
# ============================================================

if "email" not in df.columns:

    st.error(
        "❌ 'email' column is missing from customer_spending.csv."
    )

    st.info(
        "Add an email column to your CSV."
    )

    st.stop()


df["email"] = (
    df["email"]
    .astype(str)
    .str.strip()
)


# ============================================================
# CUSTOMER PROFILES
# ============================================================

profiles = get_all_customer_profiles(
    df
)


# ============================================================
# LOAD MODEL
# ============================================================

try:

    model = load_or_train_model()

except Exception as exc:

    st.error(
        f"Unable to train/load Random Forest: {exc}"
    )

    st.stop()


# ============================================================
# PAGE TITLE
# ============================================================

st.title(
    "💳 Credit Card Fraud Detection System"
)

st.caption(
    "Customer-Specific Fraud Detection + "
    "Rule-Based Analysis + Random Forest + "
    "Real-Time Transaction Monitoring + "
    "Customer-Specific Gmail Alerts"
)


# ============================================================
# SIDEBAR
# ============================================================

st.sidebar.title(
    "⚙️ Fraud Detection Settings"
)

st.sidebar.write(
    "Customer-specific fraud detection"
)

st.sidebar.metric(
    "Customers",
    df["customer_id"].nunique()
)

st.sidebar.metric(
    "Historical Transactions",
    len(df)
)

st.sidebar.markdown(
    """
### Risk Thresholds

🟢 **0–30** → Legitimate

🟡 **31–70** → Review

🔴 **>70** → Fraud

### Rule Override

🚨 **Any triggered fraud rule → Fraud**

### Gmail Alerts

📧 Fraud alerts are sent to the
email address belonging to the
detected customer.
"""
)

st.sidebar.divider()


if st.session_state.monitoring_active:

    st.sidebar.success(
        "🟢 Live monitoring is ACTIVE"
    )

else:

    st.sidebar.warning(
        "🔴 Live monitoring is STOPPED"
    )


# ============================================================
# DASHBOARD STATISTICS
# ============================================================

stats = get_statistics()

col1, col2, col3, col4 = st.columns(4)


with col1:

    st.metric(
        "Total Transactions",
        stats["total"]
    )


with col2:

    st.metric(
        "🚨 Fraud Detected",
        stats["fraud"]
    )


with col3:

    st.metric(
        "✅ Legitimate",
        stats["legitimate"]
    )


with col4:

    st.metric(
        "📧 Alerts Sent",
        stats["alerts"]
    )


# ============================================================
# CUSTOMER PROFILES
# ============================================================

st.divider()

with st.expander(
    "👤 View Customer Spending Profiles"
):

    profile_df = pd.DataFrame(
        list(profiles.values())
    )

    if not profile_df.empty:

        display_columns = [

            "customer_id",
            "name",
            "email",
            "phone",
            "min_amount",
            "avg_amount",
            "max_amount",
            "profile_location",
            "usual_start_hour",
            "usual_end_hour"

        ]

        available_columns = [

            c
            for c in display_columns
            if c in profile_df.columns

        ]

        profile_display = profile_df[
            available_columns
        ].copy()

        profile_display = profile_display.astype(str)

        st.dataframe(
            profile_display,
            width="stretch"
        )


# ============================================================
# MANUAL TRANSACTION TEST
# ============================================================

st.divider()

st.header(
    "🧪 Manual Transaction Test"
)


customer_options = list(
    profiles.keys()
)


selected_customer = st.selectbox(
    "Customer",
    customer_options
)


selected_profile = profiles[
    selected_customer
]


# ============================================================
# CUSTOMER EMAIL
# ============================================================

selected_customer_email = get_customer_email(
    df,
    selected_customer
)


if selected_customer_email:

    st.info(
        f"📧 Customer Alert Email: "
        f"{selected_customer_email}"
    )

else:

    st.error(
        "❌ No email address found for this customer."
    )


# ============================================================
# AMOUNT
# ============================================================

amount = st.number_input(
    "Transaction Amount (₹)",
    min_value=1.0,
    value=float(
        selected_profile["avg_amount"]
    ),
    step=100.0
)


# ============================================================
# LOCATION
# ============================================================

location_options = [

    selected_profile["profile_location"],
    "Mumbai",
    "Delhi",
    "Pune",
    "Bangalore",
    "Chennai",
    "Hyderabad",
    "Kolkata",
    "London",
    "New York",
    "Dubai",
    "Singapore"

]


location_options = list(
    dict.fromkeys(
        location_options
    )
)


selected_location = st.selectbox(
    "Transaction Location",
    location_options
)


# ============================================================
# TRANSACTION HOUR
# ============================================================

manual_hour = st.slider(
    "Transaction Hour",
    0,
    23,
    int(
        selected_profile[
            "usual_start_hour"
        ]
    )
)


# ============================================================
# MANUAL ANALYSIS
# ============================================================

if st.button(
    "🔍 Analyze Manual Transaction",
    width="stretch"
):

    transaction_time = pd.Timestamp.now()

    transaction_time = transaction_time.replace(
        hour=manual_hour,
        minute=0,
        second=0,
        microsecond=0
    )


    customer_row = get_customer_row(
        df,
        selected_customer
    )


    if customer_row is None:

        st.error(
            "Customer not found."
        )

        st.stop()


    # ========================================================
    # CREATE TRANSACTION
    # ========================================================

    transaction = {

        "transaction_id":
            "MANUAL-"
            + pd.Timestamp.now().strftime(
                "%Y%m%d%H%M%S"
            ),

        "customer_id":
            selected_customer,

        "name":
            str(
                customer_row["name"]
            ),

        "card_last4":
            str(
                customer_row["card_last4"]
            ),

        "phone":
            str(
                customer_row["phone"]
            ),

        "email":
            selected_customer_email,

        "usual_location":
            selected_profile[
                "profile_location"
            ],

        "transaction_time":
            transaction_time,

        "amount":
            float(amount),

        "location":
            selected_location,

        "transaction_type":
            "MANUAL_TEST",

        "is_fraud":
            0
    }


    # ========================================================
    # RULE ANALYSIS
    # ========================================================

    rule_result = analyze_transaction(
        transaction,
        selected_profile,
        df
    )


    # ========================================================
    # ML ANALYSIS
    # ========================================================

    ml_result = predict_transaction(
        model,
        transaction,
        selected_profile,
        rule_result
    )


    # ========================================================
    # COMBINED SCORE
    # ========================================================

    combined_score = (

        float(
            rule_result["rule_score"]
        )
        * RULE_WEIGHT

        +

        float(
            ml_result["ml_probability"]
        )
        * ML_WEIGHT

    )


    # ========================================================
    # FINAL DECISION
    # ========================================================

    final_status, fraud_reasons = (
        determine_final_status(
            rule_result,
            combined_score
        )
    )


    # ========================================================
    # SAVE SESSION RESULT
    # ========================================================

    st.session_state.last_transaction = transaction

    st.session_state.last_result = final_status


    # ========================================================
    # RESULT
    # ========================================================

    st.subheader(
        "🤖 Fraud Analysis"
    )


    c1, c2, c3 = st.columns(3)


    with c1:

        st.metric(
            "Rule Score",
            f"{float(rule_result['rule_score']):.2f}/100"
        )


    with c2:

        st.metric(
            "ML Probability",
            f"{float(ml_result['ml_probability']):.2f}%"
        )


    with c3:

        st.metric(
            "Combined Risk",
            f"{float(combined_score):.2f}/100"
        )


    st.subheader(
        "🚨 Fraud Detection Result"
    )


    if final_status == "FRAUD":

        st.error(
            "FRAUD DETECTED"
        )


    elif final_status == "REVIEW":

        st.warning(
            "SUSPICIOUS TRANSACTION"
        )


    else:

        st.success(
            "TRANSACTION APPROVED"
        )


    # ========================================================
    # DETAILS
    # ========================================================

    st.write(
        "### 🔎 Detection Details"
    )


    details = {

        "Customer ID":
            str(selected_customer),

        "Customer Name":
            str(transaction["name"]),

        "Customer Email":
            selected_customer_email,

        "Current Amount":
            f"₹{amount:,.2f}",

        "Customer Average":
            f"₹{selected_profile['avg_amount']:,.2f}",

        "Customer Maximum":
            f"₹{selected_profile['max_amount']:,.2f}",

        "Amount Ratio":
            f"{float(rule_result['amount_ratio']):.2f}x",

        "Maximum Ratio":
            f"{float(rule_result['max_amount_ratio']):.2f}x",

        "Transaction Location":
            selected_location,

        "Usual Location":
            selected_profile["profile_location"],

        "Location Mismatch":
            "Yes"
            if rule_result["location_mismatch"]
            else "No",

        "Unusual Hour":
            "Yes"
            if rule_result["unusual_hour"]
            else "No",

        "Velocity Count":
            rule_result["velocity_count"]

    }


    st.json(
        details
    )


    # ========================================================
    # FRAUD REASONS
    # ========================================================

    if fraud_reasons:

        st.write(
            "### 🔍 Why Was This Transaction Flagged?"
        )

        for reason in fraud_reasons:

            st.write(
                f"🔴 {reason}"
            )


    # ========================================================
    # CUSTOMER-SPECIFIC GMAIL ALERT
    # ========================================================

    alert_sent = False


    if final_status == "FRAUD":

        # ----------------------------------------------------
        # Email exists
        # ----------------------------------------------------

        if transaction.get("email"):

            alert_sent, alert_message = (
                send_customer_fraud_email(
                    transaction,
                    combined_score
                )
            )


            if alert_sent:

                st.success(
                    f"📧 Gmail fraud alert sent to "
                    f"{transaction['email']}"
                )

            else:

                st.warning(
                    "📧 Gmail alert could not be sent."
                )

                st.code(
                    str(alert_message)
                )

        # ----------------------------------------------------
        # Email missing
        # ----------------------------------------------------

        else:

            st.error(
                "❌ Fraud detected, but customer email "
                "was not found."
            )


    # ========================================================
    # SAVE TRANSACTION
    # ========================================================

    save_transaction(
        transaction,
        rule_result,
        ml_result,
        combined_score,
        final_status,
        alert_sent
    )


    st.success(
        "💾 Transaction saved to database."
    )


# ============================================================
# AUTOMATIC TRANSACTION MONITORING
# ============================================================

st.divider()

st.header(
    "🔴 Automatic Transaction Monitor"
)


# ============================================================
# START / STOP
# ============================================================

start_col, stop_col, status_col = st.columns(3)


with start_col:

    if st.button(
        "▶️ START MONITORING",
        width="stretch"
    ):

        st.session_state.monitoring_active = True

        st.rerun()


with stop_col:

    if st.button(
        "⏹️ STOP MONITORING",
        width="stretch"
    ):

        st.session_state.monitoring_active = False

        st.rerun()


with status_col:

    if st.session_state.monitoring_active:

        st.success(
            "🟢 MONITORING ACTIVE"
        )

    else:

        st.warning(
            "🔴 MONITORING STOPPED"
        )


# ============================================================
# LIVE MONITORING
# ============================================================

if st.session_state.monitoring_active:

    st.subheader(
        "💳 Live Generated Transaction"
    )


    # ========================================================
    # GENERATE TRANSACTION
    # ========================================================

    transaction = generate_transaction(
        df,
        profiles
    )


    # ========================================================
    # ATTACH CUSTOMER INFORMATION
    # ========================================================

    transaction = attach_customer_information(
        transaction,
        df
    )


    customer_id = str(
        transaction["customer_id"]
    ).strip()


    if customer_id not in profiles:

        st.error(
            f"Customer profile not found for {customer_id}"
        )

        st.session_state.monitoring_active = False

        st.stop()


    profile = profiles[
        customer_id
    ]


    # ========================================================
    # DISPLAY CUSTOMER EMAIL
    # ========================================================

    if transaction.get("email"):

        st.info(
            f"📧 Alert Email: {transaction['email']}"
        )

    else:

        st.warning(
            "⚠️ No email address found for this customer."
        )


    # ========================================================
    # RULE ANALYSIS
    # ========================================================

    rule_result = analyze_transaction(
        transaction,
        profile,
        df
    )


    # ========================================================
    # ML ANALYSIS
    # ========================================================

    ml_result = predict_transaction(
        model,
        transaction,
        profile,
        rule_result
    )


    # ========================================================
    # COMBINED SCORE
    # ========================================================

    combined_score = (

        float(
            rule_result["rule_score"]
        )
        * RULE_WEIGHT

        +

        float(
            ml_result["ml_probability"]
        )
        * ML_WEIGHT

    )


    # ========================================================
    # FINAL DECISION
    # ========================================================

    final_status, fraud_reasons = (
        determine_final_status(
            rule_result,
            combined_score
        )
    )


    # ========================================================
    # TRANSACTION INFORMATION
    # ========================================================

    st.write(
        f"**Transaction ID:** "
        f"{transaction['transaction_id']}"
    )

    st.write(
        f"**Customer:** "
        f"{transaction['name']}"
    )

    st.write(
        f"**Customer ID:** "
        f"{transaction['customer_id']}"
    )

    st.write(
        f"**Customer Email:** "
        f"{transaction.get('email', 'Not available')}"
    )

    st.write(
        f"**Card:** "
        f"****{transaction['card_last4']}"
    )

    st.write(
        f"**Amount:** "
        f"₹{transaction['amount']:,.2f}"
    )

    st.write(
        f"**Location:** "
        f"{transaction['location']}"
    )

    st.write(
        f"**Transaction Time:** "
        f"{transaction['transaction_time']}"
    )


    st.divider()


    # ========================================================
    # RISK METRICS
    # ========================================================

    c1, c2, c3, c4 = st.columns(4)


    with c1:

        st.metric(
            "Rule Score",
            f"{float(rule_result['rule_score']):.2f}/100"
        )


    with c2:

        st.metric(
            "ML Probability",
            f"{float(ml_result['ml_probability']):.2f}%"
        )


    with c3:

        st.metric(
            "Combined Risk",
            f"{float(combined_score):.2f}/100"
        )


    with c4:

        st.metric(
            "Decision",
            final_status
        )


    # ========================================================
    # DETECTION PARAMETERS
    # ========================================================

    st.subheader(
        "🔍 Detection Parameters"
    )


    d1, d2, d3, d4 = st.columns(4)


    with d1:

        st.metric(
            "Amount Score",
            float(
                rule_result["amount_score"]
            )
        )


    with d2:

        st.metric(
            "Location Score",
            float(
                rule_result["location_score"]
            )
        )


    with d3:

        st.metric(
            "Time Score",
            float(
                rule_result["time_score"]
            )
        )


    with d4:

        st.metric(
            "Velocity Score",
            float(
                rule_result["velocity_score"]
            )
        )


    st.write(
        f"Amount Ratio: "
        f"**{float(rule_result['amount_ratio']):.2f}x**"
    )


    st.write(
        f"Maximum Amount Ratio: "
        f"**{float(rule_result['max_amount_ratio']):.2f}x**"
    )


    st.write(
        f"Transactions in Velocity Window: "
        f"**{rule_result['velocity_count']}**"
    )


    # ========================================================
    # FRAUD REASONS
    # ========================================================

    if fraud_reasons:

        st.subheader(
            "🚨 Fraud Detection Reasons"
        )

        for reason in fraud_reasons:

            st.write(
                f"🔴 {reason}"
            )


    # ========================================================
    # FRAUD DECISION + CUSTOMER EMAIL
    # ========================================================

    alert_sent = False


    if final_status == "FRAUD":

        st.error(
            "FRAUD DETECTED"
        )


        # ----------------------------------------------------
        # CUSTOMER EMAIL FOUND
        # ----------------------------------------------------

        if transaction.get("email"):

            alert_sent, alert_message = (
                send_customer_fraud_email(
                    transaction,
                    combined_score
                )
            )


            if alert_sent:

                st.success(
                    f"📧 Gmail fraud alert sent to "
                    f"{transaction['email']}"
                )

            else:

                st.warning(
                    "📧 Gmail alert could not be sent."
                )

                st.code(
                    str(alert_message)
                )


        # ----------------------------------------------------
        # CUSTOMER EMAIL NOT FOUND
        # ----------------------------------------------------

        else:

            st.error(
                "❌ Customer email not found. "
                "Gmail alert was not sent."
            )


    elif final_status == "REVIEW":

        st.warning(
            "⚠️ SUSPICIOUS TRANSACTION — MANUAL REVIEW"
        )


    else:

        st.success(
            "✅ TRANSACTION APPROVED"
        )


    # ========================================================
    # SAVE
    # ========================================================

    save_transaction(
        transaction,
        rule_result,
        ml_result,
        combined_score,
        final_status,
        alert_sent
    )


    st.success(
        "💾 Transaction saved to database."
    )


    # ========================================================
    # MONITORING MESSAGE
    # ========================================================

    st.info(
        "🔄 Monitoring is active. "
        "A new transaction will be generated "
        "automatically every 2 seconds."
    )


    time.sleep(2)


    if st.session_state.monitoring_active:

        st.rerun()


# ============================================================
# RECENT TRANSACTIONS
# ============================================================

st.divider()

st.header(
    "📊 Recent Transactions"
)


recent = get_recent_transactions(
    30
)


if not recent.empty:

    columns = [

        "transaction_id",
        "customer_id",
        "amount",
        "location",
        "rule_score",
        "ml_probability",
        "combined_score",
        "final_status",
        "alert_sent"

    ]


    available = [

        c
        for c in columns
        if c in recent.columns

    ]


    recent_display = recent[
        available
    ].copy()


    recent_display = recent_display.astype(str)


    st.dataframe(
        recent_display,
        width="stretch"
    )


else:

    st.info(
        "No transactions recorded yet."
    )