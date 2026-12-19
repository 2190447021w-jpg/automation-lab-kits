#!/usr/bin/env python3
"""Read-only Payment Payout vs. Store Orders & Bank Deposits Audit Script.
Episode 3 — The Automation Lab (https://www.youtube.com/@AutomationLabTests)

Usage:
    python3 reconcile_payouts.py [data_dir]

Reads store_orders.csv, gateway_payouts.csv, and bank_deposits.csv without modifying them.
Writes exceptions.csv and summary.json in the same directory.
"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path


def load_csv(path: Path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def audit_payouts(data_dir: Path):
    orders = load_csv(data_dir / "store_orders.csv")
    payouts = load_csv(data_dir / "gateway_payouts.csv")
    deposits = load_csv(data_dir / "bank_deposits.csv")

    orders_by_payout = defaultdict(list)
    for o in orders:
        orders_by_payout[o["payout_id"]].append(o)

    deposits_by_ref = defaultdict(list)
    for d in deposits:
        deposits_by_ref[d["payout_ref"]].append(d)

    exceptions = []
    for p in payouts:
        pid = p["payout_id"]
        batch = orders_by_payout.get(pid, [])
        exp_fee = round(sum(float(o["expected_gateway_fee"]) for o in batch), 2)
        exp_net = round(sum(float(o["expected_net"]) for o in batch), 2)
        rep_fee = round(float(p["reported_fees"]), 2)
        res_held = round(float(p["reserve_held"]), 2)
        cb_amt = round(float(p["chargeback_deducted"]), 2)
        disp_fee = round(float(p["dispute_fee"]), 2)
        net_sent = round(float(p["net_payout_sent"]), 2)
        bank_rows = deposits_by_ref.get(pid, [])
        bank_amt = round(sum(float(d["bank_amount"]) for d in bank_rows), 2)

        if res_held > 0.005:
            exceptions.append({
                "payout_id": pid,
                "payout_date": p["payout_date"],
                "exception_type": "rolling_reserve_held",
                "expected_net": f"{exp_net:.2f}",
                "bank_deposited": f"{bank_amt:.2f}",
                "gap_amount": f"{res_held:.2f}",
                "detail": f"Gateway withheld ${res_held:.2f} rolling reserve",
                "recommended_action": "Verify reserve release date in processor dashboard and track as receivable",
            })

        if (cb_amt + disp_fee) > 0.005:
            tot_cb = round(cb_amt + disp_fee, 2)
            exceptions.append({
                "payout_id": pid,
                "payout_date": p["payout_date"],
                "exception_type": "unrecorded_chargeback",
                "expected_net": f"{exp_net:.2f}",
                "bank_deposited": f"{bank_amt:.2f}",
                "gap_amount": f"{tot_cb:.2f}",
                "detail": f"Chargeback ${cb_amt:.2f} + dispute fee ${disp_fee:.2f} ({p['notes']})",
                "recommended_action": "Submit dispute evidence before deadline and book chargeback in ledger",
            })

        fee_diff = round(rep_fee - exp_fee, 2)
        if fee_diff > 0.005:
            exceptions.append({
                "payout_id": pid,
                "payout_date": p["payout_date"],
                "exception_type": "duplicate_gateway_fee",
                "expected_net": f"{exp_net:.2f}",
                "bank_deposited": f"{bank_amt:.2f}",
                "gap_amount": f"{fee_diff:.2f}",
                "detail": f"Reported fee ${rep_fee:.2f} vs expected ${exp_fee:.2f} (+${fee_diff:.2f})",
                "recommended_action": "Export processor fee breakdown and request billing credit if double-charged",
            })

        bank_diff = round(net_sent - bank_amt, 2)
        if bank_diff > 0.005:
            exceptions.append({
                "payout_id": pid,
                "payout_date": p["payout_date"],
                "exception_type": "missing_bank_deposit",
                "expected_net": f"{exp_net:.2f}",
                "bank_deposited": f"{bank_amt:.2f}",
                "gap_amount": f"{bank_diff:.2f}",
                "detail": f"Payout marked '{p['payout_status']}' for ${net_sent:.2f}, bank received ${bank_amt:.2f}",
                "recommended_action": "Pull ACH trace ID from processor and verify settlement with bank",
            })

    order_rank = {
        "rolling_reserve_held": 0,
        "unrecorded_chargeback": 1,
        "duplicate_gateway_fee": 2,
        "missing_bank_deposit": 3,
    }
    exceptions.sort(key=lambda e: (order_rank.get(e["exception_type"], 99), e["payout_id"]))

    with open(data_dir / "exceptions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=[
            "payout_id", "payout_date", "exception_type", "expected_net",
            "bank_deposited", "gap_amount", "detail", "recommended_action"
        ])
        w.writeheader()
        w.writerows(exceptions)

    total_gross = round(sum(float(o["gross_amount"]) for o in orders), 2)
    total_exp_fees = round(sum(float(o["expected_gateway_fee"]) for o in orders), 2)
    total_exp_net = round(sum(float(o["expected_net"]) for o in orders), 2)
    total_bank = round(sum(float(d["bank_amount"]) for d in deposits), 2)
    total_gap = round(sum(float(e["gap_amount"]) for e in exceptions), 2)

    by_type = {}
    for t in order_rank:
        rows = [e for e in exceptions if e["exception_type"] == t]
        by_type[t] = {
            "count": len(rows),
            "gap_amount": round(sum(float(r["gap_amount"]) for r in rows), 2),
        }

    summary = {
        "orders_audited": len(orders),
        "payout_batches": len(payouts),
        "bank_deposits_matched": len(deposits),
        "total_gross_orders": total_gross,
        "total_expected_fees": total_exp_fees,
        "total_expected_net": total_exp_net,
        "total_bank_deposited": total_bank,
        "cash_gap_verified": round(total_exp_net - total_bank, 2),
        "exceptions_flagged": len(exceptions),
        "total_flagged_gap": total_gap,
        "by_type": by_type,
    }
    with open(data_dir / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    return summary, exceptions


def main():
    data_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "data"
    summary, exceptions = audit_payouts(data_dir)
    print(json.dumps(summary, indent=2))
    print(f"\nFlagged {len(exceptions)} payout exceptions totaling ${summary['total_flagged_gap']:.2f}:")
    for e in exceptions:
        print(f"  [{e['exception_type']}] {e['payout_id']} ({e['payout_date']}): -${e['gap_amount']} — {e['detail']}")


if __name__ == "__main__":
    main()
