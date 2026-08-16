import random


def generate_cards(number_of_cards=10):
    """
    Generate synthetic demo cards.

    The phone number is the notification destination.
    Use only numbers you own or have permission to test with.
    """

    cards = []

    # Put your own verified/consenting test number here.
    # Do NOT put a real payment-card number here.
    test_phone_number = "+918689905116"

    for i in range(1, number_of_cards + 1):

        card_id = f"CC{i:04d}"

        last4 = str(
            random.randint(0, 9999)
        ).zfill(4)

        cards.append({

            "card_id": card_id,

            "card_last4": last4,

            "phone_number": test_phone_number
        })

    return cards


if __name__ == "__main__":

    cards = generate_cards(10)

    for card in cards:

        print(
            card["card_id"],
            "****" + card["card_last4"],
            card["phone_number"]
        )