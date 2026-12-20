# The Automation Lab — Free Audit Kits

Free, deterministic, read-only Python audit scripts, synthetic demo CSVs, and weekly operational checklists from **[The Automation Lab](https://www.youtube.com/@AutomationLabTests)** on YouTube.

### Direct Download (All Kits, .zip — Zero Login Required)
**[Download automation-lab-kits.zip](https://github.com/2190447021w-jpg/automation-lab-kits/archive/refs/heads/main.zip)**

---

## Episode Index

| Episode | Topic | Verified Demo Gap | Video | Kit Folder |
| :--- | :--- | :--- | :--- | :--- |
| **Episode 1** | Store Orders vs. Warehouse Shipments vs. Refunds | **$90.00** (5 exceptions) | [Watch on YouTube](https://youtu.be/HHufySTSHus) | [`episode-01/`](./episode-01) |
| **Episode 2** | 120 Store SKUs vs. 3PL Warehouse Stock | **$410.00** (9 oversold SKUs) | [Watch on YouTube](https://youtu.be/MGfj5yoQnMM) | [`episode-02/`](./episode-02) |
| **Episode 3** | 85 Store Payouts vs. Gateway & Bank Deposits | **$342.00** (6 payout exceptions) | [Watch on YouTube](https://youtu.be/jqLULlDJC3w) · [Short](https://youtu.be/yKksBGzpj-w) | [`episode-03/`](./episode-03) |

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
- **Video:** https://youtu.be/MGfj5yoQnMM
- **Folder:** [`episode-02/`](./episode-02)
- **What's inside:** 120 synthetic store SKUs, 3PL warehouse stock (on-hand + reserved), 125 paid open orders, `reconcile_inventory.py`, 9-exception report (`exceptions.csv`), and weekly inventory audit checklist.
- **Run locally:**
  ```bash
  cd episode-02
  python3 reconcile_inventory.py .
  ```

## Episode 3 — 85 Store Payouts vs. Gateway & Bank Deposits ($342 Missing or Held)
- **Video:** https://youtu.be/jqLULlDJC3w
- **Short:** https://youtu.be/yKksBGzpj-w
- **Folder:** [`episode-03/`](./episode-03)
- **What's inside:** 85 synthetic paid store orders, 7 gateway payout batches, 6 bank deposits, `reconcile_payouts.py`, 6-exception report (`exceptions.csv`), and weekly payout audit checklist.
- **Run locally:**
  ```bash
  cd episode-03
  python3 reconcile_payouts.py .
  ```

---

## Tools & Automation Stack
All scripts in this repo run locally with **Python 3 standard library only** (zero paid SaaS required). When you want to schedule weekly CSV drops, Slack/email exception alerts, or multi-store syncs automatically, here is the lightweight stack we test on the channel:
- **Make (visual no-code scenarios):** *Recommended for Shopify / Stripe / Google Sheets / Slack alerts (partner link coming soon)*
- **n8n (self-hosted or cloud workflows):** *Recommended for running Python reconciliation scripts + private webhook alerts on a schedule (partner link coming soon)*

---
*All names, SKUs, order IDs, and dollar amounts in these sample files are synthetic demo data. Scripts are strictly read-only on exported CSVs — always have a human verify flagged rows before issuing refunds, cancelling orders, or filing bank/processor disputes.*
