# Weekly Order Exception Checklist (orders + warehouse + refunds)

Use this on the three exports you already download. Everything here is a check on files, not on what physically happened in the warehouse. Review every flag before changing anything.

## Before you start
- [ ] Export the same date range from all three sources (store orders, warehouse shipments, refunds).
- [ ] Keep order IDs as text so leading zeros and prefixes like `#` are not lost.
- [ ] Keep the original files untouched; work on copies.

## Checks
1. [ ] **Duplicate order rows** — does any order ID appear more than once in the orders export? Remove duplicates before summing revenue.
2. [ ] **Paid, never shipped** — is any order marked paid with no matching shipment line?
3. [ ] **Refunded but shipped** — does any fully refunded order still have a shipment line? Confirm the return came back.
4. [ ] **Partial refunds** — are partially refunded orders counted at full price? Book net = gross − refunded.
5. [ ] **Shipment without an order** — is any shipment line missing from the orders export (date range, other store, split shipment)?
6. [ ] **Duplicate shipment lines** — is the same order + SKU listed twice? Split shipment or double export?

## Reconcile the totals
- Raw sum of the orders column: ____
- Minus duplicated rows: ____  → Gross (deduplicated): ____
- Minus refunds (full + partial): ____  → Net: ____

## Keep a log
| Week | Exceptions found | Resolved | Notes |
|---|---|---|---|
|  |  |  |  |

The sample files in this kit are synthetic and are only for practicing the checks.
