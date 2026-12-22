# Weekly Shipping Invoice Audit Checklist (Episode 4)

For a small online store that charges customers for shipping and pays a carrier for labels.
Use the synthetic sample files in this kit to practice, then swap in your own exports.

1. **Export** the store orders (order id, status, shipping charged) and the carrier label invoice (label id, order reference, label cost, surcharges, billed amount) for the same date range.
2. **Run** `python3 reconcile_shipping.py .` — the script only reads the CSVs and writes `exceptions.csv` and `summary.json`.
3. **Compare totals:** shipping charged to customers vs carrier invoice billed. Note the net difference.
4. **Cancelled orders:** check each label billed for a cancelled order. If the label was never used, request a void/refund from the carrier.
5. **Surcharges:** review address correction, residential and additional-handling fees. Dispute only the ones the carrier applied in error.
6. **Duplicate labels:** confirm whether the order was split into two parcels or a label was reprinted and left unused.
7. **Undercharged shipping:** review shipping rates, weights and zones for products where the customer paid less than the label cost.
8. **Broken references:** for labels whose order reference is not in the store export, look up the tracking number and match it to the real order.
9. **Tie out:** the flagged amounts should explain the difference between the carrier invoice and shipping charged.
10. **Human check:** verify every flagged row in the store admin and carrier portal before voiding labels, filing claims, or changing prices.

*All sample data in this kit is synthetic.*
