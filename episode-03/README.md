# Episode 3 — Payment Payout vs. Store Orders & Bank Deposits Audit ($342 Gap)

Deterministic, read-only Python audit kit from **The Automation Lab** (`https://www.youtube.com/@AutomationLabTests`).

## What's Inside
- `store_orders.csv` — 85 synthetic paid store orders across 7 payout batches (`PO-301` to `PO-307`)
- `gateway_payouts.csv` — Stripe/Shopify-style payout batch export (gross, fees, reserves, chargebacks, dispute fees, net sent)
- `bank_deposits.csv` — Bank statement deposit export (6 matched deposits; 1 payout missing)
- `reconcile_payouts.py` — Read-only Python script (standard library only, zero external dependencies)
- `weekly-payout-audit-checklist.md` — 10-minute Monday payout reconciliation SOP

## Quick Start
```bash
python3 reconcile_payouts.py .
```

Expected output on the bundled synthetic dataset:
- **85 paid orders** audited across **7 payout batches**
- **6 exceptions flagged** totaling **$342.00** in missing or held cash:
  - Rolling reserve held: 2 payouts (**$140.00**)
  - Unrecorded chargeback + dispute fee: 1 payout (**$95.00**)
  - Missing / delayed bank deposit: 1 payout (**$78.00**)
  - Duplicate gateway fee deduction: 2 payouts (**$29.00**)

---
*All names, order IDs, and dollar amounts in these sample files are synthetic demo data. This script is strictly read-only — always verify flagged rows in your processor dashboard and bank statement before filing disputes or adjusting books.*
