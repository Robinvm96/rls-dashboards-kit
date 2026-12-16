"""Generate made-up sample data: revenue by month, store, customer and product group.

Everything is fictional. Fixed seed, so every run produces the same numbers.

    python3 data/sample_data.py  ->  data/raw_data.csv, data/entities.csv
"""
import csv
import random
from pathlib import Path

HERE = Path(__file__).parent
random.seed(42)

REGIONS = {"Region 1": "Region 1", "Region 2": "Region 2", "Region 3": "Region 3", "Region 4": "Region 4"}
STORES = {  # store_id -> (region, name)
    "S01": ("Region 1", "Harbor Store"), "S02": ("Region 1", "Dike Store"), "S03": ("Region 1", "Moor Store"),
    "S04": ("Region 2", "Alpine Store"), "S05": ("Region 2", "Lake Store"),
    "S06": ("Region 3", "River Store"), "S07": ("Region 3", "Heath Store"),
    "S08": ("Region 4", "Valley Store"), "S09": ("Region 4", "Bridge Store"), "S10": ("Region 4", "Forest Store"),
}
GROUPS = {"Tools": 42, "Garden": 28, "Paint": 19, "Lumber": 55}
MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]
CUSTOMERS = {f"C{i:03d}": random.choice(list(STORES)) for i in range(1, 31)}
CUSTOMERS["C017"] = "S06"  # a Region 3 customer that one test person may see in addition


def main():
    rows = []
    for i, month in enumerate(MONTHS):
        season = 1 + 0.25 * (1 if 3 <= i <= 7 else -0.4)
        for customer, store in CUSTOMERS.items():
            for group, price in GROUPS.items():
                if random.random() < 0.35:
                    continue
                qty = random.randint(3, 60)
                revenue = round(qty * price * season * random.uniform(0.8, 1.25), 2)
                margin = round(revenue * random.uniform(0.18, 0.38), 2)
                rows.append([month, STORES[store][0], store, customer, group, qty, revenue, margin])
    with open(HERE / "raw_data.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["month", "region", "store", "customer", "product_group", "quantity", "revenue", "margin"])
        w.writerows(rows)
    with open(HERE / "entities.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["entity_type", "entity_id", "name", "belongs_to"])
        for rid, name in REGIONS.items():
            w.writerow(["region", rid, name, ""])
        for sid, (rid, name) in STORES.items():
            w.writerow(["store", sid, name, rid])
        for cid, sid in CUSTOMERS.items():
            w.writerow(["customer", cid, f"Customer {cid}", sid])
    print(f"{len(rows)} rows -> data/raw_data.csv")


if __name__ == "__main__":
    main()
