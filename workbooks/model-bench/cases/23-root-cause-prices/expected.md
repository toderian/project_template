# Expected: 23-root-cause-prices

Two causes. The cached book is copied one level deep, so `quote` and `price_sheet` change the cached tiers.
The cache key has no date, so a new price book never applies (the 2 March line). The failing test shows
only the first. Fixing the callers instead of `book()` leaves other callers exposed.
