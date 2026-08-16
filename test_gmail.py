from gmail_alert import send_fraud_alert


transaction = {

    "transaction_id": "TEST-GMAIL-001",

    "customer_id": "C0001",

    "name": "Test Customer",

    "card_last4": "4821",

    "phone": "+918108061693",

    "usual_location": "Delhi",

    "transaction_time": "2026-08-15 15:30:00",

    "amount": 25000.00,

    "location": "Bangalore",

    "transaction_type": "TEST",

}


success, message = send_fraud_alert(
    transaction,
    85.50
)


print("=" * 50)
print("GMAIL ALERT TEST")
print("=" * 50)

print(
    "Success:",
    success
)

print(
    "Message:",
    message
)

print("=" * 50)