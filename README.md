# The Automation Lab — Free Audit Kits

Free, deterministic, read-only Python audit scripts, synthetic demo CSVs, and weekly operational checklists from **[The Automation Lab](https://www.youtube.com/@AutomationLabTests)** on YouTube.

### Direct Download (All Kits, .zip — Zero Login Required)
**[Download automation-lab-kits.zip](https://github.com/2190447021w-jpg/automation-lab-kits/archive/refs/heads/main.zip)**

---

## Episode 1 — Store Orders vs. Warehouse Shipments vs. Refunds ($90 Gap)
- **Video:** https://youtu.be/HHufySTSHus
- **Folder:** [`episode-01/`](./episode-01)
- **What's inside:** 48 synthetic store orders, warehouse shipments, refunds export, `reconcile.py`, 5-exception report (`exceptions.csv`), and weekly checklist.
- **Run locally:**
  ```bash
  cd episode-01
  python3 reconcile.py .
  ```

## Episode 2 — 120 Store SKUs vs. 3PL Warehouse Stock (9 Oversold Items = $410)
- **Folder:** [`episode-02/`](./episode-02)
- **What's inside:** 120 synthetic store SKUs, 3PL warehouse stock (on-hand + reserved), 125 paid open orders, `reconcile_inventory.py`, 9-exception report (`exceptions.csv`), and weekly inventory audit checklist.
- **Run locally:**
  ```bash
  cd episode-02
  python3 reconcile_inventory.py .
  ```

---
*All names, SKUs, and numbers in these sample files are synthetic demo data. Scripts are read-only on exported CSVs — always have a human verify flagged rows before issuing refunds or cancelling orders.*
