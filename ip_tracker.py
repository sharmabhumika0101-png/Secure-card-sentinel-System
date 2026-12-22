# ============================================================
# IP ADDRESS FRAUD DETECTION
# ============================================================

import ipaddress
from datetime import timedelta

from config import (
    IP_MISMATCH_SCORE,
    VPN_DETECTED_SCORE,
    DATACENTER_IP_SCORE,
    NEW_IP_SCORE,
    MULTIPLE_IPS_SCORE,
    BLACKLISTED_IP_SCORE,
    IP_VELOCITY_WINDOW_MINUTES,
    IP_VELOCITY_MAX_UNIQUE,
)


# ============================================================
# SAFE DB WRAPPERS
# ============================================================

def _safe_get_customer_ips(customer_id):
    try:
        from database import get_customer_ips
        return get_customer_ips(customer_id)
    except Exception:
        return set()


def _safe_is_ip_blacklisted(ip_str):
    try:
        from database import is_ip_blacklisted
        return is_ip_blacklisted(ip_str)
    except Exception:
        return False


def _safe_save_customer_ip(customer_id, ip_address, transaction_time):
    try:
        from database import save_customer_ip
        save_customer_ip(customer_id, ip_address, transaction_time)
    except Exception:
        pass


def _safe_get_recent_customer_ips(customer_id, since):
    try:
        from database import get_recent_customer_ips
        return get_recent_customer_ips(customer_id, since)
    except Exception:
        return []


# ============================================================
# IP CLASSIFIERS
# ============================================================

KNOWN_VPN_RANGES = [
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "100.64.0.0/10",
]

DATACENTER_PREFIXES = [
    "13.", "20.", "40.", "52.",
    "34.", "35.", "104.",
    "18.", "54.", "3.",
]


def _is_private_ip(ip_str):
    try:
        return ipaddress.ip_address(ip_str).is_private
    except ValueError:
        return False


def _is_vpn_like(ip_str):
    if not ip_str:
        return False

    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return False

    for cidr in KNOWN_VPN_RANGES:
        try:
            if ip in ipaddress.ip_network(cidr):
                return True
        except ValueError:
            continue

    return False


def _is_datacenter(ip_str):
    if not ip_str:
        return False
    return any(ip_str.startswith(p) for p in DATACENTER_PREFIXES)


def _extract_ip(transaction):
    if not transaction:
        return ""

    for key in ("ip_address", "ip", "client_ip", "source_ip"):
        val = transaction.get(key)

        if val is None:
            continue

        val = str(val).strip()

        if val and val.lower() not in ("nan", "none", "null", ""):
            return val

    return ""


# ============================================================
# MAIN SCORING FUNCTION
# ============================================================

def calculate_ip_score(transaction, customer_id):
    """
    Compute IP-based fraud score (0-100).
    """

    ip_str = _extract_ip(transaction)

    # --------------------------------------------------------
    # NO IP → NEUTRAL
    # --------------------------------------------------------

    if not ip_str:
        return {
            "ip_score": 0,
            "ip_reasons": [],
            "ip_address": "",
            "vpn_detected": False,
            "datacenter": False,
            "new_ip": False
        }

    reasons = []
    score = 0

    # --------------------------------------------------------
    # 1. BLACKLISTED IP
    # --------------------------------------------------------

    if _safe_is_ip_blacklisted(ip_str):
        score += BLACKLISTED_IP_SCORE
        reasons.append(f"IP is blacklisted: {ip_str}")

    # --------------------------------------------------------
    # 2. VPN / PRIVATE RANGE
    # --------------------------------------------------------

    vpn = _is_vpn_like(ip_str)

    if vpn:
        score += VPN_DETECTED_SCORE
        reasons.append(f"VPN / private-range IP detected: {ip_str}")

    # --------------------------------------------------------
    # 3. DATACENTER
    # --------------------------------------------------------

    dc = _is_datacenter(ip_str)

    if dc:
        score += DATACENTER_IP_SCORE
        reasons.append(f"Datacenter / hosting IP detected: {ip_str}")

    # --------------------------------------------------------
    # 4. NEW IP
    # --------------------------------------------------------

    known_ips = _safe_get_customer_ips(customer_id)
    new_ip = ip_str not in known_ips

    if new_ip and not vpn and not dc:
        score += NEW_IP_SCORE
        reasons.append("First time this customer used this IP")

    # --------------------------------------------------------
    # 5. MULTIPLE UNIQUE IPs IN WINDOW
    # --------------------------------------------------------

    txn_time = transaction.get("transaction_time")

    if txn_time is not None:
        try:
            recent = _safe_get_recent_customer_ips(
                customer_id,
                since=txn_time - timedelta(
                    minutes=IP_VELOCITY_WINDOW_MINUTES
                )
            )

            unique_ips = set(recent)
            unique_ips.add(ip_str)

            if len(unique_ips) > IP_VELOCITY_MAX_UNIQUE:
                score += MULTIPLE_IPS_SCORE
                reasons.append(
                    f"Multiple unique IPs ({len(unique_ips)}) "
                    f"in {IP_VELOCITY_WINDOW_MINUTES} min"
                )
        except Exception:
            pass

    score = min(score, 100)

    return {
        "ip_score": score,
        "ip_reasons": reasons,
        "ip_address": ip_str,
        "vpn_detected": bool(vpn),
        "datacenter": bool(dc),
        "new_ip": new_ip
    }


# ============================================================
# RECORD IP FOR BASELINE
# ============================================================

def record_ip(transaction, customer_id):
    """
    Persist the IP for future baseline comparisons.
    """
    ip_str = _extract_ip(transaction)

    if not ip_str:
        return

    _safe_save_customer_ip(
        customer_id=customer_id,
        ip_address=ip_str,
        transaction_time=str(transaction.get("transaction_time", ""))
    )