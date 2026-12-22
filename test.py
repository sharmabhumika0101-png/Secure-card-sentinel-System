# test_new_features.py
from customer_profile import load_transactions, get_all_customer_profiles
from transaction_generator import generate_transaction
from fraud_rules import analyze_transaction
from config import CSV_FILE

df = load_transactions(CSV_FILE)
profiles = get_all_customer_profiles(df)

txn = generate_transaction(df, profiles)
print("Merchant:", txn["merchant_name"], "|", txn["merchant_category"])
print("IP:", txn["ip_address"], "VPN:", txn["vpn_detected"])
print("GPS:", txn["latitude"], txn["longitude"])

profile = profiles[txn["customer_id"]]
res = analyze_transaction(txn, profile, df)

print("\nScores →")
print("Merchant:", res["merchant_score"])
print("IP      :", res["ip_score"])
print("GPS     :", res["gps_score"])
print("Rule    :", res["rule_score"])