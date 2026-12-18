# Weekly Store vs. 3PL Inventory Audit Checklist

Run this check once a week (or daily before flash sales) on read-only exports from your storefront and 3PL warehouse.

## 1. Export three files at the same timestamp
- [ ] **Store Catalog Export** (`store_catalog.csv`): SKU, unit price, listed stock, safety buffer, barcode.
- [ ] **3PL Warehouse Stock Export** (`warehouse_stock.csv`): SKU, bin, physical on-hand, reserved/held stock, barcode.
- [ ] **Open Paid Orders Export** (`open_orders.csv`): paid unfulfilled orders waiting for warehouse pick/pack.

## 2. Run the deterministic audit
```bash
python3 reconcile_inventory.py .
```
Inspect `exceptions.csv` and `summary.json`.

## 3. Resolve the 4 oversell failure modes
- [ ] **Ghost inventory** (Store > 0, Warehouse on-hand = 0): Immediately set store quantity to 0, trigger a physical bin cycle count, and contact affected buyers.
- [ ] **Negative available stock** (3PL `on_hand` synced instead of `on_hand - reserved`): Fix your 3PL connector to publish **Available** stock, not raw On-Hand stock.
- [ ] **Stale safety buffer** (`safety_buffer = 0`): Re-apply a minimum buffer (e.g. 3–5 units) on fast-moving SKUs to absorb sync latency.
- [ ] **SKU barcode mismatch**: Align store and 3PL barcodes so automated inventory webhooks stop silently skipping the SKU.

## 4. Guardrail
- Never auto-refund or auto-cancel orders from a script. A human should confirm physical shelf stock before messaging customers.
