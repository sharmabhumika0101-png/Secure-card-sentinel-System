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