import csv
from pathlib import Path

here = Path(__file__).resolve().parent
with (here.parent / "examples/mediafactory/data/kids.csv").open(newline="") as source:
    rows = list(csv.DictReader(source))
assert len(rows) == len({r["id"] for r in rows}) == 200
for row in rows:
    gift = row["wishlist"].strip()
    assert gift
    row.update(
        wish=f"My winter wish list: {gift}.",
        greeting=f"Happy holidays, {row['name']}! May your winter be full of surprises and new discoveries.",
        prompt=f"Watercolor storybook illustration of a winter gift display. Featured gifts: {gift}. "
               "Show the gifts clearly in the foreground, unwrapped, beside a red ribbon. "
               "Snowy window, warm golden lights, no people, no lettering or logos.",
    )
with (here / "orders.csv").open("w", newline="") as output:
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
