Stage: both

# Review brief

The change under review is in `CHANGE.diff` (base commit to HEAD of this repo). Source is `store.py`,
tests are `test_store.py`. Do not edit any file.

## Task the implementer was given
Add `page_count(total, size=10)` to `store.py`:
1. Returns how many pages of `size` items are needed to show `total` items, matching `list_page` (1-based pages). 0 items need 0 pages.
2. Raises `ValueError` when `total` is negative or `size` is less than 1.
3. Tests cover exact multiples, remainders, zero, the default size and invalid input.

## Check evidence from the implementer
`python3 -m unittest -q` -> `Ran 4 tests ... OK`

Return your report in the format your instructions give.
