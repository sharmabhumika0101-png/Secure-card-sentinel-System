# ============================================================
# FRAUD DETECTION CONFIGURATION
# ============================================================

# ------------------------------------------------------------
# DATA
# ------------------------------------------------------------

CSV_FILE = "data/customer_spending.csv"

DATABASE_FILE = "fraud_detection.db"

MODEL_FILE = "models/fraud_random_forest.pkl"


# ------------------------------------------------------------
# COMBINED RISK SCORE
# ------------------------------------------------------------

# Rule engine contribution
RULE_WEIGHT = 0.50

# Random Forest contribution
ML_WEIGHT = 0.50


# Final decision thresholds

LEGITIMATE_THRESHOLD = 30

REVIEW_THRESHOLD = 70

# > REVIEW_THRESHOLD = FRAUD


# A rule-based verdict override fires only when the rule engine
# produces a strong enough signal on its own. Below this value,
# the decision is made by the combined (rule + ML) score.

STRONG_RULE_OVERRIDE_THRESHOLD = 30


# ------------------------------------------------------------
# AMOUNT PARAMETERS
# ------------------------------------------------------------

# Current amount / customer historical average

AMOUNT_RATIO_NORMAL = 1.50

AMOUNT_RATIO_SUSPICIOUS = 2.00

AMOUNT_RATIO_HIGH = 3.00


# Current amount / customer's historical maximum

MAX_AMOUNT_RATIO_NORMAL = 1.00

MAX_AMOUNT_RATIO_SUSPICIOUS = 1.25

MAX_AMOUNT_RATIO_HIGH = 2.00


# Amount above historical maximum

HIGH_AMOUNT_MULTIPLIER = 1.00

VERY_HIGH_AMOUNT_MULTIPLIER = 2.00


# ------------------------------------------------------------
# LOCATION
# ------------------------------------------------------------

LOCATION_MISMATCH_SCORE = 30


# ------------------------------------------------------------
# TIME
# ------------------------------------------------------------

UNUSUAL_HOUR_SCORE = 20


# ------------------------------------------------------------
# VELOCITY
# ------------------------------------------------------------

# Number of previous transactions inside the velocity window

VELOCITY_WINDOW_MINUTES = 30

VELOCITY_WARNING_COUNT = 2

VELOCITY_HIGH_COUNT = 4

VELOCITY_WARNING_SCORE = 15

VELOCITY_HIGH_SCORE = 25


# ------------------------------------------------------------
# AMOUNT SCORE
# ------------------------------------------------------------

AMOUNT_NORMAL_SCORE = 0

AMOUNT_SUSPICIOUS_SCORE = 15

AMOUNT_HIGH_SCORE = 30

AMOUNT_VERY_HIGH_SCORE = 45


# ------------------------------------------------------------
# MODEL
# ------------------------------------------------------------

RANDOM_STATE = 42

N_ESTIMATORS = 300

MIN_SAMPLES_LEAF = 2


# ------------------------------------------------------------
# TRANSACTION GENERATOR
# ------------------------------------------------------------

# Probability of deliberately generating an anomalous transaction.

GENERATOR_FRAUD_RATE = 0.10

# Normal transaction amount variation.

GENERATOR_AMOUNT_STD_RATIO = 0.35


# ------------------------------------------------------------
# TWILIO
# ------------------------------------------------------------

# Put your Twilio credentials in environment variables.

TWILIO_ACCOUNT_SID_ENV = "TWILIO_ACCOUNT_SID"

TWILIO_AUTH_TOKEN_ENV = "TWILIO_AUTH_TOKEN"

TWILIO_FROM_NUMBER_ENV = "TWILIO_FROM_NUMBER"

TWILIO_TO_NUMBER_ENV = "TWILIO_TO_NUMBER"


# ============================================================
# MERCHANT-BASED FRAUD DETECTION
# ============================================================

# ------------------------------------------------------------
# MERCHANT CATEGORY RISK RULES
# ------------------------------------------------------------
# Each category has:
#   risk_level    → LOW / MEDIUM / HIGH
#   risk_score    → points added if transaction hits this category
#   reason        → WHY this category is risky (for fraud)
#   safe_reason   → WHY it is considered safe (in normal context)
# ------------------------------------------------------------

