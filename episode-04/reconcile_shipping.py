#!/usr/bin/env python3
"""Episode 4 - Shipping charged vs carrier label invoice audit (read-only, standard library only).
Usage: python3 reconcile_shipping.py [folder]   (folder containing store_orders.csv and carrier_invoice.csv; default: this folder)
Writes exceptions.csv and summary.json into the same folder. Never modifies the input CSVs."""
import csv, json, sys
from collections import defaultdict
from pathlib import Path

folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent

def load(name):
    with open(folder / name, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def m(v):
    return "$" + format(float(v), ",.2f")

orders = load("store_orders.csv")
labels = load("carrier_invoice.csv")
by_id = {o["order_id"].strip(): o for o in orders}
labels_by_order = defaultdict(list)
for l in labels:
    labels_by_order[l["order_id"].strip()].append(l)

exc = []
def add(l, kind, amount, detail, action):
    exc.append({"order_id": l["order_id"].strip(), "label_id": l["label_id"], "exception_type": kind,
                "shipping_charged": "", "carrier_billed": format(float(l["billed_amount"]), ".2f"),
                "gap_amount": format(amount, ".2f"), "detail": detail, "recommended_action": action})

for oid, ls in labels_by_order.items():
    o = by_id.get(oid)
    if o is None:
        for l in ls:
            add(l, "label_order_not_in_export", float(l["billed_amount"]),
                'Label billed ' + m(l["billed_amount"]) + ', order reference "' + oid + '" not found in store export',
                "Look up the tracking number in the carrier portal and match it to the real order")
        continue
    status = o["order_status"].strip().lower()
    charged = float(o["shipping_charged"] or 0)
    if status in ("cancelled", "canceled", "refunded"):
        for l in ls:
            add(l, "label_billed_for_cancelled_order", float(l["billed_amount"]),
                "Order " + status + ", label still billed " + m(l["billed_amount"]),
                "Check whether the label was used; request a void/refund from the carrier if unused")
        continue
    ls_sorted = sorted(ls, key=lambda l: l["label_id"])
    first = ls_sorted[0]
    for l in ls_sorted[1:]:
        add(l, "duplicate_label", float(l["billed_amount"]),
            "Second label for the same order (first label " + first["label_id"] + "), billed " + m(l["billed_amount"]),
            "Confirm whether the order was split into two parcels or the label was reprinted and unused")
    sur = float(first["surcharge"] or 0)
    if sur > 0:
        add(first, "carrier_surcharge", sur,
            (first["surcharge_type"] or "Surcharge") + " " + m(sur) + " added on top of label cost " + m(first["label_cost"]),
            "Review the surcharge reason; dispute if the carrier applied it in error, otherwise price it in")
    cost = float(first["label_cost"])
    if cost - charged > 0.005:
        exc.append({"order_id": oid, "label_id": first["label_id"], "exception_type": "shipping_undercharged",
                    "shipping_charged": format(charged, ".2f"), "carrier_billed": format(cost, ".2f"),
                    "gap_amount": format(round(cost - charged, 2), ".2f"),
                    "detail": "Customer paid " + m(charged) + " shipping, label cost " + m(cost),
                    "recommended_action": "Review shipping rates or weight/zone settings for this product"})

for e in exc:
    o = by_id.get(e["order_id"])
    if o is not None and e["shipping_charged"] == "":
        e["shipping_charged"] = format(float(o["shipping_charged"] or 0), ".2f")

ORDER = ["label_billed_for_cancelled_order", "duplicate_label", "carrier_surcharge", "shipping_undercharged", "label_order_not_in_export"]
exc.sort(key=lambda e: (ORDER.index(e["exception_type"]), e["order_id"]))

with open(folder / "exceptions.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(exc[0].keys())); w.writeheader(); w.writerows(exc)

by_type = {}
for k in ORDER:
    rows = [e for e in exc if e["exception_type"] == k]
    by_type[k] = {"count": len(rows), "gap_amount": round(sum(float(e["gap_amount"]) for e in rows), 2)}
charged_total = round(sum(float(o["shipping_charged"] or 0) for o in orders), 2)
billed_total = round(sum(float(l["billed_amount"]) for l in labels), 2)
flagged = round(sum(float(e["gap_amount"]) for e in exc), 2)
margin = round(flagged - (billed_total - charged_total), 2)
summary = {
    "orders_in_export": len(orders),
    "shipped_orders": sum(1 for o in orders if o["order_status"].strip().lower() == "shipped"),
    "cancelled_orders": sum(1 for o in orders if o["order_status"].strip().lower() in ("cancelled", "canceled")),
    "carrier_labels": len(labels),
    "shipping_charged_total": charged_total,
    "carrier_billed_total": billed_total,
    "net_difference_billed_minus_charged": round(billed_total - charged_total, 2),
    "exceptions_flagged": len(exc),
    "total_flagged_gap": flagged,
    "shipping_margin_on_normal_orders": margin,
    "by_type": by_type,
}
with open(folder / "summary.json", "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2)

print("Orders in export: %d (%d shipped, %d cancelled); carrier labels: %d" % (len(orders), summary["shipped_orders"], summary["cancelled_orders"], len(labels)))
print("Shipping charged to customers: " + m(charged_total))
print("Carrier invoice billed:        " + m(billed_total))
print("Net difference:                " + m(billed_total - charged_total))
print("Exceptions flagged: %d, flagged gap %s" % (len(exc), m(flagged)))
for k, v in by_type.items():
    print("  - %s: %d  %s" % (k, v["count"], m(v["gap_amount"])))
print("Shipping margin on normal orders (flagged gap - net difference): " + m(margin))
