"""Synthetic CPG promotion data. Fixed seed, so it reproduces exactly.

No client data and no public extract is used: every rate below is my assumption, listed in README Limitations.
The shape is what a CPG client would hand over: a sales extract from one team, a cost table and a promotion
calendar from another. The generator also keeps the true no-promotion sales, so the SQL can be marked against it."""
import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
DATA = Path(__file__).parent / "data"
START, WEEKS = date(2026, 1, 5), 48  # Mondays; the last week starts 30 Nov 2026
BRANDS = {"Cereal": ["Corn flakes", "Granola", "Muesli", "Oat rings"],
          "Snacks": ["Potato chips", "Pretzels", "Popcorn", "Trail mix"],
          "Juice": ["Orange", "Apple", "Mango", "Mixed berry"]}
RETAILERS = {"Supermarket": (1.0, 1.0), "Discounter": (0.8, 1.15),  # store size, response to promotions
             "Club store": (0.7, 0.95), "Drugstore": (0.4, 0.8)}
# mechanic: discount the brand pays for, typical extra sales, share of the extra taken from the next two weeks
# (3 for 2 costs the brand 22%, not 33%, because some shoppers buy fewer than three)
MECHANICS = {"10% off": (0.10, 0.60, 0.08), "20% off": (0.20, 1.35, 0.12),
             "3 for 2": (0.22, 1.70, 0.20), "Display only": (0.0, 0.35, 0.05)}
COST_RISE = (date(2026, 7, 6), 1.06)  # supplier cost goes up 6% mid-year


def week(i: int) -> date:
    return START + timedelta(weeks=i)


def generate(seed: int = SEED) -> Path:
    rng = random.Random(seed)
    DATA.mkdir(exist_ok=True)
    skus, costs, base = [], [], {}
    for brand, names in BRANDS.items():
        for name in names:
            sku = f"SKU-{len(skus) + 1:02d}"
            price = round(rng.uniform(2.5, 6), 2)
            cost = round(price * rng.uniform(0.48, 0.58), 2)
            skus.append([sku, brand, name])
            costs += [[sku, START, price, cost], [sku, COST_RISE[0], price, round(cost * COST_RISE[1], 2)]]
            for retailer, (size, _) in RETAILERS.items():
                level, season, phase = rng.uniform(2500, 7000) * size, rng.uniform(0.03, 0.08), rng.uniform(0, 6.28)
                for w in range(WEEKS):
                    base[retailer, sku, w] = level * (1 + season * math.sin(2 * math.pi * w / 52 + phase))

    promos, promo_skus, truth, effect = [], [], [], {}
    cells = [(r, b) for r in RETAILERS for b in BRANDS]
    rng.shuffle(cells)
    plan = [(8 + 9 * k + c % 7 + rng.randint(0, 1), cell) for c, cell in enumerate(cells) for k in range(4)]
    for start, (retailer, brand) in sorted(plan):
        pid = f"P{len(promos) + 1:02d}"
        mechanic = rng.choice(list(MECHANICS))
        discount, uplift, dip = MECHANICS[mechanic]
        weeks = rng.choice([2, 3])
        uplift *= RETAILERS[retailer][1] * rng.lognormvariate(0, 0.45)
        chosen = rng.sample([s for s, b, _ in skus if b == brand], rng.choice([2, 3]))
        fee = round(rng.uniform(1500, 4000) * weeks * (1.3 if mechanic == "Display only" else 1), -2)
        promos.append([pid, retailer, brand, mechanic, week(start), weeks, discount, fee])
        for sku in chosen:
            promo_skus.append([pid, sku])
            for w in range(start, start + weeks):
                effect[retailer, sku, w] = 1 + uplift
            for w in (start + weeks, start + weeks + 1):
                effect[retailer, sku, w] = max(0.2, 1 - uplift * weeks * dip / 2)

    units = {key: round(b * effect.get(key, 1) * rng.gauss(1, 0.05)) for key, b in base.items()}
    for pid, retailer, _, _, start, weeks, discount, fee in promos:
        s0, net = (start - START).days // 7, -fee
        for p, sku in promo_skus:
            if p != pid:
                continue
            price, cost = next((c[2], c[3]) for c in reversed(costs) if c[0] == sku and c[1] <= start)
            for w in range(s0, s0 + weeks + 2):
                key = retailer, sku, w
                net += (units[key] - base[key]) * (price - cost)
                net -= units[key] * price * discount if w < s0 + weeks else 0
        truth.append([pid, round(net, 2)])

    for name, head, rows in [
        ("skus", ["sku_id", "brand", "sku_name"], skus),
        ("sku_costs", ["sku_id", "valid_from", "net_price", "unit_cost"], costs),
        ("promotions", ["promo_id", "retailer", "brand", "mechanic", "start_week", "weeks", "discount_pct", "fixed_fee"], promos),
        ("promo_skus", ["promo_id", "sku_id"], promo_skus),
        ("sales_weekly", ["week_start", "retailer", "sku_id", "units"], [[week(w), r, s, u] for (r, s, w), u in units.items()]),
        ("promo_truth", ["promo_id", "true_net_margin"], truth),
    ]:
        with (DATA / f"{name}.csv").open("w", newline="") as f:
            csv.writer(f).writerows([head, *rows])
    return DATA


if __name__ == "__main__":
    print(f"wrote {generate()}")
