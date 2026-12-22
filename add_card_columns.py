# add_card_columns.py
import pandas as pd

CARD_MAP = {
    "C001": ("4821 9034 1122 3927", "12/28", "418", "VISA"),
    "C002": ("5412 7765 3390 8841", "08/27", "672", "MASTERCARD"),
    "C003": ("6079 8811 2233 5512", "05/29", "293", "RUPAY"),
    "C004": ("4111 9080 4567 2233", "11/26", "847", "VISA"),
    "C005": ("5412 3399 8877 7766", "03/30", "159", "MASTERCARD"),
    "C006": ("4821 5566 7788 1144", "07/28", "582", "VISA"),
    "C007": ("6079 2244 6688 3355", "02/27", "731", "RUPAY"),
    "C008": ("5412 9988 3322 5566", "09/29", "464", "MASTERCARD"),
    "C009": ("4111 3344 5566 8899", "06/30", "920", "VISA"),
    "C010": ("6079 4455 6677 8822", "04/28", "305", "RUPAY"),
    "C011": ("5412 1122 3344 5588", "10/27", "618", "MASTERCARD"),
    "C012": ("4821 6655 4433 2200", "01/29", "792", "VISA"),
    "C013": ("6079 7799 1133 4466", "08/30", "245", "RUPAY"),
    "C014": ("5412 8833 4477 9911", "12/27", "563", "MASTERCARD"),
    "C015": ("4111 2299 6633 8877", "03/28", "874", "VISA"),
}

CSV_PATH = "data/customer_spending.csv"

df = pd.read_csv(CSV_PATH)

df["card_number"] = df["customer_id"].map(
    lambda c: CARD_MAP.get(str(c).strip(), ("", "", "", ""))[0]
)
df["card_expiry"] = df["customer_id"].map(
    lambda c: CARD_MAP.get(str(c).strip(), ("", "", "", ""))[1]
)
df["card_cvv"] = df["customer_id"].map(
    lambda c: CARD_MAP.get(str(c).strip(), ("", "", "", ""))[2]
)
df["card_type"] = df["customer_id"].map(
    lambda c: CARD_MAP.get(str(c).strip(), ("", "", "", ""))[3]
)

# Reorder so the new columns sit next to card_last4
cols = list(df.columns)
if "card_last4" in cols:
    idx = cols.index("card_last4") + 1
    for c in ["card_type", "card_expiry", "card_cvv", "card_number"]:
        cols.remove(c)
        cols.insert(idx, c)
        idx += 1
df = df[cols]

df.to_csv(CSV_PATH, index=False)
print(f"✅ Updated {CSV_PATH}")
print(f"   Rows: {len(df)}")
print(f"   Columns: {list(df.columns)}")