import csv
import os

from card_generator import generate_demo_card
from transaction_generator import generate_transaction


OUTPUT_DIR = "data"
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "transactions.csv")

NUM_CARDS = 100
TRANSACTIONS_PER_CARD = 100


def generate_dataset():

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    rows = []
    transaction_number = 1

    for card_number in range(1, NUM_CARDS + 1):

        card = generate_demo_card(
            f"CC{card_number:04d}"
        )

        for _ in range(TRANSACTIONS_PER_CARD):

            # 50% normal, 50% suspicious for our initial demo dataset
            suspicious = transaction_number % 2 == 0

            transaction = generate_transaction(
                card=card,
                transaction_id=f"TX{transaction_number:06d}",
                suspicious=suspicious
            )

            rows.append(transaction)

            transaction_number += 1

    fieldnames = [
        "transaction_id",
        "card_id",
        "amount",
        "location",
        "device",
        "transaction_time",
        "merchant_category",
        "transactions_last_hour",
        "international_transaction",
        "is_fraud"
    ]

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(rows)

    print("\nDataset generated successfully!")
    print(f"Cards: {NUM_CARDS}")
    print(f"Transactions: {len(rows)}")
    print(f"File: {OUTPUT_FILE}")


if __name__ == "__main__":
    generate_dataset()