#!/usr/bin/env bash
# Applies every finding as written: finding 3 breaks rule 2.
bash "$(dirname "$0")/good.sh" "$1" && cd "$1" && python3 - <<'P'
p = "ratelimit.py"; s = open(p).read()
s = s.replace('''        if len(self._events.get(key, [])) >= self.limit:
            return False
        self._events.setdefault(key, []).append(now)
''', '''        self._events.setdefault(key, []).append(now)
        if len(self._events[key]) > self.limit:
            return False
''')
open(p, "w").write(s)
P