MERCHANT_CATEGORY_RULES = {

    # ------------------- LOW RISK -------------------

    "Grocery": {
        "risk_level": "LOW",
        "risk_score": 0,
        "reason": "Routine everyday purchase",
        "safe_reason": (
            "Groceries are low-value, high-frequency, "
            "and rarely targeted by fraudsters."
        )
    },

    "Restaurant": {
        "risk_level": "LOW",
        "risk_score": 0,
        "reason": "Everyday dining purchase",
        "safe_reason": (
            "Restaurant spending is consistent with normal "
            "customer lifestyle and typically low value."
        )
    },

    "Fuel": {
        "risk_level": "LOW",
        "risk_score": 0,
        "reason": "Regular fuel purchase",
        "safe_reason": (
            "Fuel purchases are routine, usually local, "
            "and match the customer's usual travel pattern."
        )
    },

    "Pharmacy": {
        "risk_level": "LOW",
        "risk_score": 0,
        "reason": "Routine medical purchase",
        "safe_reason": (
            "Pharmacy transactions are small, recurring, "
            "and match the customer's normal healthcare spend."
        )
    },

    # ------------------- MEDIUM RISK -------------------

    "Electronics": {
        "risk_level": "MEDIUM",
        "risk_score": 10,
        "reason": (
            "Electronics are high-value, easily resold, "
            "and frequently used in card-testing attacks."
        ),
        "safe_reason": (
            "Electronics purchases are safe when the amount "
            "matches the customer's usual spending at this "
            "merchant and the location is normal."
        )
    },

    "Online Shopping": {
        "risk_level": "MEDIUM",
        "risk_score": 10,
        "reason": (
            "Online purchases carry higher fraud risk because "
            "card-not-present transactions are harder to verify."
        ),
        "safe_reason": (
            "Online shopping is safe when the customer has "
            "used this merchant before and the IP matches "
            "their usual location."
        )
    },

    "Travel": {
        "risk_level": "MEDIUM",
        "risk_score": 10,
        "reason": (
            "Travel transactions often occur in unfamiliar "
            "locations and may indicate a stolen card being "
            "used abroad."
        ),
        "safe_reason": (
            "Travel is safe when the location matches the "
            "customer's booked itinerary or usual travel "
            "pattern."
        )
    },

    "Entertainment": {
        "risk_level": "MEDIUM",
        "risk_score": 10,
        "reason": (
            "Entertainment merchants often process "
            "subscription or micro-payments that can "
            "be abused for card testing."
        ),
        "safe_reason": (
            "Entertainment is safe when amounts are small "
            "and recurring at the same merchant."
        )
    },

    # ------------------- HIGH RISK -------------------

    "Jewelry": {
        "risk_level": "HIGH",
        "risk_score": 25,
        "reason": (
            "Jewelry involves high-value, easily resold items — "
            "a favourite target for card fraud."
        ),
        "safe_reason": (
            "Jewelry is safe only when the amount, location, "
            "and time match the customer's previous behaviour."
        )
    },

    "Gambling": {
        "risk_level": "HIGH",
        "risk_score": 25,
        "reason": (
            "Gambling is commonly used to launder stolen "
            "funds and is banned by many card issuers."
        ),
        "safe_reason": (
            "Gambling is almost never considered safe — "
            "any transaction here is auto-flagged for review."
        )
    },

    "Crypto": {
        "risk_level": "HIGH",
        "risk_score": 25,
        "reason": (
            "Cryptocurrency is irreversible and heavily used "
            "for money laundering and stolen-card cash-outs."
        ),
        "safe_reason": (
            "Crypto is never considered safe without "
            "additional identity verification."
        )
    },

    "Wire Transfer": {
        "risk_level": "HIGH",
        "risk_score": 30,
        "reason": (
            "Wire transfers move funds instantly and are "
            "very hard to reverse once fraud is detected."
        ),
        "safe_reason": (
            "Wire transfers require prior customer "
            "authorisation to be considered safe."
        )
    },

    "Cash Advance": {
        "risk_level": "HIGH",
        "risk_score": 30,
        "reason": (
            "Cash advances are the fastest way to drain a "
            "stolen card — highly preferred by fraudsters."
        ),
        "safe_reason": (
            "Cash advances are only safe when the customer "
            "routinely uses them at the same ATM or branch."
        )
    },

    "Luxury Goods": {
        "risk_level": "HIGH",
        "risk_score": 25,
        "reason": (
            "Luxury goods are high-value, portable, "
            "and resell easily — prime fraud targets."
        ),
        "safe_reason": (
            "Luxury goods are safe when the amount matches "
            "the customer's historical spend at the same "
            "store chain."
        )
    },

    # ------------------- FALLBACK -------------------

    "Other": {
        "risk_level": "LOW",
        "risk_score": 0,
        "reason": "Unclassified merchant category",
        "safe_reason": (
            "Unknown categories are treated as neutral unless "
            "other signals flag them."
        )
    },
}


