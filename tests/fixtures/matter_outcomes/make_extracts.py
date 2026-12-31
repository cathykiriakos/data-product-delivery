"""Write the three synthetic extracts of the matter outcomes demo.

Every client, matter, person, number and sentence here is made up, drawn with a
fixed seed so the files are the same on every run. The files are committed, and
this script is how they were made; run it only to change them, then run
``DELIVERY_DOMAIN_PACK=legal python -m delivery.demo --write --dir tests/fixtures/matter_outcomes``.

    python tests/fixtures/matter_outcomes/make_extracts.py
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "extracts"

PRACTICE_AREAS = ["Commercial litigation", "Employment", "Real estate", "Corporate", "Regulatory"]
MATTER_TYPES = {
    "Commercial litigation": ["Contract dispute", "Partnership dispute", "Trade secret"],
    "Employment": ["Wrongful termination", "Wage and hour", "Discrimination claim"],
    "Real estate": ["Lease dispute", "Zoning appeal", "Title claim"],
    "Corporate": ["Asset purchase", "Shareholder agreement", "Reorganization"],
    "Regulatory": ["Agency inquiry", "Licensing", "Compliance review"],
}
OUTCOMES = ["Settled", "Judgment for client", "Judgment against client", "Dismissed", "Closed"]
COURTS = ["N.D. Example", "State Superior Court", "Arbitration", ""]
FIRST = ["Alex", "Jordan", "Priya", "Sam", "Morgan", "Taylor", "Casey", "Riley", "Devi", "Noor"]
LAST = ["Avery", "Chen", "Okafor", "Reyes", "Natarajan", "Lindqvist", "Park", "Hassan", "Moreau"]
COMPANIES = ["Harbor", "Northwind", "Juniper", "Granite", "Larkspur", "Tidewater", "Meridian"]
SUFFIX = ["LLC", "Inc.", "Partners", "Holdings", "Group"]
INDUSTRIES = ["Manufacturing", "Software", "Health services", "Retail", "Logistics", "Energy"]
NARRATIVES = [
    "Reviewed discovery responses and drafted follow-up requests.",
    "Call with client regarding settlement posture.",
    "Research on limitation period for the counterclaim.",
    "Prepared witness outline for deposition.",
    "Revised draft agreement and circulated to opposing counsel.",
    "Conference with co-counsel on motion strategy.",
]
WORK_PRODUCT = [
    "Strategy: press for early mediation; exposure likely exceeds reserve.",
    "Weakness in client's record retention; advise on remediation before production.",
    "Consider dispositive motion on the second count.",
    "",
    "",
]
DESCRIPTIONS = [
    "Dispute over delivery terms under a 2022 supply agreement.",
    "Claim by a former employee alleging retaliation after a complaint.",
    "Appeal of a zoning board decision on a mixed-use development.",
    "Purchase of substantially all assets of a regional distributor.",
    "Response to a state agency inquiry into marketing practices.",
]


def _name(rng: random.Random) -> str:
    return f"{rng.choice(FIRST)} {rng.choice(LAST)}"


def _company(rng: random.Random) -> str:
    return f"{rng.choice(COMPANIES)} {rng.choice(SUFFIX)}"


def _write(name: str, rows: list[dict]) -> None:
    OUT.mkdir(exist_ok=True)
    with (OUT / name).open("w", encoding="utf-8", newline="\n") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    rng = random.Random(20261231)

    clients = []
    for number in range(1, 31):
        client_id = f"C-{1000 + number}"
        clients.append(
            {
                "client_id": client_id,
                "client_name": _company(rng),
                "industry": rng.choice(INDUSTRIES),
                "country": rng.choice(["US", "US", "US", "CA", "GB"]),
                "contact_name": _name(rng),
                "contact_email": f"contact{number}@example.com",
                "contact_phone": f"555-01{number:02d}",
                "tax_id": f"{rng.randint(10, 99)}-{rng.randint(1000000, 9999999)}",
                "engagement_letter_on": (date(2021, 1, 15) + timedelta(days=rng.randint(0, 1400)))
                .isoformat(),
                "conflicts_check_on": (date(2021, 1, 10) + timedelta(days=rng.randint(0, 1400)))
                .isoformat(),
            }
        )
    _write("client_intake.csv", clients)

    attorneys = [_name(rng) for _ in range(8)]
    timekeepers = [(f"TK-{n:03d}", _name(rng)) for n in range(1, 13)]
    matters = []
    for number in range(1, 61):
        practice = rng.choice(PRACTICE_AREAS)
        opened = date(2022, 1, 3) + timedelta(days=rng.randint(0, 1300))
        closed = opened + timedelta(days=rng.randint(45, 700)) if rng.random() < 0.7 else None
        matters.append(
            {
                "matter_id": f"M-{opened.year}-{number:04d}",
                "client_id": rng.choice(clients)["client_id"],
                "practice_area": practice,
                "matter_type": rng.choice(MATTER_TYPES[practice]),
                "opened_on": opened.isoformat(),
                "closed_on": closed.isoformat() if closed else "",
                "status": "Closed" if closed else "Open",
                "outcome": rng.choice(OUTCOMES) if closed else "",
                "court": rng.choice(COURTS) if practice != "Corporate" else "",
                "docket_number": f"{opened.year}-CV-{rng.randint(1000, 9999)}"
                if practice in ("Commercial litigation", "Employment")
                else "",
                "responsible_attorney": rng.choice(attorneys),
                "opposing_party": _company(rng) if practice != "Corporate" else "",
                "matter_description": rng.choice(DESCRIPTIONS),
            }
        )
    _write("matters.csv", matters)

    entries = []
    for number in range(1, 301):
        matter = rng.choice(matters)
        opened = date.fromisoformat(matter["opened_on"])
        timekeeper_id, timekeeper_name = rng.choice(timekeepers)
        entries.append(
            {
                "entry_id": f"T-{number:05d}",
                "matter_id": matter["matter_id"],
                "timekeeper_id": timekeeper_id,
                "timekeeper_name": timekeeper_name,
                "work_date": (opened + timedelta(days=rng.randint(0, 400))).isoformat(),
                "hours": f"{rng.choice([0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 6.0]):.1f}",
                "billing_rate": str(rng.choice([350, 425, 495, 575, 650, 725])),
                "narrative": rng.choice(NARRATIVES),
                "work_product_notes": rng.choice(WORK_PRODUCT),
            }
        )
    _write("time_entries.csv", entries)
    print(f"Wrote {len(clients)} clients, {len(matters)} matters, {len(entries)} time entries.")


if __name__ == "__main__":
    main()
