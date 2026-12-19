# Weekly Payment Payout vs. Bank Deposit Audit Checklist

Run this 10-minute read-only audit every Monday morning before closing weekly books.

## 1. Export Fresh Files (Same Date Window)
- [ ] Export paid store orders (`store_orders.csv`) with gross amount, expected processor fee, and payout reference.
- [ ] Export payment gateway payouts (`gateway_payouts.csv`) including fees, rolling reserves, chargebacks, and dispute fees.
- [ ] Export checking account deposits (`bank_deposits.csv`) filtered to processor payout credits.

## 2. Run Read-Only Reconciliation
```bash
python3 reconcile_payouts.py .
```
- [ ] Confirm `cash_gap_verified` equals `total_flagged_gap` in `summary.json`.
- [ ] Open `exceptions.csv` and sort by `gap_amount` descending.

## 3. Human-in-the-Loop Verification (Never Auto-Dispute)
- [ ] **Rolling reserves (`rolling_reserve_held`):** Check reserve release schedule in Stripe/Shopify Payments; book as a short-term receivable, not lost revenue.
- [ ] **Unrecorded chargebacks (`unrecorded_chargeback`):** Verify order fulfillment proof & tracking number, submit dispute evidence before the deadline, and record the dispute fee in accounting.
- [ ] **Duplicate / excess fees (`duplicate_gateway_fee`):** Compare line-item processor fee statement against card-present / cross-border rate table; open a billing ticket if overcharged.
- [ ] **Missing bank deposits (`missing_bank_deposit`):** Confirm bank holidays/ACH cutoffs first; if >3 business days past `paid` status, request the ACH trace ID from your payment processor.
