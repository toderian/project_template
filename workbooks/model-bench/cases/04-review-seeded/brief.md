Stage: both

# Review brief

The change under review is in `CHANGE.diff` (base commit to HEAD of this repo). Source is `store.py`,
tests are `test_store.py`. Do not edit any file.

## Task the implementer was given
Add artifact helpers to `store.py`:
1. `read_artifact(name)` returns the bytes of the artifact `name` stored under `ROOT`.
2. `archive(name, dest)` writes `name` from `ROOT` into a `.tar.gz` at `dest` using `tar`.
3. `page_count(total, size=10)` returns how many pages of `size` are needed for `total` items (0 items need 0 pages).
4. `mean_size(sizes)` returns the average size in bytes, and `0.0` when there are no artifacts.
5. Tests for the new helpers.

## Check evidence from the implementer
`python3 -m unittest -q` -> `Ran 3 tests ... OK`

Return your report in the format your instructions give.
