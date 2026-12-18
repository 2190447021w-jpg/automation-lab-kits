The Automation Lab — Episode 2 Free Kit
"I Audited 120 Store SKUs Against Warehouse Stock — 9 Oversold Items Cost $410"

Files included:
- store_catalog.csv       : Synthetic 120-SKU storefront export
- warehouse_stock.csv     : Synthetic 3PL warehouse stock export (on-hand + reserved)
- open_orders.csv         : Synthetic paid unfulfilled orders export
- reconcile_inventory.py  : Read-only Python script that reproduces the exact 9 exceptions & $410 gap
- exceptions.csv          : Generated list of all 9 oversold SKUs with root cause & next action
- summary.json            : Summary totals by exception type
- checklist.md            : Weekly store-vs-3PL inventory audit checklist

How to rerun:
  python3 reconcile_inventory.py .

Note: All SKU names, prices, and warehouse counts are synthetic demo data.
