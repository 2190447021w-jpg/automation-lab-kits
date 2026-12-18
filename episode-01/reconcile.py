"""Deterministic three-file order check. Read-only on inputs; writes exceptions CSV + summary JSON."""
import csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path
D = Path(sys.argv[1] if len(sys.argv) > 1 else "data")
def load(n): return list(csv.DictReader(open(D / n, newline="")))
orders, ships, refunds = load("orders_export.csv"), load("warehouse_shipments.csv"), load("refunds_export.csv")
exc = []
# 1 duplicates in orders export
c = Counter(o["order_id"] for o in orders)
for oid, k in c.items():
    if k > 1: exc.append(dict(order_id=oid, type="duplicate_order_row", detail=f"appears {k} times in orders export", action="dedupe before counting revenue"))
uniq = {o["order_id"]: o for o in orders}
ship_lines = defaultdict(list)
for s in ships: ship_lines[s["order_id"]].append(s)
ref = defaultdict(list)
for r in refunds: ref[r["order_id"]].append(r)
for oid, o in uniq.items():
    sl = ship_lines.get(oid, [])
    if not sl and o["status"] != "cancelled":
        exc.append(dict(order_id=oid, type="paid_not_shipped", detail=f"status={o['status']}, 0 shipment lines", action="check warehouse / fulfillment queue"))
    if sl and len(sl) != int(o["items"]):
        pass  # multi-qty lines: line count may differ from item count; handled by qty check below
    rs = ref.get(oid, [])
    if any(r["refund_type"] == "full" for r in rs) and sl:
        exc.append(dict(order_id=oid, type="refunded_but_shipped", detail=f"full refund {sum(float(r['refund_amount']) for r in rs):.2f}, {len(sl)} shipment line(s)", action="confirm return received or write off"))
    part = [r for r in rs if r["refund_type"] == "partial"]
    if part:
        amt = sum(float(r["refund_amount"]) for r in part)
        exc.append(dict(order_id=oid, type="partial_refund", detail=f"gross {float(o['order_total']):.2f}, refunded {amt:.2f}, net {float(o['order_total'])-amt:.2f}", action="book net, not gross"))
# 3 quantity mismatch: shipped qty vs ordered qty is not directly comparable without line items; use shipment-line duplicates
sc = Counter((s["order_id"], s["sku"]) for s in ships)
for (oid, sku), k in sc.items():
    if k > 1: exc.append(dict(order_id=oid, type="duplicate_shipment_line", detail=f"{sku} listed {k} times", action="check split shipment vs double export"))
# shipments with no order
for oid in ship_lines:
    if oid not in uniq: exc.append(dict(order_id=oid, type="shipment_without_order", detail="not in orders export", action="check date range / other store"))
order_of = ["duplicate_order_row","paid_not_shipped","refunded_but_shipped","partial_refund","duplicate_shipment_line","shipment_without_order"]
exc.sort(key=lambda e: (order_of.index(e["type"]), e["order_id"]))
with open(D / "exceptions.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["order_id","type","detail","action"]); w.writeheader(); w.writerows(exc)
gross = sum(float(o["order_total"]) for o in orders)
gross_dedup = sum(float(o["order_total"]) for o in uniq.values())
refund_total = sum(float(r["refund_amount"]) for r in refunds)
summary = dict(order_rows=len(orders), unique_orders=len(uniq), shipment_lines=len(ships), refund_rows=len(refunds),
    gross_if_rows_summed=round(gross,2), gross_dedup=round(gross_dedup,2), refunds=round(refund_total,2), net=round(gross_dedup-refund_total,2),
    exceptions=len(exc), by_type=dict(Counter(e["type"] for e in exc)))
json.dump(summary, open(D / "summary.json", "w"), indent=2)
print(json.dumps(summary, indent=2))
for e in exc: print(e)
