from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = BASE_DIR / "data" / "customer_spending.csv"

df = pd.read_csv(CSV_PATH)

print(f"Loaded {len(df)} transactions")