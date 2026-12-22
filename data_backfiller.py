# ============================================================
# BACKFILL MERCHANT / IP / GPS COLUMNS INTO EXISTING CSV
# ============================================================

import random
import pandas as pd

from config import CSV_FILE


# ------------------------------------------------------------
# Merchant catalogue (category → merchants)
# ------------------------------------------------------------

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


# ------------------------------------------------------------
# Location → (lat, lon) mapping for Indian & global cities
# ------------------------------------------------------------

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


# ------------------------------------------------------------
# Random IP helpers
# ------------------------------------------------------------

def _random_public_ip():
    return (
        f"{random.randint(1, 223)}."
        f"{random.randint(0, 255)}."
        f"{random.randint(0, 255)}."
        f"{random.randint(1, 254)}"
    )


def _random_vpn_ip():
    # private / CGNAT ranges → flagged as VPN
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


# ------------------------------------------------------------
# Pick a realistic merchant for a customer
# ------------------------------------------------------------

def _pick_merchant(customer_id, is_fraud, spend_amount):
    """
    A customer gets a stable 'favourite' merchant set so the ML
    model learns genuine preference patterns.
    """
    random.seed(f"merchant-{customer_id}")

    # each customer has 2-4 favourite categories
    favourites = random.sample(
        list(MERCHANTS.keys()),
        k=random.randint(2, 4)
    )

    if is_fraud:
        # fraud pulls in high-risk categories or unusual merchants
        risky = ["Gambling", "Crypto", "Jewelry", "Electronics"]
        category = random.choice(risky)
    else:
        # small chance of branching out
        category = (
            random.choice(favourites)
            if random.random() < 0.9
            else random.choice(list(MERCHANTS.keys()))
        )

    merchant = random.choice(MERCHANTS[category])
    return merchant, category


# ------------------------------------------------------------
# GPS generation
# ------------------------------------------------------------

def _gps_for_location(location, is_fraud, usual_location):
    """
    Normal → near the transaction city.
    Fraud  → far from usual location.
    """
    if is_fraud and usual_location in CITY_COORDS:
        # jump far away — pick a random different continent
        base = random.choice(
            [c for c in CITY_COORDS if c != usual_location]
        )
    elif location in CITY_COORDS:
        base = location
    else:
        base = usual_location if usual_location in CITY_COORDS else "Mumbai"

    lat, lon = CITY_COORDS.get(base, (19.0760, 72.8777))

    # add small jitter so coordinates aren't identical
    jitter = 0.05 if not is_fraud else 0.5
    lat += random.uniform(-jitter, jitter)
    lon += random.uniform(-jitter, jitter)

    return round(lat, 6), round(lon, 6)


# ------------------------------------------------------------
# Main backfill routine
# ------------------------------------------------------------

def backfill_csv():
    df = pd.read_csv(CSV_FILE)

    # Check what's missing
    required = [
        "merchant_name",
        "merchant_category",
        "ip_address",
        "latitude",
        "longitude",
        "usual_latitude",
        "usual_longitude",
    ]

    missing = [c for c in required if c not in df.columns]

    if not missing:
        print("✅ All columns already present — nothing to do.")
        return

    print(f"➕ Adding missing columns: {missing}")

    # --------------------------------------------------------
    # Per-customer usual GPS (based on their usual_location)
    # --------------------------------------------------------

    usual_map = {}

    for cid, group in df.groupby("customer_id"):
        usual_loc = str(group["usual_location"].iloc[0]).strip()
        coords = CITY_COORDS.get(usual_loc, (19.0760, 72.8777))
        usual_map[str(cid)] = coords

    # --------------------------------------------------------
    # Row-by-row generation
    # --------------------------------------------------------

    merchant_names = []
    merchant_cats = []
    ip_list = []
    lat_list = []
    lon_list = []
    usual_lat_list = []
    usual_lon_list = []

    for _, row in df.iterrows():

        cid = str(row["customer_id"]).strip()
        is_fraud = int(row.get("is_fraud", 0))
        amount = float(row.get("amount", 0))
        location = str(row.get("location", "Mumbai")).strip()
        usual_loc = str(row.get("usual_location", "Mumbai")).strip()

        # Merchant
        if pd.isna(row.get("merchant_name", None)):
            m_name, m_cat = _pick_merchant(cid, is_fraud, amount)
        else:
            m_name, m_cat = row["merchant_name"], row["merchant_category"]

        merchant_names.append(m_name)
        merchant_cats.append(m_cat)

        # IP
        if pd.isna(row.get("ip_address", None)):
            if is_fraud and random.random() < 0.5:
                ip = _random_vpn_ip()
            elif is_fraud and random.random() < 0.3:
                ip = _random_datacenter_ip()
            else:
                ip = _random_public_ip()
        else:
            ip = row["ip_address"]

        ip_list.append(ip)

        # GPS
        if pd.isna(row.get("latitude", None)):
            lat, lon = _gps_for_location(location, is_fraud, usual_loc)
        else:
            lat, lon = row["latitude"], row["longitude"]

        lat_list.append(lat)
        lon_list.append(lon)

        u_lat, u_lon = usual_map[cid]
        usual_lat_list.append(u_lat)
        usual_lon_list.append(u_lon)

    # --------------------------------------------------------
    # Assign columns
    # --------------------------------------------------------

    df["merchant_name"] = merchant_names
    df["merchant_category"] = merchant_cats
    df["ip_address"] = ip_list
    df["latitude"] = lat_list
    df["longitude"] = lon_list
    df["usual_latitude"] = usual_lat_list
    df["usual_longitude"] = usual_lon_list

    df.to_csv(CSV_FILE, index=False)

    print(f"✅ Backfilled {len(df)} rows.")
    print(f"   Saved to: {CSV_FILE}")


if __name__ == "__main__":
    backfill_csv()