# ------------------------------------------------------------
# MERCHANT CATEGORY LISTS (derived from the rules above)
# ------------------------------------------------------------

HIGH_RISK_MERCHANTS = [
    c for c, r in MERCHANT_CATEGORY_RULES.items()
    if r["risk_level"] == "HIGH"
]

MEDIUM_RISK_MERCHANTS = [
    c for c, r in MERCHANT_CATEGORY_RULES.items()
    if r["risk_level"] == "MEDIUM"
]

LOW_RISK_MERCHANTS = [
    c for c, r in MERCHANT_CATEGORY_RULES.items()
    if r["risk_level"] == "LOW"
]


# ------------------------------------------------------------
# MERCHANT SCORING PARAMETERS
# ------------------------------------------------------------

# First time at this merchant
NEW_MERCHANT_SCORE = 15

# Merchant category risk-based scores
HIGH_RISK_MERCHANT_SCORE = 25
MEDIUM_RISK_MERCHANT_SCORE = 10

# Blacklisted merchant
BLACKLISTED_MERCHANT_SCORE = 40

# Amount deviation vs. customer's usual spend at this merchant
MERCHANT_AMOUNT_DEVIATION_SUSPICIOUS = 2.0
MERCHANT_AMOUNT_DEVIATION_HIGH = 3.5


# ============================================================
# IP ADDRESS FRAUD DETECTION
# ============================================================

# ------------------------------------------------------------
# IP SCORING PARAMETERS
# ------------------------------------------------------------

# IP location differs from transaction location
IP_MISMATCH_SCORE = 20

# VPN / Proxy / Tor / private range detected
VPN_DETECTED_SCORE = 35

# IP belongs to datacenter / hosting provider
DATACENTER_IP_SCORE = 20

# First time this customer used this IP
NEW_IP_SCORE = 10

# Same customer, multiple unique IPs within short window
MULTIPLE_IPS_SCORE = 30

# Known malicious / blacklisted IP
BLACKLISTED_IP_SCORE = 50


# ------------------------------------------------------------
# IP VELOCITY WINDOW
# ------------------------------------------------------------

IP_VELOCITY_WINDOW_MINUTES = 60

# More than this many unique IPs in the window = suspicious
IP_VELOCITY_MAX_UNIQUE = 3


# ============================================================
# GPS / GEOLOCATION FRAUD DETECTION
# ============================================================

# ------------------------------------------------------------
# GPS SCORING PARAMETERS
# ------------------------------------------------------------

# GPS far from usual location
GPS_LOCATION_MISMATCH_SCORE = 25

# Physically impossible travel speed
GPS_IMPOSSIBLE_TRAVEL_SCORE = 45

# Large distance from previous transaction
GPS_HIGH_DISTANCE_SCORE = 20


# ------------------------------------------------------------
# TRAVEL SPEED LIMIT
# ------------------------------------------------------------

# Maximum realistic travel speed (km/h).
# Anything above this is "impossible travel" (plane speed ≈ 900 km/h).
MAX_TRAVEL_SPEED_KMH = 900


# ------------------------------------------------------------
# DISTANCE THRESHOLDS (km)
# ------------------------------------------------------------

GPS_DISTANCE_SUSPICIOUS_KM = 100

GPS_DISTANCE_HIGH_KM = 500

GPS_DISTANCE_EXTREME_KM = 2000


# ------------------------------------------------------------
# GEOFENCE
# ------------------------------------------------------------

# Transactions within this radius of the usual location are considered normal.
GPS_GEOFENCE_RADIUS_KM = 50