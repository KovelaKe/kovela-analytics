"""Stock maths shared by the inventory pages: what will expire unsold, and which transfers
between branches would save it.

The rule behind both: pharmacies sell the oldest batch first. A batch can only be sold after
every batch of the same product (at the same branch) that expires before it.
"""

import pandas as pd

# Every batch on the shelves now, with its expiry date and cost
BATCH_SQL = """
    SELECT ib.branch_source_id                             AS branch_id,
           ib.product_source_id                            AS id,
           p.product_name                                  AS product,
           b.batch_number,
           b.expiry_date,
           ib.quantity_on_hand                             AS qty,
           COALESCE(b.unit_cost, p.current_purchase_price) AS unit_cost
    FROM raw.inventory_balances ib
    JOIN raw.products p ON p.source_id = ib.product_source_id
    JOIN raw.batches  b ON b.source_id = ib.batch_source_id
    WHERE ib.quantity_on_hand > 0
      AND ib.branch_source_id = ANY(:branch_ids)
"""

# Units of each product sold at each branch in the chosen period (divide by days for a daily pace)
PACE_SQL = """
    SELECT i.branch_source_id  AS branch_id,
           i.product_source_id AS id,
           SUM(i.quantity)     AS units
    FROM raw.sale_items i
    JOIN raw.sales s ON s.source_id = i.sale_source_id
    WHERE (s.sale_at AT TIME ZONE 'UTC')::date BETWEEN :start AND :end
      AND s.branch_source_id = ANY(:branch_ids)
    GROUP BY 1, 2
"""


def value_at_risk(lots, per_day):
    """Value that won't sell before it expires, selling the oldest batch first.

    lots: list of [days_to_expiry, units, unit_cost]; per_day: units sold a day.
    """
    sold_by, at_risk = 0.0, 0.0
    for days, units, cost in sorted(lots, key=lambda lot: lot[0]):
        can_sell = max(0.0, per_day * max(days, 0) - sold_by)
        sold = min(units, can_sell)
        sold_by += sold
        at_risk += (units - sold) * cost
    return at_risk


def suggest_transfers(batches, pace, branches, transit_days=2, min_saving=5000):
    """Transfers that would stop stock expiring, by sending it to a branch that sells it faster.

    batches: branch_id, id, product, batch_number, days_left, qty, unit_cost
    pace:    branch_id, id, per_day
    The saving is the *net* saving: the value saved at the sending branch, minus anything the
    receiving branch would now fail to sell in time because of the extra stock.
    Returns one row per suggestion, biggest saving first.
    """
    per_day = {(r.branch_id, r.id): r.per_day for r in pace.itertuples()}
    lots = {}  # (branch, product) -> list of [days_left, units, unit_cost, batch]
    names = {}
    for r in batches.itertuples():
        lots.setdefault((r.branch_id, r.id), []).append([r.days_left, r.qty, r.unit_cost, r.batch_number])
        names[r.id] = r.product

    def risk(key, extra=None, minus=None):
        """Value at risk for one product at one branch, optionally with stock added or taken away."""
        rows = [[d, u - (minus[1] if minus and b == minus[0] else 0), c] for d, u, c, b in lots.get(key, [])]
        if extra:
            rows.append(extra)
        return value_at_risk(rows, per_day.get(key, 0))

    moves = []
    # the batches most at risk first
    order = sorted(
        ((key, lot) for key, group in lots.items() for lot in group),
        key=lambda item: -risk(item[0]),
    )
    for (branch, product), lot in order:
        days, units, cost, batch = lot
        if units < 1 or days <= transit_days + 3:
            continue
        before_here = risk((branch, product))
        if before_here < 1:
            continue
        best = None
        for other in branches:
            pace_there = per_day.get((other, product), 0)
            if other == branch or pace_there <= 0:
                continue
            before_there = risk((other, product))
            # try sending the whole batch, or roughly what the other branch can sell before expiry
            for move in sorted({units, max(1.0, pace_there * (days - transit_days) * 0.9)}):
                move = min(move, units)
                after = risk((branch, product), minus=(batch, move)) + risk(
                    (other, product), extra=[days - transit_days, move, cost]
                )
                saving = before_here + before_there - after
                if saving >= min_saving and (best is None or saving > best["saves"]):
                    best = {"to_id": other, "units": move, "saves": saving, "pace_to": pace_there}
        if best:
            lot[1] -= best["units"]  # the batch is now smaller here...
            lots.setdefault((best["to_id"], product), []).append([days - transit_days, best["units"], cost, batch])  # ...and there
            moves.append(
                {
                    "from_id": branch,
                    "id": product,
                    "product": names[product],
                    "batch_number": batch,
                    "days_left": days,
                    "unit_cost": cost,
                    "pace_from": per_day.get((branch, product), 0),
                    **best,
                }
            )
    columns = ["from_id", "to_id", "id", "product", "batch_number", "days_left", "units", "unit_cost", "saves", "pace_from", "pace_to"]
    return pd.DataFrame(moves, columns=columns).sort_values("saves", ascending=False).reset_index(drop=True)
