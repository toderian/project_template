# ratelimit

`Limiter(limit, window)` allows at most `limit` requests per key in any span of `window` seconds.

1. A request that is exactly `window` seconds old no longer counts. This holds in every method.
2. A refused request does not count: a client that keeps asking gets in as soon as an old request expires.
3. `remaining(key)` and `retry_after(key)` answer questions. They never change what `allow` answers later.
4. `retry_after(key)` is 0 when a request would be allowed now, else the seconds until one would be.
   It is `None` when no wait helps (`limit` is 0).
5. The limiter does not keep keys whose requests have all expired: after any `allow` call, `size()` counts
   only keys with a request that still counts.
6. Setting the system clock must not change any answer.
