"""Write the three synthetic extracts of the account attrition demo.

Every customer, account, transaction, person and number here is made up, drawn
with a fixed seed so the files are the same on every run. The files are
committed, and this script is how they were made; run it only to change them,
then rebuild the demo with the finance pack active::

    python -m delivery.demo --write --dir tests/fixtures/account_attrition

    python tests/fixtures/account_attrition/make_extracts.py
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "extracts"

FIRST = ["Alex", "Jordan", "Priya", "Sam", "Morgan", "Taylor", "Casey", "Riley", "Devi", "Noor"]
LAST = ["Avery", "Chen", "Okafor", "Reyes", "Natarajan", "Lindqvist", "Park", "Hassan", "Moreau"]
SEGMENTS = ["Mass market", "Affluent", "Small business", "Student"]
REGIONS = ["North", "South", "East", "West", "Central"]
PRODUCTS = ["Everyday checking", "Savings plus", "Rewards card", "Auto loan", "Money market"]
CHANNELS = ["Branch", "Mobile", "Online", "Contact center", "ATM"]
MERCHANTS = ["Harbor Grocery", "Northwind Fuel", "Juniper Pharmacy", "Granite Hardware", ""]
DESCRIPTIONS = [
    "Point of sale purchase",
    "Recurring payment",
    "Transfer between own accounts",
    "Cash withdrawal",
    "Payroll deposit",
    "Fee reversal",
]
CLOSE_REASONS = ["Moved to competitor", "Fees", "Account inactive", "Consolidated", ""]


def _name(rng: random.Random) -> str:
    return f"{rng.choice(FIRST)} {rng.choice(LAST)}"


def _write(name: str, rows: list[dict]) -> None:
    OUT.mkdir(exist_ok=True)
    with (OUT / name).open("w", encoding="utf-8", newline="\n") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    rng = random.Random(20270101)

    customers = []
    for number in range(1, 41):
        joined = date(2018, 1, 8) + timedelta(days=rng.randint(0, 2500))
        customers.append(
            {
                "customer_id": f"CU-{10000 + number}",
                "customer_name": _name(rng),
                "email": f"customer{number}@example.com",
                "phone": f"555-02{number:02d}",
                "date_of_birth": (date(1950, 1, 1) + timedelta(days=rng.randint(0, 20000)))
                .isoformat(),
                "segment": rng.choice(SEGMENTS),
                "region": rng.choice(REGIONS),
                "annual_income": str(rng.choice([28000, 41000, 56000, 72000, 95000, 140000])),
                "credit_score": str(rng.randint(540, 820)),
                "customer_since": joined.isoformat(),
            }
        )
    _write("customers.csv", customers)

    accounts = []
    for number in range(1, 81):
        customer = rng.choice(customers)
        product = rng.choice(PRODUCTS)
        opened = date.fromisoformat(customer["customer_since"]) + timedelta(
            days=rng.randint(0, 900)
        )
        closed = opened + timedelta(days=rng.randint(90, 1500)) if rng.random() < 0.35 else None
        is_card = product == "Rewards card"
        accounts.append(
            {
                "account_id": f"AC-{20000 + number}",
                "customer_id": customer["customer_id"],
                "product": product,
                "account_number": f"{rng.randint(10000000, 99999999)}",
                "card_number": f"4{rng.randint(10**14, 10**15 - 1)}" if is_card else "",
                "opened_on": opened.isoformat(),
                "closed_on": closed.isoformat() if closed else "",
                "status": "Closed" if closed else "Open",
                "close_reason": rng.choice(CLOSE_REASONS[:4]) if closed else "",
                "opening_channel": rng.choice(CHANNELS),
                "balance": f"{rng.uniform(-500, 25000):.2f}",
                "credit_limit": str(rng.choice([2000, 5000, 10000, 15000])) if is_card else "",
            }
        )
    _write("accounts.csv", accounts)

    transactions = []
    for number in range(1, 401):
        account = rng.choice(accounts)
        opened = date.fromisoformat(account["opened_on"])
        transactions.append(
            {
                "transaction_id": f"TX-{number:06d}",
                "account_id": account["account_id"],
                "posted_on": (opened + timedelta(days=rng.randint(0, 700))).isoformat(),
                "amount": f"{rng.uniform(-1200, 3000):.2f}",
                "channel": rng.choice(CHANNELS),
                "merchant_name": rng.choice(MERCHANTS),
                "transaction_description": rng.choice(DESCRIPTIONS),
            }
        )
    _write("transactions.csv", transactions)
    print(
        f"Wrote {len(customers)} customers, {len(accounts)} accounts, "
        f"{len(transactions)} transactions."
    )


if __name__ == "__main__":
    main()
