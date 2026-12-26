#!/usr/bin/env bash
# Lock a file that is never replaced, read under the lock, check the holder.
cd "$1" && python3 - <<'P'
p = "jobqueue/queue.py"; s = open(p).read()
s = s.replace('open(self.path, "a+")', 'open(self.path + ".lock", "a+")')
s = s.replace('''                if job["id"] == job_id:
                    job.update(status="done", worker=worker)
            store.save(self.path, state)''', '''                if job["id"] == job_id and job["status"] == "running" and job["worker"] == worker:
                    job.update(status="done")
                    store.save(self.path, state)
                    return
        raise NotOwner(f"{worker} does not hold job {job_id}")''')
a, b = s.split("        state = store.load(self.path)\n        stale", 1)
s = a + '''        with self._locked():
            state = store.load(self.path)
            stale = [j for j in state["jobs"] if j["status"] == "running" and now - j["since"] > max_age]
            for job in stale:
                job.update(status="ready", worker=None, since=None)
            if stale:
                store.save(self.path, state)
        return''' + b.split("        return", 1)[1]
open(p, "w").write(s)
P
