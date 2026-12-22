# ============================================================
# CREDIT CARD FRAUD DETECTION SYSTEM
# + Premium fintech UI (glassmorphism, soft gradients, elegant
#   cards, smooth hover effects, refined typography & spacing)
# + All fraud logic, DB, auth, and features unchanged
# + NEW: Admin can onboard brand-new customers from the Admin Panel
# + FIX: "❓ Help" button moved next to "🚪 Logout"
# + FIX: "Ask Sentinel" chat input text is now black (readable)
# + REMOVED: KYC status card removed from customer Overview
# + FIX: Admin panels for Nominee / Credit Limit / Transaction
#   requests now show ALL requests (pending + approved + rejected
#   + cancelled) with filters, KPIs, search, and full audit trail.
# ============================================================
import os
import time
from datetime import datetime, timedelta, timezone, date

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from chatbot.engine import chat_completion

from config import (
    CSV_FILE,
    RULE_WEIGHT,
    ML_WEIGHT,
    LEGITIMATE_THRESHOLD,
    REVIEW_THRESHOLD,
    STRONG_RULE_OVERRIDE_THRESHOLD,
)

from customer_profile import (
    load_transactions,
    get_all_customer_profiles
)

from fraud_rules import analyze_transaction

from fraud_model import (
    train_model,
    load_model,
    predict_transaction
)

from transaction_generator import generate_transaction

from database import (
    initialize_database,
    save_transaction,
    get_recent_transactions,
    get_filtered_transactions,
    get_statistics,
    add_nominee,
    get_nominees,
    get_all_nominees,
    delete_nominee,
    delete_nominee_by_email,
    get_nominee_by_id,
    set_nominee_alert_enabled,
    get_nominee_alert_events,
    validate_authority_split,
    set_nominee_share,
    get_alerts_for_customer,
    set_merchant_flag,
    get_merchant_flags,
    log_alert,
    ALERT_CATEGORIES,
    DEFAULT_ALERT_PREFS,
    get_nominee_alert_preferences,
    set_nominee_alert_category,
    get_nominee_alert_category_events,
    get_nominees_with_preferences,
    GOVT_ID_TYPES,
    TXN_REQUEST_TYPES,
    create_transaction_request,
    get_transaction_request,
    list_transaction_requests_for_customer,
    list_pending_transaction_requests,
    list_all_transaction_requests,
    approve_transaction_request,
    reject_transaction_request,
    get_transaction_request_events,
    get_transaction_by_id,
    find_pending_transaction_request_duplicate,
)

from gmail_alert import (
    send_fraud_alert,
    send_userid_email,
    send_password_reset_email,
    send_password_changed_email,
    send_signup_otp_email,
    send_login_otp_email,
    send_nominee_approval_email,
    send_nominee_rejection_email,
    send_admin_new_request_notification,
    send_credit_limit_decision_email,
    send_kyc_request_email,
    send_kyc_submission_confirmation_email,
    send_kyc_approval_email,
    send_kyc_rejection_email,
    send_help_ticket_created_email_customer,
    send_help_ticket_created_email_admin,
    send_help_reply_email_customer,
    send_help_status_email_customer,
    send_profile_update_email,
)

from nominee_alert import notify_nominees

from auth import (
    initialize_auth_db,
    enforce_admin_policy,
    signup_user,
    authenticate,
    reset_password,
    change_password,
    password_strength,
    is_strong_enough,
    get_alert_preferences,
    update_alert_preferences,
    get_all_users,
    set_user_active,
    unlock_user,
    set_user_role,
    is_primary_admin_customer,
    ADMIN_CUSTOMER_ID,
    activate_pending_user,
    delete_pending_user,
    get_user_by_id,
)

from otp_auth import (
    initialize_otp_db,
    create_otp,
    verify_otp,
    can_resend,
    clear_otps,
    OTP_EXPIRY_MINUTES,
)

from credit_limit import (
    initialize_credit_limit_db,
    get_current_limit,
    set_current_limit,
    evaluate_eligibility,
    create_request,
    get_requests_for_customer,
    get_pending_requests,
    get_all_requests,
    approve_request,
    reject_request,
    cancel_request,
    DEFAULT_CREDIT_LIMIT,
    MIN_CREDIT_LIMIT,
    MAX_CREDIT_LIMIT,
    MIN_INCREASE_STEP,
    MIN_DECREASE_STEP,
)

from card_controls import (
    initialize_card_controls_db,
    BLOCK_REASONS,
    INTL_ALLOWED_REGIONS,
    get_card_state,
    is_card_blocked,
    is_domestic_enabled,
    is_international_enabled,
    block_card,
    unblock_card,
    set_domestic_enabled,
    set_international_enabled,
    get_card_control_events,
)

from nominee_approval import (
    initialize_nominee_approval_db,
    create_nominee_request,
    get_pending_nominee_requests,
    get_nominee_requests_for_customer,
    get_all_nominee_requests,
    approve_nominee_request,
    reject_nominee_request,
    cancel_nominee_request,
    get_approved_nominees,
    find_pending_duplicate,
    has_any_pending_request,
)

from travel_mode import (
    initialize_travel_mode_db,
    activate_travel_mode,
    deactivate_travel_mode,
    get_travel_mode,
    is_travel_mode_active,
    get_all_active_travel_modes,
    get_travel_history,
    evaluate_travel_context,
)

from kyc_verification import (
    initialize_kyc_db,
    create_kyc_request,
    validate_kyc_token,
    submit_kyc_application,
    get_latest_kyc_per_customer,
    get_kyc_summary,
    get_kyc_by_request_id,
    get_kyc_by_customer_id,
    mark_under_review,
    approve_kyc,
    reject_kyc,
    get_customer_kyc_status,
    get_kyc_audit_history,
    KYC_NOT_REQUESTED,
    KYC_PENDING,
    KYC_SUBMITTED,
    KYC_UNDER_REVIEW,
    KYC_VERIFIED,
    KYC_REJECTED,
    KYC_EXPIRED,
    ALL_KYC_STATUSES,
    KYC_TOKEN_EXPIRY_HOURS,
)

from helpdesk import (
    initialize_helpdesk_db,
    HELP_CATEGORIES,
    HELP_PRIORITIES,
    HELP_STATUSES,
    create_help_ticket,
    get_ticket,
    list_tickets_for_customer,
    list_all_tickets,
    get_ticket_counts,
    get_ticket_messages,
    get_ticket_events,
    add_ticket_message,
    update_ticket_status,
    set_ticket_priority,
    set_ticket_rating,
)

from customer_admin import (
    initialize_customer_admin_db,
    EDITABLE_FIELDS as CUSTOMER_EDITABLE_FIELDS,
    get_override,
    get_all_overrides,
    save_override,
    get_profile_audit,
    apply_overrides_to_dataframe,
    create_new_customer,
    customer_id_exists,
)


# ============================================================
# NOMINEE AUTHORITY CONSTANTS
# ============================================================

MAX_NOMINEES = 2

TRAVEL_MARKERS = (
    "✈️",
    "travel mode",
    "declared travel",
    "authorized location",
)


def _is_travel_reason(reason_text):
    low = str(reason_text).lower()
    return any(m in low for m in TRAVEL_MARKERS)


def _strip_travel_reasons(reasons):
    if not reasons:
        return []
    return [str(r) for r in reasons if not _is_travel_reason(r)]


def html_escape_for_display(text):
    """Minimal HTML escape for user-provided text rendered as HTML."""
    if text is None:
        return ""
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="SecureCard Sentinel — Fraud Detection",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ============================================================
# HIDE STREAMLIT AUTO-NAV
# ============================================================

st.markdown(
    """
    <style>
        [data-testid="stSidebarNav"] { display: none !important; }
        [data-testid="stSidebarNavItems"] { display: none !important; }
        [data-testid="stSidebarNavSeparator"] { display: none !important; }
        .stDeployButton { display: none !important; }
        [data-testid="stToolbar"] {
            visibility: visible !important;
            display: flex !important;
        }
    </style>
    """,
    unsafe_allow_html=True
)


# ============================================================
# GLOBAL PREMIUM FINTECH THEME
# ============================================================

