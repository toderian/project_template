"""Sliding-window rate limiter. Rules: README.md."""
import time


class Limiter:
    def __init__(self, limit, window, clock=time.time):
        self.limit = limit
        self.window = window
        self.clock = clock
        self._events = {}

    def _live(self, key, now):
        return [t for t in self._events.get(key, []) if now - t <= self.window]

    def allow(self, key):
        now = self.clock()
        events = [t for t in self._events.get(key, []) if now - t <= self.window]
        self._events[key] = events
        if len(events) >= self.limit:
            return False
        events.append(now)
        return True

    def remaining(self, key):
        return self.limit - len(self._live(key, self.clock()))

    def retry_after(self, key):
        now = self.clock()
        events = self._live(key, now)
        if len(events) < self.limit:
            return 0
        return self.window - (now - events[0])

    def size(self):
        return len(self._events)
