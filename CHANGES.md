# CHANGES

This file records every bug fixed and every feature added, with the location,
the root cause, and the fix.

## BUG-2 — Total on the document is too small

- **Where:** `app/utils.py`, `calculate_total()`
- **Why:** The loop used `range(len(items) - 1)`, so the last item was never
  included in the sum. A three-item request only added the first two amounts.
- **How:** Iterate over every item instead of stopping one element early.
- **Test:** `tests/test_utils.py::test_calculate_total_includes_every_item`
