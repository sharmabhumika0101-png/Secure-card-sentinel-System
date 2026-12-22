# ============================================================
# AUTOMATIC TRANSACTION GENERATOR
# CUSTOMER-SPECIFIC GMAIL ALERT SUPPORT
# + MERCHANT / IP / GPS SUPPORT
# ============================================================

import random
import uuid

import numpy as np
import pandas as pd

from config import (
    GENERATOR_FRAUD_RATE,
    GENERATOR_AMOUNT_STD_RATIO
)


# ============================================================
# MERCHANT CATALOGUE
# ============================================================

MERCHANTS = {
    "Grocery":         ["BigBasket", "DMart", "Reliance Fresh", "More"],
    "Restaurant":      ["Zomato", "Swiggy", "Dominos", "KFC"],
    "Fuel":            ["HP Petrol", "Indian Oil", "Shell", "Bharat Petroleum"],
    "Electronics":     ["Croma", "Vijay Sales", "Amazon", "Flipkart"],
    "Online Shopping": ["Amazon", "Flipkart", "Myntra", "Ajio"],
    "Travel":          ["MakeMyTrip", "IRCTC", "Uber", "Ola"],
    "Pharmacy":        ["Apollo", "MedPlus", "1mg", "Wellness Forever"],
    "Entertainment":   ["BookMyShow", "Netflix", "PVR", "Disney+ Hotstar"],
    "Jewelry":         ["Tanishq", "Kalyan Jewellers", "Malabar Gold"],
    "Gambling":        ["BetFair", "Dream11", "Mpl"],
    "Crypto":          ["WazirX", "CoinDCX", "CoinSwitch"],
}


# ============================================================
# CITY → GPS COORDINATES
# ============================================================

CITY_COORDS = {
    "Mumbai":       (19.0760, 72.8777),
    "Delhi":        (28.6139, 77.2090),
    "Pune":         (18.5204, 73.8567),
    "Bangalore":    (12.9716, 77.5946),
    "Chennai":      (13.0827, 80.2707),
    "Hyderabad":    (17.3850, 78.4867),
    "Kolkata":      (22.5726, 88.3639),
    "Ahmedabad":    (23.0225, 72.5714),
    "New York":     (40.7128, -74.0060),
    "London":       (51.5074, -0.1278),
    "Dubai":        (25.2048, 55.2708),
    "Singapore":    (1.3521, 103.8198),
    "Tokyo":        (35.6762, 139.6503),
    "Sydney":       (-33.8688, 151.2093),
}

DEFAULT_LAT = 19.0760
DEFAULT_LON = 72.8777


# ============================================================
# HELPERS — IP
# ============================================================

def _random_public_ip():
    return (
        f"{random.randint(1, 223)}."
        f"{random.randint(0, 255)}."
        f"{random.randint(0, 255)}."
        f"{random.randint(1, 254)}"
    )


def _random_vpn_ip():
    return (
        f"{random.choice([10, 172, 100])}."
        f"{random.randint(0, 255)}."
        f"{random.randint(0, 255)}."
        f"{random.randint(1, 254)}"
    )


def _random_datacenter_ip():
    return (
        f"{random.choice([13, 20, 34, 52, 104])}."
        f"{random.randint(0, 255)}."
        f"{random.randint(0, 255)}."
        f"{random.randint(1, 254)}"
    )


# ============================================================
# HELPERS — GPS
# ============================================================

def _jitter(lat, lon, km=5):
    """
    Add small random offset (~`km` km) to coordinates.
    """
    d = km * 0.009  # approx deg per km
    return (
        round(lat + random.uniform(-d, d), 6),
        round(lon + random.uniform(-d, d), 6)
    )


def _gps_for_city(city, jitter_km=5):
    base = CITY_COORDS.get(str(city).strip(), (DEFAULT_LAT, DEFAULT_LON))
    return _jitter(base[0], base[1], jitter_km)


# ============================================================
# HELPERS — MERCHANT
# ============================================================

def _pick_merchant(profile, generate_fraud):
    """
    Normal → pick from customer's usual merchants (if known).
    Fraud  → pick from high-risk category.
    """

    if generate_fraud:
        risky = ["Gambling", "Crypto", "Jewelry", "Electronics"]
        category = random.choice(risky)
        return random.choice(MERCHANTS[category]), category

    usual = profile.get("usual_merchants") or []

    if usual and random.random() < 0.85:
        return random.choice(usual), "Known"

    category = random.choice(list(MERCHANTS.keys()))
    return random.choice(MERCHANTS[category]), category


# ============================================================
# GENERATE TRANSACTION
# ============================================================

