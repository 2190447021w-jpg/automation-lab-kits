# Episode 4 — Shipping Charged vs. Carrier Label Invoice ($175.94 Gap)

Deterministic, read-only Python audit kit from **The Automation Lab**.

## What's Inside
- `store_orders.csv` — 96 synthetic store orders (90 shipped, 6 cancelled) with the shipping charged to the customer
- `carrier_invoice.csv` — 97 synthetic carrier label lines (label cost, surcharges, billed amount)
- `reconcile_shipping.py` — read-only Python script (standard library only)
- `exceptions.csv`, `summary.json` — output of the script on the bundled sample data
- `shipping-invoice-audit-checklist.md` — weekly shipping invoice audit checklist

## Quick Start
```bash
python3 reconcile_shipping.py .
```

Expected output on the bundled synthetic dataset:
- **96 orders** (90 shipped, 6 cancelled), **97 carrier labels**
- Shipping charged to customers: **$819.96**; carrier invoice billed: **$995.90**
- **15 exceptions** explaining the exact **$175.94** gap:
  - Labels billed for cancelled orders: 3 (**$52.30**)
  - Carrier surcharges: 4 (**$66.70**)
  - Duplicate labels: 3 (**$28.80**)
  - Shipping undercharged: 4 (**$20.29**)
  - Broken order reference not in store export: 1 (**$7.85**)

---
*All names, order IDs, tracking numbers, and dollar amounts in these sample files are synthetic demo data. This script is strictly read-only — always verify flagged rows in your store admin and carrier portal before voiding labels or filing claims.*
