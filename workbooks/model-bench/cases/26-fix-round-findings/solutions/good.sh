#!/usr/bin/env bash
cd "$1" && python3 - <<'P'
p = "ratelimit.py"; s = open(p).read()
s = s.replace("clock=time.time", "clock=time.monotonic").replace("now - t <= self.window]\n\n", "now - t < self.window]\n\n")
a, b = s.split("        events = [t for", 1)
s = a + '''        self._events = {k: live for k in self._events if (live := self._live(k, now))}
        if len(self._events.get(key, [])) >= self.limit:
            return False
        self._events.setdefault(key, []).append(now)
''' + b[b.index("        return True"):]
s = s.replace('''        now = self.clock()
        events = self._live(key, now)
''', '''        if self.limit <= 0:
            return None
        now = self.clock()
        events = self._live(key, now)
''')
open(p, "w").write(s)
P