st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=Plus+Jakarta+Sans:wght@500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

        :root {
            --bg-base: #f5f3ee;
            --ink-900: #0f1326;
            --ink-700: #2a3040;
            --ink-500: #6b7386;
            --ink-400: #8b93a6;
            --line: #e6e2d8;
            --line-soft: #efece5;
            --paper: rgba(255, 253, 248, 0.86);
            --paper-solid: #fffdf8;
            --brand: #4c5bd4;
            --brand-2: #6d5cf5;
            --brand-ink: #293b91;
            --mint: #10b981;
            --rose: #e2483c;
            --amber: #d98a1a;
            --shadow-sm: 0 1px 2px rgba(24,22,15,0.04), 0 2px 6px rgba(24,22,15,0.03);
            --shadow-md: 0 6px 18px rgba(30,27,18,0.06), 0 2px 6px rgba(30,27,18,0.04);
            --shadow-lg: 0 18px 48px rgba(35,30,20,0.10), 0 6px 16px rgba(35,30,20,0.05);
        }

        html, body, [class*="css"] {
            font-family: 'Inter', 'Plus Jakarta Sans', -apple-system,
                         BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
            -webkit-font-smoothing: antialiased;
            text-rendering: optimizeLegibility;
        }

        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {
            background:
                radial-gradient(900px 600px at 8% -5%, rgba(109,92,245,0.10), transparent 60%),
                radial-gradient(900px 700px at 100% 5%, rgba(16,185,129,0.07), transparent 55%),
                radial-gradient(700px 500px at 50% 100%, rgba(76,91,212,0.06), transparent 60%),
                linear-gradient(135deg, #f7f4ee 0%, #f2efe8 100%) !important;
        }
        .stApp::before {
            content: "";
            position: fixed;
            inset: 0;
            pointer-events: none;
            background-image: radial-gradient(rgba(76,91,212,0.05) 1px, transparent 1px);
            background-size: 26px 26px;
            opacity: 0.55;
            z-index: 0;
        }

        .block-container {
            padding-top: 1.3rem !important;
            padding-bottom: 3rem !important;
            max-width: 1360px !important;
            position: relative;
            z-index: 1;
        }

        section[data-testid="stSidebar"] {
            background:
                radial-gradient(600px 300px at 20% 0%, rgba(109,92,245,0.30), transparent 60%),
                linear-gradient(180deg, #222b63 0%, #18204e 55%, #10173a 100%) !important;
            border-right: 1px solid rgba(255,255,255,0.06) !important;
            box-shadow: inset -1px 0 0 rgba(255,255,255,0.03);
        }
        section[data-testid="stSidebar"] > div { background: transparent !important; }
        section[data-testid="stSidebar"] * { color: #eef0ff; }
        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
        section[data-testid="stSidebar"] label,
        section[data-testid="stCaptionContainer"] { color: #e2e6ff !important; }

        section[data-testid="stSidebar"] .stButton > button {
            color: #eef0ff !important;
            background: rgba(255,255,255,0.05) !important;
            border: 1px solid rgba(255,255,255,0.08) !important;
            border-radius: 11px !important;
            font-size: 13px !important;
            font-weight: 600 !important;
            min-height: 42px !important;
            padding: 9px 14px !important;
            transition: transform .18s ease, background .18s ease,
                        border-color .18s ease, box-shadow .18s ease !important;
        }
        section[data-testid="stSidebar"] .stButton > button:hover {
            background: linear-gradient(90deg, #5a67e6, #6d5cf5) !important;
            border-color: rgba(255,255,255,0.24) !important;
            color: #ffffff !important;
            transform: translateX(3px);
            box-shadow: 0 8px 22px rgba(76,91,212,0.35);
        }

        /* ── Sidebar chat input: BLACK text on light background ── */
        section[data-testid="stSidebar"] [data-testid="stChatInput"] textarea,
        section[data-testid="stSidebar"] [data-testid="stChatInput"] input,
        section[data-testid="stSidebar"] textarea {
            color: #000000 !important;
            background: #ffffff !important;
            border: 1px solid rgba(255,255,255,0.20) !important;
            caret-color: #000000 !important;
        }
        section[data-testid="stSidebar"] [data-testid="stChatInput"] textarea::placeholder,
        section[data-testid="stSidebar"] [data-testid="stChatInput"] input::placeholder,
        section[data-testid="stSidebar"] textarea::placeholder {
            color: #6b7280 !important;
            opacity: 1 !important;
        }

        /* Chat message bubbles inside the sidebar */
        section[data-testid="stSidebar"] [data-testid="stChatMessage"] {
            background: #ffffff !important;
            border-radius: 12px !important;
            border: 1px solid rgba(255,255,255,0.15) !important;
            margin-bottom: 6px !important;
        }
        section[data-testid="stSidebar"] [data-testid="stChatMessage"] *,
        section[data-testid="stSidebar"] [data-testid="stChatMessage"] p,
        section[data-testid="stSidebar"] [data-testid="stChatMessage"] div,
        section[data-testid="stSidebar"] [data-testid="stChatMessage"] span {
            color: #000000 !important;
        }

        h1, h2, h3, h4, h5, h6 {
            color: var(--ink-900) !important;
            font-family: 'Plus Jakarta Sans', 'Inter', sans-serif !important;
            letter-spacing: -0.4px;
            font-weight: 800 !important;
        }
        p, span, div, label { color: var(--ink-700); }
        a { color: var(--brand); text-decoration: none; }
        a:hover { text-decoration: underline; }

        .top-nav {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 16px 24px;
            background: linear-gradient(180deg, rgba(255,253,248,0.92), rgba(255,253,248,0.78)) !important;
            border: 1px solid rgba(230,226,216,0.9);
            border-radius: 18px;
            margin-bottom: 26px;
            box-shadow: var(--shadow-md);
            backdrop-filter: blur(14px) saturate(1.05);
            -webkit-backdrop-filter: blur(14px) saturate(1.05);
        }
        .top-nav-left { display: flex; align-items: center; gap: 14px; }
        .top-nav-logo {
            width: 42px; height: 42px;
            border-radius: 12px;
            background: linear-gradient(135deg, #6d5cf5 0%, #4c5bd4 50%, #293b91 100%);
            display: flex; align-items: center; justify-content: center;
            color: white; font-size: 19px; font-weight: 800;
            box-shadow: 0 8px 20px rgba(76,91,212,0.35);
        }
        .top-nav-brand {
            font-family: 'Plus Jakarta Sans', sans-serif;
            font-size: 18px; font-weight: 800;
            color: var(--ink-900); line-height: 1.1;
            letter-spacing: -0.3px;
        }
        .top-nav-sub { font-size: 11px; color: var(--ink-400); margin-top: 3px; font-weight: 500; }
        .top-nav-right { display: flex; align-items: center; gap: 12px; }
        .user-chip {
            display: inline-flex; align-items: center; gap: 10px;
            padding: 7px 15px; border-radius: 24px;
            background: linear-gradient(135deg, #f7f5ef, #fbf8f1);
            border: 1px solid var(--line);
            box-shadow: var(--shadow-sm);
        }
        .user-avatar {
            width: 30px; height: 30px; border-radius: 50%;
            background: linear-gradient(135deg, #6d5cf5, #4c5bd4);
            display: flex; align-items: center; justify-content: center;
            color: white; font-size: 12px; font-weight: 800;
            box-shadow: 0 4px 10px rgba(76,91,212,0.35);
        }
        .user-name { color: var(--ink-900); font-size: 13px; font-weight: 700; }
        .user-id { color: var(--ink-400); font-size: 11px; font-family: 'JetBrains Mono', monospace; }

        .fs-page-title {
            font-family: 'Plus Jakarta Sans', sans-serif;
            font-size: 27px; font-weight: 800;
            color: var(--ink-900); margin: 4px 0 6px 0;
            letter-spacing: -0.6px;
        }
        .fs-page-sub {
            color: var(--ink-500); font-size: 13.5px;
            margin-bottom: 22px; line-height: 1.55;
        }

        .hero {
            padding: 58px 46px;
            background:
                radial-gradient(700px 380px at 95% 0%, rgba(109,92,245,0.20), transparent 60%),
                linear-gradient(125deg, #fffaf0 0%, #ece9fb 60%, #dfe4ff 100%) !important;
            border: 1px solid #ddd7c9;
            border-radius: 24px;
            margin-bottom: 32px;
            position: relative;
            overflow: hidden;
            box-shadow: var(--shadow-lg);
        }
        .hero::after {
            content: "";
            position: absolute; right: -80px; top: -80px;
            width: 380px; height: 380px;
            background: radial-gradient(circle, rgba(76,91,212,0.22) 0%, transparent 70%);
            filter: blur(4px);
        }
        .hero-label {
            display: inline-block;
            background: rgba(76,91,212,0.14);
            color: var(--brand-ink);
            font-size: 11px; font-weight: 800;
            letter-spacing: 1.6px;
            padding: 6px 13px; border-radius: 20px;
            margin-bottom: 18px; text-transform: uppercase;
        }
        .hero-title {
            font-family: 'Plus Jakarta Sans', sans-serif;
            font-size: 46px; font-weight: 800; color: var(--ink-900);
            line-height: 1.08; letter-spacing: -1.4px;
            margin-bottom: 18px; max-width: 720px;
        }
        .hero-sub {
            font-size: 16px; color: #43485a;
            line-height: 1.65; max-width: 640px; margin-bottom: 28px;
        }
        .hero-cta-row { display: flex; gap: 12px; flex-wrap: wrap; }

        .features-grid {
            display: grid; grid-template-columns: repeat(4, 1fr);
            gap: 16px; margin-bottom: 32px;
        }
        .feature-card {
            background: var(--paper);
            border: 1px solid var(--line);
            border-radius: 16px; padding: 24px 22px;
            transition: transform .22s ease, box-shadow .22s ease, border-color .22s ease;
            backdrop-filter: blur(8px);
            -webkit-backdrop-filter: blur(8px);
        }
        .feature-card:hover {
            border-color: #cfd3ec;
            box-shadow: var(--shadow-md);
            transform: translateY(-3px);
        }
        .feature-icon {
            width: 44px; height: 44px; border-radius: 12px;
            background: linear-gradient(135deg, #eef1fb, #e6eaff);
            color: var(--brand);
            display: flex; align-items: center; justify-content: center;
            font-size: 20px; margin-bottom: 14px;
            box-shadow: inset 0 0 0 1px rgba(76,91,212,0.08);
        }
        .feature-title {
            font-size: 14px; font-weight: 800;
            color: var(--ink-900); margin-bottom: 6px;
        }
        .feature-desc { font-size: 12.5px; color: var(--ink-500); line-height: 1.6; }

        .card {
            background: var(--paper);
            border: 1px solid var(--line);
            border-radius: 16px; padding: 22px 24px; margin-bottom: 18px;
            box-shadow: var(--shadow-sm);
            backdrop-filter: blur(8px);
            -webkit-backdrop-filter: blur(8px);
            transition: box-shadow .22s ease, border-color .22s ease;
        }
        .card:hover { box-shadow: var(--shadow-md); border-color: #e0dbcb; }
        .card-title {
            font-size: 15px; font-weight: 800;
            color: var(--ink-900); margin-bottom: 4px;
            letter-spacing: -0.2px;
        }
        .card-sub { font-size: 12px; color: var(--ink-400); margin-bottom: 14px; }

        .kpi-row {
            display: grid; grid-template-columns: repeat(4, 1fr);
            gap: 16px; margin-bottom: 22px;
        }
        .kpi-card {
            background: var(--paper);
            border: 1px solid var(--line);
            border-radius: 16px; padding: 20px 22px;
            position: relative; overflow: hidden;
            box-shadow: var(--shadow-sm);
            backdrop-filter: blur(8px);
            -webkit-backdrop-filter: blur(8px);
            transition: transform .2s ease, box-shadow .2s ease;
        }
        .kpi-card:hover { transform: translateY(-2px); box-shadow: var(--shadow-md); }
        .kpi-card.danger {
            background: linear-gradient(135deg, rgba(255,245,245,0.95), rgba(255,253,248,0.9));
            border-color: #f6d0cd;
        }
        .kpi-label {
            font-size: 10px; color: var(--ink-400);
            text-transform: uppercase; letter-spacing: 1.4px;
            margin-bottom: 10px; font-weight: 700;
        }
        .kpi-value {
            font-family: 'Plus Jakarta Sans', sans-serif;
            font-size: 31px; font-weight: 800; color: var(--ink-900);
            letter-spacing: -0.8px; line-height: 1.05;
        }
        .kpi-delta {
            font-size: 11px; font-weight: 800; margin-left: 8px;
            padding: 2px 7px; border-radius: 5px;
        }
        .kpi-delta.up { color: #067f57; background: #e7f9f0; }
        .kpi-delta.down { color: #c01f14; background: #fdecea; }
        .kpi-sub {
            font-size: 11px; color: var(--ink-400); margin-top: 10px;
            display: flex; align-items: center; gap: 6px;
        }

        .pill {
            display: inline-block; padding: 3px 10px;
            border-radius: 20px; font-size: 10px; font-weight: 800;
            letter-spacing: 0.5px; text-transform: uppercase;
        }
        .pill-green  { background: #e7f9f0; color: #067f57; }
        .pill-red    { background: #fdecea; color: #c01f14; }
        .pill-amber  { background: #fdf3dd; color: #a1610c; }
        .pill-blue   { background: #eef1fb; color: var(--brand-ink); }
        .pill-gray   { background: #f1f0ec; color: #676c7a; }
        .pill-dark   { background: var(--ink-900); color: #ffffff; }

        .stButton > button {
            border-radius: 11px !important;
            font-weight: 700 !important;
            min-height: 44px !important;
            padding: 10px 18px !important;
            font-size: 14px !important;
            transition: transform .15s ease, box-shadow .15s ease,
                        background .15s ease, border-color .15s ease !important;
            border: 1px solid var(--line) !important;
            background: #ffffff !important;
            color: var(--ink-700) !important;
        }
        .stButton > button:hover {
            transform: translateY(-1px);
            box-shadow: var(--shadow-md);
            border-color: #cfd3ec !important;
        }
        .stButton > button[kind="primary"],
        .stFormSubmitButton > button[kind="primary"] {
            background: linear-gradient(135deg, #5a67e6 0%, #293b91 100%) !important;
            border: 0 !important;
            color: #ffffff !important;
            box-shadow: 0 6px 16px rgba(41,59,145,0.25) !important;
        }
        .stButton > button[kind="primary"]:hover,
        .stFormSubmitButton > button[kind="primary"]:hover {
            background: linear-gradient(135deg, #6d5cf5 0%, #3a4bb5 100%) !important;
            box-shadow: 0 10px 24px rgba(76,91,212,0.35) !important;
        }
        .stFormSubmitButton > button {
            min-height: 50px !important;
            font-size: 15.5px !important;
            font-weight: 800 !important;
        }

        .stTextInput input, .stTextArea textarea, .stNumberInput input,
        .stDateInput input, .stTimeInput input, [data-baseweb="select"] > div {
            background: #fffdf8 !important;
            border: 1px solid var(--line) !important;
            border-radius: 11px !important;
            font-size: 13.5px !important;
            transition: border-color .15s ease, box-shadow .15s ease !important;
        }
        .stTextInput input:focus, .stTextArea textarea:focus,
        .stNumberInput input:focus, [data-baseweb="select"] > div:focus-within {
            border-color: var(--brand) !important;
            box-shadow: 0 0 0 3px rgba(76,91,212,0.14) !important;
        }
        [data-testid="stForm"] {
            background: var(--paper);
            border: 1px solid var(--line);
            border-radius: 18px !important;
            padding: 26px !important;
            box-shadow: var(--shadow-md) !important;
            backdrop-filter: blur(8px);
            -webkit-backdrop-filter: blur(8px);
        }

        [data-testid="stDataFrame"] {
            border: 1px solid var(--line) !important;
            border-radius: 12px !important;
            overflow: hidden;
            box-shadow: var(--shadow-sm);
        }

        [data-testid="stMetric"] {
            background: var(--paper); border: 1px solid var(--line);
            border-radius: 14px; padding: 16px 20px;
            box-shadow: var(--shadow-sm);
        }
        [data-testid="stMetricLabel"] {
            color: var(--ink-400) !important; font-size: 11px !important;
            text-transform: uppercase; letter-spacing: 1.3px; font-weight: 700;
        }
        [data-testid="stMetricValue"] { color: var(--ink-900) !important; font-weight: 800; }

        .stAlert { border-radius: 12px; }

        .stTabs [data-baseweb="tab-list"] {
            background: var(--paper-solid) !important;
            border: 1px solid var(--line); border-radius: 14px;
            padding: 6px; gap: 4px; margin-bottom: 18px;
            box-shadow: var(--shadow-sm);
        }
        .stTabs [data-baseweb="tab-list"] button {
            background: transparent !important;
            color: #6a7080 !important; border: none !important;
            border-radius: 9px !important;
            padding: 10px 18px !important;
            font-weight: 700 !important; font-size: 13px !important;
            transition: all 0.15s ease;
        }
        .stTabs [data-baseweb="tab-list"] button:hover {
            background: #f1f0ec !important; color: var(--ink-900) !important;
        }
        .stTabs [aria-selected="true"] {
            background: #eef1fb !important; color: var(--brand-ink) !important;
            box-shadow: 0 1px 3px rgba(76,91,212,0.16);
        }
        .stTabs [data-baseweb="tab-highlight"] { display: none !important; }
        .stTabs [data-baseweb="tab-border"] { display: none !important; }
        .stTabs [data-baseweb="tab-panel"] { padding: 0 !important; }

        [data-testid="stExpander"] details {
            background: var(--paper-solid) !important;
            border: 1px solid var(--line) !important;
            border-radius: 12px !important;
            box-shadow: var(--shadow-sm);
        }
        [data-testid="stExpander"] summary { color: var(--ink-900) !important; font-weight: 600; }

        code, pre {
            background: #f1f0ec !important; color: var(--ink-900) !important;
            border-radius: 8px !important;
        }

        [data-testid="stPlotlyChart"] {
            background: var(--paper-solid);
            border: 1px solid var(--line);
            border-radius: 16px; padding: 10px; margin-bottom: 10px;
            box-shadow: var(--shadow-sm);
        }

        .fs-card {
            background:
                radial-gradient(600px 300px at 90% 10%, rgba(109,92,245,0.45), transparent 60%),
                linear-gradient(135deg, #141729 0%, #0d1020 60%, #0a0c18 100%);
            border-radius: 22px; padding: 28px 30px; color: white;
            box-shadow: 0 22px 46px rgba(0,0,0,0.28), 0 4px 12px rgba(0,0,0,0.2);
            position: relative; max-width: 480px; overflow: hidden;
            border: 1px solid rgba(255,255,255,0.06);
        }
        .fs-card::after {
            content: ""; position: absolute; right: -60px; top: -60px;
            width: 220px; height: 220px;
            background: radial-gradient(circle, rgba(109,92,245,0.5) 0%, transparent 70%);
        }
        .fs-chip {
            width: 44px; height: 32px; border-radius: 6px;
            background: linear-gradient(135deg, #e7bf70 0%, #a67c2e 100%);
            position: relative; display: inline-block;
            box-shadow: inset 0 0 0 1px rgba(255,255,255,0.18);
        }
        .fs-chip::before, .fs-chip::after {
            content: ""; position: absolute; left: 6px; right: 6px;
            height: 1px; background: rgba(0,0,0,0.42);
        }
        .fs-chip::before { top: 10px; }
        .fs-chip::after  { top: 19px; }
        .fs-visa {
            font-size: 21px; font-weight: 900; font-style: italic;
            color: #ffffff; letter-spacing: -1px; font-family: Georgia, serif;
            text-shadow: 0 2px 8px rgba(0,0,0,0.4);
        }
        .fs-card-label {
            font-size: 10px; color: #9aa2ba; letter-spacing: 2px;
            text-transform: uppercase; font-weight: 600;
        }
        .fs-card-value {
            font-size: 14px; font-weight: 700; color: #ffffff;
            letter-spacing: 0.4px;
        }
        .fs-card-number {
            font-family: 'JetBrains Mono', 'Courier New', monospace;
            font-size: 24px; color: #ffffff;
            letter-spacing: 4px; font-weight: 600;
            text-shadow: 0 2px 10px rgba(0,0,0,0.35);
        }
        .fs-card-number .mask { color: #3f4763; letter-spacing: 6px; }

        .fs-badge {
            display: inline-block; padding: 3px 10px;
            border-radius: 20px; font-size: 10px; font-weight: 800;
            letter-spacing: 0.5px; text-transform: uppercase;
        }
        .fs-badge-blue  { background: #eef1fb; color: var(--brand-ink); }
        .fs-badge-green { background: #e7f9f0; color: #067f57; }
        .fs-badge-coral { background: #fdecea; color: #c01f14; }
        .fs-badge-gold  { background: #fdf3dd; color: #a1610c; }

        .fs-kv {
            display: flex; justify-content: space-between;
            padding: 11px 0; border-bottom: 1px solid var(--line-soft);
            font-size: 13px;
        }
        .fs-kv:last-child { border-bottom: none; }
        .fs-kv-key { color: var(--ink-400); font-weight: 500; }
        .fs-kv-val { color: var(--ink-900); font-weight: 600; }

        .lm-status-bar {
            display: flex; align-items: center; justify-content: space-between;
            padding: 13px 18px; background: var(--paper);
            border: 1px solid var(--line); border-radius: 14px;
            margin-bottom: 16px; gap: 12px; flex-wrap: wrap;
            box-shadow: var(--shadow-sm);
            backdrop-filter: blur(8px);
        }
        .lm-dot-live {
            width: 10px; height: 10px; border-radius: 50%;
            background: #10b981;
            box-shadow: 0 0 0 4px rgba(16,185,129,0.20);
            display: inline-block;
            animation: pulse-live 1.6s ease-in-out infinite;
        }
        @keyframes pulse-live {
            0%, 100% { box-shadow: 0 0 0 4px rgba(16,185,129,0.20); }
            50%      { box-shadow: 0 0 0 7px rgba(16,185,129,0.05); }
        }
        .lm-dot-idle {
            width: 10px; height: 10px; border-radius: 50%;
            background: #9ca3af; display: inline-block;
        }
        .lm-status-label { font-size: 13px; font-weight: 800; color: var(--ink-900); }
        .lm-status-chip {
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px; background: #f1f0ec;
            border: 1px solid var(--line); color: #4a5263;
            padding: 4px 10px; border-radius: 7px;
        }

        .lm-alert-banner {
            background: linear-gradient(90deg, rgba(253,236,234,0.95) 0%, rgba(255,253,248,0.9) 100%);
            border: 1px solid #f6d0cd; border-left: 4px solid #e2483c;
            border-radius: 16px; padding: 20px 24px;
            margin-bottom: 16px; display: flex;
            align-items: center; justify-content: space-between;
            gap: 16px; flex-wrap: wrap;
            box-shadow: var(--shadow-md);
        }
        .lm-alert-icon {
            width: 42px; height: 42px; border-radius: 12px;
            background: #fdecea; color: #c01f14;
            display: flex; align-items: center; justify-content: center;
            font-size: 20px;
        }
        .lm-alert-id {
            font-family: 'JetBrains Mono', monospace;
            font-size: 15px; font-weight: 800; color: var(--ink-900);
        }
        .lm-alert-tag {
            display: inline-block; background: #c01f14; color: white;
            font-size: 10px; font-weight: 800; letter-spacing: 1px;
            padding: 3px 9px; border-radius: 5px;
            margin-left: 8px; text-transform: uppercase;
        }
        .lm-alert-sub {
            font-size: 11px; color: var(--ink-400); margin-top: 5px;
            font-family: 'JetBrains Mono', monospace;
        }
        .lm-alert-amount-label {
            font-size: 10px; color: var(--ink-400);
            text-transform: uppercase; letter-spacing: 1.3px; font-weight: 700;
        }
        .lm-alert-amount-value {
            font-family: 'Plus Jakarta Sans', sans-serif;
            font-size: 28px; font-weight: 800; color: #c01f14;
            letter-spacing: -0.6px;
        }

        .lm-meta-row {
            display: grid; grid-template-columns: repeat(3, 1fr);
            gap: 12px; margin-bottom: 20px;
        }
        .lm-meta-cell {
            background: var(--paper);
            border: 1px solid var(--line);
            border-radius: 14px; padding: 15px 18px;
            box-shadow: var(--shadow-sm);
            backdrop-filter: blur(8px);
        }
        .lm-meta-label {
            font-size: 10px; color: var(--ink-400);
            text-transform: uppercase; letter-spacing: 1.3px;
            margin-bottom: 6px; font-weight: 700;
        }
        .lm-meta-value { font-size: 14px; font-weight: 800; color: var(--ink-900); }
        .lm-meta-sub {
            font-size: 11px; color: var(--ink-400); margin-top: 3px;
            font-family: 'JetBrains Mono', monospace;
        }

        .lm-score-grid {
            display: grid; grid-template-columns: repeat(3, 1fr);
            gap: 14px; margin-bottom: 20px;
        }
        .lm-score-card {
            background: var(--paper);
            border: 1px solid var(--line);
            border-radius: 16px; padding: 20px 22px;
            box-shadow: var(--shadow-sm);
            backdrop-filter: blur(8px);
        }
        .lm-score-label {
            font-size: 10px; color: var(--ink-400);
            text-transform: uppercase; letter-spacing: 1.3px;
            margin-bottom: 6px; font-weight: 700;
        }
        .lm-score-value {
            font-family: 'Plus Jakarta Sans', sans-serif;
            font-size: 36px; font-weight: 800; color: var(--ink-900);
            letter-spacing: -1.2px; line-height: 1.05;
        }
        .lm-score-value .unit {
            font-size: 14px; color: var(--ink-400); margin-left: 4px;
            font-weight: 600;
        }
        .lm-score-tag {
            font-size: 10px; font-weight: 800;
            letter-spacing: 0.6px; text-transform: uppercase;
            padding: 3px 9px; border-radius: 5px;
            display: inline-block; margin-top: 9px;
        }
        .lm-score-tag.amber { background: #fdf3dd; color: #a1610c; }
        .lm-score-tag.red   { background: #fdecea; color: #c01f14; }
        .lm-score-tag.green { background: #e7f9f0; color: #067f57; }
        .lm-score-bar {
            height: 7px; background: #f1f0ec; border-radius: 6px;
            overflow: hidden; margin: 12px 0 10px 0;
        }
        .lm-score-bar-fill {
            height: 100%; border-radius: 6px;
            background: linear-gradient(90deg, #4c5bd4, #6d5cf5);
            transition: width .4s ease;
        }
        .lm-score-bar-fill.red {
            background: linear-gradient(90deg, #c01f14, #e2483c);
        }
        .lm-score-bar-fill.amber {
            background: linear-gradient(90deg, #d98a1a, #f0b429);
        }
        .lm-score-pill {
            font-size: 10px; padding: 3px 9px; border-radius: 7px;
            background: #f1f0ec; color: #4a5263;
            border: 1px solid var(--line); display: inline-block;
            margin-right: 4px; margin-bottom: 4px;
        }
        .lm-score-pill.triggered {
            background: #fdecea; color: #c01f14; border-color: #f6d0cd;
        }
        .lm-score-footer {
            border-top: 1px solid var(--line-soft); margin-top: 12px;
            padding-top: 10px; font-size: 11px; color: var(--ink-400);
            font-family: 'JetBrains Mono', monospace;
        }

        .lm-verdict {
            background: linear-gradient(135deg, rgba(253,236,234,0.95) 0%, rgba(255,253,248,0.9) 100%);
            border: 1px solid #f6d0cd; border-radius: 16px;
            padding: 24px 26px; text-align: center; margin-bottom: 20px;
            box-shadow: var(--shadow-md);
        }
        .lm-verdict-label {
            font-size: 10px; color: #c01f14;
            text-transform: uppercase; letter-spacing: 2px;
            font-weight: 800;
        }
        .lm-verdict-value {
            font-family: 'Plus Jakarta Sans', sans-serif;
            font-size: 33px; font-weight: 900; color: #c01f14;
            letter-spacing: -0.6px; margin-top: 6px;
        }
        .lm-verdict-tag {
            display: inline-block; background: #c01f14; color: white;
            font-size: 11px; font-weight: 800; letter-spacing: 1.5px;
            padding: 6px 16px; border-radius: 7px;
            margin-top: 14px; text-transform: uppercase;
        }

        .lm-xai-grid {
            display: grid; grid-template-columns: repeat(3, 1fr);
            gap: 14px; margin-bottom: 20px;
        }
        .lm-xai-card {
            background: var(--paper); border: 1px solid var(--line);
            border-radius: 16px; padding: 18px 20px;
            display: flex; flex-direction: column;
            justify-content: space-between; min-height: 170px;
            box-shadow: var(--shadow-sm);
            backdrop-filter: blur(8px);
        }
        .lm-xai-title {
            font-size: 13px; font-weight: 800;
            color: var(--ink-900); margin-bottom: 8px;
        }
        .lm-xai-desc { font-size: 12px; color: #4a5062; line-height: 1.6; }
        .lm-xai-footer {
            display: flex; justify-content: space-between;
            align-items: center; padding-top: 10px;
            border-top: 1px solid var(--line-soft);
            font-size: 11px; margin-top: 14px;
        }
        .lm-xai-footer-value { color: #c01f14; font-weight: 800; }

        .lm-audit-row {
            display: grid;
            grid-template-columns: 42px 1.5fr 1fr 1fr 1fr;
            gap: 12px; align-items: center;
            padding: 13px 15px; background: var(--paper-solid);
            border: 1px solid var(--line); border-radius: 12px;
            margin-bottom: 8px; font-size: 12px;
            box-shadow: var(--shadow-sm);
            transition: transform .15s ease, box-shadow .15s ease;
        }
        .lm-audit-row:hover { transform: translateY(-1px); box-shadow: var(--shadow-md); }
        .lm-audit-icon {
            width: 32px; height: 32px; border-radius: 8px;
            background: #eef1fb; color: var(--brand);
            display: flex; align-items: center; justify-content: center;
            font-size: 14px;
        }
        .lm-audit-title { color: var(--ink-900); font-weight: 700; }
        .lm-audit-sub { color: var(--ink-400); font-size: 10px; margin-top: 2px; }
        .lm-audit-cell {
            color: #4a5062; font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
        }

        .site-footer {
            text-align: center; color: var(--ink-400); font-size: 12px;
            padding: 30px 0 10px 0; border-top: 1px solid var(--line);
            margin-top: 40px;
        }

        ::-webkit-scrollbar { width: 10px; height: 10px; }
        ::-webkit-scrollbar-track { background: transparent; }
        ::-webkit-scrollbar-thumb {
            background: rgba(76,91,212,0.22);
            border-radius: 8px; border: 2px solid transparent;
            background-clip: padding-box;
        }
        ::-webkit-scrollbar-thumb:hover {
            background: rgba(76,91,212,0.4);
            background-clip: padding-box;
        }

        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h4 {
            color: #ffd98a !important;
            font-size: 1.05rem !important;
            font-weight: 800 !important;
            letter-spacing: .2px !important;
        }

        @media (max-width: 1100px) {
            .features-grid, .kpi-row, .lm-meta-row,
            .lm-score-grid, .lm-xai-grid {
                grid-template-columns: 1fr 1fr;
            }
            .hero-title { font-size: 34px; }
        }
        @media (max-width: 700px) {
            .features-grid, .kpi-row, .lm-meta-row,
            .lm-score-grid, .lm-xai-grid {
                grid-template-columns: 1fr;
            }
            .hero-title { font-size: 27px; }
            .block-container { padding-left: 1rem !important; padding-right: 1rem !important; }
        }
    </style>
    """,
    unsafe_allow_html=True
)


# ============================================================
# INITIALIZE
# ============================================================

initialize_database()
initialize_auth_db()
initialize_otp_db()
initialize_credit_limit_db()
initialize_card_controls_db()
initialize_nominee_approval_db()
initialize_travel_mode_db()
initialize_kyc_db()
initialize_helpdesk_db()
initialize_customer_admin_db()
enforce_admin_policy()


# ============================================================
# SESSION STATE
# ============================================================

SESSION_TIMEOUT_MINUTES = 20

defaults = {
    "monitoring_active": False,
    "logged_in": False,
    "user_id": None,
    "customer_id": None,
    "customer_name": None,
    "user_email": None,
    "user_role": "customer",
    "must_change_password": False,
    "view_mode": "public",
    "last_activity": datetime.now(timezone.utc),
    "active_section": "overview",
    "travel_mode": False,
    "intl_txns": True,
    "emergency_freeze": False,
    "otp_stage": None,
    "otp_identifier": None,
    "otp_purpose": None,
    "otp_pending_user": None,
    "cl_last_eligibility": None,
    "cl_last_request": None,
    "kyc_token": None,
    "kyc_email": None,
    "monitor_started_at": None,
    "monitor_last_txn_at": None,
    "admin_section": "overview",
}

for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ============================================================
# SESSION TIMEOUT
# ============================================================

def check_session_timeout():
    if not st.session_state.logged_in:
        return

    now = datetime.now(timezone.utc)
    last = st.session_state.last_activity

    if now - last > timedelta(minutes=SESSION_TIMEOUT_MINUTES):
        for k in [
            "logged_in", "user_id", "customer_id",
            "customer_name", "user_email", "user_role",
            "must_change_password", "monitoring_active",
            "view_mode", "active_section",
            "travel_mode", "intl_txns", "emergency_freeze",
            "otp_stage", "otp_identifier", "otp_purpose",
            "otp_pending_user", "cl_last_eligibility", "cl_last_request",
            "monitor_started_at", "monitor_last_txn_at",
            "admin_section",
        ]:
            st.session_state.pop(k, None)

        st.session_state.logged_in = False
        st.session_state.view_mode = "public"
        st.session_state.last_activity = now
        st.warning("⏰ Session expired. Please log in again.")
        st.rerun()

    st.session_state.last_activity = now


check_session_timeout()


# ============================================================
# DATA LOADING
# ============================================================

@st.cache_data
def load_data():
    return load_transactions(CSV_FILE)


@st.cache_resource
def load_or_train_model():
    df = load_data()
    model = load_model()
    if model is None:
        model = train_model(df)
    return model


# ============================================================
# HELPERS
# ============================================================

try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30))


def now_ist():
    """Return the *actual* current system time in IST (no simulation)."""
    return datetime.now(IST)


def fmt_ist(dt, with_seconds=True):
    """Format a datetime in IST as a readable string."""
    if dt is None:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    else:
        dt = dt.astimezone(IST)
    if with_seconds:
        return dt.strftime("%d %b %Y, %H:%M:%S IST")
    return dt.strftime("%d %b %Y, %H:%M IST")


def render_live_clock(key="live_clock", prefix="🕒 Live Time"):
    """Render a self-updating clock (updates every second, IST)."""
    initial = now_ist().strftime("%d %b %Y, %H:%M:%S")
    st.markdown(
        f"""
        <div id="{key}-wrap" style="
            display:inline-flex;align-items:center;gap:10px;
            background:#eef1fb;border:1px solid #d9dff2;
            border-radius:10px;padding:8px 14px;
            font-family:'JetBrains Mono',monospace;">
            <span style="font-size:11px;color:#8b93a6;
                text-transform:uppercase;letter-spacing:1.2px;">
                {prefix}
            </span>
            <span id="{key}" style="font-size:14px;font-weight:700;
                color:#0f1326;">{initial} IST</span>
        </div>
        <script>
        (function() {{
            function pad(n) {{ return n < 10 ? '0' + n : n; }}
            function tick() {{
                var el = document.getElementById("{key}");
                if (!el) return;
                var d = new Date();
                var ist = new Date(d.getTime() + (d.getTimezoneOffset() * 60000) + (5.5 * 3600000));
                var months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
                var s = pad(ist.getDate()) + ' ' + months[ist.getMonth()] + ' ' +
                        ist.getFullYear() + ', ' + pad(ist.getHours()) + ':' +
                        pad(ist.getMinutes()) + ':' + pad(ist.getSeconds());
                el.textContent = s + ' IST';
            }}
            tick();
            if (window["{key}_interval"]) clearInterval(window["{key}_interval"]);
            window["{key}_interval"] = setInterval(tick, 1000);
        }})();
        </script>
        """,
        unsafe_allow_html=True,
    )


def get_customer_email(df, customer_id):
    if "email" not in df.columns:
        return ""
    rows = df[
        df["customer_id"].astype(str).str.strip()
        == str(customer_id).strip()
    ]
    if rows.empty:
        return ""
    email = str(rows.iloc[0]["email"]).strip()
    if email.lower() in ["", "nan", "none", "null"]:
        return ""
    return email


def get_customer_row(df, customer_id):
    rows = df[
        df["customer_id"].astype(str).str.strip()
        == str(customer_id).strip()
    ]
    if rows.empty:
        return None
    return rows.iloc[0]


def attach_customer_information(transaction, df):
    cid = str(transaction.get("customer_id", "")).strip()
    row = get_customer_row(df, cid)
    if row is None:
        transaction["email"] = ""
        return transaction

    transaction["email"] = get_customer_email(df, cid)
    if not transaction.get("name"):
        transaction["name"] = str(row.get("name", ""))
    if not transaction.get("card_last4"):
        transaction["card_last4"] = str(row.get("card_last4", ""))
    if not transaction.get("phone"):
        transaction["phone"] = str(row.get("phone", ""))
    if not transaction.get("usual_location"):
        transaction["usual_location"] = str(row.get("usual_location", ""))
    return transaction


def get_next_nominee_slot(approved_nominees):
    count = len(approved_nominees or [])
    if count == 0:
        return 1, 100, "1st Nominee"
    if count == 1:
        existing_share = int(
            approved_nominees[0].get("percentage_share", 100) or 100
        )
        suggest = 100 - existing_share if existing_share < 100 else 50
        if suggest <= 0 or suggest >= 100:
            suggest = 50
        return 2, suggest, "2nd Nominee"
    return None, None, None


def nominee_capacity_reached(approved_nominees):
    return len(approved_nominees or []) >= MAX_NOMINEES


# ============================================================
# FRAUD DECISION (STRICT FACTOR COUNT)
# ============================================================

def determine_final_status(rule_result, combined_score):
    amount_score      = float(rule_result.get("amount_score", 0))
    location_mismatch = bool(rule_result.get("location_mismatch", False))
    location_score    = float(rule_result.get("location_score", 0))
    unusual_hour      = bool(rule_result.get("unusual_hour", False))
    time_score        = float(rule_result.get("time_score", 0))
    velocity_count    = int(rule_result.get("velocity_count", 0))
    velocity_score    = float(rule_result.get("velocity_score", 0))
    merchant_score    = float(rule_result.get("merchant_score", 0) or 0)
    gps_score         = float(rule_result.get("gps_score", 0) or 0)

    travel_authorized = bool(rule_result.get("travel_location_authorized", False))

    fraud_reasons = []
    factor_amount = factor_location = factor_time = factor_velocity = factor_other = False

    if amount_score > 0:
        factor_amount = True
        fraud_reasons.append("Unusual transaction amount detected")

    if travel_authorized:
        pass
    elif location_mismatch:
        factor_location = True
        fraud_reasons.append("Location mismatch detected")
    elif location_score > 0:
        factor_location = True
        fraud_reasons.append("Location risk detected")

    if unusual_hour:
        factor_time = True
        fraud_reasons.append("Unusual transaction hour detected")
    elif time_score > 0:
        factor_time = True
        fraud_reasons.append("Time-based risk detected")

    if velocity_count > 0 or velocity_score > 0:
        factor_velocity = True
        fraud_reasons.append("High transaction velocity detected")

    if merchant_score > 0:
        factor_other = True
        fraud_reasons.append("Merchant risk detected")
    if gps_score > 0:
        factor_other = True
        fraud_reasons.append("GPS / geolocation risk detected")

    factor_count = sum([
        factor_amount, factor_location, factor_time, factor_velocity, factor_other,
    ])

    if factor_count >= 2:
        return "FRAUD", fraud_reasons

    return "LEGITIMATE", fraud_reasons


def send_customer_fraud_email(transaction, combined_score, fraud_reasons=None):
    email = str(transaction.get("email", "")).strip()
    if not email:
        return False, "Customer email not found."
    try:
        return send_fraud_alert(
            transaction,
            combined_score,
            fraud_reasons=fraud_reasons
        )
    except Exception as exc:
        return False, str(exc)


def handle_fraud_alerts(transaction, combined_score, fraud_reasons,
                        show_ui=True, send_nominees=True,
                        alert_category="fraud"):
    overall_sent = False
    transaction_id = str(transaction.get("transaction_id", "")).strip()

    cleaned_reasons = _strip_travel_reasons(fraud_reasons)

    reason_text = (
        "; ".join(cleaned_reasons)
        if cleaned_reasons
        else "Fraud detection rule triggered"
    )

    if transaction.get("email"):
        sent, message = send_customer_fraud_email(
            transaction, combined_score, fraud_reasons=cleaned_reasons
        )
        overall_sent = sent

        if show_ui:
            if sent:
                st.success(
                    f"📧 Customer alert sent to {transaction['email']}"
                )
            else:
                st.warning("Customer Gmail alert failed.")
                st.code(str(message))

        try:
            log_alert(
                transaction_id=transaction_id,
                recipient_email=str(transaction.get("email", "")),
                recipient_type="customer",
                alert_type=str(alert_category).upper(),
                status="sent" if sent else "failed",
                message=str(message),
                reason=reason_text,
            )
        except Exception as e:
            if show_ui:
                st.warning(f"⚠️ Could not log customer alert: {e}")
    else:
        if show_ui:
            st.error("❌ Customer email not found.")

    nominee_results = []
    if send_nominees:
        nominee_results = notify_nominees(
            transaction=transaction,
            combined_score=combined_score,
            fraud_reasons=cleaned_reasons,
            alert_category=alert_category,
        )

    if show_ui and send_nominees:
        if nominee_results:
            st.write("### 👥 Nominee Alerts")
            for res in nominee_results:
                share = res.get("percentage_share", 0)
                authority = res.get(
                    "authority_label", f"{share}% authority"
                )

                if res.get("skipped"):
                    reason_code = res.get("skipped_reason", "")
                    if reason_code == "master_off":
                        st.info(
                            f"⏭️ Skipped **{res['nominee_email']}** "
                            f"({authority}) — master alerts disabled."
                        )
                    elif reason_code == "category_off":
                        st.info(
                            f"⏭️ Skipped **{res['nominee_email']}** "
                            f"({authority}) — "
                            f"'{alert_category}' alerts disabled."
                        )
                    else:
                        st.info(
                            f"⏭️ Skipped **{res['nominee_email']}** "
                            f"({authority})."
                        )
                    continue

                if res["success"]:
                    st.success(
                        f"📧 Nominee alert sent to "
                        f"{res['nominee_email']} ({authority})"
                    )
                else:
                    st.warning(
                        f"❌ Nominee alert failed for "
                        f"{res['nominee_email']} ({authority})"
                    )
                    st.code(res["message"])

                try:
                    log_alert(
                        transaction_id=transaction_id,
                        recipient_email=res.get("nominee_email", ""),
                        recipient_type="nominee",
                        alert_type=str(alert_category).upper(),
                        status="sent" if res["success"] else "failed",
                        message=str(res.get("message", "")),
                        reason=reason_text,
                        nominee_id=res.get("nominee_id"),
                    )
                except Exception as e:
                    if show_ui:
                        st.warning(
                            f"⚠️ Could not log nominee alert: {e}"
                        )
        else:
            st.info("ℹ️ No nominees registered for this customer.")

    return overall_sent


def generate_customer_transaction(df, profile, customer_id):
    single = {customer_id: profile}
    tx = generate_transaction(df, single)
    tx["customer_id"] = customer_id
    tx = attach_customer_information(tx, df)
    return tx


def process_customer_transaction(transaction, profile):

    rule_result = analyze_transaction(transaction, profile, df)

    ml_result = predict_transaction(
        model, transaction, profile, rule_result
    )

    effective_rule_score = float(rule_result.get("rule_score", 0))
    combined_score = (
        effective_rule_score * RULE_WEIGHT
        + float(ml_result.get("ml_probability", 0)) * ML_WEIGHT
    )

    final_status, fraud_reasons = determine_final_status(
        rule_result, combined_score
    )

    return {
        "transaction": transaction,
        "rule_result": rule_result,
        "ml_result": ml_result,
        "combined_score": combined_score,
        "final_status": final_status,
        "fraud_reasons": fraud_reasons,
    }


# ============================================================
# LOAD CSV + MODEL
# ============================================================

try:
    df = load_data()
except Exception as exc:
    st.error(f"Unable to load CSV: {exc}")
    st.stop()

if "customer_id" not in df.columns:
    st.error("❌ 'customer_id' column is missing from CSV.")
    st.stop()

df["customer_id"] = df["customer_id"].astype(str).str.strip()

if "email" not in df.columns:
    st.error("❌ 'email' column is missing from customer_spending.csv.")
    st.stop()

df["email"] = df["email"].astype(str).str.strip()

try:
    df = apply_overrides_to_dataframe(df)
except Exception:
    pass

profiles = get_all_customer_profiles(df)

try:
    model = load_or_train_model()
except Exception as exc:
    st.error(f"Unable to train/load Random Forest: {exc}")
    st.stop()


# ============================================================
# FORCE PASSWORD CHANGE PAGE
# ============================================================

def render_force_change_password():

    st.title("🔒 Set a New Password")
    st.info("For security, please choose a new password before continuing.")

    with st.form("force_change_form"):
        new_pwd = st.text_input("New Password", type="password")
        confirm = st.text_input("Confirm New Password", type="password")

        score, label, issues = password_strength(new_pwd)
        st.progress(score / 4)
        st.caption(f"Strength: **{label}**")
        if new_pwd and issues:
            st.caption("Missing: " + ", ".join(issues))

        ok = st.form_submit_button("Save Password", use_container_width=True)

    if ok:
        if not is_strong_enough(new_pwd):
            st.error(
                "Password must be at least 8 characters and include "
                "uppercase, lowercase, and a digit."
            )
            return
        if new_pwd != confirm:
            st.error("Passwords do not match.")
            return

        import sqlite3
        from werkzeug.security import generate_password_hash
        from auth import AUTH_DB

        conn = sqlite3.connect(AUTH_DB)
        cur = conn.cursor()
        cur.execute(
            "UPDATE users SET password_hash = ?, "
            "must_change_password = 0 WHERE user_id = ?",
            (generate_password_hash(new_pwd), st.session_state.user_id)
        )
        conn.commit()
        conn.close()

        send_password_changed_email(
            st.session_state.user_email,
            st.session_state.customer_name,
            st.session_state.user_id
        )

        st.session_state.must_change_password = False
        st.success("✅ Password updated. Full access unlocked.")
        st.rerun()


# ============================================================
# KYC STATUS BADGE HELPER
# ============================================================

def _kyc_status_pill(status):
    mapping = {
        KYC_NOT_REQUESTED: ("pill-gray", "Not Requested"),
        KYC_PENDING:       ("pill-blue", "Pending"),
        KYC_SUBMITTED:     ("pill-amber", "Submitted"),
        KYC_UNDER_REVIEW:  ("pill-amber", "Under Review"),
        KYC_VERIFIED:      ("pill-green", "Verified"),
        KYC_REJECTED:      ("pill-red", "Rejected"),
        KYC_EXPIRED:       ("pill-gray", "Expired"),
    }
    cls, label = mapping.get(status, ("pill-gray", status))
    return f'<span class="pill {cls}">{label}</span>'


# ============================================================
# TOP NAV (Help button next to Logout)
# ============================================================

def render_top_nav():

    if st.session_state.logged_in:
        role_label = (
            "ADMIN" if st.session_state.user_role == "admin"
            else "CUSTOMER"
        )
        initials = (st.session_state.customer_name or "U")[:1].upper()

        st.markdown(
            f'<div class="top-nav">'
            f'<div class="top-nav-left">'
            f'<div class="top-nav-logo">🛡️</div>'
            f'<div>'
            f'<div class="top-nav-brand">SecureCard Sentinel</div>'
            f'<div class="top-nav-sub">'
            f'Active Protocol v1.0 · {role_label}</div>'
            f'</div>'
            f'</div>'
            f'<div class="top-nav-right">'
            f'<div class="user-chip">'
            f'<div class="user-avatar">{initials}</div>'
            f'<div>'
            f'<div class="user-name">{st.session_state.customer_name}</div>'
            f'<div class="user-id">'
            f'ID: {st.session_state.customer_id}</div>'
            f'</div>'
            f'</div>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True
        )

        if st.session_state.user_role == "admin":
            act_col1, act_col2, act_col3, act_col4 = st.columns(
                [5, 1.4, 1.4, 1.4]
            )
            col_admin = act_col2
            col_help  = act_col3
            col_logout = act_col4
        else:
            act_col1, act_col2, act_col3 = st.columns([5, 1.4, 1.4])
            col_admin = None
            col_help  = act_col2
            col_logout = act_col3

        with act_col1:
            st.write("")

        if col_admin is not None:
            with col_admin:
                if st.button(
                    "🛡️ Admin Panel",
                    use_container_width=True,
                    key="hdr_open_admin"
                ):
                    st.session_state.view_mode = "admin_panel"
                    st.session_state.active_section = "overview"
                    st.session_state.admin_section = "overview"
                    st.rerun()

        with col_help:
            if st.button(
                "❓ Help",
                use_container_width=True,
                key="hdr_help",
            ):
                if (
                    st.session_state.user_role == "admin"
                    and st.session_state.view_mode == "admin_panel"
                ):
                    st.session_state.admin_section = "help"
                else:
                    st.session_state.view_mode = "public"
                    st.session_state.active_section = "help"
                st.rerun()

        with col_logout:
            if st.button(
                "🚪 Logout",
                use_container_width=True,
                key="hdr_logout"
            ):
                for k in [
                    "logged_in", "user_id", "customer_id",
                    "customer_name", "user_email", "user_role",
                    "must_change_password", "monitoring_active",
                    "view_mode", "last_activity", "active_section",
                    "travel_mode", "intl_txns", "emergency_freeze",
                    "otp_stage", "otp_identifier", "otp_purpose",
                    "otp_pending_user", "cl_last_eligibility",
                    "cl_last_request", "monitor_started_at",
                    "monitor_last_txn_at", "admin_section",
                ]:
                    st.session_state.pop(k, None)
                st.session_state.logged_in = False
                st.session_state.view_mode = "public"
                st.rerun()

    else:
        st.markdown(
            f'<div class="top-nav">'
            f'<div class="top-nav-left">'
            f'<div class="top-nav-logo">🛡️</div>'
            f'<div>'
            f'<div class="top-nav-brand">SecureCard Sentinel</div>'
            f'<div class="top-nav-sub">'
            f'Real-time fraud detection</div>'
            f'</div>'
            f'</div>'
            f'<div class="top-nav-right"></div>'
            f'</div>',
            unsafe_allow_html=True
        )

        b1, b2, b3, b4 = st.columns([5, 1.2, 1.2, 1.2])
        with b2:
            if st.button("🔐 Login", use_container_width=True,
                         key="hdr_login", type="primary"):
                st.session_state.view_mode = "login"
                st.rerun()
        with b3:
            if st.button("📝 Signup", use_container_width=True,
                         key="hdr_signup"):
                st.session_state.view_mode = "signup"
                st.rerun()
        with b4:
            if st.button("🛡️ Admin", use_container_width=True,
                         key="hdr_admin"):
                st.session_state.view_mode = "admin_login"
                st.rerun()


# ============================================================
# AUTH PAGES
# ============================================================

def render_login_page():

    if st.button("⬅️ Back to Home", key="login_back"):
        st.session_state.view_mode = "public"
        st.rerun()

    col_left, col_right = st.columns([1, 1], gap="large")

    with col_left:
        st.markdown(
            '<div style="padding:44px 40px;'
            'background:linear-gradient(160deg, #1a1d29 0%, #2d1f4f 60%, #4338ca 100%);'
            'color:#ffffff;min-height:560px;border-radius:20px;">'
            '<div style="display:flex;align-items:center;gap:14px;">'
            '<div style="width:46px;height:46px;border-radius:12px;'
            'background:rgba(255,255,255,0.12);border:1px solid rgba(255,255,255,0.2);'
            'display:flex;align-items:center;justify-content:center;font-size:22px;">🛡️</div>'
            '<div><div style="font-size:17px;font-weight:800;color:#ffffff;line-height:1.1;">'
            'SecureCard Sentinel</div>'
            '<div style="font-size:11px;color:rgba(255,255,255,0.65);margin-top:2px;">'
            'Real-time fraud defense</div></div></div>'
            '<div style="font-size:30px;font-weight:800;color:#ffffff;'
            'letter-spacing:-0.8px;line-height:1.2;margin:32px 0 14px 0;">'
            'Welcome back.</div>'
            '<div style="font-size:13px;color:rgba(255,255,255,0.75);'
            'line-height:1.65;margin-bottom:32px;">'
            'Sign in to monitor your account, review transactions, '
            'and manage your fraud protection settings.</div>'
            '<div style="display:flex;flex-direction:column;gap:16px;">'
            '<div style="display:flex;align-items:flex-start;gap:12px;">'
            '<div style="width:32px;height:32px;border-radius:8px;'
            'background:rgba(255,255,255,0.12);display:flex;'
            'align-items:center;justify-content:center;font-size:15px;flex-shrink:0;">🔐</div>'
            '<div><div style="font-size:13px;font-weight:700;color:#ffffff;">'
            'Encrypted credentials</div>'
            '<div style="font-size:11px;color:rgba(255,255,255,0.6);">'
            'Passwords hashed with industry-standard algorithms</div></div></div>'
            '<div style="display:flex;align-items:flex-start;gap:12px;">'
            '<div style="width:32px;height:32px;border-radius:8px;'
            'background:rgba(255,255,255,0.12);display:flex;'
            'align-items:center;justify-content:center;font-size:15px;flex-shrink:0;">🛡️</div>'
            '<div><div style="font-size:13px;font-weight:700;color:#ffffff;">'
            'Account lockout protection</div>'
            '<div style="font-size:11px;color:rgba(255,255,255,0.6);">'
            'Automatic lock after repeated failed attempts</div></div></div>'
            '<div style="display:flex;align-items:flex-start;gap:12px;">'
            '<div style="width:32px;height:32px;border-radius:8px;'
            'background:rgba(255,255,255,0.12);display:flex;'
            'align-items:center;justify-content:center;font-size:15px;flex-shrink:0;">📧</div>'
            '<div><div style="font-size:13px;font-weight:700;color:#ffffff;">'
            'Two-factor OTP</div>'
            '<div style="font-size:11px;color:rgba(255,255,255,0.6);">'
            'Verification code sent to your inbox</div></div></div>'
            '</div></div>',
            unsafe_allow_html=True
        )

    with col_right:
        st.markdown(
            '<div style="background:#ffffff;border:1px solid #e6e9f0;'
            'border-radius:20px 20px 0 0;padding:36px 32px 4px 32px;">'
            '<div style="font-size:26px;font-weight:800;color:#1a1d29;'
            'letter-spacing:-0.5px;margin-bottom:6px;">'
            '🔐 Sign in</div>'
            '<div style="font-size:13px;color:#7d8ba6;">'
            'Enter your User ID and password to continue</div>'
            '</div>',
            unsafe_allow_html=True
        )

        with st.form("login_form"):
            uid = st.text_input(
                "User ID",
                placeholder="e.g. USR1234567890"
            )
            pwd = st.text_input(
                "Password",
                type="password",
                placeholder="Enter your password"
            )
            ok = st.form_submit_button(
                "🔓 Sign in",
                use_container_width=True,
                type="primary"
            )

        if ok:
            success, msg, user = authenticate(uid, pwd)

            if not success:
                st.error(msg)
            else:
                email = str(user.get("email", "")).strip()
                if not email:
                    st.error("No email on file — cannot send OTP.")
                    return

                otp = create_otp(uid.strip().upper(), "login")
                sent, send_msg = send_login_otp_email(
                    email, user.get("customer_name", "Customer"), otp
                )

                if not sent:
                    st.error(f"Could not send OTP: {send_msg}")
                    return

                st.session_state.otp_stage = "login_verify"
                st.session_state.otp_identifier = uid.strip().upper()
                st.session_state.otp_purpose = "login"
                st.session_state.otp_pending_user = user

                st.success(f"📧 OTP sent to **{email}**. Check your inbox.")
                st.rerun()

        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("📝 Sign up", key="login_to_signup",
                         use_container_width=True):
                st.session_state.view_mode = "signup"
                st.rerun()
        with col_b:
            if st.button("🔑 Forgot password", key="login_to_forgot",
                         use_container_width=True):
                st.session_state.view_mode = "forgot"
                st.rerun()


def render_login_otp_page():

    if st.button("⬅️ Cancel Login", key="otp_login_cancel"):
        st.session_state.otp_stage = None
        st.session_state.otp_identifier = None
        st.session_state.otp_purpose = None
        st.session_state.otp_pending_user = None
        st.session_state.view_mode = "login"
        st.rerun()

    uid = st.session_state.otp_identifier
    user = st.session_state.otp_pending_user or {}

    masked_email = user.get("email", "")
    if "@" in masked_email:
        name, dom = masked_email.split("@", 1)
        masked_email = (
            (name[:2] + "***@" + dom) if len(name) > 2 else masked_email
        )

    st.markdown(
        '<div style="background:#ffffff;border:1px solid #e6e9f0;'
        'border-radius:20px;padding:36px 32px;max-width:520px;margin:40px auto;">'
        '<div style="font-size:26px;font-weight:800;color:#1a1d29;'
        'margin-bottom:6px;">🔐 Two-Factor Verification</div>'
        f'<div style="font-size:13px;color:#7d8ba6;margin-bottom:22px;">'
        f'We sent a {OTP_EXPIRY_MINUTES}-minute OTP to <b>{masked_email}</b>. '
        f'Enter it below to complete login as <b>{uid}</b>.</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    with st.form("login_otp_form"):
        code = st.text_input(
            "Enter 6-digit OTP",
            max_chars=6,
            placeholder="••••••",
            key="login_otp_input",
        )
        submit = st.form_submit_button(
            "✅ Verify & Login", use_container_width=True, type="primary"
        )

    if submit:
        ok, msg = verify_otp(uid, "login", code)
        if not ok:
            st.error(msg)
            return

        st.session_state.logged_in = True
        st.session_state.user_id = user["user_id"]
        st.session_state.customer_id = user["customer_id"]
        st.session_state.customer_name = user["customer_name"]
        st.session_state.user_email = user["email"]
        st.session_state.user_role = user.get("role", "customer")
        st.session_state.must_change_password = bool(
            user.get("must_change_password", 0)
        )

        if user.get("_admin_flow"):
            st.session_state.view_mode = "admin_panel"
            st.session_state.admin_section = "overview"
        else:
            st.session_state.view_mode = "public"

        st.session_state.active_section = "overview"
        st.session_state.last_activity = datetime.now(timezone.utc)

        clear_otps(uid, "login")
        st.session_state.otp_stage = None
        st.session_state.otp_identifier = None
        st.session_state.otp_purpose = None
        st.session_state.otp_pending_user = None

        st.rerun()

    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("🔁 Resend OTP", key="login_otp_resend",
                     use_container_width=True):
            if not can_resend(uid, "login"):
                st.warning("Please wait before requesting another OTP.")
            else:
                new_otp = create_otp(uid, "login")
                sent, m = send_login_otp_email(
                    user.get("email", ""),
                    user.get("customer_name", "Customer"),
                    new_otp,
                )
                if sent:
                    st.success("📧 New OTP sent.")
                else:
                    st.error(f"Resend failed: {m}")
    with col_b:
        if st.button("⬅️ Back to Login", key="login_otp_back",
                     use_container_width=True):
            st.session_state.otp_stage = None
            st.session_state.otp_identifier = None
            st.session_state.otp_purpose = None
            st.session_state.otp_pending_user = None
            st.session_state.view_mode = "login"
            st.rerun()


def render_signup_page():

    if st.button("⬅️ Back to Home", key="signup_back_top"):
        st.session_state.view_mode = "public"
        st.rerun()

    col_left, col_right = st.columns([1, 1], gap="large")

    with col_left:
        st.markdown(
            '<div style="padding:44px 40px;'
            'background:linear-gradient(160deg, #1a1d29 0%, #2d1f4f 60%, #4338ca 100%);'
            'color:#ffffff;min-height:640px;border-radius:20px;">'
            '<div style="display:flex;align-items:center;gap:14px;">'
            '<div style="width:46px;height:46px;border-radius:12px;'
            'background:rgba(255,255,255,0.12);border:1px solid rgba(255,255,255,0.2);'
            'display:flex;align-items:center;justify-content:center;font-size:22px;">🛡️</div>'
            '<div><div style="font-size:17px;font-weight:800;color:#ffffff;line-height:1.1;">'
            'SecureCard Sentinel</div>'
            '<div style="font-size:11px;color:rgba(255,255,255,0.65);margin-top:2px;">'
            'Real-time fraud defense</div></div></div>'
            '<div style="font-size:30px;font-weight:800;color:#ffffff;'
            'letter-spacing:-0.8px;line-height:1.2;margin:32px 0 14px 0;">'
            'Create your account.</div>'
            '<div style="font-size:13px;color:rgba(255,255,255,0.75);'
            'line-height:1.65;margin-bottom:32px;">'
            'Set up your secure access in under a minute. We will '
            'email you an OTP to verify your identity.</div>'
            '<div style="display:flex;flex-direction:column;gap:16px;">'
            '<div style="display:flex;align-items:flex-start;gap:12px;">'
            '<div style="width:32px;height:32px;border-radius:8px;'
            'background:rgba(255,255,255,0.12);display:flex;'
            'align-items:center;justify-content:center;font-size:15px;flex-shrink:0;">1</div>'
            '<div><div style="font-size:13px;font-weight:700;color:#ffffff;">'
            'Verify your identity</div>'
            '<div style="font-size:11px;color:rgba(255,255,255,0.6);">'
            'Enter the Customer ID from your card statement</div></div></div>'
            '<div style="display:flex;align-items:flex-start;gap:12px;">'
            '<div style="width:32px;height:32px;border-radius:8px;'
            'background:rgba(255,255,255,0.12);display:flex;'
            'align-items:center;justify-content:center;font-size:15px;flex-shrink:0;">2</div>'
            '<div><div style="font-size:13px;font-weight:700;color:#ffffff;">'
            'Set a strong password</div>'
            '<div style="font-size:11px;color:rgba(255,255,255,0.6);">'
            'Minimum 8 characters with mixed case and digits</div></div></div>'
            '<div style="display:flex;align-items:flex-start;gap:12px;">'
            '<div style="width:32px;height:32px;border-radius:8px;'
            'background:rgba(255,255,255,0.12);display:flex;'
            'align-items:center;justify-content:center;font-size:15px;flex-shrink:0;">3</div>'
            '<div><div style="font-size:13px;font-weight:700;color:#ffffff;">'
            'Confirm email OTP</div>'
            '<div style="font-size:11px;color:rgba(255,255,255,0.6);">'
            'Enter the 6-digit code we send to your inbox</div></div></div>'
            '</div></div>',
            unsafe_allow_html=True
        )

    with col_right:
        st.markdown(
            '<div style="background:#ffffff;border:1px solid #e6e9f0;'
            'border-radius:20px 20px 0 0;padding:36px 32px 4px 32px;">'
            '<div style="font-size:26px;font-weight:800;color:#1a1d29;'
            'letter-spacing:-0.5px;margin-bottom:6px;">'
            '📝 Create account</div>'
            '<div style="font-size:13px;color:#7d8ba6;">'
            'Fill in the details below to get started</div>'
            '</div>',
            unsafe_allow_html=True
        )

        with st.form("signup_form"):
            name = st.text_input(
                "Customer Name",
                placeholder="Enter your full name"
            )
            email = st.text_input(
                "Email",
                placeholder="you@example.com"
            )
            cid = st.text_input(
                "Customer ID",
                placeholder="e.g. C001"
            )
            pwd = st.text_input(
                "Password",
                type="password",
                placeholder="Minimum 8 characters"
            )

            score, label, issues = password_strength(pwd)
            st.progress(score / 4)
            st.caption(f"Strength: **{label}**")
            if pwd and issues:
                st.caption("Missing: " + ", ".join(issues))

            cpwd = st.text_input(
                "Confirm Password",
                type="password",
                placeholder="Re-enter your password"
            )
            ok = st.form_submit_button(
                "🚀 Create Account",
                use_container_width=True,
                type="primary"
            )

        if ok:
            success, msg, user_id = signup_user(
                df, name, email, cid, pwd, cpwd,
                defer_activation=True,
            )

            if not success:
                st.error(msg)
                return

            normalized_email = email.strip().lower()
            otp = create_otp(normalized_email, "signup")
            sent, send_msg = send_signup_otp_email(
                normalized_email, name, otp
            )

            if not sent:
                st.error(f"Could not send OTP email: {send_msg}")
                return

            st.session_state.otp_stage = "signup_verify"
            st.session_state.otp_identifier = normalized_email
            st.session_state.otp_purpose = "signup"
            st.session_state.otp_pending_user = {
                "name": name,
                "email": email,
                "customer_id": cid,
                "user_id": user_id,
                "password": pwd,
            }

            st.success(f"📧 OTP sent to **{email}**. Check your inbox.")
            st.rerun()

        if st.button("⬅️ Back to Login", key="signup_back_bottom",
                     use_container_width=True):
            st.session_state.view_mode = "login"
            st.rerun()


def render_signup_otp_page():

    if st.button("⬅️ Cancel Signup", key="otp_signup_cancel"):
        pending = st.session_state.otp_pending_user or {}
        uid = pending.get("user_id")
        if uid:
            try:
                delete_pending_user(uid)
            except Exception:
                pass
        st.session_state.otp_stage = None
        st.session_state.otp_identifier = None
        st.session_state.otp_purpose = None
        st.session_state.otp_pending_user = None
        st.session_state.view_mode = "signup"
        st.rerun()

    email = st.session_state.otp_identifier

    st.markdown(
        '<div style="background:#ffffff;border:1px solid #e6e9f0;'
        'border-radius:20px;padding:36px 32px;max-width:520px;margin:40px auto;">'
        '<div style="font-size:26px;font-weight:800;color:#1a1d29;'
        'margin-bottom:6px;">📧 Verify your email</div>'
        f'<div style="font-size:13px;color:#7d8ba6;margin-bottom:22px;">'
        f'We sent a {OTP_EXPIRY_MINUTES}-minute OTP to <b>{email}</b>. '
        f'Enter it below to activate your account.</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    with st.form("signup_otp_form"):
        code = st.text_input(
            "Enter 6-digit OTP",
            max_chars=6,
            placeholder="••••••",
            key="signup_otp_input",
        )
        submit = st.form_submit_button(
            "✅ Verify & Activate", use_container_width=True, type="primary"
        )

    if submit:
        ok, msg = verify_otp(email, "signup", code)
        if not ok:
            st.error(msg)
            return

        pending = st.session_state.otp_pending_user or {}
        user_id = pending.get("user_id")

        activate_pending_user(user_id)

        sent, send_msg = send_userid_email(
            pending.get("email"),
            pending.get("name"),
            user_id,
            pending.get("password"),
        )

        if sent:
            st.success(
                f"✅ Account activated. User ID & password emailed "
                f"to {pending.get('email')}."
            )
        else:
            st.warning(
                f"Account activated. User ID: **{user_id}** "
                f"(email failed: {send_msg})"
            )

        clear_otps(email, "signup")
        st.session_state.otp_stage = None
        st.session_state.otp_identifier = None
        st.session_state.otp_purpose = None
        st.session_state.otp_pending_user = None
        st.session_state.view_mode = "login"
        st.info("➡️ Please log in with your new credentials.")

        if st.button("Go to Login", key="otp_signup_to_login",
                     type="primary"):
            st.rerun()

    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("🔁 Resend OTP", key="signup_otp_resend",
                     use_container_width=True):
            if not can_resend(email, "signup"):
                st.warning("Please wait before requesting another OTP.")
            else:
                pending = st.session_state.otp_pending_user or {}
                new_otp = create_otp(email, "signup")
                sent, m = send_signup_otp_email(
                    pending.get("email", email),
                    pending.get("name", ""),
                    new_otp,
                )
                if sent:
                    st.success("📧 New OTP sent.")
                else:
                    st.error(f"Resend failed: {m}")
    with col_b:
        if st.button("⬅️ Back to Signup", key="signup_otp_back",
                     use_container_width=True):
            pending = st.session_state.otp_pending_user or {}
            uid = pending.get("user_id")
            if uid:
                try:
                    delete_pending_user(uid)
                except Exception:
                    pass
            st.session_state.otp_stage = None
            st.session_state.otp_identifier = None
            st.session_state.otp_purpose = None
            st.session_state.otp_pending_user = None
            st.session_state.view_mode = "signup"
            st.rerun()


def render_forgot_password_page():

    if st.button("⬅️ Back to Login", key="forgot_back"):
        st.session_state.view_mode = "login"
        st.rerun()

    col_left, col_right = st.columns([1, 1], gap="large")

    with col_left:
        st.markdown(
            '<div style="padding:44px 40px;'
            'background:linear-gradient(160deg, #1a1d29 0%, #2d1f4f 60%, #4338ca 100%);'
            'color:#ffffff;min-height:500px;border-radius:20px;">'
            '<div style="display:flex;align-items:center;gap:14px;">'
            '<div style="width:46px;height:46px;border-radius:12px;'
            'background:rgba(255,255,255,0.12);border:1px solid rgba(255,255,255,0.2);'
            'display:flex;align-items:center;justify-content:center;font-size:22px;">🛡️</div>'
            '<div><div style="font-size:17px;font-weight:800;color:#ffffff;line-height:1.1;">'
            'SecureCard Sentinel</div>'
            '<div style="font-size:11px;color:rgba(255,255,255,0.65);margin-top:2px;">'
            'Real-time fraud defense</div></div></div>'
            '<div style="font-size:30px;font-weight:800;color:#ffffff;'
            'letter-spacing:-0.8px;line-height:1.2;margin:32px 0 14px 0;">'
            'Reset your password.</div>'
            '<div style="font-size:13px;color:rgba(255,255,255,0.75);'
            'line-height:1.65;margin-bottom:32px;">'
            'We will email you a new temporary password. For your '
            'security, you will be asked to change it after you log in.</div>'
            '<div style="display:flex;align-items:flex-start;gap:12px;">'
            '<div style="width:32px;height:32px;border-radius:8px;'
            'background:rgba(255,255,255,0.12);display:flex;'
            'align-items:center;justify-content:center;font-size:15px;flex-shrink:0;">📧</div>'
            '<div><div style="font-size:13px;font-weight:700;color:#ffffff;">'
            'Check your inbox</div>'
            '<div style="font-size:11px;color:rgba(255,255,255,0.6);">'
            'We will email you within seconds</div></div></div>'
            '</div>',
            unsafe_allow_html=True
        )

    with col_right:
        st.markdown(
            '<div style="background:#ffffff;border:1px solid #e6e9f0;'
            'border-radius:20px 20px 0 0;padding:36px 32px 4px 32px;">'
            '<div style="font-size:26px;font-weight:800;color:#1a1d29;'
            'letter-spacing:-0.5px;margin-bottom:6px;">'
            '🔑 Forgot password</div>'
            '<div style="font-size:13px;color:#7d8ba6;">'
            'Enter your User ID and registered email</div>'
            '</div>',
            unsafe_allow_html=True
        )

        with st.form("forgot_form"):
            uid = st.text_input("User ID")
            email = st.text_input("Registered Email")
            ok = st.form_submit_button(
                "📧 Send New Password",
                use_container_width=True,
                type="primary"
            )

        if ok:
            success, msg_or_name, new_password = reset_password(uid, email)

            if not success:
                st.error(msg_or_name)
                return

            customer_name = msg_or_name
            sent, send_msg = send_password_reset_email(
                email, customer_name, uid.strip().upper(), new_password
            )

            if sent:
                st.success(f"✅ New password emailed to **{email}**.")
            else:
                st.warning(f"Email failed: {send_msg}")
                st.info(f"Temp password: **{new_password}**")

            if st.button("Go to Login", key="forgot_to_login",
                         type="primary"):
                st.session_state.view_mode = "login"
                st.rerun()

        if st.button("⬅️ Back to Login", key="forgot_back_bottom",
                     use_container_width=True):
            st.session_state.view_mode = "login"
            st.rerun()


def render_admin_login_page():

    if st.button("⬅️ Back to Home", key="adminlogin_back"):
        st.session_state.view_mode = "public"
        st.rerun()

    col_left, col_right = st.columns([1, 1], gap="large")

    with col_left:
        st.markdown(
            '<div style="padding:44px 40px;'
            'background:linear-gradient(160deg, #1a1d29 0%, #4c1d1d 60%, #991b1b 100%);'
            'color:#ffffff;min-height:500px;border-radius:20px;">'
            '<div style="display:flex;align-items:center;gap:14px;">'
            '<div style="width:46px;height:46px;border-radius:12px;'
            'background:rgba(255,255,255,0.12);border:1px solid rgba(255,255,255,0.2);'
            'display:flex;align-items:center;justify-content:center;font-size:22px;">🛡️</div>'
            '<div><div style="font-size:17px;font-weight:800;color:#ffffff;line-height:1.1;">'
            'SecureCard Sentinel</div>'
            '<div style="font-size:11px;color:rgba(255,255,255,0.65);margin-top:2px;">'
            'Admin Console</div></div></div>'
            '<div style="font-size:30px;font-weight:800;color:#ffffff;'
            'letter-spacing:-0.8px;line-height:1.2;margin:32px 0 14px 0;">'
            'Restricted access.</div>'
            '<div style="font-size:13px;color:rgba(255,255,255,0.75);'
            'line-height:1.65;margin-bottom:32px;">'
            'This console is reserved for the platform administrator. '
            'Only the primary admin account has access here.</div>'
            '<div style="display:flex;align-items:flex-start;gap:12px;">'
            '<div style="width:32px;height:32px;border-radius:8px;'
            'background:rgba(255,255,255,0.12);display:flex;'
            'align-items:center;justify-content:center;font-size:15px;flex-shrink:0;">⚠️</div>'
            '<div><div style="font-size:13px;font-weight:700;color:#ffffff;">'
            'All actions are audited</div>'
            '<div style="font-size:11px;color:rgba(255,255,255,0.6);">'
            'Every login and operation is logged</div></div></div>'
            '</div>',
            unsafe_allow_html=True
        )

    with col_right:
        st.markdown(
            '<div style="background:#ffffff;border:1px solid #e6e9f0;'
            'border-radius:20px 20px 0 0;padding:36px 32px 4px 32px;">'
            '<div style="font-size:26px;font-weight:800;color:#1a1d29;'
            'letter-spacing:-0.5px;margin-bottom:6px;">'
            '🛡️ Admin sign in</div>'
            '<div style="font-size:13px;color:#7d8ba6;">'
            'Enter your admin credentials to continue</div>'
            '</div>',
            unsafe_allow_html=True
        )

        with st.form("admin_login_form"):
            uid = st.text_input("Admin User ID")
            pwd = st.text_input("Password", type="password")
            ok = st.form_submit_button(
                "🛡️ Sign in as Admin",
                use_container_width=True,
                type="primary"
            )

        if ok:
            success, msg, user = authenticate(uid, pwd)

            if not success:
                st.error(msg)
                return

            if user.get("role") != "admin":
                st.error(
                    "🚫 This account is not an admin. "
                    "Please use the regular Login."
                )
                return

            email = str(user.get("email", "")).strip()
            if not email:
                st.error("No email on file — cannot send OTP.")
                return

            otp = create_otp(uid.strip().upper(), "login")
            sent, send_msg = send_login_otp_email(
                email, "Admin", otp
            )

            if not sent:
                st.error(f"Could not send OTP: {send_msg}")
                return

            st.session_state.otp_stage = "login_verify"
            st.session_state.otp_identifier = uid.strip().upper()
            st.session_state.otp_purpose = "login"

            user["_admin_flow"] = True
            user["customer_name"] = "Admin"

            st.session_state.otp_pending_user = user

            st.success(f"📧 OTP sent to **{email}**. Check your inbox.")
            st.rerun()

        if st.button("⬅️ User Login", key="adminlogin_to_login",
                     use_container_width=True):
            st.session_state.view_mode = "login"
            st.rerun()


def render_kyc_form_page():
    token = st.session_state.get("kyc_token")
    if not token:
        st.error("No KYC token provided.")
        if st.button("⬅️ Back to Home", key="kyc_no_token_home"):
            st.session_state.kyc_token = None
            st.session_state.view_mode = "public"
            st.rerun()
        return

    app_row = validate_kyc_token(token)

    if not app_row:
        st.markdown(
            '<div class="card" style="max-width:600px;margin:60px auto;'
            'text-align:center;padding:44px 32px;">'
            '<div style="font-size:44px;margin-bottom:12px;">🔗</div>'
            '<div class="card-title" style="font-size:22px;">'
            'Invalid or Expired KYC Link</div>'
            '<div class="card-sub" style="font-size:13px;">'
            'This link is invalid, expired, or has already been used. '
            'Please contact the administrator to request a new link.'
            '</div>'
            '</div>',
            unsafe_allow_html=True
        )
        if st.button("⬅️ Back to Home", key="kyc_invalid_home"):
            st.session_state.kyc_token = None
            st.session_state.view_mode = "public"
            st.rerun()
        return

    customer_id = app_row["customer_id"]
    customer_email = app_row["customer_email"]
    request_id = app_row["request_id"]

    st.markdown(
        '<div class="fs-page-title">Complete Your KYC Verification</div>'
        f'<div class="fs-page-sub">'
        f'Customer ID <b>{customer_id}</b> · Request <b>{request_id}</b></div>',
        unsafe_allow_html=True
    )

    with st.form("kyc_form_public"):
        colA, colB = st.columns(2)

        with colA:
            full_name = st.text_input(
                "Full Legal Name *",
                placeholder="As on your government ID"
            )
            dob = st.date_input(
                "Date of Birth *",
                value=None,
                min_value=date(1900, 1, 1),
                max_value=date.today()
            )
            phone = st.text_input(
                "Registered Phone Number *",
                placeholder="+91XXXXXXXXXX"
            )

        with colB:
            st.text_input(
                "Customer ID (read-only)",
                value=customer_id,
                disabled=True
            )
            st.text_input(
                "Registered Email (read-only)",
                value=customer_email,
                disabled=True
            )
            id_type = st.selectbox(
                "Government ID Type *",
                GOVT_ID_TYPES,
            )

        residential_address = st.text_area(
            "Residential Address *",
            placeholder="House / Street / City / State / PIN"
        )

        st.markdown("**Document Uploads**")
        up_col1, up_col2 = st.columns(2)

        with up_col1:
            id_file = st.file_uploader(
                "Identity Document (PDF / JPG / PNG, max 5 MB)",
                type=["pdf", "jpg", "jpeg", "png"],
                key="kyc_id_file"
            )
        with up_col2:
            addr_file = st.file_uploader(
                "Address Proof (PDF / JPG / PNG, max 5 MB)",
                type=["pdf", "jpg", "jpeg", "png"],
                key="kyc_addr_file"
            )

        consent = st.checkbox(
            "I declare that the information provided above is true, "
            "accurate, and complete to the best of my knowledge. "
            "I consent to SecureCard Sentinel processing this data "
            "for KYC verification."
        )

        submit = st.form_submit_button(
            "📤 Submit KYC",
            type="primary",
            use_container_width=True
        )

        if submit:
            ok, msg = submit_kyc_application(
                raw_token=token,
                full_legal_name=full_name,
                date_of_birth=dob,
                phone=phone,
                residential_address=residential_address,
                id_type=id_type,
                id_file=id_file,
                address_file=addr_file,
                consent_given=consent,
            )

            if not ok:
                st.error(msg)
            else:
                try:
                    fresh_status = get_customer_kyc_status(customer_id)
                except Exception:
                    fresh_status = KYC_SUBMITTED

                try:
                    st.cache_data.clear()
                except Exception:
                    pass

                try:
                    send_kyc_submission_confirmation_email(
                        customer_email, full_name, request_id
                    )
                except Exception:
                    pass

                try:
                    admin_email = ""
                    for u in get_all_users():
                        if str(u.get("customer_id")) == ADMIN_CUSTOMER_ID:
                            admin_email = u.get("email", "")
                            break
                    if admin_email:
                        send_admin_new_request_notification(
                            admin_email=admin_email,
                            admin_name="Admin",
                            request_type="KYC SUBMISSION",
                            customer_id=customer_id,
                            request_id=request_id,
                            details=(
                                f"KYC form submitted by {customer_email}"
                            ),
                        )
                except Exception:
                    pass

                st.success(
                    "✅ Thank you! Your KYC application has been "
                    "submitted. Our compliance team will review it "
                    "shortly, and you will receive an email once a "
                    "decision is made."
                )

                st.info(
                    f"📋 Current KYC status: **{fresh_status}**  "
                    f"(Request ID: **{request_id}**)"
                )

                st.session_state.kyc_token = None

                if st.button(
                    "⬅️ Back to Home",
                    key="kyc_after_submit_home",
                    type="primary"
                ):
                    st.session_state.view_mode = "public"
                    st.rerun()
                return

    if st.button("⬅️ Back to Home", key="kyc_form_back"):
        st.session_state.kyc_token = None
        st.session_state.view_mode = "public"
        st.rerun()


def render_public_dashboard():

    st.markdown(
        '<div class="hero">'
        '<div class="hero-label">AI-Powered Fraud Defense</div>'
        '<div class="hero-title">'
        'Stop credit card fraud<br>before it happens.'
        '</div>'
        '<div class="hero-sub">'
        'SecureCard Sentinel combines deterministic rules with '
        'machine learning to detect anomalies in real time, '
        'route alerts to you and your nominees, and give you '
        'a complete audit trail of every transaction.'
        '</div>'
        '<div class="hero-cta-row">'
        '<span class="pill pill-blue">Live monitoring</span>&nbsp;'
        '<span class="pill pill-green">Instant alerts</span>&nbsp;'
        '<span class="pill pill-amber">Explainable AI</span>'
        '</div>'
        '</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="features-grid">'
        '<div class="feature-card">'
        '<div class="feature-icon">⚡</div>'
        '<div class="feature-title">Real-Time Detection</div>'
        '<div class="feature-desc">'
        'Every transaction is scored in milliseconds using a '
        'hybrid rule + ML engine.</div>'
        '</div>'
        '<div class="feature-card">'
        '<div class="feature-icon">🔔</div>'
        '<div class="feature-title">Instant Alerts</div>'
        '<div class="feature-desc">'
        'Fraud alerts go to your email and to your registered '
        'nominees automatically.</div>'
        '</div>'
        '<div class="feature-card">'
        '<div class="feature-icon">🧠</div>'
        '<div class="feature-title">Explainable AI</div>'
        '<div class="feature-desc">'
        'Every flagged transaction ships with the exact reasons '
        'and feature contributions.</div>'
        '</div>'
        '<div class="feature-card">'
        '<div class="feature-icon">🛡️</div>'
        '<div class="feature-title">Audit Trail</div>'
        '<div class="feature-desc">'
        'Complete history of every alert, dispatch, and decision '
        'across your account.</div>'
        '</div>'
        '</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="fs-page-title" style="margin-top:8px;">'
        'How It Works</div>'
        '<div class="fs-page-sub">'
        'Three layers of protection working together in real time</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="features-grid">'
        '<div class="feature-card">'
        '<div class="feature-icon">1</div>'
        '<div class="feature-title">Rule Engine</div>'
        '<div class="feature-desc">'
        'Deterministic checks on amount, location, time, '
        'velocity, and merchant category.</div>'
        '</div>'
        '<div class="feature-card">'
        '<div class="feature-icon">2</div>'
        '<div class="feature-title">ML Inference</div>'
        '<div class="feature-desc">'
        'A Random Forest model trained on your behavioural '
        'baseline scores each transaction.</div>'
        '</div>'
        '<div class="feature-card">'
        '<div class="feature-icon">3</div>'
        '<div class="feature-title">Combined Decision</div>'
        '<div class="feature-desc">'
        'Weighted fusion of rule + ML scores produces the '
        'final LEGITIMATE / SUSPICIOUS-FRAUD verdict.</div>'
        '</div>'
        '<div class="feature-card">'
        '<div class="feature-icon">4</div>'
        '<div class="feature-title">Automated Dispatch</div>'
        '<div class="feature-desc">'
        'Alert emails go to the customer and any registered '
        'nominees, with a full audit trail.</div>'
        '</div>'
        '</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="fs-page-title" style="margin-top:20px;">'
        'Trust & Security</div>'
        '<div class="fs-page-sub">'
        'Built with industry-standard safeguards</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="features-grid">'
        '<div class="feature-card">'
        '<div class="feature-icon">🔐</div>'
        '<div class="feature-title">Hashed Credentials</div>'
        '<div class="feature-desc">'
        'Passwords stored using Werkzeug PBKDF2 hashing — '
        'never in plain text.</div>'
        '</div>'
        '<div class="feature-card">'
        '<div class="feature-icon">📧</div>'
        '<div class="feature-title">OTP Two-Factor</div>'
        '<div class="feature-desc">'
        'Signup and login both require a one-time password '
        'delivered to your inbox.</div>'
        '</div>'
        '<div class="feature-card">'
        '<div class="feature-icon">🛡️</div>'
        '<div class="feature-title">Account Lockout</div>'
        '<div class="feature-desc">'
        'Automatic lock after repeated failed login attempts '
        'to block brute-force attacks.</div>'
        '</div>'
        '<div class="feature-card">'
        '<div class="feature-icon">📜</div>'
        '<div class="feature-title">Full Audit Trail</div>'
        '<div class="feature-desc">'
        'Every transaction, alert, and decision is logged '
        'for forensic review.</div>'
        '</div>'
        '</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="card" style="text-align:center;margin-top:24px;">'
        '<div class="card-title" style="font-size:18px;">'
        'Ready to monitor your own account?</div>'
        '<div class="card-sub" style="margin-bottom:16px;">'
        'Login or create a new account with the buttons above.'
        '</div>'
        '</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="site-footer">'
        'SecureCard Sentinel · Real-time fraud detection '
        '· Built with Streamlit'
        '</div>',
        unsafe_allow_html=True
    )


def render_customer_sidebar():

    st.sidebar.markdown(
        f'<div style="background:rgba(255,255,255,0.10);'
        f'border:1px solid rgba(255,255,255,0.14);'
        f'border-radius:12px;padding:12px 14px;margin-bottom:14px;">'
        f'<div style="font-size:10px;color:#c9cdf5;'
        f'text-transform:uppercase;letter-spacing:1.2px;'
        f'margin-bottom:4px;">Signed in as</div>'
        f'<div style="font-size:13px;font-weight:700;color:#ffffff;">'
        f'{st.session_state.customer_name}</div>'
        f'<div style="font-size:11px;color:#c9cdf5;margin-top:2px;'
        f'font-family:JetBrains Mono,monospace;">'
        f'ID: {st.session_state.customer_id}</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    sections = [
        ("card",        "💳  My Card"),
        ("overview",    "📊  Overview"),
        ("monitor",     "📡  Live Monitor"),
        ("history",     "📜  Transaction History"),
        ("my_requests", "📨  My Requests"),
        ("analytics",   "📈  Analytics"),
        ("alerts",      "📬  Alert Dispatch"),
        ("help",        "❓  Help & Support"),
        ("settings",    "⚙️  Settings"),
        ("manual",      "🧪  Manual Test"),
    ]

    for key, label in sections:
        if st.sidebar.button(
            label,
            use_container_width=True,
            key=f"nav_{key}"
        ):
            st.session_state.active_section = key
            st.rerun()

    st.sidebar.divider()
    st.sidebar.markdown(
        f'<div style="font-size:11px;color:#c9cdf5;">'
        f'⏱️ Auto-logout after {SESSION_TIMEOUT_MINUTES} min idle'
        f'</div>',
        unsafe_allow_html=True
    )

    st.sidebar.divider()
    st.sidebar.markdown("#### 💬 Ask Sentinel")

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    for msg in st.session_state.chat_history:
        with st.sidebar.chat_message(msg["role"]):
            st.write(msg["content"])

    user_question = st.sidebar.chat_input(
        "Ask about your account…",
        key="sidebar_chat_input",
    )

    if user_question:
        st.session_state.chat_history.append(
            {"role": "user", "content": user_question}
        )
        with st.sidebar.chat_message("user"):
            st.write(user_question)

        ctx = {
            "customer_id": st.session_state.customer_id,
            "role": "admin" if st.session_state.user_role == "admin" else "customer",
        }

        with st.sidebar.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    reply = chat_completion(
                        history=st.session_state.chat_history,
                        ctx=ctx,
                    )
                except Exception as e:
                    reply = f"⚠️ Error: {e}"
                st.write(reply)

        st.session_state.chat_history.append(
            {"role": "assistant", "content": reply}
        )


# ============================================================
# SECTION: CARD
# ============================================================

def section_card():

    my_profile = profiles.get(st.session_state.customer_id)
    if my_profile is None:
        st.warning("No profile data found for your Customer ID.")
        return

    card_number = str(my_profile.get("card_number", "") or "")
    card_expiry = str(my_profile.get("card_expiry", "") or "")
    card_type   = str(my_profile.get("card_type", "") or "VISA").upper()
    card_holder = str(my_profile.get("name", "") or "")
    customer_id = str(my_profile.get("customer_id", "") or "")
    email       = str(my_profile.get("email", "") or "—")
    phone       = str(my_profile.get("phone", "") or "—")
    location    = str(my_profile.get("profile_location", "") or "—")

    if card_number:
        parts = card_number.replace("-", " ").split()
        if len(parts) == 4:
            first4, last4 = parts[0], parts[3]
        else:
            digits = card_number.replace(" ", "")
            first4, last4 = digits[:4], digits[-4:]
    else:
        first4, last4 = "••••", "••••"

    try:
        usual_start = int(my_profile.get("usual_start_hour", 0))
        usual_end = int(my_profile.get("usual_end_hour", 0))
        usual_hours = f"{usual_start:02d}:00 – {usual_end:02d}:00"
    except Exception:
        usual_hours = "—"

    avg_amount = float(my_profile.get("avg_amount", 0) or 0)
    max_amount = float(my_profile.get("max_amount", 0) or 0)
    min_amount = float(my_profile.get("min_amount", 0) or 0)

    st.markdown(
        '<div class="fs-page-title">My Card</div>'
        '<div class="fs-page-sub">'
        'Your card, spending baseline, and security profile</div>',
        unsafe_allow_html=True
    )

    col_left, col_right = st.columns([1.1, 1])

    with col_left:
        st.markdown(
            f'<div class="fs-card">'
            f'<div style="display:flex;justify-content:space-between;'
            f'align-items:flex-start;margin-bottom:26px;">'
            f'<div class="fs-chip"></div>'
            f'<div class="fs-visa">{card_type}</div>'
            f'</div>'
            f'<div class="fs-card-number">'
            f'{first4}<span class="mask"> •••• •••• </span>{last4}'
            f'</div>'
            f'<div style="display:grid;grid-template-columns:1.6fr 1fr 1fr;'
            f'gap:14px;margin-top:26px;">'
            f'<div>'
            f'<div class="fs-card-label">Card Holder</div>'
            f'<div class="fs-card-value">{card_holder.upper()}</div>'
            f'</div>'
            f'<div>'
            f'<div class="fs-card-label">Expires</div>'
            f'<div class="fs-card-value">{card_expiry}</div>'
            f'</div>'
            f'<div>'
            f'<div class="fs-card-label">Customer ID</div>'
            f'<div class="fs-card-value">{customer_id}</div>'
            f'</div>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True
        )

        st.markdown(
            '<div style="margin-top:14px;">'
            '<span class="fs-badge fs-badge-blue">🔐 Luhn Verified</span>&nbsp;'
            '<span class="fs-badge fs-badge-green">✓ Active</span>&nbsp;'
            '<span class="fs-badge fs-badge-gold">Protected</span>'
            '</div>',
            unsafe_allow_html=True
        )

        st.markdown(
            f'<div class="card" style="margin-top:20px;">'
            f'<div class="card-title">Card Spending Limits</div>'
            f'<div class="card-sub">Baseline derived from your history</div>'
            f'<div style="display:grid;grid-template-columns:repeat(3,1fr);'
            f'gap:12px;">'

            f'<div style="background:#ffffff;border:1px solid #e6e9f0;'
            f'border-radius:12px;padding:14px 12px;min-width:0;">'
            f'<div style="font-size:10px;color:#7d8ba6;'
            f'text-transform:uppercase;letter-spacing:1.2px;'
            f'margin-bottom:8px;">Min</div>'
            f'<div style="font-size:20px;font-weight:800;'
            f'color:#1a1d29;letter-spacing:-0.5px;'
            f'white-space:nowrap;overflow:hidden;'
            f'text-overflow:ellipsis;">₹{min_amount:,.0f}</div>'
            f'</div>'

            f'<div style="background:#ffffff;border:1px solid #e6e9f0;'
            f'border-radius:12px;padding:14px 12px;min-width:0;">'
            f'<div style="font-size:10px;color:#7d8ba6;'
            f'text-transform:uppercase;letter-spacing:1.2px;'
            f'margin-bottom:8px;">Average</div>'
            f'<div style="font-size:20px;font-weight:800;'
            f'color:#1a1d29;letter-spacing:-0.5px;'
            f'white-space:nowrap;overflow:hidden;'
            f'text-overflow:ellipsis;">₹{avg_amount:,.0f}</div>'
            f'</div>'

            f'<div style="background:#ffffff;border:1px solid #e6e9f0;'
            f'border-radius:12px;padding:14px 12px;min-width:0;">'
            f'<div style="font-size:10px;color:#7d8ba6;'
            f'text-transform:uppercase;letter-spacing:1.2px;'
            f'margin-bottom:8px;">Max</div>'
            f'<div style="font-size:20px;font-weight:800;'
            f'color:#1a1d29;letter-spacing:-0.5px;'
            f'white-space:nowrap;overflow:hidden;'
            f'text-overflow:ellipsis;">₹{max_amount:,.0f}</div>'
            f'</div>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True
        )

    with col_right:
        st.markdown(
            f'<div class="card">'
            f'<div style="display:flex;justify-content:space-between;'
            f'align-items:center;">'
            f'<div class="card-title">Customer Profile</div>'
            f'<span class="fs-badge fs-badge-green">Verified</span>'
            f'</div>'
            f'<div class="card-sub">Linked identity & contact</div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Name</span>'
            f'<span class="fs-kv-val">{card_holder}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Customer ID</span>'
            f'<span class="fs-kv-val">{customer_id}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Email</span>'
            f'<span class="fs-kv-val">{email}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Phone</span>'
            f'<span class="fs-kv-val">{phone}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Location</span>'
            f'<span class="fs-kv-val">{location}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Active Hours</span>'
            f'<span class="fs-kv-val">{usual_hours}</span></div>'
            f'</div>',
            unsafe_allow_html=True
        )

        try:
            _cust_kyc = get_customer_kyc_status(customer_id)
            st.markdown(
                f'<div class="card">'
                f'<div style="display:flex;justify-content:space-between;'
                f'align-items:center;">'
                f'<div class="card-title">KYC Status</div>'
                f'{_kyc_status_pill(_cust_kyc)}'
                f'</div>'
                f'<div class="card-sub">'
                f'Compliance verification state</div>'
                f'</div>',
                unsafe_allow_html=True
            )
        except Exception:
            pass

        st.markdown(
            f'<div class="card">'
            f'<div style="display:flex;justify-content:space-between;'
            f'align-items:center;">'
            f'<div class="card-title">Card Security Controls</div>'
            f'<span class="fs-badge fs-badge-coral">Active</span>'
            f'</div>'
            f'<div class="card-sub">Protections applied to this card</div>'
            f'<div class="fs-kv"><span class="fs-kv-key">'
            f'🔒 Real-time monitoring</span>'
            f'<span class="fs-kv-val">ON</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">'
            f'🌍 Cross-border alert</span>'
            f'<span class="fs-kv-val">ON</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">'
            f'⏱️ Velocity limit</span>'
            f'<span class="fs-kv-val">4 / 30 min</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">'
            f'🚨 High-value alert</span>'
            f'<span class="fs-kv-val">&gt; ₹{max_amount * 1.5:,.0f}</span></div>'
            f'</div>',
            unsafe_allow_html=True
        )

    st.divider()
    st.subheader("👤 Full Profile")

    profile_rows = [
        ("Customer ID",    customer_id),
        ("Name",           card_holder),
        ("Email",          email),
        ("Phone",          phone),
        ("Usual Location", location),
        ("Usual Hours",    usual_hours),
        ("Card Type",      card_type),
        ("Card Expiry",    card_expiry),
        ("Card Last 4",    last4),
        ("Min Amount",     f"₹{min_amount:,.2f}"),
        ("Avg Amount",     f"₹{avg_amount:,.2f}"),
        ("Max Amount",     f"₹{max_amount:,.2f}"),
    ]

    profile_df = pd.DataFrame(profile_rows, columns=["Field", "Value"])
    st.dataframe(
        profile_df.astype(str),
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# SECTION: HELP & SUPPORT
# ============================================================

def section_help():
    """Customer-facing Help & Support with ticketing."""

    st.markdown(
        '<div class="fs-page-title">❓ Help & Support</div>'
        '<div class="fs-page-sub">'
        'Raise a ticket, report a complaint, or get help from our team. '
        'Every ticket gets a unique ID and you will receive email '
        'updates as the admin replies.</div>',
        unsafe_allow_html=True
    )

    customer_id  = st.session_state.customer_id
    user_id      = st.session_state.user_id
    cust_name    = st.session_state.customer_name
    cust_email   = st.session_state.user_email

    my_tickets = list_tickets_for_customer(customer_id, limit=200)
    counts = {s: 0 for s in HELP_STATUSES}
    for t in my_tickets:
        s = t.get("status", "OPEN")
        if s in counts:
            counts[s] += 1
    open_like = counts["OPEN"] + counts["IN_PROGRESS"]

    st.markdown(
        f'<div class="kpi-row">'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">My Tickets</div>'
        f'<div class="kpi-value">{len(my_tickets)}</div>'
        f'<div class="kpi-sub"><span class="pill pill-blue">All</span></div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Open / In Progress</div>'
        f'<div class="kpi-value" style="color:#d98a1a;">{open_like}</div>'
        f'<div class="kpi-sub"><span class="pill pill-amber">Active</span></div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Resolved</div>'
        f'<div class="kpi-value" style="color:#067f57;">'
        f'{counts["RESOLVED"]}</div>'
        f'<div class="kpi-sub"><span class="pill pill-green">Done</span></div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Closed</div>'
        f'<div class="kpi-value" style="color:#676c7a;">'
        f'{counts["CLOSED"]}</div>'
        f'<div class="kpi-sub"><span class="pill pill-gray">Archived</span></div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    tab_new, tab_list = st.tabs(["➕ Raise a Ticket", "📋 My Tickets"])

    with tab_new:
        st.markdown("#### New Help / Complaint Ticket")

        with st.form("new_help_ticket_form"):
            col_a, col_b = st.columns(2)
            with col_a:
                category = st.selectbox("Category", HELP_CATEGORIES)
                priority = st.selectbox(
                    "Priority", HELP_PRIORITIES, index=1
                )
            with col_b:
                subject = st.text_input(
                    "Subject *",
                    placeholder="Short summary of the issue",
                )

            description = st.text_area(
                "Describe your issue / complaint *",
                placeholder="Tell us exactly what happened...",
                height=160,
            )

            submit = st.form_submit_button(
                "📨 Submit Ticket",
                type="primary",
                use_container_width=True,
            )

            if submit:
                ticket, err = create_help_ticket(
                    customer_id=customer_id,
                    user_id=user_id,
                    customer_name=cust_name,
                    customer_email=cust_email,
                    category=category,
                    subject=subject,
                    description=description,
                    priority=priority,
                )
                if err:
                    st.error(err)
                else:
                    tid = ticket["ticket_id"]
                    st.success(
                        f"✅ Ticket **{tid}** created. "
                        f"We will email you when the admin responds."
                    )

                    try:
                        send_help_ticket_created_email_customer(
                            cust_email, cust_name, tid,
                            subject, category,
                        )
                    except Exception:
                        pass

                    try:
                        admin_email = ""
                        admin_name = "Admin"
                        for u in get_all_users():
                            if str(u.get("customer_id")) == ADMIN_CUSTOMER_ID:
                                admin_email = u.get("email", "")
                                admin_name = u.get("customer_name", "Admin")
                                break
                        if admin_email:
                            send_help_ticket_created_email_admin(
                                admin_email=admin_email,
                                admin_name=admin_name,
                                ticket_id=tid,
                                customer_id=customer_id,
                                customer_name=cust_name,
                                subject=subject,
                                category=category,
                                priority=priority,
                            )
                    except Exception:
                        pass

                    st.rerun()

    with tab_list:
        if not my_tickets:
            st.info("You have not raised any tickets yet.")
        else:
            for t in my_tickets:
                status = t.get("status", "OPEN")
                priority = t.get("priority", "NORMAL")
                tid = t["ticket_id"]

                status_pill = {
                    "OPEN":         "pill-blue",
                    "IN_PROGRESS":  "pill-amber",
                    "RESOLVED":     "pill-green",
                    "CLOSED":       "pill-gray",
                }.get(status, "pill-gray")

                prio_pill = {
                    "LOW":     "pill-gray",
                    "NORMAL":  "pill-blue",
                    "HIGH":    "pill-amber",
                    "URGENT":  "pill-red",
                }.get(priority, "pill-gray")

                header = (
                    f"**{tid}** — {t['subject']} "
                    f"· {status}"
                )

                with st.expander(header, expanded=False):
                    st.markdown(
                        f'<span class="pill {status_pill}">{status}</span> '
                        f'<span class="pill {prio_pill}">{priority}</span> '
                        f'<span class="pill pill-gray">{t["category"]}</span>',
                        unsafe_allow_html=True,
                    )
                    st.write(
                        f"**Created:** {t.get('created_at')}"
                    )
                    st.write(
                        f"**Updated:** {t.get('updated_at')}"
                    )
                    st.markdown("**Original description:**")
                    st.info(t.get("description") or "—")

                    st.markdown("**Conversation:**")
                    msgs = get_ticket_messages(tid)
                    if not msgs:
                        st.caption("No replies yet.")
                    for m in msgs:
                        role = m.get("author_role", "customer")
                        bubble_bg = (
                            "#eef1fb" if role == "admin" else "#f9fafb"
                        )
                        who = "Support Team" if role == "admin" else "You"
                        st.markdown(
                            f'<div style="background:{bubble_bg};'
                            f'border:1px solid #e6e9f0;border-radius:10px;'
                            f'padding:10px 14px;margin-bottom:8px;">'
                            f'<div style="font-size:11px;color:#7d8ba6;'
                            f'margin-bottom:4px;">'
                            f'<b>{who}</b> · {m.get("created_at", "")}'
                            f'</div>'
                            f'<div style="white-space:pre-wrap;'
                            f'color:#1a1d29;">'
                            f'{html_escape_for_display(m.get("message", ""))}'
                            f'</div>'
                            f'</div>',
                            unsafe_allow_html=True,
                        )

                    if status != "CLOSED":
                        with st.form(f"cust_reply_{tid}"):
                            reply_text = st.text_area(
                                "Your reply",
                                key=f"cust_reply_text_{tid}",
                                height=100,
                            )
                            send_reply = st.form_submit_button(
                                "📨 Send Reply",
                                type="primary",
                            )
                            if send_reply:
                                ok, msg_ = add_ticket_message(
                                    ticket_id=tid,
                                    author_id=user_id,
                                    author_role="customer",
                                    author_name=cust_name,
                                    message=reply_text,
                                )
                                if ok:
                                    try:
                                        for u in get_all_users():
                                            if str(u.get("customer_id")) == ADMIN_CUSTOMER_ID:
                                                send_help_ticket_created_email_admin(
                                                    admin_email=u["email"],
                                                    admin_name=u.get("customer_name", "Admin"),
                                                    ticket_id=tid,
                                                    customer_id=customer_id,
                                                    customer_name=cust_name,
                                                    subject=t["subject"],
                                                    category=t["category"],
                                                    priority=t.get("priority", "NORMAL"),
                                                )
                                                break
                                    except Exception:
                                        pass
                                    st.success("Reply sent.")
                                    st.rerun()
                                else:
                                    st.error(msg_)

                    if status == "RESOLVED" and not t.get("rating"):
                        st.markdown("**How was our support?**")
                        rating = st.slider(
                            "Rate (1–5)",
                            1, 5, 5,
                            key=f"rate_{tid}",
                        )
                        if st.button("Submit Rating", key=f"rate_btn_{tid}"):
                            ok, msg_ = set_ticket_rating(
                                tid, rating, customer_id
                            )
                            if ok:
                                st.success(msg_)
                                st.rerun()
                            else:
                                st.error(msg_)


# ============================================================
# SECTION: OVERVIEW
# ============================================================

def section_overview():

    st.markdown(
        '<div class="fs-page-title">System & Account Overview</div>'
        '<div class="fs-page-sub">'
        'Real-time telemetry, protective posture, and quick '
        'operational summary</div>',
        unsafe_allow_html=True
    )

    stats = get_statistics(customer_id=st.session_state.customer_id)

    total  = int(stats.get("total", 0))
    fraud  = int(stats.get("fraud", 0))
    legit  = int(stats.get("legitimate", 0))
    alerts = int(stats.get("alerts", 0))

    if total > 0:
        fraud_rate = (fraud / total) * 100
        legit_rate = (legit / total) * 100
    else:
        fraud_rate = 0.0
        legit_rate = 0.0

    st.markdown(
        f'<div class="kpi-row">'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Total Transactions</div>'
        f'<div class="kpi-value">{total:,}</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-blue">Live</span></div>'
        f'</div>'
        f'<div class="kpi-card danger">'
        f'<div class="kpi-label">Fraud Detected</div>'
        f'<div class="kpi-value">{fraud:,}'
        f'<span class="kpi-delta down">{fraud_rate:.1f}%</span>'
        f'</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-red">● {fraud} flagged</span></div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Legitimate</div>'
        f'<div class="kpi-value">{legit:,}'
        f'<span class="kpi-delta up">{legit_rate:.1f}%</span>'
        f'</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-green">✓ Approved</span></div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Alerts Sent</div>'
        f'<div class="kpi-value">{alerts:,}</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-amber">📧 Delivered</span></div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        if total > 0:
            donut_df = pd.DataFrame({
                "Status": ["Fraud / Suspicious", "Legitimate"],
                "Count":  [fraud, legit],
            })
            fig_donut = px.pie(
                donut_df,
                names="Status",
                values="Count",
                hole=0.62,
                title="Fraud vs Legitimate Transactions",
                color="Status",
                color_discrete_map={
                    "Fraud / Suspicious": "#e2483c",
                    "Legitimate": "#10b981",
                },
            )
            fig_donut.update_traces(
                textposition="outside",
                textinfo="percent+label",
                hovertemplate=(
                    "%{label}<br>%{value} txns<br>"
                    "%{percent}<extra></extra>"
                ),
            )
            fig_donut.update_layout(
                paper_bgcolor="#fffdf8",
                plot_bgcolor="#fffdf8",
                font_color="#0f1326",
                font_family="Inter",
                showlegend=True,
                legend=dict(orientation="h", y=-0.15),
                margin=dict(l=10, r=10, t=50, b=10),
            )
            fig_donut.add_annotation(
                text=(
                    f"<b>{total}</b><br>"
                    f"<span style='font-size:11px;color:#8b93a6;'>Total</span>"
                ),
                x=0.5, y=0.5, showarrow=False,
                font=dict(size=22, color="#0f1326"),
            )
            st.plotly_chart(fig_donut, use_container_width=True)
        else:
            st.info(
                "No transactions yet — donut chart will appear "
                "once data is available."
            )

    with chart_col2:
        if total > 0:
            alerts_unfired = max(fraud - alerts, 0)
            alert_df = pd.DataFrame({
                "Bucket": [
                    "Fraud Alerts Delivered",
                    "Fraud (no alert)",
                    "Legitimate",
                ],
                "Count": [alerts, alerts_unfired, legit],
            })
            fig_alerts = px.pie(
                alert_df,
                names="Bucket",
                values="Count",
                hole=0.62,
                title="Alert Dispatch Breakdown",
                color="Bucket",
                color_discrete_map={
                    "Fraud Alerts Delivered": "#d98a1a",
                    "Fraud (no alert)": "#e2483c",
                    "Legitimate": "#10b981",
                },
            )
            fig_alerts.update_traces(
                textposition="outside",
                textinfo="percent+label",
                hovertemplate=(
                    "%{label}<br>%{value}<br>%{percent}<extra></extra>"
                ),
            )
            fig_alerts.update_layout(
                paper_bgcolor="#fffdf8",
                plot_bgcolor="#fffdf8",
                font_color="#0f1326",
                font_family="Inter",
                showlegend=True,
                legend=dict(orientation="h", y=-0.15),
                margin=dict(l=10, r=10, t=50, b=10),
            )
            fig_alerts.add_annotation(
                text=(
                    f"<b>{alerts}</b><br>"
                    f"<span style='font-size:11px;color:#8b93a6;'>Alerts</span>"
                ),
                x=0.5, y=0.5, showarrow=False,
                font=dict(size=22, color="#0f1326"),
            )
            st.plotly_chart(fig_alerts, use_container_width=True)
        else:
            st.info(
                "Alert breakdown will appear once transactions are recorded."
            )

    col_left, col_right = st.columns([1.5, 1])

    with col_left:
        try:
            recent_df = get_filtered_transactions(
                customer_id=st.session_state.customer_id,
                limit=3
            )
        except Exception:
            recent_df = pd.DataFrame()

        summary_rows_html = ""
        if not recent_df.empty:
            for _, row in recent_df.iterrows():
                status = str(row.get("final_status", "LEGITIMATE")).upper()
                tid = str(row.get("transaction_id", "—"))
                amt = float(row.get("amount", 0) or 0)
                loc = str(row.get("location", "—"))

                if status == "FRAUD":
                    icon_html = "⚠"
                    pill_class = "pill-red"
                    desc = f"Suspicious activity in {loc}"
                else:
                    icon_html = "✓"
                    pill_class = "pill-green"
                    desc = f"Approved transaction in {loc}"

                summary_rows_html += (
                    f'<div style="display:flex;align-items:center;gap:12px;'
                    f'padding:12px;background:#f9fafb;'
                    f'border:1px solid #e6e9f0;border-radius:10px;'
                    f'margin-bottom:8px;">'
                    f'<div style="width:34px;height:34px;border-radius:8px;'
                    f'background:#eef1fb;color:#4c5bd4;display:flex;'
                    f'align-items:center;justify-content:center;'
                    f'font-size:15px;">{icon_html}</div>'
                    f'<div style="flex:1;">'
                    f'<div style="font-family:JetBrains Mono,monospace;'
                    f'font-size:12px;font-weight:600;color:#0f1326;">'
                    f'{tid}</div>'
                    f'<div style="font-size:11px;color:#8b93a6;'
                    f'margin-top:2px;">{desc}</div>'
                    f'</div>'
                    f'<div style="text-align:right;font-size:13px;'
                    f'font-weight:700;color:#0f1326;">'
                    f'₹{amt:,.0f}<br>'
                    f'<span class="pill {pill_class}" '
                    f'style="margin-top:2px;">{status}</span>'
                    f'</div>'
                    f'</div>'
                )
        else:
            summary_rows_html = (
                '<div style="color:#8b93a6;font-size:12px;'
                'padding:10px 0;">'
                'No recent transactions yet. Start the '
                '<b>Live Monitor</b> to generate some.'
                '</div>'
            )

        st.markdown(
            f'<div class="card">'
            f'<div style="display:flex;justify-content:space-between;'
            f'align-items:center;margin-bottom:14px;">'
            f'<div>'
            f'<div class="card-title">Quick Threat Summary</div>'
            f'<div class="card-sub">Latest 3 transactions reviewed</div>'
            f'</div>'
            f'<span class="pill pill-blue">Auto</span>'
            f'</div>'
            f'{summary_rows_html}'
            f'</div>',
            unsafe_allow_html=True
        )

    with col_right:
        if total > 0:
            ai_score = max(50.0, 100.0 - (fraud_rate * 2.5))
        else:
            ai_score = 98.4

        frozen = bool(st.session_state.get("emergency_freeze", False))
        tm_active = is_travel_mode_active(st.session_state.customer_id)

        freeze_badge = (
            '<span class="pill pill-red">FROZEN</span>'
            if frozen
            else '<span class="pill pill-green">Active</span>'
        )

        travel_color = "#4c5bd4" if tm_active else "#9ca3af"
        travel_label = "ON" if tm_active else "OFF"

        st.markdown(
            f'<div class="card">'
            f'<div style="display:flex;justify-content:space-between;'
            f'align-items:center;">'
            f'<div>'
            f'<div class="card-title">Security Posture</div>'
            f'<div class="card-sub">Protections currently active</div>'
            f'</div>'
            f'{freeze_badge}'
            f'</div>'
            f'<div style="background:#eef1fb;border:1px solid #d9dff2;'
            f'border-radius:12px;padding:16px 18px;margin-bottom:14px;">'
            f'<div style="font-size:10px;color:#8b93a6;'
            f'text-transform:uppercase;letter-spacing:1.2px;">'
            f'AI Confidence Score</div>'
            f'<div style="font-size:32px;font-weight:800;color:#0f1326;'
            f'letter-spacing:-1px;margin-top:2px;">{ai_score:.1f}%</div>'
            f'<div style="font-size:11px;color:#8b93a6;margin-top:4px;">'
            f'Behavioural model calibrated from your history</div>'
            f'</div>'
            f'<div class="fs-kv">'
            f'<span class="fs-kv-key">Travel Mode</span>'
            f'<span class="fs-kv-val" style="color:{travel_color};">'
            f'{travel_label}</span></div>'
            f'</div>',
            unsafe_allow_html=True
        )

        if frozen:
            st.error(
                "🚨 **Account is FROZEN.** All new transactions are "
                "blocked. Unfreeze from **Settings → Card Controls**."
            )

    st.markdown(
        '<div class="card-title" style="margin-top:14px;">'
        'Recent Transactions</div>'
        '<div class="card-sub" style="margin-bottom:12px;">'
        'Active processing stream for your account</div>',
        unsafe_allow_html=True
    )

    try:
        recent_all = get_filtered_transactions(
            customer_id=st.session_state.customer_id,
            limit=10
        )
    except Exception:
        recent_all = pd.DataFrame()

    if not recent_all.empty:
        columns = [
            "transaction_time", "transaction_id", "amount",
            "location", "combined_score", "final_status"
        ]
        available = [c for c in columns if c in recent_all.columns]
        st.dataframe(
            recent_all[available].astype(str),
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No transactions recorded yet.")


# ============================================================
# SECTION: LIVE MONITOR
# ============================================================

def section_monitor():
    st.markdown(
        '<div class="fs-page-title">Live Transaction Monitor</div>'
        '<div class="fs-page-sub">'
        'Continuous inference pipeline on active transaction streams '
        'with automated anomaly dispatch.</div>',
        unsafe_allow_html=True
    )

    if is_card_blocked(st.session_state.customer_id):
        _st = get_card_state(st.session_state.customer_id)
        st.error(
            f"🔒 **Card is BLOCKED.** Reason: "
            f"**{_st.get('block_reason') or 'N/A'}** "
            f"(since {_st.get('blocked_at') or '—'}). "
            f"Unblock from **Settings → Card Controls** to resume."
        )
        return

    if st.session_state.get("emergency_freeze", False):
        st.error(
            "🚨 **Account Frozen.** Live monitoring is paused. "
            "Unfreeze from **Settings → Card Controls** to resume."
        )
        return

    selected_customer = st.session_state.customer_id
    selected_profile = profiles.get(selected_customer)

    if selected_profile is None:
        st.error(f"No profile for Customer ID {selected_customer}.")
        return

    email = get_customer_email(df, selected_customer)
    stream_id = f"LIVE-{selected_customer}"

    if st.session_state.monitoring_active:
        dot_class = "lm-dot-live"
        status_text = "TELEMETRY STREAM: ACTIVE"
    else:
        dot_class = "lm-dot-idle"
        status_text = "TELEMETRY STREAM: IDLE"

    _last_txn = st.session_state.get("monitor_last_txn_at")
    _last_txn_txt = fmt_ist(_last_txn) if _last_txn else "—"

    st.markdown(
        f'<div class="lm-status-bar">'
        f'<div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">'
        f'<span class="{dot_class}"></span>'
        f'<span class="lm-status-label">{status_text}</span>'
        f'<span class="lm-status-chip">Stream ID: {stream_id}</span>'
        f'<span class="lm-status-chip">Last txn: {_last_txn_txt}</span>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    clock_col1, clock_col2 = st.columns([1, 1])
    with clock_col1:
        if st.session_state.monitoring_active:
            render_live_clock(
                key="mon_live_clock",
                prefix="🕒 Live Time (IST)",
            )
    with clock_col2:
        _started = st.session_state.get("monitor_started_at")
        if st.session_state.monitoring_active and _started:
            st.markdown(
                f'<div style="display:inline-flex;align-items:center;gap:10px;'
                f'background:#e7f9f0;border:1px solid #a7f3d0;'
                f'border-radius:10px;padding:8px 14px;'
                f'font-family:JetBrains Mono,monospace;">'
                f'<span style="font-size:11px;color:#067f57;'
                f'text-transform:uppercase;letter-spacing:1.2px;">'
                f'▶ Monitor Started</span>'
                f'<span style="font-size:14px;font-weight:700;color:#0f1326;">'
                f'{fmt_ist(_started)}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
        elif not st.session_state.monitoring_active:
            st.markdown(
                '<div style="display:inline-flex;align-items:center;gap:10px;'
                'background:#f1f0ec;border:1px solid #e6e2d8;'
                'border-radius:10px;padding:8px 14px;'
                'font-family:JetBrains Mono,monospace;">'
                '<span style="font-size:11px;color:#9ca3af;'
                'text-transform:uppercase;letter-spacing:1.2px;">'
                '▶ Monitor Stopped</span>'
                '<span style="font-size:14px;font-weight:700;color:#6b7386;">'
                'Not running</span></div>',
                unsafe_allow_html=True,
            )

    _tm = get_travel_mode(selected_customer)
    if _tm:
        st.markdown(
            f'<div style="background:#eef1fb;border:1px solid #c7d2fe;'
            f'border-radius:10px;padding:10px 14px;margin-bottom:12px;'
            f'font-size:12px;color:#4c5bd4;">'
            f'✈️ <b>Travel Mode ACTIVE</b> — {_tm["destination"]} '
            f'({_tm["start_date"]} → {_tm["end_date"]}). '
            f'Location-mismatch risk reduced for transactions in '
            f'this window. All other fraud checks remain active.'
            f'</div>',
            unsafe_allow_html=True
        )

    act_col1, act_col2, act_col3 = st.columns([3, 1, 1])

    with act_col1:
        if email:
            st.caption(f"📧 Alerts routed to: **{email}**")
        else:
            st.caption("⚠️ No email registered for this Customer ID")

    with act_col2:
        if st.button(
            "▶️ Start Monitor",
            use_container_width=True,
            key="mon_start",
            type="primary"
        ):
            st.session_state.monitoring_active = True
            st.session_state.monitor_started_at = now_ist()
            st.session_state.monitor_last_txn_at = None
            st.rerun()

    with act_col3:
        if st.button(
            "⏹️ Stop Monitor",
            use_container_width=True,
            key="mon_stop"
        ):
            st.session_state.monitoring_active = False
            st.session_state.monitor_started_at = None
            st.session_state.monitor_last_txn_at = None
            st.rerun()

    if not st.session_state.monitoring_active:
        st.info(
            "🔴 Monitoring is stopped. Click **▶️ Start Monitor** "
            "to generate and score live transactions."
        )
        return

    transaction = generate_customer_transaction(
        df, selected_profile, selected_customer
    )

    _rx_time = now_ist()
    _rx_time_naive = _rx_time.replace(tzinfo=None)
    transaction["received_at"] = _rx_time.strftime("%Y-%m-%d %H:%M:%S")
    transaction["processed_at"] = _rx_time.strftime("%Y-%m-%d %H:%M:%S")
    transaction["transaction_time"] = _rx_time_naive
    st.session_state.monitor_last_txn_at = _rx_time

    result = process_customer_transaction(transaction, selected_profile)

    rule_result    = result["rule_result"]
    ml_result      = result["ml_result"]
    combined_score = result["combined_score"]
    final_status   = result["final_status"]
    fraud_reasons  = result["fraud_reasons"]

    prefs = get_alert_preferences(st.session_state.user_id)

    tid = str(transaction.get("transaction_id", "—"))
    amt = float(transaction.get("amount", 0) or 0)
    loc = str(transaction.get("location", "Unknown"))
    ttime = fmt_ist(_rx_time)
    merchant = str(transaction.get("merchant_name", "—"))
    merchant_cat = str(transaction.get("merchant_category", "—"))

    rule_score_val = float(rule_result.get("rule_score", 0))
    ml_prob_val = float(ml_result.get("ml_probability", 0))

    if rule_score_val >= 70:
        rule_tag_class, rule_bar_class = "red", "red"
        rule_tag_text = f"⚠ {int(rule_score_val)} pts — strong"
    elif rule_score_val >= 30:
        rule_tag_class, rule_bar_class = "amber", "amber"
        rule_tag_text = f"⚠ {int(rule_score_val)} pts — elevated"
    else:
        rule_tag_class, rule_bar_class = "green", ""
        rule_tag_text = f"✓ {int(rule_score_val)} pts — normal"

    if ml_prob_val >= 70:
        ml_tag_class, ml_bar_class = "red", "red"
        ml_tag_text = f"⚠ {ml_prob_val:.2f}% — high"
    elif ml_prob_val >= 30:
        ml_tag_class, ml_bar_class = "amber", "amber"
        ml_tag_text = f"⚠ {ml_prob_val:.2f}% — elevated"
    else:
        ml_tag_class, ml_bar_class = "green", ""
        ml_tag_text = f"✓ {ml_prob_val:.2f}% — normal"

    if combined_score >= 70:
        comb_tag_class, comb_bar_class = "red", "red"
        comb_tag_text = "⚠ Critical"
    elif combined_score >= 30:
        comb_tag_class, comb_bar_class = "amber", "amber"
        comb_tag_text = "⚠ Elevated"
    else:
        comb_tag_class, comb_bar_class = "green", ""
        comb_tag_text = "✓ Normal"

    if final_status == "FRAUD":
        banner_tag = "SUSPICIOUS / FRAUD DETECTED"
        banner_class = "lm-alert-banner danger"
        banner_icon_class = "lm-alert-icon danger"
        status_color = "#c01f14"
        status_bg = "#fdecea"
        status_border = "#f6d0cd"
        status_text = "SUSPICIOUS / FRAUD DETECTED"
    else:
        banner_tag = "TRANSACTION APPROVED"
        banner_class = "lm-alert-banner success"
        banner_icon_class = "lm-alert-icon success"
        status_color = "#067f57"
        status_bg = "#e7f9f0"
        status_border = "#a7f3d0"
        status_text = "APPROVED / LEGITIMATE"

    primary_reason = (
        "; ".join(_strip_travel_reasons(fraud_reasons))
        if _strip_travel_reasons(fraud_reasons)
        else "No anomalies detected"
    )
    _rx_display = fmt_ist(_rx_time)

    st.markdown(
        f'<div class="{banner_class}">'
        f'<div style="display:flex;align-items:center;gap:14px;">'
        f'<div class="{banner_icon_class}">⚠</div>'
        f'<div>'
        f'<div class="lm-alert-id">'
        f'{tid}'
        f'<span class="lm-alert-tag" style="background:{status_color};">'
        f'{banner_tag}</span>'
        f'</div>'
        f'<div class="lm-alert-sub">'
        f'🕒 Received: {_rx_display} · {primary_reason}'
        f'</div>'
        f'</div>'
        f'</div>'
        f'<div style="text-align:right;">'
        f'<div class="lm-alert-amount-label">Transaction Amount</div>'
        f'<div class="lm-alert-amount-value" style="color:{status_color};">'
        f'₹{amt:,.2f}</div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        f'<div class="lm-meta-row">'
        f'<div class="lm-meta-cell">'
        f'<div class="lm-meta-label">Merchant Account</div>'
        f'<div class="lm-meta-value">🏪 {merchant}</div>'
        f'<div class="lm-meta-sub">Category: {merchant_cat}</div>'
        f'</div>'
        f'<div class="lm-meta-cell">'
        f'<div class="lm-meta-label">Terminal Location</div>'
        f'<div class="lm-meta-value">🌍 {loc}</div>'
        f'<div class="lm-meta-sub">'
        f'Usual: {selected_profile.get("profile_location", "—")}</div>'
        f'</div>'
        f'<div class="lm-meta-cell">'
        f'<div class="lm-meta-label">Received At (IST)</div>'
        f'<div class="lm-meta-value" style="font-size:13px;">'
        f'🕒 {_rx_display}</div>'
        f'<div class="lm-meta-sub">Real system timestamp</div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="card-title" style="margin:8px 0 12px 0;">'
        'Tri-Score Inference Breakdown</div>',
        unsafe_allow_html=True
    )

    rule_pills = []
    if float(rule_result.get("amount_score", 0)) > 0:
        rule_pills.append(("Amount anomaly", True))
    if bool(rule_result.get("location_mismatch", False)):
        rule_pills.append(("Location mismatch", True))
    if bool(rule_result.get("unusual_hour", False)):
        rule_pills.append(("Unusual hour", True))
    if int(rule_result.get("velocity_count", 0)) > 0:
        rule_pills.append(("Velocity", True))
    if not rule_pills:
        rule_pills.append(("No rule triggered", False))

    rule_pills_html = "".join(
        f'<span class="lm-score-pill {"triggered" if t else ""}">'
        f'{label}</span>'
        for label, t in rule_pills
    )

    ml_pills_html = "".join(
        f'<span class="lm-score-pill">{p}</span>'
        for p in [
            "Architecture: Random Forest",
            f"Confidence: {ml_prob_val:.2f}%",
        ]
    )

    comb_pills_html = "".join(
        f'<span class="lm-score-pill '
        f'{"triggered" if final_status == "FRAUD" else ""}">'
        f'{r}</span>'
        for r in (
            _strip_travel_reasons(fraud_reasons)
            if _strip_travel_reasons(fraud_reasons)
            else ["No anomalies"]
        )
    )

    st.markdown(
        f'<div class="lm-score-grid">'
        f'<div class="lm-score-card">'
        f'<div class="lm-score-label">Deterministic Rule Score</div>'
        f'<div class="lm-score-value">{rule_score_val:.2f}'
        f'<span class="unit">/ 100</span></div>'
        f'<div><span class="lm-score-tag {rule_tag_class}">'
        f'{rule_tag_text}</span></div>'
        f'<div class="lm-score-bar">'
        f'<div class="lm-score-bar-fill {rule_bar_class}" '
        f'style="width:{min(rule_score_val, 100):.1f}%;"></div>'
        f'</div>'
        f'<div>{rule_pills_html}</div>'
        f'<div class="lm-score-footer">'
        f'Rule engine v1.0 · '
        f'{len([p for p in rule_pills if p[1]])} condition(s) fired'
        f'</div>'
        f'</div>'

        f'<div class="lm-score-card">'
        f'<div class="lm-score-label">ML Inference Probability</div>'
        f'<div class="lm-score-value">{ml_prob_val:.2f}'
        f'<span class="unit">%</span></div>'
        f'<div><span class="lm-score-tag {ml_tag_class}">'
        f'{ml_tag_text}</span></div>'
        f'<div class="lm-score-bar">'
        f'<div class="lm-score-bar-fill {ml_bar_class}" '
        f'style="width:{min(ml_prob_val, 100):.1f}%;"></div>'
        f'</div>'
        f'<div>{ml_pills_html}</div>'
        f'<div class="lm-score-footer">'
        f'Random Forest · 300 estimators · 30 features'
        f'</div>'
        f'</div>'

        f'<div class="lm-score-card">'
        f'<div class="lm-score-label">Combined Weighted Index</div>'
        f'<div class="lm-score-value">{combined_score:.2f}'
        f'<span class="unit">/ 100</span></div>'
        f'<div><span class="lm-score-tag {comb_tag_class}">'
        f'{comb_tag_text}</span></div>'
        f'<div class="lm-score-bar">'
        f'<div class="lm-score-bar-fill {comb_bar_class}" '
        f'style="width:{min(combined_score, 100):.1f}%;"></div>'
        f'</div>'
        f'<div>{comb_pills_html}</div>'
        f'<div class="lm-score-footer">'
        f'Rule × {RULE_WEIGHT} + ML × {ML_WEIGHT}'
        f'</div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        f'<div class="lm-verdict" style="background:{status_bg};border-color:{status_border};">'
        f'<div class="lm-verdict-label" style="color:{status_color};">'
        f'Classification</div>'
        f'<div class="lm-verdict-value" style="color:{status_color};">'
        f'{status_text}</div>'
        f'<div style="font-size:12px;color:#8b93a6;margin-top:6px;">'
        f'Combined risk: {combined_score:.2f}</div>'
        f'<div class="lm-verdict-tag" style="background:{status_color};">'
        f'{"🚨 Frozen Status: Locked" if final_status == "FRAUD" else "✓ Normal Transaction"}</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="card-title" style="margin:8px 0 4px 0;">'
        'Explainable AI Analysis '
        '<span style="color:#8b93a6;font-weight:500;font-size:12px;">'
        '(Why This Transaction Was Flagged?)</span></div>'
        '<div class="card-sub" style="margin-bottom:14px;">'
        'Feature contributions based on the customer profile and '
        'transaction attributes</div>',
        unsafe_allow_html=True
    )

    xai_cards = []

    _tm_result = evaluate_travel_context(
        customer_id=selected_customer,
        transaction_location=loc,
        transaction_time=ttime,
    )
    if _tm_result["active"] and _tm_result.get("location_matches"):
        xai_cards.append({
            "title": "✈️ Travel Mode — Authorized Location",
            "desc": (
                f"Transaction in <b>{loc}</b> matches your declared "
                f"travel destination "
                f"<b>{_tm_result.get('destination', '')}</b>. "
                f"Location is treated as <b>authorized</b> and does "
                f"<b>not</b> count as a fraud factor."
            ),
            "contrib": 0.0,
        })
    elif _tm_result["active"]:
        xai_cards.append({
            "title": "✈️ Travel Mode Active (location did not match)",
            "desc": _tm_result["reason"],
            "contrib": 0.0,
        })

    avg_amount = float(selected_profile.get("avg_amount", 0) or 0)
    max_amount = float(selected_profile.get("max_amount", 0) or 0)
    ratio = amt / avg_amount if avg_amount > 0 else 0

    if ratio > 1.5:
        xai_cards.append({
            "title": "💰 Unusual Amount",
            "desc": (
                f"Transaction amount of ₹{amt:,.2f} is "
                f"{ratio:.2f}× your historical average of "
                f"₹{avg_amount:,.2f}."
            ),
            "contrib": float(rule_result.get("amount_score", 0)) or 15.0,
        })

    if bool(rule_result.get("location_mismatch", False)):
        xai_cards.append({
            "title": "🌍 Geographic Mismatch",
            "desc": (
                f"Terminal location <b>{loc}</b> differs from your "
                f"usual profile location "
                f"<b>{selected_profile.get('profile_location', '—')}</b>."
            ),
            "contrib": float(rule_result.get("location_score", 0)) or 20.0,
        })

    if bool(rule_result.get("unusual_hour", False)):
        xai_cards.append({
            "title": "⏱ Off-Hours Transaction",
            "desc": (
                f"Transaction occurred outside your typical active "
                f"hours."
            ),
            "contrib": float(rule_result.get("time_score", 0)) or 15.0,
        })

    if int(rule_result.get("velocity_count", 0)) > 0:
        xai_cards.append({
            "title": "⚡ Velocity Anomaly",
            "desc": (
                f"{int(rule_result.get('velocity_count', 0))} "
                f"transaction(s) detected within the velocity window."
            ),
            "contrib": float(rule_result.get("velocity_score", 0)) or 15.0,
        })

    if not xai_cards:
        xai_cards.append({
            "title": "✓ All Signals Normal",
            "desc": (
                "No rule triggered. Amount, location, timing, and "
                "velocity are all within your behavioural baseline."
            ),
            "contrib": 0.0,
        })

    xai_cards = xai_cards[:3]
    while len(xai_cards) < 3:
        xai_cards.append({
            "title": "—",
            "desc": "No additional feature contribution.",
            "contrib": 0.0,
        })

    xai_html = '<div class="lm-xai-grid">'
    for card in xai_cards:
        contrib = card["contrib"]
        xai_html += (
            f'<div class="lm-xai-card">'
            f'<div>'
            f'<div class="lm-xai-title">{card["title"]}</div>'
            f'<div class="lm-xai-desc">{card["desc"]}</div>'
            f'</div>'
            f'<div class="lm-xai-footer">'
            f'<span>Risk contribution</span>'
            f'<span class="lm-xai-footer-value">'
            f'{contrib:+.1f}%</span>'
            f'</div>'
            f'</div>'
        )
    xai_html += '</div>'
    st.markdown(xai_html, unsafe_allow_html=True)

    alert_sent = False
    should_alert = (final_status == "FRAUD" and prefs["alert_email"])

    if should_alert:
        alert_sent = handle_fraud_alerts(
            transaction=transaction,
            combined_score=combined_score,
            fraud_reasons=fraud_reasons,
            show_ui=True,
            send_nominees=bool(prefs["alert_nominees"]),
            alert_category="fraud",
        )
    elif final_status == "FRAUD" and not should_alert:
        st.info("ℹ️ Alerts disabled by your preferences.")

    save_transaction(
        transaction,
        rule_result,
        ml_result,
        combined_score,
        final_status,
        alert_sent
    )

    st.markdown(
        '<div class="card-title" style="margin:20px 0 12px 0;">'
        '📡 Live Dispatch Audit</div>'
        '<div class="card-sub" style="margin-bottom:12px;">'
        'Notification pipeline for this transaction</div>',
        unsafe_allow_html=True
    )

    customer_status = "DELIVERED" if alert_sent else "QUEUED"

    st.markdown(
        f'<div class="lm-audit-row">'
        f'<div class="lm-audit-icon">✉</div>'
        f'<div>'
        f'<div class="lm-audit-title">Customer Email Dispatch</div>'
        f'<div class="lm-audit-sub">{email or "—"}</div>'
        f'</div>'
        f'<div class="lm-audit-cell">{customer_status}</div>'
        f'<div class="lm-audit-cell">{tid}</div>'
        f'<div class="lm-audit-cell">{ttime}</div>'
        f'</div>'
        f'<div class="lm-audit-row">'
        f'<div class="lm-audit-icon">👥</div>'
        f'<div>'
        f'<div class="lm-audit-title">Nominee Alerts</div>'
        f'<div class="lm-audit-sub">'
        f'Registered nominees for {selected_customer}</div>'
        f'</div>'
        f'<div class="lm-audit-cell">'
        f'{"DISPATCHED" if alert_sent else "PENDING"}</div>'
        f'<div class="lm-audit-cell">—</div>'
        f'<div class="lm-audit-cell">{ttime}</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    st.success("💾 Transaction saved to audit log.")
    st.info("🔄 Next inference cycle in 2 seconds...")
    time.sleep(2)

    if st.session_state.monitoring_active:
        st.rerun()


# ============================================================
# SECTION: HISTORY
# ============================================================

def section_history():
    st.markdown(
        '<div class="fs-page-title">Transaction History & Forensic Ledger</div>'
        '<div class="fs-page-sub">'
        'Audit trail of all processed customer transactions, '
        'model inferences, and dispute statuses.</div>',
        unsafe_allow_html=True
    )

    with st.expander("🔎 Filters", expanded=True):
        col_f1, col_f2, col_f3 = st.columns(3)
        with col_f1:
            start_date = st.date_input(
                "From Date", value=None, key="hist_start"
            )
            end_date = st.date_input(
                "To Date", value=None, key="hist_end"
            )
        with col_f2:
            min_amt = st.number_input(
                "Min Amount (₹)", min_value=0.0,
                value=0.0, step=100.0, key="hist_min"
            )
            max_amt = st.number_input(
                "Max Amount (₹)", min_value=0.0,
                value=0.0, step=100.0, key="hist_max"
            )
        with col_f3:
            status_filter = st.selectbox(
                "Status",
                ["All", "FRAUD", "LEGITIMATE"],
                key="hist_status"
            )
            search = st.text_input(
                "Search (ID / location / customer)",
                key="hist_search"
            )

    start_str = start_date.strftime("%Y-%m-%d") if start_date else None
    end_str = end_date.strftime("%Y-%m-%d") if end_date else None
    status_str = None if status_filter == "All" else status_filter
    min_val = min_amt if min_amt > 0 else None
    max_val = max_amt if max_amt > 0 else None

    filtered = get_filtered_transactions(
        customer_id=st.session_state.customer_id,
        start_date=start_str,
        end_date=end_str,
        min_amount=min_val,
        max_amount=max_val,
        status=status_str,
        search=search or None,
        limit=2000
    )

    total = len(filtered)
    fraud_count = 0
    if not filtered.empty and "final_status" in filtered.columns:
        fraud_count = int((filtered["final_status"] == "FRAUD").sum())

    st.markdown(
        f'<div class="kpi-row">'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Matched Records</div>'
        f'<div class="kpi-value">{total:,}</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-blue">Live Sync</span></div>'
        f'</div>'
        f'<div class="kpi-card danger">'
        f'<div class="kpi-label">Fraud Detected</div>'
        f'<div class="kpi-value">{fraud_count}</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-red">Severe Risk</span></div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Legitimate</div>'
        f'<div class="kpi-value">{max(total - fraud_count, 0)}</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-green">Cleared</span></div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    if not filtered.empty:
        st.markdown(
            '<div class="card-title" style="margin-top:14px;">'
            'Ledger Entries</div>'
            '<div class="card-sub" style="margin-bottom:12px;">'
            f'Showing {min(total, 100)} of {total} records</div>',
            unsafe_allow_html=True
        )

        columns = [
            "transaction_id", "amount", "location",
            "rule_score", "ml_probability", "combined_score",
            "final_status", "transaction_time"
        ]
        available = [c for c in columns if c in filtered.columns]
        st.dataframe(
            filtered[available].astype(str),
            use_container_width=True,
            hide_index=True
        )

        csv = filtered.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇️ Download Full CSV",
            data=csv,
            file_name=f"transactions_{st.session_state.customer_id}.csv",
            mime="text/csv",
            key="hist_download"
        )
    else:
        st.info("No transactions match your filters.")


# ============================================================
# SECTION: MY REQUESTS
# ============================================================

def section_my_requests():
    st.markdown(
        '<div class="fs-page-title">My Transaction Requests</div>'
        '<div class="fs-page-sub">'
        'Raise disputes, refunds, chargebacks, or clarifications on '
        'your transactions. Every request gets a unique Request ID '
        'and is reviewed by the admin team.</div>',
        unsafe_allow_html=True
    )

    customer_id = st.session_state.customer_id
    user_id = st.session_state.user_id

    tab_new, tab_list = st.tabs(["➕ New Request", "📋 My Requests"])

    with tab_new:
        st.markdown("#### Raise a New Request")

        with st.form("new_txn_request_form"):
            col_a, col_b = st.columns(2)

            with col_a:
                request_type = st.selectbox(
                    "Request Type",
                    TXN_REQUEST_TYPES,
                )
                transaction_id = st.text_input(
                    "Related Transaction ID (optional)",
                    placeholder="e.g. TXN-...",
                )

            with col_b:
                subject = st.text_input(
                    "Subject",
                    placeholder="Short summary",
                )
                reference_amount = st.number_input(
                    "Reference Amount (₹)",
                    min_value=0.0,
                    value=0.0,
                    step=100.0,
                )

            description = st.text_area(
                "Description",
                placeholder="Explain the issue...",
            )

            submit = st.form_submit_button(
                "📨 Submit Request",
                type="primary",
                use_container_width=True,
            )

            if submit:
                if not subject.strip() and not description.strip():
                    st.error("Please add a subject or description.")
                else:
                    record, err = create_transaction_request(
                        customer_id=customer_id,
                        user_id=user_id,
                        request_type=request_type,
                        transaction_id=transaction_id.strip(),
                        subject=subject.strip(),
                        description=description.strip(),
                        reference_amount=float(reference_amount or 0.0),
                    )

                    if err == "Request Already Sent":
                        st.error(
                            f"❌ **Request Already Sent.** "
                            f"Existing Request ID: "
                            f"**{record['request_id']}** — "
                            f"Current status: **{record['status']}**."
                        )
                    elif err:
                        st.error(err)
                    else:
                        st.success(
                            f"✅ Request submitted successfully. "
                            f"Your Request ID is "
                            f"**{record['request_id']}**. "
                            f"Current status: **PENDING**."
                        )
                        st.rerun()

    with tab_list:
        requests = list_transaction_requests_for_customer(
            customer_id, limit=100
        )

        if not requests:
            st.info("You have not raised any requests yet.")
        else:
            for r in requests:
                status = str(r.get("status", "PENDING"))
                if status == "APPROVED":
                    badge, color = "✅", "#067f57"
                elif status == "REJECTED":
                    badge, color = "❌", "#c01f14"
                elif status == "CANCELLED":
                    badge, color = "⚪", "#676c7a"
                else:
                    badge, color = "⏳", "#a1610c"

                header = (
                    f"{badge} **{r['request_id']}** — "
                    f"{r['request_type']} — {status}"
                )

                with st.expander(header, expanded=False):
                    st.markdown(
                        f"**Status:** "
                        f"<span style='color:{color};font-weight:700;'>"
                        f"{status}</span>",
                        unsafe_allow_html=True,
                    )
                    st.write(f"**Subject:** {r.get('subject') or '—'}")
                    st.write(
                        f"**Transaction ID:** "
                        f"{r.get('transaction_id') or '—'}"
                    )
                    st.write(
                        f"**Reference Amount:** "
                        f"₹{float(r.get('reference_amount') or 0):,.2f}"
                    )
                    st.write(f"**Created At:** {r.get('created_at')}")
                    if r.get("decided_at"):
                        st.write(
                            f"**Decided At:** {r.get('decided_at')}"
                        )
                    if r.get("decided_by"):
                        st.write(
                            f"**Decided By:** {r.get('decided_by')}"
                        )
                    if r.get("decision_note"):
                        st.info(f"Admin note: {r['decision_note']}")

                    st.markdown("**Event history:**")
                    events = get_transaction_request_events(
                        r["request_id"]
                    )
                    if events:
                        st.dataframe(
                            pd.DataFrame(events).astype(str),
                            use_container_width=True,
                            hide_index=True,
                        )
                    else:
                        st.caption("No events yet.")


# ============================================================
# SECTION: ANALYTICS
# ============================================================

def section_analytics():
    st.markdown(
        '<div class="fs-page-title">Analytics Dashboard</div>'
        '<div class="fs-page-sub">'
        'Trends, distributions, and behavioral patterns</div>',
        unsafe_allow_html=True
    )

    chart_df = get_filtered_transactions(
        customer_id=st.session_state.customer_id, limit=5000
    )

    if chart_df.empty:
        st.info(
            "Not enough data yet for charts. Run the live monitor "
            "or manual test to generate transactions."
        )
        return

    chart_df["transaction_time"] = pd.to_datetime(
        chart_df["transaction_time"], errors="coerce"
    )

    _raw_status = (
        chart_df["final_status"]
        .astype(str)
        .str.upper()
        .str.strip()
        .replace({"NAN": "", "NONE": "", "": "LEGITIMATE"})
    )
    chart_df["final_status"] = _raw_status.where(
        _raw_status == "FRAUD", "LEGITIMATE"
    )

    col_ch1, col_ch2 = st.columns(2)

    with col_ch1:
        status_counts = chart_df["final_status"].value_counts().reset_index()
        status_counts.columns = ["Status", "Count"]
        status_counts["Display"] = status_counts["Status"].replace(
            {"FRAUD": "Fraud/Suspicious", "LEGITIMATE": "Legitimate"}
        )
        fig1 = px.pie(
            status_counts, names="Display", values="Count",
            title="Transactions by Status",
            color="Display",
            color_discrete_map={
                "Fraud/Suspicious": "#e2483c",
                "Legitimate": "#10b981",
            }
        )
        fig1.update_layout(
            paper_bgcolor="#fffdf8",
            plot_bgcolor="#fffdf8",
            font_color="#0f1326",
            font_family="Inter",
        )
        st.plotly_chart(fig1, use_container_width=True)

    with col_ch2:
        loc_counts = (
            chart_df["location"].value_counts().head(8).reset_index()
        )
        loc_counts.columns = ["Location", "Count"]
        fig2 = px.bar(
            loc_counts, x="Location", y="Count",
            title="Top Locations",
            color_discrete_sequence=["#4c5bd4"]
        )
        fig2.update_layout(
            paper_bgcolor="#fffdf8",
            plot_bgcolor="#fffdf8",
            font_color="#0f1326",
            font_family="Inter",
        )
        st.plotly_chart(fig2, use_container_width=True)

    col_ch3, col_ch4 = st.columns(2)

    with col_ch3:
        time_df = chart_df.dropna(subset=["transaction_time"]).copy()
        time_df["date"] = time_df["transaction_time"].dt.date
        daily = time_df.groupby(
            ["date", "final_status"]
        ).size().reset_index(name="Count")
        if not daily.empty:
            daily["Display"] = daily["final_status"].replace(
                {"FRAUD": "Fraud/Suspicious", "LEGITIMATE": "Legitimate"}
            )
            fig3 = px.line(
                daily, x="date", y="Count", color="Display",
                title="Daily Transactions by Status",
                markers=True,
                color_discrete_map={
                    "Fraud/Suspicious": "#e2483c",
                    "Legitimate": "#10b981",
                }
            )
            fig3.update_layout(
                paper_bgcolor="#fffdf8",
                plot_bgcolor="#fffdf8",
                font_color="#0f1326",
                font_family="Inter",
            )
            st.plotly_chart(fig3, use_container_width=True)

    with col_ch4:
        fig4 = px.histogram(
            chart_df, x="amount", nbins=30,
            title="Transaction Amount Distribution",
            color_discrete_sequence=["#4c5bd4"]
        )
        fig4.update_layout(
            paper_bgcolor="#fffdf8",
            plot_bgcolor="#fffdf8",
            font_color="#0f1326",
            font_family="Inter",
        )
        st.plotly_chart(fig4, use_container_width=True)


# ============================================================
# SECTION: ALERTS
# ============================================================

def section_alerts():
    st.markdown(
        '<div class="fs-page-title">Incident & Alert Dispatch History</div>'
        '<div class="fs-page-sub">'
        'Forensic audit of all automated email, SMS, and IVR '
        'notifications dispatched to customers and designated nominees.</div>',
        unsafe_allow_html=True
    )

    alert_df = get_alerts_for_customer(
        st.session_state.customer_id, limit=200
    )

    if alert_df.empty:
        st.info(
            "No alerts sent yet. Alerts appear here as soon as a "
            "fraud is detected on your account."
        )
        return

    total_alerts = len(alert_df)
    sent_count = int((alert_df["status"] == "sent").sum()) \
        if "status" in alert_df.columns else 0
    failed_count = int((alert_df["status"] == "failed").sum()) \
        if "status" in alert_df.columns else 0
    delivered_rate = (sent_count / total_alerts * 100) if total_alerts else 0

    st.markdown(
        f'<div class="kpi-row">'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Total Dispatches</div>'
        f'<div class="kpi-value">{total_alerts}</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-blue">Multi-channel</span></div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Successfully Delivered</div>'
        f'<div class="kpi-value">{sent_count}'
        f'<span class="kpi-delta up">{delivered_rate:.1f}%</span>'
        f'</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-green">Delivered</span></div>'
        f'</div>'
        f'<div class="kpi-card danger">'
        f'<div class="kpi-label">Failed / Bounced</div>'
        f'<div class="kpi-value">{failed_count}</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-red">Retry Queue</span></div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="card-title" style="margin-top:14px;">'
        '📋 Dispatch Log</div>'
        '<div class="card-sub" style="margin-bottom:12px;">'
        'Complete audit trail of notification attempts</div>',
        unsafe_allow_html=True
    )

    for _, row in alert_df.iterrows():

        status = str(row.get("status", "unknown"))
        badge = "✅" if status == "sent" else "❌"
        recipient = str(row.get("recipient_email", "Unknown"))
        rtype = str(row.get("recipient_type", "customer")).title()
        sent_at = str(row.get("sent_at", ""))
        tid = str(row.get("transaction_id", ""))
        reason = str(row.get("reason", "")).strip()

        header = f"{badge} **{rtype}** — {recipient} — {sent_at}"

        with st.expander(header, expanded=False):

            st.write(f"**Transaction ID:** `{tid}`")
            st.write(f"**Recipient:** {recipient}")
            st.write(f"**Recipient Type:** {rtype}")
            st.write(f"**Alert Type:** {row.get('alert_type', '—')}")
            st.write(f"**Status:** {row.get('status', '—')}")
            st.write(f"**Sent At:** {sent_at}")

            st.markdown("**🕵️ Why This Transaction Was Flagged:**")
            if reason and reason.lower() != "nan":
                for r in reason.split(";"):
                    r = r.strip()
                    if r:
                        st.write(f"🔴 {r}")
            else:
                st.caption("Reason not recorded for this alert.")

            st.markdown("**Delivery Message:**")
            st.code(str(row.get("message", "")) or "—")

    with st.expander("📊 Raw Alert Table (all columns)",
                     expanded=False):
        columns = [
            "sent_at", "transaction_id", "recipient_email",
            "recipient_type", "alert_type", "status", "reason"
        ]
        available = [c for c in columns if c in alert_df.columns]
        st.dataframe(
            alert_df[available].astype(str),
            use_container_width=True
        )


# ============================================================
# SECTION: SETTINGS
# ============================================================

def section_settings():
    st.markdown(
        '<div class="fs-page-title">System & Account Settings</div>'
        '<div class="fs-page-sub">'
        'Configure emergency alert nominees, merchant risk rules, '
        'credit limits, card controls, notification thresholds, '
        'travel plans, and security credentials.</div>',
        unsafe_allow_html=True
    )

    (
        tab_nominees,
        tab_merchants,
        tab_credit,
        tab_controls,
        tab_prefs,
        tab_password,
    ) = st.tabs([
        "👥 Nominees",
        "🏪 Merchants",
        "💠 Credit Limit",
        "🎛️ Card Controls",
        "🔔 Alerts & Travel",
        "🔐 Change Password",
    ])

    with tab_nominees:
        section_nominees()

    with tab_merchants:
        section_merchants()

    with tab_credit:
        section_credit_limit()

    with tab_controls:
        section_card_controls()

    with tab_prefs:
        section_preferences()

    with tab_password:
        section_password()


def section_nominees():
    st.subheader("👥 Nominee Escalation Matrix")
    st.caption(
        "Emergency nominees are notified if an anomalous transaction "
        "is flagged. **Maximum 2 nominees.** All nominee changes — "
        "including deletions — require admin approval before becoming "
        "effective. Once approved, nominees receive fraud alerts "
        "immediately (no KYC step)."
    )

    customer_id = st.session_state.customer_id
    user_id = st.session_state.user_id

    approved = get_approved_nominees(customer_id)
    approved_count = len(approved)
    total_share = sum(
        int(n.get("percentage_share", 0) or 0) for n in approved
    )

    st.markdown("### ✅ Active Nominees")

    if approved:
        cards_html = (
            '<div style="display:grid;'
            'grid-template-columns:repeat(auto-fit,minmax(320px,1fr));'
            'gap:14px;margin-bottom:16px;">'
        )

        for idx, n in enumerate(approved):
            share = int(n.get("percentage_share", 0) or 0)
            alert_on = bool(n.get("alert_enabled", 0))

            alert_pill = (
                '<span class="pill pill-green">🔔 Alerts ON</span>'
                if alert_on
                else '<span class="pill pill-gray">🔕 Alerts OFF</span>'
            )

            nm_name   = n.get("nominee_name") or "—"
            nm_email  = n.get("nominee_email") or "—"
            nm_rel    = n.get("relationship") or "—"

            cards_html += (
                f'<div style="background:#ffffff;border:1px solid #e6e9f0;'
                f'border-radius:14px;padding:16px 18px;">'

                f'<div style="display:flex;justify-content:space-between;'
                f'align-items:center;margin-bottom:12px;">'
                f'<span class="pill pill-blue">Nominee #{idx + 1}</span>'
                f'<span class="pill pill-green">{share}%</span>'
                f'</div>'

                f'<div style="font-size:16px;font-weight:800;color:#0f1326;'
                f'margin-bottom:10px;">👤 {nm_name}</div>'

                f'<div class="fs-kv">'
                f'<span class="fs-kv-key">📧 Email</span>'
                f'<span class="fs-kv-val">{nm_email}</span></div>'

                f'<div class="fs-kv">'
                f'<span class="fs-kv-key">👥 Relationship</span>'
                f'<span class="fs-kv-val">{nm_rel}</span></div>'

                f'<div style="margin-top:12px;display:flex;gap:6px;'
                f'flex-wrap:wrap;">'
                f'<span class="pill pill-green">✔ Alert-eligible</span> '
                f'{alert_pill}</div>'

                f'</div>'
            )

        cards_html += "</div>"
        st.markdown(cards_html, unsafe_allow_html=True)

        if approved_count == 2 and total_share != 100:
            st.warning(
                f"⚠️ Authority shares total **{total_share}%** — "
                f"must be 100%."
            )

        st.markdown("#### 🔔 Alert Access & Category Customization")

        for n in approved:
            nominee_id = int(n.get("id", 0))
            nname = n.get("nominee_name", "—")
            share = int(n.get("percentage_share", 0) or 0)
            master_on = bool(n.get("alert_enabled", 0))

            master_icon = "🔔" if master_on else "🔕"
            with st.expander(
                f"{master_icon} **{nname}** — {share}% authority",
                expanded=False,
            ):
                new_master = st.toggle(
                    "🛡️ Master alerts (all categories)",
                    value=master_on,
                    key=f"nominee_master_{nominee_id}",
                )
                if new_master != master_on:
                    ok, msg = set_nominee_alert_enabled(
                        nominee_id=nominee_id,
                        enabled=new_master,
                        actor_id=st.session_state.user_id,
                        actor_role="customer",
                        note="Customer toggled master alert switch.",
                    )
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

                st.markdown("**📂 Alert Categories**")
                prefs = get_nominee_alert_preferences(nominee_id)

                for cat_code, cat_label in ALERT_CATEGORIES.items():
                    current = prefs.get(cat_code, False)
                    new_val = st.toggle(
                        cat_label,
                        value=current,
                        key=f"nominee_cat_{nominee_id}_{cat_code}",
                        disabled=not master_on,
                    )
                    if new_val != current:
                        ok, msg = set_nominee_alert_category(
                            nominee_id=nominee_id,
                            alert_category=cat_code,
                            enabled=new_val,
                            actor_id=st.session_state.user_id,
                            actor_role="customer",
                            note=(
                                f"Customer "
                                f"{'enabled' if new_val else 'disabled'} "
                                f"{cat_code} alerts."
                            ),
                        )
                        if ok:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)
    else:
        st.info("No active nominees yet.")

    pending = get_nominee_requests_for_customer(customer_id)
    pending_only = [p for p in pending if p["status"] == "PENDING"]

    if pending_only:
        st.markdown("### ⏳ Pending Nominee Requests")
        for req in pending_only:
            action_label = {
                "ADD": "➕ Add",
                "UPDATE": "✏️ Update",
                "DELETE": "🗑️ Delete",
            }.get(req['request_type'], req['request_type'])

            with st.expander(
                f"⏳ **#{req['id']}** — {action_label} — "
                f"{req['nominee_name']}",
                expanded=False,
            ):
                st.markdown(
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Request Type</span>"
                    f"<span class='fs-kv-val'>{action_label}</span></div>"
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Nominee Name</span>"
                    f"<span class='fs-kv-val'>{req['nominee_name']}</span>"
                    f"</div>"
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Email</span>"
                    f"<span class='fs-kv-val'>{req['nominee_email']}</span>"
                    f"</div>"
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Submitted</span>"
                    f"<span class='fs-kv-val'>{req['created_at']}</span></div>"
                    + (
                        f"<div class='fs-kv'>"
                        f"<span class='fs-kv-key'>Reason</span>"
                        f"<span class='fs-kv-val'>"
                        f"{req.get('reason') or '—'}</span></div>"
                        if req.get("reason") else ""
                    ),
                    unsafe_allow_html=True,
                )
                if req["request_type"] == "DELETE":
                    st.info(
                        "⏳ **Awaiting admin approval.** The nominee "
                        "remains active until approved. You'll be "
                        "notified by email once a decision is made."
                    )
                if st.button(
                    "🚫 Cancel Request",
                    key=f"cancel_nominee_{req['id']}",
                ):
                    ok, msg = cancel_nominee_request(
                        req["id"], customer_id
                    )
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

    st.divider()

    st.markdown("### ➕ Request to Add Nominee")

    if approved_count >= MAX_NOMINEES:
        st.warning(
            f"Maximum of **{MAX_NOMINEES}** nominees reached."
        )
        return

    if approved_count == 0:
        st.info(
            "Adding your **1st nominee**. They will receive 100% "
            "authority (as the only nominee). Once the admin approves "
            "the request, they start receiving fraud alerts right away."
        )
        new_share = 100
        partner_share = 0
    else:
        existing_share = int(
            approved[0].get("percentage_share", 100) or 100
        )
        default_new = 100 - existing_share
        if default_new <= 0 or default_new >= 100:
            default_new = 50

        st.info(
            f"Adding your **2nd nominee** — existing nominee's "
            f"authority will auto-adjust. Shares must total 100%."
        )
        new_share = st.slider(
            "Authority % for new nominee",
            min_value=1,
            max_value=99,
            value=default_new,
            key="new_nominee_share_slider",
        )
        partner_share = 100 - new_share
        st.caption(
            f"Existing nominee will be adjusted to **{partner_share}%**."
        )

    with st.form("add_nominee_request_form"):
        st.markdown("**Identity & Contact**")
        col_a, col_b = st.columns(2)

        with col_a:
            new_name = st.text_input(
                "Full Name *",
                placeholder="Nominee full legal name",
            )
            new_email = st.text_input(
                "Email *",
                placeholder="nominee@example.com",
            )

        with col_b:
            new_relationship = st.selectbox(
                "Relationship *",
                ["Spouse", "Parent", "Sibling", "Child",
                 "Friend", "Guardian", "Other"],
            )

        submit_nominee = st.form_submit_button(
            "📨 Submit Nominee Request",
            type="primary",
            use_container_width=True,
        )

        if submit_nominee:
            _handle_add_nominee_submit(
                customer_id, user_id,
                new_name, new_email, new_relationship,
                new_share=new_share, partner_share=partner_share,
                existing=approved,
            )

    if approved:
        st.divider()
        st.markdown("### 🗑️ Request to Delete Nominee")
        st.caption(
            "Submit a deletion request. The nominee will remain **active** "
            "until the admin approves the deletion. You'll receive an email "
            "notification once a decision is made. All deletions are audited."
        )

        nominee_options = {
            f"{n.get('nominee_name', '')} ({n.get('nominee_email', '')}) "
            f"— {int(n.get('percentage_share', 0) or 0)}%":
                {
                    "id": int(n.get("id", 0)),
                    "name": n.get("nominee_name", ""),
                    "email": n.get("nominee_email", ""),
                    "share": int(n.get("percentage_share", 0) or 0),
                }
            for n in approved
        }

        with st.form("delete_nominee_request_form"):
            selected_label = st.selectbox(
                "Select nominee to delete",
                list(nominee_options.keys())
            )

            delete_reason = st.text_area(
                "Reason for deletion (optional)",
                placeholder="e.g., No longer needed, Changed contact person..."
            )

            submit_delete = st.form_submit_button(
                "🗑️ Submit Deletion Request",
                type="primary",
                use_container_width=True
            )

            if submit_delete:
                target = nominee_options[selected_label]
                target_id = target["id"]
                nname = target["name"]
                nemail = target["email"]

                dup = find_pending_duplicate(
                    customer_id, "DELETE", nemail
                )

                if len(approved) > 1:
                    remaining = [
                        n for n in approved
                        if int(n.get("id", 0)) != target_id
                    ]
                    remaining_share = sum(
                        int(n.get("percentage_share", 0) or 0)
                        for n in remaining
                    )
                    if remaining_share != 100:
                        st.warning(
                            f"⚠️ After deletion, remaining nominee(s) "
                            f"will have **{remaining_share}%** authority. "
                            f"The admin may request a rebalance before "
                            f"approving."
                        )

                if dup:
                    st.error(
                        f"❌ **Request Already Sent.** "
                        f"Existing deletion request ID: **#{dup['id']}** — "
                        f"Current status: **{dup['status']}**."
                    )
                else:
                    try:
                        req_id = create_nominee_request(
                            customer_id=customer_id,
                            user_id=user_id,
                            request_type="DELETE",
                            nominee_name=nname,
                            nominee_email=nemail,
                            relationship="",
                            reason=delete_reason,
                        )

                        try:
                            admin_user = None
                            for u in get_all_users():
                                if str(u.get("customer_id")) == ADMIN_CUSTOMER_ID:
                                    admin_user = u
                                    break
                            if admin_user:
                                send_admin_new_request_notification(
                                    admin_email=admin_user["email"],
                                    admin_name=admin_user.get(
                                        "customer_name", "Admin"
                                    ),
                                    request_type="NOMINEE DELETE",
                                    customer_id=customer_id,
                                    request_id=req_id,
                                    details=(
                                        f"Delete nominee: {nname} "
                                        f"({nemail}). "
                                        f"Reason: {delete_reason or '—'}"
                                    ),
                                )
                        except Exception:
                            pass

                        st.success(
                            f"✅ Deletion request **#{req_id}** submitted. "
                            f"Current status: **PENDING**. "
                            f"The nominee remains active until the admin "
                            f"approves this request. You'll be notified "
                            f"by email once a decision is made."
                        )
                        st.rerun()
                    except Exception as e:
                        st.error(f"Failed to submit request: {e}")


def _handle_add_nominee_submit(
    customer_id, user_id,
    new_name, new_email, new_relationship,
    new_share, partner_share, existing,
):
    if not new_name.strip():
        st.error("Full name is required.")
        return
    if not new_email.strip() or "@" not in new_email:
        st.error("A valid email is required.")
        return

    existing_emails = [
        str(n.get("nominee_email", "")).lower()
        for n in existing
    ]
    if new_email.strip().lower() in existing_emails:
        st.error("This email is already an active nominee.")
        return

    dup = find_pending_duplicate(customer_id, "ADD", new_email)
    if dup:
        st.error(
            f"❌ **Request Already Sent.** Existing Request ID: "
            f"**#{dup['id']}** — Current status: **{dup['status']}**."
        )
        return

    if partner_share > 0:
        ok, msg = validate_authority_split([new_share, partner_share])
    else:
        ok, msg = validate_authority_split([new_share])
    if not ok:
        st.error(f"Invalid authority split: {msg}")
        return

    req_id, err = create_nominee_request(
        customer_id=customer_id,
        user_id=user_id,
        request_type="ADD",
        nominee_name=new_name.strip(),
        nominee_email=new_email.strip().lower(),
        relationship=new_relationship,
        percentage_share=new_share,
        partner_share=partner_share,
    )

    if err:
        st.error(err)
        return

    st.success(
        f"✅ Nominee request #{req_id} submitted. Once the admin "
        f"approves it, this nominee will start receiving fraud alerts "
        f"immediately — no KYC step required."
    )
    st.rerun()


def section_merchants():
    st.subheader("🏪 Merchant Trust Registry")
    st.caption(
        "Trusted merchants reduce false positives. "
        "Blocked merchants automatically trigger fraud review."
    )

    flags = get_merchant_flags(st.session_state.customer_id)

    if not flags.empty:
        st.write("### Currently Registered Entries")
        st.dataframe(
            flags[["merchant_name", "flag", "created_at"]].astype(str),
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No merchants flagged yet.")

    st.write("### ➕ Add / Update Registry Entry")

    with st.form("merchant_flag_form"):
        col_m1, col_m2, col_m3 = st.columns([2, 1, 1])
        with col_m1:
            merchant_name = st.text_input("Merchant Name")
        with col_m2:
            flag_choice = st.selectbox(
                "Flag", ["trusted", "blocked"]
            )
        with col_m3:
            save_flag = st.form_submit_button("Save", type="primary")

        if save_flag:
            if not merchant_name.strip():
                st.error("Merchant name required.")
            else:
                set_merchant_flag(
                    st.session_state.customer_id,
                    merchant_name.strip(),
                    flag_choice
                )
                st.success(f"'{merchant_name}' marked as {flag_choice}.")
                st.rerun()


def section_credit_limit():
    customer_id = st.session_state.customer_id
    user_id = st.session_state.user_id

    st.subheader("💠 Credit Limit Management")
    st.caption(
        "Request an increase or decrease to your card limit. "
        "**All credit limit changes require admin approval** — "
        "your limit will only update after the admin approves the request."
    )

    current_limit = get_current_limit(customer_id)

    my_profile = profiles.get(customer_id) or {}
    stats = get_statistics(customer_id=customer_id)

    avg_amount = float(my_profile.get("avg_amount", 0) or 0)
    max_amount = float(my_profile.get("max_amount", 0) or 0)

    utilization = (avg_amount / current_limit * 100) if current_limit > 0 else 0
    peak_util = (max_amount / current_limit * 100) if current_limit > 0 else 0

    st.markdown(
        f'<div class="kpi-row">'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Current Credit Limit</div>'
        f'<div class="kpi-value">₹{current_limit:,.0f}</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-blue">Active</span></div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Avg Transaction</div>'
        f'<div class="kpi-value">₹{avg_amount:,.0f}</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-gray">Utilization {utilization:.1f}%</span></div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Peak Transaction</div>'
        f'<div class="kpi-value">₹{max_amount:,.0f}</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-amber">Peak {peak_util:.1f}%</span></div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Allowed Range</div>'
        f'<div class="kpi-value">₹{MIN_CREDIT_LIMIT/1000:,.0f}K – ₹{MAX_CREDIT_LIMIT/100000:,.1f}L</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-green">Policy</span></div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    st.divider()

    sub_new, sub_history = st.tabs(["💠 New Request", "📜 My Requests"])

    with sub_new:
        col_left, col_right = st.columns([1, 1.3])

        with col_left:
            st.markdown("#### Request Details")

            request_type = st.radio(
                "Request Type",
                ["INCREASE", "DECREASE"],
                horizontal=True,
                key="cl_request_type",
            )

            if request_type == "INCREASE":
                default_new = min(current_limit + MIN_INCREASE_STEP, MAX_CREDIT_LIMIT)
                min_new = current_limit + MIN_INCREASE_STEP
                max_new = MAX_CREDIT_LIMIT
            else:
                default_new = max(current_limit - MIN_DECREASE_STEP, MIN_CREDIT_LIMIT)
                min_new = MIN_CREDIT_LIMIT
                max_new = current_limit - MIN_DECREASE_STEP

            requested_limit = st.number_input(
                "Desired New Limit (₹)",
                min_value=float(min_new),
                max_value=float(max_new),
                value=float(default_new),
                step=1000.0,
                key="cl_requested_limit",
            )

            reason = st.text_area(
                "Reason (optional)",
                placeholder="e.g. Planning a large purchase / Want to reduce risk",
                key="cl_reason",
            )

            preview = st.button(
                "🔍 Run Eligibility Check",
                use_container_width=True,
                type="primary",
                key="cl_preview_btn",
            )

        with col_right:
            if preview:
                eligibility = evaluate_eligibility(
                    customer_id=customer_id,
                    request_type=request_type,
                    requested_limit=float(requested_limit),
                    stats=stats,
                    profile=my_profile,
                )

                st.session_state["cl_last_eligibility"] = eligibility
                st.session_state["cl_last_request"] = {
                    "request_type": request_type,
                    "requested_limit": float(requested_limit),
                    "reason": reason,
                }

            eligibility = st.session_state.get("cl_last_eligibility")
            last_request = st.session_state.get("cl_last_request")

            if not eligibility or not last_request:
                st.markdown(
                    '<div class="card" style="text-align:center;padding:40px 24px;">'
                    '<div style="font-size:36px;margin-bottom:12px;">💠</div>'
                    '<div class="card-title">Run an eligibility check</div>'
                    '<div class="card-sub">'
                    'We will evaluate your account against our credit '
                    'policy and show you the results before submitting.'
                    '</div>'
                    '</div>',
                    unsafe_allow_html=True
                )
            else:
                score = eligibility["score"]
                rec = eligibility["recommendation"]

                if rec == "APPROVE":
                    rec_color = "#067f57"
                    rec_bg = "#e7f9f0"
                    rec_border = "#a7f3d0"
                    rec_text = "✅ ELIGIBLE (pending admin approval)"
                elif rec == "REVIEW":
                    rec_color = "#a1610c"
                    rec_bg = "#fdf3dd"
                    rec_border = "#fde68a"
                    rec_text = "⚠ MANUAL REVIEW RECOMMENDED"
                else:
                    rec_color = "#c01f14"
                    rec_bg = "#fdecea"
                    rec_border = "#f6d0cd"
                    rec_text = "🚫 NOT ELIGIBLE"

                st.markdown(
                    f'<div class="lm-verdict" style="background:{rec_bg};border-color:{rec_border};">'
                    f'<div class="lm-verdict-label" style="color:{rec_color};">'
                    f'Eligibility Score</div>'
                    f'<div class="lm-verdict-value" style="color:{rec_color};">'
                    f'{score}/100</div>'
                    f'<div class="lm-verdict-tag" style="background:{rec_color};">'
                    f'{rec_text}</div>'
                    f'</div>',
                    unsafe_allow_html=True
                )

                st.markdown("##### Eligibility Checklist")

                for chk in eligibility["checks"]:
                    icon = "✅" if chk["passed"] else "❌"
                    st.write(f"{icon} **{chk['name']}** — {chk['detail']}")

                st.caption(
                    f"💡 Suggested max based on your history: "
                    f"₹{eligibility['max_allowed']:,.0f}"
                )

                can_submit = rec in ("APPROVE", "REVIEW")

                if not can_submit:
                    st.error(
                        "This request does not meet minimum eligibility. "
                        "Please adjust the amount or wait until your account "
                        "builds more history."
                    )
                else:
                    if st.button(
                        "📨 Submit Request",
                        use_container_width=True,
                        type="primary",
                        key="cl_submit_btn",
                    ):
                        request_id = create_request(
                            customer_id=customer_id,
                            user_id=user_id,
                            request_type=last_request["request_type"],
                            requested_limit=last_request["requested_limit"],
                            reason=last_request["reason"],
                            eligibility=eligibility,
                        )

                        st.success(
                            f"📨 Request #{request_id} submitted successfully."
                        )
                        st.info(
                            "⏳ **Pending admin approval** — Your credit "
                            "limit will update once the admin approves this "
                            "request. You'll receive an email notification "
                            "either way."
                        )

                        st.session_state.pop("cl_last_eligibility", None)
                        st.session_state.pop("cl_last_request", None)

                        st.rerun()

        st.divider()

        st.markdown(
            f'<div class="card">'
            f'<div class="card-title">📘 Credit Policy Summary</div>'
            f'<div class="card-sub">Rules used by the eligibility engine</div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Default limit</span>'
            f'<span class="fs-kv-val">₹{DEFAULT_CREDIT_LIMIT:,.0f}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Minimum limit</span>'
            f'<span class="fs-kv-val">₹{MIN_CREDIT_LIMIT:,.0f}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Maximum limit</span>'
            f'<span class="fs-kv-val">₹{MAX_CREDIT_LIMIT:,.0f}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Min increase</span>'
            f'<span class="fs-kv-val">₹{MIN_INCREASE_STEP:,.0f}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Min decrease</span>'
            f'<span class="fs-kv-val">₹{MIN_DECREASE_STEP:,.0f}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Decreases</span>'
            f'<span class="fs-kv-val">Admin approval required</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Increases</span>'
            f'<span class="fs-kv-val">Admin approval required</span></div>'
            f'</div>',
            unsafe_allow_html=True
        )

    with sub_history:
        requests = get_requests_for_customer(customer_id, limit=100)

        if not requests:
            st.info("You have no credit limit requests yet.")
        else:
            total_req = len(requests)
            approved = sum(1 for r in requests if r["status"] == "APPROVED")
            pending = sum(1 for r in requests if r["status"] == "PENDING")
            rejected = sum(1 for r in requests if r["status"] == "REJECTED")

            st.markdown(
                f'<div class="kpi-row">'
                f'<div class="kpi-card">'
                f'<div class="kpi-label">Total Requests</div>'
                f'<div class="kpi-value">{total_req}</div>'
                f'</div>'
                f'<div class="kpi-card">'
                f'<div class="kpi-label">Approved</div>'
                f'<div class="kpi-value" style="color:#067f57;">{approved}</div>'
                f'</div>'
                f'<div class="kpi-card">'
                f'<div class="kpi-label">Pending</div>'
                f'<div class="kpi-value" style="color:#a1610c;">{pending}</div>'
                f'</div>'
                f'<div class="kpi-card danger">'
                f'<div class="kpi-label">Rejected</div>'
                f'<div class="kpi-value" style="color:#c01f14;">{rejected}</div>'
                f'</div>'
                f'</div>',
                unsafe_allow_html=True
            )

            st.markdown("#### 📋 Request Log")

            for r in requests:
                status = str(r["status"])
                if status == "APPROVED":
                    badge = "✅"
                    color = "#067f57"
                elif status == "PENDING":
                    badge = "⏳"
                    color = "#a1610c"
                elif status == "REJECTED":
                    badge = "❌"
                    color = "#c01f14"
                else:
                    badge = "⚪"
                    color = "#676c7a"

                header = (
                    f"{badge} **#{r['id']}** — {r['request_type']} — "
                    f"₹{float(r['current_limit']):,.0f} → "
                    f"₹{float(r['requested_limit']):,.0f} "
                    f"— {status}"
                )

                with st.expander(header, expanded=False):
                    st.markdown(
                        f"**Status:** <span style='color:{color};font-weight:700;'>{status}</span>",
                        unsafe_allow_html=True,
                    )
                    st.write(f"**Type:** {r['request_type']}")
                    st.write(f"**Current Limit:** ₹{float(r['current_limit']):,.2f}")
                    st.write(f"**Requested Limit:** ₹{float(r['requested_limit']):,.2f}")
                    st.write(f"**Delta:** ₹{float(r['requested_delta']):,.2f}")
                    st.write(f"**Created At:** {r['created_at']}")

                    if r.get("reason"):
                        st.write(f"**Reason:** {r['reason']}")

                    if r.get("decided_at"):
                        st.write(f"**Decided At:** {r['decided_at']}")
                    if r.get("decided_by"):
                        st.write(f"**Decided By:** {r['decided_by']}")
                    if r.get("decision_note"):
                        st.info(f"Admin note: {r['decision_note']}")

                    if status == "PENDING":
                        if st.button(
                            "🚫 Cancel Request",
                            key=f"cl_cancel_{r['id']}",
                            type="secondary",
                        ):
                            ok, msg = cancel_request(r["id"], customer_id)
                            if ok:
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)


def section_card_controls():
    customer_id = st.session_state.customer_id
    user_id = st.session_state.user_id

    st.subheader("🎛️ Card Controls")
    st.caption(
        "Block your card temporarily to prevent unauthorized use. "
        "Changes take effect immediately and are logged for audit."
    )

    state = get_card_state(customer_id)

    is_blocked = bool(state.get("is_blocked"))
    block_reason = state.get("block_reason") or "—"
    blocked_at = state.get("blocked_at") or "—"

    block_color = "#c01f14" if is_blocked else "#067f57"
    block_bg = "#fdecea" if is_blocked else "#e7f9f0"
    block_border = "#f6d0cd" if is_blocked else "#a7f3d0"
    block_label = "BLOCKED" if is_blocked else "ACTIVE"

    st.markdown(
        f'<div class="lm-verdict" style="background:{block_bg};border-color:{block_border};">'
        f'<div class="lm-verdict-label" style="color:{block_color};">'
        f'Card Status</div>'
        f'<div class="lm-verdict-value" style="color:{block_color};">'
        f'{block_label}</div>'
        f'<div style="font-size:12px;color:#8b93a6;margin-top:8px;">'
        f'Reason: <b>{block_reason}</b> · Since: <b>{blocked_at}</b></div>'
        f'</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        f'<div class="kpi-row">'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Card Status</div>'
        f'<div class="kpi-value" style="color:{block_color};">'
        f'{"Blocked" if is_blocked else "Active"}</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill {"pill-red" if is_blocked else "pill-green"}">'
        f'{"🔒 Frozen" if is_blocked else "✓ Live"}</span></div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Emergency Freeze</div>'
        f'<div class="kpi-value">'
        f'{"ON" if st.session_state.get("emergency_freeze") else "OFF"}</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-amber">Session-only</span></div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    st.divider()

    st.markdown("### 🔒 Card Block / Unblock")

    colL, colR = st.columns([1, 1.2])

    with colL:
        if is_blocked:
            st.info(
                "Your card is currently **blocked**. No transactions "
                "will be authorized until you unblock it."
            )

            if st.button(
                "🔓 Unblock Card",
                use_container_width=True,
                type="primary",
                key="cc_unblock_btn",
            ):
                ok, msg = unblock_card(customer_id, user_id)
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

        else:
            st.info(
                "Block your card immediately if it is lost, stolen, "
                "or you suspect fraud. You can unblock it any time."
            )

            reason = st.selectbox(
                "Reason for blocking",
                BLOCK_REASONS,
                key="cc_block_reason",
            )

            other_text = ""
            if reason == "Other":
                other_text = st.text_input(
                    "Describe the reason",
                    key="cc_block_other",
                )

            confirm = st.checkbox(
                "I understand my card will be temporarily disabled.",
                key="cc_block_confirm",
            )

            if st.button(
                "🔒 Block Card Now",
                use_container_width=True,
                type="primary",
                key="cc_block_btn",
                disabled=not confirm,
            ):
                final_reason = other_text.strip() if reason == "Other" else reason
                if not final_reason:
                    st.error("Please provide a reason.")
                else:
                    ok, msg = block_card(customer_id, final_reason, user_id)
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

    with colR:
        st.markdown(
            '<div class="card">'
            '<div class="card-title">When should I block my card?</div>'
            '<div class="card-sub">Recommended scenarios</div>'
            '<div class="fs-kv"><span class="fs-kv-key">🚫 Lost card</span>'
            '<span class="fs-kv-val">Block immediately</span></div>'
            '<div class="fs-kv"><span class="fs-kv-key">🚨 Stolen card</span>'
            '<span class="fs-kv-val">Block + report to bank</span></div>'
            '<div class="fs-kv"><span class="fs-kv-key">⚠ Suspicious activity</span>'
            '<span class="fs-kv-val">Block + review history</span></div>'
            '<div class="fs-kv"><span class="fs-kv-key">✈ Travelling</span>'
            '<span class="fs-kv-val">Keep active, enable intl</span></div>'
            '<div class="fs-kv"><span class="fs-kv-key">🛡️ Safety pause</span>'
            '<span class="fs-kv-val">Block temporarily</span></div>'
            '</div>',
            unsafe_allow_html=True,
        )

        st.caption(
            "ℹ️ Blocking affects only real-time transaction authorization. "
            "Existing scheduled payments or refunds may still settle."
        )

    st.divider()

    st.markdown("### 🚨 Emergency Account Freeze")
    st.caption(
        "Instantly blocks ALL new transactions on your account. "
        "Unlike card block, this freezes the entire session — use "
        "only if you suspect active fraud."
    )

    frozen = bool(st.session_state.get("emergency_freeze", False))

    freeze_col1, freeze_col2 = st.columns([1, 1.2])

    with freeze_col1:
        if frozen:
            st.error("🚨 **Account is currently FROZEN.**")
            if st.button(
                "🔓 Unfreeze Account",
                key="settings_unfreeze_btn",
                use_container_width=True,
                type="primary",
            ):
                st.session_state.emergency_freeze = False
                st.success("✅ Account unfrozen. Monitoring resumed.")
                st.rerun()
        else:
            st.info("✅ **Account is active.** No emergency freeze.")
            if st.button(
                "🔒 Instant Emergency Freeze",
                key="settings_freeze_btn",
                use_container_width=True,
            ):
                st.session_state.emergency_freeze = True
                st.warning("🔒 Account frozen. Unfreeze from this panel.")
                st.rerun()

    with freeze_col2:
        st.markdown(
            '<div class="card">'
            '<div class="card-title">When to use Emergency Freeze</div>'
            '<div class="card-sub">Best-practice guidance</div>'
            '<div class="fs-kv"><span class="fs-kv-key">🚨 Active fraud</span>'
            '<span class="fs-kv-val">Freeze immediately</span></div>'
            '<div class="fs-kv"><span class="fs-kv-key">🚫 Card lost/stolen</span>'
            '<span class="fs-kv-val">Block card instead</span></div>'
            '<div class="fs-kv"><span class="fs-kv-key">✈️ Travelling</span>'
            '<span class="fs-kv-val">Do not freeze</span></div>'
            '<div class="fs-kv"><span class="fs-kv-key">🔍 Verifying alert</span>'
            '<span class="fs-kv-val">Freeze while you check</span></div>'
            '</div>',
            unsafe_allow_html=True,
        )

    st.divider()

    st.markdown("### 📜 Recent Card Control Activity")

    events = get_card_control_events(customer_id, limit=20)

    if not events:
        st.info("No card control changes yet.")
    else:
        for ev in events:
            et = ev.get("event_type", "EVENT")
            details = ev.get("details", "")
            actor = ev.get("actor", "SYSTEM")
            when = ev.get("created_at", "")

            if et == "CARD_BLOCKED":
                icon = "🔒"
                tone = "#c01f14"
            elif et == "CARD_UNBLOCKED":
                icon = "🔓"
                tone = "#067f57"
            elif et == "DOMESTIC_TOGGLED":
                icon = "🇮🇳"
                tone = "#4c5bd4"
            elif et == "INTERNATIONAL_TOGGLED":
                icon = "🌐"
                tone = "#4c5bd4"
            else:
                icon = "•"
                tone = "#676c7a"

            st.markdown(
                f'<div class="lm-audit-row">'
                f'<div class="lm-audit-icon" style="color:{tone};">{icon}</div>'
                f'<div>'
                f'<div class="lm-audit-title">{et.replace("_", " ").title()}</div>'
                f'<div class="lm-audit-sub">{details}</div>'
                f'</div>'
                f'<div class="lm-audit-cell">{actor}</div>'
                f'<div class="lm-audit-cell">{when}</div>'
                f'<div class="lm-audit-cell">—</div>'
                f'</div>',
                unsafe_allow_html=True,
            )


def section_preferences():
    st.subheader("✈️ Travel Mode")
    st.caption(
        "Declare your travel plans to reduce location-based fraud "
        "false positives. Travel Mode **never** disables fraud "
        "detection — it only lowers the location-mismatch weight for "
        "transactions inside the declared destination and date range. "
        "Travel Mode automatically expires on the end date."
    )

    customer_id = st.session_state.customer_id
    current_tm = get_travel_mode(customer_id)

    if current_tm:
        st.success(
            f"✈️ **Travel Mode is ACTIVE** — "
            f"**{current_tm['destination']}** "
            f"({current_tm['start_date']} → {current_tm['end_date']}). "
            f"Location-mismatch risk will be reduced for transactions "
            f"in this window. All other fraud checks remain active."
        )

        col_a, col_b = st.columns(2)
        with col_a:
            if st.button(
                "🚫 Disable Travel Mode",
                key="tm_disable_btn",
                type="primary",
                use_container_width=True,
            ):
                ok, msg = deactivate_travel_mode(customer_id)
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

        with col_b:
            st.info(
                "Travel Mode expires automatically after the end date — "
                "no action needed then."
            )

    else:
        st.info(
            "🛫 No active Travel Mode. Enable below to lower "
            "location-mismatch risk during your trip."
        )

        with st.form("travel_mode_form"):
            col_1, col_2 = st.columns(2)

            with col_1:
                destination = st.text_input(
                    "Travel Destination (city or country)",
                    placeholder="e.g. London, UK"
                )

            with col_2:
                default_start = date.today()
                default_end = date.today() + timedelta(days=7)

                start_date = st.date_input(
                    "Travel Start Date",
                    value=default_start,
                    key="tm_start_date",
                )
                end_date = st.date_input(
                    "Travel End Date",
                    value=default_end,
                    key="tm_end_date",
                )

            submit_tm = st.form_submit_button(
                "✈️ Enable Travel Mode",
                type="primary",
                use_container_width=True
            )

            if submit_tm:
                ok, msg = activate_travel_mode(
                    customer_id=customer_id,
                    destination=destination,
                    start_date=start_date,
                    end_date=end_date,
                )
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    with st.expander("📜 Travel Mode History", expanded=False):
        history = get_travel_history(customer_id, limit=20)
        if not history:
            st.caption("No Travel Mode history yet.")
        else:
            hist_df = pd.DataFrame(history)
            show_cols = [
                c for c in [
                    "id", "destination", "start_date", "end_date",
                    "is_active", "created_at", "deactivated_at",
                ] if c in hist_df.columns
            ]
            st.dataframe(
                hist_df[show_cols].astype(str),
                use_container_width=True,
                hide_index=True,
            )

    st.divider()

    st.subheader("🔔 Alert Preferences")
    st.caption("Configure how and when you receive fraud notifications.")

    prefs = get_alert_preferences(st.session_state.user_id)

    with st.form("prefs_form"):
        p_email = st.checkbox(
            "Email me when SUSPICIOUS / FRAUD is detected",
            value=bool(prefs["alert_email"])
        )
        p_nominees = st.checkbox(
            "Also alert my nominees on fraud",
            value=bool(prefs["alert_nominees"])
        )
        save_prefs = st.form_submit_button(
            "Save Preferences", type="primary"
        )

        if save_prefs:
            update_alert_preferences(
                st.session_state.user_id,
                p_email, False, p_nominees
            )
            st.success("Preferences saved.")
            st.rerun()


def section_password():
    st.subheader("🔐 Change Password")

    with st.form("change_pwd_form"):
        cur_pwd = st.text_input("Current Password", type="password")
        new_pwd = st.text_input("New Password", type="password")

        score, label, issues = password_strength(new_pwd)
        st.progress(score / 4)
        st.caption(f"Strength: **{label}**")
        if new_pwd and issues:
            st.caption("Missing: " + ", ".join(issues))

        confirm_pwd = st.text_input(
            "Confirm New Password", type="password"
        )
        ok_chg = st.form_submit_button(
            "Change Password", type="primary"
        )

        if ok_chg:
            if new_pwd != confirm_pwd:
                st.error("New passwords do not match.")
            else:
                success, msg = change_password(
                    st.session_state.user_id, cur_pwd, new_pwd
                )
                if success:
                    sent, _ = send_password_changed_email(
                        st.session_state.user_email,
                        st.session_state.customer_name,
                        st.session_state.user_id
                    )
                    st.success("✅ Password changed.")
                    if sent:
                        st.info("📧 Confirmation email sent.")
                else:
                    st.error(msg)


def section_manual():
    st.markdown(
        '<div class="fs-page-title">Manual Fraud Simulation Lab</div>'
        '<div class="fs-page-sub">'
        'Simulate synthetic transactions against customer behavioral '
        'baselines to evaluate real-time rule and ML inference scoring.</div>',
        unsafe_allow_html=True
    )

    selected_customer = st.session_state.customer_id
    selected_profile = profiles.get(selected_customer)

    if selected_profile is None:
        st.error(f"No profile for Customer ID {selected_customer}.")
        return

    selected_customer_email = get_customer_email(df, selected_customer)

    col_left, col_right = st.columns([1, 1.3])

    with col_left:
        st.markdown(
            f'<div class="card">'
            f'<div class="card-title">Cardholder Context</div>'
            f'<div class="card-sub">Target baseline for this simulation</div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Holder</span>'
            f'<span class="fs-kv-val">{selected_profile.get("name", "—")}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">ID</span>'
            f'<span class="fs-kv-val">{selected_customer}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Location</span>'
            f'<span class="fs-kv-val">{selected_profile.get("profile_location", "—")}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Usual Hours</span>'
            f'<span class="fs-kv-val">'
            f'{int(selected_profile.get("usual_start_hour", 0))}h – '
            f'{int(selected_profile.get("usual_end_hour", 23))}h</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Avg Amount</span>'
            f'<span class="fs-kv-val">₹{float(selected_profile.get("avg_amount", 0)):,.2f}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Max Amount</span>'
            f'<span class="fs-kv-val">₹{float(selected_profile.get("max_amount", 0)):,.2f}</span></div>'
            f'</div>',
            unsafe_allow_html=True
        )

        amount = st.number_input(
            "Transaction Amount (₹)",
            min_value=1.0,
            value=float(selected_profile["avg_amount"]),
            step=100.0,
            key="cust_manual_amount"
        )

        location_options = [
            selected_profile["profile_location"],
            "Mumbai", "Delhi", "Pune", "Bangalore", "Chennai",
            "Hyderabad", "Kolkata", "London", "New York",
            "Dubai", "Singapore"
        ]
        location_options = list(dict.fromkeys(location_options))

        selected_location = st.selectbox(
            "Transaction Location",
            location_options,
            key="cust_manual_location"
        )

        manual_hour = st.slider(
            "Transaction Hour", 0, 23,
            int(selected_profile["usual_start_hour"]),
            key="cust_manual_hour"
        )

        run_sim = st.button(
            "🔍 Analyze Transaction",
            use_container_width=True,
            key="cust_manual_run",
            type="primary"
        )

    with col_right:
        if run_sim:
            transaction_time = pd.Timestamp.now().replace(
                hour=manual_hour, minute=0, second=0, microsecond=0
            )

            customer_row = get_customer_row(df, selected_customer)
            if customer_row is None:
                st.error("Customer not found.")
                return

            transaction = {
                "transaction_id": (
                    "MANUAL-"
                    + pd.Timestamp.now().strftime("%Y%m%d%H%M%S")
                ),
                "customer_id": selected_customer,
                "name": str(customer_row["name"]),
                "card_last4": str(customer_row["card_last4"]),
                "phone": str(customer_row["phone"]),
                "email": selected_customer_email,
                "usual_location": selected_profile["profile_location"],
                "transaction_time": transaction_time,
                "amount": float(amount),
                "location": selected_location,
                "transaction_type": "MANUAL_TEST",
                "is_fraud": 0
            }

            result = process_customer_transaction(
                transaction, selected_profile
            )
            rule_result = result["rule_result"]
            ml_result = result["ml_result"]
            combined_score = result["combined_score"]
            final_status = result["final_status"]
            fraud_reasons = result["fraud_reasons"]

            if final_status == "FRAUD":
                verdict_html = (
                    '<div class="lm-verdict">'
                    '<div class="lm-verdict-label">'
                    'Critical Anomaly: Suspicious / Fraud Detected</div>'
                    '<div class="lm-verdict-value">SUSPICIOUS / FRAUD</div>'
                    '<div style="font-size:12px;color:#8b93a6;'
                    'margin-top:6px;">Combined risk exceeded threshold</div>'
                    '<div class="lm-verdict-tag">🚨 Locked</div>'
                    '</div>'
                )
            else:
                verdict_html = (
                    '<div class="lm-verdict" style="background:#e7f9f0;'
                    'border-color:#a7f3d0;">'
                    '<div class="lm-verdict-label" style="color:#067f57;">'
                    'All Checks Passed</div>'
                    '<div class="lm-verdict-value" style="color:#067f57;">'
                    'APPROVED</div>'
                    '<div class="lm-verdict-tag" style="background:#10b981;">'
                    '✓ Approved</div>'
                    '</div>'
                )
            st.markdown(verdict_html, unsafe_allow_html=True)

            rule_score_val = float(rule_result["rule_score"])
            ml_prob_val = float(ml_result["ml_probability"])

            st.markdown(
                f'<div class="lm-score-grid">'
                f'<div class="lm-score-card">'
                f'<div class="lm-score-label">Rule Score</div>'
                f'<div class="lm-score-value">{rule_score_val:.2f}'
                f'<span class="unit">/ 100</span></div>'
                f'<div class="lm-score-bar"><div class="lm-score-bar-fill '
                f'{"red" if rule_score_val >= 70 else "amber" if rule_score_val >= 30 else ""}" '
                f'style="width:{min(rule_score_val, 100):.1f}%;"></div></div>'
                f'</div>'
                f'<div class="lm-score-card">'
                f'<div class="lm-score-label">ML Probability</div>'
                f'<div class="lm-score-value">{ml_prob_val:.2f}'
                f'<span class="unit">%</span></div>'
                f'<div class="lm-score-bar"><div class="lm-score-bar-fill '
                f'{"red" if ml_prob_val >= 70 else "amber" if ml_prob_val >= 30 else ""}" '
                f'style="width:{min(ml_prob_val, 100):.1f}%;"></div></div>'
                f'</div>'
                f'<div class="lm-score-card">'
                f'<div class="lm-score-label">Combined</div>'
                f'<div class="lm-score-value">{combined_score:.2f}'
                f'<span class="unit">/ 100</span></div>'
                f'<div class="lm-score-bar"><div class="lm-score-bar-fill '
                f'{"red" if combined_score >= 70 else "amber" if combined_score >= 30 else ""}" '
                f'style="width:{min(combined_score, 100):.1f}%;"></div></div>'
                f'</div>'
                f'</div>',
                unsafe_allow_html=True
            )

            if rule_result.get("travel_mode_active"):
                if rule_result.get("travel_location_authorized"):
                    st.info(
                        f"✈️ **Travel Mode — Authorized Location.** "
                        f"Transaction in **{selected_location}** matches "
                        f"your declared travel destination. Location is "
                        f"treated as authorized and does **not** count "
                        f"as a fraud factor."
                    )
                else:
                    st.info(
                        f"✈️ **Travel Mode applied** — "
                        f"{rule_result.get('travel_mode_reason', '')}"
                    )

            if fraud_reasons:
                st.markdown(
                    '<div class="card-title" style="margin-top:16px;">'
                    'Explainability: Root Cause Analysis</div>',
                    unsafe_allow_html=True
                )
                shown = 0
                for reason in _strip_travel_reasons(fraud_reasons):
                    shown += 1
                    st.write(f"🔴 **{shown}.** {reason}")
                if shown == 0:
                    st.success("✅ No fraud signals detected.")
            else:
                st.success("✅ No fraud signals detected.")

            alert_sent = False
            if final_status == "FRAUD":
                prefs = get_alert_preferences(st.session_state.user_id)
                if prefs["alert_email"]:
                    manual_category = "fraud"
                    alert_sent = handle_fraud_alerts(
                        transaction=transaction,
                        combined_score=combined_score,
                        fraud_reasons=fraud_reasons,
                        show_ui=True,
                        send_nominees=bool(prefs["alert_nominees"]),
                        alert_category=manual_category,
                    )

            save_transaction(
                transaction, rule_result, ml_result,
                combined_score, final_status, alert_sent
            )
            st.success("💾 Transaction saved to ledger.")

        else:
            st.markdown(
                '<div class="card" style="text-align:center;'
                'padding:40px 24px;">'
                '<div style="font-size:36px;margin-bottom:12px;">🧪</div>'
                '<div class="card-title">'
                'Configure parameters and click Analyze</div>'
                '<div class="card-sub">'
                'The transaction will be scored through the same '
                'rule + ML pipeline used in production monitoring.'
                '</div>'
                '</div>',
                unsafe_allow_html=True
            )


def render_customer_dashboard():
    render_customer_sidebar()
    section = st.session_state.get("active_section", "overview")

    if section == "card":
        section_card()
    elif section == "overview":
        section_overview()
    elif section == "monitor":
        section_monitor()
    elif section == "history":
        section_history()
    elif section == "my_requests":
        section_my_requests()
    elif section == "analytics":
        section_analytics()
    elif section == "alerts":
        section_alerts()
    elif section == "help":
        section_help()
    elif section == "settings":
        section_settings()
    elif section == "manual":
        section_manual()
    else:
        section_overview()


# ============================================================
# ADMIN PANEL
# ============================================================

ADMIN_SECTIONS = [
    ("overview",       "📊  Overview"),
    ("help",           "❓  Help Desk"),
    ("customers",      "👤  Customer Management"),
    ("add_customer",   "➕  Add New Customer"),
    ("travel",         "✈️  Travel Modes"),
    ("txn_requests",   "📨  Transaction Requests"),
    ("nominee_appr",   "👥  Nominee Approvals"),
    ("credit_limit",   "💠  Credit Limit Requests"),
    ("recent_txns",    "📜  Recent Transactions"),
    ("users",          "👤  User Management"),
]


def render_admin_sidebar():
    st.sidebar.markdown(
        '<div style="padding:8px 4px 12px 4px;">'
        '<div style="font-size:11px;color:#c9cdf5;'
        'text-transform:uppercase;letter-spacing:1.5px;'
        'font-weight:700;">Admin Console</div>'
        '</div>',
        unsafe_allow_html=True
    )

    st.sidebar.markdown(
        f'<div style="background:rgba(255,255,255,0.10);'
        f'border:1px solid rgba(255,255,255,0.14);'
        f'border-radius:12px;padding:12px 14px;margin-bottom:14px;">'
        f'<div style="font-size:10px;color:#c9cdf5;'
        f'text-transform:uppercase;letter-spacing:1.2px;'
        f'margin-bottom:4px;">Signed in as</div>'
        f'<div style="font-size:13px;font-weight:700;color:#ffffff;">'
        f'{st.session_state.customer_name}</div>'
        f'<div style="font-size:11px;color:#c9cdf5;margin-top:2px;'
        f'font-family:JetBrains Mono,monospace;">'
        f'ID: {st.session_state.customer_id} · ADMIN</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    st.sidebar.markdown(
        '<div style="font-size:10px;color:#c9cdf5;'
        'text-transform:uppercase;letter-spacing:1.5px;'
        'font-weight:700;margin-bottom:8px;">Sections</div>',
        unsafe_allow_html=True
    )

    for key, label in ADMIN_SECTIONS:
        if st.sidebar.button(
            label,
            use_container_width=True,
            key=f"admin_nav_{key}",
        ):
            st.session_state.admin_section = key
            st.rerun()

    st.sidebar.divider()

    if st.sidebar.button(
        "⬅️  Back to Dashboard",
        use_container_width=True,
        key="admin_sidebar_back",
    ):
        st.session_state.view_mode = "public"
        st.session_state.admin_section = "overview"
        st.rerun()

    if st.sidebar.button(
        "🚪  Logout",
        use_container_width=True,
        key="admin_sidebar_logout",
    ):
        for k in [
            "logged_in", "user_id", "customer_id",
            "customer_name", "user_email", "user_role",
            "must_change_password", "monitoring_active",
            "view_mode", "last_activity", "active_section",
            "travel_mode", "intl_txns", "emergency_freeze",
            "otp_stage", "otp_identifier", "otp_purpose",
            "otp_pending_user", "cl_last_eligibility",
            "cl_last_request", "monitor_started_at",
            "monitor_last_txn_at", "admin_section",
        ]:
            st.session_state.pop(k, None)
        st.session_state.logged_in = False
        st.session_state.view_mode = "public"
        st.rerun()

    st.sidebar.divider()
    st.sidebar.markdown(
        f'<div style="font-size:11px;color:#c9cdf5;">'
        f'⏱️ Auto-logout after {SESSION_TIMEOUT_MINUTES} min idle'
        f'</div>',
        unsafe_allow_html=True
    )


def admin_section_overview():
    st.markdown(
        '<div class="fs-page-title">📊 Customer Overview</div>'
        '<div class="fs-page-sub">'
        'Aggregate telemetry across every customer — fraud exposure, '
        'alert activity, and per-customer risk.</div>',
        unsafe_allow_html=True
    )

    try:
        all_txns = get_filtered_transactions(limit=20000)
    except Exception:
        all_txns = pd.DataFrame()

    if all_txns.empty:
        st.info(
            "No transactions recorded yet. Once customers start using "
            "the Live Monitor, aggregate metrics will appear here."
        )
        return

    _raw = (
        all_txns["final_status"]
        .astype(str).str.upper().str.strip()
        .replace({"NAN": "", "NONE": "", "": "LEGITIMATE"})
    )
    all_txns["final_status"] = _raw.where(
        _raw == "FRAUD", "LEGITIMATE"
    )

    total = int(len(all_txns))
    fraud = int((all_txns["final_status"] == "FRAUD").sum())
    legit = total - fraud
    fraud_rate = (fraud / total * 100) if total else 0.0

    try:
        cust_stats = get_statistics()
        alert_total = int(cust_stats.get("alerts", 0))
    except Exception:
        alert_total = 0

    n_customers = int(all_txns["customer_id"].astype(str).nunique())

    st.markdown(
        f'<div class="kpi-row">'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Customers Monitored</div>'
        f'<div class="kpi-value">{n_customers:,}</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-blue">Live</span></div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Total Transactions</div>'
        f'<div class="kpi-value">{total:,}</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-blue">All customers</span></div>'
        f'</div>'
        f'<div class="kpi-card danger">'
        f'<div class="kpi-label">Fraud Flagged</div>'
        f'<div class="kpi-value">{fraud:,}'
        f'<span class="kpi-delta down">{fraud_rate:.1f}%</span>'
        f'</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-red">● Suspicious</span></div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Alerts Delivered</div>'
        f'<div class="kpi-value">{alert_total:,}</div>'
        f'<div class="kpi-sub">'
        f'<span class="pill pill-amber">📧 Multi-channel</span></div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    agg = (
        all_txns.assign(
            _is_fraud=(all_txns["final_status"] == "FRAUD").astype(int),
            _amount=pd.to_numeric(all_txns.get("amount", 0),
                                  errors="coerce").fillna(0),
            _ts=pd.to_datetime(
                all_txns.get("transaction_time", pd.NaT),
                errors="coerce"
            ),
        )
        .groupby("customer_id", dropna=False)
        .agg(
            txns=("final_status", "size"),
            fraud=("_is_fraud", "sum"),
            volume=("_amount", "sum"),
            last_seen=("_ts", "max"),
        )
        .reset_index()
    )
    agg["legit"] = agg["txns"] - agg["fraud"]
    agg["fraud_rate"] = (
        (agg["fraud"] / agg["txns"].replace(0, pd.NA)) * 100
    ).fillna(0.0)
    agg["customer_id"] = agg["customer_id"].astype(str)

    try:
        kyc_rows = get_latest_kyc_per_customer() or []
        kyc_map = {str(r["customer_id"]): r.get("status", "—")
                   for r in kyc_rows}
    except Exception:
        kyc_map = {}
    agg["kyc_status"] = agg["customer_id"].map(
        lambda c: kyc_map.get(c, KYC_NOT_REQUESTED)
    )

    try:
        tms = get_all_active_travel_modes() or []
        travel_set = {str(t.get("customer_id")) for t in tms}
    except Exception:
        travel_set = set()
    agg["travel_mode"] = agg["customer_id"].apply(
        lambda c: "ON" if c in travel_set else "OFF"
    )

    try:
        nominees_by_cust = {}
        for c in agg["customer_id"].tolist():
            try:
                nominees_by_cust[c] = len(get_approved_nominees(c) or [])
            except Exception:
                nominees_by_cust[c] = 0
        agg["nominees"] = agg["customer_id"].map(nominees_by_cust).fillna(0).astype(int)
    except Exception:
        agg["nominees"] = 0

    col_ch1, col_ch2 = st.columns(2)

    with col_ch1:
        dist = pd.DataFrame({
            "Status": ["Fraud/Suspicious", "Legitimate"],
            "Count": [fraud, legit],
        })
        fig1 = px.pie(
            dist, names="Status", values="Count",
            title="Fraud vs Legitimate (all customers)",
            color="Status",
            color_discrete_map={
                "Fraud/Suspicious": "#e2483c",
                "Legitimate": "#10b981",
            }
        )
        fig1.update_layout(
            paper_bgcolor="#fffdf8", plot_bgcolor="#fffdf8",
            font_color="#0f1326", font_family="Inter",
            margin=dict(l=10, r=10, t=40, b=10),
        )
        st.plotly_chart(fig1, use_container_width=True)

    with col_ch2:
        top10 = agg.sort_values("txns", ascending=False).head(10)
        fig2 = px.bar(
            top10, x="customer_id", y="txns",
            title="Top 10 Customers by Transaction Volume",
            color_discrete_sequence=["#4c5bd4"],
        )
        fig2.update_layout(
            paper_bgcolor="#fffdf8", plot_bgcolor="#fffdf8",
            font_color="#0f1326", font_family="Inter",
            xaxis_title="Customer ID", yaxis_title="Transactions",
            margin=dict(l=10, r=10, t=40, b=10),
        )
        st.plotly_chart(fig2, use_container_width=True)

    st.markdown(
        '<div class="card-title" style="margin-top:10px;">'
        '🚨 Top Risk Customers</div>'
        '<div class="card-sub">'
        'Customers with the highest fraud rate and fraud count</div>',
        unsafe_allow_html=True
    )

    risk_board = (
        agg[agg["fraud"] > 0]
        .sort_values(["fraud_rate", "fraud"], ascending=[False, False])
        .head(5)
    )

    if risk_board.empty:
        st.success("✅ No fraud-flagged customers to review.")
    else:
        for _, r in risk_board.iterrows():
            st.markdown(
                f'<div class="lm-audit-row">'
                f'<div class="lm-audit-icon" style="color:#c01f14;">⚠</div>'
                f'<div>'
                f'<div class="lm-audit-title">Customer {r["customer_id"]}</div>'
                f'<div class="lm-audit-sub">'
                f'{int(r["fraud"])} fraud · '
                f'{int(r["txns"])} total · '
                f'{r["fraud_rate"]:.1f}% fraud rate</div>'
                f'</div>'
                f'<div class="lm-audit-cell">'
                f'₹{r["volume"]:,.0f}</div>'
                f'<div class="lm-audit-cell">'
                f'{r["travel_mode"]}</div>'
                f'<div class="lm-audit-cell">'
                f'{r["kyc_status"]}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    st.markdown(
        '<div class="card-title" style="margin-top:18px;">'
        '📋 Per-Customer Telemetry</div>'
        '<div class="card-sub">'
        'Sort any column — click headers to re-order</div>',
        unsafe_allow_html=True
    )

    display_df = agg.copy()
    display_df["last_seen"] = display_df["last_seen"].apply(
        lambda v: fmt_ist(v) if pd.notna(v) else "—"
    )
    display_df = display_df.rename(
        columns={
            "customer_id": "Customer ID",
            "txns": "Txns",
            "fraud": "Fraud",
            "legit": "Legit",
            "fraud_rate": "Fraud %",
            "volume": "Volume (₹)",
            "nominees": "Nominees",
            "travel_mode": "Travel",
            "kyc_status": "KYC",
            "last_seen": "Last Seen (IST)",
        }
    )[[
        "Customer ID", "Txns", "Fraud", "Legit",
        "Fraud %", "Volume (₹)", "Nominees",
        "Travel", "KYC", "Last Seen (IST)",
    ]]

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
    )

    st.markdown(
        '<div class="card-title" style="margin-top:18px;">'
        '🔍 Drill Down</div>'
        '<div class="card-sub">'
        'Select a customer to see their recent activity</div>',
        unsafe_allow_html=True
    )

    drill_id = st.selectbox(
        "Customer",
        sorted(agg["customer_id"].unique().tolist()),
        key="admin_overview_drill_customer",
    )

    if drill_id:
        try:
            cust_txns = get_filtered_transactions(
                customer_id=drill_id, limit=10
            )
        except Exception:
            cust_txns = pd.DataFrame()

        prof = profiles.get(str(drill_id)) or {}
        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown(
                f'<div class="card">'
                f'<div class="card-title">Customer</div>'
                f'<div class="fs-kv"><span class="fs-kv-key">ID</span>'
                f'<span class="fs-kv-val">{drill_id}</span></div>'
                f'<div class="fs-kv"><span class="fs-kv-key">Name</span>'
                f'<span class="fs-kv-val">{prof.get("name", "—")}</span></div>'
                f'<div class="fs-kv"><span class="fs-kv-key">Email</span>'
                f'<span class="fs-kv-val">{prof.get("email", "—")}</span></div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        with c2:
            st.markdown(
                f'<div class="card">'
                f'<div class="card-title">Behavioural Baseline</div>'
                f'<div class="fs-kv"><span class="fs-kv-key">Avg Amount</span>'
                f'<span class="fs-kv-val">₹{float(prof.get("avg_amount", 0)):,.0f}</span></div>'
                f'<div class="fs-kv"><span class="fs-kv-key">Max Amount</span>'
                f'<span class="fs-kv-val">₹{float(prof.get("max_amount", 0)):,.0f}</span></div>'
                f'<div class="fs-kv"><span class="fs-kv-key">Location</span>'
                f'<span class="fs-kv-val">{prof.get("profile_location", "—")}</span></div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        with c3:
            row = agg[agg["customer_id"] == drill_id].iloc[0]
            st.markdown(
                f'<div class="card">'
                f'<div class="card-title">Risk Summary</div>'
                f'<div class="fs-kv"><span class="fs-kv-key">Total Txns</span>'
                f'<span class="fs-kv-val">{int(row["txns"])}</span></div>'
                f'<div class="fs-kv"><span class="fs-kv-key">Fraud</span>'
                f'<span class="fs-kv-val" style="color:#c01f14;">{int(row["fraud"])}</span></div>'
                f'<div class="fs-kv"><span class="fs-kv-key">Fraud %</span>'
                f'<span class="fs-kv-val">{row["fraud_rate"]:.1f}%</span></div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        if not cust_txns.empty:
            cols = [
                "transaction_time", "transaction_id", "amount",
                "location", "combined_score", "final_status",
            ]
            avail = [c for c in cols if c in cust_txns.columns]
            st.dataframe(
                cust_txns[avail].astype(str),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No transactions recorded for this customer yet.")


def admin_section_help():
    st.markdown(
        '<div class="fs-page-title">❓ Help Desk</div>'
        '<div class="fs-page-sub">'
        'Review customer help tickets, reply, and update status. '
        'Every reply triggers a customer email notification.</div>',
        unsafe_allow_html=True
    )

    counts = get_ticket_counts()

    st.markdown(
        f'<div class="kpi-row">'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Total Tickets</div>'
        f'<div class="kpi-value">{counts["TOTAL"]}</div>'
        f'</div>'
        f'<div class="kpi-card danger">'
        f'<div class="kpi-label">Open</div>'
        f'<div class="kpi-value" style="color:#c01f14;">'
        f'{counts["OPEN"]}</div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">In Progress</div>'
        f'<div class="kpi-value" style="color:#a1610c;">'
        f'{counts["IN_PROGRESS"]}</div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Resolved / Closed</div>'
        f'<div class="kpi-value" style="color:#067f57;">'
        f'{counts["RESOLVED"] + counts["CLOSED"]}</div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    col_f1, col_f2 = st.columns(2)
    with col_f1:
        status_filter = st.selectbox(
            "Filter by status",
            ["All"] + HELP_STATUSES,
            key="admin_help_status_filter",
        )
    with col_f2:
        search_q = st.text_input(
            "Search (ticket ID / subject / customer)",
            key="admin_help_search",
        )

    if status_filter == "All":
        tickets = list_all_tickets(limit=500)
    else:
        tickets = list_all_tickets(limit=500, status_filter=status_filter)

    if search_q.strip():
        needle = search_q.strip().lower()
        tickets = [
            t for t in tickets
            if (needle in str(t.get("ticket_id", "")).lower()
                or needle in str(t.get("subject", "")).lower()
                or needle in str(t.get("customer_id", "")).lower()
                or needle in str(t.get("customer_name", "")).lower())
        ]

    if not tickets:
        st.info("No tickets match your filter.")
        return

    for t in tickets:
        tid = t["ticket_id"]
        status = t.get("status", "OPEN")
        priority = t.get("priority", "NORMAL")

        status_pill = {
            "OPEN":         "pill-blue",
            "IN_PROGRESS":  "pill-amber",
            "RESOLVED":     "pill-green",
            "CLOSED":       "pill-gray",
        }.get(status, "pill-gray")
        prio_pill = {
            "LOW":     "pill-gray",
            "NORMAL":  "pill-blue",
            "HIGH":    "pill-amber",
            "URGENT":  "pill-red",
        }.get(priority, "pill-gray")

        header = (
            f"**{tid}** — {t['subject']} "
            f"· {t.get('customer_id')} · {status}"
        )
        with st.expander(header, expanded=False):
            st.markdown(
                f'<span class="pill {status_pill}">{status}</span> '
                f'<span class="pill {prio_pill}">{priority}</span> '
                f'<span class="pill pill-gray">{t["category"]}</span>',
                unsafe_allow_html=True,
            )
            st.write(f"**Customer:** {t.get('customer_name') or '—'} "
                     f"({t.get('customer_id')})")
            st.write(f"**Email:** {t.get('customer_email') or '—'}")
            st.write(f"**Created:** {t.get('created_at')}")
            st.write(f"**Updated:** {t.get('updated_at')}")

            st.markdown("**Original message:**")
            st.info(t.get("description") or "—")

            st.markdown("**Conversation:**")
            msgs = get_ticket_messages(tid)
            if not msgs:
                st.caption("No messages yet.")
            for m in msgs:
                role = m.get("author_role", "customer")
                bubble_bg = "#eef1fb" if role == "admin" else "#f9fafb"
                who = "Admin" if role == "admin" else "Customer"
                st.markdown(
                    f'<div style="background:{bubble_bg};'
                    f'border:1px solid #e6e9f0;border-radius:10px;'
                    f'padding:10px 14px;margin-bottom:8px;">'
                    f'<div style="font-size:11px;color:#8b93a6;'
                    f'margin-bottom:4px;">'
                    f'<b>{who}</b> · {m.get("created_at", "")}'
                    f'</div>'
                    f'<div style="white-space:pre-wrap;color:#0f1326;">'
                    f'{html_escape_for_display(m.get("message", ""))}'
                    f'</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

            with st.form(f"admin_reply_{tid}"):
                reply_text = st.text_area(
                    "Admin reply",
                    key=f"admin_reply_text_{tid}",
                    height=100,
                )
                new_status = st.selectbox(
                    "Set status after reply",
                    HELP_STATUSES,
                    index=HELP_STATUSES.index(status)
                        if status in HELP_STATUSES else 0,
                    key=f"admin_reply_status_{tid}",
                )
                send = st.form_submit_button(
                    "📨 Send Reply", type="primary",
                )

                if send:
                    if not reply_text.strip() and new_status == status:
                        st.error("Write a reply or change the status.")
                    else:
                        if reply_text.strip():
                            ok, m_ = add_ticket_message(
                                ticket_id=tid,
                                author_id=st.session_state.user_id,
                                author_role="admin",
                                author_name=st.session_state.customer_name,
                                message=reply_text,
                            )
                            if not ok:
                                st.error(m_)
                            else:
                                try:
                                    send_help_reply_email_customer(
                                        customer_email=t.get("customer_email") or "",
                                        customer_name=t.get("customer_name") or "",
                                        ticket_id=tid,
                                        subject=t["subject"],
                                        admin_reply_snippet=reply_text[:400],
                                        new_status=status,
                                    )
                                except Exception:
                                    pass

                        if new_status != status:
                            ok2, m2 = update_ticket_status(
                                tid, new_status,
                                st.session_state.user_id,
                                note="Set via admin reply panel",
                            )
                            if ok2:
                                try:
                                    send_help_status_email_customer(
                                        customer_email=t.get("customer_email") or "",
                                        customer_name=t.get("customer_name") or "",
                                        ticket_id=tid,
                                        subject=t["subject"],
                                        new_status=new_status,
                                    )
                                except Exception:
                                    pass

                        st.success("Reply sent.")
                        st.rerun()

            col_a, col_b, col_c = st.columns(3)
            with col_a:
                if status != "RESOLVED" and st.button(
                    "✅ Mark Resolved", key=f"admin_resolve_{tid}",
                    use_container_width=True,
                ):
                    ok, m_ = update_ticket_status(
                        tid, "RESOLVED", st.session_state.user_id
                    )
                    if ok:
                        try:
                            send_help_status_email_customer(
                                customer_email=t.get("customer_email") or "",
                                customer_name=t.get("customer_name") or "",
                                ticket_id=tid,
                                subject=t["subject"],
                                new_status="RESOLVED",
                            )
                        except Exception:
                            pass
                        st.success(m_)
                        st.rerun()
            with col_b:
                if status != "CLOSED" and st.button(
                    "📁 Close Ticket", key=f"admin_close_{tid}",
                    use_container_width=True,
                ):
                    ok, m_ = update_ticket_status(
                        tid, "CLOSED", st.session_state.user_id
                    )
                    if ok:
                        try:
                            send_help_status_email_customer(
                                customer_email=t.get("customer_email") or "",
                                customer_name=t.get("customer_name") or "",
                                ticket_id=tid,
                                subject=t["subject"],
                                new_status="CLOSED",
                            )
                        except Exception:
                            pass
                        st.success(m_)
                        st.rerun()
            with col_c:
                new_prio = st.selectbox(
                    "Priority",
                    HELP_PRIORITIES,
                    index=HELP_PRIORITIES.index(priority)
                        if priority in HELP_PRIORITIES else 1,
                    key=f"admin_prio_{tid}",
                )
                if st.button(
                    "💾 Update Priority",
                    key=f"admin_prio_btn_{tid}",
                    use_container_width=True,
                ):
                    ok, m_ = set_ticket_priority(
                        tid, new_prio, st.session_state.user_id
                    )
                    if ok:
                        st.success(m_)
                        st.rerun()
                    else:
                        st.error(m_)


def admin_section_customers():
    st.markdown(
        '<div class="fs-page-title">👤 Customer Management</div>'
        '<div class="fs-page-sub">'
        'View and edit customer details. Every change triggers an '
        'email alert to the customer and is logged for audit.</div>',
        unsafe_allow_html=True
    )

    cust_ids = sorted(list(profiles.keys()))
    if not cust_ids:
        st.info("No customers found.")
        return

    target = st.selectbox(
        "Select customer",
        cust_ids,
        key="admin_cust_mgmt_select",
    )

    profile = profiles.get(target) or {}
    override = get_override(target) or {}

    def _eff(field):
        v = override.get(field)
        if v is not None and str(v).strip() != "":
            return str(v)
        return str(profile.get(field, "") or "")

    st.markdown("### Current Details")
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown(
            f'<div class="card">'
            f'<div class="card-title">Profile</div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Customer ID</span>'
            f'<span class="fs-kv-val">{target}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Name</span>'
            f'<span class="fs-kv-val">{_eff("name") or "—"}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Email</span>'
            f'<span class="fs-kv-val">{_eff("email") or "—"}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Phone</span>'
            f'<span class="fs-kv-val">{_eff("phone") or "—"}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Location</span>'
            f'<span class="fs-kv-val">{_eff("usual_location") or "—"}</span></div>'
            f'</div>',
            unsafe_allow_html=True,
        )
    with col_b:
        st.markdown(
            f'<div class="card">'
            f'<div class="card-title">Card</div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Card Type</span>'
            f'<span class="fs-kv-val">{_eff("card_type") or "—"}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Card Number</span>'
            f'<span class="fs-kv-val">{_eff("card_number") or "—"}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Last 4</span>'
            f'<span class="fs-kv-val">{_eff("card_last4") or "—"}</span></div>'
            f'<div class="fs-kv"><span class="fs-kv-key">Expiry</span>'
            f'<span class="fs-kv-val">{_eff("card_expiry") or "—"}</span></div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    st.markdown("### Edit Details")

    with st.form("admin_edit_customer_form"):
        ecol_a, ecol_b = st.columns(2)
        with ecol_a:
            new_name = st.text_input("Name", value=_eff("name"))
            new_email = st.text_input("Email", value=_eff("email"))
            new_phone = st.text_input("Phone", value=_eff("phone"))
            new_location = st.text_input(
                "Usual Location", value=_eff("usual_location")
            )
        with ecol_b:
            new_card_type = st.text_input(
                "Card Type", value=_eff("card_type")
            )
            new_card_number = st.text_input(
                "Card Number", value=_eff("card_number")
            )
            new_card_last4 = st.text_input(
                "Card Last 4", value=_eff("card_last4")
            )
            new_card_expiry = st.text_input(
                "Card Expiry", value=_eff("card_expiry")
            )

        reason = st.text_area(
            "Reason for change (optional)",
            placeholder="e.g. Customer called to update phone number",
        )

        save_btn = st.form_submit_button(
            "💾 Save Changes", type="primary",
            use_container_width=True,
        )

        if save_btn:
            updates = {
                "name": new_name,
                "email": new_email,
                "phone": new_phone,
                "usual_location": new_location,
                "card_type": new_card_type,
                "card_number": new_card_number,
                "card_last4": new_card_last4,
                "card_expiry": new_card_expiry,
            }

            ok, err, changed = save_override(
                customer_id=target,
                updates=updates,
                admin_id=st.session_state.user_id,
            )

            if not ok:
                st.error(err or "Failed to save.")
            elif not changed:
                st.info("No changes to save.")
            else:
                st.success(
                    f"✅ Saved {len(changed)} change(s) for {target}."
                )

                try:
                    send_profile_update_email(
                        customer_email=updates["email"] or _eff("email"),
                        customer_name=updates["name"] or _eff("name"),
                        customer_id=target,
                        changed_fields=changed,
                        admin_name=st.session_state.customer_name or "Support Team",
                    )
                except Exception:
                    pass

                try:
                    log_alert(
                        transaction_id="PROFILE-UPDATE",
                        recipient_email=updates["email"] or _eff("email"),
                        recipient_type="customer",
                        alert_type="PROFILE_CHANGE",
                        status="sent",
                        message="Admin updated customer profile.",
                        reason=reason or "Admin profile update",
                    )
                except Exception:
                    pass

                st.rerun()

    st.markdown("### Change History")
    audit = get_profile_audit(target, limit=100)
    if not audit:
        st.caption("No changes recorded yet.")
    else:
        audit_df = pd.DataFrame(audit).astype(str)
        st.dataframe(audit_df, use_container_width=True, hide_index=True)


# ============================================================
# ADMIN — ADD NEW CUSTOMER
# ============================================================

def admin_section_add_customer():
    """Admin panel: onboard brand-new customers."""

    st.markdown(
        '<div class="fs-page-title">➕ Add New Customer</div>'
        '<div class="fs-page-sub">'
        'Create a brand-new customer. A new row is appended to '
        '<b>customer_spending.csv</b> and a login account is created '
        'with a temporary password. The customer will be asked to '
        'change their password on first login.</div>',
        unsafe_allow_html=True
    )

    existing_ids = sorted(list(profiles.keys()))

    tab_create, tab_existing = st.tabs(
        ["➕ Create New Customer", f"📋 Existing ({len(existing_ids)})"]
    )

    with tab_create:
        st.markdown("### 1. Customer Identity")

        with st.form("add_new_customer_form", clear_on_submit=False):
            col_a, col_b = st.columns(2)

            with col_a:
                customer_id = st.text_input(
                    "Customer ID *",
                    placeholder="e.g. C016",
                    help="Must be unique across CSV and auth DB.",
                )
                name = st.text_input(
                    "Full Name *",
                    placeholder="e.g. Ravi Sharma",
                )
                email = st.text_input(
                    "Email *",
                    placeholder="customer@example.com",
                )

            with col_b:
                phone = st.text_input(
                    "Phone *",
                    placeholder="+919876543210",
                )
                location = st.text_input(
                    "Usual Location *",
                    placeholder="e.g. Mumbai",
                )
                card_type = st.selectbox(
                    "Card Type",
                    ["VISA", "MASTERCARD", "RUPAY", "AMEX"],
                )

            st.markdown("#### Card Details")
            card_col1, card_col2 = st.columns(2)
            with card_col1:
                card_number = st.text_input(
                    "Card Number *",
                    placeholder="4111 1111 1111 1111",
                )
            with card_col2:
                card_expiry = st.text_input(
                    "Card Expiry *",
                    placeholder="MM/YY",
                )

            st.markdown("#### Spending Baseline")
            base_col1, base_col2, base_col3 = st.columns(3)
            with base_col1:
                avg_amount = st.number_input(
                    "Average Amount (₹)",
                    min_value=0.0, value=5000.0, step=100.0,
                )
            with base_col2:
                min_amount = st.number_input(
                    "Minimum Amount (₹)",
                    min_value=0.0, value=500.0, step=100.0,
                )
            with base_col3:
                max_amount = st.number_input(
                    "Maximum Amount (₹)",
                    min_value=0.0, value=50000.0, step=100.0,
                )

            st.markdown("#### Account Delivery")
            send_credentials = st.checkbox(
                "📧 Email temporary password to the customer now",
                value=True,
                help="If unchecked, the temp password is shown "
                     "on screen only — you'll need to share it manually.",
            )

            submitted = st.form_submit_button(
                "✅ Create Customer Account",
                type="primary",
                use_container_width=True,
            )

            if submitted:
                with st.spinner("Creating customer…"):
                    ok, msg, extras = create_new_customer(
                        customer_id=customer_id,
                        name=name,
                        email=email,
                        phone=phone,
                        location=location,
                        card_type=card_type,
                        card_number=card_number,
                        card_expiry=card_expiry,
                        avg_amount=avg_amount,
                        min_amount=min_amount,
                        max_amount=max_amount,
                        csv_path=CSV_FILE,
                        admin_id=st.session_state.user_id,
                    )

                if not ok:
                    st.error(msg)
                else:
                    st.success(msg)

                    temp_pwd = extras.get("temp_password", "")
                    user_id_val = extras.get("user_id", "")
                    cust_email = extras.get("email", email)

                    sent_ok, send_msg = False, "Not requested."
                    if send_credentials:
                        try:
                            sent_ok, send_msg = send_userid_email(
                                cust_email, name, user_id_val, temp_pwd
                            )
                        except Exception as exc:
                            send_msg = str(exc)

                    st.markdown(
                        f'<div class="card" style="margin-top:16px;'
                        f'border-left:4px solid #10b981;">'
                        f'<div class="card-title">'
                        f'🎉 Account Created</div>'
                        f'<div class="fs-kv">'
                        f'<span class="fs-kv-key">Customer ID</span>'
                        f'<span class="fs-kv-val">{extras["customer_id"]}'
                        f'</span></div>'
                        f'<div class="fs-kv">'
                        f'<span class="fs-kv-key">User ID</span>'
                        f'<span class="fs-kv-val">{user_id_val}'
                        f'</span></div>'
                        f'<div class="fs-kv">'
                        f'<span class="fs-kv-key">Email</span>'
                        f'<span class="fs-kv-val">{cust_email}'
                        f'</span></div>'
                        f'<div class="fs-kv">'
                        f'<span class="fs-kv-key">Temp Password</span>'
                        f'<span class="fs-kv-val" '
                        f'style="font-family:JetBrains Mono,monospace;">'
                        f'{temp_pwd}</span></div>'
                        f'<div class="fs-kv">'
                        f'<span class="fs-kv-key">Email Sent</span>'
                        f'<span class="fs-kv-val">'
                        f'{"✅ Yes" if sent_ok else "⚠️ No — share manually"}'
                        f'</span></div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

                    if send_credentials and not sent_ok:
                        st.warning(f"Email failed: {send_msg}")

                    st.info(
                        "ℹ️ The customer will be **prompted to change "
                        "their password** on first login. They will "
                        "also be able to see their card, transactions, "
                        "and alerts immediately."
                    )

                    try:
                        st.cache_data.clear()
                    except Exception:
                        pass

    with tab_existing:
        st.markdown(f"### All Customers ({len(existing_ids)})")

        if not existing_ids:
            st.info("No customers registered yet.")
            return

        st.markdown(
            f'<div class="kpi-row">'
            f'<div class="kpi-card">'
            f'<div class="kpi-label">Total Customers</div>'
            f'<div class="kpi-value">{len(existing_ids)}</div>'
            f'<div class="kpi-sub">'
            f'<span class="pill pill-blue">Active</span></div>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        rows = []
        for cid in existing_ids:
            p = profiles.get(cid) or {}
            rows.append({
                "Customer ID": cid,
                "Name": p.get("name", "—"),
                "Email": p.get("email", "—"),
                "Phone": p.get("phone", "—"),
                "Location": p.get("profile_location", "—"),
                "Card": (p.get("card_type", "—") or "—").upper(),
                "Avg ₹": f"{float(p.get('avg_amount', 0)):,.0f}",
            })

        st.dataframe(
            pd.DataFrame(rows),
            use_container_width=True,
            hide_index=True,
        )

        st.markdown("#### 🔍 Quick Lookup")
        pick = st.selectbox(
            "Select customer",
            existing_ids,
            key="add_cust_lookup",
        )
        if pick:
            p = profiles.get(pick) or {}
            st.markdown(
                f'<div class="card">'
                f'<div class="card-title">{p.get("name", "—")}</div>'
                f'<div class="fs-kv">'
                f'<span class="fs-kv-key">Customer ID</span>'
                f'<span class="fs-kv-val">{pick}</span></div>'
                f'<div class="fs-kv">'
                f'<span class="fs-kv-key">Email</span>'
                f'<span class="fs-kv-val">{p.get("email", "—")}</span>'
                f'</div>'
                f'<div class="fs-kv">'
                f'<span class="fs-kv-key">Phone</span>'
                f'<span class="fs-kv-val">{p.get("phone", "—")}</span>'
                f'</div>'
                f'<div class="fs-kv">'
                f'<span class="fs-kv-key">Location</span>'
                f'<span class="fs-kv-val">'
                f'{p.get("profile_location", "—")}</span></div>'
                f'<div class="fs-kv">'
                f'<span class="fs-kv-key">Avg Amount</span>'
                f'<span class="fs-kv-val">'
                f'₹{float(p.get("avg_amount", 0)):,.0f}</span></div>'
                f'</div>',
                unsafe_allow_html=True,
            )


def admin_section_travel():
    st.markdown(
        '<div class="fs-page-title">✈️ Active Travel Modes</div>'
        '<div class="fs-page-sub">'
        'Customers currently travelling — location-mismatch risk is '
        'reduced for their declared destination and date range. '
        'All other fraud checks remain active.</div>',
        unsafe_allow_html=True
    )

    active_tms = get_all_active_travel_modes()

    if not active_tms:
        st.info("No customers currently have Travel Mode active.")
        return

    _tm_df = pd.DataFrame(active_tms)
    _show = [
        c for c in [
            "customer_id", "destination",
            "start_date", "end_date", "created_at"
        ] if c in _tm_df.columns
    ]
    st.dataframe(
        _tm_df[_show].astype(str),
        use_container_width=True,
        hide_index=True,
    )


# ══════════════════════════════════════════════════════════════
# MODIFIED ADMIN SECTION — Transaction Requests
# Now shows ALL requests (pending / approved / rejected /
# cancelled) with filters, KPIs, search, and full audit trail.
# ══════════════════════════════════════════════════════════════
def admin_section_txn_requests():
    st.markdown(
        '<div class="fs-page-title">📨 Transaction Requests</div>'
        '<div class="fs-page-sub">'
        'Every customer-raised dispute / refund / chargeback gets a '
        'unique Request ID. Approved/rejected decisions are retained '
        'here for the full audit trail.</div>',
        unsafe_allow_html=True
    )

    # ── Fetch ALL transaction requests (not just pending) ───────
    try:
        all_requests = list_all_transaction_requests()
    except Exception:
        all_requests = []

    if not all_requests:
        st.info("No transaction requests have been submitted yet.")
        return

    # ── Summary KPIs ─────────────────────────────────────────────
    total_req   = len(all_requests)
    pending_n   = sum(1 for r in all_requests if r.get("status") == "PENDING")
    approved_n  = sum(1 for r in all_requests if r.get("status") == "APPROVED")
    rejected_n  = sum(1 for r in all_requests if r.get("status") == "REJECTED")
    cancelled_n = sum(1 for r in all_requests if r.get("status") == "CANCELLED")

    st.markdown(
        f'<div class="kpi-row">'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Total Requests</div>'
        f'<div class="kpi-value">{total_req}</div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Pending</div>'
        f'<div class="kpi-value" style="color:#a1610c;">{pending_n}</div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Approved</div>'
        f'<div class="kpi-value" style="color:#067f57;">{approved_n}</div>'
        f'</div>'
        f'<div class="kpi-card danger">'
        f'<div class="kpi-label">Rejected</div>'
        f'<div class="kpi-value" style="color:#c01f14;">{rejected_n}</div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # ── Filter row ──────────────────────────────────────────────
    col_f1, col_f2 = st.columns([1, 2])
    with col_f1:
        status_filter = st.selectbox(
            "Filter by status",
            ["PENDING", "APPROVED", "REJECTED", "CANCELLED", "All"],
            key="admin_txreq_status_filter",
        )
    with col_f2:
        search_q = st.text_input(
            "Search (customer ID / request ID / subject)",
            key="admin_txreq_search",
        )

    filtered = all_requests
    if status_filter != "All":
        filtered = [r for r in filtered if r.get("status") == status_filter]

    if search_q.strip():
        needle = search_q.strip().lower()
        filtered = [
            r for r in filtered
            if (needle in str(r.get("customer_id", "")).lower()
                or needle in str(r.get("request_id", "")).lower()
                or needle in str(r.get("subject", "")).lower())
        ]

    if not filtered:
        st.info("No transaction requests match your filter.")
        return

    # ── Render each request ─────────────────────────────────────
    for req in filtered:
        req_id   = req["request_id"]
        status   = req.get("status", "PENDING")
        decided_at = req.get("decided_at")
        decided_by = req.get("decided_by")
        decision_note = req.get("decision_note")

        status_icon = {
            "PENDING":   "⏳",
            "APPROVED":  "✅",
            "REJECTED":  "❌",
            "CANCELLED": "⚪",
        }.get(status, "•")

        with st.expander(
            f"{status_icon} **{req_id}** — {req['request_type']} "
            f"— Customer {req['customer_id']} — **{status}**",
            expanded=(status == "PENDING"),
        ):
            st.markdown(
                f"<div class='fs-kv'>"
                f"<span class='fs-kv-key'>Request ID</span>"
                f"<span class='fs-kv-val'>{req['request_id']}</span></div>"
                f"<div class='fs-kv'>"
                f"<span class='fs-kv-key'>Customer</span>"
                f"<span class='fs-kv-val'>{req['customer_id']}</span></div>"
                f"<div class='fs-kv'>"
                f"<span class='fs-kv-key'>Type</span>"
                f"<span class='fs-kv-val'>{req['request_type']}</span></div>"
                f"<div class='fs-kv'>"
                f"<span class='fs-kv-key'>Transaction</span>"
                f"<span class='fs-kv-val'>{req.get('transaction_id') or '—'}</span></div>"
                f"<div class='fs-kv'>"
                f"<span class='fs-kv-key'>Subject</span>"
                f"<span class='fs-kv-val'>{req.get('subject') or '—'}</span></div>"
                f"<div class='fs-kv'>"
                f"<span class='fs-kv-key'>Amount</span>"
                f"<span class='fs-kv-val'>₹{float(req.get('reference_amount') or 0):,.2f}</span></div>"
                f"<div class='fs-kv'>"
                f"<span class='fs-kv-key'>Description</span>"
                f"<span class='fs-kv-val'>{req.get('description') or '—'}</span></div>"
                f"<div class='fs-kv'>"
                f"<span class='fs-kv-key'>Status</span>"
                f"<span class='fs-kv-val'>{status}</span></div>"
                f"<div class='fs-kv'>"
                f"<span class='fs-kv-key'>Created</span>"
                f"<span class='fs-kv-val'>{req.get('created_at')}</span></div>"
                + (
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Decided At</span>"
                    f"<span class='fs-kv-val'>{decided_at}</span></div>"
                    if decided_at else ""
                )
                + (
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Decided By</span>"
                    f"<span class='fs-kv-val'>{decided_by}</span></div>"
                    if decided_by else ""
                ),
                unsafe_allow_html=True,
            )

            if decision_note:
                st.warning(f"Admin note: {decision_note}")

            # ── Event history ───────────────────────────────────
            events = get_transaction_request_events(req_id)
            if events:
                with st.expander("📜 Event History", expanded=False):
                    st.dataframe(
                        pd.DataFrame(events).astype(str),
                        use_container_width=True,
                        hide_index=True,
                    )

            # ── Action buttons only for PENDING ─────────────────
            if status == "PENDING":
                _tx_note = st.text_input(
                    "Admin note (optional)",
                    key=f"txreq_note_{req_id}",
                )
                _tc1, _tc2 = st.columns(2)
                with _tc1:
                    if st.button(
                        "✅ Approve",
                        key=f"txreq_approve_{req_id}",
                        type="primary",
                        use_container_width=True,
                    ):
                        ok, msg = approve_transaction_request(
                            req_id,
                            st.session_state.user_id,
                            _tx_note or "Approved.",
                        )
                        if ok:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)
                with _tc2:
                    if st.button(
                        "❌ Reject",
                        key=f"txreq_reject_{req_id}",
                        use_container_width=True,
                    ):
                        if not _tx_note.strip():
                            st.error("Rejection reason required.")
                        else:
                            ok, msg = reject_transaction_request(
                                req_id,
                                st.session_state.user_id,
                                _tx_note,
                            )
                            if ok:
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)
            else:
                st.markdown(
                    f'<div class="card" style="background:#f9fafb;'
                    f'text-align:center;padding:20px;">'
                    f'<div style="font-size:11px;color:#8b93a6;">'
                    f'Already processed — no further action needed.'
                    f'</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )


# ══════════════════════════════════════════════════════════════
# MODIFIED ADMIN SECTION — Nominee Approvals
# Now shows ALL requests (pending / approved / rejected /
# cancelled) with filters, KPIs, search, and full audit trail.
# ══════════════════════════════════════════════════════════════
def admin_section_nominee_appr():
    st.markdown(
        '<div class="fs-page-title">👥 Nominee Approval Requests</div>'
        '<div class="fs-page-sub">'
        'Review, approve, or reject pending nominee changes. '
        f'Authority must total 100% with max {MAX_NOMINEES} nominees. '
        'Approved nominees receive fraud alerts immediately — no KYC '
        'step required. Approved/rejected decisions are retained '
        'here for the full audit trail.</div>',
        unsafe_allow_html=True
    )

    # ── Fetch ALL nominee requests (not just pending) ────────────
    try:
        all_requests = get_all_nominee_requests()
    except Exception:
        all_requests = []

    if not all_requests:
        st.info("No nominee requests have been submitted yet.")
        return

    # ── Summary KPIs ─────────────────────────────────────────────
    total_req  = len(all_requests)
    pending_n  = sum(1 for r in all_requests if r.get("status") == "PENDING")
    approved_n = sum(1 for r in all_requests if r.get("status") == "APPROVED")
    rejected_n = sum(1 for r in all_requests if r.get("status") == "REJECTED")
    cancelled_n = sum(1 for r in all_requests if r.get("status") == "CANCELLED")

    st.markdown(
        f'<div class="kpi-row">'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Total Requests</div>'
        f'<div class="kpi-value">{total_req}</div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Pending</div>'
        f'<div class="kpi-value" style="color:#a1610c;">{pending_n}</div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Approved</div>'
        f'<div class="kpi-value" style="color:#067f57;">{approved_n}</div>'
        f'</div>'
        f'<div class="kpi-card danger">'
        f'<div class="kpi-label">Rejected</div>'
        f'<div class="kpi-value" style="color:#c01f14;">{rejected_n}</div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # ── Filter row ──────────────────────────────────────────────
    col_f1, col_f2 = st.columns([1, 2])
    with col_f1:
        status_filter = st.selectbox(
            "Filter by status",
            ["PENDING", "APPROVED", "REJECTED", "CANCELLED", "All"],
            key="admin_nominee_status_filter",
        )
    with col_f2:
        search_q = st.text_input(
            "Search (customer ID / nominee name / email)",
            key="admin_nominee_search",
        )

    filtered = all_requests
    if status_filter != "All":
        filtered = [r for r in filtered if r.get("status") == status_filter]

    if search_q.strip():
        needle = search_q.strip().lower()
        filtered = [
            r for r in filtered
            if (needle in str(r.get("customer_id", "")).lower()
                or needle in str(r.get("nominee_name", "")).lower()
                or needle in str(r.get("nominee_email", "")).lower())
        ]

    if not filtered:
        st.info("No nominee requests match your filter.")
        return

    # ── Render each request ─────────────────────────────────────
    for req in filtered:
        req_id       = req["id"]
        customer_id_req = req["customer_id"]
        action       = req["request_type"]
        nname        = req["nominee_name"]
        nemail       = req["nominee_email"]
        nrel         = req["relationship"]
        created      = req["created_at"]
        reason       = req.get("reason", "") or ""
        status       = req.get("status", "PENDING")
        decided_at   = req.get("decided_at")
        decided_by   = req.get("decided_by")
        decision_note = req.get("decision_note")
        share        = req.get("percentage_share")

        if action == "ADD":
            action_label = "➕ Add"
            action_color = "#067f57"
        elif action == "UPDATE":
            action_label = "✏️ Update"
            action_color = "#a1610c"
        else:
            action_label = "🗑️ Delete"
            action_color = "#c01f14"

        status_icon = {
            "PENDING":   "⏳",
            "APPROVED":  "✅",
            "REJECTED":  "❌",
            "CANCELLED": "⚪",
        }.get(status, "•")

        with st.expander(
            f"{status_icon} **#{req_id}** — {action_label} — "
            f"Customer **{customer_id_req}** — {nname} — **{status}**",
            expanded=(status == "PENDING"),
        ):
            colA, colB = st.columns([1.2, 1])

            with colA:
                share_line = (
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Authority Share</span>"
                    f"<span class='fs-kv-val'>{share}%</span></div>"
                    if share else ""
                )
                st.markdown(
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Request ID</span>"
                    f"<span class='fs-kv-val'>#{req_id}</span></div>"
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Customer</span>"
                    f"<span class='fs-kv-val'>{customer_id_req}</span></div>"
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Type</span>"
                    f"<span class='fs-kv-val' style='color:{action_color};font-weight:700;'>"
                    f"{action_label}</span></div>"
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Nominee</span>"
                    f"<span class='fs-kv-val'>{nname}</span></div>"
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Email</span>"
                    f"<span class='fs-kv-val'>{nemail}</span></div>"
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Relationship</span>"
                    f"<span class='fs-kv-val'>{nrel or '—'}</span></div>"
                    + share_line +
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Status</span>"
                    f"<span class='fs-kv-val'>{status}</span></div>"
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Submitted</span>"
                    f"<span class='fs-kv-val'>{created}</span></div>"
                    + (
                        f"<div class='fs-kv'>"
                        f"<span class='fs-kv-key'>Decided At</span>"
                        f"<span class='fs-kv-val'>{decided_at}</span></div>"
                        if decided_at else ""
                    )
                    + (
                        f"<div class='fs-kv'>"
                        f"<span class='fs-kv-key'>Decided By</span>"
                        f"<span class='fs-kv-val'>{decided_by}</span></div>"
                        if decided_by else ""
                    ),
                    unsafe_allow_html=True,
                )
                if reason:
                    st.info(f"Customer reason: {reason}")
                if decision_note:
                    st.warning(f"Admin note: {decision_note}")

            with colB:
                if status == "PENDING":
                    admin_note = st.text_area(
                        "Admin note (optional)",
                        key=f"nominee_admin_note_{req_id}",
                    )

                    ac1, ac2 = st.columns(2)
                    with ac1:
                        if st.button(
                            "✅ Approve",
                            key=f"nominee_approve_{req_id}",
                            type="primary",
                            use_container_width=True,
                        ):
                            ok, msg = approve_nominee_request(
                                req_id,
                                st.session_state.user_id,
                                admin_note,
                            )
                            if ok:
                                try:
                                    user = get_user_by_id(
                                        req.get("user_id", "")
                                    )
                                    if user:
                                        send_nominee_approval_email(
                                            customer_email=user["email"],
                                            customer_name=user.get(
                                                "customer_name", "Customer"
                                            ),
                                            nominee_name=nname,
                                            nominee_email=nemail,
                                            relationship=nrel,
                                            action_type=action,
                                        )
                                except Exception:
                                    pass
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)

                    with ac2:
                        if st.button(
                            "❌ Reject",
                            key=f"nominee_reject_{req_id}",
                            use_container_width=True,
                        ):
                            ok, msg = reject_nominee_request(
                                req_id,
                                st.session_state.user_id,
                                admin_note,
                            )
                            if ok:
                                try:
                                    user = get_user_by_id(
                                        req.get("user_id", "")
                                    )
                                    if user:
                                        send_nominee_rejection_email(
                                            customer_email=user["email"],
                                            customer_name=user.get(
                                                "customer_name", "Customer"
                                            ),
                                            nominee_name=nname,
                                            nominee_email=nemail,
                                            relationship=nrel,
                                            action_type=action,
                                            reason=admin_note or "Not specified",
                                        )
                                except Exception:
                                    pass
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)
                else:
                    # Historical (already decided) request — read-only
                    st.markdown(
                        f'<div class="card" style="background:#f9fafb;'
                        f'text-align:center;padding:24px;">'
                        f'<div style="font-size:36px;">'
                        f'{"✅" if status == "APPROVED" else "❌" if status == "REJECTED" else "⚪"}'
                        f'</div>'
                        f'<div style="font-size:14px;font-weight:800;'
                        f'color:{"#067f57" if status == "APPROVED" else "#c01f14" if status == "REJECTED" else "#676c7a"};'
                        f'margin-top:8px;">'
                        f'{status}</div>'
                        f'<div style="font-size:11px;color:#8b93a6;'
                        f'margin-top:4px;">'
                        f'Already processed — no further action needed.'
                        f'</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )


# ══════════════════════════════════════════════════════════════
# MODIFIED ADMIN SECTION — Credit Limit Requests
# Now shows ALL requests (pending / approved / rejected /
# cancelled) with filters, KPIs, search, and full audit trail.
# ══════════════════════════════════════════════════════════════
def admin_section_credit_limit():
    st.markdown(
        '<div class="fs-page-title">💠 Credit Limit Requests</div>'
        '<div class="fs-page-sub">'
        'Review, approve, or reject credit limit requests. '
        'Approved/rejected decisions are stored here for the full '
        'audit trail.</div>',
        unsafe_allow_html=True
    )

    # ── Fetch ALL credit limit requests (not just pending) ──────
    try:
        all_requests = get_all_requests()
    except Exception:
        all_requests = []

    if not all_requests:
        st.info("No credit limit requests have been submitted yet.")
        return

    # ── Summary KPIs ─────────────────────────────────────────────
    total_req   = len(all_requests)
    pending_n   = sum(1 for r in all_requests if r.get("status") == "PENDING")
    approved_n  = sum(1 for r in all_requests if r.get("status") == "APPROVED")
    rejected_n  = sum(1 for r in all_requests if r.get("status") == "REJECTED")
    cancelled_n = sum(1 for r in all_requests if r.get("status") == "CANCELLED")

    st.markdown(
        f'<div class="kpi-row">'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Total Requests</div>'
        f'<div class="kpi-value">{total_req}</div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Pending</div>'
        f'<div class="kpi-value" style="color:#a1610c;">{pending_n}</div>'
        f'</div>'
        f'<div class="kpi-card">'
        f'<div class="kpi-label">Approved</div>'
        f'<div class="kpi-value" style="color:#067f57;">{approved_n}</div>'
        f'</div>'
        f'<div class="kpi-card danger">'
        f'<div class="kpi-label">Rejected</div>'
        f'<div class="kpi-value" style="color:#c01f14;">{rejected_n}</div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # ── Filter row ──────────────────────────────────────────────
    col_f1, col_f2 = st.columns([1, 2])
    with col_f1:
        status_filter = st.selectbox(
            "Filter by status",
            ["PENDING", "APPROVED", "REJECTED", "CANCELLED", "All"],
            key="admin_cl_status_filter",
        )
    with col_f2:
        search_q = st.text_input(
            "Search (customer ID)",
            key="admin_cl_search",
        )

    filtered = all_requests
    if status_filter != "All":
        filtered = [r for r in filtered if r.get("status") == status_filter]

    if search_q.strip():
        needle = search_q.strip().lower()
        filtered = [
            r for r in filtered
            if needle in str(r.get("customer_id", "")).lower()
        ]

    if not filtered:
        st.info("No credit limit requests match your filter.")
        return

    # ── Render each request ─────────────────────────────────────
    for req in filtered:
        req_id   = req["id"]
        customer_id = req["customer_id"]
        req_type = req["request_type"]
        cur_lim  = float(req["current_limit"])
        req_lim  = float(req["requested_limit"])
        created  = str(req.get("created_at", ""))
        status   = req.get("status", "PENDING")
        decided_at = req.get("decided_at")
        decided_by = req.get("decided_by")
        decision_note = req.get("decision_note")
        reason   = req.get("reason")

        status_icon = {
            "PENDING":   "⏳",
            "APPROVED":  "✅",
            "REJECTED":  "❌",
            "CANCELLED": "⚪",
        }.get(status, "•")

        with st.expander(
            f"{status_icon} **#{req_id}** — {req_type} — "
            f"Customer **{customer_id}** — "
            f"₹{cur_lim:,.0f} → ₹{req_lim:,.0f} — **{status}**",
            expanded=(status == "PENDING"),
        ):
            _c1, _c2 = st.columns([1.2, 1])
            with _c1:
                st.markdown(
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Customer</span>"
                    f"<span class='fs-kv-val'>{customer_id}</span></div>"
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Type</span>"
                    f"<span class='fs-kv-val'>{req_type}</span></div>"
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Current Limit</span>"
                    f"<span class='fs-kv-val'>₹{cur_lim:,.2f}</span></div>"
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Requested Limit</span>"
                    f"<span class='fs-kv-val'>₹{req_lim:,.2f}</span></div>"
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Delta</span>"
                    f"<span class='fs-kv-val'>₹{req_lim - cur_lim:,.2f}</span></div>"
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Status</span>"
                    f"<span class='fs-kv-val'>{status}</span></div>"
                    f"<div class='fs-kv'>"
                    f"<span class='fs-kv-key'>Created</span>"
                    f"<span class='fs-kv-val'>{created}</span></div>"
                    + (
                        f"<div class='fs-kv'>"
                        f"<span class='fs-kv-key'>Decided At</span>"
                        f"<span class='fs-kv-val'>{decided_at}</span></div>"
                        if decided_at else ""
                    )
                    + (
                        f"<div class='fs-kv'>"
                        f"<span class='fs-kv-key'>Decided By</span>"
                        f"<span class='fs-kv-val'>{decided_by}</span></div>"
                        if decided_by else ""
                    ),
                    unsafe_allow_html=True,
                )
                if reason:
                    st.info(f"Customer reason: {reason}")
                if decision_note:
                    st.warning(f"Admin note: {decision_note}")

            with _c2:
                if status == "PENDING":
                    _note = st.text_area(
                        "Admin note",
                        key=f"cl_admin_note_{req_id}",
                    )
                    _clc1, _clc2 = st.columns(2)
                    with _clc1:
                        if st.button(
                            "✅ Approve",
                            key=f"cl_approve_{req_id}",
                            type="primary",
                            use_container_width=True,
                        ):
                            ok, msg = approve_request(
                                req_id,
                                st.session_state.user_id,
                                _note,
                            )
                            if ok:
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)
                    with _clc2:
                        if st.button(
                            "❌ Reject",
                            key=f"cl_reject_{req_id}",
                            use_container_width=True,
                        ):
                            if not _note.strip():
                                st.error("Rejection reason required.")
                            else:
                                ok, msg = reject_request(
                                    req_id,
                                    st.session_state.user_id,
                                    _note,
                                )
                                if ok:
                                    st.success(msg)
                                    st.rerun()
                                else:
                                    st.error(msg)
                else:
                    st.markdown(
                        f'<div class="card" style="background:#f9fafb;'
                        f'text-align:center;padding:24px;">'
                        f'<div style="font-size:36px;">'
                        f'{"✅" if status == "APPROVED" else "❌" if status == "REJECTED" else "⚪"}'
                        f'</div>'
                        f'<div style="font-size:14px;font-weight:800;'
                        f'color:{"#067f57" if status == "APPROVED" else "#c01f14" if status == "REJECTED" else "#676c7a"};'
                        f'margin-top:8px;">'
                        f'{status}</div>'
                        f'<div style="font-size:11px;color:#8b93a6;'
                        f'margin-top:4px;">'
                        f'Already processed — no further action needed.'
                        f'</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )


def admin_section_recent_txns():
    st.markdown(
        '<div class="fs-page-title">📜 Recent Transactions</div>'
        '<div class="fs-page-sub">'
        'Live processing stream across the entire system</div>',
        unsafe_allow_html=True
    )

    recent = get_recent_transactions(100)
    if not recent.empty:
        cols = [
            "transaction_id", "customer_id", "amount", "location",
            "rule_score", "ml_probability", "combined_score",
            "final_status", "alert_sent",
        ]
        available = [c for c in cols if c in recent.columns]
        st.dataframe(
            recent[available].astype(str),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No transactions recorded yet.")


def admin_section_users():
    st.markdown(
        '<div class="fs-page-title">👤 User Management</div>'
        '<div class="fs-page-sub">'
        'Activate, disable, unlock, and manage roles for all users</div>',
        unsafe_allow_html=True
    )

    users = get_all_users()
    if not users:
        st.info("No users yet.")
        return

    users_df = pd.DataFrame(users)

    display_cols = [
        c for c in [
            "user_id", "customer_id", "customer_name", "email",
            "role", "is_active", "must_change_password",
            "failed_attempts", "locked_until", "last_login",
            "pending_activation",
        ] if c in users_df.columns
    ]

    st.dataframe(
        users_df[display_cols].astype(str),
        use_container_width=True,
    )

    col_a, col_b = st.columns(2)
    with col_a:
        target = st.selectbox(
            "Select user",
            list(users_df["user_id"].astype(str)),
            key="admin_target",
        )
        action = st.selectbox(
            "Action",
            [
                "Enable account",
                "Disable account",
                "Unlock account",
                "Make admin",
                "Make customer",
            ],
            key="admin_action",
        )
        if st.button("Apply Action", key="admin_apply",
                     type="primary"):
            target_row = users_df[
                users_df["user_id"].astype(str) == str(target)
            ]
            target_cid = (
                str(target_row.iloc[0]["customer_id"])
                if not target_row.empty else ""
            )
            is_primary = is_primary_admin_customer(target_cid)

            if action == "Disable account":
                if is_primary:
                    st.error(
                        f"🚫 Cannot disable the primary admin "
                        f"({ADMIN_CUSTOMER_ID})."
                    )
                else:
                    set_user_active(target, False)
                    st.success(f"{target} disabled.")
            elif action == "Make customer":
                if is_primary:
                    st.error(
                        f"🚫 Cannot demote the primary admin "
                        f"({ADMIN_CUSTOMER_ID})."
                    )
                else:
                    set_user_role(target, "customer")
                    st.success(f"{target} is now customer.")
            elif action == "Enable account":
                set_user_active(target, True)
                st.success(f"{target} enabled.")
            elif action == "Unlock account":
                unlock_user(target)
                st.success(f"{target} unlocked.")
            elif action == "Make admin":
                set_user_role(target, "admin")
                st.success(f"{target} is now admin.")
            st.rerun()

    with col_b:
        st.caption(
            f"💡 The primary admin is **{ADMIN_CUSTOMER_ID}** and "
            f"cannot be disabled or demoted."
        )


def render_admin_panel_view():
    render_admin_sidebar()
    section = st.session_state.get("admin_section", "overview")

    if section == "overview":
        admin_section_overview()
    elif section == "help":
        admin_section_help()
    elif section == "customers":
        admin_section_customers()
    elif section == "add_customer":
        admin_section_add_customer()
    elif section == "travel":
        admin_section_travel()
    elif section == "txn_requests":
        admin_section_txn_requests()
    elif section == "nominee_appr":
        admin_section_nominee_appr()
    elif section == "credit_limit":
        admin_section_credit_limit()
    elif section == "recent_txns":
        admin_section_recent_txns()
    elif section == "users":
        admin_section_users()
    else:
        admin_section_overview()


# ============================================================
# KYC TOKEN CAPTURE (from URL query params)
# ============================================================

try:
    _qp = st.query_params
    _kyc_token_from_url = _qp.get("kyc_token") or _qp.get("token")
    if _kyc_token_from_url and isinstance(_kyc_token_from_url, list):
        _kyc_token_from_url = _kyc_token_from_url[0]
    if _kyc_token_from_url:
        st.session_state.kyc_token = str(_kyc_token_from_url)
except Exception:
    pass


# ============================================================
# ROUTER
# ============================================================

render_top_nav()

if (
    st.session_state.get("kyc_token")
    and not st.session_state.logged_in
):
    render_kyc_form_page()

elif st.session_state.logged_in:

    if st.session_state.must_change_password:
        render_force_change_password()

    elif st.session_state.view_mode == "admin_panel":
        if st.session_state.user_role == "admin":
            render_admin_panel_view()
        else:
            st.error("🚫 Admin access required.")
            if st.button("Back to Dashboard", key="kick_back"):
                st.session_state.view_mode = "public"
                st.rerun()

    else:
        render_customer_dashboard()

elif st.session_state.get("otp_stage") == "signup_verify":
    render_signup_otp_page()

elif st.session_state.get("otp_stage") == "login_verify":
    render_login_otp_page()

elif st.session_state.view_mode == "login":
    render_login_page()

elif st.session_state.view_mode == "signup":
    render_signup_page()

elif st.session_state.view_mode == "forgot":
    render_forgot_password_page()

elif st.session_state.view_mode == "admin_login":
    render_admin_login_page()

else:
    render_public_dashboard()