def generate_transaction(df, profiles):
    """
    Generate a new transaction for a random customer.
    Includes customer-specific email + merchant + IP + GPS.
    """

    # ========================================================
    # VALIDATE PROFILES
    # ========================================================

    if not profiles:
        raise ValueError("No customer profiles available.")

    # ========================================================
    # CHECK REQUIRED COLUMNS
    # ========================================================

    required_columns = [
        "customer_id",
        "name",
        "card_last4",
        "phone",
        "email",
        "transaction_time"
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            "Missing required columns in CSV: "
            + ", ".join(missing_columns)
        )

    # ========================================================
    # SELECT CUSTOMER
    # ========================================================

    customer_id = str(random.choice(list(profiles.keys())))
    profile = profiles[customer_id]

    customer_rows = df[
        df["customer_id"].astype(str).str.strip()
        == customer_id.strip()
    ]

    if customer_rows.empty:
        raise ValueError(
            f"Customer {customer_id} not found in dataset."
        )

    customer = customer_rows.iloc[0]

    # ========================================================
    # CUSTOMER EMAIL
    # ========================================================

    customer_email = str(customer["email"]).strip()

    if not customer_email or customer_email.lower() == "nan":
        raise ValueError(
            f"No email address found for customer {customer_id}."
        )

    # ========================================================
    # DECIDE NORMAL OR FRAUD
    # ========================================================

    generate_fraud = random.random() < GENERATOR_FRAUD_RATE

    # ========================================================
    # NORMAL TRANSACTION
    # ========================================================

    if not generate_fraud:

        avg_amount = float(profile["avg_amount"])
        std_amount = float(profile.get("std_amount", 0) or 0)

        if std_amount <= 0:
            std_amount = avg_amount * GENERATOR_AMOUNT_STD_RATIO

        amount = max(1, np.random.normal(avg_amount, std_amount))

        max_amount = float(profile["max_amount"])
        amount = min(amount, max_amount * 1.10)

        location = str(profile["profile_location"])

        start_hour = int(profile["usual_start_hour"])
        end_hour = int(profile["usual_end_hour"])

        if start_hour <= end_hour:
            hour = random.randint(start_hour, end_hour)
        else:
            possible_hours = (
                list(range(start_hour, 24))
                + list(range(0, end_hour + 1))
            )
            hour = random.choice(possible_hours)

        # Normal GPS → near usual location
        usual_lat = profile.get("usual_latitude")
        usual_lon = profile.get("usual_longitude")

        if usual_lat is None or usual_lon is None:
            usual_lat, usual_lon = _gps_for_city(location)

        latitude, longitude = _jitter(
            float(usual_lat), float(usual_lon), km=5
        )

        # Normal IP → public
        ip_address = _random_public_ip()
        vpn_detected = 0
        datacenter = 0

    # ========================================================
    # FRAUD TRANSACTION
    # ========================================================

    else:

        max_amount = float(profile["max_amount"])
        avg_amount = float(profile["avg_amount"])

        amount = max(
            max_amount * random.uniform(1.5, 3.5),
            avg_amount * 2.5
        )

        fraud_locations = ["New York", "London", "Dubai", "Singapore"]
        normal_location = str(profile["profile_location"])

        possible_fraud_locations = [
            loc for loc in fraud_locations if loc != normal_location
        ]

        location = (
            random.choice(possible_fraud_locations)
            if possible_fraud_locations
            else random.choice(fraud_locations)
        )

        start_hour = int(profile["usual_start_hour"])
        end_hour = int(profile["usual_end_hour"])

        if start_hour <= end_hour:
            normal_hours = set(range(start_hour, end_hour + 1))
        else:
            normal_hours = set(
                list(range(start_hour, 24))
                + list(range(0, end_hour + 1))
            )

        unusual_hours = [h for h in range(24) if h not in normal_hours]
        hour = (
            random.choice(unusual_hours)
            if unusual_hours
            else random.choice(list(range(0, 6)))
        )

        # Fraud GPS → far away from usual
        latitude, longitude = _gps_for_city(location, jitter_km=20)

        # Fraud IP → VPN or datacenter
        roll = random.random()
        if roll < 0.5:
            ip_address = _random_vpn_ip()
            vpn_detected = 1
            datacenter = 0
        elif roll < 0.8:
            ip_address = _random_datacenter_ip()
            vpn_detected = 0
            datacenter = 1
        else:
            ip_address = _random_public_ip()
            vpn_detected = 0
            datacenter = 0

    # ========================================================
    # MERCHANT
    # ========================================================

    merchant_name, merchant_category = _pick_merchant(
        profile, generate_fraud
    )

    # ========================================================
    # DATE / TIME
    # ========================================================

    latest_date = pd.to_datetime(
        df["transaction_time"], errors="coerce"
    ).max()

    if pd.isna(latest_date):
        latest_date = pd.Timestamp.now()

    generated_date = latest_date + pd.Timedelta(
        minutes=random.randint(1, 120)
    )

    generated_date = generated_date.replace(
        hour=hour,
        minute=random.randint(0, 59),
        second=0,
        microsecond=0
    )

    # ========================================================
    # TRANSACTION ID
    # ========================================================

    transaction_id = (
        "TX"
        + generated_date.strftime("%Y%m%d%H%M")
        + uuid.uuid4().hex[:8].upper()
    )

    # ========================================================
    # BUILD TRANSACTION
    # ========================================================

    transaction = {
        # Transaction info
        "transaction_id": transaction_id,
        "transaction_type": "AUTO_GENERATED",
        "transaction_time": generated_date,

        # Customer info
        "customer_id": customer_id,
        "name": str(customer["name"]),
        "card_last4": str(customer["card_last4"]),
        "phone": str(customer["phone"]),
        "email": customer_email,
        "usual_location": str(profile["profile_location"]),

        # Transaction details
        "amount": round(float(amount), 2),
        "location": str(location),

        # Merchant
        "merchant_name": merchant_name,
        "merchant_category": merchant_category,

        # IP
        "ip_address": ip_address,
        "vpn_detected": vpn_detected,
        "datacenter": datacenter,

        # GPS
        "latitude": latitude,
        "longitude": longitude,

        # Unknown at generation time
        "is_fraud": 0
    }

    return transaction