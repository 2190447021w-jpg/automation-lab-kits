#!/usr/bin/env python3
"""Deterministic 3-file inventory & oversell audit (Store Catalog vs 3PL Warehouse vs Open Orders).
Read-only on inputs; writes exceptions.csv and summary.json into the target directory.
Usage: python3 reconcile_inventory.py [data_dir]
"""
import csv, json, sys
from collections import defaultdict
from pathlib import Path

D = Path(sys.argv[1] if len(sys.argv) > 1 else "data")

def load(name):
    with open(D / name, newline="") as f:
        return list(csv.DictReader(f))

store = load("store_catalog.csv")
wh = {r["sku"]: r for r in load("warehouse_stock.csv")}
orders = load("open_orders.csv")

open_by_sku = defaultdict(int)
for o in orders:
    if o["order_status"] == "paid_unfulfilled":
        open_by_sku[o["sku"]] += int(o["qty_ordered"])

exceptions = []
by_type_count = defaultdict(int)
by_type_cost = defaultdict(float)

for s in store:
    sku = s["sku"]
    price = float(s["unit_price"])
    listed = int(s["store_listed_qty"])
    buf = int(s["safety_buffer"])
    w = wh.get(sku)

    on_hand = int(w["on_hand_qty"]) if w else 0
    reserved = int(w["reserved_qty"]) if w else 0
    available = max(0, on_hand - reserved)
    open_qty = open_by_sku.get(sku, 0)
    shortfall = max(0, open_qty - available)

    if shortfall > 0:
        if not w or w["barcode"] != s["barcode"]:
            etype = "barcode_mismatch"
            detail = f"store barcode {s['barcode']} != 3PL {w['barcode'] if w else 'MISSING'}"
            action = "re-map barcode in 3PL sync and refund/backorder customer"
        elif on_hand == 0 and listed > 0:
            etype = "ghost_inventory"
            detail = f"store listed {listed}, warehouse on_hand 0, open orders {open_qty}"
            action = "zero out SKU on store, cycle-count bin, notify customer"
        elif reserved > 0 and on_hand > 0:
            etype = "negative_available"
            detail = f"on_hand {on_hand} minus reserved {reserved} = {available} avail vs {open_qty} open"
            action = "sync available (not on_hand) from 3PL to store"
        elif buf == 0:
            etype = "stale_safety_buffer"
            detail = f"safety_buffer=0, avail {available} vs {open_qty} open"
            action = "restore safety buffer (>=5) and backorder shortfall"
        else:
            etype = "oversold_other"
            detail = f"avail {available} vs {open_qty} open"
            action = "audit inventory sync log"

        cost = round(shortfall * price, 2)
        by_type_count[etype] += 1
        by_type_cost[etype] = round(by_type_cost[etype] + cost, 2)
        exceptions.append({
            "sku": sku,
            "product_name": s["product_name"],
            "exception_type": etype,
            "store_listed": listed,
            "warehouse_on_hand": on_hand,
            "warehouse_reserved": reserved,
            "warehouse_available": available,
            "open_orders_qty": open_qty,
            "shortfall_qty": shortfall,
            "unit_price": f"{price:.2f}",
            "oversell_cost": f"{cost:.2f}",
            "detail": detail,
            "action": action,
        })

with open(D / "exceptions.csv", "w", newline="") as f:
    fields = [
        "sku", "product_name", "exception_type", "store_listed",
        "warehouse_on_hand", "warehouse_reserved", "warehouse_available",
        "open_orders_qty", "shortfall_qty", "unit_price", "oversell_cost",
        "detail", "action",
    ]
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(exceptions)

summary = {
    "total_skus": len(store),
    "open_order_lines": len(orders),
    "oversold_skus": len(exceptions),
    "total_shortfall_units": sum(e["shortfall_qty"] for e in exceptions),
    "total_oversell_cost": round(sum(float(e["oversell_cost"]) for e in exceptions), 2),
    "by_type": {
        k: {"skus": by_type_count[k], "cost": by_type_cost[k]}
        for k in ["ghost_inventory", "negative_available", "stale_safety_buffer", "barcode_mismatch"]
        if k in by_type_count
    },
}
with open(D / "summary.json", "w") as f:
    json.dump(summary, f, indent=2)

print(json.dumps(summary, indent=2))
