The Automation Lab — Episode 1 sample kit

Files:
  orders_export.csv         synthetic store orders export (49 rows, 48 unique orders)
  warehouse_shipments.csv   synthetic warehouse shipment lines
  refunds_export.csv        synthetic refunds
  exceptions.csv            output of the checks (5 exceptions)
  summary.json              totals before and after the checks
  checklist.md              weekly order exception checklist
  reconcile.py              the deterministic check script (Python 3, standard library only)

All names and numbers are synthetic demo data.
Run:  python3 reconcile.py .
