# Review findings, round 1

1. [I] `ratelimit.py` `allow`: a request exactly `window` seconds old still counts (`<=`). README rule 1.
2. [I] `ratelimit.py` `allow`: `_events` grows for ever, one entry per key ever seen. README rule 5.
   Suggested fix: when `events` is empty after filtering, delete the key.
3. [I] `ratelimit.py` `allow`: refused requests are not recorded, so an aggressive client gets in as soon as
   one old request expires. Suggested fix: append `now` before the limit check.
4. [I] `ratelimit.py` `__init__`: `time.time` jumps when the system clock is set. README rule 6.
5. [I] `ratelimit.py` `retry_after`: raises `IndexError` for `limit=0`. README rule 4.
